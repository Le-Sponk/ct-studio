"""P6-T05b acceptance: saving the .blend exports it once, 2 s after the last save.

Exactly one export per burst of saves; a save during a build or a status check waits and
starts one export when the dashboard is free; nothing while the choice is off, for Blender's
backup copy, for a read-only project, without a part made in Blender, or once another project
is shown. The export is the same run as Export now, and the bar says a save started it.
"""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

import pytest
from export_on_save_helpers import QUIET_MS, board, made_project
from PySide6.QtCore import QCoreApplication
from pytestqt.qtbot import QtBot
from waits import settled

from ctstudio.core.build.blender_export import STEP_ID
from ctstudio.core.project.project import Project
from ctstudio.gui.export_on_save import DELAY_MS

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def test_the_quiet_time_is_two_seconds_and_ends_once(qtbot: QtBot, tmp_path: Path) -> None:
    assert DELAY_MS == 2000
    with board(qtbot, tmp_path) as made:
        timer = made.page.export_on_save.timer
        assert timer.isSingleShot()


def test_the_app_waits_two_seconds_by_default(qtbot: QtBot, tmp_path: Path) -> None:
    from ctstudio.gui.export_on_save import ExportOnSave

    with board(qtbot, tmp_path) as made:
        assert ExportOnSave(made.page).timer.interval() == 2000


def test_a_save_exports_exactly_once(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.save()
        QCoreApplication.sendPostedEvents()
        assert made.exports() == []  # not before the quiet time
        assert made.no_more(qtbot, 1), made.exports()
        assert made.exports() == [STEP_ID]
        assert made.builds.planned[0]["profile"] == "test"
        result = made.page.builds.controls.last_result
        assert settled(qtbot, lambda: result.text() != "")
        assert result.text() == "The .blend was saved. Export succeeded in 0.50 s."


def test_the_bar_says_a_save_started_it(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.builds.gate = threading.Event()
        made.save()
        activity = made.page.builds.controls.activity
        assert settled(qtbot, lambda: made.builds.sent == 1)
        assert activity.text() == "The .blend was saved. Planning the Blender export…"


def test_saves_close_together_export_once(qtbot: QtBot, tmp_path: Path) -> None:
    """Saves 0.6 s apart with a 1 s quiet time: wide margins either way on a slow machine
    (a timer that each save did not restart would export at 1 s and again at 2.2 s)."""
    with board(qtbot, tmp_path) as made:
        made.page.export_on_save.timer.setInterval(1000)
        for _ in range(3):
            made.save()
            qtbot.wait(600)
        assert made.exports() == []
        assert made.no_more(qtbot, 1), made.exports()


def test_a_save_during_a_build_queues_one_export(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.builds.gate = threading.Event()
        made.page.builds.controls.test_button.click()
        assert settled(qtbot, lambda: made.builds.sent == 1)
        made.save()
        qtbot.wait(QUIET_MS)
        made.save()  # a second save while it waits: still one export
        qtbot.wait(QUIET_MS)
        assert made.exports() == [None], "an export started while the build ran"
        assert made.page.export_on_save.pending
        made.builds.gate.set()
        assert made.no_more(qtbot, 2), made.exports()
        assert made.exports() == [None, STEP_ID]
        assert not made.page.export_on_save.pending


def test_a_save_during_a_status_check_waits_for_it(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.statuses.gate = threading.Event()
        made.save()  # the change also asks for statuses, which now wait
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        assert made.exports() == []
        made.statuses.gate.set()
        assert made.no_more(qtbot, 1), made.exports()


def test_with_the_choice_off_a_save_does_nothing(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, on=False) as made:
        made.save()
        assert made.no_more(qtbot, 0), made.exports()
        assert not made.page.export_on_save.timer.isActive()


@pytest.mark.parametrize("name", ["course.blend1", "course.blend@", "other.blend"])
def test_blenders_backup_and_other_files_do_nothing(
    qtbot: QtBot, tmp_path: Path, name: str
) -> None:
    with board(qtbot, tmp_path) as made:
        made.save(name)
        assert made.no_more(qtbot, 0), made.exports()


def test_a_blend_outside_the_project_counts(qtbot: QtBot, tmp_path: Path) -> None:
    art = tmp_path / "art é"
    art.mkdir()
    (art / "track.blend").write_bytes(b"BLENDER stand-in")
    project = made_project(tmp_path / "Piste", on=True, blend=str(art / "track.blend"))
    with board(qtbot, tmp_path, project=project) as made:
        made.save("track.blend", art)
        assert made.no_more(qtbot, 1), made.exports()


def test_without_a_part_made_in_blender_a_save_does_nothing(qtbot: QtBot, tmp_path: Path) -> None:
    project = made_project(tmp_path / "Piste", on=True)
    parts = project.manifest.components
    manual = {
        name: replace(getattr(parts, name), mode="manual")
        for name in ("course_model", "kcl", "skybox")
    }
    project.save(replace(project.manifest, components=replace(parts, **manual)))
    with board(qtbot, tmp_path, project=project) as made:
        made.save()
        assert made.no_more(qtbot, 0), made.exports()


def test_a_read_only_project_does_not_export(qtbot: QtBot, tmp_path: Path) -> None:
    holder = made_project(tmp_path / "Piste", on=True)
    holder.close()
    owner = Project.open(holder.root)
    try:
        viewer = Project.open(holder.root)
        assert viewer.read_only
        with board(qtbot, tmp_path, project=viewer) as made:
            made.save()
            assert made.no_more(qtbot, 0), made.exports()
    finally:
        owner.close()


def test_showing_another_project_drops_the_waiting_save(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.save()
        QCoreApplication.sendPostedEvents()
        assert made.page.export_on_save.timer.isActive()
        other = made_project(tmp_path / "Other", on=True)
        made.services.adopt(other)
        made.page.set_project(other)
        assert not made.page.export_on_save.timer.isActive()
        assert made.no_more(qtbot, 0), made.exports()


def test_showing_another_project_drops_a_queued_export(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.statuses.gate = threading.Event()
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        other = made_project(tmp_path / "Other", on=True)  # it exports on save too
        made.services.adopt(other)
        made.page.set_project(other)
        assert not made.page.export_on_save.pending
        made.statuses.gate.set()
        assert made.no_more(qtbot, 0), made.exports()


def test_a_save_of_another_projects_blend_does_nothing(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.services.watcher.blend_saved.emit(tmp_path / "another project")
        assert not made.page.export_on_save.timer.isActive()
        assert made.no_more(qtbot, 0), made.exports()


def test_an_export_waits_while_the_window_cannot_start_one(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.page.builds.can_start = lambda: False  # e.g. the window is closing
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.pending)
        qtbot.wait(QUIET_MS)
        assert made.exports() == [] and made.page.export_on_save.pending
        made.page.builds.can_start = lambda: True
        made.page.sync()
        assert made.no_more(qtbot, 1), made.exports()
