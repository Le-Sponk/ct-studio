"""The collection mapping on disk and in Blender; blocking, call from a worker (P6-T02c1).

``MappingService.load`` reads the project file the way Project details does, inspects the
project's ``.blend`` with the configured Blender (``core/bridge/run.run_inspection``, output and
``blender.log`` in ``.ctstudio/inspect/``; cancellable) and suggests a collection per part with
the user's own collection names (``core/bridge/mapping.suggest``). It refuses a read-only or
closed project: another CT Studio holding the project uses the same inspection folder.
``save`` writes the chosen collections into the project file's ``[blender.collections]``
through Project details' stale-input checks (``persist_snapshot``) and marks them
``reviewed``; an empty name means "not in Blender" (the minimap is then made from the
collision). Until a mapping was saved, ``MappingSnapshot.saved`` is None and the dialog offers
the suggestion. The service never publishes the manifest: the dialog does that on the GUI
thread after joining the worker.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from ctstudio.core.bridge.addon import ADDON_COMMIT, addon_dir
from ctstudio.core.bridge.inspection import Inspection
from ctstudio.core.bridge.job import Job
from ctstudio.core.bridge.mapping import DEFAULT_SYNONYMS, SuggestedMapping, Synonyms, suggest
from ctstudio.core.bridge.mapping_names import PARTS, Part
from ctstudio.core.bridge.run import run_inspection
from ctstudio.core.errors import ProjectError
from ctstudio.core.project import settings
from ctstudio.core.project.manifest import BlenderCollections
from ctstudio.core.project.project import Project
from ctstudio.core.tools.process import CancelToken
from ctstudio.gui.project_details import DetailsSnapshot, ProjectDetailsService, persist_snapshot

INSPECT_FOLDER = (".ctstudio", "inspect")
LOG_NAME = "blender.log"
WHAT = "Blender collections"
type Inspect = Callable[[Job, Path | None, CancelToken | None], Inspection]
type Chosen = Mapping[Part, str | None]


@dataclass(frozen=True)
class MappingSnapshot:
    """What the review dialog shows: the project file as read, what Blender found, the
    suggestion and the mapping saved in the project file (None: never saved;
    ``saved[part]`` None: no collection for that part)."""

    details: DetailsSnapshot
    inspection: Inspection
    suggestion: SuggestedMapping
    saved: Mapping[Part, str | None] | None
    synonyms: Synonyms = field(default_factory=lambda: DEFAULT_SYNONYMS)  # for the notes


def _run(job: Job, executable: Path | None, cancel: CancelToken | None) -> Inspection:
    return run_inspection(
        job, executable=executable, cancel=cancel, log_path=job.out_dir / LOG_NAME
    )


class MappingService:
    """Blocking disk and Blender work; the caller owns project and worker lifetimes."""

    def __init__(
        self,
        *,
        inspect: Inspect = _run,
        settings_path: Path | None = None,
        addon: Path | None = None,
    ) -> None:
        self._inspect = inspect
        self._settings_path = settings_path
        self._addon = addon if addon is not None else addon_dir()

    def load(self, project: Project, *, cancel: CancelToken | None = None) -> MappingSnapshot:
        """Read the project file, inspect its ``.blend`` and suggest a mapping."""
        if project.read_only:
            raise ProjectError(
                "Cannot inspect the Blender source of a read-only or closed project.",
                hint="Reopen the project for editing, then try again.",
            )
        details = ProjectDetailsService().load(project)
        blend = _blend(details)
        user = settings.load(self._settings_path)
        if not (self._addon / "__init__.py").is_file():
            raise ProjectError(
                "The Blender add-on that comes with CT Studio is missing.",
                hint="Installed copies of CT Studio do not bundle it yet; use a source checkout "
                "and run `git submodule update --init`.",
                details=str(self._addon),
            )
        out = project.root.joinpath(*INSPECT_FOLDER)
        try:
            out.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ProjectError(
                "Could not make the folder for Blender's inspection.",
                hint="Check that the project folder is writable.",
                details=f"{out}: {exc.strerror or exc}",
            ) from exc
        job = Job(blend, out, self._addon, ADDON_COMMIT, (), inspect=True)
        inspection = self._inspect(job, user.configured().get("blender"), cancel)
        synonyms = user.collection_synonyms()
        suggestion = suggest(inspection.scene, synonyms)
        saved = _saved(details.manifest.blender.collections)
        return MappingSnapshot(details, inspection, suggestion, saved, synonyms)

    def save(self, project: Project, snapshot: DetailsSnapshot, chosen: Chosen) -> DetailsSnapshot:
        """Persist the chosen collection per part (None: none); the UI publishes the result."""
        if set(chosen) != set(PARTS):
            raise ValueError(f"a collection (or None) is needed for each of {', '.join(PARTS)}")
        manifest = snapshot.manifest
        names = {part: chosen[part] or "" for part in PARTS}
        collections = replace(manifest.blender.collections, **names, reviewed=True)
        blender = replace(manifest.blender, collections=collections)
        try:
            return persist_snapshot(
                project, snapshot, replace(manifest, blender=blender), what=WHAT
            )
        except (OSError, ValueError, RuntimeError) as exc:
            raise ProjectError(
                f"Could not save the {WHAT}.",
                hint="Check permissions and free disk space, then reopen the window.",
                details=str(exc),
            ) from exc


def _blend(details: DetailsSnapshot) -> Path:
    text = details.manifest.project.blend
    if not text:
        raise ProjectError(
            "This project has no Blender source.",
            hint="Choose the .blend file in Project details first.",
        )
    blend = details.root / text  # an absolute path (outside the project) replaces the root
    if not blend.is_file():
        raise ProjectError(
            "The project's Blender source is missing.",
            hint="Find the .blend file again in Project details.",
            details=str(blend),
        )
    return blend


def _saved(collections: BlenderCollections) -> dict[Part, str | None] | None:
    if not collections.reviewed:
        return None
    names: dict[Part, str] = {
        "kcl": collections.kcl,
        "course": collections.course,
        "skybox": collections.skybox,
        "minimap": collections.minimap,
    }
    return {part: name or None for part, name in names.items()}
