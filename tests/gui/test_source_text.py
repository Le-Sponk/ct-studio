"""P6-T05a: the source card's words: the last export, and what each action does or why not.

Plain functions over a synthetic project and export; no window.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from pathlib import Path

import pytest

from ctstudio.core.bridge.result import ExportManifest, ExportResult
from ctstudio.core.build.blender_export import LastExport, export_time
from ctstudio.core.project.project import Project
from ctstudio.gui.source_text import (
    OPTION_TIP,
    export_action,
    exports_on_save,
    mapping_action,
    open_action,
    option_action,
    summary_text,
    when_text,
)

FINISHED = datetime(2026, 12, 7, 3, 4, 59, tzinfo=UTC)
# A fixed zone, unlike any CI's or this computer's: the result is the same everywhere.
ODD = timezone(-timedelta(hours=3, minutes=30))
NOT_ON_TIME = "the export time could not be read"


def _export(
    *results: ExportResult, seconds: float = 3.25, finished: datetime | None = FINISHED
) -> LastExport:
    return LastExport(finished, ExportManifest("5.2.2 LTS", "1.12.0", "c", results, seconds))


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    made = Project.create(tmp_path / "Pistë", "Pistë", blend=tmp_path / "Pistë" / "course.blend")
    try:
        yield made
    finally:
        made.close()


def _without_blend(project: Project) -> Project:
    info = dataclasses.replace(project.manifest.project, blend=None)
    project.manifest = dataclasses.replace(project.manifest, project=info)
    return project


def _nothing_in_blender(project: Project) -> Project:
    parts = project.manifest.components
    manual = {
        name: dataclasses.replace(getattr(parts, name), mode="manual")
        for name in ("course_model", "kcl", "skybox")
    }
    components = dataclasses.replace(parts, **manual)
    project.manifest = dataclasses.replace(project.manifest, components=components)
    return project


def _said(export: LastExport, zone: tzinfo | None = None) -> str:
    """``when_text``'s words, or what it raised (asserted on, never a crash)."""
    try:
        return when_text(export, None, zone)
    except Exception as exc:
        return f"raised {exc!r}"


def test_never_exported_says_so() -> None:
    assert when_text(None, None) == "Not exported yet."
    assert summary_text(None) == ""


def test_the_last_export_says_when_in_local_time_and_how_long_it_took() -> None:
    assert _said(_export(), ODD) == "Last export: 2026-12-06 23:34, took 3.2 s."
    local = FINISHED.astimezone().strftime("%Y-%m-%d %H:%M")  # by default this computer's
    assert when_text(_export(), None) == f"Last export: {local}, took 3.2 s."


def test_a_time_out_of_range_is_said_plainly() -> None:
    assert _said(_export(finished=None)) == f"Last export took 3.2 s; {NOT_ON_TIME}."
    late = datetime(9999, 12, 31, 23, 0, tzinfo=UTC)
    east = timezone(timedelta(hours=11))  # pushes it into the year 10000
    assert _said(_export(finished=late), east) == f"Last export took 3.2 s; {NOT_ON_TIME}."


@pytest.mark.parametrize("seconds", [1e20, -1e20, float("nan"), 4e11])
def test_a_file_time_no_date_can_hold_is_no_time(seconds: float) -> None:
    try:
        got: object = export_time(seconds)
    except Exception as exc:  # what it raised is asserted on, never a crash
        got = exc
    assert got is None


def test_a_file_time_is_a_utc_date() -> None:
    assert export_time(FINISHED.timestamp()) == FINISHED


def test_a_problem_reading_the_last_export_is_said_instead() -> None:
    assert when_text(_export(), "The export record is damaged.") == (
        "The export record is damaged."
    )
    assert when_text(None, "Gone.") == "Gone."


def test_the_summary_names_each_part_with_its_objects_and_triangles() -> None:
    made = _export(
        ExportResult("dae", "course.dae", 12, 3456, 1.0),
        ExportResult("kcl", "course.kcl", 1, 1, 0.5),
        ExportResult("dae", "vrcorn_model.dae", 2, 0, 0.5),
        ExportResult("dae", "other.dae", 3, 10, 0.5),
    )
    assert summary_text(made) == (
        "Course model: 12 objects, 3,456 triangles. Collision: 1 object, 1 triangle. "
        "Skybox: 2 objects, 0 triangles. other.dae: 3 objects, 10 triangles."
    )


def test_actions_are_on_for_an_idle_writable_project_with_a_blend(project: Project) -> None:
    assert export_action(project, True) == (
        True,
        "Export every part made in Blender from the saved .blend file into the project now, "
        "without building the track. Changes not yet saved in Blender are not included.",
    )
    assert mapping_action(project, True) == (
        True,
        "Choose which Blender collection is each part of the track.",
    )
    assert open_action(project, True) == (True, "Start Blender with this project's source file.")


def test_without_a_project_nothing_is_on() -> None:
    for action in (export_action, mapping_action, open_action):
        assert action(None, True) == (False, "Open a project first.")


def test_without_a_blend_each_action_says_where_to_choose_one(project: Project) -> None:
    why = "No Blender file chosen yet: choose one in Project details…"
    for action in (export_action, mapping_action, open_action):
        assert action(_without_blend(project), True) == (False, why)


def test_without_a_part_made_in_blender_only_the_export_is_off(project: Project) -> None:
    project = _nothing_in_blender(project)
    assert export_action(project, True) == (
        False,
        "No part is made in Blender: set the course model or the collision to auto mode "
        "(Change mode… on its card) first.",
    )
    assert mapping_action(project, True) == (
        True,
        "Choose which Blender collection is each part of the track.",
    )
    assert open_action(project, True) == (True, "Start Blender with this project's source file.")


def test_while_other_work_runs_the_actions_wait(project: Project) -> None:
    why = "Wait for the running build, check or request to finish."
    for action in (export_action, mapping_action, open_action):
        assert action(project, False) == (False, why)


def test_a_read_only_project_names_why(project: Project) -> None:
    project.close()
    holder = Project.open(project.root)
    viewer = Project.open(project.root)
    try:
        assert viewer.read_only
        why = f"Not available: this project is read-only ({viewer.read_only_reason})."
        for action in (export_action, mapping_action, open_action):
            assert action(viewer, False) == (False, why)
    finally:
        viewer.close()
        holder.close()


def _choosing(project: Project, on: bool = True) -> Project:
    blender = dataclasses.replace(project.manifest.blender, export_on_save=on)
    project.manifest = dataclasses.replace(project.manifest, blender=blender)
    return project


def test_the_export_choice_can_change_where_export_now_could_run(project: Project) -> None:
    assert OPTION_TIP == (
        "Each time you save the .blend file in Blender, export it into the project, 2 seconds "
        "after the last save, without building the track. A save during a build or a check "
        "waits for it to finish. Saved in this project's file."
    )
    assert option_action(project, True) == (True, OPTION_TIP)
    assert option_action(project, False) == (
        False,
        "Wait for the running build, check or request to finish.",
    )
    assert option_action(None, True) == (False, "Open a project first.")
    assert option_action(_nothing_in_blender(project), True)[1].startswith("No part is made")


def test_a_save_exports_only_when_chosen_and_an_export_could_run(project: Project) -> None:
    assert not exports_on_save(None)
    assert not exports_on_save(project)  # not chosen (the default)
    assert exports_on_save(_choosing(project))
    assert not exports_on_save(_nothing_in_blender(_choosing(project)))


def test_a_save_without_a_blend_exports_nothing(project: Project) -> None:
    assert not exports_on_save(_without_blend(_choosing(project)))


def test_a_save_in_a_read_only_project_exports_nothing(project: Project) -> None:
    project.close()
    holder = Project.open(project.root)
    viewer = Project.open(project.root)
    try:
        assert viewer.read_only
        assert not exports_on_save(_choosing(viewer))
    finally:
        viewer.close()
        holder.close()
