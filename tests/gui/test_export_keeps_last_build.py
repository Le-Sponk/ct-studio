"""P7-T05e2 (owner decisions 2026-12-23): a run that only exports the .blend keeps the
last build's output and card results.

Saving the .blend runs the Blender export only (``test_export_on_save.py`` checks that its
one planned run is ``only=blender_export``). Here: after a failed build, Export now or a save
leaves the build's lines in the log, followed by one line saying they are kept (once, and
never when no build is shown), and leaves "Build: failed" on the cards, also after the
export ends; the exports' own lines follow. A build clears both again, and so does showing
the project again. Pictures (light and dark)
stay in tests/artifacts/screens.
"""

from __future__ import annotations

import threading

import pytest
from build_fakes import FakeBuilds, summary
from outside_visual_helpers import visual_style
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_dashboard_builds import finish_build, setup
from wizard_fakes import shot

from ctstudio.core.build.blender_export import STEP_ID as EXPORT
from ctstudio.core.build.events import (
    BuildEvent,
    BuildFinished,
    BuildStarted,
    LogLine,
    NodeFailed,
)
from ctstudio.gui.build_log_model import LogRole
from ctstudio.gui.dashboard_builds import KEPT
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.dashboard import Dashboard

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
__all__ = ["setup"]
Setup = tuple[Dashboard, AppServices, FakeBuilds]
DAMAGED = "Collision: the KCL is damaged"
FAILED = summary("failed", ran=(), failed=("stage:kcl",), not_run=("stage:kmp",))
EXPORTED = summary(ran=(EXPORT,))
SHOWN = {"kcl": "Build: failed", "kmp": "Build: not run"}


def run(
    page: Dashboard,
    services: AppServices,
    fake: FakeBuilds,
    qtbot: QtBot,
    *events: BuildEvent,
    export: bool = False,
    saved: bool = False,
) -> None:
    fake.events = list(events)
    fake.gate = threading.Event()
    page.builds.start(export=export, saved=saved)
    finish_build(qtbot, services, fake)


def texts(page: Dashboard) -> list[str]:
    model = page.builds.log.model
    return [str(model.data(model.index(i), LogRole.Text)) for i in range(model.rowCount())]


def labels(page: Dashboard) -> dict[str, str]:
    cards = page.cards.items()
    return {part: card.build_label.text() for part, card in cards if card.build_label.text()}


def failed_build(page: Dashboard, services: AppServices, fake: FakeBuilds, qtbot: QtBot) -> None:
    steps = ("stage:kcl", "stage:kmp", "assemble", "validate")
    failed = NodeFailed("stage:kcl", DAMAGED, None, False)
    run(
        page,
        services,
        fake,
        qtbot,
        BuildStarted(steps),
        LogLine("stage:kcl", DAMAGED),
        failed,
        BuildFinished(FAILED),
    )
    assert texts(page) == [DAMAGED]
    assert labels(page) == SHOWN


def export(
    page: Dashboard, services: AppServices, fake: FakeBuilds, qtbot: QtBot, *, saved: bool
) -> None:
    lines = (BuildStarted((EXPORT,)), LogLine(EXPORT, "Blender: exported"))
    run(page, services, fake, qtbot, *lines, BuildFinished(EXPORTED), export=True, saved=saved)


@pytest.mark.parametrize("saved", [False, True], ids=["export-now", "saved"])
def test_an_export_keeps_the_failed_builds_log_and_cards(
    setup: Setup, qtbot: QtBot, saved: bool
) -> None:
    page, services, fake = setup
    failed_build(page, services, fake, qtbot)
    export(page, services, fake, qtbot, saved=saved)
    assert fake.planned[-1]["only"] == EXPORT
    assert KEPT == (
        "Export only: the last build's output above and its results on the cards are kept."
    )
    assert texts(page) == [DAMAGED, KEPT, "Blender: exported"]
    assert labels(page) == SHOWN
    export(page, services, fake, qtbot, saved=saved)  # only its own lines: said once
    assert texts(page) == [DAMAGED, KEPT, "Blender: exported", "Blender: exported"]
    assert labels(page) == SHOWN

    fine = (BuildStarted(("stage:kcl",)), LogLine("stage:kcl", "Collision: fine"))
    run(page, services, fake, qtbot, *fine, BuildFinished(summary()))  # a build starts afresh
    assert texts(page) == ["Collision: fine"]
    assert labels(page) == {"kcl": "Build: done"}


def test_a_build_clears_the_kept_lines_when_it_starts(setup: Setup, qtbot: QtBot) -> None:
    page, services, fake = setup
    failed_build(page, services, fake, qtbot)
    export(page, services, fake, qtbot, saved=True)
    fake.gate = threading.Event()
    page.builds.start()
    assert texts(page) == [] and labels(page) == {}
    finish_build(qtbot, services, fake)


def test_an_export_with_nothing_to_keep_adds_no_line(setup: Setup, qtbot: QtBot) -> None:
    page, services, fake = setup
    export(page, services, fake, qtbot, saved=True)
    export(page, services, fake, qtbot, saved=False)  # no build's output to keep
    assert texts(page) == ["Blender: exported", "Blender: exported"]
    assert labels(page) == {}


def test_a_failed_start_still_counts_as_a_build_shown(setup: Setup, qtbot: QtBot) -> None:
    page, services, fake = setup
    failed_build(page, services, fake, qtbot)
    fake.gate = threading.Event()
    page.builds.start()  # a build starts: the old output is gone, its own will show
    finish_build(qtbot, services, fake)
    export(page, services, fake, qtbot, saved=True)
    assert texts(page)[-2:] == [KEPT, "Blender: exported"]


def test_showing_the_project_again_forgets_the_kept_build(setup: Setup, qtbot: QtBot) -> None:
    page, services, fake = setup
    failed_build(page, services, fake, qtbot)
    project = services.project
    assert project is not None
    page.set_project(project, changed=True)
    qtbot.waitUntil(lambda: not page.busy)
    export(page, services, fake, qtbot, saved=False)
    assert texts(page) == ["Blender: exported"]  # no line: the build is no longer shown
    assert labels(page) == {}


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_kept_build_pictures(setup: Setup, qtbot: QtBot, dark: bool) -> None:
    page, services, fake = setup
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    with visual_style(app, dark, False):
        page.show()
        failed_build(page, services, fake, qtbot)
        export(page, services, fake, qtbot, saved=True)
        page.builds.log.toggle.setChecked(True)
        qtbot.waitUntil(lambda: page.builds.log.view.isVisible())
        page.resize(960, page.sizeHint().height())  # its own height, as in the scroll area
        QApplication.processEvents()
        assert page.cards["kcl"].build_label.isVisible()
        shot(page, f"p7-t05e2-export-keeps-build-{'dark' if dark else 'light'}.png")
