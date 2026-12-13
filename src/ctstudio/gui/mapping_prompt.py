"""Open the collection review after a ``.blend`` is chosen (P6-GATE M1b; ARCHITECTURE §10).

The plan promised it with P6-T02 (and T02b/T02c2): a project gets its ``.blend`` in the
new-project wizard or in Project details, and until the user has reviewed the mapping CT
Studio exports with the default collection names. ``MappingPrompt.chosen(project)`` (the
window calls it after either way of choosing) remembers the wish when ``needs_review`` says so,
and ``sync`` (on every change of what is running) opens Project → Blender collections… as
soon as the window allows it: the first status check of a project just opened is usually
still running. The wish is dropped once the review opens, and when another project, another
``.blend`` or a reviewed mapping makes it moot. Nothing opens while the window closes
(``closing``; a refused close keeps the wish). Nothing is refused: an unreviewed project
still exports, and a missing collection is then a ``BLENDER_COLLECTION_MISSING`` Issue.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject

from ctstudio.core.build.blender_export import export_requests
from ctstudio.core.project.project import Project
from ctstudio.gui.services import AppServices


def needs_review(project: Project | None) -> bool:
    """A writable project with a ``.blend`` that makes a part, whose mapping was never saved."""
    if project is None or project.read_only:
        return False
    manifest = project.manifest
    return (
        bool(manifest.project.blend)
        and not manifest.blender.collections.reviewed
        and bool(export_requests(manifest))
    )


class MappingPrompt(QObject):
    """No ownership: a remembered wish to open the review, and when to act on it."""

    def __init__(
        self,
        services: AppServices,
        can_open: Callable[[], bool],
        open_review: Callable[[], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.services = services
        self._can_open, self._open_review = can_open, open_review
        self._wanted: tuple[Project, str | None] | None = None
        self._before: str | None = None  # the .blend when an editor opened
        self._closing = False
        services.status.updated.connect(self.sync)
        services.status.failed.connect(self.sync)
        services.build.running_changed.connect(self.sync)
        services.launch.busy_changed.connect(self.sync)

    @property
    def pending(self) -> bool:
        return self._wanted is not None

    def chosen(self, project: Project) -> None:
        """A ``.blend`` was chosen for ``project``: review its mapping when it needs one."""
        if needs_review(project):
            self._wanted = (project, project.manifest.project.blend)
            self.sync()

    def editing(self) -> None:
        """A dialog editing the open project opens: remember its ``.blend``."""
        project = self.services.project
        self._before = project.manifest.project.blend if project is not None else None

    def edited(self, saved: bool) -> None:
        """That dialog closed: a saved other ``.blend`` is a choice of one."""
        project = self.services.project
        if saved and project is not None and project.manifest.project.blend != self._before:
            self.chosen(project)
        self.sync()

    def closing(self, on: bool) -> None:
        """The window starts closing (``on``: open nothing, keep the wish) or stays open.

        Stopping a build or a launch on close calls ``sync``; a review opened then would hold
        the project the window is giving back.
        """
        self._closing = on

    def sync(self, *_args: object) -> None:
        """Open the review once it is wanted, still right and allowed."""
        wanted = self._wanted
        if wanted is None or self._closing:
            return
        project, blend = wanted
        current = self.services.project
        if current is not project or project.manifest.project.blend != blend:
            self._wanted = None
        elif not needs_review(project):
            self._wanted = None
        elif self._can_open():
            self._wanted = None
            self._open_review()
