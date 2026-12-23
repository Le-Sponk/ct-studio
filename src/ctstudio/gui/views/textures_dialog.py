"""Project → Course textures… (P7-T03c): choose each course texture's format and mipmaps.

The project details lifecycle (``ProjectDetailsDialog``: edit ownership, one joined worker,
Save/Cancel, the manifest published on the GUI thread after the join) with
``gui/textures_service.py`` as its load and save. The load analyses the pictures and makes
their thumbnails on the worker, never on the GUI thread. The table (``textures_model``) edits
one texture in place; the row below it changes every selected texture at once.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import cast, override

import shiboken6
from PySide6.QtCore import QAbstractItemModel, QObject, QSize, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.errors import CTStudioError
from ctstudio.core.project.manifest import MAX_MIPMAPS
from ctstudio.core.project.project import Project
from ctstudio.core.textures.recommend import BLOCKS
from ctstudio.core.textures.rows import TextureRow, total_size, total_warning
from ctstudio.core.tools.wiimm_convert import ImageFormat
from ctstudio.gui.project_details import DetailsSnapshot
from ctstudio.gui.services import AppServices
from ctstudio.gui.textures_model import (
    FORMAT,
    MIPMAPS,
    ROW_ROLE,
    Index,
    Shown,
    TexturesFilter,
    TexturesModel,
    size_text,
)
from ctstudio.gui.textures_service import TexturesService, TexturesSnapshot
from ctstudio.gui.views.plain import plain_label
from ctstudio.gui.views.project_details import ProjectDetailsDialog

WORKER_NAME = "ctstudio-course-textures"
INTRO = (
    "CT Studio recommends a format and mipmap count for each texture the course model's last "
    "Blender export wrote. Change any of them here; bold values are your own choices, and "
    "only those are saved."
)
SHOWN: tuple[tuple[str, Shown], ...] = (
    ("All textures", "all"),
    ("Changed by you", "changed"),
    ("With notes", "notes"),
)
KEEP = "Keep"
THUMB = 32
NAME_WIDTH = 240  # px at most for the name column; longer names are cut in the middle


class TexturesDialog(ProjectDetailsDialog):
    SUBJECT = "course textures"
    worker_name = WORKER_NAME

    def __init__(
        self,
        services: AppServices,
        *,
        service: TexturesService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self._textures_service = service if service is not None else TexturesService()
        self._loaded: TexturesSnapshot | None = None
        self.model = TexturesModel()
        self.shown = TexturesFilter(self.model)
        super().__init__(services, parent=parent)
        self.setObjectName("texturesDialog")
        self.setWindowTitle("Course textures")
        self.resize(800, 520)
        self.model.dataChanged.connect(self._footer)
        self.model.modelReset.connect(self._footer)
        self.model.modelReset.connect(self._fit_columns)

    def _make_fields(self) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self, "texturesIntro", INTRO))
        self.filter = QComboBox(self)
        self.filter.setObjectName("texturesFilter")
        self.filter.setToolTip("Which textures the table lists.")
        for text, shown in SHOWN:
            self.filter.addItem(text, shown)
        self.filter.currentIndexChanged.connect(self._filter)
        top = QHBoxLayout()
        label = QLabel("&Show", self)
        label.setBuddy(self.filter)
        top.addWidget(label)
        top.addWidget(self.filter)
        top.addStretch()
        layout.addLayout(top)
        layout.addWidget(self._make_table())
        layout.addLayout(self._make_bulk())
        self.total = plain_label(self, "texturesTotal")
        layout.addWidget(self.total)
        self._make_footer(layout)

    def _make_table(self) -> QTableView:
        self.table = QTableView(self)
        self.table.setObjectName("texturesTable")
        self.table.setModel(self.shown)
        self.editors = TextureEditors(self.table)
        self.editors.open_changed.connect(self._controls)
        self.table.setItemDelegate(self.editors)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setIconSize(QSize(THUMB, THUMB))
        self.table.setAccessibleName("Course textures")
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)  # notes
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)  # long names; tooltip: path
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.selectionModel().selectionChanged.connect(self._selection_changed)
        return self.table

    def _fit_columns(self) -> None:
        """Size the columns and rows once per load: sizing them on every edit is slow."""
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, min(self.table.columnWidth(0), NAME_WIDTH))
        self.table.resizeRowsToContents()

    def _make_bulk(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.bulk_format = QComboBox(self)
        self.bulk_format.setObjectName("texturesBulkFormat")
        self.bulk_format.setToolTip("The format every selected texture gets.")
        self.bulk_format.addItem(KEEP, None)
        for name in BLOCKS:
            self.bulk_format.addItem(name, name)
        self.bulk_mipmaps = QSpinBox(self)
        self.bulk_mipmaps.setObjectName("texturesBulkMipmaps")
        self.bulk_mipmaps.setToolTip("The mipmap count every selected texture gets.")
        self.bulk_mipmaps.setRange(-1, MAX_MIPMAPS)
        self.bulk_mipmaps.setSpecialValueText(KEEP)
        self.bulk_mipmaps.setValue(-1)
        self.bulk_format.currentIndexChanged.connect(self._selection_changed)
        self.bulk_mipmaps.valueChanged.connect(self._selection_changed)
        self.apply_button = QPushButton("&Apply", self)
        self.apply_button.setObjectName("texturesApply")
        self.apply_button.setToolTip("Give the selected textures this format and mipmap count.")
        self.apply_button.clicked.connect(self._apply)
        self.reset_button = QPushButton("&Reset to recommended", self)
        self.reset_button.setObjectName("texturesReset")
        self.reset_button.setToolTip("Forget your choices for the selected textures.")
        self.reset_button.clicked.connect(lambda: self.model.reset_rows(self.selected()))
        for text, box in (
            ("Selected textures: &format", self.bulk_format),
            ("&mipmaps", self.bulk_mipmaps),
        ):
            label = QLabel(text, self)
            label.setBuddy(box)  # also the box's name for screen readers
            box.setAccessibleName(text.replace("&", "").removeprefix("Selected textures: "))
            row.addWidget(label)
            row.addWidget(box)
        for button in (self.apply_button, self.reset_button):
            button.setAutoDefault(False)  # Enter must not press them (keyPressEvent)
        row.addWidget(self.apply_button)
        row.addStretch()
        row.addWidget(self.reset_button)
        return row

    def _selection_changed(self, *_args: object) -> None:
        self._controls()

    def selected(self) -> list[int]:
        """The selected rows, as rows of the model (not of the filtered table)."""
        chosen = self.table.selectionModel().selectedRows()
        return sorted(self.shown.mapToSource(index).row() for index in chosen)

    def _apply(self) -> None:
        format = self.bulk_format.currentData()
        mipmaps = self.bulk_mipmaps.value()
        self.model.edit_rows(
            self.selected(),
            format=format if isinstance(format, str) else None,
            mipmaps=None if mipmaps < 0 else mipmaps,
        )

    def _filter(self) -> None:
        chosen: object = self.filter.currentData()
        for _text, shown in SHOWN:
            if shown == chosen:
                self.shown.show_only(shown)

    def _footer(self) -> None:
        rows = self.model.rows
        self._controls()  # Save follows whether there is anything to save
        if not rows:
            self.total.clear()
            return
        known = [row for row in rows if row.size is not None]
        total = size_text(total_size(rows))
        said = f"Total: {total} once encoded ({len(known)} of {len(rows)} textures)."
        warning = total_warning(rows)
        self.total.setText(said if warning is None else f"{said}\n{warning.message} {warning.hint}")

    def _controls(self) -> None:
        """Save is on when something changed, or while a cell's editor is open: its value
        counts only when it closes, and a click on a Save that is off would not close it."""
        super()._controls()
        if not self.model.changed and not self.editors.editing:
            self.save_button.setEnabled(False)

    def _editing_controls(self, editable: bool) -> None:
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.AllEditTriggers
            if editable
            else QAbstractItemView.EditTrigger.NoEditTriggers
        )
        chosen = editable and bool(self.table.selectionModel().selectedRows())
        for widget in (self.bulk_format, self.bulk_mipmaps, self.reset_button):
            widget.setEnabled(chosen)
        keep = self.bulk_format.currentData() is None and self.bulk_mipmaps.value() < 0
        self.apply_button.setEnabled(chosen and not keep)  # "Keep" twice changes nothing

    @override
    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter applies the selected-textures row when focus is in it; it never saves (Save
        is a click: an Enter meant for a box or the table must not close the window)."""
        if event.key() not in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            super().keyPressEvent(event)
        elif self._focus_in(self.bulk_format, self.bulk_mipmaps):  # "Keep" twice: no change
            self._apply()

    def _focus_in(self, *boxes: QWidget) -> bool:
        focus = cast("QWidget | None", self.focusWidget())  # None when nothing has focus
        return focus is not None and any(b is focus or b.isAncestorOf(focus) for b in boxes)

    @property
    def unsaved(self) -> bool:
        return self.model.changed

    @override
    def finish_edits(self) -> None:
        self.editors.finish()

    def _busy_text(self, saving: bool) -> str:
        return "Saving the texture settings…" if saving else "Reading the course textures…"

    @staticmethod
    def _result_root(result: object) -> Path | None:
        if isinstance(result, TexturesSnapshot):
            result = result.details
        return result.root if isinstance(result, DetailsSnapshot) else None

    def _load(self, project: Project) -> object:
        return self._textures_service.load(project)

    def accept(self) -> None:
        project, loaded = self.project, self._loaded
        if self._busy or not self._allowed() or project is None or loaded is None:
            return
        self.editors.finish()  # an edit still open in a cell is part of what is saved
        overrides = self.model.overrides
        self._start(lambda: self._textures_service.save(project, loaded, overrides), saving=True)

    def _completed(self, payload: object) -> None:
        self._busy = False
        project = self.project if self._allowed() else None  # None: the project changed
        if isinstance(payload, TexturesSnapshot) and project is not None:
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
            self.problem.setText(f"Could not {doing} the course textures. {reason(payload)}")
        self._controls()


class TextureEditors(QStyledItemDelegate):
    """A format list (with each format's encoded size) and a mipmap count box."""

    open_changed = Signal()  # an editor opened or closed

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._open: QWidget | None = None

    @property
    def editing(self) -> bool:
        return self._open is not None

    def finish(self) -> None:
        """Commit and close the editor still open in a cell, if any."""
        editor, self._open = self._open, None
        if editor is not None and shiboken6.isValid(editor):  # Qt may have deleted it
            self.commitData.emit(editor)
            self.closeEditor.emit(editor, QStyledItemDelegate.EndEditHint.NoHint)
        self.open_changed.emit()

    @override
    def destroyEditor(self, editor: QWidget, index: Index) -> None:
        if editor is self._open:
            self._open = None
        super().destroyEditor(editor, index)
        self.open_changed.emit()

    @override
    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: Index) -> QWidget:
        row = index.data(ROW_ROLE)
        if index.column() == FORMAT and isinstance(row, TextureRow):
            box = QComboBox(parent)
            box.setObjectName("textureFormatEditor")
            self._open = box
            sizes: Mapping[ImageFormat, int] = (
                row.recommendation.sizes if row.recommendation else {}
            )
            for name in BLOCKS:
                box.addItem(f"{name} ({size_text(sizes.get(name))})", name)
            self.open_changed.emit()
            return box
        if index.column() == MIPMAPS:
            spin = QSpinBox(parent)
            spin.setObjectName("textureMipmapsEditor")
            spin.setRange(0, MAX_MIPMAPS)
            self._open = spin
            self.open_changed.emit()
            return spin
        return super().createEditor(parent, option, index)

    @override
    def setEditorData(self, editor: QWidget, index: Index) -> None:
        value: object = index.data(Qt.ItemDataRole.EditRole)
        if isinstance(editor, QComboBox):
            editor.setCurrentIndex(editor.findData(value))
        elif isinstance(editor, QSpinBox) and isinstance(value, int):
            editor.setValue(value)

    @override
    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: Index) -> None:
        if isinstance(editor, QComboBox):
            model.setData(index, editor.currentData(), Qt.ItemDataRole.EditRole)
        elif isinstance(editor, QSpinBox):
            model.setData(index, editor.value(), Qt.ItemDataRole.EditRole)


def reason(payload: object) -> str:
    """Why a load or save failed, for the window's problem line."""
    if isinstance(payload, CTStudioError):
        return str(payload)
    if isinstance(payload, Exception):
        return f"{str(payload) or type(payload).__name__}\nNext: close this window and try again."
    return "The project changed.\nNext: close this window and open it again."
