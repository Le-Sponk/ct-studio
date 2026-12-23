"""Closing Course textures… or Course materials… with unsaved choices asks first (P7-GATE).

Escape, Cancel and the title bar's close all reach ``reject``: with unsaved choices it asks
"Discard … and close?" (Cancel is the default and keeps the window and its choices); without
any it closes at once. Closing the main window meanwhile asks the same and stays open.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QDialogButtonBox, QMessageBox, QWidget
from pytestqt.qtbot import QtBot
from test_materials_dialog import TRANSPARENCY, choose, materials, materials_project, saved
from test_new_project_window import quiet_services
from test_textures_dialog import FORMAT, edit_cell, saved_overrides, textures
from textures_helpers import course_project
from waits import settled

from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.materials_model import CULL
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.materials_dialog import MaterialsDialog
from ctstudio.gui.views.project_details import ProjectDetailsDialog
from ctstudio.gui.views.textures_dialog import TexturesDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def asked(qtbot: QtBot, dialog: ProjectDetailsDialog) -> QMessageBox:
    shown = settled(qtbot, lambda: dialog.question is not None and dialog.question.isVisible())
    assert shown, "nothing asked before the unsaved choices were lost"
    question = dialog.question
    assert question is not None
    return question


def answer(qtbot: QtBot, question: QMessageBox, button: QMessageBox.StandardButton) -> None:
    clicked = question.button(button)
    assert clicked is not None
    clicked.click()
    assert settled(qtbot, lambda: not question.isVisible()), "the question stayed open"


def closed(qtbot: QtBot, dialog: ProjectDetailsDialog) -> None:
    assert settled(qtbot, lambda: not dialog.isVisible()), "the window did not close"


def escape(dialog: ProjectDetailsDialog) -> None:
    QTest.keyClick(dialog, Qt.Key.Key_Escape)


def test_escape_with_unsaved_texture_choices_asks(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, _services):
        assert not dialog.unsaved
        edit_cell(dialog, "road.png", FORMAT, "IA8")
        assert dialog.unsaved
        escape(dialog)
        question = asked(qtbot, dialog)
        assert question.text() == "Discard your unsaved changes to the course textures and close?"
        assert question.defaultButton() is question.button(QMessageBox.StandardButton.Cancel)
        dialog.reject()  # asked once only
        assert dialog.question is question
        answer(qtbot, question, QMessageBox.StandardButton.Cancel)
        assert dialog.isVisible() and dialog.question is None and dialog.unsaved
        cancel = dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert cancel is not None
        cancel.click()
        answer(qtbot, asked(qtbot, dialog), QMessageBox.StandardButton.Discard)
        closed(qtbot, dialog)
        assert not dialog.saved
    assert saved_overrides(project) == {}


def test_closing_unsaved_material_choices_asks(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    with materials(qtbot, project) as (dialog, _services):
        choose(dialog, 1, TRANSPARENCY, "cutout")
        dialog.close()  # the title bar's close
        question = asked(qtbot, dialog)
        assert question.text() == (
            "Discard your unsaved changes to the course materials and close?"
        )
        answer(qtbot, question, QMessageBox.StandardButton.Cancel)
        assert dialog.isVisible() and dialog.unsaved
        escape(dialog)
        answer(qtbot, asked(qtbot, dialog), QMessageBox.StandardButton.Discard)
        closed(qtbot, dialog)
    assert saved(project) == {}


def test_nothing_unsaved_closes_at_once(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        escape(dialog)
        closed(qtbot, dialog)
        assert dialog.question is None


@pytest.mark.parametrize("still_open", [False, True], ids=["in the table", "open in a cell"])
def test_closing_the_window_asks_and_stays_open(
    qtbot: QtBot, tmp_path: Path, still_open: bool
) -> None:
    made: list[TexturesDialog] = []

    def make(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        made.append(TexturesDialog(services, parent=parent))
        return made[-1]

    window = MainWindow(quiet_services(), edit_textures=make)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window.welcome.busy)
    window._opened(course_project(tmp_path))  # pyright: ignore[reportPrivateUsage]
    qtbot.waitUntil(lambda: not window.dashboard.busy)
    try:
        window.textures_action.trigger()
        dialog = made[0]
        qtbot.waitUntil(lambda: not dialog.busy)
        if still_open:
            open_cell_choice(dialog)
        else:
            edit_cell(dialog, "road.png", FORMAT, "IA8")
        assert not window.close()
        assert window.isVisible() and dialog.isVisible()
        question = asked(qtbot, dialog)
        # asked, not refused: the dashboard stays, with no "still stopping" note
        assert window.dashboard.isVisible() and not window.welcome.isVisible()
        answer(qtbot, question, QMessageBox.StandardButton.Discard)
        assert settled(qtbot, lambda: not window.services.editing), "the window held the project"
    finally:
        window.close()
    assert not window.isVisible()


def open_cell_choice(dialog: TexturesDialog) -> None:
    """Pick IA8 in glass.png's format cell and leave its list open (not yet in the table)."""
    dialog.table.edit(dialog.table.model().index(1, FORMAT))
    box = dialog.findChild(QComboBox, "textureFormatEditor")
    assert isinstance(box, QComboBox)
    box.setCurrentIndex(box.findData("IA8"))
    box.activated.emit(box.currentIndex())
    assert dialog.editors.editing and not dialog.model.changed


def test_a_choice_still_open_in_a_cell_counts_when_closing(qtbot: QtBot, tmp_path: Path) -> None:
    """P7-GATE verification: the title bar's close came here with the choice still open in
    its cell, so nothing looked unsaved and the window closed without asking."""
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, _services):
        open_cell_choice(dialog)
        dialog.close()
        question = asked(qtbot, dialog)
        assert dialog.unsaved and not dialog.editors.editing
        answer(qtbot, question, QMessageBox.StandardButton.Cancel)
        assert dialog.isVisible() and dialog.unsaved
        dialog.close()
        answer(qtbot, asked(qtbot, dialog), QMessageBox.StandardButton.Discard)
        closed(qtbot, dialog)
    assert saved_overrides(project) == {}


def open_material_cell(dialog: MaterialsDialog, picked: bool) -> None:
    """Choose "back" in the first material's sides cell; ``picked`` clicks it, otherwise the
    list only moved (the wheel), so the choice is not yet in the table."""
    dialog.table.setCurrentIndex(dialog.model.index(0, CULL))
    dialog.table.edit(dialog.model.index(0, CULL))
    box = dialog.table.findChild(QComboBox, "materialChoiceEditor")
    assert isinstance(box, QComboBox)
    box.setCurrentIndex(box.findData("back"))
    if picked:
        box.activated.emit(box.currentIndex())
    else:
        assert not dialog.model.changed


@pytest.mark.parametrize("picked", [False, True], ids=["moved", "picked"])
def test_a_material_choice_open_in_a_cell_counts_when_closing(
    qtbot: QtBot, tmp_path: Path, picked: bool
) -> None:
    """P7-GATE verification 2: the Course materials… half of the open-cell fix."""
    project = materials_project(tmp_path)
    with materials(qtbot, project) as (dialog, _services):
        open_material_cell(dialog, picked)
        dialog.close()
        question = asked(qtbot, dialog)
        assert dialog.unsaved
        answer(qtbot, question, QMessageBox.StandardButton.Cancel)
        assert dialog.isVisible()
        dialog.close()
        answer(qtbot, asked(qtbot, dialog), QMessageBox.StandardButton.Discard)
        closed(qtbot, dialog)
    assert saved(project) == {}


def test_a_material_choice_open_in_a_cell_stops_the_main_window_closing(
    qtbot: QtBot, tmp_path: Path
) -> None:
    made: list[MaterialsDialog] = []

    def make(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        made.append(MaterialsDialog(services, parent=parent))
        return made[-1]

    window = MainWindow(quiet_services(), edit_materials=make)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window.welcome.busy)
    window._opened(materials_project(tmp_path))  # pyright: ignore[reportPrivateUsage]
    qtbot.waitUntil(lambda: not window.dashboard.busy)
    try:
        window.materials_action.trigger()
        dialog = made[0]
        qtbot.waitUntil(lambda: not dialog.busy)
        open_material_cell(dialog, picked=False)
        assert not window.close()
        assert window.isVisible() and dialog.isVisible()
        question = asked(qtbot, dialog)
        # asked, not refused: the dashboard stays, with no "still stopping" note
        assert window.dashboard.isVisible() and not window.welcome.isVisible()
        assert not window.close(), "closing again while asked"
        assert dialog.question is question, "asked once only"
        answer(qtbot, question, QMessageBox.StandardButton.Discard)
        assert settled(qtbot, lambda: not window.services.editing), "the window held the project"
    finally:
        window.close()
    assert not window.isVisible()
