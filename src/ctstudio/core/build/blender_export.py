"""The Blender export step: one headless Blender run for every export a build needs (P6-T03).

``blender_export_step(root, manifest)`` gives the ``blender_export`` step, or None when no part
is made in Blender. It asks for each part made from the ``.blend`` (``export_requests``: the
course model and skybox as Collada, the collision as KCL, the minimap when it comes from a
Blender collection), using the collections in ``[blender.collections]``, and writes them into
``.ctstudio/exports/`` with the preview mesh of the course model. A step that uses a part's
export must read every file of ``export_files(root, part)``: the main file plus the textures
the last export copied beside it (a Collada file names its textures, so a repainted texture
changes only that texture). It then waits for this step and is skipped while those files
come out the same.

Its cache key (``build/cache.py``) holds the ``.blend``'s content, the image files the last
export listed (``export_manifest.json`` ``images``), the export requests and options, the
bridge's file format, the add-on commit, and the versions of Blender and of the tools the
add-on starts (wkclt for the collision, ABMatt for the minimap). Saving the ``.blend`` again
changes its bytes, so the step runs again. The image list is known only after an export, so
the build after the first export (or after the ``.blend`` starts using another image) exports
once more.

The run exports into a new folder beside ``exports/`` and swaps it in only after Blender
succeeded (``folder_swap``), so a failed or cancelled export leaves the last good one whole.
Two exports writing different textures under one name fail the step: one would have
replaced the other. Blender's output goes to ``.ctstudio/logs/blender_export.log``. A failed
Blender run fails the step with the Issue ``core/bridge/issues.py`` makes of it (a cancel or
timeout passes through); a finished one reports the add-on's warnings and the scene checks
(``scene_issues.py``), and fails on the first of those that is an error (a missing
image), keeping the last good export.

``last_export(root)`` reads the export that last finished back (P6-T05a: the dashboard's
source card): what its manifest says, and when the manifest was written.
"""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from ctstudio.core.bridge.addon import ADDON_COMMIT, AddonMissing, addon_dir, require_addon
from ctstudio.core.bridge.files import BRIDGE_VERSION, MANIFEST_NAME, BridgeFileError
from ctstudio.core.bridge.issues import CHOOSE_COLLECTIONS, failure_issues, run_issues
from ctstudio.core.bridge.job import ExportRequest, Job
from ctstudio.core.bridge.result import ExportManifest, ExportResult, read_manifest
from ctstudio.core.bridge.run import BridgeRunError, run_job
from ctstudio.core.build import folder_swap
from ctstudio.core.build.node import BuildContext, Node, NodeResult, StepFailed
from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.components.state import input_path
from ctstudio.core.errors import ToolNotFound
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.tools.blender import BlenderError
from ctstudio.core.validation.issues import Issue

STEP_ID = "blender_export"
EXPORTS_DIR = ".ctstudio/exports"
LOG_FILE = ".ctstudio/logs/blender_export.log"
# The file each part's export writes, which that part's own step reads.
EXPORT_FILES: Mapping[str, str] = {
    "course_model": "course.dae",
    "kcl": "course.kcl",
    "skybox": "vrcorn_model.dae",
    "minimap": "map_model.brres",  # ABMatt adds the minimap bones only for a "map" file name
}
PART_OF: Mapping[str, str] = {file: part for part, file in EXPORT_FILES.items()}  # file → part
_STAGING = ".exports-"
_TOOLS = {"kcl": "wkclt", "minimap": "abmatt"}  # what the add-on starts for each export kind
_BLENDER_HINT = (
    "Install Blender, or set its path on the Tools page; `ctstudio doctor` shows what is missing."
)


def export_file(root: Path, part: str) -> Path:
    """Where ``part``'s export is written (``KeyError`` for a part not made in Blender)."""
    return root / EXPORTS_DIR / EXPORT_FILES[part]


def export_files(root: Path, part: str) -> tuple[Path, ...]:
    """``part``'s export file and the textures its last export wrote beside it.

    A step reading the export must list all of them as inputs. A texture the ``.blend``
    starts using shows up here only after the export that writes it.
    """
    return recorded_files(root, part, _last(export_file(root, part).parent))


def recorded_files(root: Path, part: str, manifest: ExportManifest | None) -> tuple[Path, ...]:
    """``export_files`` from an export record already read (one read: a build finishing in
    between cannot mix two exports); only the main file when ``manifest`` is None or did not
    write ``part``."""
    main = export_file(root, part)
    done = next((r for r in manifest.exports if r.file == main.name), None) if manifest else None
    textures = () if done is None else done.textures
    return (main, *dict.fromkeys(main.parent / t for t in textures if t != main.name))


@dataclass(frozen=True)
class LastExport:
    """The export that last finished: when its manifest was written (UTC; None when the
    file's time is beyond what a date can hold), and the manifest."""

    finished: datetime | None
    manifest: ExportManifest


def export_time(modified: float) -> datetime | None:
    """``modified`` (seconds since 1970, as a file's time) in UTC; None when out of range."""
    try:
        return datetime.fromtimestamp(modified, UTC)
    except (OverflowError, OSError, ValueError):  # e.g. year 10000, or before 1970 on Windows
        return None


def last_export(root: Path) -> LastExport | None:
    """The last finished export of the project at ``root``; None before the first one.

    Blocking (disk). ``BridgeFileError`` when its manifest cannot be read, ``OSError`` when
    the exports folder cannot be looked at."""
    path = root / EXPORTS_DIR / MANIFEST_NAME
    try:
        modified = path.stat().st_mtime
    except FileNotFoundError:
        return None
    return LastExport(export_time(modified), read_manifest(path))


def export_requests(manifest: Manifest) -> tuple[ExportRequest, ...]:
    """The exports the parts made from the ``.blend`` need, in dashboard order.

    A course model or collision without a collection name is asked for with collection None,
    and the step fails on it when it runs; a skybox or minimap without one is not in Blender.
    """
    parts, names = manifest.components, manifest.blender.collections
    requests: list[ExportRequest] = []
    if parts.course_model.mode == "auto":
        requests.append(ExportRequest("dae", EXPORT_FILES["course_model"], names.course or None))
    if parts.kcl.mode == "auto":
        options = {"kclExportUnBeanCorner": parts.kcl.unbean.upper()}
        requests.append(ExportRequest("kcl", EXPORT_FILES["kcl"], names.kcl or None, options))
    if parts.skybox.mode == "auto" and names.skybox:
        requests.append(ExportRequest("dae", EXPORT_FILES["skybox"], names.skybox))
    if parts.minimap.mode == "auto" and parts.minimap.source == "blender" and names.minimap:
        requests.append(ExportRequest("minimap", EXPORT_FILES["minimap"], names.minimap))
    return tuple(requests)


def blender_export_step(
    root: Path, manifest: Manifest, *, addon: Path | None = None
) -> Node | None:
    """The step exporting every part made in Blender, or None when there is none.

    ``addon``: the add-on folder (default: the bundled one, ``core/bridge/addon.py``).
    """
    requests = export_requests(manifest)
    if not requests:
        return None
    out = root / EXPORTS_DIR
    text = manifest.project.blend
    blend = None if text is None else input_path(root, text)
    preview = manifest.components.course_model.mode == "auto"
    tools = ("blender", *dict.fromkeys(_TOOLS[r.kind] for r in requests if r.kind in _TOOLS))
    folder = addon if addon is not None else addon_dir()

    reviewed = manifest.blender.collections.reviewed  # else the names are the defaults

    def run(ctx: BuildContext) -> NodeResult:
        source = _source(root, text)
        _check_collections(requests)
        job = Job(source, out, folder, ADDON_COMMIT, requests, preview)
        return NodeResult(_export(ctx, job, tools[1:], reviewed))

    params = {
        "exports": [_request_params(request) for request in requests],
        "preview": preview,
        "addon_commit": ADDON_COMMIT,
        "bridge": BRIDGE_VERSION,
    }
    inputs = () if blend is None else (blend, *_images(out, blend))
    # 2: scene checks (P6-T04b) may fail a run cached under 1 without them, so it runs again
    return Node(STEP_ID, inputs, (out,), params, tools, frozenset({"blender"}), 2, run)


def _request_params(request: ExportRequest) -> dict[str, object]:
    return {
        "kind": request.kind,
        "file": request.file,
        "collection": request.collection,
        "options": dict(request.options),
    }


def _last(out: Path) -> ExportManifest | None:
    try:
        return read_manifest(out / MANIFEST_NAME)
    except BridgeFileError:
        return None


def _images(out: Path, blend: Path) -> tuple[Path, ...]:
    """The images the last export listed that are files outside the exports folder; a
    folder (``//`` names the project) would make the step read what it writes."""
    last = _last(out)
    inside = out.resolve()
    paths = (Path(image) for image in (last.images if last else ()))
    kept = (p for p in paths if p != blend and not p.is_dir() and _apart(p.resolve(), inside))
    return tuple(dict.fromkeys(kept))


def _apart(path: Path, folder: Path) -> bool:
    return not (path.is_relative_to(folder) or folder.is_relative_to(path))


def _source(root: Path, text: str | None) -> Path:
    if text is None:
        raise _failed(
            "EXPORT_NO_BLEND",
            "This project has no Blender source, so the parts made in Blender cannot be exported.",
            "Choose the .blend file in Project details, or set those parts to manual mode.",
        )
    blend = input_path(root, text)
    if not blend.is_file():
        raise _failed(
            "EXPORT_BLEND_MISSING",
            f"The Blender source {text} was not found.",
            "Find the .blend file again in Project details, then build again.",
            blend,
        )
    return blend


def _check_collections(requests: tuple[ExportRequest, ...]) -> None:
    for request in requests:
        if request.collection is None:
            part = PART_OF[request.file]
            name = COMPONENT_BY_ID[part].name.lower()
            raise StepFailed(
                Issue(
                    "error",
                    part,
                    "EXPORT_NO_COLLECTION",
                    f"The {name} is made in Blender but has no collection chosen.",
                    f"Choose its collection in {CHOOSE_COLLECTIONS}, or set the part to manual "
                    "mode.",
                    STEP_ID,
                )
            )


def _export(
    ctx: BuildContext, job: Job, helpers: tuple[str, ...], reviewed: bool
) -> tuple[Issue, ...]:
    """Run ``job`` (its ``out_dir`` is the exports folder) into a new folder, then swap it in.

    Returns the run's warnings; ``reviewed``: whether the collection names were chosen."""
    try:
        require_addon(job.addon_dir)
    except AddonMissing as exc:
        raise _failed("EXPORT_NO_ADDON", exc.user_message, exc.hint or "", job.addon_dir) from exc
    blender = ctx.tools.get("blender")
    if blender is None:
        raise ToolNotFound("Blender", hint=_BLENDER_HINT)
    folders = tuple(dict.fromkeys(ctx.tools[t].path.parent for t in helpers if t in ctx.tools))
    try:
        staged = folder_swap.fresh_folder(job.out_dir, _STAGING)
    except OSError as exc:
        raise _write_failed(exc) from exc
    try:
        made = _run(ctx, replace(job, out_dir=staged), blender.path, folders, reviewed)
        found = run_issues(made, parts=PART_OF, source=STEP_ID)
        _check_textures(made, found)
        _check_scene(found)
        try:
            folder_swap.swap_in(staged, job.out_dir)
        except OSError as exc:
            raise _write_failed(exc, found) from exc
    finally:
        shutil.rmtree(staged, ignore_errors=True)
    for result in made.exports:
        ctx.log(_summary(result))
    return found


def _run(
    ctx: BuildContext, job: Job, blender: Path, folders: tuple[Path, ...], reviewed: bool
) -> ExportManifest:
    """The manifest of ``job`` run in Blender; StepFailed with its Issue when Blender failed."""
    log = ctx.root / LOG_FILE
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        return run_job(job, executable=blender, tool_dirs=folders, cancel=ctx.cancel, log_path=log)
    except (BridgeRunError, BlenderError) as exc:
        issue, also = failure_issues(
            exc, parts=PART_OF, source=STEP_ID, blend=job.blend, reviewed=reviewed
        )
        raise StepFailed(issue, also=also, details=exc.details or exc.user_message) from exc


def _check_textures(made: ExportManifest, found: tuple[Issue, ...]) -> None:
    """StepFailed when two exports wrote different texture files under one name."""
    written: dict[str, tuple[str, str]] = {}
    for result in made.exports:
        for name, digest in result.texture_sha256.items():
            first, seen = written.setdefault(name, (result.file, digest))
            if seen != digest:
                raise _failed(
                    "EXPORT_TEXTURE_CLASH",
                    f"{first} and {result.file} both use a texture file named {name}, but the "
                    "images differ, so one would replace the other.",
                    "Rename one of the two image files (and pick it again in Blender if it "
                    "loses its link), then build again.",
                    also=found,
                )


def _check_scene(found: tuple[Issue, ...]) -> None:
    """StepFailed with the first error the finished run's checks found (P6-T04b: a
    missing image), everything else reported with it."""
    errors = [issue for issue in found if issue.severity == "error"]
    if errors:
        raise StepFailed(errors[0], also=tuple(i for i in found if i is not errors[0]))


def _summary(result: ExportResult) -> str:
    objects = f"{result.objects} object{'' if result.objects == 1 else 's'}"
    return f"Exported {result.file}: {objects}, {result.triangles} triangles."


def _write_failed(exc: OSError, found: tuple[Issue, ...] = ()) -> StepFailed:
    """``found``: the finished run's warnings, reported with the failure."""
    return _failed(
        "EXPORT_WRITE_FAILED",
        f"Could not put the new Blender exports in place: {exc.strerror or exc}.",
        "Close programs using files in .ctstudio/exports, then build again.",
        also=found,
    )


def _failed(
    code: str, message: str, hint: str, file: Path | None = None, also: tuple[Issue, ...] = ()
) -> StepFailed:
    return StepFailed(Issue("error", STEP_ID, code, message, hint, STEP_ID, file), also=also)
