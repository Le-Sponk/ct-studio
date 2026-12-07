"""P6-T05a: the status run also reads the last Blender export back, for the source card.

The read happens on the status thread with the statuses (open, Refresh, after every build,
on outside changes); a file that cannot be read is said in its own field and never hides the
statuses.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from build_fakes import WAIT, project
from pytestqt.qtbot import QtBot

from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.bridge.result import ExportManifest
from ctstudio.core.build.blender_export import LastExport
from ctstudio.core.project.project import Project
from ctstudio.gui.status_service import STATUS_THREAD, StatusResult, StatusService

pytestmark = [pytest.mark.gui, pytest.mark.timeout(30)]
__all__ = ["project"]  # fixture used by name
DONE = LastExport(datetime(2026, 12, 7, 3, 4, tzinfo=UTC), ExportManifest("5.2", "1", "c", (), 1))


class Loader:
    def __init__(self, answer: LastExport | None = DONE, error: BaseException | None = None):
        self.answer, self.error = answer, error
        self.calls: list[tuple[Path, str]] = []

    def __call__(self, root: Path) -> LastExport | None:
        self.calls.append((root, threading.current_thread().name))
        if self.error is not None:
            raise self.error
        return self.answer


_MADE: list[StatusService] = []


def _no_tools(**_kw: object) -> tuple[str, ...]:
    return ()


@pytest.fixture(autouse=True)
def _shut_down() -> Iterator[None]:
    yield
    while _MADE:
        assert _MADE.pop().shutdown(WAIT / 1000)


def _result(qtbot: QtBot, project: Project, loader: Any) -> StatusResult:
    made = StatusService(
        evaluate=lambda _p, _t: {},
        find_tools=_no_tools,
        load_issues=lambda _root: None,
        load_export=loader,
        delay_ms=10,
    )
    _MADE.append(made)
    seen: list[object] = []
    made.updated.connect(seen.append)
    made.request(project)
    qtbot.waitUntil(lambda: bool(seen), timeout=WAIT)
    result = seen[0]
    assert isinstance(result, StatusResult)
    return result


def test_the_last_export_is_read_on_the_status_thread(qtbot: QtBot, project: Project) -> None:
    loader = Loader()
    result = _result(qtbot, project, loader)
    assert (result.export, result.export_problem) == (DONE, None)
    assert loader.calls == [(project.root, STATUS_THREAD)]


def test_never_exported_is_no_export_and_no_problem(qtbot: QtBot, project: Project) -> None:
    result = _result(qtbot, project, Loader(None))
    assert (result.export, result.export_problem) == (None, None)


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (
            BridgeFileError(Path("x/export_manifest.json"), "it is not valid JSON"),
            "Could not read the Blender export file export_manifest.json: it is not valid "
            "JSON. Export now writes it again.",
        ),
        (
            RuntimeError("disk gone."),
            "The last export could not be read: disk gone. Export now writes it again.",
        ),
        (
            RuntimeError(),
            "The last export could not be read: RuntimeError. Export now writes it again.",
        ),
        (
            PermissionError(13, "Access is denied", "x"),
            "The last export could not be read: Access is denied. Export now writes it again.",
        ),
        (
            OSError(22, ""),
            "The last export could not be read: a system error. Export now writes it again.",
        ),
    ],
)
def test_a_last_export_that_cannot_be_read_says_what_fixes_it_and_statuses_still_come(
    qtbot: QtBot, project: Project, error: BaseException, said: str
) -> None:
    """Never the generic "Try again… Copy details" of a bridge file: Export now fixes it."""
    result = _result(qtbot, project, Loader(error=error))
    assert result.export is None
    assert result.export_problem == said
    assert result.statuses == {}


def test_by_default_a_new_project_has_no_export(qtbot: QtBot, project: Project) -> None:
    made = StatusService(evaluate=lambda _p, _t: {}, find_tools=_no_tools, delay_ms=10)
    _MADE.append(made)
    seen: list[object] = []
    made.updated.connect(seen.append)
    made.request(project)
    qtbot.waitUntil(lambda: bool(seen), timeout=WAIT)
    result = seen[0]
    assert isinstance(result, StatusResult)
    assert (result.export, result.export_problem) == (None, None)
