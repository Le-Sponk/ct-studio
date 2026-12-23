"""P7-T03c: the Course textures window (``gui/views/textures_dialog.py``).

Real service, project file and pictures (generated); the export manifest is written as the
Blender export would. Edits go through the window as a user makes them: the table's editors,
the selected-textures row, Reset, the filter, Save.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QSpinBox, QStyleOptionViewItem, QWidget
from pytestqt.qtbot import QtBot
from test_new_project_window import quiet_services
from textures_helpers import course_project
from waits import settled

from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import MAX_MIPMAPS, TextureOverride
from ctstudio.core.project.project import Project
from ctstudio.core.textures.rows import total_size
from ctstudio.gui.services import AppServices
from ctstudio.gui.textures_model import FORMAT, MIPMAPS, size_text
from ctstudio.gui.textures_service import MANUAL, NO_EXPORT
from ctstudio.gui.views.textures_dialog import TextureEditors, TexturesDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


@contextmanager
def textures(qtbot: QtBot, project: Project) -> Generator[tuple[TexturesDialog, AppServices]]:
    services = quiet_services()
    services.adopt(project)
    dialog = TexturesDialog(services)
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


def shown(dialog: TexturesDialog) -> list[str]:
    table = dialog.table.model()
    return [str(table.index(at, 0).data()) for at in range(table.rowCount())]


def cell(dialog: TexturesDialog, name: str, column: int) -> str:
    table = dialog.table.model()
    at = shown(dialog).index(name)
    return str(table.index(at, column).data())


def select(dialog: TexturesDialog, *names: str) -> None:
    table, selection = dialog.table.model(), dialog.table.selectionModel()
    selection.clearSelection()
    flags = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
    for name in names:
        selection.select(table.index(shown(dialog).index(name), 0), flags)


def edit_cell(dialog: TexturesDialog, name: str, column: int, value: str | int) -> None:
    """Change a cell with the editor the table opens for it, as a user would."""
    index = dialog.table.model().index(shown(dialog).index(name), column)
    delegate = dialog.table.itemDelegate()
    assert isinstance(delegate, TextureEditors)
    holder = QWidget()
    editor = delegate.createEditor(holder, QStyleOptionViewItem(), index)
    delegate.setEditorData(editor, index)
    if isinstance(editor, QComboBox):
        assert editor.findData(value) >= 0, value
        editor.setCurrentIndex(editor.findData(value))
    else:
        assert isinstance(editor, QSpinBox) and isinstance(value, int)
        editor.setValue(value)
    delegate.setModelData(editor, dialog.table.model(), index)
    delegate.destroyEditor(editor, index)  # as the table does when the editor closes


def saved_overrides(project: Project) -> dict[str, TextureOverride]:
    manifest = manifest_io.load(project.root / "ctstudio.toml")
    return dict(manifest.components.course_model.textures)


def save(qtbot: QtBot, dialog: TexturesDialog) -> None:
    assert dialog.save_button.isEnabled()
    dialog.save_button.click()
    qtbot.waitUntil(lambda: not dialog.isVisible())
    assert dialog.saved


def test_rows_show_the_recommendation(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        assert shown(dialog) == ["road.png", "glass.png", "fence.png"]
        assert [cell(dialog, "road.png", c) for c in range(5)] == [
            "road.png",
            "64 x 32",
            "None",
            "CMPR, 2 mipmaps",  # 32 -> 16 -> 8 px
            "CMPR",
        ]
        assert cell(dialog, "glass.png", 2) == "See-through"
        assert "not a power of two" in cell(dialog, "fence.png", 7)
        assert not dialog.table.model().index(0, 0).data(Qt.ItemDataRole.DecorationRole).isNull()
        assert dialog.problem.text() == ""


def test_an_edit_persists(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, services):
        edit_cell(dialog, "road.png", FORMAT, "IA8")
        edit_cell(dialog, "glass.png", MIPMAPS, 0)
        edit_cell(dialog, "fence.png", FORMAT, cell(dialog, "fence.png", FORMAT))  # unchanged
        assert cell(dialog, "road.png", FORMAT) == "IA8"
        save(qtbot, dialog)
        expected = {
            "road.png": TextureOverride(format="IA8"),
            "glass.png": TextureOverride(mipmaps=0),
        }
        assert saved_overrides(project) == expected
        assert (
            services.project is project
            and dict(project.manifest.components.course_model.textures) == expected
        )
    with textures(qtbot, Project.open(project.root)) as (dialog, _services):  # opened again
        assert (
            cell(dialog, "road.png", FORMAT) == "IA8" and cell(dialog, "glass.png", MIPMAPS) == "0"
        )
        bold = dialog.table.model().index(0, FORMAT).data(Qt.ItemDataRole.FontRole)
        assert bold is not None and bold.bold()


def test_bulk_edit_and_reset(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, _services):
        assert not dialog.apply_button.isEnabled() and not dialog.reset_button.isEnabled()
        assert not dialog.bulk_format.isEnabled()  # nothing selected
        select(dialog, "road.png", "fence.png")
        assert dialog.reset_button.isEnabled() and not dialog.apply_button.isEnabled()  # Keep
        dialog.bulk_format.setCurrentIndex(dialog.bulk_format.findData("RGB5A3"))
        assert dialog.apply_button.isEnabled()
        dialog.bulk_mipmaps.setValue(1)  # road.png's recommendation is 2
        dialog.apply_button.click()
        assert (cell(dialog, "road.png", FORMAT), cell(dialog, "fence.png", MIPMAPS)) == (
            "RGB5A3",
            "1",
        )
        assert set(dialog.model.overrides) == {"road.png", "fence.png"}  # glass.png not selected
        select(dialog, "fence.png")
        dialog.reset_button.click()
        save(qtbot, dialog)
    assert saved_overrides(project) == {"road.png": TextureOverride(format="RGB5A3", mipmaps=1)}


def test_bulk_keep_leaves_a_value(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        assert (dialog.bulk_format.currentText(), dialog.bulk_mipmaps.text()) == ("Keep", "Keep")
        assert dialog.bulk_mipmaps.maximum() == MAX_MIPMAPS
        assert dialog.table.selectionMode() == QAbstractItemView.SelectionMode.ExtendedSelection
        select(dialog, "road.png")
        dialog.bulk_mipmaps.setValue(1)  # format stays "Keep"
        dialog.apply_button.click()
        assert dialog.model.overrides == {"road.png": TextureOverride(mipmaps=1)}
        assert dialog.bulk_mipmaps.text() == "1"
        dialog.bulk_mipmaps.setValue(0)  # none is a count too, not "Keep"
        dialog.apply_button.click()
        assert dialog.model.overrides == {"road.png": TextureOverride(mipmaps=0)}
        dialog.bulk_mipmaps.setValue(-1)
        assert dialog.bulk_mipmaps.text() == "Keep"


def test_filters(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        edit_cell(dialog, "glass.png", FORMAT, "IA8")

        def only(text: str) -> list[str]:
            dialog.filter.setCurrentIndex(dialog.filter.findText(text))
            return shown(dialog)

        assert only("Changed by you") == ["glass.png"]
        assert only("With notes") == ["fence.png"]
        assert only("All textures") == ["road.png", "glass.png", "fence.png"]
        only("Changed by you")
        select(dialog, "glass.png")
        dialog.reset_button.click()
        assert shown(dialog) == []  # it no longer differs


def test_footer_total(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        before = total_size(dialog.model.rows)
        assert dialog.total.text() == f"Total: {size_text(before)} once encoded (3 of 3 textures)."
        edit_cell(dialog, "road.png", FORMAT, "RGBA32")
        after = total_size(dialog.model.rows)
        assert after > before and size_text(after) in dialog.total.text()


def test_unreadable_picture_and_no_export(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path / "a", ["road.png"])
    (project.root / ".ctstudio" / "exports" / "road.png").write_bytes(b"not a picture")
    with textures(qtbot, project) as (dialog, _services):
        assert cell(dialog, "road.png", FORMAT) == "—"
        assert cell(dialog, "road.png", 7).startswith("The picture road.png is not a picture")
        index = dialog.table.model().index(0, FORMAT)
        assert not index.flags() & Qt.ItemFlag.ItemIsEditable
        assert "0 of 1 textures" in dialog.total.text()
    with textures(qtbot, Project.create(tmp_path / "b" / "Leer", "Leer")) as (dialog, _services):
        assert shown(dialog) == [] and dialog.problem.text() == NO_EXPORT
        assert dialog.total.text() == "" and not dialog.save_button.isEnabled()


def test_save_is_on_only_with_something_to_save(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        assert not dialog.save_button.isEnabled()
        edit_cell(dialog, "road.png", FORMAT, "IA8")
        assert dialog.save_button.isEnabled()
        edit_cell(dialog, "road.png", FORMAT, "CMPR")  # back to the recommendation
        assert not dialog.save_button.isEnabled()


def test_manual_mode(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path)
    manifest = project.manifest
    course = replace(manifest.components.course_model, mode="manual")
    project.save(replace(manifest, components=replace(manifest.components, course_model=course)))
    with textures(qtbot, project) as (dialog, _services):
        assert shown(dialog) == [] and dialog.problem.text() == MANUAL


def test_save_refused_when_the_project_file_changed(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, _services):
        edit_cell(dialog, "road.png", FORMAT, "IA8")
        toml = project.root / "ctstudio.toml"
        toml.write_bytes(toml.read_bytes() + b"\n# edited elsewhere\n")
        dialog.save_button.click()
        qtbot.waitUntil(lambda: not dialog.busy)
        assert dialog.isVisible() and not dialog.saved
        assert dialog.problem.text().startswith("Could not save the course textures.")
    assert saved_overrides(project) == {}
