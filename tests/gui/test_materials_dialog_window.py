"""P7-T04d3: Project → Course materials… in the main window, the worker, and pictures.

The load (the DAE and the pictures' transparency) runs on the window's joined worker, never
on the GUI thread. Pictures of every state, light and dark, are saved under the test's
temporary folder and in ``tests/artifacts/screens/``.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from PySide6.QtWidgets import QAbstractItemView, QApplication, QMenu, QWidget
from pytestqt.qtbot import QtBot
from test_component_mode_visual import dark_palette
from test_mapping_dialog_visual import picture
from test_materials_dialog import choose, materials, materials_project, select, with_saved
from test_new_project_window import quiet_services
from waits import settled

from ctstudio.core.errors import ProjectError
from ctstudio.core.materials.overrides import Table
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.project import Project
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.materials_model import CULL, TRANSPARENCY, WRAP_V
from ctstudio.gui.materials_service import MaterialsService, MaterialsSnapshot
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.materials_dialog import MaterialsDialog
from ctstudio.gui.views.project_details import ProjectDetailsDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


class Recorded(MaterialsService):
    """The real service, recording the threads it runs on."""

    def __init__(self) -> None:
        super().__init__()
        self.threads: list[threading.Thread] = []

    def load(self, project: Project) -> MaterialsSnapshot:
        self.threads.append(threading.current_thread())
        return super().load(project)

    def save(
        self, project: Project, snapshot: MaterialsSnapshot, overrides: Table
    ) -> MaterialsSnapshot:
        self.threads.append(threading.current_thread())
        return super().save(project, snapshot, overrides)


def project_menu(window: MainWindow) -> QMenu:
    found = [a.menu() for a in window.menuBar().actions() if a.text() == "&Project"]
    assert len(found) == 1 and isinstance(found[0], QMenu), "no Project menu"
    return found[0]


def test_the_project_menu_opens_the_window(qtbot: QtBot, tmp_path: Path) -> None:
    made: list[MaterialsDialog] = []
    work = Recorded()

    def make(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        made.append(MaterialsDialog(services, service=work, parent=parent))
        return made[-1]

    window = MainWindow(quiet_services(), edit_materials=make)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window.welcome.busy)
    window._opened(materials_project(tmp_path))  # pyright: ignore[reportPrivateUsage]
    qtbot.waitUntil(lambda: not window.dashboard.busy)
    try:
        project_menu(window).aboutToShow.emit()
        assert window.materials_action.isEnabled()
        assert window.materials_action.text() == "Course &materials…"
        assert window.materials_action in project_menu(window).actions()
        window.materials_action.trigger()
        assert len(made) == 1 and made[0].isVisible() and made[0].parent() is window
        assert window.services.editing
        assert settled(qtbot, lambda: not made[0].busy)
        assert made[0].model.rowCount() == 3
        choose(made[0], 2, WRAP_V, "mirror")
        project_menu(window).aboutToShow.emit()  # the Textures window reads the wrap: closed
        assert not window.textures_action.isEnabled() and not window.materials_action.isEnabled()
        made[0].save_button.click()
        assert settled(qtbot, lambda: not window.services.editing)
        assert made[0].saved and len(work.threads) == 2
        assert threading.main_thread() not in work.threads
        project = window.services.project
        assert project is not None
        assert dict(project.manifest.components.course_model.materials) == {
            "fence": MaterialOverride(wrap_v="mirror")
        }
    finally:
        window.close()


def test_the_selected_materials_notes_in_full(qtbot: QtBot, tmp_path: Path) -> None:
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        assert dialog.details.text() == ""
        select(dialog, 1)
        assert dialog.details.text() == f"window: {dialog.model.note(1)}"
        assert "Harry Potter" in dialog.details.text()
        select(dialog, 0)
        assert dialog.details.text() == ""  # no notes
        choose(dialog, 0, TRANSPARENCY, "cutout")
        assert dialog.details.text().startswith("Road Main: ")
        assert "not see-through for now" in dialog.details.text()
        select(dialog, 0, 1)
        assert dialog.details.text() == ""


def test_a_read_only_project_cannot_be_changed(qtbot: QtBot, tmp_path: Path) -> None:
    holder = materials_project(tmp_path)
    try:
        with materials(qtbot, Project.open(holder.root)) as (dialog, _services):
            assert dialog.problem.text().startswith("Course materials cannot be edited now.")
            assert dialog.model.rowCount() == 0
            select(dialog)
            assert not dialog.save_button.isEnabled() and not dialog.reset_button.isEnabled()
            assert dialog.forget_unused_button.isHidden(), "no stray button without a table"
            assert not dialog.forget_button.isEnabled()
            triggers = dialog.table.editTriggers()
            assert triggers == QAbstractItemView.EditTrigger.NoEditTriggers
    finally:
        holder.close()


class HeldSave(MaterialsService):
    def __init__(self) -> None:
        super().__init__()
        self.gate = threading.Event()

    def save(
        self, project: Project, snapshot: MaterialsSnapshot, overrides: Table
    ) -> MaterialsSnapshot:
        assert self.gate.wait(10)
        return super().save(project, snapshot, overrides)


def test_nothing_changes_while_saving(qtbot: QtBot, tmp_path: Path) -> None:
    services = quiet_services()
    services.adopt(materials_project(tmp_path))
    work = HeldSave()
    dialog = MaterialsDialog(services, service=work)
    qtbot.addWidget(dialog)
    dialog.open()
    try:
        assert settled(qtbot, lambda: not dialog.busy)
        choose(dialog, 0, CULL, "back")
        select(dialog, 0)
        assert dialog.reset_button.isEnabled()
        dialog.save_button.click()
        assert dialog.busy and not dialog.reset_button.isEnabled()
        assert dialog.table.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers
        assert not dialog.save_button.isEnabled()
        work.gate.set()
        qtbot.waitUntil(lambda: not dialog.isVisible())
        assert dialog.saved
    finally:
        work.gate.set()
        dialog.reject()
        assert services.shutdown(10)


class Failing(MaterialsService):
    def load(self, project: Project) -> MaterialsSnapshot:
        del project
        raise ProjectError("The project file cannot be read.", hint="Open it again.")


def test_a_failed_load_says_why(qtbot: QtBot, tmp_path: Path) -> None:
    services = quiet_services()
    services.adopt(materials_project(tmp_path))
    dialog = MaterialsDialog(services, service=Failing())
    qtbot.addWidget(dialog)
    dialog.open()
    try:
        assert settled(qtbot, lambda: not dialog.busy)
        assert dialog.problem.text().startswith(
            "Could not read the course materials. The project file cannot be read."
        )
        assert dialog.model.rowCount() == 0 and not dialog.save_button.isEnabled()
    finally:
        dialog.reject()
        assert services.shutdown(10)


def _pictures(qtbot: QtBot, tmp_path: Path, shots: Path, theme: str) -> None:
    saved = {"gone": MaterialOverride(cull="back"), "fence": MaterialOverride(cull="none")}
    with materials(qtbot, with_saved(materials_project(tmp_path / "a"), saved)) as (dialog, _s):
        choose(dialog, 1, CULL, "back")
        select(dialog, 1)
        picture(qtbot, dialog, shots, f"p7-t04d3-materials{theme}.png")
    with materials(qtbot, Project.create(tmp_path / "b" / "Leer", "Leer")) as (dialog, _s):
        picture(qtbot, dialog, shots, f"p7-t04d3-materials-no-export{theme}.png")


@pytest.mark.parametrize("theme", ["", "-dark"])
def test_materials_dialog_screenshots(qtbot: QtBot, tmp_path: Path, theme: str) -> None:
    shots = tmp_path / "shots"
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    original = dark_palette(app) if theme else app.palette()
    try:
        _pictures(qtbot, tmp_path, shots, theme)
    finally:
        app.setPalette(original)
    assert sorted(path.name for path in shots.iterdir()) == sorted(
        f"p7-t04d3-materials{state}{theme}.png" for state in ("", "-no-export")
    )
