"""P7-T03c: Project → Course textures… in the main window, the worker, and pictures.

The load (analysis and thumbnails) runs on the window's joined worker, never on the GUI
thread. Pictures of every state, light and dark, are saved under the test's temporary folder
and in ``tests/artifacts/screens/``.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QLabel,
    QMenu,
    QSpinBox,
    QStyleOptionViewItem,
    QWidget,
)
from pytestqt.qtbot import QtBot
from test_component_mode_visual import dark_palette
from test_mapping_dialog_visual import picture
from test_new_project_window import quiet_services
from test_textures_dialog import FORMAT, MIPMAPS, edit_cell, select, textures
from textures_helpers import course_project
from waits import settled

from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.errors import ProjectError
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import (
    MAX_MIPMAPS,
    TextureOverride,
)
from ctstudio.core.project.project import Project
from ctstudio.core.textures.recommend import BLOCKS, HUGE_TOTAL_BYTES
from ctstudio.core.textures.rows import Overrides, total_size
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.services import AppServices
from ctstudio.gui.textures_model import size_text
from ctstudio.gui.textures_service import TexturesService, TexturesSnapshot
from ctstudio.gui.views.project_details import ProjectDetailsDialog
from ctstudio.gui.views.textures_dialog import NAME_WIDTH, TextureEditors, TexturesDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


class HeldTextures(TexturesService):
    """The real service, recording the load's thread; ``gate`` holds the load open."""

    def __init__(self) -> None:
        super().__init__()
        self.gate: threading.Event | None = None
        self.threads: list[threading.Thread] = []
        self.save_threads: list[threading.Thread] = []

    def load(self, project: Project) -> TexturesSnapshot:
        self.threads.append(threading.current_thread())
        if self.gate is not None:
            assert self.gate.wait(10)
        return super().load(project)

    def save(
        self, project: Project, snapshot: TexturesSnapshot, overrides: Overrides
    ) -> TexturesSnapshot:
        self.save_threads.append(threading.current_thread())
        return super().save(project, snapshot, overrides)


def project_menu(window: MainWindow) -> QMenu:
    found = [a.menu() for a in window.menuBar().actions() if a.text() == "&Project"]
    assert len(found) == 1 and isinstance(found[0], QMenu), "no Project menu"
    return found[0]


def test_the_project_menu_opens_the_window(qtbot: QtBot, tmp_path: Path) -> None:
    made: list[TexturesDialog] = []
    work = HeldTextures()

    def make(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        made.append(TexturesDialog(services, service=work, parent=parent))
        return made[-1]

    window = MainWindow(quiet_services(), edit_textures=make)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window.welcome.busy)
    window._opened(course_project(tmp_path))  # pyright: ignore[reportPrivateUsage]
    qtbot.waitUntil(lambda: not window.dashboard.busy)
    try:
        project_menu(window).aboutToShow.emit()
        assert window.textures_action.isEnabled()
        assert window.textures_action.text() == "Course &textures…"
        assert project_menu(window).actions() == [
            window.mapping_action,
            window.textures_action,
            window.materials_action,
        ]
        window.textures_action.trigger()
        assert len(made) == 1 and made[0].isVisible() and made[0].parent() is window
        assert window.services.editing
        assert settled(qtbot, lambda: not made[0].busy)
        assert work.threads and threading.main_thread() not in work.threads
        assert made[0].model.rows and made[0].model.rows[0].name == "road.png"
        edit_cell(made[0], "road.png", FORMAT, "IA8")
        made[0].save_button.click()
        assert settled(qtbot, lambda: not window.services.editing)
        assert made[0].saved and work.save_threads
        assert threading.main_thread() not in work.save_threads
        project = window.services.project
        assert project is not None
        assert dict(project.manifest.components.course_model.textures) == {
            "road.png": TextureOverride(format="IA8")
        }
        qtbot.waitUntil(lambda: not window.dashboard.busy)  # the statuses are checked again
        window.textures_action.trigger()  # open again: no second window while it is open
        assert len(made) == 2 and window.services.editing
        project_menu(window).aboutToShow.emit()
        assert not window.textures_action.isEnabled() and not window.mapping_action.isEnabled()
        assert settled(qtbot, lambda: not made[1].busy)
        made[1].reject()
        assert settled(qtbot, lambda: not window.services.editing)
    finally:
        window.close()


def test_the_footer_warns_about_a_huge_total(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path, ["big.png"])) as (dialog, _services):
        assert dialog.total.text() == "Total: 682.0 KiB once encoded (1 of 1 textures)."
        edit_cell(dialog, "big.png", FORMAT, "RGBA32")
        assert total_size(dialog.model.rows) > HUGE_TOTAL_BYTES
        lines = dialog.total.text().split("\n")
        assert len(lines) == 2, lines
        said, warning = lines
        assert said == "Total: 5.3 MiB once encoded (1 of 1 textures)."
        assert warning.startswith("The textures take 5.4 MiB once encoded")


def _pictures(qtbot: QtBot, tmp_path: Path, shots: Path, theme: str) -> None:
    with textures(qtbot, course_project(tmp_path / "a")) as (dialog, _services):
        edit_cell(dialog, "glass.png", FORMAT, "IA8")
        select(dialog, "road.png")
        picture(qtbot, dialog, shots, f"p7-t03c-textures{theme}.png")
        dialog.filter.setCurrentIndex(dialog.filter.findText("With notes"))
        picture(qtbot, dialog, shots, f"p7-t03c-textures-notes{theme}.png")
    with textures(qtbot, Project.create(tmp_path / "b" / "Leer", "Leer")) as (dialog, _services):
        picture(qtbot, dialog, shots, f"p7-t03c-textures-no-export{theme}.png")


@pytest.mark.parametrize("theme", ["", "-dark"])
def test_textures_dialog_screenshots(qtbot: QtBot, tmp_path: Path, theme: str) -> None:
    shots = tmp_path / "shots"
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    original = dark_palette(app) if theme else app.palette()
    try:
        _pictures(qtbot, tmp_path, shots, theme)
    finally:
        app.setPalette(original)
    assert sorted(path.name for path in shots.iterdir()) == sorted(
        f"p7-t03c-textures{state}{theme}.png" for state in ("", "-notes", "-no-export")
    )


def test_the_editors_start_from_the_current_value(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        delegate = dialog.table.itemDelegate()
        assert isinstance(delegate, TextureEditors)
        table, holder = dialog.table.model(), QWidget()
        option = QStyleOptionViewItem()
        box = delegate.createEditor(holder, option, table.index(0, FORMAT))
        delegate.setEditorData(box, table.index(0, FORMAT))
        assert isinstance(box, QComboBox) and box.currentData() == "CMPR"
        road = dialog.model.rows[0]
        assert road.recommendation is not None
        assert box.currentText() == f"CMPR ({size_text(road.recommendation.sizes['CMPR'])})"
        assert [box.itemData(i) for i in range(box.count())] == list(BLOCKS)
        spin = delegate.createEditor(holder, option, table.index(0, MIPMAPS))
        delegate.setEditorData(spin, table.index(0, MIPMAPS))
        assert isinstance(spin, QSpinBox) and spin.value() == 2
        assert (spin.minimum(), spin.maximum()) == (0, MAX_MIPMAPS)
        assert not isinstance(delegate.createEditor(holder, option, table.index(0, 1)), QSpinBox)


def test_a_read_only_project_cannot_be_changed(qtbot: QtBot, tmp_path: Path) -> None:
    holder = course_project(tmp_path)
    try:
        with textures(qtbot, Project.open(holder.root)) as (dialog, _services):
            assert dialog.problem.text().startswith("Course textures cannot be edited now.")
            assert dialog.model.rows == ()
            select(dialog)
            assert not dialog.save_button.isEnabled() and not dialog.apply_button.isEnabled()
            triggers = dialog.table.editTriggers()
            assert triggers == QAbstractItemView.EditTrigger.NoEditTriggers
    finally:
        holder.close()


class FailingTextures(TexturesService):
    def load(self, project: Project) -> TexturesSnapshot:
        del project
        raise ProjectError("The project file cannot be read.", hint="Open it again.")


def test_a_failed_load_says_why(qtbot: QtBot, tmp_path: Path) -> None:
    services = quiet_services()
    services.adopt(course_project(tmp_path))
    dialog = TexturesDialog(services, service=FailingTextures())
    qtbot.addWidget(dialog)
    dialog.open()
    try:
        qtbot.waitUntil(lambda: not dialog.busy)
        said = dialog.problem.text()
        assert said.startswith("Could not read the course textures. The project file cannot")
        assert "Open it again." in said and not dialog.save_button.isEnabled()
    finally:
        dialog.reject()
        assert services.shutdown(10)


def test_enter_applies_the_selected_row_and_never_saves(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        dialog.activateWindow()
        select(dialog, "road.png")
        dialog.bulk_mipmaps.setFocus()
        dialog.bulk_mipmaps.selectAll()  # replace "Keep" as a user typing over it would
        QTest.keyClicks(dialog.bulk_mipmaps, "1")
        QTest.keyClick(dialog.bulk_mipmaps, Qt.Key.Key_Return)
        assert dialog.isVisible() and not dialog.saved
        assert dialog.model.overrides == {"road.png": TextureOverride(mipmaps=1)}
        dialog.bulk_format.setCurrentIndex(dialog.bulk_format.findData("RGBA32"))  # no Enter
        for elsewhere in (dialog.table, dialog.filter):
            elsewhere.setFocus()
            QTest.keyClick(elsewhere, Qt.Key.Key_Return)
        QTest.keyClick(dialog, Qt.Key.Key_Enter)
        assert dialog.isVisible() and not dialog.saved
        assert dialog.model.overrides == {"road.png": TextureOverride(mipmaps=1)}  # not applied
        dialog.table.selectionModel().clearSelection()  # Apply off: Enter in the box does nothing
        dialog.bulk_format.setFocus()
        QTest.keyClick(dialog.bulk_format, Qt.Key.Key_Return)
        assert dialog.model.overrides == {"road.png": TextureOverride(mipmaps=1)}
        assert not dialog.apply_button.autoDefault() and not dialog.reset_button.autoDefault()


@pytest.mark.parametrize("column", [FORMAT, MIPMAPS])
def test_an_open_cell_editor_is_saved(qtbot: QtBot, tmp_path: Path, column: int) -> None:
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, _services):
        edit_cell(dialog, "fence.png", MIPMAPS, 1)  # so Save is on
        dialog.table.edit(dialog.table.model().index(1, column))
        if column == FORMAT:
            box = dialog.findChild(QComboBox, "textureFormatEditor")
            assert isinstance(box, QComboBox)
            box.setCurrentIndex(box.findData("IA8"))  # chosen, not yet committed
        else:
            spin = dialog.findChild(QSpinBox, "textureMipmapsEditor")
            assert isinstance(spin, QSpinBox)
            spin.setValue(0)  # typed, not yet committed
        dialog.save_button.click()
        qtbot.waitUntil(lambda: not dialog.isVisible())
    saved = manifest_io.load(project.root / "ctstudio.toml").components.course_model.textures
    glass = TextureOverride(format="IA8") if column == FORMAT else TextureOverride(mipmaps=0)
    assert dict(saved) == {"fence.png": TextureOverride(mipmaps=1), "glass.png": glass}


def test_a_closed_editor_is_not_committed_again(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, _services):
        dialog.table.edit(dialog.table.model().index(1, MIPMAPS))
        spin = dialog.findChild(QSpinBox, "textureMipmapsEditor")
        assert isinstance(spin, QSpinBox)
        spin.setValue(0)
        QTest.keyClick(spin, Qt.Key.Key_Return)  # commits and closes it
        qtbot.waitUntil(lambda: dialog.findChild(QSpinBox, "textureMipmapsEditor") is None)
        assert dialog.editors._open is None  # pyright: ignore[reportPrivateUsage]
        dialog.save_button.click()
        qtbot.waitUntil(lambda: not dialog.isVisible())
    saved = manifest_io.load(project.root / "ctstudio.toml").components.course_model.textures
    assert dict(saved) == {"glass.png": TextureOverride(mipmaps=0)}


def test_names_for_screen_readers_and_long_names(qtbot: QtBot, tmp_path: Path) -> None:
    project = course_project(tmp_path, ["road.png"])
    exports = project.root / ".ctstudio" / "exports"
    long_name = "a very long texture name made by blender for the course " * 2 + ".png"
    (exports / "road.png").rename(exports / long_name)
    results = (ExportResult("dae", "course.dae", 4, 8, 0.1, textures=(long_name,)),)
    write_manifest(exports / "export_manifest.json", ExportManifest("5", "1", "x", results, 1.0))
    with textures(qtbot, project) as (dialog, _services):
        names = [
            w.accessibleName() for w in (dialog.bulk_format, dialog.bulk_mipmaps, dialog.table)
        ]
        assert names == ["format", "mipmaps", "Course textures"]
        buddies = {label.buddy() for label in dialog.findChildren(QLabel) if label.buddy()}
        assert {dialog.bulk_format, dialog.bulk_mipmaps, dialog.filter} <= buddies  # Alt+F, M, S
        assert dialog.model.rows[0].name == long_name
        assert dialog.table.columnWidth(0) == NAME_WIDTH
        assert dialog.table.columnWidth(1) > 0
