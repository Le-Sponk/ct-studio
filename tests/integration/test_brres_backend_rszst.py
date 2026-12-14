"""The default BRRES backend (P7-T01b) on the fixture model with the real tools.

Every method is checked through ``inspect`` (the T01a reader, itself checked against both
tools' own views in test_brres_reader_real.py). rszst's output is the same on Windows and
Linux; ABMatt 1.3.2 orders textures differently on Linux, so after an ABMatt edit only
order-free texture facts are compared.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from ctstudio.core.errors import Cancelled
from ctstudio.core.formats.brres import ModelInfo, read_model
from ctstudio.core.pipelines.brres_backend import (
    SET_UP_ABMATT,
    BackendUnsupported,
    ImportOptions,
    MaterialSettings,
)
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

INPUTS = ROOT / "tests" / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")
MATERIALS = ("fence", "grass", "road", "water")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(300),
    pytest.mark.skipif(not tp.RSZST.is_file(), reason="pinned rszst not bootstrapped"),
]
needs_abmatt = pytest.mark.skipif(
    not tp.ABMATT.is_file() or not tp.WIMGT.is_file(),
    reason="Requires ABMatt 1.3.2 and Wiimm 2.42a",
)


def _found(path: Path) -> ToolLocation:
    return ToolLocation(path, None, "path", "direct")


def backend(*, abmatt: bool = True, cancel: CancelToken | None = None) -> RszstBackend:
    tools = {"rszst": _found(tp.RSZST)}
    if abmatt:
        tools |= {"abmatt": _found(tp.ABMATT), "wimgt": _found(tp.WIMGT)}
    return RszstBackend(tools, cancel or CancelToken())


@pytest.fixture
def dae(tmp_path: Path) -> Path:
    folder = tmp_path / "model"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder / "course.dae"


def materials(info: ModelInfo) -> list[tuple[str, bool, str]]:
    [model] = info.models
    return [(m.name, m.translucent, m.cull) for m in model.materials]


def textures(info: ModelInfo) -> list[tuple[str, int, int, str, int]]:
    return sorted((t.name, t.width, t.height, t.format, t.mipmaps) for t in info.textures)


PLAIN = [(name, False, "inside") for name in MATERIALS]


@pytest.mark.parametrize(
    ("options", "mipmaps"),
    [
        (ImportOptions(0, 8), [0, 0, 0, 0]),
        (ImportOptions(3, 8), [2, 3, 3, 3]),
        (ImportOptions(2, 32), [0, 1, 1, 1]),
        (ImportOptions(10, 1), [5, 6, 6, 6]),
    ],
    ids=["none", "three, smallest 8 px", "two, smallest 32 px", "all, smallest 1 px"],
)
def test_import_makes_exactly_the_mipmaps_asked_for(
    options: ImportOptions, mipmaps: list[int], dae: Path, tmp_path: Path
) -> None:
    """The fence is 32x64, the others 64x64: a smaller image is made only while its shorter
    side stays at or above the smallest size, and never more than asked."""
    dest = tmp_path / "out é" / "course_model.brres"
    info = backend(abmatt=False).import_model(dae, dest, "course", options)
    assert info == read_model(dest)
    assert [(t.name, t.width, t.height) for t in info.textures] == [
        ("fence", 32, 64),
        ("grass", 64, 64),
        ("road", 64, 64),
        ("water", 64, 64),
    ]
    assert [t.mipmaps for t in info.textures] == mipmaps
    assert [m.name for m in info.models] == ["course"]
    assert materials(info) == PLAIN


def test_import_replaces_an_existing_model_and_keeps_a_backup(dae: Path, tmp_path: Path) -> None:
    dest = tmp_path / "vrcorn_model.brres"
    dest.write_bytes(b"saved in BrawlCrate")
    info = backend(abmatt=False).import_model(dae, dest, "vrcorn", ImportOptions())
    assert [m.name for m in info.models] == ["vrcorn"]
    [backup] = tmp_path.glob("vrcorn_model.brres.*.bak")
    assert backup.read_bytes() == b"saved in BrawlCrate"


@needs_abmatt
def test_material_settings_change_only_the_named_materials(dae: Path, tmp_path: Path) -> None:
    rszst = backend()
    model = tmp_path / "course_model.brres"
    imported = rszst.import_model(dae, model, "course", ImportOptions(2, 8))
    settings = [
        MaterialSettings("course", "water", translucent=True),
        MaterialSettings("course", "road", cull="all"),
        MaterialSettings("course", "fence", translucent=False, cull="none"),
    ]
    info = rszst.apply_material_settings(model, settings)
    assert info == rszst.inspect(model)
    assert materials(info) == [
        ("fence", False, "none"),
        ("grass", False, "inside"),
        ("road", False, "all"),
        ("water", True, "inside"),
    ]
    assert textures(info) == textures(imported)  # ABMatt only edited the materials
    [before], [after] = imported.models, info.models
    assert (after.name, after.polygons, after.triangles) == ("course", 4, before.triangles)


@needs_abmatt
def test_captured_edits_come_back_with_the_next_import(dae: Path, tmp_path: Path) -> None:
    rszst = backend()
    model = tmp_path / "course_model.brres"
    rszst.import_model(dae, model, "course", ImportOptions())
    settings = [
        MaterialSettings("course", "water", translucent=True, cull="none"),
        MaterialSettings("course", "road", cull="outside"),
    ]
    edited = materials(rszst.apply_material_settings(model, settings))
    captured = tmp_path / "overrides" / "captured" / "course_model"
    presets = rszst.capture_material_state(model, captured)
    assert presets == tuple(captured / f"{name}.rspreset" for name in MATERIALS)
    assert all(path.read_bytes().startswith(b"bres") for path in presets)
    fresh = rszst.import_model(dae, model, "course", ImportOptions())
    assert materials(fresh) == PLAIN  # a plain import loses the edits (S4) ...
    again = rszst.import_model(dae, model, "course", ImportOptions(material_state=captured))
    assert materials(again) == edited  # ... and the captured presets bring them back
    assert ("water", True, "none") in edited and ("road", False, "outside") in edited


def test_without_abmatt_the_model_is_made_and_captured_but_not_edited(
    dae: Path, tmp_path: Path
) -> None:
    rszst = backend(abmatt=False)
    model = tmp_path / "course_model.brres"
    rszst.import_model(dae, model, "course", ImportOptions())
    before = model.read_bytes()
    presets = rszst.capture_material_state(model, tmp_path / "captured")
    assert [p.name for p in presets] == [f"{name}.rspreset" for name in MATERIALS]
    settings = [MaterialSettings("course", "water", translucent=True)]
    try:
        rszst.apply_material_settings(model, settings)
        error: Exception | None = None
    except Exception as exc:
        error = exc
    assert isinstance(error, BackendUnsupported), error
    assert (error.operation, error.hint) == ("apply_material_settings", SET_UP_ABMATT)
    assert model.read_bytes() == before


@needs_abmatt
def test_a_cancelled_build_stops_every_tool(dae: Path, tmp_path: Path) -> None:
    model = tmp_path / "course_model.brres"
    backend().import_model(dae, model, "course", ImportOptions())
    before = model.read_bytes()
    token = CancelToken()
    token.cancel()
    cancelled = backend(cancel=token)
    settings = [MaterialSettings("course", "water", translucent=True)]
    calls = [
        lambda: cancelled.import_model(dae, tmp_path / "new.brres", "course", ImportOptions()),
        lambda: cancelled.apply_material_settings(model, settings),
        lambda: cancelled.capture_material_state(model, tmp_path / "captured"),
    ]
    for call in calls:
        try:
            call()
            error: Exception | None = None
        except Exception as exc:
            error = exc
        assert isinstance(error, Cancelled), error
    assert model.read_bytes() == before
    assert not (tmp_path / "new.brres").exists() and not (tmp_path / "captured").exists()
