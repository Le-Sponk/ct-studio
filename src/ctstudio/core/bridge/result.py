"""``export_manifest.json`` and ``error.json``: what one Blender run reports back (BRIDGE.md).

The script inside Blender writes exactly one of them: the manifest when every requested
export succeeded, otherwise the error file.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast, get_args

from ctstudio.core.bridge.files import Fields, read_document, write_document
from ctstudio.core.bridge.job import EXTENSIONS, ExportKind, file_problem, plain_name

MANIFEST_SCHEMA = "ctstudio-bridge-manifest"
ERROR_SCHEMA = "ctstudio-bridge-error"

# Where the run stopped: reading the job, registering the add-on, opening the .blend,
# one export, writing the preview mesh, or inspecting the .blend (an inspection job).
Stage = Literal["job", "addon", "blend", "export", "preview", "inspect"]
STAGES: tuple[Stage, ...] = get_args(Stage)


@dataclass(frozen=True)
class ExportResult:
    """One finished export, from the add-on's result dictionary plus the bridge's timing.

    ``extent`` is the size of the exported objects' bounding box per axis in game units (KCL
    only); ``method`` is how the add-on wrote the file (Collada and minimap only).
    """

    kind: ExportKind
    file: str
    objects: int
    triangles: int
    seconds: float
    skipped_objects: tuple[str, ...] = ()
    textures: tuple[str, ...] = ()
    extent: tuple[float, float, float] | None = None
    method: str | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExportManifest:
    """A successful run. ``preview`` names the preview mesh file when the job asked for it."""

    blender_version: str
    addon_version: str
    addon_commit: str
    exports: tuple[ExportResult, ...]
    seconds: float
    preview: str | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class BridgeFailure:
    """Why a run stopped. ``kind`` names the export for stage ``export``; ``details`` holds the
    traceback and ``reports`` the add-on's own error messages."""

    stage: Stage
    message: str
    kind: ExportKind | None = None
    details: str = ""
    reports: tuple[str, ...] = ()


def write_manifest(path: Path, manifest: ExportManifest) -> None:
    write_document(
        path,
        MANIFEST_SCHEMA,
        {
            "blender_version": manifest.blender_version,
            "addon_version": manifest.addon_version,
            "addon_commit": manifest.addon_commit,
            "seconds": manifest.seconds,
            "preview": manifest.preview,
            "warnings": list(manifest.warnings),
            "exports": [_result_body(result) for result in manifest.exports],
        },
    )


def _result_body(result: ExportResult) -> dict[str, object]:
    return {
        "kind": result.kind,
        "file": result.file,
        "objects": result.objects,
        "triangles": result.triangles,
        "seconds": result.seconds,
        "skipped_objects": list(result.skipped_objects),
        "textures": list(result.textures),
        "extent": None if result.extent is None else list(result.extent),
        "method": result.method,
        "warnings": list(result.warnings),
    }


def read_manifest(path: Path) -> ExportManifest:
    fields = read_document(path, MANIFEST_SCHEMA)
    preview = fields.optional_text("preview")
    if preview is not None and not plain_name(preview):
        raise fields.bad("preview", "must be a plain file name")
    return ExportManifest(
        blender_version=fields.text("blender_version"),
        addon_version=fields.text("addon_version"),
        addon_commit=fields.text("addon_commit"),
        exports=tuple(_result(record) for record in fields.records("exports")),
        seconds=fields.seconds("seconds"),
        preview=preview,
        warnings=fields.texts("warnings"),
    )


def _kind(record: Fields, key: str) -> ExportKind:
    kind = record.text(key)
    if kind not in EXTENSIONS:
        raise record.bad(key, f"must be one of {', '.join(EXTENSIONS)}")
    return cast(ExportKind, kind)


def _result(record: Fields) -> ExportResult:
    kind = _kind(record, "kind")
    file = record.text("file")
    problem = file_problem(kind, file)
    if problem is not None:
        raise record.bad("file", problem)
    textures = record.texts("textures")
    if not all(plain_name(texture) for texture in textures):
        raise record.bad("textures", "must list plain file names")
    return ExportResult(
        kind=kind,
        file=file,
        objects=record.count("objects"),
        triangles=record.count("triangles"),
        seconds=record.seconds("seconds"),
        skipped_objects=record.texts("skipped_objects"),
        textures=textures,
        extent=record.extent("extent"),
        method=record.optional_text("method"),
        warnings=record.texts("warnings"),
    )


def write_failure(path: Path, failure: BridgeFailure) -> None:
    write_document(
        path,
        ERROR_SCHEMA,
        {
            "stage": failure.stage,
            "message": failure.message,
            "kind": failure.kind,
            "details": failure.details,
            "reports": list(failure.reports),
        },
    )


def read_failure(path: Path) -> BridgeFailure:
    fields = read_document(path, ERROR_SCHEMA)
    stage = fields.text("stage")
    if stage not in STAGES:
        raise fields.bad("stage", f"must be one of {', '.join(STAGES)}")
    kind = None if fields.optional_text("kind") is None else _kind(fields, "kind")
    if (stage == "export") != (kind is not None):
        raise fields.bad("kind", "must name the export exactly when 'stage' is export")
    return BridgeFailure(
        stage=stage,
        message=fields.text("message"),
        kind=kind,
        details=fields.optional_text("details") or "",
        reports=fields.texts("reports"),
    )
