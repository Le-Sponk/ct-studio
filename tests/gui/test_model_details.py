"""P7-T05c: the course model card's last build (counts and the step's warnings).

The summary is read by the status thread (``StatusService(load_model=...)``), never the GUI
thread; the card only shows it. A fake build's post-build refresh reads the real staged
model and build cache; screenshots of the card light and dark.
"""

from __future__ import annotations

import struct
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from build_fakes import WAIT
from build_window_helpers import build_window, eventually, finished, started
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from wizard_fakes import shot

from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.model_summary import STEP, ModelSummary
from ctstudio.core.build.node import BuildContext, Node, NodeResult
from ctstudio.core.components import state
from ctstudio.core.components.registry import COMPONENTS
from ctstudio.core.components.status import ComponentStatus, State, settings_key
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.project.project import Project
from ctstudio.core.validation.issues import Issue
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.status_service import STATUS_THREAD, StatusResult, StatusService
from ctstudio.gui.views.model_details import (
    LONG,
    POINTS,
    SHOWN,
    ModelDetails,
    counts_text,
    warnings_text,
)

pytestmark = [pytest.mark.gui, pytest.mark.timeout(30)]


def note(text: str) -> Issue:
    return Issue("warning", "course_model", "PICTURE_CONVERTED", text, None, "stage")


SUMMARY = ModelSummary(
    1_258_291,
    4,
    6,
    3456,
    (
        note("fence.jpg was converted to a PNG for the import."),
        note("water.png is 2048 px wide; it was made 1024 px for the game."),
    ),
)


def test_counts_read_as_plain_words() -> None:
    assert counts_text(SUMMARY) == "4 materials, 6 textures, 3,456 points, 1.2 MiB"
    one = ModelSummary(900, 1, 1, 1)
    assert counts_text(one) == "1 material, 1 texture, 1 point, 900 B"
    assert counts_text(ModelSummary(1, 0, 0, 0)) == "0 materials, 0 textures, 0 points, 1 B"
    unread = ModelSummary(2048, None, None, None)
    assert counts_text(unread) == (
        "2.0 KiB; CT Studio could not read the model, so its contents are not shown."
    )


def test_the_card_lists_a_few_warnings_and_the_tooltip_all() -> None:
    assert warnings_text(ModelSummary(1, 0, 0, 0)) == ("", "")
    many = ModelSummary(1, 0, 0, 0, tuple(note(f"Note {n}.") for n in range(1, SHOWN + 3)))
    listed, every = warnings_text(many)
    assert listed.splitlines() == [
        f"{SHOWN + 2} notes from when CT Studio last made it:",
        *(f"• Note {n}." for n in range(1, SHOWN + 1)),
        "…and 2 more (hover here, or see the build log)",
    ]
    assert every.splitlines()[1:] == [f"• Note {n}." for n in range(1, SHOWN + 3)]
    exactly = ModelSummary(1, 0, 0, 0, tuple(note(f"Note {n}.") for n in range(SHOWN)))
    assert warnings_text(exactly)[0] == warnings_text(exactly)[1]  # all shown: no "more"
    single = warnings_text(ModelSummary(1, 0, 0, 0, (note("Only one."),)))[0]
    assert single.splitlines()[0] == "1 note from when CT Studio last made it:"
    long = "x" * (LONG + 10)
    cut, whole = warnings_text(ModelSummary(1, 0, 0, 0, (note(long),)))
    assert (
        cut.splitlines()[1] == f"{('• ' + long)[: LONG - 1]}…" and len(cut.splitlines()[1]) == LONG
    )
    assert whole.splitlines()[1] == f"• {long}"  # the tooltip has it whole
    fits = "y" * (LONG - 2)
    assert warnings_text(ModelSummary(1, 0, 0, 0, (note(fits),)))[0].splitlines()[1] == f"• {fits}"


def test_the_details_show_and_hide(qtbot: QtBot) -> None:
    details = ModelDetails()
    qtbot.addWidget(details)
    details.show()
    details.show_summary(None)
    assert details.isHidden() and details.counts.text() == ""
    assert details.accessibleName() == "Course model details"
    assert details.warnings.accessibleName() == "Course model build notes"
    assert details.counts.accessibleName() == "Course model contents"
    details.show_summary(SUMMARY)
    assert details.counts.toolTip() == POINTS
    assert details.accessibleDescription() == f"{counts_text(SUMMARY)}\n{warnings_text(SUMMARY)[1]}"
    assert not details.isHidden()
    assert details.counts.text() == counts_text(SUMMARY)
    assert details.warnings.text() == warnings_text(SUMMARY)[0]
    assert details.toolTip() == warnings_text(SUMMARY)[1] == details.warnings.toolTip()
    many = ModelSummary(1, 0, 0, 0, tuple(note(f"Note {n}.") for n in range(SHOWN + 1)))
    details.show_summary(many)
    listed, every = warnings_text(many)
    assert details.warnings.text() == listed != every == details.toolTip()  # the tip has all
    assert details.warnings.toolTip() == every
    details.show_summary(ModelSummary(1, 0, 0, 0))
    assert details.warnings.isHidden() and details.warnings.text() == ""
    assert details.toolTip() == ""
    assert details.accessibleDescription() == counts_text(ModelSummary(1, 0, 0, 0))
    details.show_summary(None)
    assert details.accessibleDescription() == ""


# --- read on the status thread ----------------------------------------------------------------


class SlowReader:
    """A ``load_model`` that waits for the test; records where it ran."""

    def __init__(self) -> None:
        self.gate = threading.Event()
        self.threads: list[str] = []
        self.error: Exception | None = None

    def __call__(self, root: Path, manifest: Manifest) -> ModelSummary | None:
        self.threads.append(threading.current_thread().name)
        assert self.gate.wait(WAIT / 1000)
        if self.error is not None:
            raise self.error
        return SUMMARY


def no_statuses(_project: object, _tools: object) -> dict[str, ComponentStatus]:
    return {}


def no_tools(**_kwargs: object) -> frozenset[str]:
    return frozenset()


@pytest.fixture
def made() -> Iterator[tuple[StatusService, SlowReader]]:
    reader = SlowReader()
    service = StatusService(
        evaluate=no_statuses, find_tools=no_tools, load_model=reader, delay_ms=1
    )
    yield service, reader
    reader.gate.set()
    assert service.shutdown(WAIT / 1000)


def test_a_slow_reader_never_holds_the_gui_thread(
    qtbot: QtBot, tmp_path: Path, made: tuple[StatusService, SlowReader]
) -> None:
    service, reader = made
    project = Project.create(tmp_path / "Slow é", "Slow é")
    seen: list[object] = []
    service.updated.connect(seen.append)
    service.request(project)
    eventually(qtbot, lambda: reader.threads == [STATUS_THREAD], "the reader did not start")
    qtbot.wait(50)  # the GUI thread keeps running while the reader waits
    assert seen == [] and service.busy
    reader.gate.set()
    eventually(qtbot, lambda: bool(seen), "no result")
    [result] = seen
    assert isinstance(result, StatusResult) and result.model == SUMMARY


def test_a_reader_failure_leaves_the_statuses(
    qtbot: QtBot, tmp_path: Path, made: tuple[StatusService, SlowReader]
) -> None:
    service, reader = made
    reader.error = OSError("busy")
    reader.gate.set()
    project = Project.create(tmp_path / "Busy", "Busy")
    seen: list[object] = []
    service.updated.connect(seen.append)
    service.failed.connect(seen.append)
    service.request(project)
    eventually(qtbot, lambda: bool(seen), "no answer")
    [result] = seen
    assert isinstance(result, StatusResult) and result.model is None, result


# --- on the dashboard -------------------------------------------------------------------------

BRRES = b"bres\xfe\xff\x00\x00" + struct.pack(">IHH", 0x80, 0x10, 1) + b"root" + bytes(0x6C)


def stage_a_build(root: Path, manifest: Manifest, *issues: Issue) -> None:
    """What a course model build leaves: the staged model and the step's cached warnings."""
    staged = root / ".ctstudio" / "stage" / "course_model.brres"
    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.write_bytes(BRRES)

    def run(_ctx: BuildContext) -> NodeResult:
        return NodeResult()

    node = Node(STEP, (), (staged,), {}, (), frozenset(), 1, run)
    cache = BuildCache.load(root)
    cache.store(node, cache.check(node, {}), issues)
    cache.save()
    record = state.record(root, settings_key(manifest, "course_model"), (staged,), ())
    state.save_state(root, state.ProjectState({"course_model": record}))


def test_after_a_build_the_card_shows_the_model_and_its_warnings(
    qtbot: QtBot, tmp_path: Path
) -> None:
    with build_window(qtbot, tmp_path) as (view, project, fake):
        details = view.dashboard.model_details
        card = view.dashboard.cards["course_model"]
        assert details.parent() is card and details.isHidden()  # nothing built yet
        layout = card.layout()
        assert layout is not None
        assert layout.indexOf(details) == layout.indexOf(card.summary) + 1
        view.dashboard.builds.controls.test_button.click()
        started(qtbot, view, fake)
        stage_a_build(
            project.root, project.manifest, note("fence.jpg was converted to a PNG for the import.")
        )
        finished(qtbot, view, fake)  # the post-build refresh reads it on the status thread
        eventually(qtbot, lambda: details.isVisible(), "the card shows no build details")
        # a header with no model data: CT Studio's reader refuses it, so only its size shows
        assert details.counts.text().startswith("128 B; CT Studio could not read the model")
        assert details.warnings.text().splitlines() == [
            "1 note from when CT Studio last made it:",
            "• fence.jpg was converted to a PNG for the import.",
        ]
        other = Project.create(tmp_path / "Other", "Other")
        view._opened(other)  # pyright: ignore[reportPrivateUsage] - another project: nothing of this one's build is left
        assert details.isHidden() and details.counts.text() == ""


def _palette(dark: bool) -> QPalette:
    palette = QPalette(QApplication.palette())
    if dark:
        for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
            palette.setColor(role, QColor("#202530"))
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text):
            palette.setColor(role, QColor("#f3f5f8"))
    return palette


def show_built(view: MainWindow, project: Project) -> None:
    statuses = {spec.id: ComponentStatus(State.READY) for spec in COMPONENTS}
    view.services.status.updated.emit(StatusResult(project.root, statuses, model=SUMMARY))


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_card_screenshots(qtbot: QtBot, tmp_path: Path, dark: bool) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    old = app.palette()
    app.setPalette(_palette(dark))
    try:
        with build_window(qtbot, tmp_path) as (view, project, _fake):
            view.resize(1100, 900)
            show_built(view, project)
            card = view.dashboard.cards["course_model"]
            details = view.dashboard.model_details
            eventually(qtbot, lambda: details.isVisible(), "no details")
            QApplication.processEvents()
            assert details.geometry().bottom() <= card.height(), "the details fit the card"
            shot(card, f"p7-t05c-course-model-card-{'dark' if dark else 'light'}.png")
    finally:
        app.setPalette(old)
