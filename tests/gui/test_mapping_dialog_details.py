"""P6-GATE S1: a failed Blender inspection offers "Copy details" with Blender's output and log.

The mapping review's problem line says what went wrong and what to do next; the details (what
Blender printed, where ``blender.log`` is) are copied with the button, as on the dashboard.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from mapping_helpers import GatedBlender, mapping
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from ctstudio.core.bridge.run import BridgeRunError
from ctstudio.core.errors import ToolNotFound
from ctstudio.gui.mapping_service import inspection_log

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
SAID = (
    "Could not read the Blender collections. Blender stopped early.\n"
    "Next: Read blender.log in .ctstudio/inspect."
)


def _failed(details: str = "") -> GatedBlender:
    blender = GatedBlender()
    blender.result = BridgeRunError(
        "Blender stopped early.",
        hint="Read blender.log in .ctstudio/inspect.",
        exit_code=1,
        details=details,
    )
    return blender


def test_blenders_output_and_log_are_copied_with_the_message(qtbot: QtBot, tmp_path: Path) -> None:
    QApplication.clipboard().clear()
    with mapping(qtbot, tmp_path, _failed("Error: Python: Traceback\n  oops")) as (
        dialog,
        _services,
        project,
        _work,
    ):
        button = dialog.copy_details
        assert button.isVisible() and button.objectName() == "mappingCopyDetails"
        assert button.accessibleName() == "Copy details of the Blender collections message"
        button.click()
        log = project.root / ".ctstudio" / "inspect" / "blender.log"
        assert inspection_log(project.root) == log
        assert QApplication.clipboard().text() == (
            f"{SAID}\n\nError: Python: Traceback\n  oops\n\nBlender's log: {log}"
        )


def test_without_output_the_log_is_still_named(qtbot: QtBot, tmp_path: Path) -> None:
    QApplication.clipboard().clear()
    with mapping(qtbot, tmp_path, _failed()) as (dialog, _services, project, _work):
        assert dialog.copy_details.isVisible()
        dialog.copy_details.click()
        log = inspection_log(project.root)
        assert QApplication.clipboard().text() == f"{SAID}\n\nBlender's log: {log}"


def test_no_details_no_button(qtbot: QtBot, tmp_path: Path) -> None:
    """Blender never started: there is no log to name and nothing more to copy."""
    blender = GatedBlender()
    blender.result = ToolNotFound("Blender", "Set its path in Settings → Tools.")
    with mapping(qtbot, tmp_path, blender) as (dialog, *_rest):
        assert dialog.problem.text() != ""
        assert not dialog.copy_details.isVisible()


def test_an_answer_from_blender_shows_no_button(qtbot: QtBot, tmp_path: Path) -> None:
    with mapping(qtbot, tmp_path) as (dialog, *_rest):
        assert dialog.problem.text() == ""
        assert not dialog.copy_details.isVisible()
