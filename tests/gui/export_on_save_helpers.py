"""Shared setup of the "Export when the .blend is saved" tests (P6-T05b).

A real dashboard over real services whose watcher is scripted (``Watchers``: a test reports
a changed path as the real watcher's thread would) and whose builds are ``FakeBuilds``
(nothing runs Blender). The project and its ``.blend`` are synthetic.
"""

from __future__ import annotations

import threading
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

from build_fakes import FakeBuilds
from pytestqt.qtbot import QtBot
from test_watcher_bridge import ScriptedWatcher, Watchers
from waits import settled

from ctstudio.core.components.status import ComponentStatus, ProjectLike
from ctstudio.core.project.project import Project
from ctstudio.gui.build_controller import BuildController
from ctstudio.gui.launch_controller import LaunchController
from ctstudio.gui.services import AppServices
from ctstudio.gui.status_service import StatusService
from ctstudio.gui.views.dashboard import Dashboard
from ctstudio.gui.watcher_bridge import WatcherBridge

DELAY_MS = 150  # the quiet time in these tests (the app's is 2 s)
QUIET_MS = 4 * DELAY_MS  # long enough for a second export to have started, if one would


def no_tools(**_kw: object) -> tuple[()]:
    return ()


class Statuses:
    """Answers at once with no statuses, or waits while ``gate`` is set and not released."""

    def __init__(self) -> None:
        self.gate: threading.Event | None = None
        self.calls = 0  # checks asked for (the worker thread writes it)

    def __call__(self, _project: ProjectLike, _tools: object) -> dict[str, ComponentStatus]:
        self.calls += 1
        gate = self.gate
        if gate is not None:
            assert gate.wait(20)
        return {}


@dataclass
class Board:
    page: Dashboard
    services: AppServices
    project: Project
    watchers: Watchers
    builds: FakeBuilds
    statuses: Statuses

    @property
    def watcher(self) -> ScriptedWatcher:
        return self.watchers.made[-1]

    def save(self, name: str = "course.blend", folder: Path | None = None) -> None:
        """Blender saved ``name`` (in the project folder unless ``folder``)."""
        self.watcher.report((folder or self.project.root) / name)

    def exports(self) -> list[str | None]:
        """What each build planned: ``blender_export`` for an export, None for a build."""
        return [planned.get("only") for planned in self.builds.planned]

    def no_more(self, qtbot: QtBot, count: int) -> bool:
        """``count`` runs were planned, and still only those after the quiet time."""
        if not settled(qtbot, lambda: len(self.builds.planned) >= count):
            return False
        qtbot.wait(QUIET_MS)
        return len(self.builds.planned) == count and not self.services.build.running


def made_project(root: Path, *, on: bool, blend: str | None = "course.blend") -> Project:
    project = Project.create(root, "Pistë 日本")
    (root / "course.blend").write_bytes(b"BLENDER stand-in")
    manifest = project.manifest
    project.save(
        replace(
            manifest,
            project=replace(manifest.project, blend=blend),
            blender=replace(manifest.blender, export_on_save=on),
        )
    )
    return project


@contextmanager
def board(
    qtbot: QtBot,
    folder: Path,
    *,
    on: bool = True,
    blend: str | None = "course.blend",
    project: Project | None = None,
    launch: LaunchController | None = None,
) -> Generator[Board]:
    watchers, fake, statuses = Watchers(), FakeBuilds(), Statuses()
    status = StatusService(evaluate=statuses, find_tools=no_tools, delay_ms=1)
    build = BuildController(plan=fake.plan, build=fake.run)
    bridge = WatcherBridge(make=watchers)
    services = AppServices(status=status, build=build, watcher=bridge, launch=launch)
    if project is None:
        project = made_project(folder / "Pistë 日本", on=on, blend=blend)
    services.adopt(project)
    try:
        page = Dashboard(services)
        qtbot.addWidget(page)
        page.set_project(project)
        page.resize(900, 800)
        page.show()
        page.export_on_save.timer.setInterval(DELAY_MS)
        assert settled(qtbot, lambda: not page.busy)
        yield Board(page, services, project, watchers, fake, statuses)
    finally:
        if statuses.gate is not None:
            statuses.gate.set()
        if fake.gate is not None:
            fake.gate.set()
        assert services.shutdown(10)
