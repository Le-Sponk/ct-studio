"""The ABMatt fallback backend (P7-T01d) on the fixture model with the real tools, no rszst.

Every method is checked through ``inspect`` (the T01a reader, itself checked against
ABMatt's own view in test_brres_reader_real.py). ABMatt 1.3.2 on Linux shares vertices
(other facepoint counts) and orders textures differently, so only order-free facts are
compared and facepoints are not pinned.
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from ctstudio.core.errors import Cancelled
from ctstudio.core.formats.brres import ModelInfo, read_model, texture_names
from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.backends import backend_for
from ctstudio.core.pipelines.brres_backend import (
    BackendUnsupported,
    ImportOptions,
    MaterialSettings,
    TextureSpec,
)
from ctstudio.core.tools.abmatt import runner
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.wiimm import invoke

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

INPUTS = ROOT / "tests" / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")
PLAIN = [(name, False, "inside") for name in ("fence", "grass", "road", "water")]

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(300),
    pytest.mark.skipif(not tp.ABMATT.is_file(), reason="Requires ABMatt 1.3.2"),
    pytest.mark.skipif(
        not tp.WSZST.is_file() or not tp.WIMGT.is_file(), reason="Requires Wiimm 2.42a"
    ),
]


def _found(path: Path) -> ToolLocation:
    return ToolLocation(path, None, "path", "direct")


def backend(cancel: CancelToken | None = None) -> AbmattBackend:
    names = {"abmatt": tp.ABMATT, "wimgt": tp.WIMGT, "wszst": tp.WSZST}
    found = {name: _found(path) for name, path in names.items()}
    made = backend_for(found, cancel or CancelToken())  # no rszst: the fallback
    assert isinstance(made, AbmattBackend), made
    return made


@pytest.fixture
def dae(tmp_path: Path) -> Path:
    folder = tmp_path / "model"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder / "course.dae"


def materials(info: ModelInfo) -> list[tuple[str, bool, str]]:
    [model] = info.models
    return sorted((m.name, m.translucent, m.cull) for m in model.materials)


def textures(info: ModelInfo) -> list[tuple[str, int, int, str, int]]:
    return sorted((t.name, t.width, t.height, t.format, t.mipmaps) for t in info.textures)


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


@pytest.mark.parametrize(
    ("options", "mipmaps"),
    [
        (ImportOptions(0, 8), [0, 0, 0, 0]),
        (ImportOptions(3, 8), [2, 3, 3, 3]),
        (ImportOptions(2, 32), [0, 1, 1, 1]),
        (ImportOptions(10, 1), [5, 6, 6, 6]),
    ],
    ids=["none", "three, smallest 8 px (ABMatt's own)", "two, smallest 32 px", "all"],
)
def test_import_makes_exactly_the_mipmaps_asked_for(
    options: ImportOptions, mipmaps: list[int], dae: Path, tmp_path: Path
) -> None:
    """The same counts as the default backend (test_brres_backend_rszst.py): the fence is
    32x64, the others 64x64."""
    dest = tmp_path / "out é" / "course_model.brres"
    info = outcome(lambda: backend().import_model(dae, dest, "course", options))
    assert isinstance(info, ModelInfo), info
    assert info == read_model(dest)
    assert textures(info) == [
        (name, 32 if name == "fence" else 64, 64, "CMPR", count)
        for name, count in zip(("fence", "grass", "road", "water"), mipmaps, strict=True)
    ]
    [model] = info.models
    assert (model.name, model.polygons) == ("course", 4)
    assert materials(info) == PLAIN
    assert list(dest.parent.glob("*.bak")) == []


def test_import_replaces_an_existing_model_and_keeps_one_backup(dae: Path, tmp_path: Path) -> None:
    dest = tmp_path / "vrcorn_model.brres"
    dest.write_bytes(b"saved in BrawlCrate")
    info = outcome(lambda: backend().import_model(dae, dest, "vrcorn", ImportOptions(1, 8)))
    assert isinstance(info, ModelInfo), info
    assert [m.name for m in info.models] == ["vrcorn"]
    assert [t.mipmaps for t in info.textures] == [1, 1, 1, 1]
    [backup] = tmp_path.glob("vrcorn_model.brres.*.bak")
    assert backup.read_bytes() == b"saved in BrawlCrate"


def test_materials_formats_and_a_later_edit_keep_every_texture(dae: Path, tmp_path: Path) -> None:
    """Formats go through the Wiimm route (the MDL0 comes back byte for byte, measured), and
    ABMatt still finds every texture afterwards (the TEX0s keep their own names)."""
    abmatt = backend()
    model = tmp_path / "course_model.brres"
    abmatt.import_model(dae, model, "course", ImportOptions(2, 8))
    settings = [
        MaterialSettings("course", "water", translucent=True),
        MaterialSettings("course", "road", cull="all"),
    ]
    edited = outcome(lambda: abmatt.apply_material_settings(model, settings))
    assert isinstance(edited, ModelInfo), edited
    assert materials(edited) == [
        ("fence", False, "inside"),
        ("grass", False, "inside"),
        ("road", False, "all"),
        ("water", True, "inside"),
    ]
    specs = [
        TextureSpec("fence", "IA8", 0, dae.parent / "fence.png"),
        TextureSpec("water", "RGB5A3", 6, dae.parent / "water.png"),
    ]
    info = outcome(lambda: abmatt.set_texture_formats(model, specs))
    assert isinstance(info, ModelInfo), info
    assert info == read_model(model)
    assert info.models == edited.models
    assert textures(info) == [
        ("fence", 32, 64, "IA8", 0),
        ("grass", 64, 64, "CMPR", 2),
        ("road", 64, 64, "CMPR", 2),
        ("water", 64, 64, "RGB5A3", 6),
    ]
    again = outcome(
        lambda: abmatt.apply_material_settings(
            model, [MaterialSettings("course", "grass", cull="none")]
        )
    )
    assert isinstance(again, ModelInfo), again
    assert textures(again) == textures(info)
    names = texture_names(model.read_bytes(), model.name)  # ABMatt finds textures by these
    assert names == {name: name for name in ("fence", "grass", "road", "water")}
    assert ("grass", False, "none") in materials(again)
    seen = runner(tp.ABMATT, tp.WIMGT, 120, None).info(model.parent, model, model.name)
    assert sorted((row.material, row.layers) for row in seen) == [
        (name, (name,)) for name in ("fence", "grass", "road", "water")
    ]
    out = invoke(tp.WSZST, ["check", model.name], model.parent, 120, None)
    assert (out.exit_code, out.stdout.strip()) == (0, f"CHECK BRRES:{model.name}")


def test_captured_edits_and_capture_are_refused_and_change_nothing(
    dae: Path, tmp_path: Path
) -> None:
    abmatt = backend()
    model = tmp_path / "course_model.brres"
    abmatt.import_model(dae, model, "course", ImportOptions())
    before = model.read_bytes()
    captured = tmp_path / "captured"
    captured.mkdir()
    (captured / "road.rspreset").write_bytes(b"bres road")
    calls: list[Callable[[], object]] = [
        lambda: abmatt.import_model(dae, model, "course", ImportOptions(material_state=captured)),
        lambda: abmatt.capture_material_state(model, tmp_path / "new"),
    ]
    for call in calls:
        error = outcome(call)
        assert isinstance(error, BackendUnsupported), error
    assert model.read_bytes() == before
    assert not (tmp_path / "new").exists() and list(tmp_path.glob("*.bak")) == []


def test_a_cancelled_build_stops_every_tool(dae: Path, tmp_path: Path) -> None:
    model = tmp_path / "course_model.brres"
    backend().import_model(dae, model, "course", ImportOptions())
    before = model.read_bytes()
    token = CancelToken()
    token.cancel()
    cancelled = backend(token)
    settings = [MaterialSettings("course", "water", translucent=True)]
    specs = [TextureSpec("road", "IA8", 0, dae.parent / "road.png")]
    calls: list[Callable[[], object]] = [
        lambda: cancelled.import_model(dae, tmp_path / "new.brres", "course", ImportOptions()),
        lambda: cancelled.apply_material_settings(model, settings),
        lambda: cancelled.set_texture_formats(model, specs),
    ]
    for call in calls:
        error = outcome(call)
        assert isinstance(error, Cancelled), error
    assert model.read_bytes() == before
    assert not (tmp_path / "new.brres").exists()
