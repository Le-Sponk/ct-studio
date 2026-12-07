"""P6-T05a review (O3, O4): while Export now runs, the build bar speaks of the export.

Activity, the wait after a step, the retry sentence, the result with errors, and an export
the cache skipped (nothing changed in Blender). A build afterwards speaks of a build again.
"""

from __future__ import annotations

import pytest
from build_fakes import summary
from pytestqt.qtbot import QtBot

from ctstudio.core.build.blender_export import STEP_ID
from ctstudio.core.build.events import BuildStarted, NodeFinished, NodeStarted
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.validation.issues import Issue
from ctstudio.gui.views.build_controls import BuildControls

pytestmark = [pytest.mark.gui, pytest.mark.timeout(30)]
ERROR = Issue("error", "course_model", "BLENDER_IMAGE_MISSING", "Gone.", "Find it.", STEP_ID)


@pytest.fixture
def controls(qtbot: QtBot) -> BuildControls:
    widget = BuildControls()
    qtbot.addWidget(widget)
    widget.set_state(enabled=True, running=False)
    return widget


def _run(controls: BuildControls, *, export: bool) -> list[str]:
    """The activity lines of one run with the export step."""
    seen: list[str] = []
    controls.begin(False, export=export)
    seen.append(controls.activity.text())
    controls.show_event(BuildStarted((STEP_ID,)))
    seen.append(controls.activity.text())
    controls.show_event(NodeStarted(STEP_ID))
    seen.append(controls.activity.text())
    controls.show_event(NodeFinished(STEP_ID, 1.0, ()))
    seen.append(controls.activity.text())
    return seen


def test_an_export_speaks_of_exporting(controls: BuildControls) -> None:
    assert _run(controls, export=True) == [
        "Planning the Blender export…",
        "Exporting from Blender…",
        "Exporting from Blender…",
        f"Processed step: {STEP_ID}; waiting for export result…",
    ]


def test_a_build_after_an_export_speaks_of_building_again(controls: BuildControls) -> None:
    _run(controls, export=True)
    assert _run(controls, export=False) == [
        "Planning test build…",
        "Building…",
        f"Building step: {STEP_ID}",
        f"Processed step: {STEP_ID}; waiting for build result…",
    ]
    controls.show_summary(summary(skipped=(STEP_ID,)))
    assert controls.last_result.text() == "Build succeeded in 0.50 s."


def test_an_export_that_failed_to_start_asks_to_retry_the_export(
    controls: BuildControls,
) -> None:
    controls.begin(False, export=True)
    controls.show_error(RuntimeError("no Blender"))
    assert controls.notice.text() == (
        "Export failed: no Blender\nReview the problem and retry the export."
    )
    controls.begin(False)
    controls.show_error(RuntimeError("no wszst"))
    assert (
        controls.notice.text() == "Build failed: no wszst\nReview the problem and retry the build."
    )


def test_a_typed_error_keeps_its_own_next_step(controls: BuildControls) -> None:
    controls.begin(False, export=True)
    controls.show_error(BuildGraphError("Nothing to export.", hint="Set a part to auto mode."))
    assert (
        controls.notice.text()
        == "Export failed: Nothing to export.\nNext: Set a part to auto mode."
    )


def test_an_export_with_errors_points_at_the_blend(controls: BuildControls) -> None:
    controls.begin(False, export=True)
    controls.show_summary(summary(issues=(ERROR, ERROR)))
    assert controls.last_result.text() == (
        "Export finished in 0.50 s, but found 2 errors in the .blend. See Issues."
    )
    controls.begin(False)
    controls.show_summary(summary(issues=(ERROR,)))
    assert controls.last_result.text() == (
        "Build finished in 0.50 s, but the check found 1 error: the track may not load in the "
        "game yet. See Issues."
    )


def test_an_export_the_cache_skipped_is_up_to_date(controls: BuildControls) -> None:
    controls.begin(False, export=True)
    controls.show_summary(summary(ran=(), skipped=(STEP_ID,)))
    assert controls.last_result.text() == "Export is up to date (nothing changed in Blender)."
    controls.begin(False, export=True)
    controls.show_summary(summary(ran=(STEP_ID,)))
    assert controls.last_result.text() == "Export succeeded in 0.50 s."
    controls.begin(False, export=True)
    controls.show_summary(summary("failed", ran=(), skipped=(STEP_ID,)))
    assert controls.last_result.text() == "Export failed in 0.50 s."


def test_a_run_a_save_started_says_so_first(controls: BuildControls) -> None:
    controls.begin(False, export=True, saved=True)
    assert controls.activity.text() == "The .blend was saved. Planning the Blender export…"
    controls.show_summary(summary(ran=(), skipped=(STEP_ID,)))
    assert controls.last_result.text() == (
        "The .blend was saved. Export is up to date (nothing changed in Blender)."
    )
    controls.begin(False, export=True, saved=True)
    controls.show_error(RuntimeError("no Blender"))
    assert controls.notice.text() == (
        "The .blend was saved. Export failed: no Blender\nReview the problem and retry the export."
    )
    controls.begin(False, export=True)  # Export now: no cause
    assert controls.activity.text() == "Planning the Blender export…"
    controls.show_summary(summary(ran=(STEP_ID,)))
    assert controls.last_result.text() == "Export succeeded in 0.50 s."
