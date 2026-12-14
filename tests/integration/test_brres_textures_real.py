"""Texture formats on the default backend (P7-T01c) with the real tools, on the fixture model.

Route (measured 2026-12-14, wimgt/wszst 2.42a, rszst 5.11.5): wimgt encodes each source
picture, wszst swaps the TEX0 files into the rszst model. rszst must still read the result,
since captured edits are taken from it later (ADR-012).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ctstudio.core.errors import Cancelled
from ctstudio.core.formats.brres import ModelInfo, folder_entries, read_model
from ctstudio.core.pipelines.brres_backend import ImportOptions, MaterialSettings, TextureSpec
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.riistudio import brres_to_json
from ctstudio.core.tools.wiimm import invoke
from ctstudio.core.tools.wiimm_convert import ImageFormat

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

INPUTS = ROOT / "tests" / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")
CMPR, IA8, RGB5A3 = 14, 3, 5
SRT = "AnmTexSrt(NW4R)"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(300),
    pytest.mark.skipif(not tp.RSZST.is_file(), reason="pinned rszst not bootstrapped"),
    pytest.mark.skipif(
        not tp.WSZST.is_file() or not tp.WIMGT.is_file(), reason="Requires Wiimm 2.42a"
    ),
]
needs_abmatt = pytest.mark.skipif(not tp.ABMATT.is_file(), reason="Requires ABMatt 1.3.2")


def _found(path: Path) -> ToolLocation:
    return ToolLocation(path, None, "path", "direct")


def backend(*, abmatt: bool = False, cancel: CancelToken | None = None) -> RszstBackend:
    names = {"rszst": tp.RSZST, "wszst": tp.WSZST, "wimgt": tp.WIMGT}
    if abmatt:
        names["abmatt"] = tp.ABMATT
    return RszstBackend(
        {name: _found(path) for name, path in names.items()}, cancel or CancelToken()
    )


@pytest.fixture
def dae(tmp_path: Path) -> Path:
    folder = tmp_path / "model"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder / "course.dae"


def textures(info: ModelInfo) -> list[tuple[str, int, int, str, int]]:
    return sorted((t.name, t.width, t.height, t.format, t.mipmaps) for t in info.textures)


def materials(info: ModelInfo) -> list[tuple[str, bool, str]]:
    [model] = info.models
    return [(m.name, m.translucent, m.cull) for m in model.materials]


def spec(dae: Path, name: str, fmt: ImageFormat, mipmaps: int) -> TextureSpec:
    return TextureSpec(name, fmt, mipmaps, dae.parent / f"{name}.png")


def test_one_texture_becomes_ia8_and_another_gets_more_mipmaps(dae: Path, tmp_path: Path) -> None:
    rszst = backend()
    model = tmp_path / "out é" / "course_model.brres"
    imported = rszst.import_model(dae, model, "course", ImportOptions(1, 8))
    specs = [spec(dae, "fence", "IA8", 0), spec(dae, "grass", "CMPR", 4)]
    specs.append(spec(dae, "water", "RGB5A3", 6))  # as many as a 64 px picture can have
    info = rszst.set_texture_formats(model, specs)
    assert info == read_model(model)
    assert textures(info) == [
        ("fence", 32, 64, "IA8", 0),
        ("grass", 64, 64, "CMPR", 4),
        ("road", 64, 64, "CMPR", 1),
        ("water", 64, 64, "RGB5A3", 6),
    ]
    assert info.models == imported.models
    # rszst reads the swapped archive the same way (captured edits are taken from it)
    json_file, _ = brres_to_json(model, tmp_path / "json" / "model.json", executable=tp.RSZST)
    seen = json.loads(json_file.read_text(encoding="utf-8"))["textures"]
    assert sorted((t["name"], t["format"], t["number_of_images"]) for t in seen) == [
        ("fence", IA8, 1),
        ("grass", CMPR, 5),
        ("road", CMPR, 2),
        ("water", RGB5A3, 7),
    ]
    # wszst check passes it (it does not look inside a BRRES's textures: measured)
    check = tmp_path / "check"
    check.mkdir()
    shutil.copyfile(model, check / model.name)
    out = invoke(tp.WSZST, ["check", model.name], check, 120, None)
    assert (out.exit_code, out.stdout.strip()) == (0, f"CHECK BRRES:{model.name}")


def add_srt0(model: Path) -> None:
    """Give ``water`` a texture animation with ABMatt (S4), as a captured preset can."""
    (model.parent / "srt.txt").write_text("add srt0 for water\n", encoding="utf-8")
    env = tp.tools_env()
    argv = [str(tp.ABMATT), "-b", model.name, "-f", "srt.txt", "-o"]
    done = subprocess.run(  # noqa: S603 - the pinned ABMatt, argv only
        tp.resolve(argv, env), cwd=model.parent, env=env, capture_output=True, timeout=120
    )
    assert done.returncode == 0, done


def srts(model: Path, json_file: Path) -> int:
    brres_to_json(model, json_file, executable=tp.RSZST)
    return len(json.loads(json_file.read_text(encoding="utf-8"))["srts"])


@needs_abmatt
def test_material_edits_and_animations_survive_and_rszst_still_captures_them(
    dae: Path, tmp_path: Path
) -> None:
    """Captured presets carry SRT0 animations (S4), so a swap must keep them (measured
    2026-12-14: wszst copies the AnmTexSrt folder unchanged)."""
    rszst = backend(abmatt=True)
    model = tmp_path / "course_model.brres"
    rszst.import_model(dae, model, "course", ImportOptions(2, 8))
    settings = [
        MaterialSettings("course", "water", translucent=True, cull="none"),
        MaterialSettings("course", "road", cull="outside"),
    ]
    edited = rszst.apply_material_settings(model, settings)
    add_srt0(model)
    assert folder_entries(model.read_bytes(), model.name)[SRT] == ("course",)
    info = rszst.set_texture_formats(model, [spec(dae, "water", "IA8", 3)])
    assert materials(info) == materials(edited)
    assert ("water", True, "none") in materials(info)
    assert ("water", 64, 64, "IA8", 3) in textures(info)
    assert folder_entries(model.read_bytes(), model.name)[SRT] == ("course",)
    assert srts(model, tmp_path / "json" / "a.json") == 1
    captured = tmp_path / "captured"
    presets = rszst.capture_material_state(model, captured)
    assert [p.name for p in presets] == [
        f"{n}.rspreset" for n in ("fence", "grass", "road", "water")
    ]
    again = tmp_path / "again" / "course_model.brres"
    rszst.import_model(dae, again, "course", ImportOptions(2, 8, captured))
    rszst.set_texture_formats(again, [spec(dae, "road", "I8", 4)])
    assert folder_entries(again.read_bytes(), again.name)[SRT] == ("course",)
    assert srts(again, tmp_path / "json" / "b.json") == 1
    assert ("road", 64, 64, "I8", 4) in textures(read_model(again))


@needs_abmatt
def test_abmatt_still_finds_every_texture_after_the_swap(dae: Path, tmp_path: Path) -> None:
    """ABMatt finds a texture by the name inside its TEX0, which wimgt takes from the file it
    writes and wszst keeps; a texture it cannot find is removed with its material's layer
    (measured 2026-12-14 with TEX0 files named ``0.tex0``). The course-model node changes
    materials after the formats (P7-T05), so that edit must keep every texture."""
    rszst = backend(abmatt=True)
    model = tmp_path / "course_model.brres"
    rszst.import_model(dae, model, "course", ImportOptions(2, 8))
    rszst.set_texture_formats(model, [spec(dae, "grass", "IA8", 1), spec(dae, "road", "I8", 0)])
    settings = [MaterialSettings("course", "water", translucent=True)]
    try:
        info: ModelInfo | Exception = rszst.apply_material_settings(model, settings)
    except Exception as exc:  # ABMatt reports the lost texture; the edit is refused
        info = exc
    assert isinstance(info, ModelInfo), info
    assert textures(info) == [
        ("fence", 32, 64, "CMPR", 2),
        ("grass", 64, 64, "IA8", 1),
        ("road", 64, 64, "I8", 0),
        ("water", 64, 64, "CMPR", 2),
    ]
    assert ("water", True, "inside") in materials(info)


def test_a_cancelled_build_stops_the_texture_step(dae: Path, tmp_path: Path) -> None:
    model = tmp_path / "course_model.brres"
    backend().import_model(dae, model, "course", ImportOptions())
    before = model.read_bytes()
    token = CancelToken()
    token.cancel()
    try:
        backend(cancel=token).set_texture_formats(model, [spec(dae, "road", "IA8", 0)])
        error: Exception | None = None
    except Exception as exc:
        error = exc
    assert isinstance(error, Cancelled), error
    assert model.read_bytes() == before
    assert list(tmp_path.glob("*.bak")) == []
