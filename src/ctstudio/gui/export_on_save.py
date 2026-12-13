"""Export when the .blend is saved (P6-T05b; ARCHITECTURE §10, §11).

``ExportOnSave`` hears ``WatcherBridge.blend_saved`` (the project watcher's folder watch sees
Blender's write-then-rename save and leaves out ``.blend1``/``.blend@``) and waits
``DELAY_MS`` after the last save (a single-shot timer, restarted by each save). Then, if the
shown project still exports on save (``source_text.exports_on_save``: chosen, writable, a
``.blend`` and a part made in Blender), one export is queued; it starts as soon as the
dashboard could start Export now (``DashboardBuilds.ready``), through the same build owner,
and the bar says a save started it, but never while a newer save's quiet time runs. Further
saves while it waits add nothing. Showing another project, or closing the window
(``closing``), drops the waiting save and the queued export, and so does a run that exports
the .blend as saved so far: one that started (``DashboardBuilds.run_started``) before any newer
save and whose steps include the export (``run_planned``). Today that is Export now; a build
joins when P7/P8 put the export into it.

The choice is saved in the project file (``[blender] export_on_save``) by
``ExportOptionService`` on a joined worker, owning ``services.editing`` meanwhile; the saved
manifest is published to the open project after the join and the dashboard is bound to it
again (as ``DashboardAssign.completed`` does), so offers made for it stay valid.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer

from ctstudio.core.build.blender_export import STEP_ID as EXPORT_STEP
from ctstudio.core.errors import CTStudioError, ProjectError
from ctstudio.core.project.project import Project
from ctstudio.gui.joined_worker import JoinedWorker
from ctstudio.gui.project_details import DetailsSnapshot, ProjectDetailsService, persist_snapshot
from ctstudio.gui.source_text import exports_on_save

if TYPE_CHECKING:
    from ctstudio.gui.views.dashboard import Dashboard

_LOG = logging.getLogger(__name__)
DELAY_MS = 2000  # after the last save: Blender writes a save in several steps
WORKER_NAME = "ctstudio-export-choice"
EDITING = "Another window is editing this project. Close it first."
WHAT = "export settings"  # in refusals: "its export settings were not saved"


class ExportOptionService:
    """Blocking: saves the choice into the project file; call it from a worker."""

    def save(self, project: Project, on: bool) -> DetailsSnapshot:
        snapshot = ProjectDetailsService().load(project)
        blender = replace(snapshot.manifest.blender, export_on_save=on)
        manifest = replace(snapshot.manifest, blender=blender)
        try:
            return persist_snapshot(project, snapshot, manifest, what=WHAT)
        except (OSError, ValueError, RuntimeError) as exc:
            raise ProjectError(
                f"Could not save the {WHAT}.",
                hint="Check the project folder's permissions and free disk space, then try again.",
                details=str(exc),
            ) from exc


class ExportOnSave(QObject):
    def __init__(self, page: Dashboard, *, delay_ms: int = DELAY_MS) -> None:
        super().__init__(page)
        self.page = page
        self.service = ExportOptionService()
        self.pending = False  # one export waits for the dashboard to be free
        self._saves = 0  # saves of the shown project's .blend heard so far
        self._at_start: int | None = None  # ``_saves`` when the page's latest run started
        self._choice: tuple[Project, bool] | None = None  # being saved
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(delay_ms)
        self.timer.timeout.connect(self._quiet)
        self._worker = JoinedWorker(
            WORKER_NAME,
            self._saved,
            logger=_LOG,
            failure="Saving the export choice failed",
            parent=self,
        )
        page.services.watcher.blend_saved.connect(self._blend_saved)
        page.builds.run_started.connect(self._run_started)
        page.builds.run_planned.connect(self._run_planned)
        page.source.export_on_save_requested.connect(self.choose)

    def bind(self) -> None:
        """Another project (or the same one again) is shown: forget saves of the last one."""
        self.timer.stop()
        self.pending = False

    def closing(self, on: bool) -> None:
        """The window starts closing (``on``; drop what waits, start nothing) or stays open."""
        self.page.builds.closing = on
        if on:
            self.bind()

    def _run_started(self) -> None:
        self._at_start = self._saves

    def _run_planned(self, steps: object) -> None:
        """The page's run said its steps: one exporting the .blend as saved drops our wait."""
        at_start, self._at_start = self._at_start, None
        if isinstance(steps, tuple) and EXPORT_STEP in steps and at_start == self._saves:
            self.bind()  # no save since it started: it exports all of them

    def _project(self) -> Project | None:
        """The shown project when a save of its ``.blend`` exports it, else None."""
        project = self.page.shown_project
        return project if exports_on_save(project) else None

    def _blend_saved(self, root: object) -> None:
        project = self._project()
        if project is not None and root == project.root:
            self._saves += 1
            self.timer.start()  # (re)start: wait for the last save of a burst

    def _quiet(self) -> None:
        if self._project() is not None:
            self.pending = True
            self.sync()

    def sync(self) -> None:
        """Start the queued export once the dashboard is free (on every change of state)."""
        if not self.pending:
            return
        if self._project() is None:
            self.pending = False
        elif not self.timer.isActive() and self.page.builds.ready():  # not before a newer save
            self.pending = False
            self.page.builds.start(export=True, saved=True)

    def choose(self, on: bool) -> None:
        """Save the user's choice for the shown project (a click on the card)."""
        project, card = self.page.shown_project, self.page.source
        if project is not None and self.page.services.editing:
            card.show_choice(EDITING)
            return
        if project is None or not self.page.mutable:  # stale: the state changed since
            card.show_choice("")
            return
        if not on:
            self.bind()
        self.page.services.editing = True
        self._choice = (project, on)
        card.hold_choice(on)
        self.page.sync()
        self._worker.start(lambda: self.service.save(project, on))

    def _saved(self, payload: object) -> None:
        self.page.services.editing = False
        choice, self._choice = self._choice, None
        note = ""
        if isinstance(payload, DetailsSnapshot) and choice is not None:
            self._publish(choice[0], payload)
        else:
            note = _failure_note(payload)
        self.page.source.show_choice(note)
        self.page.sync()

    def _publish(self, project: Project, saved: DetailsSnapshot) -> None:
        """It owned editing, so this is still the open project: show the saved manifest."""
        page = self.page
        project.manifest = saved.manifest
        page.outside_edits.bind(project)  # offers are for the manifest shown
        for card in page.cards.values():
            card.bind(project)
        page.recheck()  # shows the outside edits found again


def _failure_note(payload: object) -> str:
    """Why the choice was not saved, each part once: a refusal says it in its own words."""
    if isinstance(payload, CTStudioError):
        hint = f"\nNext: {payload.hint}" if payload.hint else ""
        return f"{payload.user_message}{hint}"
    if isinstance(payload, Exception):
        return (
            f"Could not save the {WHAT}: {str(payload) or type(payload).__name__}\nNext: Try again."
        )
    return f"No project is open; the {WHAT} were not saved."
