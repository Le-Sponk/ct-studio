"""``export_manifest.json`` and ``error.json``: what one Blender run reports back (BRIDGE.md).

The script inside Blender writes exactly one of them: the manifest when every requested
export succeeded, otherwise the error file.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, cast, get_args

from ctstudio.core.bridge.files import Fields, read_document, write_document
from ctstudio.core.bridge.job import EXTENSIONS, ExportKind, file_problem, plain_name
from ctstudio.core.bridge.scene_checks import SceneChecks, checks_body, read_checks

MANIFEST_SCHEMA = "ctstudio-bridge-manifest"
ERROR_SCHEMA = "ctstudio-bridge-error"
_SHA256 = re.compile(r"[0-9a-f]{64}")

# Where the run stopped: reading the job, registering the add-on, opening the .blend,
# one export, writing the preview mesh, or inspecting the .blend (an inspection job).
Stage = Literal["job", "addon", "blend", "export", "preview", "inspect"]
STAGES: tuple[Stage, ...] = get_args(Stage)


@dataclass(frozen=True)
class ExportResult:
    """One finished export, from the add-on's result dictionary plus the bridge's timing.

    ``extent`` is the size of the exported objects' bounding box per axis in game units (KCL
    only); ``method`` is how the add-on wrote the file (Collada and minimap only).
    ``texture_sha256`` gives the SHA-256 (lowercase hex) of each texture file as this
    export left it, so a later export overwriting it with other bytes can be told apart.
    ``checks``: what the bridge found in the exported part of the scene (P6-T04b).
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
    texture_sha256: Mapping[str, str] = field(default_factory=lambda: {})
    checks: SceneChecks = field(default_factory=SceneChecks)


@dataclass(frozen=True)
class ExportManifest:
    """A successful run. ``preview`` names the preview mesh file when the job asked for it.

    ``images`` are the image files the ``.blend`` uses from disk (not packed into it), as
    absolute paths: the export reads them, so the build step re-exports when one changes.
    """

    blender_version: str
    addon_version: str
    addon_commit: str
    exports: tuple[ExportResult, ...]
    seconds: float
    preview: str | None = None
    warnings: tuple[str, ...] = ()
    images: tuple[str, ...] = ()


@dataclass(frozen=True)
class BridgeFailure:
    """Why a run stopped. ``kind`` and ``file`` name the export for stage ``export``;
    ``details`` holds the traceback and ``reports`` the add-on's own error messages.
    ``blender_version`` is Blender's, once the run had read it."""

    stage: Stage
    message: str
    kind: ExportKind | None = None
    details: str = ""
    reports: tuple[str, ...] = ()
    file: str | None = None
    blender_version: str | None = None


def absolute_path(text: str) -> bool:
    """True when ``text`` is an absolute path on this system, without a NUL character."""
    return "\x00" not in text and Path(text).is_absolute()


def write_manifest(path: Path, manifest: ExportManifest) -> None:
    if not all(absolute_path(image) for image in manifest.images):
        raise ValueError(f"the manifest's images must be absolute paths: {manifest.images!r}")
    for result in manifest.exports:
        if not digests_fit(result.textures, result.texture_sha256):
            raise ValueError(
                f"{result.file}: texture digests that do not fit: {result.texture_sha256!r}"
            )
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
            "images": list(manifest.images),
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
        "texture_sha256": dict(result.texture_sha256),
        "checks": checks_body(result.checks),
    }


def read_manifest(path: Path) -> ExportManifest:
    fields = read_document(path, MANIFEST_SCHEMA)
    preview = fields.optional_text("preview")
    if preview is not None and not plain_name(preview):
        raise fields.bad("preview", "must be a plain file name")
    images = fields.texts("images")
    if not all(absolute_path(image) for image in images):
        raise fields.bad("images", "must list absolute paths")
    return ExportManifest(
        blender_version=fields.text("blender_version"),
        addon_version=fields.text("addon_version"),
        addon_commit=fields.text("addon_commit"),
        exports=tuple(_result(record) for record in fields.records("exports")),
        seconds=fields.seconds("seconds"),
        preview=preview,
        warnings=fields.texts("warnings"),
        images=images,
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
    digests = record.text_table("texture_sha256")
    if not digests_fit(textures, digests):
        raise record.bad("texture_sha256", "must give a SHA-256 for listed textures only")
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
        texture_sha256=digests,
        checks=read_checks(record.record("checks")),
    )


def digests_fit(textures: tuple[str, ...], digests: Mapping[str, str]) -> bool:
    """True when every digest names a listed texture and is a lowercase hex SHA-256."""
    return all(name in textures and _SHA256.fullmatch(value) for name, value in digests.items())


def write_failure(path: Path, failure: BridgeFailure) -> None:
    problem = _failure_file_problem(failure.stage, failure.kind, failure.file)
    if problem is not None:
        raise ValueError(f"error.json 'file' {problem}")
    write_document(
        path,
        ERROR_SCHEMA,
        {
            "stage": failure.stage,
            "message": failure.message,
            "kind": failure.kind,
            "details": failure.details,
            "reports": list(failure.reports),
            "file": failure.file,
            "blender_version": failure.blender_version,
        },
    )


def _failure_file_problem(stage: Stage, kind: ExportKind | None, file: str | None) -> str | None:
    """Why ``file`` cannot name the failed export, or None (it is optional)."""
    if file is None:
        return None
    if stage != "export" or kind is None:
        return "must name the export only when 'stage' is export"
    return file_problem(kind, file)


def read_failure(path: Path) -> BridgeFailure:
    fields = read_document(path, ERROR_SCHEMA)
    stage = fields.text("stage")
    if stage not in STAGES:
        raise fields.bad("stage", f"must be one of {', '.join(STAGES)}")
    kind = None if fields.optional_text("kind") is None else _kind(fields, "kind")
    if (stage == "export") != (kind is not None):
        raise fields.bad("kind", "must name the export exactly when 'stage' is export")
    file = fields.optional_text("file")
    problem = _failure_file_problem(stage, kind, file)
    if problem is not None:
        raise fields.bad("file", problem)
    return BridgeFailure(
        stage=stage,
        message=fields.text("message"),
        kind=kind,
        details=fields.optional_text("details") or "",
        reports=fields.texts("reports"),
        file=file,
        blender_version=fields.optional_text("blender_version"),
    )
