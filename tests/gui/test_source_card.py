"""P6-T05a: the dashboard's Blender source card: the .blend, the last export, three actions.

The card is the grid's first cell; Export now runs just the Blender export through the
dashboard's build owner; Review mapping… opens Project → Blender collections…. Projects,
exports and builds are synthetic (``FakeBuilds`` never starts Blender).
"""

from __future__ import annotations

import threading
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import pytest
from build_fakes import WAIT, FakeBuilds, summary
from PySide6.QtWidgets import QGridLayout, QPushButton
from pytestqt.qtbot import QtBot
from test_mapping_dialog_window import window_with_mapping
from test_new_project_window import quiet_services
from waits import settled

from ctstudio.core.bridge.result import ExportManifest, ExportResult
from ctstudio.core.build.blender_export import STEP_ID, LastExport
from ctstudio.core.build.events import BuildFinished
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.project.project import Project
from ctstudio.gui.services import AppServices
from ctstudio.gui.source_text import EXPORT_TIP, MAPPING_TIP, NO_BLEND
from ctstudio.gui.source_text import WAIT as WAIT_TIP
from ctstudio.gui.status_service import StatusResult
from ctstudio.gui.views.dashboard import Dashboard
from ctstudio.gui.views.source_card import SourceCard

OPEN_TIP = "Start Blender with this project's source file."

pytestmark = [pytest.mark.gui, pytest.mark.timeout(30)]
FINISHED = datetime(2026, 12, 7, 3, 4, tzinfo=UTC)
DONE = LastExport(
    FINISHED,
    ExportManifest("5.2.2", "1", "c", (ExportResult("kcl", "course.kcl", 2, 30, 1.0),), 4.0),
)


@contextmanager
def board(
    qtbot: QtBot, folder: Path, *, blend: bool = True, builds: FakeBuilds | None = None
) -> Generator[tuple[Dashboard, AppServices, Project]]:
    services = quiet_services(builds)
    root = folder / "Pistë 日本"
    project = Project.create(root, "Pistë 日本", blend=root / "course.blend" if blend else None)
    services.adopt(project)
    try:
        page = Dashboard(services)
        qtbot.addWidget(page)
        page.set_project(project)
        page.resize(900, 800)
        page.show()
        assert settled(qtbot, lambda: not page.busy)
        yield page, services, project
    finally:
        assert services.shutdown(10)


def _buttons(page: Dashboard) -> list[QPushButton]:
    card = page.source
    return [card.open_button, card.export_button, card.mapping_button]


def _states(page: Dashboard) -> list[tuple[bool, str, str]]:
    return [(b.isEnabled(), b.toolTip(), b.accessibleDescription()) for b in _buttons(page)]


def _grid(page: Dashboard) -> QGridLayout:
    grid = page.source.parentWidget()
    assert grid is page
    found = [child for child in page.findChildren(QGridLayout) if child.indexOf(page.source) >= 0]
    assert len(found) == 1
    return found[0]


def test_the_source_card_is_the_first_cell_and_holds_the_blender_actions(
    qtbot: QtBot, tmp_path: Path
) -> None:
    with board(qtbot, tmp_path) as (page, _services, project):
        grid = _grid(page)
        assert grid.getItemPosition(grid.indexOf(page.source)) == (0, 0, 1, 1)
        first = page.cards[next(iter(page.cards))]
        assert grid.getItemPosition(grid.indexOf(first)) == (0, 1, 1, 1)
        strip = page.source.buttons.layout()
        assert strip is not None
        assert all(strip.indexOf(button) >= 0 for button in _buttons(page))
        header = page.header_buttons.layout()
        assert header is not None and header.indexOf(page.open_blender) == -1
        assert page.open_blender is page.source.open_button
        assert page.source_label is page.source.path_label
        assert page.source_label.full_text == str(project.root / "course.blend")
        assert [b.text() for b in _buttons(page)] == [
            "Open in Blender",
            "Export now",
            "Review mapping…",
        ]


def test_the_last_export_comes_with_the_statuses(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as (page, services, project):
        card = page.source
        assert card.export_label.text() == "Not exported yet."
        assert card.summary_label.isHidden()
        services.status.updated.emit(StatusResult(project.root, {}, export=DONE))
        local = FINISHED.astimezone().strftime("%Y-%m-%d %H:%M")
        assert card.export_label.text() == f"Last export: {local}, took 4.0 s."
        assert card.summary_label.text() == "Collision: 2 objects, 30 triangles."
        assert not card.summary_label.isHidden()
        assert card.summary_label.toolTip() == card.summary_label.text()
        problem = "The last export could not be read: disk gone."
        services.status.updated.emit(StatusResult(project.root, {}, export_problem=problem))
        assert card.export_label.text() == problem
        assert card.export_label.accessibleDescription() == problem
        assert card.summary_label.isHidden() and card.summary_label.text() == ""


def test_another_projects_status_does_not_change_the_card(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as (page, services, _project):
        services.status.updated.emit(StatusResult(tmp_path / "other", {}, export=DONE))
        assert page.source.export_label.text() == "Not exported yet."


def test_rebinding_forgets_the_last_projects_export(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as (page, services, project):
        services.status.updated.emit(StatusResult(project.root, {}, export=DONE))
        page.set_project(project, changed=True)
        label = page.source.export_label
        assert label.text() == "Last export not checked yet."
        assert not label.isHidden() and label.accessibleDescription() == label.text()
        assert page.source.summary_label.isHidden()
        services.status.failed.emit(RuntimeError("The project folder is unavailable."))
        assert label.text() == "Last export not checked yet."  # never left blank


def test_without_a_project_the_card_says_nothing_of_an_export(qtbot: QtBot) -> None:
    card = SourceCard()
    qtbot.addWidget(card)
    card.bind(None)
    assert card.export_label.text() == "" and card.export_label.isHidden()


def test_the_actions_are_on_when_idle_with_a_blend(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as (page, _services, _project):
        assert _states(page) == [
            (True, OPEN_TIP, OPEN_TIP),
            (True, EXPORT_TIP, EXPORT_TIP),
            (True, MAPPING_TIP, MAPPING_TIP),
        ]


def test_without_a_blend_the_actions_say_where_to_choose_one(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, blend=False) as (page, _services, _project):
        assert _states(page) == [(False, NO_BLEND, NO_BLEND)] * 3
        assert page.source_label.full_text == "No Blender file chosen"


def test_export_now_runs_only_the_blender_export(qtbot: QtBot, tmp_path: Path) -> None:
    fake = FakeBuilds()
    fake.gate = threading.Event()
    with board(qtbot, tmp_path, builds=fake) as (page, services, _project):
        page.source.export_button.click()
        controls = page.builds.controls
        assert controls.activity.text() == "Planning the Blender export…"
        assert settled(qtbot, lambda: fake.sent == 1)
        assert _states(page) == [(False, WAIT_TIP, WAIT_TIP)] * 3
        fake.gate.set()
        assert settled(qtbot, lambda: not services.build.running)
        assert [(p["profile"], p["only"]) for p in fake.planned] == [("test", STEP_ID)]
        assert settled(qtbot, lambda: controls.last_result.text() != "")
        assert controls.last_result.text() == "Export succeeded in 0.50 s."
        assert settled(qtbot, lambda: page.source.export_button.isEnabled())


def test_an_export_nothing_changed_for_is_up_to_date(qtbot: QtBot, tmp_path: Path) -> None:
    fake = FakeBuilds()
    fake.events = [BuildFinished(summary(ran=(), skipped=(STEP_ID,)))]
    with board(qtbot, tmp_path, builds=fake) as (page, services, _project):
        page.source.export_button.click()
        assert settled(qtbot, lambda: not services.build.running)
        result = page.builds.controls.last_result
        assert settled(qtbot, lambda: result.text() != "")
        assert result.text() == "Export is up to date (nothing changed in Blender)."


def test_a_test_build_still_says_build(qtbot: QtBot, tmp_path: Path) -> None:
    fake = FakeBuilds()
    with board(qtbot, tmp_path, builds=fake) as (page, services, _project):
        page.source.export_button.click()
        assert settled(qtbot, lambda: not services.build.running and not page.busy)
        page.builds.controls.test_button.click()
        assert page.builds.controls.activity.text() == "Planning test build…"
        assert settled(qtbot, lambda: not services.build.running)
        assert fake.planned[-1]["only"] is None
        assert settled(qtbot, lambda: page.builds.controls.last_result.text() != "")
        assert page.builds.controls.last_result.text() == "Build succeeded in 0.50 s."


def test_an_export_that_cannot_start_says_export(qtbot: QtBot, tmp_path: Path) -> None:
    fake = FakeBuilds()
    fake.plan_error = BuildGraphError("Nothing to export.", hint="Set a part to auto mode.")
    with board(qtbot, tmp_path, builds=fake) as (page, services, _project):
        page.source.export_button.click()
        assert settled(qtbot, lambda: not services.build.running)
        notice = page.builds.controls.notice
        assert settled(qtbot, lambda: notice.text() != "")
        assert notice.text().startswith("Export failed: Nothing to export.")


def test_open_in_blender_and_review_mapping_are_requests(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as (page, _services, _project):
        with qtbot.waitSignal(page.blender_requested, timeout=WAIT):
            page.source.open_button.click()
        with qtbot.waitSignal(page.mapping_requested, timeout=WAIT):
            page.source.mapping_button.click()


def test_review_mapping_opens_the_blender_collections_dialog(qtbot: QtBot, tmp_path: Path) -> None:
    window, made = window_with_mapping(qtbot, tmp_path)
    try:
        window.dashboard.source.mapping_button.click()
        assert len(made) == 1 and made[0].isVisible()
        assert window.services.editing
        assert settled(qtbot, lambda: not made[0].busy)
        made[0].reject()
        assert settled(qtbot, lambda: not window.services.editing)
    finally:
        window.close()
