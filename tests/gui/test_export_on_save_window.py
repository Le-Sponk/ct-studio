"""P6-T05b with the rest of the window: the saved choice keeps other offers valid, and closing
the window with a queued "export on save" starts nothing.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from build_fakes import FakeBuilds, summary
from details_helpers import DetailsWork
from export_on_save_helpers import made_project
from outside_flow_helpers import change_stage, live_dashboard
from pytestqt.qtbot import QtBot
from test_new_project_window import quiet_services
from waits import settled

from ctstudio.core.build.events import BuildFinished, BuildStarted
from ctstudio.core.project.watch import ProjectWatcher
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.views.project_details import ProjectDetailsDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def test_after_the_choice_is_saved_lock_still_starts(qtbot: QtBot, tmp_path: Path) -> None:
    with live_dashboard(qtbot, tmp_path, blend=True) as (page, project, work, _area):
        banner = page.cards["kcl"].outside
        watcher = page.services.watcher._watcher  # pyright: ignore[reportPrivateUsage]
        assert isinstance(watcher, ProjectWatcher) and watcher.wait_ready(10)
        change_stage(project)
        assert settled(qtbot, banner.lock_button.isEnabled), "no outside-edit choice"
        page.source.option.click()  # export on save: saves the project file
        assert settled(qtbot, lambda: not page.services.editing and not page.busy)
        assert project.manifest.blender.export_on_save
        assert settled(qtbot, banner.lock_button.isEnabled), "the choice was not offered again"
        banner.lock_button.click()
        assert settled(qtbot, lambda: not page.services.launch.busy and not page.busy)
        assert [call[2] for call in work.calls] == ["lock"], "Lock was ignored"
        assert project.manifest.components.kcl.mode == "manual"
        assert project.manifest.blender.export_on_save  # the lock kept the choice


def test_closing_with_a_queued_export_starts_nothing(qtbot: QtBot, tmp_path: Path) -> None:
    fake = FakeBuilds()
    gate = fake.gate = threading.Event()
    fake.events = [BuildStarted(("stage:kcl",)), BuildFinished(summary(ran=("stage:kcl",)))]
    view = MainWindow(quiet_services(fake))
    qtbot.addWidget(view)
    view.show()
    try:
        assert settled(qtbot, lambda: not view.welcome.busy)
        project = made_project(tmp_path / "Piste", on=True)
        view._opened(project)  # pyright: ignore[reportPrivateUsage]
        page = view.dashboard
        assert settled(qtbot, lambda: not page.busy)
        page.export_on_save.timer.setInterval(150)
        page.builds.controls.test_button.click()
        assert settled(qtbot, lambda: fake.sent == 1)
        view.services.watcher.blend_saved.emit(project.root)
        assert settled(qtbot, lambda: page.export_on_save.pending)
        threading.Timer(0.3, gate.set).start()  # the build ends while the window closes
        assert view.close() is True, "closing was refused"
        assert [planned.get("only") for planned in fake.planned] == [None]
        assert not page.export_on_save.pending
    finally:
        gate.set()


def test_closing_with_details_open_starts_the_queued_export_nothing(
    qtbot: QtBot, tmp_path: Path
) -> None:
    fake = FakeBuilds()
    work = DetailsWork()
    view = MainWindow(
        quiet_services(fake),
        edit_project=lambda services, parent: ProjectDetailsDialog(
            services, service=work, parent=parent
        ),
    )
    qtbot.addWidget(view)
    view.show()
    assert settled(qtbot, lambda: not view.welcome.busy)
    project = made_project(tmp_path / "Piste", on=True)
    view._opened(project)  # pyright: ignore[reportPrivateUsage]
    page = view.dashboard
    assert settled(qtbot, lambda: not page.busy)
    page.export_on_save.timer.setInterval(150)
    page.edit_button.click()
    dialog = view.findChild(ProjectDetailsDialog, "projectDetailsDialog")
    assert dialog is not None
    assert settled(qtbot, lambda: not dialog.busy and view.services.editing)
    view.services.watcher.blend_saved.emit(project.root)
    assert settled(qtbot, lambda: page.export_on_save.pending), "not queued behind the details"
    assert view.close() is True, "closing was refused"
    assert fake.planned == [], "closing the details started the queued export"
    assert not page.export_on_save.pending
