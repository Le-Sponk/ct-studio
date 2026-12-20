"""P7-T05d1: ``rszst optimize`` (the adapter and the backends).

The runs are scripted (``run_collecting`` replaced): the recorded fake rszst has no
``optimize`` recordings, and what the real tool does is measured by
tests/integration/test_rszst_optimize_real.py. A cancelled build goes through the real runner.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest
from brres_build import Mat, Mdl, Tex, build

from ctstudio.core.errors import Cancelled
from ctstudio.core.formats.brres import ModelInfo, read_model
from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.brres_backend import SET_UP_RSZST, BackendUnsupported
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.tools import riistudio
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.riistudio import RiiStudioError, optimize
from ctstudio.core.tools.staging import ToolRun

pytestmark = pytest.mark.timeout(60)

BEFORE, _ = build([Mdl("course", (Mat("road"),), facepoints=30)], [Tex("road")])
AFTER, _ = build([Mdl("course", (Mat("road"),), facepoints=24)], [Tex("road")])


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


class Script:
    """A stand-in for ``run_collecting``: records each run and writes ``writes``."""

    def __init__(self, exit_code: int = 0, writes: bytes | None = AFTER) -> None:
        self.exit_code, self.writes = exit_code, writes
        self.runs: list[tuple[list[object], list[str], bytes, CancelToken | None]] = []

    def __call__(
        self,
        cmd: list[object],
        cwd: Path,
        *,
        env: Mapping[str, str] | None = None,
        timeout: float,
        cancel: CancelToken | None,
    ) -> ToolRun:
        staged = sorted(p.name for p in cwd.iterdir())
        self.runs.append((cmd, staged, (cwd / "in.brres").read_bytes(), cancel))
        if self.writes is not None:
            (cwd / "out.brres").write_bytes(self.writes)
        return ToolRun(self.exit_code, "", "Optimizing BRRES" if self.exit_code else "")


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> Script:
    made = Script()
    monkeypatch.setattr(riistudio, "run_collecting", made)
    return made


def model(tmp_path: Path) -> Path:
    folder = tmp_path / "stage é"
    folder.mkdir()
    path = folder / "course_model.brres"
    path.write_bytes(BEFORE)
    return path


def test_the_adapter_runs_bare_ascii_names_and_delivers(script: Script, tmp_path: Path) -> None:
    source = model(tmp_path)
    exe = tmp_path / "rszst.exe"
    out = source.with_name("optimised ü.brres")
    token = CancelToken()
    done = outcome(lambda: optimize(source, out, executable=exe, cancel=token))
    assert done == out.resolve(), done
    assert out.read_bytes() == AFTER and source.read_bytes() == BEFORE
    [(cmd, staged, given, cancel)] = script.runs
    assert cmd == [exe.resolve(), "optimize", "in.brres", "out.brres"]  # always an output name
    assert staged == ["in.brres"] and given == BEFORE and cancel is token


def test_in_place_needs_overwrite_and_keeps_a_backup(script: Script, tmp_path: Path) -> None:
    source = model(tmp_path)
    refused = outcome(lambda: optimize(source, source, executable=tmp_path / "rszst.exe"))
    assert isinstance(refused, RiiStudioError) and "already exists" in str(refused)
    assert script.runs == [] and source.read_bytes() == BEFORE  # refused before running
    done = outcome(lambda: optimize(source, source, overwrite=True, executable=tmp_path / "r"))
    assert done == source.resolve(), done
    assert source.read_bytes() == AFTER
    [backup] = source.parent.glob("course_model.brres.*.bak")
    assert backup.read_bytes() == BEFORE


@pytest.mark.parametrize(
    ("exit_code", "writes", "reason"),
    [
        (-1, None, "rszst exited -1"),  # an ABMatt conversion (measured: exit -1)
        (0, None, "wrote no valid out.brres"),
        (0, b"not a brres", "wrote no valid out.brres"),
    ],
)
def test_a_failed_run_delivers_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, exit_code: int, writes: bytes | None,
    reason: str,
) -> None:  # fmt: skip
    monkeypatch.setattr(riistudio, "run_collecting", Script(exit_code, writes))
    source = model(tmp_path)
    error = outcome(lambda: optimize(source, source, overwrite=True, executable=tmp_path / "r"))
    assert isinstance(error, RiiStudioError) and reason in str(error), error
    assert error.exit_code == exit_code
    assert source.read_bytes() == BEFORE and list(source.parent.glob("*.bak")) == []


def where(path: Path, launcher: str = "direct") -> ToolLocation:
    return ToolLocation(path, None, "path", "wine" if launcher == "wine" else "direct")


def test_the_rszst_backend_optimises_in_place(script: Script, tmp_path: Path) -> None:
    source = model(tmp_path)
    exe = tmp_path / "rszst" / "rszst.exe"
    token = CancelToken()
    info = outcome(lambda: RszstBackend({"rszst": where(exe)}, token).optimize(source))
    assert isinstance(info, ModelInfo), info
    assert info == read_model(source) and info.models[0].facepoints == 24
    [(cmd, _staged, given, cancel)] = script.runs
    assert cmd[0] == exe.resolve() and given == BEFORE and cancel is token
    [backup] = source.parent.glob("*.bak")
    assert backup.read_bytes() == BEFORE


def test_a_wine_rszst_is_left_to_the_adapter(
    script: Script, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[Path | None] = []

    def command(configured: Path | None) -> tuple[list[str | Path], None]:
        started.append(configured)
        return [tmp_path / "wine", tmp_path / "rszst.exe"], None

    monkeypatch.setattr(riistudio, "_command", command)
    found = {"rszst": where(tmp_path / "rszst.exe", "wine")}
    info = outcome(lambda: RszstBackend(found, CancelToken()).optimize(model(tmp_path)))
    assert isinstance(info, ModelInfo), info
    assert started == [None]  # not started directly: the adapter runs it through Wine


def test_abmatt_cannot_optimise(script: Script, tmp_path: Path) -> None:
    source = model(tmp_path)
    found = {name: where(tmp_path / name) for name in ("abmatt", "wimgt", "rszst")}
    error = outcome(lambda: AbmattBackend(found, CancelToken()).optimize(source))
    assert isinstance(error, BackendUnsupported), error
    assert (error.backend, error.operation) == ("abmatt", "optimize")
    assert str(error).startswith("The ABMatt model backend cannot optimise the model for the game")
    assert error.hint == SET_UP_RSZST
    assert script.runs == [] and source.read_bytes() == BEFORE


def test_a_cancelled_build_starts_no_tool(fake_tools_path: Any, tmp_path: Path) -> None:
    token = CancelToken()
    token.cancel()
    found = {"rszst": where(fake_tools_path.resolve("rszst"))}
    source = model(tmp_path)
    error = outcome(lambda: RszstBackend(found, token).optimize(source))
    assert isinstance(error, Cancelled), error
    assert fake_tools_path.calls() == [] and source.read_bytes() == BEFORE
