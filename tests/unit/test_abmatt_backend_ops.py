"""The ABMatt fallback backend's other methods, and the backend a build run gets (P7-T01d).

Tools are scripted (``abmatt_backend_scripts``); refusals and the cancel token go through the
real runner and the fakes.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from abmatt_backend_scripts import (
    ADJUSTED,
    ALL,
    CONVERTED,
    EDITED,
    Wiimm,
    info,
    outcome,
    project,
    scripted,
    tools,
    where,
    wiimm_route,
)

from ctstudio.core.errors import Cancelled
from ctstudio.core.formats.brres import read_brres, read_model
from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.backends import backend_for
from ctstudio.core.pipelines.brres_backend import (
    SET_UP_RSZST,
    BackendUnsupported,
    ImportOptions,
    MaterialSettings,
    NoBackend,
    TextureSpec,
)
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.tools.process import CancelToken

pytestmark = pytest.mark.timeout(60)


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    path = tmp_path / "course_model.brres"
    path.write_bytes(CONVERTED)
    return path


def test_inspect_reads_the_archive_without_a_tool(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    script = scripted(monkeypatch)
    path = tmp_path / "course_model.brres"
    path.write_bytes(EDITED)
    seen = AbmattBackend(tools(tmp_path, *ALL), CancelToken()).inspect(path)
    assert seen == read_model(path)
    assert [(m.name, m.translucent) for m in seen.models[0].materials] == [
        ("road", False),
        ("fence", True),
    ]
    assert script.runs == []


def test_material_settings_go_to_abmatt_as_one_command_file(
    monkeypatch: pytest.MonkeyPatch, archive: Path, tmp_path: Path
) -> None:
    script = scripted(
        monkeypatch, (info(), {}), ("Wrote", {"in.brres": EDITED}), (info(fence_xlu=1), {})
    )
    token = CancelToken()
    found = tools(tmp_path, *ALL)
    settings = [MaterialSettings("course", "fence", translucent=True)]
    done = outcome(lambda: AbmattBackend(found, token).apply_material_settings(archive, settings))
    assert done == read_brres(EDITED, archive.name)
    assert archive.read_bytes() == EDITED
    assert [run.cmd[1:] for run in script.runs] == [
        ["-b", "in.brres", "-c", "info"],
        ["-b", "in.brres", "-f", "edit.txt", "-o"],
        ["-b", "in.brres", "-c", "info"],
    ]
    assert script.runs[1].texts == {
        "edit.txt": "set material xlu:true for ^fence$ in model ^course$\n"
    }
    for run in script.runs:
        assert (run.cmd[0], run.cancel) == (found["abmatt"].path.resolve(), token)


def test_settings_that_set_nothing_run_no_tool(
    monkeypatch: pytest.MonkeyPatch, archive: Path, tmp_path: Path
) -> None:
    script = scripted(monkeypatch)
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    unset = [MaterialSettings("course", "road")]
    assert outcome(lambda: backend.apply_material_settings(archive, unset)) == read_brres(
        CONVERTED, archive.name
    )
    assert script.runs == []


@pytest.mark.parametrize("present", [ALL, ("abmatt", "wimgt")], ids=["wiimm", "no wszst"])
def test_texture_formats_take_the_wiimm_route(
    present: tuple[str, ...], monkeypatch: pytest.MonkeyPatch, archive: Path, tmp_path: Path
) -> None:
    """Measured on an ABMatt conversion (2026-12-14): the MDL0 comes back byte for byte and
    ABMatt still reads and edits the result."""
    wiimm: Wiimm = wiimm_route(monkeypatch)
    token = CancelToken()
    found = tools(tmp_path, *present)
    picture = project(tmp_path).parent / "road.png"
    specs = [TextureSpec("road", "IA8", 2, picture)]
    result = outcome(lambda: AbmattBackend(found, token).set_texture_formats(archive, specs))
    if "wszst" in present:
        assert result == read_brres(ADJUSTED, archive.name)
        assert [(e.picture, e.format, e.mipmaps) for e in wiimm.encodes] == [(picture, "IA8", 2)]
        assert [(s.brres, s.executable, s.cancel) for s in wiimm.swaps] == [
            (archive, found["wszst"].path, token)
        ]
    else:
        assert isinstance(result, BackendUnsupported), result
        assert (result.backend, result.operation) == ("abmatt", "set_texture_formats")
        assert (wiimm.encodes, archive.read_bytes()) == ([], CONVERTED)


def test_capture_is_refused_and_writes_nothing(archive: Path, tmp_path: Path) -> None:
    """Only rszst captures material edits (ADR-012)."""
    backend = AbmattBackend(tools(tmp_path, *ALL), CancelToken())
    error = outcome(lambda: backend.capture_material_state(archive, tmp_path / "captured"))
    assert isinstance(error, BackendUnsupported), error
    assert (error.backend, error.operation, error.hint) == (
        "abmatt",
        "capture_material_state",
        SET_UP_RSZST,
    )
    assert not (tmp_path / "captured").exists()


def test_a_cancelled_build_starts_no_tool(
    fake_tools_path: Any, archive: Path, tmp_path: Path
) -> None:
    found = {name: where(fake_tools_path.resolve(name)) for name in ALL}
    token = CancelToken()
    token.cancel()
    backend = AbmattBackend(found, token)
    dae = project(tmp_path)
    dest = tmp_path / "new.brres"
    settings = [MaterialSettings("course", "road", translucent=True)]
    specs = [TextureSpec("road", "IA8", 0, dae.parent / "road.png")]
    calls: list[Callable[[], object]] = [
        lambda: backend.import_model(dae, dest, "course", ImportOptions()),
        lambda: backend.apply_material_settings(archive, settings),
        lambda: backend.set_texture_formats(archive, specs),
    ]
    for call in calls:
        error = outcome(call)
        assert isinstance(error, Cancelled), error
    assert fake_tools_path.calls() == []
    assert not dest.exists() and archive.read_bytes() == CONVERTED


# --- the backend a build run gets ----------------------------------------------------------


@pytest.mark.parametrize(
    ("found", "kind"),
    [
        (("rszst",), RszstBackend),
        (("rszst", "abmatt", "wimgt", "wszst"), RszstBackend),
        (("abmatt", "wimgt"), AbmattBackend),
        (("abmatt", "wimgt", "wszst"), AbmattBackend),
    ],
)
def test_a_run_gets_the_backend_choose_backend_picks(
    found: tuple[str, ...], kind: type, tmp_path: Path
) -> None:
    located = tools(tmp_path, *found)
    token = CancelToken()
    backend = outcome(lambda: backend_for(located, token))
    assert type(backend) is kind
    assert isinstance(backend, RszstBackend | AbmattBackend)
    assert (backend.tools, backend.cancel) == (located, token)


@pytest.mark.parametrize("found", [(), ("abmatt",), ("wimgt", "wszst")])
def test_without_either_backends_tools_no_backend_is_made(
    found: tuple[str, ...], tmp_path: Path
) -> None:
    error = outcome(lambda: backend_for(tools(tmp_path, *found), CancelToken()))
    assert isinstance(error, NoBackend), error
