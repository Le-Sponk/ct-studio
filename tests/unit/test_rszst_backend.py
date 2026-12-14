"""The default BRRES backend (P7-T01b): rszst imports and captures, ABMatt edits materials.

Tool runs are scripted (``run_collecting`` replaced) where the recorded fakes cannot answer:
the fake rszst knows no ``--max-mip`` run and the fake ABMatt writes marker files the model
reader cannot read. Refusals and the cancel token go through the real runner and the fakes.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from brres_build import Mat, Mdl, Tex, build

from ctstudio.core.errors import Cancelled, ToolNotFound
from ctstudio.core.formats.brres import ModelInfo, read_brres, read_model
from ctstudio.core.pipelines.brres_backend import (
    SET_UP_ABMATT,
    SET_UP_RSZST,
    BackendUnsupported,
    ImportOptions,
    MaterialSettings,
)
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.tools import abmatt, riistudio
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.spec import ToolSpec
from ctstudio.core.tools.staging import ToolRun

INPUTS = (
    Path(__file__).resolve().parents[1] / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
)
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")
TRANSLUCENT = 0x80000000
pytestmark = pytest.mark.timeout(60)

MODEL, _ = build(
    [Mdl("course", (Mat("road"), Mat("water")), ("p0", "p1"), 30, 10)],
    [Tex("road", images=3), Tex("water", 32, 64)],
)
EDITED, _ = build(
    [Mdl("course", (Mat("road", cull=3), Mat("water", flags=TRANSLUCENT)), ("p0", "p1"), 30, 10)],
    [Tex("road", images=3), Tex("water", 32, 64)],
)
INFO_BEFORE = ">course->road\txlu:0 cull:inside\n>course->water\txlu:0 cull:inside\n"
INFO_AFTER = ">course->road\txlu:0 cull:all\n>course->water\txlu:1 cull:inside\n"


def outcome[T](call: Callable[[], T]) -> T | Exception:
    """What ``call`` returned, or the exception it raised."""
    try:
        return call()
    except Exception as exc:
        return exc


def where(path: Path, launcher: str = "direct") -> ToolLocation:
    return ToolLocation(path, None, "path", "wine" if launcher == "wine" else "direct")


def tools(folder: Path, *names: str) -> dict[str, ToolLocation]:
    """Each tool in its own folder, so a test can tell which one a run was given."""
    return {name: where(folder / name / name) for name in names}


def project(tmp_path: Path) -> Path:
    folder = tmp_path / "export é"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder / "course.dae"


def fake_rszst() -> Any:
    import fake_rszst  # type: ignore[reportMissingImports] - tests/fakes is on sys.path

    return fake_rszst


@dataclass(frozen=True)
class Run:
    cmd: list[object]
    staged: list[str]  # the files in the run's folder
    texts: dict[str, str]  # the command files in it
    env: Mapping[str, str] | None
    cancel: CancelToken | None


class Script:
    """A stand-in for ``run_collecting``: records each run and writes what the tool would."""

    def __init__(self, replies: list[tuple[str, dict[str, bytes]]] | None = None) -> None:
        self.runs: list[Run] = []
        self.replies = replies or []

    def __call__(
        self,
        cmd: list[object],
        cwd: Path,
        *,
        env: Mapping[str, str] | None = None,
        timeout: float,
        cancel: CancelToken | None,
    ) -> ToolRun:
        staged = sorted(p.relative_to(cwd).as_posix() for p in cwd.rglob("*") if p.is_file())
        texts = {p.name: p.read_text(encoding="ascii") for p in cwd.glob("*.txt")}
        self.runs.append(Run(cmd, staged, texts, env, cancel))
        if "import-brres" in cmd:
            (cwd / "out.brres").write_bytes(MODEL)
        if "dump-presets" in cmd:
            (cwd / "presets").mkdir()
            for name in ("road", "water"):
                (cwd / "presets" / f"{name}.rspreset").write_bytes(b"bres" + name.encode())
        stdout = ""
        if self.replies:
            stdout, writes = self.replies.pop(0)
            for name, data in writes.items():
                (cwd / name).write_bytes(data)
        return ToolRun(0, stdout, "")


@pytest.fixture
def rszst_runs(monkeypatch: pytest.MonkeyPatch) -> Script:
    script = Script()
    monkeypatch.setattr(riistudio, "run_collecting", script)
    return script


def test_the_backend_is_rszst_and_needs_rszst(tmp_path: Path) -> None:
    assert RszstBackend(tools(tmp_path, "rszst"), CancelToken()).id == "rszst"
    error = outcome(lambda: RszstBackend(tools(tmp_path, "abmatt", "wimgt"), CancelToken()))
    assert isinstance(error, ToolNotFound), error
    assert (error.user_message, error.hint) == ("RiiStudio CLI was not found.", SET_UP_RSZST)


@pytest.mark.parametrize(
    ("options", "mipmap_args"),
    [
        (ImportOptions(), ["--mipmaps", "--min-mip", "8", "--max-mip", "1"]),
        (ImportOptions(3, 32), ["--mipmaps", "--min-mip", "32", "--max-mip", "4"]),
        (ImportOptions(10, 1), ["--mipmaps", "--min-mip", "1", "--max-mip", "11"]),
    ],
    ids=["none", "three from 32 px", "most"],
)
def test_import_always_sets_the_mipmap_count(
    options: ImportOptions, mipmap_args: list[str], rszst_runs: Script, tmp_path: Path
) -> None:
    """rszst counts ``--max-mip`` with the full-size image (measured 2026-12-14), and its own
    defaults (32 px, 5 images) would apply otherwise."""
    token = CancelToken()
    found = tools(tmp_path, "rszst")
    backend = RszstBackend(found, token)
    dae = project(tmp_path)
    dest = tmp_path / "out" / "course_model.brres"
    info = outcome(lambda: backend.import_model(dae, dest, "course", options))
    assert info == read_brres(MODEL, "course_model.brres")
    assert (tmp_path / "out" / "course_model.brres").read_bytes() == MODEL
    [run] = rszst_runs.runs
    assert run.cmd == [
        found["rszst"].path.resolve(),
        *("import-brres", "model.dae", "out.brres", "--model-name", "course"),
        *mipmap_args,
    ]
    assert run.cancel is token


def test_import_reapplies_captured_edits_from_their_folder(
    rszst_runs: Script, tmp_path: Path
) -> None:
    captured = tmp_path / "captured é"
    captured.mkdir()
    (captured / "road.rspreset").write_bytes(b"bres road")
    backend = RszstBackend(tools(tmp_path, "rszst"), CancelToken())
    options = ImportOptions(material_state=captured)
    done = outcome(
        lambda: backend.import_model(project(tmp_path), tmp_path / "m.brres", "vrcorn", options)
    )
    assert isinstance(done, ModelInfo), done
    [run] = rszst_runs.runs
    cmd = run.cmd
    assert isinstance(cmd, list)
    assert cmd[3:6] == ["out.brres", "--model-name", "vrcorn"]
    assert cmd[-2:] == ["--preset-path", "presets"]
    assert "presets/road.rspreset" in run.staged


def test_import_replaces_the_model_and_keeps_a_backup(rszst_runs: Script, tmp_path: Path) -> None:
    dest = tmp_path / "course_model.brres"
    dest.write_bytes(b"saved in BrawlCrate")
    backend = RszstBackend(tools(tmp_path, "rszst"), CancelToken())
    done = outcome(lambda: backend.import_model(project(tmp_path), dest, "course", ImportOptions()))
    assert isinstance(done, ModelInfo), done
    assert dest.read_bytes() == MODEL
    [backup] = tmp_path.glob("course_model.brres.*.bak")
    assert backup.read_bytes() == b"saved in BrawlCrate"
    assert len(rszst_runs.runs) == 1


def test_a_wine_rszst_is_started_through_wine(
    rszst_runs: Script, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The adapter starts CT Studio's Wine copy as ``wine rszst.exe`` in its own prefix."""
    from ctstudio.core.tools.rszst_setup import wine_environment, wine_executable, wine_root

    root = wine_root(tmp_path / "data")
    exe, wine = wine_executable(root), tmp_path / "bin" / "wine"
    found = {"rszst": where(exe, "wine"), "wine": where(wine)}

    def discover(spec: ToolSpec, **_kw: object) -> ToolLocation | None:
        return found.get(spec.id)

    monkeypatch.setattr(riistudio, "discover", discover)
    backend = RszstBackend({"rszst": found["rszst"]}, CancelToken())
    made = outcome(
        lambda: backend.import_model(
            project(tmp_path), tmp_path / "m.brres", "course", ImportOptions()
        )
    )
    assert isinstance(made, ModelInfo), made
    kept = outcome(lambda: backend.capture_material_state(tmp_path / "m.brres", tmp_path / "c"))
    assert not isinstance(kept, Exception), kept
    assert [run.cmd[:3] for run in rszst_runs.runs] == [
        [wine, exe, "import-brres"],
        [wine, exe, "dump-presets"],
    ]
    assert all(run.env == wine_environment(root) for run in rszst_runs.runs)


def test_inspect_reads_the_archive_without_a_tool(rszst_runs: Script, tmp_path: Path) -> None:
    path = tmp_path / "course_model.brres"
    path.write_bytes(EDITED)
    info = RszstBackend(tools(tmp_path, "rszst"), CancelToken()).inspect(path)
    assert info == read_model(path)
    assert [(m.name, m.translucent, m.cull) for m in info.models[0].materials] == [
        ("road", False, "all"),
        ("water", True, "inside"),
    ]
    assert rszst_runs.runs == []


def test_capture_writes_one_preset_per_material_replacing_old_ones(
    rszst_runs: Script, tmp_path: Path
) -> None:
    model = tmp_path / "course_model.brres"
    model.write_bytes(MODEL)
    folder = tmp_path / "captured"
    folder.mkdir()
    (folder / "road.rspreset").write_bytes(b"bres old capture")
    token = CancelToken()
    found = tools(tmp_path, "rszst")
    written = outcome(lambda: RszstBackend(found, token).capture_material_state(model, folder))
    assert not isinstance(written, Exception), written
    assert written == (folder / "road.rspreset", folder / "water.rspreset")
    assert [p.read_bytes() for p in written] == [b"bresroad", b"breswater"]
    [backup] = folder.glob("road.rspreset.*.bak")
    assert backup.read_bytes() == b"bres old capture"
    [run] = rszst_runs.runs
    assert run.cmd == [found["rszst"].path.resolve(), "dump-presets", "in.brres", "presets"]
    assert run.cancel is token


# --- material settings: ABMatt edits the rszst model ---------------------------------------


@pytest.fixture
def abmatt_runs(monkeypatch: pytest.MonkeyPatch) -> Script:
    script = Script([(INFO_BEFORE, {}), ("Wrote", {"in.brres": EDITED}), (INFO_AFTER, {})])
    monkeypatch.setattr(abmatt, "run_collecting", script)
    return script


def test_material_settings_go_to_abmatt_as_one_command_file(
    abmatt_runs: Script, tmp_path: Path
) -> None:
    model = tmp_path / "course_model.brres"
    model.write_bytes(MODEL)
    token = CancelToken()
    found = tools(tmp_path, "rszst", "abmatt", "wimgt")
    settings = [
        MaterialSettings("course", "water", translucent=True),
        MaterialSettings("course", "road", cull="all"),
        MaterialSettings("course", "road"),  # nothing to set: left as it is
    ]
    info = outcome(lambda: RszstBackend(found, token).apply_material_settings(model, settings))
    assert info == read_brres(EDITED, model.name)
    assert model.read_bytes() == EDITED
    assert len(list(tmp_path.glob("course_model.brres.*.bak"))) == 1
    assert [run.cmd[1:] for run in abmatt_runs.runs] == [
        ["-b", "in.brres", "-c", "info"],
        ["-b", "in.brres", "-f", "edit.txt", "-o"],
        ["-b", "in.brres", "-c", "info"],
    ]
    assert abmatt_runs.runs[1].texts == {
        "edit.txt": "set material xlu:true for ^water$ in model ^course$\n"
        "set material cullmode:all for ^road$ in model ^course$\n"
    }
    for run in abmatt_runs.runs:
        assert run.cmd[0] == found["abmatt"].path.resolve()
        assert run.cancel is token
        env = run.env
        assert isinstance(env, Mapping)
        assert env["PATH"].split(os.pathsep)[0] == str(found["wimgt"].path.parent)


@pytest.mark.parametrize(
    "available",
    [("rszst",), ("rszst", "abmatt"), ("rszst", "wimgt")],
    ids=["neither", "no wimgt", "no abmatt"],
)
def test_without_abmatt_and_wimgt_material_changes_are_refused_first(
    available: tuple[str, ...], abmatt_runs: Script, tmp_path: Path
) -> None:
    model = tmp_path / "course_model.brres"
    model.write_bytes(MODEL)
    backend = RszstBackend(tools(tmp_path, *available), CancelToken())
    settings = [MaterialSettings("course", "water", translucent=True)]
    error = outcome(lambda: backend.apply_material_settings(model, settings))
    assert isinstance(error, BackendUnsupported), error
    assert (error.backend, error.operation, error.hint) == (
        "rszst",
        "apply_material_settings",
        SET_UP_ABMATT,
    )
    assert abmatt_runs.runs == [] and model.read_bytes() == MODEL
    assert not list(tmp_path.glob("*.bak"))


@pytest.mark.parametrize("available", [("rszst",), ("rszst", "abmatt", "wimgt")])
@pytest.mark.parametrize(
    "settings",
    [[], [MaterialSettings("course", "road")]],
    ids=["no settings", "nothing set"],
)
def test_settings_that_set_nothing_run_no_tool(
    available: tuple[str, ...],
    settings: list[MaterialSettings],
    abmatt_runs: Script,
    tmp_path: Path,
) -> None:
    model = tmp_path / "course_model.brres"
    model.write_bytes(MODEL)
    backend = RszstBackend(tools(tmp_path, *available), CancelToken())
    result = outcome(lambda: backend.apply_material_settings(model, settings))
    assert result == read_brres(MODEL, model.name)
    assert abmatt_runs.runs == [] and model.read_bytes() == MODEL


# --- the build's cancel request reaches every tool (real runner, fake tools) ----------------


def _refused(call: Callable[[], object]) -> Cancelled:
    error = outcome(call)
    assert isinstance(error, Cancelled), error
    return error


def test_a_cancelled_build_starts_no_tool(fake_tools_path: Any, tmp_path: Path) -> None:
    fake = fake_rszst()
    found = {name: where(fake_tools_path.resolve(name)) for name in ("rszst", "abmatt", "wimgt")}
    token = CancelToken()
    token.cancel()
    backend = RszstBackend(found, token)
    model = tmp_path / "course_model.brres"
    model.write_bytes(fake.FAKE_BRRES)
    dest = tmp_path / "new.brres"
    _refused(lambda: backend.import_model(project(tmp_path), dest, "course", ImportOptions()))
    settings = [MaterialSettings("course", "road", translucent=True)]
    _refused(lambda: backend.apply_material_settings(model, settings))
    _refused(lambda: backend.capture_material_state(model, tmp_path / "captured"))
    assert fake_tools_path.calls() == []
    assert not dest.exists() and not (tmp_path / "captured").exists()
    assert model.read_bytes() == fake.FAKE_BRRES


def test_capture_through_the_recorded_fake(fake_tools_path: Any, tmp_path: Path) -> None:
    fake = fake_rszst()
    found = {"rszst": where(fake_tools_path.resolve("rszst"))}
    model = tmp_path / "course_model.brres"
    model.write_bytes(fake.FAKE_BRRES)
    written = outcome(
        lambda: RszstBackend(found, CancelToken()).capture_material_state(model, tmp_path / "c")
    )
    assert not isinstance(written, Exception), written
    assert [p.name for p in written] == [f"{m}.rspreset" for m in fake.MATERIALS]
    [call] = fake_tools_path.calls()
    assert call["argv"] == ["dump-presets", "in.brres", "presets"]
