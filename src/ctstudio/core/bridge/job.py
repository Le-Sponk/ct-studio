"""``job.json``: what CT Studio asks one headless Blender run to export (docs/dev/BRIDGE.md)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, cast

from ctstudio.core.bridge.files import (
    ERROR_NAME,
    INSPECTION_NAME,
    JOB_NAME,
    MANIFEST_NAME,
    PREVIEW_BIN,
    PREVIEW_NPZ,
    BridgeFileError,
    Fields,
    OptionValue,
    is_option_value,
    read_document,
    write_document,
)
from ctstudio.core.errors import CTStudioError, ProjectError

JOB_SCHEMA = "ctstudio-bridge-job"

ExportKind = Literal["kcl", "dae", "obj", "minimap"]
# How the bridge names an export kind in its sentences ("The KCL export failed: ...").
KIND_LABELS: Mapping[ExportKind, str] = {
    "kcl": "KCL",
    "dae": "Collada",
    "obj": "OBJ",
    "minimap": "minimap",
}
EXTENSIONS: Mapping[ExportKind, str] = {
    "kcl": ".kcl",
    "dae": ".dae",
    "obj": ".obj",
    "minimap": ".brres",
}
# The bridge sets where an export goes and what it takes; a job cannot override these.
CONTROLLED_OPTIONS = frozenset(
    {
        "filepath",
        "kclExportSelection",
        "daeExportSelection",
        "daeExportCollection",
        "exportSelection",
        "exportCollection",
        "use_selection",
    }
)
# A plain file name on Windows and Linux: no folder, drive, control or wildcard characters,
# not starting with a dot (Wiimm's tools skip dot-names) or a space, not ending in a dot or a
# space (Windows drops them), not a reserved device name.
_PLAIN_NAME = re.compile(
    r'[^/\\:.<>"|?*\x00-\x1f ](?:[^/\\:<>"|?*\x00-\x1f]*[^/\\:<>"|?*\x00-\x1f. ])?'
)
_RESERVED = re.compile(
    r"(con|prn|aux|nul|conin\$|conout\$|com[0-9¹²³]|lpt[0-9¹²³]) *(\..*)?", re.IGNORECASE
)


def plain_name(name: str) -> bool:
    """True when ``name`` is a file name that stays inside its folder on Windows and Linux."""
    return bool(_PLAIN_NAME.fullmatch(name)) and not _RESERVED.fullmatch(name)


def _no_options() -> Mapping[str, OptionValue]:
    return {}


@dataclass(frozen=True)
class ExportRequest:
    """One export: the add-on exporter, the output file name and its options.

    ``collection`` limits the export to one Blender collection; None exports the whole scene.
    ``options`` are the add-on's own option names (for example ``kclExportUnBeanCorner``);
    the script inside Blender refuses names its add-on does not have.
    """

    kind: ExportKind
    file: str
    collection: str | None = None
    options: Mapping[str, OptionValue] = field(default_factory=_no_options)


@dataclass(frozen=True)
class Job:
    """Everything one Blender run does; every output goes into ``out_dir``.

    ``addon_dir`` is the pinned add-on's folder and ``addon_commit`` its commit, copied into
    the manifest (the add-on's own version number does not change between commits).
    ``inspect`` asks for ``inspection.json`` instead of exports (inspection.py); such a job
    has no exports and no preview.
    """

    blend: Path
    out_dir: Path
    addon_dir: Path
    addon_commit: str
    exports: tuple[ExportRequest, ...]
    preview: bool = False
    inspect: bool = False


class JobError(CTStudioError):
    """CT Studio was about to ask Blender for something the bridge does not accept."""

    def __init__(self, problem: str) -> None:
        self.problem = problem
        super().__init__(
            f"The Blender export request is not valid: {problem}.",
            hint="Check the Blender settings in ctstudio.toml and try again.",
        )


def job_problem(job: Job) -> str | None:
    """The first reason ``job`` cannot be run, or None."""
    problem = _setup_problem(job)
    if problem is not None:
        return problem
    if job.inspect:
        return None if not job.exports and not job.preview else _INSPECT_ONLY
    return _exports_problem(job.exports)


def _setup_problem(job: Job) -> str | None:
    for name, path in (
        ("blend", job.blend),
        ("out_dir", job.out_dir),
        ("addon_dir", job.addon_dir),
    ):
        if not path.is_absolute():
            return f"'{name}' must be an absolute path"
    if not job.addon_commit.strip():
        return "'addon_commit' must not be blank"
    return None


def _exports_problem(exports: tuple[ExportRequest, ...]) -> str | None:
    if not exports:
        return "'exports' must name at least one export"
    seen: set[str] = set()
    for index, export in enumerate(exports):
        problem = _export_problem(export)
        if problem is None and export.file.casefold() in seen:
            problem = ("file", "repeats another export's file name")
        if problem is not None:
            return f"'exports[{index}].{problem[0]}' {problem[1]}"
        seen.add(export.file.casefold())
    return None


_INSPECT_ONLY = "'inspect' must not be combined with exports or a preview"


def _export_problem(export: ExportRequest) -> tuple[str, str] | None:
    if export.kind not in EXTENSIONS:
        return ("kind", f"must be one of {', '.join(EXTENSIONS)}")
    problem = file_problem(export.kind, export.file)
    if problem is not None:
        return ("file", problem)
    if export.collection is not None and not export.collection.strip():
        return ("collection", "must not be blank")
    return _options_problem(export.options)


def file_problem(kind: ExportKind, file: str) -> str | None:
    """Why ``file`` cannot hold a ``kind`` export inside the output folder, or None."""
    extension = EXTENSIONS[kind]
    if not plain_name(file) or not file.lower().endswith(extension):
        return f"must be a plain file name ending in {extension}"
    return None


def _options_problem(options: Mapping[str, object]) -> tuple[str, str] | None:
    for name, value in options.items():
        if name in CONTROLLED_OPTIONS:
            return (f"options.{name}", "is set by the bridge")
        if not is_option_value(value):
            return (f"options.{name}", "must be true, false, a number or text")
    return None


def write_job(job: Job) -> Path:
    """Write ``job`` to ``out_dir/job.json`` and return that path; refuse a job that cannot run.

    The previous run's result files are deleted first, so a run that writes neither can never
    be mistaken for one that succeeded.
    """
    problem = job_problem(job)
    if problem is not None:
        raise JobError(problem)
    for name in (MANIFEST_NAME, ERROR_NAME, INSPECTION_NAME, PREVIEW_NPZ, PREVIEW_BIN):
        _remove(job.out_dir / name)
    path = job.out_dir / JOB_NAME
    write_document(path, JOB_SCHEMA, _job_body(job))
    return path


def _remove(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise ProjectError(
            f"Could not remove the previous {path.name}.",
            hint=f"Close any program using {path.parent}, then try again.",
            details=f"path={path}; error={exc}",
        ) from exc


def _job_body(job: Job) -> dict[str, object]:
    return {
        "blend": str(job.blend),
        "out_dir": str(job.out_dir),
        "addon_dir": str(job.addon_dir),
        "addon_commit": job.addon_commit,
        "preview": job.preview,
        "inspect": job.inspect,
        "exports": [
            {
                "kind": export.kind,
                "file": export.file,
                "collection": export.collection,
                "options": dict(export.options),
            }
            for export in job.exports
        ],
    }


def read_job(path: Path) -> Job:
    """The job in ``path``; :class:`BridgeFileError` names the first problem."""
    fields = read_document(path, JOB_SCHEMA)
    job = Job(
        blend=Path(fields.text("blend")),
        out_dir=Path(fields.text("out_dir")),
        addon_dir=Path(fields.text("addon_dir")),
        addon_commit=fields.text("addon_commit"),
        exports=tuple(_request(record) for record in fields.records("exports")),
        preview=fields.flag("preview"),
        inspect=fields.flag("inspect"),
    )
    problem = job_problem(job)
    if problem is not None:
        raise BridgeFileError(path, problem)
    return job


def _request(record: Fields) -> ExportRequest:
    return ExportRequest(
        kind=cast(ExportKind, record.text("kind")),  # checked by job_problem
        file=record.text("file"),
        collection=record.optional_text("collection"),
        options=record.options("options"),
    )
