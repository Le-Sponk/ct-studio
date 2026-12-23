"""The Materials window's data on disk (P7-T04d1); blocking, call from a joined worker.

``load`` reads the project file the way Project details does, lists the materials of the
DAE the course model's last Blender export wrote (``dae_map.material_textures``) and the
alpha class of each picture they use (the analyzer's thread pool), so ``rules`` gives every
material's effective transparency, cull and wrap with their sources. The course model in
manual mode is the user's own BRRES, so nothing is listed and ``note`` says why, as it does
before the first export and when the export cannot be read. Overrides for materials the
export no longer has are kept (the material may come back) and listed by ``unknown``.

``built`` holds the texture layers of each material of the course model CT Studio last built
(``model_summary.built_model``, P7-T05e1; its ``course`` model): the window shows their
filters and LOD bias, which CT Studio does not set, so a setting saved since leaves them as
they are. None before a build, or when the model was changed outside CT Studio.

``captured`` holds the materials whose BrawlCrate edits are kept (P7-T07c1,
``forget.kept_materials``): their rules are marked captured, matched as the build matches
them (by name, or by id when the project names ABMatt as its model tool: capture itself
needs RiiStudio CLI, which names them). ``unused`` lists kept edits no material has now.
``forget`` drops kept edits (``forget.forget_captured``) and reads everything again; a
refusal or failure comes back in ``ForgetResult.problem`` with the reloaded table.

``edited`` says whether the built course model was changed outside CT Studio (an Open in…
edit, ``edited.edited_files``); ``capture`` keeps its material edits (P7-T07c2,
``capture_edit`` with RiiStudio CLI as Settings → Tools find it) and reads everything again:
``CaptureResult.summary`` says what was kept (``capture_report.brief``), ``problem`` why
nothing was; a settings file that cannot be read is said too (the tools are looked for
without it).

``save`` writes the override table into ``[components.course_model.materials]`` through
Project details' stale-input checks (``persist_snapshot``). The service never publishes the
manifest: the window does that on the GUI thread after joining.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.build.blender_export import last_export, recorded_files
from ctstudio.core.build.course_model_step import CAPTURED_DIR, PART, made_by_abmatt
from ctstudio.core.build.model_summary import built_model
from ctstudio.core.components.capture import capture_edit
from ctstudio.core.components.capture_report import brief, find_rszst
from ctstudio.core.components.edited import edited_files
from ctstudio.core.components.forget import forget_captured, kept_materials
from ctstudio.core.errors import CTStudioError, ProjectError
from ctstudio.core.formats.brres import BrresLayer
from ctstudio.core.materials.dae_map import DaeMaterial, DaeReadError, material_textures
from ctstudio.core.materials.overrides import Table
from ctstudio.core.materials.rules import (
    MaterialRule,
    Naming,
    material_rules,
    unknown_overrides,
)
from ctstudio.core.pipelines.course_model import MODEL
from ctstudio.core.project import settings
from ctstudio.core.project.project import Project
from ctstudio.core.project.settings import SettingsError
from ctstudio.core.textures.analyze import AlphaClass, TextureAnalysis, TextureAnalyzer
from ctstudio.gui.project_details import DetailsSnapshot, ProjectDetailsService, persist_snapshot

_log = logging.getLogger(__name__)

NO_EXPORT = (
    "No course materials yet. CT Studio lists them after the course model is exported from "
    "Blender (Build test)."
)
DAMAGED = (
    "The record of the last Blender export cannot be read, so the course materials are not "
    "known. Export again (Build test) to list them."
)
MANUAL = (
    "The course model is your own file (manual mode), so CT Studio does not change its "
    "materials. Switch the course model to auto to choose material settings here."
)


@dataclass(frozen=True)
class MaterialsSnapshot:
    details: DetailsSnapshot
    materials: tuple[DaeMaterial, ...]
    alpha: Mapping[str, AlphaClass]  # picture file name → alpha class; unreadable left out
    note: str | None  # why there are no rows
    built: Mapping[str, tuple[BrresLayer, ...]] | None = None  # BRRES material → its layers
    captured: tuple[str, ...] = ()  # kept BrawlCrate edits, by BRRES material name
    edited: bool = False  # the built course model was changed outside CT Studio
    by_abmatt: bool = False  # ABMatt makes or made the model: captured edits cannot go back

    @property
    def overrides(self) -> Table:
        return self.details.manifest.components.course_model.materials

    @property
    def naming(self) -> Naming:
        """How the build names BRRES materials (what ``captured`` holds)."""
        backend = self.details.manifest.components.course_model.backend
        return "id" if backend == "abmatt" else "name"

    @property
    def unused(self) -> tuple[str, ...]:
        """Kept edits for materials the last export does not have (none without an export:
        ``load`` reads them only with one)."""
        have = {m.name if self.naming == "name" else m.id for m in self.materials}
        return tuple(name for name in self.captured if name not in have)

    def rules(self, overrides: Table | None = None) -> tuple[MaterialRule, ...]:
        """The rules with the saved overrides, or with ``overrides`` (unsaved edits)."""
        chosen = self.overrides if overrides is None else overrides
        return material_rules(
            self.materials, self.alpha, chosen, captured=self.captured, naming=self.naming
        )

    def unknown(self, overrides: Table | None = None) -> tuple[str, ...]:
        """Overrides for materials the last export does not have, and those under a
        material's id that the override under its name hides."""
        if self.note is not None:
            return ()
        chosen = self.overrides if overrides is None else overrides
        return unknown_overrides(self.materials, chosen)


@dataclass(frozen=True)
class ForgetResult:
    snapshot: MaterialsSnapshot  # read again after forgetting (or trying to)
    forgotten: tuple[str, ...]  # whose kept edits were dropped (empty on a problem)
    problem: str | None  # why nothing, or not everything, was forgotten


@dataclass(frozen=True)
class CaptureResult:
    snapshot: MaterialsSnapshot  # read again after capturing (or trying to)
    summary: str | None  # what was kept, left out and could not be used
    problem: str | None  # why nothing was captured


KEEP_ONE = "ctstudio capture --material NAME keeps one"


class MaterialsService:
    """Blocking reads and saves; the caller owns the worker and the project's lifetime."""

    def __init__(self, analyzer: TextureAnalyzer | None = None) -> None:
        self._analyzer = analyzer if analyzer is not None else TextureAnalyzer()

    def load(self, project: Project) -> MaterialsSnapshot:
        details = ProjectDetailsService().load(project)
        if details.manifest.components.course_model.mode != "auto":
            return MaterialsSnapshot(details, (), {}, MANUAL)
        try:
            last = last_export(details.root)
            manifest = last.manifest if last is not None else None
            dae, *pictures = recorded_files(details.root, "course_model", manifest)
        except BridgeFileError:
            return MaterialsSnapshot(details, (), {}, DAMAGED)
        except OSError as exc:
            raise ProjectError(
                "Could not list the course materials.",
                hint="Check the project folder's permissions, then open the window again.",
                details=str(exc),
            ) from exc
        if manifest is None or all(r.file != dae.name for r in manifest.exports):
            return MaterialsSnapshot(details, (), {}, NO_EXPORT)
        try:
            materials = material_textures(dae)
        except DaeReadError as exc:
            _log.warning("Course materials unknown: %s (%s)", exc.user_message, exc.details)
            return MaterialsSnapshot(details, (), {}, f"{exc.user_message} {exc.hint}")
        alpha = self._alpha(pictures)
        captured = kept_materials(details.root / CAPTURED_DIR / PART)
        edited = bool(edited_files(project, PART))
        abmatt = made_by_abmatt(details.root, details.manifest)
        built = _built(details)
        return MaterialsSnapshot(details, materials, alpha, None, built, captured, edited, abmatt)

    def capture(self, project: Project) -> CaptureResult:
        """Keep the material edits of the edited course model, then read everything again."""
        configured, unread = configured_rszst()
        try:
            captured = capture_edit(project, find_rszst(configured))
            summary = brief(captured, project.root, keep_one=KEEP_ONE)
            problem = None
        except CTStudioError as exc:
            summary, problem = None, str(exc)
        if unread is not None:
            problem = f"{problem or summary}\n{unread} RiiStudio CLI was looked for without it."
        return CaptureResult(self.load(project), summary, problem)

    def forget(self, project: Project, materials: tuple[str, ...]) -> ForgetResult:
        """Drop the kept edits of ``materials``, then read everything again."""
        try:
            done = forget_captured(project, materials).materials
            problem = None
        except ProjectError as exc:
            done, problem = (), str(exc)
        return ForgetResult(self.load(project), done, problem)

    def _alpha(self, pictures: list[Path]) -> dict[str, AlphaClass]:
        outcomes = self._analyzer.analyze_all(pictures)
        return {
            path.name: found.alpha
            for path, found in zip(pictures, outcomes, strict=True)
            if isinstance(found, TextureAnalysis)
        }

    def save(
        self, project: Project, snapshot: MaterialsSnapshot, overrides: Table
    ) -> MaterialsSnapshot:
        """Save ``overrides`` over ``snapshot``; the same overrides write nothing."""
        manifest = snapshot.details.manifest
        course = replace(manifest.components.course_model, materials=dict(overrides))
        manifest = replace(manifest, components=replace(manifest.components, course_model=course))
        try:
            details = persist_snapshot(
                project, snapshot.details, manifest, what="material settings"
            )
        except (OSError, ValueError, RuntimeError) as exc:
            raise ProjectError(
                "Could not save the material settings.",
                hint="Check the project folder's permissions and free disk space, then try again.",
                details=str(exc),
            ) from exc
        return replace(snapshot, details=details)


def _built(details: DetailsSnapshot) -> dict[str, tuple[BrresLayer, ...]] | None:
    info = built_model(details.root, details.manifest)
    if info is None:
        return None
    course = [model for model in info.models if model.name == MODEL] or info.models[:1]
    return {m.name: m.layers for model in course for m in model.materials}


def configured_rszst() -> tuple[Path | None, str | None]:
    """RiiStudio CLI's path in Settings → Tools, and why the settings could not be read
    (they then count as none)."""
    try:
        return settings.load().configured().get("rszst"), None
    except SettingsError as exc:
        return None, exc.user_message
