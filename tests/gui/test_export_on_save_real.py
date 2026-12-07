"""P6-T05b with the real project watcher: Blender's way of saving exports exactly once.

Blender saves ``course.blend`` by writing ``course.blend@``, renaming the old file to
``course.blend1`` and renaming ``course.blend@`` to ``course.blend``. This repeats that with
real files under a real watcher (watchfiles), twice in a row; builds are ``FakeBuilds``.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from build_fakes import FakeBuilds
from export_on_save_helpers import made_project, no_tools
from pytestqt.qtbot import QtBot
from waits import settled

from ctstudio.core.build.blender_export import STEP_ID
from ctstudio.core.project.watch import ProjectWatcher
from ctstudio.gui.build_controller import BuildController
from ctstudio.gui.services import AppServices
from ctstudio.gui.status_service import StatusService
from ctstudio.gui.views.dashboard import Dashboard

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def _blender_save(blend: Path, data: bytes) -> None:
    temporary = blend.with_name(blend.name + "@")
    temporary.write_bytes(data)
    os.replace(blend, blend.with_name(blend.name + "1"))
    os.replace(temporary, blend)


def test_blenders_save_pattern_exports_exactly_once(qtbot: QtBot, tmp_path: Path) -> None:
    fake = FakeBuilds()
    status = StatusService(evaluate=lambda _p, _t: {}, find_tools=no_tools, delay_ms=1)
    services = AppServices(status=status, build=BuildController(plan=fake.plan, build=fake.run))
    project = made_project(tmp_path / "Pistë 日本", on=True)
    services.adopt(project)
    try:
        page = Dashboard(services)
        qtbot.addWidget(page)
        page.set_project(project)
        page.show()
        page.export_on_save.timer.setInterval(1500)  # both saves land well inside it
        assert settled(qtbot, lambda: not page.busy)
        watcher = services.watcher._watcher  # pyright: ignore[reportPrivateUsage]
        assert isinstance(watcher, ProjectWatcher) and watcher.wait_ready(10)
        blend = project.root / "course.blend"
        _blender_save(blend, b"BLENDER saved once")
        _blender_save(blend, b"BLENDER saved twice")  # within the quiet time: one export
        assert settled(qtbot, lambda: len(fake.planned) >= 1)
        qtbot.wait(2500)
        assert [planned["only"] for planned in fake.planned] == [STEP_ID]
        (project.root / "course.blend1").write_bytes(b"BLENDER backup touched")
        qtbot.wait(2500)
        assert len(fake.planned) == 1, "a change of the backup copy exported"
    finally:
        assert services.shutdown(10)
