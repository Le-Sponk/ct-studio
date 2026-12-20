"""P7-T05b3 (a3's real-tool tests, moved): the course model run on both BRRES backends.

``make_course_model`` on the rszst 5.11.5 fixture export with the real tools: texture and
material overrides reach the model as CT Studio's reader reads it; a JPG picture arrives as
its own pixels, not rszst's 32x32 stand-in; a BrawlCrate edit captured twice is reapplied as
the second capture left it (RiiStudio CLI only: captured edits are its presets).
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest
from PIL import Image

from ctstudio.core.formats.brres import BrresMaterial, BrresTexture, CullMode, ModelInfo
from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.backends import make_backend
from ctstudio.core.pipelines.brres_backend import BackendId, BrresBackend, MaterialSettings
from ctstudio.core.pipelines.course_model import (
    BRRES,
    MODEL,
    CourseModelInput,
    CourseModelResult,
    make_course_model,
)
from ctstudio.core.project.manifest import MaterialOverride, TextureOverride
from ctstudio.core.textures.analyze import TextureAnalysis, TextureAnalyzer, TextureReadError
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

INPUTS = ROOT / "tests" / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(600),
    pytest.mark.skipif(
        not tp.ABMATT.is_file() or not tp.WIMGT.is_file() or not tp.WSZST.is_file(),
        reason="Requires ABMatt 1.3.2 and Wiimm 2.42a",
    ),
]
NEEDS_RSZST = pytest.mark.skipif(not tp.RSZST.is_file(), reason="pinned rszst not bootstrapped")
BACKENDS = [
    pytest.param("rszst", id="rszst", marks=NEEDS_RSZST),
    pytest.param("abmatt", id="abmatt"),
]


def backend(chosen: BackendId) -> BrresBackend:
    """``chosen`` with every tool it may use, as the build makes it (``make_backend``)."""
    paths = {"rszst": tp.RSZST, "abmatt": tp.ABMATT, "wimgt": tp.WIMGT, "wszst": tp.WSZST}
    found = {name: ToolLocation(path, None, "path", "direct") for name, path in paths.items()}
    made = make_backend(chosen, found, CancelToken())
    assert made.id == chosen and isinstance(made, AbmattBackend) == (chosen == "abmatt")
    return made


@pytest.fixture
def export(tmp_path: Path) -> Path:
    """A copy of the fixture export (in a folder whose name is not plain ASCII)."""
    folder = tmp_path / "export é"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder


def run(
    made: BrresBackend,
    export: Path,
    target: Path,
    *,
    textures: Mapping[str, TextureOverride] | None = None,
    materials: Mapping[str, MaterialOverride] | None = None,
    captured: Path | None = None,
) -> CourseModelResult:
    pictures = tuple(sorted(p for p in export.iterdir() if p.suffix != ".dae"))
    found = TextureAnalyzer().analyze_all(pictures)
    analyses: dict[str, TextureAnalysis | TextureReadError] = {
        picture.name: outcome for picture, outcome in zip(pictures, found, strict=True)
    }
    given = CourseModelInput(
        export / "course.dae", pictures, analyses, textures or {}, materials or {}, captured
    )
    work = target.parent.parent / f"work {target.parent.name}"
    try:
        return make_course_model(made, given, work, target)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def material(info: ModelInfo, name: str) -> BrresMaterial:
    [model] = info.models
    return next(m for m in model.materials if m.name == name)


def texture(info: ModelInfo, name: str) -> BrresTexture:
    return next(t for t in info.textures if t.name == name)


@pytest.mark.parametrize("chosen", BACKENDS)
def test_overrides_reach_the_model(export: Path, tmp_path: Path, chosen: BackendId) -> None:
    made = backend(chosen)
    target = tmp_path / "stage" / BRRES
    result = run(
        made,
        export,
        target,
        textures={"road.png": TextureOverride(format="IA8", mipmaps=1)},
        materials={"road": MaterialOverride(cull="none"), "grass": MaterialOverride(cull="back")},
    )
    assert result.brres == target and target.is_file()
    assert sorted(p.name for p in target.parent.iterdir()) == [BRRES]  # nothing else staged
    road = texture(result.info, "road")
    assert (road.format, road.mipmaps) == ("IA8", 1)
    assert (material(result.info, "road").cull, material(result.info, "grass").cull) == (
        "none",
        "outside",  # "back" in ctstudio.toml
    )
    assert made.inspect(target) == result.info  # the tool reads what CT Studio's reader read


@pytest.mark.parametrize("chosen", BACKENDS)
def test_a_jpg_picture_arrives_as_its_pixels(
    export: Path, tmp_path: Path, chosen: BackendId
) -> None:
    with Image.open(export / "road.png") as png:
        size = png.size
        png.convert("RGB").save(export / "road.jpg", quality=95)
    (export / "road.png").unlink()
    dae = export / "course.dae"
    text = dae.read_text(encoding="utf-8")
    assert text.count("road.png") == 1
    dae.write_text(text.replace("road.png", "road.jpg"), encoding="utf-8")
    result = run(backend(chosen), export, tmp_path / "stage" / BRRES)
    road = texture(result.info, "road")
    assert (road.width, road.height) == size != (32, 32)  # rszst's stand-in is 32x32
    assert any(note.code == "picture_converted" for note in result.notes), result.notes


@NEEDS_RSZST
def test_an_edit_captured_twice_is_reapplied_as_the_second_left_it(
    export: Path, tmp_path: Path
) -> None:
    made = backend("rszst")
    captured = tmp_path / "overrides" / "captured" / "course_model"

    def edit_and_capture(built: Path, cull: CullMode) -> None:
        """What a BrawlCrate edit and CT Studio's capture of it leave behind."""
        made.apply_material_settings(built, [MaterialSettings(MODEL, "road", cull=cull)])
        assert made.capture_material_state(built, captured)

    first = run(made, export, tmp_path / "first" / BRRES)
    assert material(first.info, "road").cull != "none"
    edit_and_capture(first.brres, "none")
    second = run(made, export, tmp_path / "second" / BRRES, captured=captured)
    assert material(second.info, "road").cull == "none"
    assert any(n.code == "material_kept" and "road" in n.text for n in second.notes)
    edit_and_capture(second.brres, "all")
    third = run(made, export, tmp_path / "third" / BRRES, captured=captured)
    assert material(third.info, "road").cull == "all"  # the second capture wins
