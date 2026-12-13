"""P6-T02c2: Blender collections dialog pictures (suggestion, missing name, errors, busy).

Light and dark (P6-GATE S6); the Blender failure shows "Copy details" (P6-GATE S1).

Each picture is saved under the test's temporary folder and in ``tests/artifacts/screens/``.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from mapping_helpers import WORKING, GatedBlender, mapping, plain
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.qtbot import QtBot
from test_component_mode_visual import dark_palette
from waits import settled
from wizard_fakes import shot

from ctstudio.core.bridge.mapping_names import Part
from ctstudio.core.bridge.run import BridgeRunError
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


def _blender_failed() -> GatedBlender:
    return GatedBlender(
        BridgeRunError(
            "Blender stopped before it read the .blend.",
            hint="Read blender.log in .ctstudio/inspect, then try again.",
            exit_code=1,
            details="Error: Python: Traceback (most recent call last): …",
        )
    )


def _pictures(qtbot: QtBot, tmp_path: Path, shots: Path, theme: str) -> None:
    with mapping(qtbot, tmp_path / "a", GatedBlender(WORKING)) as (dialog, *_rest):
        assert plain(dialog.notes.text()).startswith("Warning: 3 meshes in 'KCL'")
        picture(qtbot, dialog, shots, f"p6-t02c2-mapping-suggested{theme}.png")
    saved: dict[Part, str | None] = {
        "kcl": "KCL",
        "course": "Old course",
        "skybox": None,
        "minimap": "Skybox",
    }
    with mapping(qtbot, tmp_path / "b", saved=saved) as (dialog, *_rest):
        assert dialog.combos["course"].currentText() == "Old course (not in the .blend)"
        picture(qtbot, dialog, shots, f"p6-t02c2-mapping-missing{theme}.png")
    missing = GatedBlender(ToolNotFound("Blender", "Set its path in Settings → Tools."))
    with mapping(qtbot, tmp_path / "c", missing) as (dialog, *_rest):
        assert "Blender was not found." in dialog.problem.text()
        picture(qtbot, dialog, shots, f"p6-t02c2-mapping-error{theme}.png")
    with mapping(qtbot, tmp_path / "e", _blender_failed()) as (dialog, *_rest):
        assert dialog.copy_details.isVisible()  # P6-GATE S1
        picture(qtbot, dialog, shots, f"p6-gate-mapping-blender-failed{theme}.png")
    held = GatedBlender()
    held.gate = threading.Event()
    with mapping(qtbot, tmp_path / "d", held, wait=False) as (dialog, *_rest):
        qtbot.waitUntil(lambda: len(held.calls) == 1)
        assert dialog.busy and dialog.progress.isVisible() and dialog.problem.text() == ASKING
        picture(qtbot, dialog, shots, f"p6-t02c2-mapping-busy{theme}.png")


@pytest.mark.parametrize("theme", ["", "-dark"])
def test_mapping_dialog_screenshots(qtbot: QtBot, tmp_path: Path, theme: str) -> None:
    """Light and (P6-GATE S6) dark pictures of every state."""
    shots = tmp_path / "shots"
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    original = dark_palette(app) if theme else app.palette()
    try:
        _pictures(qtbot, tmp_path, shots, theme)
    finally:
        app.setPalette(original)
    assert sorted(path.name for path in shots.iterdir()) == [
        f"p6-gate-mapping-blender-failed{theme}.png",
        f"p6-t02c2-mapping-busy{theme}.png",
        f"p6-t02c2-mapping-error{theme}.png",
        f"p6-t02c2-mapping-missing{theme}.png",
        f"p6-t02c2-mapping-suggested{theme}.png",
    ]
