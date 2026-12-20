"""Editing in the Course textures window's table (P7-T04d3 review): an editor's value counts
when the editor closes, so Save is on while one is open (a click on a Save that is off would
not close it), and the filter moves rows only then.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QSpinBox
from pytestqt.qtbot import QtBot
from test_textures_dialog import FORMAT, MIPMAPS, edit_cell, select, shown, textures
from textures_helpers import course_project

from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import TEXTURE_FORMATS, TextureFormat, TextureOverride
from ctstudio.core.textures.recommend import BLOCKS
from ctstudio.gui.views.textures_dialog import TexturesDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


@pytest.mark.parametrize("column", [FORMAT, MIPMAPS])
def test_a_first_change_in_an_open_editor_is_saved_with_a_click(
    qtbot: QtBot, tmp_path: Path, column: int
) -> None:
    """P7-T04d3 review: Save is off until something changed; a click on a button that is off
    does not close the editor, so Save is on while an editor is open."""
    project = course_project(tmp_path)
    with textures(qtbot, project) as (dialog, _services):
        assert not dialog.save_button.isEnabled()
        dialog.table.edit(dialog.table.model().index(1, column))
        assert dialog.save_button.isEnabled() and dialog.model.overrides == {}
        if column == FORMAT:
            box = dialog.findChild(QComboBox, "textureFormatEditor")
            assert isinstance(box, QComboBox)
            box.setCurrentIndex(box.findData("IA8"))
            box.activated.emit(box.currentIndex())
        else:
            spin = dialog.findChild(QSpinBox, "textureMipmapsEditor")
            assert isinstance(spin, QSpinBox)
            spin.selectAll()
            QTest.keyClicks(spin, "0")  # typed over the recommendation
        QTest.mouseClick(dialog.save_button, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: not dialog.isVisible())
    saved = manifest_io.load(project.root / "ctstudio.toml").components.course_model.textures
    glass = TextureOverride(format="IA8") if column == FORMAT else TextureOverride(mipmaps=0)
    assert dict(saved) == {"glass.png": glass}


def test_save_is_on_only_while_an_editor_is_open(qtbot: QtBot, tmp_path: Path) -> None:
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        for column in (FORMAT, MIPMAPS):
            dialog.table.edit(dialog.table.model().index(1, column))
            assert dialog.editors.editing and dialog.save_button.isEnabled()
            dialog.editors.finish()
            assert not dialog.editors.editing and not dialog.save_button.isEnabled()
            assert dialog.model.overrides == {}, "opening an editor changes nothing"


def _changed_view(dialog: TexturesDialog, *names: str) -> None:
    dialog.filter.setCurrentIndex(dialog.filter.findData("changed"))
    assert shown(dialog) == list(names)


@pytest.mark.parametrize("column", [FORMAT, MIPMAPS])
def test_an_edited_row_stays_shown_until_its_editor_closes(
    qtbot: QtBot, tmp_path: Path, column: int
) -> None:
    """P7-T04d3 review 2: in "Changed by you", a value passing through the recommendation
    (no override) must not take the row, and its open editor, away. glass.png is the second
    texture but the only row shown, so the view's row is not the texture's."""
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        advice = dialog.model.rows[1].recommendation
        assert dialog.model.rows[1].name == "glass.png" and advice is not None
        others: list[TextureFormat] = [
            f for f in TEXTURE_FORMATS if f in BLOCKS and f != advice.format
        ]  # annotated: a list of literals is inferred as list[str]
        assert advice.mipmaps >= 1
        start = others[0] if column == FORMAT else advice.mipmaps - 1
        edit_cell(dialog, "glass.png", column, start)
        _changed_view(dialog, "glass.png")
        dialog.table.edit(dialog.table.model().index(0, column))
        if column == FORMAT:
            box = dialog.findChild(QComboBox, "textureFormatEditor")
            assert isinstance(box, QComboBox)
            for value in (advice.format, others[1]):  # the recommendation on the way
                box.setCurrentIndex(box.findData(value))
                box.activated.emit(box.currentIndex())
                assert shown(dialog) == ["glass.png"]
                assert dialog.findChild(QComboBox, "textureFormatEditor") is box
            expected = TextureOverride(format=others[1])
        else:
            spin = dialog.findChild(QSpinBox, "textureMipmapsEditor")
            assert isinstance(spin, QSpinBox)
            for _step in range(2):  # through the recommendation, one past it
                QTest.keyClick(spin, Qt.Key.Key_Up)
                assert shown(dialog) == ["glass.png"]
                assert dialog.findChild(QSpinBox, "textureMipmapsEditor") is spin
            expected = TextureOverride(mipmaps=advice.mipmaps + 1)
        dialog.editors.finish()
        assert dialog.model.overrides == {"glass.png": expected}
        assert shown(dialog) == ["glass.png"]


def test_a_row_back_at_the_recommendation_leaves_when_its_editor_closes(
    qtbot: QtBot, tmp_path: Path
) -> None:
    """Also with the row selected and another shown (review 3: this once crashed)."""
    with textures(qtbot, course_project(tmp_path)) as (dialog, _services):
        edit_cell(dialog, "road.png", MIPMAPS, 1)
        edit_cell(dialog, "glass.png", FORMAT, "I4")
        _changed_view(dialog, "road.png", "glass.png")
        select(dialog, "glass.png")
        dialog.table.edit(dialog.table.model().index(1, FORMAT))
        box = dialog.findChild(QComboBox, "textureFormatEditor")
        assert isinstance(box, QComboBox)
        advice = dialog.model.rows[1].recommendation
        assert advice is not None
        box.setCurrentIndex(box.findData(advice.format))
        box.activated.emit(box.currentIndex())
        assert shown(dialog) == ["road.png", "glass.png"]
        dialog.editors.finish()
        assert dialog.model.overrides == {"road.png": TextureOverride(mipmaps=1)}
        assert shown(dialog) == ["road.png"]
