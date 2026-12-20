"""Project → Course materials… (P7-T04d3): see and choose each course material's settings.

The project details lifecycle (``ProjectDetailsDialog``: edit ownership, one joined worker,
Save/Cancel, the manifest published on the GUI thread after the join) with
``gui/materials_service.py`` as its load and save; the load analyses the pictures on the
worker, never on the GUI thread. The table (``materials_model``) edits one setting in place
with a list of its choices ("Auto" says what it gives); the row below it resets the
selected materials. Settings saved for materials the export no longer has are kept and
listed under the table.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import override

import shiboken6
from PySide6.QtCore import QAbstractItemModel, QObject, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QPushButton,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.project.project import Project
from ctstudio.gui.materials_model import CHOICES_ROLE, Index, MaterialsModel
from ctstudio.gui.materials_service import MaterialsService, MaterialsSnapshot
from ctstudio.gui.project_details import DetailsSnapshot
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.plain import plain_label
from ctstudio.gui.views.project_details import ProjectDetailsDialog
from ctstudio.gui.views.textures_dialog import reason

WORKER_NAME = "ctstudio-course-materials"
INTRO = (
    "How each material of the course model's last Blender export is drawn: whether it is "
    "see-through, which sides are drawn, and what its pictures do past their edges. Change "
    "any of them here; bold values are your own choices, and only those are saved. Filter and "
    "LOD bias are read from the last build and cannot be changed here. Hover a value to see "
    "where it comes from."
)
NAME_WIDTH = 200  # px at most for the name column
PICTURES_WIDTH = 220


class MaterialsDialog(ProjectDetailsDialog):
    SUBJECT = "course materials"
    worker_name = WORKER_NAME

    def __init__(
        self,
        services: AppServices,
        *,
        service: MaterialsService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self._materials_service = service if service is not None else MaterialsService()
        self._loaded: MaterialsSnapshot | None = None
        self.model = MaterialsModel()
        super().__init__(services, parent=parent)
        self.setObjectName("materialsDialog")
        self.setWindowTitle("Course materials")
        self.resize(800, 480)  # SCREEN_WIDTH in the picture tests
        self.model.edited.connect(self._footer)
        self.model.modelReset.connect(self._fit_columns)

    def _make_fields(self) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self, "materialsIntro", INTRO))
        layout.addWidget(self._make_table())
        self.details = plain_label(self, "materialsDetails")
        layout.addWidget(self.details)
        row = QHBoxLayout()
        self.reset_button = QPushButton("&Reset to auto", self)
        self.reset_button.setObjectName("materialsReset")
        self.reset_button.setToolTip("Forget your choices for the selected materials.")
        self.reset_button.setAutoDefault(False)  # Enter must not press it (keyPressEvent)
        self.reset_button.clicked.connect(lambda: self.model.reset_rows(self.selected()))
        row.addStretch()
        row.addWidget(self.reset_button)
        layout.addLayout(row)
        self.unknown = plain_label(self, "materialsUnknown")
        layout.addWidget(self.unknown)
        self._make_footer(layout)

    def _make_table(self) -> QTableView:
        self.table = QTableView(self)
        self.table.setObjectName("materialsTable")
        self.table.setModel(self.model)
        self.editors = MaterialEditors(self.table)
        self.table.setItemDelegate(self.editors)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setAccessibleName("Course materials")
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)  # notes
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.selectionModel().selectionChanged.connect(self._chosen)
        return self.table

    def _fit_columns(self) -> None:
        """Size the columns and rows once per load: sizing them on every edit is slow."""
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, min(self.table.columnWidth(0), NAME_WIDTH))
        self.table.setColumnWidth(1, min(self.table.columnWidth(1), PICTURES_WIDTH))
        self.table.resizeRowsToContents()

    def selected(self) -> list[int]:
        return sorted(index.row() for index in self.table.selectionModel().selectedRows())

    def _chosen(self, *_: object) -> None:
        """The selected material's notes in full below the table (a cell shows only the
        start of a long note)."""
        rows = self.selected()
        note = self.model.note(rows[0]) if len(rows) == 1 else ""
        name = self.model.rules[rows[0]].name if note else ""
        self.details.setText(f"{name}: {note}" if note else "")
        self._controls()

    def _footer(self) -> None:
        """Save follows whether there is anything to save; unused settings are listed."""
        self._chosen()
        loaded = self._loaded
        unknown = loaded.unknown(self.model.overrides) if loaded is not None else ()
        self.unknown.setText(
            f"Kept but not used now: settings saved for {', '.join(repr(u) for u in unknown)}."
            if unknown
            else ""
        )

    def _controls(self) -> None:
        super()._controls()
        if not self.model.changed:
            self.save_button.setEnabled(False)

    def _editing_controls(self, editable: bool) -> None:
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.AllEditTriggers
            if editable
            else QAbstractItemView.EditTrigger.NoEditTriggers
        )
        chosen = editable and bool(self.table.selectionModel().selectedRows())
        self.reset_button.setEnabled(chosen)

    @override
    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter never saves (Save is a click: an Enter meant for a list or the table must
        not close the window)."""
        if event.key() not in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            super().keyPressEvent(event)

    def _busy_text(self, saving: bool) -> str:
        return "Saving the material settings…" if saving else "Reading the course materials…"

    @staticmethod
    def _result_root(result: object) -> Path | None:
        if isinstance(result, MaterialsSnapshot):
            result = result.details
        return result.root if isinstance(result, DetailsSnapshot) else None

    def _load(self, project: Project) -> object:
        return self._materials_service.load(project)

    def accept(self) -> None:
        project, loaded = self.project, self._loaded
        if self._busy or not self._allowed() or project is None or loaded is None:
            return
        self.editors.finish()  # a choice still open in a cell is part of what is saved
        overrides = self.model.overrides
        self._start(lambda: self._materials_service.save(project, loaded, overrides), saving=True)

    def _completed(self, payload: object) -> None:
        self._busy = False
        project = self.project if self._allowed() else None  # None: the project changed
        if isinstance(payload, MaterialsSnapshot) and project is not None:
            if self._saving:
                project.manifest = payload.details.manifest
                self.saved = True
                QDialog.accept(self)
                return
            self._loaded, self._snapshot = payload, payload.details
            self.model.load(payload)
            self.problem.setText(payload.note or "")
        else:
            doing = "save" if self._saving else "read"
            self.problem.setText(f"Could not {doing} the course materials. {reason(payload)}")
        self._controls()


class MaterialEditors(QStyledItemDelegate):
    """A list of a setting's choices, from the model's ``CHOICES_ROLE``."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._open: QWidget | None = None

    def finish(self) -> None:
        """Commit and close the editor still open in a cell, if any."""
        editor, self._open = self._open, None
        if editor is not None and shiboken6.isValid(editor):  # Qt may have deleted it
            self.commitData.emit(editor)
            self.closeEditor.emit(editor, QStyledItemDelegate.EndEditHint.NoHint)

    @override
    def destroyEditor(self, editor: QWidget, index: Index) -> None:
        if editor is self._open:
            self._open = None
        super().destroyEditor(editor, index)

    @override
    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: Index) -> QWidget:
        choices: object = index.data(CHOICES_ROLE)
        if not isinstance(choices, tuple):
            return super().createEditor(parent, option, index)
        box = QComboBox(parent)
        box.setObjectName("materialChoiceEditor")
        for value, words in choices:  # pyright: ignore[reportUnknownVariableType]
            box.addItem(str(words), value)  # pyright: ignore[reportUnknownArgumentType]
        box.activated.connect(partial(self.picked, box))
        self._open = box
        return box

    def picked(self, editor: QWidget, *_: object) -> None:
        """A choice counts once it is picked, not only when the list closes: Save turns on
        at once, and clicking it (it is off until then) does not take focus from the list."""
        self.commitData.emit(editor)

    @override
    def setEditorData(self, editor: QWidget, index: Index) -> None:
        if isinstance(editor, QComboBox):
            editor.setCurrentIndex(editor.findData(index.data(Qt.ItemDataRole.EditRole)))

    @override
    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: Index) -> None:
        if isinstance(editor, QComboBox):
            model.setData(index, editor.currentData(), Qt.ItemDataRole.EditRole)
