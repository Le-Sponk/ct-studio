"""The Course materials table's cell editors (P7-T04d3): a list of a setting's choices.

Moved out of ``materials_dialog`` (P7-T07c2) to keep the window within its size budget.
"""

from __future__ import annotations

from functools import partial
from typing import override

import shiboken6
from PySide6.QtCore import QAbstractItemModel, QObject, Qt
from PySide6.QtWidgets import QComboBox, QStyledItemDelegate, QStyleOptionViewItem, QWidget

from ctstudio.gui.materials_model import CHOICES_ROLE, Index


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
