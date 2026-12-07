"""P6-T05a: the Blender source card in the real window: light/dark pictures, whole buttons.

Synthetic project and export; the pictures go to ``tests/artifacts/screens/``.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_new_project_window import quiet_services
from waits import settled
from wizard_fakes import shot

from ctstudio.core.bridge.result import ExportManifest, ExportResult
from ctstudio.core.build.blender_export import LastExport
from ctstudio.core.project.project import Project
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.status_service import StatusResult

pytestmark = [pytest.mark.gui, pytest.mark.timeout(30)]
EXPORT = LastExport(
    datetime(2026, 12, 7, 3, 4, tzinfo=UTC),
    ExportManifest(
        "5.2.2 LTS",
        "1.12.0",
        "c",
        (
            ExportResult("dae", "course.dae", 14, 12840, 2.0),
            ExportResult("kcl", "course.kcl", 5, 2930, 1.0),
            ExportResult("dae", "vrcorn_model.dae", 1, 512, 0.5),
        ),
        6.4,
    ),
)


@contextmanager
def window(
    qtbot: QtBot, folder: Path, size: tuple[int, int], *, on: bool = False
) -> Generator[MainWindow]:
    view = MainWindow(quiet_services())
    qtbot.addWidget(view)
    view.resize(*size)
    view.show()
    qtbot.waitUntil(lambda: not view.welcome.busy)
    root = folder / "Piste de Nuit é"
    project = Project.create(root, "Piste de Nuit é", blend=root / "night ü.blend")
    blender = replace(project.manifest.blender, export_on_save=on)  # P6-T05b
    project.save(replace(project.manifest, blender=blender))
    view._opened(project)  # pyright: ignore[reportPrivateUsage] - the welcome page's signal
    assert settled(qtbot, lambda: not view.dashboard.busy)
    view.services.status.updated.emit(StatusResult(project.root, {}, export=EXPORT))
    try:
        yield view
    finally:
        view.close()


def _dark() -> QPalette:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    dark = QPalette(app.palette())
    for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
        dark.setColor(role, QColor("#202530"))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        dark.setColor(role, QColor("#f3f5f8"))
    return dark


def test_source_card_pictures_light_and_dark(qtbot: QtBot, tmp_path: Path) -> None:
    with window(qtbot, tmp_path, (1000, 900)) as view:
        card = view.dashboard.source
        assert card.summary_label.text().startswith("Course model: 14 objects, 12,840 triangles.")
        shot(card, "p6-t05a-source-card-light.png")
        shot(view, "p6-t05a-dashboard-light.png")
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        original = app.palette()
        app.setPalette(_dark())
        try:
            shot(card, "p6-t05a-source-card-dark.png")
            shot(view, "p6-t05a-dashboard-dark.png")
        finally:
            app.setPalette(original)


def test_in_the_smallest_window_the_card_buttons_are_whole(qtbot: QtBot, tmp_path: Path) -> None:
    with window(qtbot, tmp_path, (720, 480)) as view:
        card = view.dashboard.source
        buttons = [card.open_button, card.export_button, card.mapping_button]

        def whole() -> bool:
            return all(
                b.width() >= b.sizeHint().width()
                and b.mapTo(card, QPoint()).x() + b.width() <= card.width()
                for b in buttons
            )

        assert settled(qtbot, whole), "a source card button was cut"
        shot(card, "p6-t05a-source-card-small.png")


def test_export_choice_pictures_light_and_dark(qtbot: QtBot, tmp_path: Path) -> None:
    """P6-T05b: the card with "Export when the .blend is saved" ticked, and a refusal."""
    with window(qtbot, tmp_path, (1000, 900), on=True) as view:
        card = view.dashboard.source
        assert card.option.isChecked() and card.option.isEnabled()
        shot(card, "p6-t05b-source-card-light.png")
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        original = app.palette()
        app.setPalette(_dark())
        try:
            shot(card, "p6-t05b-source-card-dark.png")
            card.show_choice("Another window is editing this project. Close it first.")
            shot(card, "p6-t05b-source-card-note-dark.png")
        finally:
            app.setPalette(original)


def test_in_the_smallest_window_the_choice_is_whole(qtbot: QtBot, tmp_path: Path) -> None:
    with window(qtbot, tmp_path, (720, 480), on=True) as view:
        card = view.dashboard.source
        box = card.option
        assert settled(qtbot, lambda: box.width() >= box.sizeHint().width()), "the choice was cut"
        shot(card, "p6-t05b-source-card-small.png")
