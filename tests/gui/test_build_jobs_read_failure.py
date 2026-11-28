"""P5-T07 build steps: a read that fails unexpectedly (split from test_build_jobs.py, 400 lines)."""

from __future__ import annotations

import logging

import pytest
from editor_request_helpers import settled
from pytestqt.qtbot import QtBot
from test_build_jobs import HeldJobs, page_with

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def test_a_read_that_fails_unexpectedly_leaves_the_choice_off(
    qtbot: QtBot, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.ERROR, logger="ctstudio")
    held = HeldJobs()
    held.load_error = RuntimeError("synthetic read failure")
    with page_with(qtbot, held=held) as (page, _held, _services):
        banner = page.jobs.banner.text()
        assert "Could not read" in banner and "synthetic read failure" in banner, banner
        assert not page.jobs.combo.isEnabled(), "a choice that was never read is on"
        faults = [r for r in caplog.records if r.exc_info is not None]
        assert [r.getMessage() for r in faults] == [
            "Reading or saving the build steps setting failed"
        ]
        page.jobs.combo.activated.emit(2)  # past Qt's own disabling
        assert settled(qtbot, lambda: not page.jobs.busy)
        assert held.names() == ["load"], "a pick before any good read was saved"
        held.load_error = None
        page.reload()
        assert settled(qtbot, lambda: not page.jobs.busy and page.jobs.combo.isEnabled())
        assert page.jobs.banner.isHidden(), "a good reread kept the old error"
