"""The ABMatt fallback backend's import (P7-T01d): ABMatt converts, Wiimm sets mipmaps.

Tools are scripted (``abmatt_backend_scripts``); tests/integration/test_brres_backend_abmatt.py
runs the real ones. The other methods: test_abmatt_backend_ops.py.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

import pytest
from abmatt_backend_scripts import (
    ADJUSTED,
    ALL,
    CONVERTED,
    Wiimm,
    converting,
    model,
    outcome,
    project,
    tools,
    wiimm_route,
)
from brres_build import Tex

from ctstudio.core.errors import ToolNotFound
from ctstudio.core.formats.brres import BrresTexture, ModelInfo, read_brres
from ctstudio.core.pipelines.abmatt_backend import AbmattBackend, mipmaps_for
from ctstudio.core.pipelines.brres_backend import (
    SET_UP_ABMATT,
    SET_UP_RSZST,
    SET_UP_WIIMM,
    BackendUnsupported,
    BrresBackend,
    ImportOptions,
)
from ctstudio.core.pipelines.texture_formats import TextureSpecError
from ctstudio.core.tools.process import CancelToken

pytestmark = pytest.mark.timeout(60)


@pytest.fixture
def wiimm(monkeypatch: pytest.MonkeyPatch) -> Wiimm:
    return wiimm_route(monkeypatch)


@pytest.mark.parametrize("missing", ["abmatt", "wimgt"])
def test_the_backend_is_abmatt_and_needs_abmatt_and_wimgt(missing: str, tmp_path: Path) -> None:
    backend: BrresBackend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    assert backend.id == "abmatt"
    assert AbmattBackend(tools(tmp_path, "abmatt", "wimgt"), CancelToken()).id == "abmatt"
    rest = [name for name in ALL if name != missing]
    error = outcome(lambda: AbmattBackend(tools(tmp_path, *rest), CancelToken()))
    assert isinstance(error, ToolNotFound), error
    named = {"abmatt": "ABMatt", "wimgt": "Wiimms Image Tool"}[missing]
    assert (error.user_message, error.hint) == (f"{named} was not found.", SET_UP_ABMATT)


def test_import_converts_the_dae_staged_under_the_model_name(
    monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    """The MDL0 is named after the staged DAE (ABMatt has no flag). ABMatt's own mipmaps
    already are 4 from 8 px here, so the texture route is not needed."""
    script = converting(monkeypatch, model("vrcorn"), "vrcorn")
    token = CancelToken()
    found = tools(tmp_path, *ALL)
    dest = tmp_path / "out" / "vrcorn_model.brres"
    made = outcome(
        lambda: AbmattBackend(found, token).import_model(
            project(tmp_path), dest, "vrcorn", ImportOptions(4, 8)
        )
    )
    assert made == read_brres(model("vrcorn"), dest.name)
    assert dest.read_bytes() == model("vrcorn")
    convert, report = script.runs
    abmatt = found["abmatt"].path.resolve()
    assert convert.cmd == [abmatt, "convert", "vrcorn.dae", "to", "out.brres", "-o"]
    assert "vrcorn.dae" in convert.staged and "road.png" in convert.staged
    assert report.cmd == [abmatt, "-b", "out.brres", "-c", "info"]
    for run in script.runs:
        assert run.cancel is token
        env = run.env
        assert isinstance(env, Mapping)
        assert env["PATH"].split(os.pathsep)[0] == str(found["wimgt"].path.parent)
    assert (wiimm.encodes, wiimm.swaps) == ([], [])
    assert list(tmp_path.rglob("*.bak")) == []


ABMATTS = {"fence": 2, "road": 3}  # what ABMatt made of the 32x64 fence and the 64x64 road


@pytest.mark.parametrize(
    ("options", "wanted"),
    [
        (ImportOptions(0, 8), {"fence": 0, "road": 0}),
        (ImportOptions(2, 32), {"fence": 0, "road": 1}),
        (ImportOptions(10, 1), {"fence": 5, "road": 6}),
        (ImportOptions(3, 16), {"fence": 1, "road": 2}),
        (ImportOptions(3, 8), {"fence": 2, "road": 3}),
        (ImportOptions(2, 8), {"fence": 2, "road": 2}),
    ],
    ids=["none", "two from 32 px", "most", "three from 16 px", "as ABMatt", "fewer"],
)
def test_import_sets_the_mipmap_count_through_the_texture_route(
    options: ImportOptions,
    wanted: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    wiimm: Wiimm,
    tmp_path: Path,
) -> None:
    """Each texture whose count differs is re-encoded from its picture beside the DAE, in
    the format ABMatt chose, before the model is delivered."""
    converting(monkeypatch)
    token = CancelToken()
    found = tools(tmp_path, *ALL)
    dae = project(tmp_path)
    dest = tmp_path / "course_model.brres"
    dest.write_bytes(b"saved in BrawlCrate")
    made = outcome(lambda: AbmattBackend(found, token).import_model(dae, dest, "course", options))
    redone = [(dae.parent / f"{n}.png", "CMPR", c) for n, c in wanted.items() if c != ABMATTS[n]]
    result = ADJUSTED if redone else CONVERTED
    assert made == read_brres(result, dest.name)
    assert dest.read_bytes() == result
    backups = list(tmp_path.glob("course_model.brres.*.bak"))
    assert len(backups) == 1, backups  # one: the swap was in a work folder
    assert backups[0].read_bytes() == b"saved in BrawlCrate"
    assert [(e.picture, e.format, e.mipmaps) for e in wiimm.encodes] == redone
    assert all((e.executable, e.cancel) == (found["wimgt"].path, token) for e in wiimm.encodes)
    assert len(wiimm.swaps) == (1 if redone else 0)
    for swap in wiimm.swaps:
        assert swap.brres != dest and tmp_path not in swap.brres.parents
        assert swap.names == [e.dest.name for e in wiimm.encodes]
        assert (swap.executable, swap.cancel) == (found["wszst"].path, token)


@pytest.mark.parametrize(
    ("size", "options", "count"),
    [
        ((64, 64), ImportOptions(3, 8), 3),
        ((32, 64), ImportOptions(3, 8), 2),
        ((64, 32), ImportOptions(10, 32), 0),
        ((48, 64), ImportOptions(10, 8), 2),
        ((4, 4), ImportOptions(3, 8), 0),
        ((1024, 512), ImportOptions(10, 1), 9),
        ((1024, 1024), ImportOptions(4, 1), 4),
        ((64, 64), ImportOptions(0, 1), 0),
    ],
)
def test_mipmaps_follow_the_rule_rszst_was_measured_to_follow(
    size: tuple[int, int], options: ImportOptions, count: int
) -> None:
    """At most ``mipmaps`` smaller images, none whose shorter side is below the smallest size
    (rszst 5.11.5, TOOLS.md), so both backends import the same counts."""
    assert mipmaps_for(BrresTexture("t", *size, "CMPR", 4), options) == count


def test_a_texture_is_encoded_from_the_picture_it_is_named_after(
    monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    """ABMatt names a texture after its picture's file name without the last extension
    (measured: ``Road_Tex.png`` → ``Road_Tex``, ``grass.tex.png`` → ``grass.tex``)."""
    dae = project(tmp_path)
    text = dae.read_text(encoding="utf-8").replace(">road.png<", ">Road_Tex.png<")
    dae.write_text(text, encoding="utf-8")
    (dae.parent / "road.png").rename(dae.parent / "Road_Tex.png")
    converting(monkeypatch, model("course", Tex("Road_Tex", images=4)))
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    made = outcome(
        lambda: backend.import_model(dae, tmp_path / "m.brres", "course", ImportOptions())
    )
    assert isinstance(made, ModelInfo), made
    assert [(e.picture, e.mipmaps) for e in wiimm.encodes] == [(dae.parent / "Road_Tex.png", 0)]


@pytest.mark.parametrize(("picture", "texture"), [("road.jpg", "road"), ("road.v2.jpg", "road.v2")])
def test_a_jpeg_picture_is_refused_by_name_and_nothing_delivered(
    picture: str, texture: str, monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    """Blender may copy JPEG pictures; wimgt reads only PNG (P7-T01c), so a texture whose
    count must change is refused, naming the very picture the DAE uses (ABMatt drops only the
    last extension: ``road.v2.jpg`` makes ``road.v2``)."""
    dae = project(tmp_path)
    text = dae.read_text(encoding="utf-8").replace(">road.png<", f">{picture}<")
    dae.write_text(text, encoding="utf-8")
    (dae.parent / "road.png").unlink()
    (dae.parent / picture).write_bytes(b"\xff\xd8\xff\xe0 a JPEG picture" + bytes(64))
    converting(monkeypatch, model("course", Tex("fence", 32, 64, images=3), Tex(texture)))
    dest = tmp_path / "m.brres"
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    error = outcome(lambda: backend.import_model(dae, dest, "course", ImportOptions(2, 8)))
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == (
        f"The picture for texture {texture!r} is not a PNG file: {dae.parent / picture}."
    )
    assert (wiimm.encodes, dest.exists()) == ([], False)


def test_two_pictures_with_one_name_are_refused_not_picked(
    monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    """``road.png`` and ``road.jpg`` both make a texture ``road``: which one ABMatt used
    cannot be told, so neither is guessed."""
    dae = project(tmp_path)
    text = dae.read_text(encoding="utf-8").replace(">fence.png<", ">road.jpg<")
    dae.write_text(text, encoding="utf-8")
    (dae.parent / "road.jpg").write_bytes(b"\xff\xd8\xff\xe0 a JPEG picture" + bytes(64))
    converting(monkeypatch, model("course", Tex("road", images=4)))
    dest = tmp_path / "m.brres"
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    error = outcome(lambda: backend.import_model(dae, dest, "course", ImportOptions()))
    assert isinstance(error, TextureSpecError), error
    pictures = f"{dae.parent / 'road.jpg'} and {dae.parent / 'road.png'}"
    assert error.user_message == (
        f"Texture 'road' could come from more than one picture: {pictures}."
    )
    assert error.hint == (
        "Give the pictures different names (not only another extension) in Blender, then "
        "export the model again."
    )
    assert (wiimm.encodes, dest.exists()) == ([], False)
    converting(monkeypatch, model("course", Tex("road", images=4)))
    kept = outcome(lambda: backend.import_model(dae, dest, "course", ImportOptions(3, 8)))
    assert kept == read_brres(model("course", Tex("road", images=4)), dest.name)


@pytest.mark.parametrize(("code", "name"), [(8, "C4"), (9, "C8"), (10, "C14X2")])
def test_a_palette_texture_whose_mipmaps_must_change_is_refused(
    code: int, name: str, monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    """wimgt cannot encode palette formats (``TextureSpec`` takes none), so the count cannot
    be changed; ABMatt's own count is kept without a tool."""
    converting(monkeypatch, model("course", Tex("road", format=code, images=4)))
    dest = tmp_path / "m.brres"
    dae = project(tmp_path)
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    error = outcome(lambda: backend.import_model(dae, dest, "course", ImportOptions()))
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == (
        f"Texture 'road' is in the {name} format, which Wiimm's tool cannot make, so its "
        "mipmaps cannot be changed."
    )
    assert error.hint == (
        "Set up RiiStudio CLI in Settings → Tools (it makes the mipmaps on import), or "
        "keep ABMatt's own: up to 4, down to 8 pixels."
    )
    assert (wiimm.encodes, dest.exists()) == ([], False)
    converted = model("course", Tex("road", format=code, images=4))
    converting(monkeypatch, converted)
    kept = outcome(lambda: backend.import_model(dae, dest, "course", ImportOptions(3)))
    assert kept == read_brres(converted, dest.name)


def test_a_texture_keeps_the_format_abmatt_chose(
    monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    converting(monkeypatch, model("course", Tex("road", format=5, images=4)))
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    made = outcome(
        lambda: backend.import_model(
            project(tmp_path), tmp_path / "m.brres", "course", ImportOptions()
        )
    )
    assert isinstance(made, ModelInfo), made
    assert [(e.format, e.mipmaps) for e in wiimm.encodes] == [("RGB5A3", 0)]


def test_a_texture_without_its_picture_is_refused_and_nothing_delivered(
    monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    converting(monkeypatch, model("course", Tex("odd", images=4)))
    dae = project(tmp_path)
    dest = tmp_path / "m.brres"
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    error = outcome(lambda: backend.import_model(dae, dest, "course", ImportOptions()))
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == (
        f"The picture for texture 'odd' is missing: {dae.parent / 'odd.png'}."
    )
    assert (wiimm.encodes, wiimm.swaps, dest.exists()) == ([], [], False)


def test_captured_edits_are_refused_before_anything_runs(
    monkeypatch: pytest.MonkeyPatch, wiimm: Wiimm, tmp_path: Path
) -> None:
    """ABMatt cannot reapply rszst presets and its paste deletes textures (ADR-012), so the
    edits would be lost silently."""
    script = converting(monkeypatch)
    captured = tmp_path / "captured"
    captured.mkdir()
    (captured / "road.rspreset").write_bytes(b"bres road")
    dest = tmp_path / "course_model.brres"
    dest.write_bytes(b"kept")
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    options = ImportOptions(material_state=captured)
    error = outcome(lambda: backend.import_model(project(tmp_path), dest, "course", options))
    assert isinstance(error, BackendUnsupported), error
    assert (error.backend, error.operation, error.hint) == (
        "abmatt",
        "reapply_material_state",
        SET_UP_RSZST,
    )
    assert error.user_message == "The ABMatt model backend cannot reapply captured material edits."
    assert (script.runs, wiimm.encodes, dest.read_bytes()) == ([], [], b"kept")


@pytest.mark.parametrize(
    ("options", "refused"), [(ImportOptions(0, 8), True), (ImportOptions(4, 8), False)]
)
def test_without_wszst_only_abmatts_own_mipmaps_can_be_made(
    options: ImportOptions,
    refused: bool,
    monkeypatch: pytest.MonkeyPatch,
    wiimm: Wiimm,
    tmp_path: Path,
) -> None:
    converting(monkeypatch)
    dest = tmp_path / "course_model.brres"
    backend = AbmattBackend(tools(tmp_path, "abmatt", "wimgt"), CancelToken())
    result = outcome(lambda: backend.import_model(project(tmp_path), dest, "course", options))
    if refused:
        assert isinstance(result, BackendUnsupported), result
        assert (result.backend, result.operation, result.hint) == (
            "abmatt",
            "set_texture_formats",
            SET_UP_WIIMM,
        )
        assert not dest.exists()
    else:
        assert result == read_brres(CONVERTED, dest.name)
    assert wiimm.encodes == []
