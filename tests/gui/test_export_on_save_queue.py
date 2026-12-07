"""P6-T05b: when a queued "export on save" starts, and what drops it.

A queued export waits for a newer save's quiet time, for a build, an edit (Project details)
or a launch. An Export now that really starts exports the .blend as saved so far, so it drops
the waiting save and the queued export; a refused Export now keeps them, and a build does not
drop them (until P7/P8 a build does not export). A save heard after the run started still
counts, even before the run has said which steps it has.
"""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

import pytest
from build_fakes import summary
from export_on_save_helpers import QUIET_MS, Board, board
from launch_controller_helpers import LaunchWork
from PySide6.QtCore import QCoreApplication
from pytestqt.qtbot import QtBot
from waits import settled

from ctstudio.core.build.blender_export import STEP_ID
from ctstudio.core.build.events import BuildFinished, BuildStarted
from ctstudio.gui.launch_controller import LaunchController

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
BUILD = ("stage:kcl", "assemble")


def _runs(made: Board, steps: tuple[str, ...]) -> threading.Event:
    """Each run says it has ``steps``, then waits for the returned gate."""
    gate = threading.Event()
    made.builds.gate = gate
    made.builds.events = [BuildStarted(steps), BuildFinished(summary(ran=steps))]
    return gate


def _told(qtbot: QtBot, made: Board, count: int) -> None:
    """The run's first event (its steps) was delivered to the dashboard."""
    assert settled(qtbot, lambda: made.builds.sent >= count)
    QCoreApplication.sendPostedEvents()


def test_a_queued_export_waits_for_a_newer_save(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        gate = _runs(made, BUILD)
        made.page.builds.controls.test_button.click()
        _told(qtbot, made, 1)
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        made.page.export_on_save.timer.setInterval(1000)
        made.save()  # a newer save: its quiet time runs again
        QCoreApplication.sendPostedEvents()
        gate.set()
        assert settled(qtbot, lambda: not made.services.build.running)
        assert made.exports() == [None], "the export did not wait for the newer save"
        assert made.no_more(qtbot, 2), made.exports()
        assert made.exports() == [None, STEP_ID]


def test_export_now_drops_a_waiting_save(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        _runs(made, (STEP_ID,)).set()
        made.page.export_on_save.timer.setInterval(1000)
        made.save()
        assert settled(qtbot, made.page.export_on_save.timer.isActive)
        assert settled(qtbot, made.page.builds.ready)  # the save's status check is over
        assert made.page.export_on_save.timer.isActive()  # and its quiet time still runs
        made.page.source.export_button.click()
        assert made.no_more(qtbot, 1), made.exports()
        assert not made.page.export_on_save.timer.isActive()
        result = made.page.builds.controls.last_result.text()
        assert result.startswith("Export succeeded"), result  # Export now's, not a save's


def test_export_now_drops_a_queued_export(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        gate = _runs(made, BUILD)
        made.page.builds.controls.test_button.click()
        _told(qtbot, made, 1)
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        made.page.export_on_save.timer.setInterval(1000)
        made.save()
        QCoreApplication.sendPostedEvents()
        gate.set()
        assert settled(qtbot, lambda: not made.services.build.running)
        _runs(made, (STEP_ID,)).set()
        made.page.source.export_button.click()  # while the newer save's quiet time runs
        assert made.no_more(qtbot, 2), made.exports()
        assert made.exports() == [None, STEP_ID]
        assert not made.page.export_on_save.pending
        assert not made.page.export_on_save.timer.isActive()


def test_a_refused_export_now_keeps_the_queued_export(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        gate = _runs(made, BUILD)
        made.page.builds.controls.test_button.click()
        _told(qtbot, made, 1)
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        made.page.builds.start(export=True)  # refused: the build still runs
        assert made.page.export_on_save.pending
        gate.set()
        assert made.no_more(qtbot, 2), made.exports()
        assert made.exports() == [None, STEP_ID]


def test_a_build_does_not_drop_a_waiting_save(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        gate = _runs(made, BUILD)
        made.page.export_on_save.timer.setInterval(1000)
        made.save()
        assert settled(qtbot, made.page.export_on_save.timer.isActive)
        assert settled(qtbot, made.page.builds.ready)  # the save's status check is over
        assert made.page.export_on_save.timer.isActive()  # and its quiet time still runs
        made.page.builds.controls.test_button.click()
        _told(qtbot, made, 1)
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        gate.set()
        assert made.no_more(qtbot, 2), made.exports()
        assert made.exports() == [None, STEP_ID]


def test_a_save_after_export_now_started_still_exports(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        gate = _runs(made, (STEP_ID,))
        made.page.source.export_button.click()
        _told(qtbot, made, 1)
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        gate.set()
        assert made.no_more(qtbot, 2), made.exports()
        assert made.exports() == [STEP_ID, STEP_ID]


def test_a_save_before_the_run_says_its_steps_still_exports(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        gate = _runs(made, (STEP_ID,))
        made.page.source.export_button.click()
        made.services.watcher.blend_saved.emit(made.project.root)  # before BuildStarted arrives
        _told(qtbot, made, 1)
        assert made.page.export_on_save.timer.isActive() or made.page.export_on_save.pending
        gate.set()
        assert made.no_more(qtbot, 2), made.exports()
        assert made.exports() == [STEP_ID, STEP_ID]


def test_a_queued_export_starts_after_an_edit_is_cancelled(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.services.editing = True  # Project details is open
        made.page.sync()
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        qtbot.wait(QUIET_MS)
        assert made.exports() == []
        made.services.editing = False  # Cancel
        made.page.sync()
        assert made.no_more(qtbot, 1), made.exports()


def test_a_queued_export_is_dropped_when_a_new_blend_is_saved(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.services.editing = True
        made.page.sync()
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        (made.project.root / "night.blend").write_bytes(b"BLENDER another")
        info = replace(made.project.manifest.project, blend="night.blend")
        made.project.save(replace(made.project.manifest, project=info))  # Save in details
        made.services.editing = False
        made.services.status.clear()
        made.page.set_project(made.project, changed=True)  # as the window republishes it
        assert not made.page.export_on_save.pending
        assert made.no_more(qtbot, 0), made.exports()


def test_a_queued_export_waits_for_a_launch(qtbot: QtBot, tmp_path: Path) -> None:
    work = LaunchWork()
    launch = LaunchController(blender=work, folders=work)
    try:
        with board(qtbot, tmp_path, launch=launch) as made:
            assert made.services.launch.start(made.project)  # Open in Blender, held by the test
            assert work.entered.wait(10) and made.services.launch.busy
            made.save()
            assert settled(qtbot, lambda: made.page.export_on_save.pending)
            qtbot.wait(QUIET_MS)
            assert made.exports() == []
            work.gate.set()
            assert made.no_more(qtbot, 1), made.exports()
    finally:
        work.gate.set()


def test_nothing_starts_while_the_window_closes(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.page.export_on_save.closing(True)
        made.save()  # heard while the services stop
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        made.page.sync()
        qtbot.wait(QUIET_MS)
        assert made.exports() == []
        made.page.export_on_save.closing(False)  # closing was refused: the window stays
        made.page.sync()
        assert made.no_more(qtbot, 1), made.exports()
