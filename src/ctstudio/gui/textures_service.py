"""The Textures window's data on disk (P7-T03a); blocking, call from a joined worker.

``load`` reads the project file the way Project details does, lists the pictures the course
model's last Blender export wrote (``blender_export.export_files``), analyses them on the
analyzer's thread pool and makes their thumbnails (``core/textures/thumbs.py``). Which
textures tile comes from the exported DAE's materials and their wrap settings
(``rules.picture_tiling``, P7-T04c1); an unreadable DAE counts every texture as tiling. The course
model in manual mode is the user's own BRRES: nothing is listed, and ``note`` says why, as it
does before the first export.

``save`` writes the override table into ``[components.course_model.textures]`` through
Project details' stale-input checks (``persist_snapshot``): the open project must be
writable, and its live manifest and the file's bytes must still be what was loaded. The
service never publishes the manifest: the window does that on the GUI thread after joining.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path

from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.build.blender_export import last_export, recorded_files
from ctstudio.core.errors import ProjectError
from ctstudio.core.materials.dae_map import DaeReadError, material_textures
from ctstudio.core.materials.rules import picture_tiling
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.project import Project
from ctstudio.core.textures.analyze import (
    MAX_WORKERS,
    TextureAnalysis,
    TextureAnalyzer,
    TextureReadError,
)
from ctstudio.core.textures.rows import Overrides, TextureRow, texture_rows
from ctstudio.core.textures.thumbs import thumbnail
from ctstudio.gui.project_details import DetailsSnapshot, ProjectDetailsService, persist_snapshot

_log = logging.getLogger(__name__)

NO_EXPORT = (
    "No course textures yet. CT Studio lists them after the course model's first export from "
    "Blender (Build test)."
)
DAMAGED = (
    "The record of the last Blender export cannot be read, so the course textures are not "
    "known. Export again (Build test) to list them."
)
MANUAL = (
    "The course model is your own file (manual mode), so CT Studio does not change its "
    "textures. Switch the course model to auto to choose texture formats here."
)


@dataclass(frozen=True)
class TexturesSnapshot:
    details: DetailsSnapshot
    paths: tuple[Path, ...]
    outcomes: tuple[TextureAnalysis | TextureReadError, ...]
    thumbs: Mapping[str, Path]  # picture file name → thumbnail; left out when none was made
    note: str | None  # why there are no rows
    tiling: Mapping[str, bool] = field(default_factory=dict[str, bool])  # picture stem → tiles

    @property
    def overrides(self) -> Overrides:
        return self.details.manifest.components.course_model.textures

    def rows(self, overrides: Overrides | None = None) -> tuple[TextureRow, ...]:
        """The rows with the saved overrides, or with ``overrides`` (unsaved edits)."""
        chosen = self.overrides if overrides is None else overrides
        return texture_rows(self.paths, self.outcomes, chosen, self.tiling)


class TexturesService:
    """Blocking reads and saves; the caller owns the worker and the project's lifetime."""

    def __init__(self, analyzer: TextureAnalyzer | None = None) -> None:
        self._analyzer = analyzer if analyzer is not None else TextureAnalyzer()

    def load(self, project: Project) -> TexturesSnapshot:
        details = ProjectDetailsService().load(project)
        if details.manifest.components.course_model.mode != "auto":
            return TexturesSnapshot(details, (), (), {}, MANUAL)
        try:
            last = last_export(details.root)
            manifest = last.manifest if last is not None else None
            dae, *found = recorded_files(details.root, "course_model", manifest)
            paths = tuple(found)
        except BridgeFileError:
            return TexturesSnapshot(details, (), (), {}, DAMAGED)
        except OSError as exc:
            raise ProjectError(
                "Could not list the course textures.",
                hint="Check the project folder's permissions, then open the window again.",
                details=str(exc),
            ) from exc
        if not paths:
            return TexturesSnapshot(details, (), (), {}, NO_EXPORT)
        outcomes = tuple(self._analyzer.analyze_all(paths))
        thumbs = _thumbs(details.root, paths)
        tiling = _tiling(dae, details.manifest.components.course_model.materials)
        return TexturesSnapshot(details, paths, outcomes, thumbs, None, tiling)

    def save(
        self, project: Project, snapshot: TexturesSnapshot, overrides: Overrides
    ) -> TexturesSnapshot:
        """Save ``overrides`` over ``snapshot``; the same overrides write nothing."""
        manifest = snapshot.details.manifest
        course = replace(manifest.components.course_model, textures=dict(overrides))
        manifest = replace(manifest, components=replace(manifest.components, course_model=course))
        try:
            details = persist_snapshot(project, snapshot.details, manifest, what="texture settings")
        except (OSError, ValueError, RuntimeError) as exc:
            raise ProjectError(
                "Could not save the texture settings.",
                hint="Check the project folder's permissions and free disk space, then try again.",
                details=str(exc),
            ) from exc
        return replace(snapshot, details=details)


def _tiling(dae: Path, overrides: Mapping[str, MaterialOverride]) -> dict[str, bool]:
    try:
        return picture_tiling(material_textures(dae), overrides)
    except DaeReadError as exc:  # every texture then counts as tiling, as before P7-T04c1
        _log.warning("Texture tiling unknown: %s (%s)", exc.user_message, exc.details)
        return {}


def _thumbs(root: Path, paths: tuple[Path, ...]) -> dict[str, Path]:
    count = min(MAX_WORKERS, os.cpu_count() or 1)
    with ThreadPoolExecutor(count, thread_name_prefix="texture-thumbs") as pool:
        made = list(pool.map(partial(_thumb, root), paths))
    return {path.name: thumb for path, thumb in zip(paths, made, strict=True) if thumb}


def _thumb(root: Path, path: Path) -> Path | None:
    try:
        return thumbnail(root, path)
    except TextureReadError:
        return None  # its row shows the read error
    except ProjectError as exc:  # the thumbnail could not be written
        _log.warning("No thumbnail for %s: %s (%s)", path, exc.user_message, exc.details)
        return None
