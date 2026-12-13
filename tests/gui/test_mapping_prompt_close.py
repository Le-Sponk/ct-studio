"""P6-GATE R1: a collection review that waits is never opened by the window closing.

A review wished for while a build or a launch runs waits for it to end (``MappingPrompt``).
Closing the window stops that work, and the build's ``running_changed(False)`` or the launch's
``busy_changed(False)`` then reaches ``MappingPrompt.sync`` from inside ``closeEvent``: the
review opened there would hold the project (``AppServices.editing``), so closing it raised
"Project details are open" and showed a dialog on a closing window. The window now tells the
prompt it closes, as it tells export on save; a refused close keeps the wish for later.
"""

from __future__ import annotations

import threading
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest
from build_fakes import FakeBuilds, summary
from build_window_helpers import result, started
from launch_controller_helpers import LaunchWork
from mapping_helpers import mapping_project
from pytestqt.qtbot import QtBot
from test_mapping_prompt import QUIET_MS, Window
from waits import settled

import ctstudio.gui.main_window as main_window
from ctstudio.core.build.events import BuildFinished, BuildStarted
from ctstudio.gui.build_controller import BuildController
from ctstudio.gui.launch_controller import LaunchController
from ctstudio.gui.services import AppServices
from ctstudio.gui.status_service import StatusService

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
WORK = ["build", "launch"]


def _no_tools(**_kw: object) -> tuple[()]:
    return ()


class Held:
    """A window with an unreviewed project, a review wished for, and a build or launch held."""

    def __init__(self, qtbot: QtBot, tmp_path: Path, work: str) -> None:
        self.builds, self.launches = FakeBuilds(), LaunchWork()
        self.builds.gate = threading.Event()
        steps = ("stage:kcl",)
        self.builds.events = [BuildStarted(steps), BuildFinished(summary(ran=steps))]
        status = StatusService(evaluate=lambda _project, _tools: {}, find_tools=_no_tools)
        self.services = AppServices(
            status=status,
            build=BuildController(plan=self.builds.plan, build=self.builds.run),
            launch=LaunchController(blender=self.launches, folders=self.launches),
        )
        self.shell = Window(qtbot, tmp_path, self.services)
        self.window, self.reviews = self.shell.window, self.shell.reviews
        self.project = mapping_project(tmp_path / "project")
        self.shell.open(qtbot, self.project)
        if work == "build":
            self.window.dashboard.builds.controls.test_button.click()
            started(qtbot, self.window, self.builds)
        else:
            assert self.services.launch.start(self.project)  # Open in Blender, held
            assert self.launches.entered.wait(10) and self.services.launch.busy
        self.window.mapping_prompt.chosen(self.project)  # waits for the work to end
        assert self.window.mapping_prompt.pending and self.reviews == []

    def release(self) -> None:
        assert self.builds.gate is not None
        self.builds.gate.set()
        self.launches.gate.set()

    def ended(self) -> bool:
        return not self.services.build.running and not self.services.launch.busy


@contextmanager
def held(qtbot: QtBot, tmp_path: Path, work: str) -> Generator[Held]:
    made = Held(qtbot, tmp_path, work)
    try:
        yield made
    finally:
        made.release()
        made.shell.close()
        made.project.close()


@pytest.mark.parametrize("work", WORK)
def test_closing_while_a_review_waits_opens_nothing(
    qtbot: QtBot, tmp_path: Path, work: str
) -> None:
    with held(qtbot, tmp_path, work) as made:
        made.release()  # the work ends while the window stops it
        assert result(made.window.close) is True
        assert made.reviews == [], "the review opened on a closing window"
        assert not made.services.editing
        assert made.services.project is None  # closed: its lock is given back
        assert not made.window.isVisible()
        qtbot.wait(QUIET_MS)
        assert made.reviews == []


@pytest.mark.parametrize("work", WORK)
def test_a_refused_close_keeps_the_review_for_later(
    qtbot: QtBot, tmp_path: Path, work: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(main_window, "_SHUTDOWN_WAIT", 0.0)
    with held(qtbot, tmp_path, work) as made:
        assert result(made.window.close) is False  # the work is still stopping
        assert made.window.isVisible() and made.services.project is made.project
        assert made.reviews == [] and made.window.mapping_prompt.pending
        made.release()
        assert settled(qtbot, made.ended)
        assert settled(qtbot, lambda: len(made.reviews) == 1), "the review never opened"
        assert made.reviews[0].isVisible()
        assert not made.window.mapping_prompt.pending
