"""The bridge run inside Blender, without ``bpy`` (docs/dev/BRIDGE.md).

Reads ``job.json``, checks the job against the opened ``.blend``, loads the add-on, runs each
export through a :class:`Scene` and writes ``export_manifest.json`` (an inspection job:
``inspection.json``), or stops at the first failure and writes ``error.json`` naming where it
stopped. Everything Blender-specific is
behind :class:`Scene` (``blender_scene.py``), so this file is tested with a stand-in.
"""

from __future__ import annotations

import hashlib
import math
import sys
import time
import traceback
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol, cast

from ctstudio.blender_bridge.preview_mesh import PreviewData, write_preview
from ctstudio.core.bridge.files import (
    ERROR_NAME,
    INSPECTION_NAME,
    JOB_NAME,
    MANIFEST_NAME,
    BridgeFileError,
)
from ctstudio.core.bridge.inspection import (
    InspectedScene,
    Inspection,
    scene_problem,
    write_inspection,
)
from ctstudio.core.bridge.job import ExportKind, ExportRequest, Job, plain_name, read_job
from ctstudio.core.bridge.result import (
    BridgeFailure,
    ExportManifest,
    ExportResult,
    Stage,
    absolute_path,
    write_failure,
    write_manifest,
)
from ctstudio.core.bridge.scene_checks import SceneChecks

BRIDGE_FAILED = 3  # error.json was written
USAGE = 2  # no job path given; nothing written
LABELS: Mapping[ExportKind, str] = {
    "kcl": "KCL",
    "dae": "Collada",
    "obj": "OBJ",
    "minimap": "minimap",
}
# One level per report, such as "WARNING" or "ERROR_INVALID_INPUT": blender_scene turns
# Blender's set of report types into one Report per type.
Report = tuple[str, str]


@dataclass(frozen=True)
class Exported:
    """One export as the add-on reported it: its result dictionary and its reports, plus what
    the scene measured itself (``checks``, P6-T04b)."""

    result: Mapping[str, object]
    reports: tuple[Report, ...] = ()
    checks: SceneChecks = field(default_factory=SceneChecks)


class Scene(Protocol):
    """The Blender side of a run."""

    def opened_blend(self) -> Path | None: ...
    def blender_version(self) -> str: ...
    def load_addon(self, addon_dir: Path) -> str:
        """Register the add-on and return its version."""
        ...

    def option_names(self, kind: ExportKind) -> frozenset[str]: ...
    def export(self, request: ExportRequest, path: Path) -> Exported:
        """Run one export into ``path``; exceptions propagate (a failure with the traceback).

        For ``obj`` (``export_scene.objkcl`` returns only FINISHED) the scene builds the
        result itself: ``ok`` true and ``objects``/``triangles`` counted from what it selected.
        """
        ...

    def preview(self, course: ExportRequest | None) -> PreviewData:
        """The preview of the course model: what the ``dae`` export ``course`` exports (with
        its collection and scale), or with no such export, what a default one would."""
        ...

    def inspect(self) -> InspectedScene:
        """The scene's meshes and collections, KCL flags read with the add-on's own rule."""
        ...

    def images(self) -> tuple[str, ...]:
        """The image files the ``.blend`` uses from disk (not packed), as Blender finds them."""
        ...


class _Stopped(Exception):
    def __init__(self, failure: BridgeFailure) -> None:
        super().__init__(failure.message)
        self.failure = failure


@contextmanager
def _stage(stage: Stage, message: str, request: ExportRequest | None = None) -> Generator[None]:
    """Turn anything raised inside into a failure at ``stage``: ``message: <exception>.``"""
    try:
        yield
    except _Stopped:
        raise
    except Exception as exc:
        reason = _sentence(str(exc), type(exc).__name__)
        failure = BridgeFailure(
            stage,
            f"{message}: {reason}.",
            None if request is None else request.kind,
            traceback.format_exc(),
            file=None if request is None else request.file,
        )
        raise _Stopped(failure) from exc


_TRACEBACK = "Traceback (most recent call last):"


def _sentence(text: str, fallback: str) -> str:
    """The first line of ``text`` without its final full stops or colon, or ``fallback``.

    When that line starts a Python traceback (``bpy.ops`` wraps an operator's exception as
    ``Error: Python: Traceback ...``), the exception's own line is used instead.
    """
    lines = [line for line in text.strip().splitlines() if line.strip()]
    if lines and lines[0].endswith(_TRACEBACK):
        lines = _exception_line(lines) or lines
    first = lines[0].strip().rstrip(".:") if lines else ""
    return first or fallback


def _exception_line(lines: list[str]) -> list[str]:
    """The traceback's last unindented line other than Blender's ``location:`` line."""
    named = [line for line in lines[1:] if not line[0].isspace()]
    return [line for line in named if not line.startswith("location:")][-1:]


def guarded_checks(measure: Callable[[], SceneChecks]) -> SceneChecks:
    """``measure()``, the scene checks of a finished export (P6-T04b). When it raises, the
    traceback goes to Blender's output (the build's Blender log) and the checks only say why
    they are missing: a good export is not failed by its checks."""
    try:
        return measure()
    except Exception as exc:
        traceback.print_exc()
        return SceneChecks(unchecked=_sentence(str(exc), type(exc).__name__))


def run_job(job_path: Path, scene: Scene, clock: Callable[[], float] = time.monotonic) -> int:
    """Run the job in ``job_path``; write the manifest (0) or ``error.json`` (BRIDGE_FAILED)."""
    folder = job_path.parent
    try:
        result = _run(job_path, scene, clock)
    except _Stopped as stopped:
        write_failure(folder / ERROR_NAME, stopped.failure)
        return BRIDGE_FAILED
    if isinstance(result, Inspection):
        write_inspection(folder / INSPECTION_NAME, result)
    else:
        write_manifest(folder / MANIFEST_NAME, result)
    return 0


def _run(job_path: Path, scene: Scene, clock: Callable[[], float]) -> ExportManifest | Inspection:
    started = clock()
    job = _read(job_path)
    _check_blend(job, scene.opened_blend())
    with _stage("addon", "Blender's version could not be read"):
        blender_version = scene.blender_version()
    try:
        return _run_in(job, scene, clock, started, blender_version)
    except _Stopped as stopped:  # core judges whether this Blender is supported
        failure = replace(stopped.failure, blender_version=blender_version)
        raise _Stopped(failure) from stopped


def _run_in(
    job: Job, scene: Scene, clock: Callable[[], float], started: float, blender_version: str
) -> ExportManifest | Inspection:
    """The run after Blender's version was read: add-on, then inspection or exports."""
    with _stage("addon", f"The Blender add-on could not be loaded from {job.addon_dir}"):
        addon_version = scene.load_addon(job.addon_dir)
    if job.inspect:
        found = _inspect(scene)
        seconds = clock() - started
        return Inspection(blender_version, addon_version, job.addon_commit, seconds, found)
    results = tuple(_export(job, request, scene, clock) for request in job.exports)
    with _stage("blend", "The image files of the .blend could not be listed"):
        images = tuple(sorted({image for image in scene.images() if absolute_path(image)}))
    return ExportManifest(
        blender_version=blender_version,
        addon_version=addon_version,
        addon_commit=job.addon_commit,
        exports=results,
        seconds=clock() - started,
        preview=_preview(job, scene) if job.preview else None,
        images=images,
    )


def _inspect(scene: Scene) -> InspectedScene:
    with _stage("inspect", "The .blend could not be inspected"):
        found = scene.inspect()
        problem = scene_problem(found)
        if problem is not None:
            raise ValueError(f"the inspection is inconsistent: {problem}")
    return found


def _preview(job: Job, scene: Scene) -> str:
    """Write the preview mesh and return its file name."""
    course = next((request for request in job.exports if request.kind == "dae"), None)
    with _stage("preview", "The preview mesh could not be written"):
        name = write_preview(job.out_dir, scene.preview(course))
    return name


def _read(job_path: Path) -> Job:
    try:
        job = read_job(job_path)
    except BridgeFileError as exc:
        raise _Stopped(BridgeFailure("job", exc.user_message, details=exc.details or "")) from exc
    if not _same_file(job.out_dir, job_path.parent):
        message = f"The job's output folder {job.out_dir} is not its own folder {job_path.parent}."
        raise _Stopped(BridgeFailure("job", message))
    return job


def _check_blend(job: Job, opened: Path | None) -> None:
    if opened is None or not _same_file(opened, job.blend):
        shown = "no .blend file" if opened is None else str(opened)
        message = f"Blender opened {shown}, but the job is for {job.blend}."
        raise _Stopped(BridgeFailure("blend", message))


def _same_file(first: Path, second: Path) -> bool:
    try:
        return first.samefile(second)
    except (OSError, ValueError):  # ValueError: a NUL character in the path
        return False


def _export(
    job: Job, request: ExportRequest, scene: Scene, clock: Callable[[], float]
) -> ExportResult:
    label = LABELS[request.kind]
    with _stage("export", f"The {label} export failed", request):
        unknown = sorted(set(request.options) - scene.option_names(request.kind))
        if unknown:
            message = f"The add-on's {label} export has no option named {', '.join(unknown)}."
            raise _Stopped(BridgeFailure("export", message, request.kind, file=request.file))
        started = clock()
        path = job.out_dir / request.file
        exported = scene.export(request, path)
        _check_success(request, exported, path)
        result = _result(request, exported, clock() - started)
        digests = {name: _sha256(job.out_dir / name) for name in result.textures}
        return replace(result, texture_sha256={k: v for k, v in digests.items() if v})


def _sha256(path: Path) -> str:
    """The file's SHA-256 in lowercase hex; empty when there is no such file."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return ""


def _check_success(request: ExportRequest, exported: Exported, path: Path) -> None:
    label = LABELS[request.kind]
    if exported.result.get("ok") is not True:
        error = str(exported.result.get("error") or "").strip()
        reason = _sentence(error, "the add-on gave no reason")
        errors = tuple(text for level, text in exported.reports if level.startswith("ERROR"))
        failure = BridgeFailure(
            "export",
            f"The {label} export failed: {reason}.",
            request.kind,
            details=error if "\n" in error else "",
            reports=errors,
            file=request.file,
        )
        raise _Stopped(failure)
    if not path.is_file():
        message = f"The {label} export reported success but wrote no {request.file}."
        raise _Stopped(BridgeFailure("export", message, request.kind, file=request.file))


def _result(request: ExportRequest, exported: Exported, seconds: float) -> ExportResult:
    raw = exported.result
    method = raw.get("method")
    textures = _texts(raw, "textures")
    odd = [name for name in textures if not plain_name(name)]
    if odd:
        names = ", ".join(repr(name) for name in odd)
        raise ValueError(
            f"the add-on returned texture names that are not plain file names: {names}"
        )
    return ExportResult(
        kind=request.kind,
        file=request.file,
        objects=_count(raw, "objects"),
        triangles=_count(raw, "triangles"),
        seconds=seconds,
        skipped_objects=_texts(raw, "skipped_objects"),
        textures=textures,
        extent=_extent(raw.get("extent")),
        method=method if isinstance(method, str) else None,
        warnings=tuple(text for level, text in exported.reports if level == "WARNING"),
        checks=exported.checks,
    )


def _count(raw: Mapping[str, object], key: str) -> int:
    value = raw.get(key)
    if type(value) is not int or value < 0:
        raise ValueError(f"the add-on returned {value!r} for {key}")
    return value


def _sequence(value: object) -> list[object] | None:
    return list(cast(Sequence[object], value)) if isinstance(value, list | tuple) else None


def _texts(raw: Mapping[str, object], key: str) -> tuple[str, ...]:
    items = _sequence(raw.get(key) or ())
    if items is None or not all(isinstance(item, str) for item in items):
        raise ValueError(f"the add-on returned {raw.get(key)!r} for {key}")
    return tuple(cast(str, item) for item in items)


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _extent(value: object) -> tuple[float, float, float] | None:
    """The add-on's bounding-box size; None when absent or not finite (nothing to measure)."""
    items = _sequence(value)
    if items is None or len(items) != 3 or not all(_is_number(item) for item in items):
        return None
    try:
        x, y, z = (float(cast(float, item)) for item in items)
    except OverflowError:  # a whole number too large for a float
        return None
    return (x, y, z) if all(math.isfinite(item) for item in (x, y, z)) else None


def main(argv: Sequence[str], scene: Scene) -> int:
    """``blender ... --python run_job.py -- <folder>/job.json``."""
    args = list(argv[list(argv).index("--") + 1 :]) if "--" in argv else []
    if len(args) != 1 or Path(args[0]).name != JOB_NAME:
        print(f"usage: run_job.py -- <folder>/{JOB_NAME}", file=sys.stderr)
        return USAGE
    return run_job(Path(args[0]), scene)
