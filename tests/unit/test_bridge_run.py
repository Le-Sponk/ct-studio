"""P6-T01c: launching a bridge job from core (``core/bridge/run.py``).

Blender is replaced at the adapter (``run_script``) by a stand-in that does what
``run_job.py`` would: write the manifest, write ``error.json`` and exit 3, crash with no result
file, or write a damaged file. The real run is ``tests/integration/test_bridge_run_blender.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import ctstudio.blender_bridge.runner as bridge_runner
from ctstudio.core.bridge import files as bridge_files
from ctstudio.core.bridge import run as bridge_run
from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.bridge.job import ExportKind, ExportRequest, Job, JobError
from ctstudio.core.bridge.result import (
    STAGES,
    BridgeFailure,
    ExportManifest,
    ExportResult,
    Stage,
    write_failure,
    write_manifest,
)
from ctstudio.core.bridge.run import BridgeRunError, bridge_tool_dirs, run_job
from ctstudio.core.errors import Cancelled, ToolNotFound
from ctstudio.core.tools.blender import BlenderError
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken, RunResult, Stream
from ctstudio.core.tools.registry import ToolSpec

MANIFEST = ExportManifest(
    "5.2.2", "1.12.0", "ffa905f", (ExportResult("kcl", "course.kcl", 5, 292, 0.01),), 1.5
)
FAILURE = BridgeFailure(
    "export",
    "The KCL export failed: No mesh objects matched.",
    "kcl",
    "Traceback ...",
    ("Could not export. Output file would be empty.",),
)
Outcome = Callable[[Path], None]  # what the stand-in does with the run's output folder


@dataclass
class FakeBlender:
    """Stands in for ``run_script``; records each call and acts out one outcome."""

    outcome: Outcome
    calls: list[dict[str, object]] = field(default_factory=list[dict[str, object]])

    def __call__(
        self, blend: Path | None, script: Path, args: Sequence[str] = (), **kwargs: object
    ) -> RunResult:
        job_path = Path(args[0])
        self.calls.append(
            {
                "blend": blend,
                "script": script,
                "args": list(args),
                "job": job_path.read_text(encoding="utf-8"),
                **kwargs,
            }
        )
        self.outcome(job_path.parent)
        return RunResult(0, 0.1, "", "", None)


def blender_exit(code: int, details: str = "Blender's own output") -> Outcome:
    def act(_out: Path) -> None:
        raise BlenderError(
            bridge_run.RUN_JOB, f"blender exited {code}", exit_code=code, details=details
        )

    return act


def manifest(out: Path) -> None:
    write_manifest(out / "export_manifest.json", MANIFEST)


def stopped(out: Path) -> None:
    write_failure(out / "error.json", FAILURE)
    blender_exit(3)(out)


@pytest.fixture
def job(tmp_path: Path) -> Job:
    out = tmp_path / "exports"
    out.mkdir()
    (tmp_path / "course.blend").write_bytes(b"BLENDER")
    return Job(
        tmp_path / "course.blend",
        out,
        tmp_path / "addon",
        "ffa905f",
        (ExportRequest("kcl", "course.kcl", "KCL"),),
    )


def install(monkeypatch: pytest.MonkeyPatch, outcome: Outcome) -> FakeBlender:
    fake = FakeBlender(outcome)
    monkeypatch.setattr(bridge_run, "run_script", fake)
    return fake


def refusal(call: Callable[[], object]) -> BaseException:
    """The exception ``call`` raised; a return value fails the test's own assert."""
    try:
        value = call()
    except BaseException as exc:  # the test asserts its exact type
        return exc
    raise AssertionError(f"expected a refusal, got {value!r}")


def test_a_run_writes_the_job_starts_blender_on_it_and_returns_the_manifest(
    job: Job, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = install(monkeypatch, manifest)
    cancel = CancelToken()
    lines: list[tuple[Stream, str]] = []

    def on_line(stream: Stream, line: str) -> None:
        lines.append((stream, line))

    got = run_job(
        job,
        executable=tmp_path / "blender.exe",
        tool_dirs=[tmp_path / "wiimm", tmp_path / "abmatt"],
        timeout=42,
        cancel=cancel,
        log_path=tmp_path / "blender.log",
        on_line=on_line,
    )
    assert got == MANIFEST
    [call] = fake.calls
    job_file = job.out_dir / "job.json"
    assert call == {
        "blend": job.blend,
        "script": bridge_run.RUN_JOB,
        "args": [str(job_file)],
        "job": job_file.read_text(encoding="utf-8"),
        "timeout": 42,
        "executable": tmp_path / "blender.exe",
        "tool_dirs": [tmp_path / "wiimm", tmp_path / "abmatt"],
        "cancel": cancel,
        "log_path": tmp_path / "blender.log",
        "on_line": on_line,
    }
    assert '"blend"' in str(call["job"]), "the job was written before Blender started"


def test_the_script_and_exit_code_are_the_bridges_own() -> None:
    assert bridge_run.RUN_JOB.is_file()
    assert bridge_run.RUN_JOB.parent == Path(bridge_runner.__file__).resolve().parent
    assert bridge_run.BRIDGE_FAILED == bridge_runner.BRIDGE_FAILED
    # P6-GATE: one definition (core/bridge/files.py) with the values BRIDGE.md documents
    assert (bridge_files.BRIDGE_FAILED, bridge_files.USAGE) == (3, 2)


def test_without_tool_folders_wiimm_and_abmatt_are_found(
    job: Job, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = install(monkeypatch, manifest)
    monkeypatch.setattr(bridge_run, "bridge_tool_dirs", lambda: (tmp_path / "found",))
    run_job(job)
    assert fake.calls[0]["tool_dirs"] == (tmp_path / "found",)
    assert fake.calls[0]["executable"] is None and fake.calls[0]["timeout"] == 600


def test_the_tool_folders_are_where_wszst_and_abmatt_were_found(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    wiimm, abmatt = tmp_path / "wiimm" / "bin", tmp_path / "abmatt" / "bin"
    places = {
        "wszst": ToolLocation(wiimm / "wszst.exe", None, "dev", "direct"),
        "abmatt": ToolLocation(abmatt / "abmatt.exe", None, "path", "direct"),
    }
    asked: list[tuple[str, bool]] = []

    def discover(spec: ToolSpec, *, include_dev: bool = False) -> ToolLocation | None:
        name = spec.id
        asked.append((name, include_dev))
        return places.get(name)

    monkeypatch.setattr(bridge_run, "discover", discover)
    assert bridge_tool_dirs() == (wiimm, abmatt)
    assert asked == [("wszst", True), ("abmatt", True)]
    places["abmatt"] = ToolLocation(wiimm / "abmatt.exe", None, "dev", "direct")
    assert bridge_tool_dirs() == (wiimm,), "one folder once"
    del places["wszst"]
    places["abmatt"] = ToolLocation(abmatt / "abmatt", None, "path", "flatpak")
    assert bridge_tool_dirs() == (), "missing or not started directly: left out"


def test_error_json_becomes_the_typed_failure(job: Job, monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, stopped)
    error = refusal(lambda: run_job(job, tool_dirs=()))
    assert type(error) is BridgeRunError
    assert (error.failure, error.exit_code) == (FAILURE, 3)
    assert error.user_message == "The KCL export failed: No mesh objects matched."
    assert error.hint == (
        "Fix what the message names in the .blend or the export settings, then try again."
    )
    assert error.details == "Traceback ...\nCould not export. Output file would be empty."
    assert isinstance(error.__cause__, BlenderError)


@pytest.mark.parametrize(
    ("stage", "kind", "hint"),
    [
        ("export", "kcl", "Fix what the message names in the .blend or the export settings,"),
        ("addon", None, "Check that the Blender add-on folder is complete and that Blender is 4.5"),
        ("blend", None, "Try again. If it happens again, use Copy details and report it."),
        ("job", None, "Try again. If it happens again, use Copy details and report it."),
        ("preview", None, "Try again. If it happens again, use Copy details and report it."),
    ],
)
def test_the_hint_depends_on_where_the_run_stopped(
    job: Job, monkeypatch: pytest.MonkeyPatch, stage: Stage, kind: ExportKind | None, hint: str
) -> None:
    def act(out: Path) -> None:
        write_failure(out / "error.json", BridgeFailure(stage, "It stopped.", kind))
        blender_exit(3)(out)

    install(monkeypatch, act)
    error = refusal(lambda: run_job(job, tool_dirs=()))
    assert type(error) is BridgeRunError and error.user_message == "It stopped."
    assert error.hint is not None and error.hint.startswith(hint)
    assert set(bridge_run.FAILURE_HINTS) == set(STAGES), "every stage has its own hint"


@pytest.mark.parametrize("damage", [None, "not json"])
def test_exit_3_without_a_readable_error_json_says_so(
    job: Job, monkeypatch: pytest.MonkeyPatch, damage: str | None
) -> None:
    def act(out: Path) -> None:
        if damage is not None:
            (out / "error.json").write_text(damage, encoding="utf-8")
        blender_exit(3)(out)

    install(monkeypatch, act)
    error = refusal(lambda: run_job(job, tool_dirs=()))
    assert type(error) is BridgeRunError
    assert (error.failure, error.exit_code) == (None, 3)
    assert error.user_message == (
        "Blender ended the export (exit 3) without writing a readable error.json."
    )
    assert error.hint == "Try again. If it happens again, use Copy details and report it."
    reason = "the file is missing" if damage is None else "it is not valid JSON"
    assert error.details is not None and reason in error.details
    assert error.details.endswith("Blender's own output")


@pytest.mark.parametrize("code", [1, 2, -11, 113])
def test_a_crash_with_no_result_file_is_blenders_own_error(
    job: Job, monkeypatch: pytest.MonkeyPatch, code: int
) -> None:
    write_manifest(job.out_dir / "export_manifest.json", MANIFEST)  # an older run's
    install(monkeypatch, blender_exit(code))
    error = refusal(lambda: run_job(job, tool_dirs=()))
    assert type(error) is BlenderError and error.exit_code == code
    assert not (job.out_dir / "export_manifest.json").exists(), "the old result was removed"


@pytest.mark.parametrize("damage", [None, "{}", '{"format": "ctstudio-bridge-manifest"}'])
def test_exit_0_without_a_readable_manifest_is_a_typed_error(
    job: Job, monkeypatch: pytest.MonkeyPatch, damage: str | None
) -> None:
    write_manifest(job.out_dir / "export_manifest.json", MANIFEST)  # an older run's

    def act(out: Path) -> None:
        if damage is not None:
            (out / "export_manifest.json").write_text(damage, encoding="utf-8")

    install(monkeypatch, act)
    error = refusal(lambda: run_job(job, tool_dirs=()))
    assert type(error) is BridgeRunError
    assert (error.failure, error.exit_code) == (None, 0)
    assert error.user_message == (
        "Blender finished the export without a readable export_manifest.json."
    )
    assert error.details is not None and "export_manifest.json" in error.details
    assert isinstance(error.__cause__, BridgeFileError)


def test_a_job_that_cannot_run_never_starts_blender(
    job: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = install(monkeypatch, manifest)
    bad = Job(job.blend, job.out_dir, job.addon_dir, " ", job.exports)
    assert type(refusal(lambda: run_job(bad, tool_dirs=()))) is JobError
    assert fake.calls == [] and not (job.out_dir / "job.json").exists()


@pytest.mark.parametrize("raised", [ToolNotFound("blender"), Cancelled("blender")])
def test_the_adapters_other_errors_pass_through(
    job: Job, monkeypatch: pytest.MonkeyPatch, raised: Exception
) -> None:
    def act(_out: Path) -> None:
        raise raised

    install(monkeypatch, act)
    assert refusal(lambda: run_job(job, tool_dirs=())) is raised
