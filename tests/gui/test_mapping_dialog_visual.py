"""P6-T02c2: Blender collections dialog pictures (suggestion, missing name, error, busy).

Each picture is saved under the test's temporary folder and in ``tests/artifacts/screens/``.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from mapping_helpers import WORKING, GatedBlender, mapping, plain
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.qtbot import QtBot
from waits import settled
from wizard_fakes import shot

from ctstudio.core.bridge.mapping_names import Part
from ctstudio.core.errors import ToolNotFound
from ctstudio.gui.views.mapping_dialog import ASKING, MappingDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
SCREEN_WIDTH = 800


def _fits(dialog: MappingDialog) -> bool:
    """Every shown wrapped label has the height its text needs, inside the window."""
    QApplication.processEvents()
    labels = [label for label in dialog.findChildren(QLabel) if label.isVisible() and label.text()]
    return all(
        label.height() >= label.heightForWidth(label.width())
        and label.geometry().bottom() <= dialog.height()
        for label in labels
        if label.wordWrap()
    )


def picture(qtbot: QtBot, dialog: MappingDialog, folder: Path, name: str) -> None:
    assert settled(qtbot, lambda: _fits(dialog)), f"{name}: a label is cut short"
    assert dialog.width() <= SCREEN_WIDTH and dialog.minimumSizeHint().width() <= SCREEN_WIDTH
    shot(dialog, name)
    folder.mkdir(exist_ok=True)
    assert dialog.grab().save(str(folder / name), "PNG")


def test_mapping_dialog_screenshots(qtbot: QtBot, tmp_path: Path) -> None:
    shots = tmp_path / "shots"
    with mapping(qtbot, tmp_path / "a", GatedBlender(WORKING)) as (dialog, *_rest):
        assert plain(dialog.notes.text()).startswith("Warning: 3 meshes in 'KCL'")
        picture(qtbot, dialog, shots, "p6-t02c2-mapping-suggested.png")
    saved: dict[Part, str | None] = {
        "kcl": "KCL",
        "course": "Old course",
        "skybox": None,
        "minimap": "Skybox",
    }
    with mapping(qtbot, tmp_path / "b", saved=saved) as (dialog, *_rest):
        assert dialog.combos["course"].currentText() == "Old course (not in the .blend)"
        picture(qtbot, dialog, shots, "p6-t02c2-mapping-missing.png")
    missing = GatedBlender(ToolNotFound("Blender", "Set its path in Settings → Tools."))
    with mapping(qtbot, tmp_path / "c", missing) as (dialog, *_rest):
        assert "Blender was not found." in dialog.problem.text()
        picture(qtbot, dialog, shots, "p6-t02c2-mapping-error.png")
    held = GatedBlender()
    held.gate = threading.Event()
    with mapping(qtbot, tmp_path / "d", held, wait=False) as (dialog, *_rest):
        qtbot.waitUntil(lambda: len(held.calls) == 1)
        assert dialog.busy and dialog.progress.isVisible() and dialog.problem.text() == ASKING
        picture(qtbot, dialog, shots, "p6-t02c2-mapping-busy.png")
    assert sorted(path.name for path in shots.iterdir()) == [
        "p6-t02c2-mapping-busy.png",
        "p6-t02c2-mapping-error.png",
        "p6-t02c2-mapping-missing.png",
        "p6-t02c2-mapping-suggested.png",
    ]
