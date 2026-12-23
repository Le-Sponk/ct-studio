"""P7-T04d3: the Course materials window (``gui/views/materials_dialog.py``).

Real service, project file and pictures (generated) and a hand-written DAE where the
course model's Blender export would put it. Edits go through the window as a user makes
them: the table's choice lists, Reset to auto, Save.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from editor_owner_helpers import outcome
from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QStyleOptionViewItem, QWidget
from pytestqt.qtbot import QtBot
from test_materials_service import DAE
from test_new_project_window import quiet_services
from textures_helpers import course_project
from waits import settled

from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.project import Project
from ctstudio.gui.materials_model import CULL, NOTES, TRANSPARENCY, WRAP_U
from ctstudio.gui.materials_service import MANUAL, NO_EXPORT
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.material_editors import MaterialEditors
from ctstudio.gui.views.materials_dialog import MaterialsDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def materials_project(folder: Path, dae: str = DAE) -> Project:
    project = course_project(folder, ("road.png", "glass.png", "fence.png"))
    (project.root / ".ctstudio" / "exports" / "course.dae").write_text(dae, encoding="utf-8")
    return project


def with_saved(project: Project, materials: dict[str, MaterialOverride]) -> Project:
    course = replace(project.manifest.components.course_model, materials=materials)
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    return project


@contextmanager
def materials(qtbot: QtBot, project: Project) -> Generator[tuple[MaterialsDialog, AppServices]]:
    services = quiet_services()
    services.adopt(project)
    dialog = MaterialsDialog(services)
    qtbot.addWidget(dialog)
    dialog.open()
    try:
        qtbot.waitUntil(lambda: not dialog.busy)
        yield dialog, services
    finally:
        idle = settled(qtbot, lambda: not dialog.busy)
        dialog.close_now()  # tests may end with unsaved choices
        assert services.shutdown(10)
        assert idle, "the dialog was still busy at the end of the test"


def cell(dialog: MaterialsDialog, row: int, column: int) -> str:
    return str(dialog.model.index(row, column).data())


def select(dialog: MaterialsDialog, *rows: int) -> None:
    selection = dialog.table.selectionModel()
    selection.clearSelection()
    flags = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
    for row in rows:
        selection.select(dialog.model.index(row, 0), flags)


def choose(dialog: MaterialsDialog, row: int, column: int, value: str) -> list[str]:
    """Change a cell with the list the table opens for it, as a user would (open, pick,
    close); the list's entries are returned."""
    index = dialog.model.index(row, column)
    delegate = dialog.table.itemDelegate()
    assert isinstance(delegate, MaterialEditors)
    holder = QWidget()
    editor = delegate.createEditor(holder, QStyleOptionViewItem(), index)
    delegate.setEditorData(editor, index)
    assert isinstance(editor, QComboBox) and editor.objectName() == "materialChoiceEditor"
    entries = [editor.itemText(i) for i in range(editor.count())]
    assert editor.findData(value) >= 0, value
    editor.setCurrentIndex(editor.findData(value))
    delegate.setModelData(editor, dialog.model, index)
    delegate.destroyEditor(editor, index)
    return entries


def saved(project: Project) -> dict[str, MaterialOverride]:
    manifest = manifest_io.load(project.root / "ctstudio.toml")
    return dict(manifest.components.course_model.materials)


def save(qtbot: QtBot, dialog: MaterialsDialog) -> None:
    assert dialog.save_button.isEnabled()
    dialog.save_button.click()
    qtbot.waitUntil(lambda: not dialog.isVisible())
    assert dialog.saved


def test_rows_show_the_effective_settings(qtbot: QtBot, tmp_path: Path) -> None:
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        assert dialog.windowTitle() == "Course materials"
        assert [cell(dialog, r, 0) for r in range(3)] == ["Road Main", "window", "fence"]
        assert [cell(dialog, 1, c) for c in range(6)] == [
            "window",
            "glass.png",
            "See-through",
            "Front",
            "Repeat",
            "Repeat",
        ]
        assert "Harry Potter" in cell(dialog, 1, NOTES)
        assert dialog.problem.text() == "" and dialog.unknown.text() == ""
        assert not dialog.save_button.isEnabled() and not dialog.reset_button.isEnabled()


def test_a_choice_is_saved_and_shown_again(qtbot: QtBot, tmp_path: Path) -> None:
    project = with_saved(materials_project(tmp_path), {"gone": MaterialOverride(cull="back")})
    with materials(qtbot, project) as (dialog, _services):
        assert (
            dialog.unknown.text()
            == "Settings saved for materials the export no longer has: 'gone'."
        )
        choose(dialog, 2, WRAP_U, "clamp")
        choose(dialog, 1, TRANSPARENCY, "cutout")
        assert (
            cell(dialog, 2, WRAP_U) == "Stretch edge" and cell(dialog, 1, TRANSPARENCY) == "Cut-out"
        )
        save(qtbot, dialog)
    assert saved(project) == {
        "gone": MaterialOverride(cull="back"),
        "fence": MaterialOverride(wrap_u="clamp"),
        "window": MaterialOverride(transparency="cutout"),
    }
    with materials(qtbot, Project.open(project.root)) as (dialog, _services):
        assert cell(dialog, 2, WRAP_U) == "Stretch edge"
        font = dialog.model.index(2, WRAP_U).data(Qt.ItemDataRole.FontRole)
        assert font is not None and font.bold()


def test_reset_to_auto_and_save_follow_the_changes(qtbot: QtBot, tmp_path: Path) -> None:
    project = with_saved(materials_project(tmp_path), {"fence": MaterialOverride(cull="none")})
    with materials(qtbot, project) as (dialog, _services):
        assert not dialog.save_button.isEnabled()
        select(dialog, 2)
        assert dialog.reset_button.isEnabled()
        dialog.reset_button.click()
        assert cell(dialog, 2, CULL) == "Front" and dialog.save_button.isEnabled()
        choose(dialog, 2, CULL, "none")  # back to what is saved: nothing to save
        assert not dialog.save_button.isEnabled()
        choose(dialog, 1, CULL, "back")
        select(dialog, 1, 2)
        dialog.reset_button.click()  # every selected row
        assert dialog.model.overrides == {}
        choose(dialog, 2, CULL, "none")
        choose(dialog, 1, CULL, "back")
        select(dialog, 1)
        dialog.reset_button.click()
        assert not dialog.save_button.isEnabled()
        select(dialog)
        assert not dialog.reset_button.isEnabled()


def test_the_choice_list(qtbot: QtBot, tmp_path: Path) -> None:
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        assert choose(dialog, 1, TRANSPARENCY, "auto") == [
            "Auto (See-through)",
            "Solid",
            "Cut-out",
            "See-through",
        ]
        delegate = dialog.table.itemDelegate()
        assert isinstance(delegate, MaterialEditors)
        holder = QWidget()
        for column in (0, 1, NOTES):  # name, pictures, notes: no list
            index = dialog.model.index(1, column)
            made = outcome(lambda i=index: delegate.createEditor(holder, QStyleOptionViewItem(), i))
            assert not isinstance(made, (QComboBox, Exception)), (column, made)
        assert not dialog.save_button.isEnabled(), "choosing what is shown changes nothing"


def test_an_open_choice_list_is_saved(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    with materials(qtbot, project) as (dialog, _services):
        dialog.table.setCurrentIndex(dialog.model.index(0, CULL))
        dialog.table.edit(dialog.model.index(0, CULL))
        box = dialog.table.findChild(QComboBox, "materialChoiceEditor")
        assert isinstance(box, QComboBox)
        assert not dialog.save_button.isEnabled()
        box.setCurrentIndex(box.findData("back"))
        box.activated.emit(box.currentIndex())  # picked: Save turns on with the list open
        assert dialog.save_button.isEnabled()
        QTest.mouseClick(dialog.save_button, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: not dialog.isVisible())
    assert saved(project) == {"Road Main": MaterialOverride(cull="back")}


def test_enter_never_saves(qtbot: QtBot, tmp_path: Path) -> None:
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        choose(dialog, 0, CULL, "back")
        dialog.activateWindow()
        dialog.table.setFocus()
        QTest.keyClick(dialog.table, Qt.Key.Key_Return)
        QTest.keyClick(dialog, Qt.Key.Key_Enter)
        assert not dialog.busy, "Enter started a save"  # a save runs on the worker: check now
        assert not dialog.reset_button.autoDefault()
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            dialog.keyPressEvent(
                QKeyEvent(QKeyEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier)
            )
            assert not dialog.busy, key
        assert dialog.isVisible() and not dialog.saved


def test_no_rows_say_why(qtbot: QtBot, tmp_path: Path) -> None:
    with materials(qtbot, Project.create(tmp_path / "Leer", "Leer")) as (dialog, _services):
        assert dialog.model.rowCount() == 0 and dialog.problem.text() == NO_EXPORT
    project = materials_project(tmp_path / "b")
    course = replace(project.manifest.components.course_model, mode="manual", file="mine.brres")
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    with materials(qtbot, project) as (dialog, _services):
        assert dialog.model.rowCount() == 0 and dialog.problem.text() == MANUAL


def test_a_list_starts_at_the_cell_s_choice(qtbot: QtBot, tmp_path: Path) -> None:
    project = with_saved(materials_project(tmp_path), {"fence": MaterialOverride(cull="none")})
    with materials(qtbot, project) as (dialog, _services):
        delegate = dialog.table.itemDelegate()
        assert isinstance(delegate, MaterialEditors)
        holder = QWidget()
        for row, expected in ((2, "none"), (1, "auto")):
            index = dialog.model.index(row, CULL)
            box = delegate.createEditor(holder, QStyleOptionViewItem(), index)
            delegate.setEditorData(box, index)
            assert isinstance(box, QComboBox) and box.currentData() == expected
            delegate.destroyEditor(box, index)


def test_kept_settings_follow_the_unsaved_table(qtbot: QtBot, tmp_path: Path) -> None:
    """An id's setting hidden by the name's is listed as kept; resetting the row drops both."""
    saved = {"Road Main": MaterialOverride(cull="back"), "Road_Main": MaterialOverride(cull="none")}
    with materials(qtbot, with_saved(materials_project(tmp_path), saved)) as (dialog, _services):
        assert dialog.unknown.text() == (
            "Settings saved for materials the export no longer has: 'Road_Main'."
        )
        select(dialog, 0)
        dialog.reset_button.click()
        assert dialog.model.overrides == {} and dialog.unknown.text() == ""


def test_a_list_still_open_at_save_is_saved(qtbot: QtBot, tmp_path: Path) -> None:
    """A list moved without a pick (no ``activated``: wheel, code) still counts at a Save
    that does not take focus from it (a keyboard shortcut; a click would close the list)."""
    project = materials_project(tmp_path)
    with materials(qtbot, project) as (dialog, _services):
        choose(dialog, 2, WRAP_U, "mirror")  # so Save is on
        dialog.table.setCurrentIndex(dialog.model.index(0, CULL))
        dialog.table.edit(dialog.model.index(0, CULL))
        box = dialog.table.findChild(QComboBox, "materialChoiceEditor")
        assert isinstance(box, QComboBox)
        box.setCurrentIndex(box.findData("none"))
        dialog.accept()
        qtbot.waitUntil(lambda: not dialog.isVisible())
    assert saved(project) == {
        "fence": MaterialOverride(wrap_u="mirror"),
        "Road Main": MaterialOverride(cull="none"),
    }
