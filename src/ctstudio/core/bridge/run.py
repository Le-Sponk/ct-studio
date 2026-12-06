"""Run one bridge job: write ``job.json``, start headless Blender on it, read what it left.

The Blender side is ``blender_bridge/run_job.py`` (docs/dev/BRIDGE.md). Writing the job deletes
the previous run's result files, so whatever is read afterwards is this run's. Outcomes:

* exit 0 and ``export_manifest.json`` -> the typed :class:`ExportManifest` (an inspection
  job, :func:`run_inspection`: ``inspection.json`` -> :class:`Inspection`);
* exit 3 (``run_job.py`` stopped) and ``error.json`` -> :class:`BridgeRunError` holding the
  typed :class:`BridgeFailure`;
* a result file that is missing or damaged -> :class:`BridgeRunError` without a failure;
* any other exit (Blender could not open the ``.blend``, crashed, was killed) -> the adapter's
  own ``BlenderError``; ``ToolNotFound``, ``ToolTimedOut`` and ``Cancelled`` pass through.

The add-on starts Wiimm's tools and ABMatt by name, and factory startup ignores its tool
settings, so their folders go first on Blender's ``PATH``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from ctstudio.core.bridge.files import ERROR_NAME, INSPECTION_NAME, MANIFEST_NAME, BridgeFileError
from ctstudio.core.bridge.inspection import Inspection, read_inspection
from ctstudio.core.bridge.job import Job, write_job
from ctstudio.core.bridge.result import (
    BridgeFailure,
    ExportManifest,
    Stage,
    read_failure,
    read_manifest,
)
from ctstudio.core.errors import CTStudioError
from ctstudio.core.tools.blender import BlenderError, run_script
from ctstudio.core.tools.discovery import discover
from ctstudio.core.tools.process import CancelToken, LineCallback
from ctstudio.core.tools.registry import TOOL_BY_ID

RUN_JOB = Path(__file__).resolve().parents[2] / "blender_bridge" / "run_job.py"
BRIDGE_FAILED = 3  # run_job.py wrote error.json (blender_bridge/runner.py)
PATH_TOOLS = ("wszst", "abmatt")  # the add-on starts these, and their neighbours, by name
_RESULT_HINT = "Try again. If it happens again, use Copy details and report it."
# What the user can do depends on where the run stopped; job, blend and preview problems are
# CT Studio's own (the job it wrote, the .blend it opened, a preview not built yet).
FAILURE_HINTS: Mapping[Stage, str] = {
    "export": "Fix what the message names in the .blend or the export settings, then try again.",
    "addon": "Check that the Blender add-on folder is complete and that Blender is 4.5 or newer "
    "(5.2 is recommended), then try again.",
    "blend": _RESULT_HINT,
    "job": _RESULT_HINT,
    "preview": _RESULT_HINT,
    "inspect": _RESULT_HINT,
}


class BridgeRunError(CTStudioError):
    """The Blender export ended without a manifest.

    ``failure`` is what ``error.json`` said when the bridge stopped on a problem it could
    name; it is None when the run left no readable result file.
    """

    def __init__(
        self,
        message: str,
        *,
        hint: str,
        failure: BridgeFailure | None = None,
        exit_code: int | None = None,
        details: str = "",
    ) -> None:
        self.failure = failure
        self.exit_code = exit_code
        super().__init__(message, hint=hint, details=details or None)


def bridge_tool_dirs() -> tuple[Path, ...]:
    """The folders of Wiimm's tools and ABMatt, found as doctor finds them.

    A tool that is not found is left out: the add-on then names the export that needed it.
    """
    found = (discover(TOOL_BY_ID[tool], include_dev=True) for tool in PATH_TOOLS)
    folders = (where.path.parent for where in found if where and where.launcher == "direct")
    return tuple(dict.fromkeys(folders))


def run_job(
    job: Job,
    *,
    executable: Path | None = None,
    tool_dirs: Sequence[Path] | None = None,
    timeout: float = 600,
    cancel: CancelToken | None = None,
    log_path: Path | None = None,
    on_line: LineCallback | None = None,
) -> ExportManifest:
    """Run ``job`` in headless Blender and return its manifest (see the module text)."""
    if job.inspect:
        raise ValueError("an inspection job is run with run_inspection")
    _launch(
        job,
        executable=executable,
        tool_dirs=tool_dirs,
        timeout=timeout,
        cancel=cancel,
        log_path=log_path,
        on_line=on_line,
    )
    return _manifest(job.out_dir / MANIFEST_NAME)


def run_inspection(
    job: Job,
    *,
    executable: Path | None = None,
    timeout: float = 120,
    cancel: CancelToken | None = None,
    log_path: Path | None = None,
) -> Inspection:
    """Run the inspection job ``job`` (``job.inspect``) and return what it found."""
    if not job.inspect:
        raise ValueError("run_inspection needs a job with inspect set")
    _launch(
        job, executable=executable, tool_dirs=(), timeout=timeout, cancel=cancel, log_path=log_path
    )
    path = job.out_dir / INSPECTION_NAME
    try:
        return read_inspection(path)
    except BridgeFileError as exc:
        raise BridgeRunError(
            "Blender finished inspecting the .blend without a readable inspection.json.",
            hint=_RESULT_HINT,
            exit_code=0,
            details=str(exc),
        ) from exc


def _launch(
    job: Job,
    *,
    executable: Path | None,
    tool_dirs: Sequence[Path] | None,
    timeout: float,
    cancel: CancelToken | None,
    log_path: Path | None,
    on_line: LineCallback | None = None,
) -> None:
    """Write ``job`` and run it in Blender; a run the bridge stopped -> :class:`BridgeRunError`."""
    path = write_job(job)
    try:
        run_script(
            job.blend,
            RUN_JOB,
            [str(path)],
            timeout=timeout,
            executable=executable,
            tool_dirs=bridge_tool_dirs() if tool_dirs is None else tool_dirs,
            cancel=cancel,
            log_path=log_path,
            on_line=on_line,
        )
    except BlenderError as exc:
        if exc.exit_code != BRIDGE_FAILED:
            raise
        raise _stopped(job.out_dir / ERROR_NAME, exc) from exc


def _stopped(path: Path, exc: BlenderError) -> BridgeRunError:
    try:
        failure = read_failure(path)
    except BridgeFileError as unreadable:
        return BridgeRunError(
            "Blender ended the export (exit 3) without writing a readable error.json.",
            hint=_RESULT_HINT,
            exit_code=exc.exit_code,
            details="\n".join(filter(None, (str(unreadable), exc.details))),
        )
    return BridgeRunError(
        failure.message,  # run_job.py's own sentence names the step that stopped
        hint=FAILURE_HINTS[failure.stage],
        failure=failure,
        exit_code=exc.exit_code,
        details="\n".join(filter(None, (failure.details, *failure.reports))),
    )


def _manifest(path: Path) -> ExportManifest:
    try:
        return read_manifest(path)
    except BridgeFileError as exc:
        raise BridgeRunError(
            "Blender finished the export without a readable export_manifest.json.",
            hint=_RESULT_HINT,
            exit_code=0,
            details=str(exc),
        ) from exc
