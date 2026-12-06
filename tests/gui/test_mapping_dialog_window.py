"""P6-T02c2: Project → Blender collections… in the main window, and its saved result."""

from __future__ import annotations

from pathlib import Path

import pytest
from mapping_helpers import GatedBlender, GatedMapping, mapping_project, pick
from PySide6.QtWidgets import QMenu, QWidget
from pytestqt.qtbot import QtBot
from test_new_project_window import quiet_services
from waits import settled

from ctstudio.core.project.project import Project
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.mapping_dialog import MappingDialog
from ctstudio.gui.views.project_details import ProjectDetailsDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def window_with_mapping(
    qtbot: QtBot, folder: Path, project: Project | None = None
) -> tuple[MainWindow, list[MappingDialog]]:
    made: list[MappingDialog] = []

    def make(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        work = GatedMapping(GatedBlender(), folder)
        made.append(MappingDialog(services, service=work, parent=parent))
        return made[-1]

    window = MainWindow(quiet_services(), edit_mapping=make)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window.welcome.busy)
    window._opened(  # pyright: ignore[reportPrivateUsage] - the welcome page's signal
        project if project is not None else mapping_project(folder)
    )
    qtbot.waitUntil(lambda: not window.dashboard.busy)
    return window, made


def project_menu(window: MainWindow) -> QMenu:
    found = [a.menu() for a in window.menuBar().actions() if a.text() == "&Project"]
    assert len(found) == 1 and isinstance(found[0], QMenu), "no Project menu"
    return found[0]


def test_the_project_menu_opens_the_dialog_and_a_save_republishes(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window, made = window_with_mapping(qtbot, tmp_path)
    project = window.services.project
    assert project is not None
    published: list[bool] = []
    shown = window.dashboard.set_project

    def set_project(opened: Project, *, changed: bool = False) -> None:
        published.append(changed)
        shown(opened, changed=changed)

    monkeypatch.setattr(window.dashboard, "set_project", set_project)
    try:
        project_menu(window).aboutToShow.emit()
        assert window.mapping_action.isEnabled()
        assert window.mapping_action.text() == "&Blender collections…"
        assert window.mapping_action in project_menu(window).actions()
        window.mapping_action.trigger()
        assert len(made) == 1
        dialog = made[0]
        assert dialog.isVisible() and dialog.parent() is window
        assert window.services.editing and not window.new_project_action.isEnabled()
        assert settled(qtbot, lambda: not dialog.busy)
        pick(dialog, "minimap", "Skybox")
        dialog.save_button.click()
        assert settled(qtbot, lambda: not window.services.editing)
        assert dialog.saved and published == [True], "the saved manifest was not republished"
        assert project.manifest.blender.collections.minimap == "Skybox"
        assert window.new_project_action.isEnabled()
        qtbot.waitUntil(lambda: not window.dashboard.busy)  # the statuses are checked again
        project_menu(window).aboutToShow.emit()
        assert window.mapping_action.isEnabled()
    finally:
        window.close()


@pytest.mark.parametrize("blocked", ["read_only", "building"])
def test_the_action_is_off_and_refused_while_editing_is_not_allowed(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blocked: str
) -> None:
    holder = mapping_project(tmp_path)
    opened = Project.open(holder.root) if blocked == "read_only" else holder
    window, made = window_with_mapping(qtbot, tmp_path, opened)
    try:
        with monkeypatch.context() as patcher:
            if blocked == "building":
                project_menu(window).aboutToShow.emit()
                assert window.mapping_action.isEnabled()  # stale: the build starts after this
                patcher.setattr(type(window.services.build), "running", property(lambda _s: True))
            window.mapping_action.trigger()
            assert made == [] and not window.services.editing
            project_menu(window).aboutToShow.emit()
            assert not window.mapping_action.isEnabled()
    finally:
        window.close()
        holder.close()
