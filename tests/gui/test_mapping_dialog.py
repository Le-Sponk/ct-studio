"""P6-T02c2: the Blender collections dialog shows the choices, their counts and notes, and saves.

Blender is a gated fake returning recorded real inspections (``mapping_helpers.py``).
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import pytest
from mapping_helpers import (
    WORKING,
    GatedBlender,
    GatedMapping,
    mapping,
    mapping_project,
    pick,
    plain,
    texts,
)
from PySide6.QtWidgets import QDialog, QDialogButtonBox
from pytestqt.qtbot import QtBot
from waits import settled

from ctstudio.core.bridge.mapping_names import Part
from ctstudio.core.errors import ProjectError
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import BlenderCollections
from ctstudio.core.project.project import Project
from ctstudio.gui.mapping_service import MappingSnapshot
from ctstudio.gui.views.mapping_dialog import WORKER_NAME, MappingDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def test_the_suggestion_is_preselected_with_counts_summary_and_notes(
    qtbot: QtBot, tmp_path: Path
) -> None:
    with mapping(qtbot, tmp_path) as (dialog, _services, _project, work):
        [(cancel, thread)] = work.blender.calls
        assert cancel is not None and thread is not threading.main_thread()
        assert dialog.chosen() == {
            "kcl": "KCL",
            "course": "Course",
            "skybox": "Skybox",
            "minimap": None,
        }
        listed = [
            "Course — 4 meshes, 4 selectable, 0 flagged",
            "KCL — 5 meshes, 5 selectable, 5 flagged",
            "Skybox — 1 mesh, 1 selectable, 0 flagged",
        ]
        assert texts(dialog, "kcl") == listed, "collision and course model need a collection"
        assert texts(dialog, "course") == listed
        assert texts(dialog, "skybox") == ["(none)", *listed]
        assert texts(dialog, "minimap") == ["(none)", *listed]
        assert dialog.combos["minimap"].currentText() == "(none)"
        assert plain(dialog.summary.text()) == (
            "Blender 5.2.2 LTS found 10 meshes (5 with a KCL flag) in 3 collections."
        )
        assert dialog.summary.isVisible()
        assert plain(dialog.notes.text()) == (
            "Note: No collection is chosen for the minimap; it will be made from the collision."
        )
        assert dialog.problem.text() == ""
        assert not dialog.progress.isVisible()
        assert dialog.save_button.isEnabled()
        assert all(combo.isEnabled() for combo in dialog.combos.values())


def test_nested_and_unselectable_collections_are_listed_and_marked(
    qtbot: QtBot, tmp_path: Path
) -> None:
    with mapping(qtbot, tmp_path, GatedBlender(WORKING)) as (dialog, _services, _project, _w):
        assert texts(dialog, "kcl") == [
            "Course — 6 meshes, 5 selectable, 0 flagged",
            "Locked (in Course) — 1 mesh, 0 selectable, 0 flagged (nothing an export can select)",
            "Props (in Course) — 1 mesh, 1 selectable, 0 flagged",
            "KCL — 11 meshes, 8 selectable, 8 flagged",
            "Old (in KCL) — 1 mesh, 0 selectable, 1 flagged (nothing an export can select)",
            "Skybox — 2 meshes, 2 selectable, 0 flagged",
            "Empty — 0 meshes, 0 selectable, 0 flagged (nothing an export can select)",
        ]
        assert plain(dialog.notes.text()).splitlines() == [
            "Warning: 3 meshes in 'KCL' are hidden or cannot be selected and will not be exported.",
            "Warning: 3 meshes in 'KCL' have no KCL flag in their name and will be left out of "
            "the collision: rock, wall_1234, plain.001.",
            "Warning: 1 mesh in 'Course' is hidden or cannot be selected and will not be exported.",
            "Note: No collection is chosen for the minimap; it will be made from the collision.",
        ]


def test_the_notes_follow_every_change_of_choice(qtbot: QtBot, tmp_path: Path) -> None:
    with mapping(qtbot, tmp_path, GatedBlender(WORKING)) as (dialog, _services, _project, _w):
        unflagged = "Warning: 6 meshes in 'Course' have no KCL flag in their name"
        assert unflagged not in dialog.notes.text()
        pick(dialog, "kcl", "Course")
        assert unflagged in plain(dialog.notes.text())
        pick(dialog, "kcl", "KCL")
        assert unflagged not in plain(dialog.notes.text())
        pick(dialog, "skybox", "Props")
        assert (
            "Warning: 'Course' (course model) contains 'Props' (skybox), so the course model "
            "will also include the skybox meshes."
        ) in plain(dialog.notes.text()).splitlines()
        pick(dialog, "minimap", "Empty")
        assert (
            "Warning: 'Empty' holds no meshes, so the minimap would be empty."
            in plain(dialog.notes.text()).splitlines()
        )
        assert "chosen for the minimap" not in dialog.notes.text()


def test_a_saved_mapping_is_preselected_and_a_lost_name_is_shown_missing(
    qtbot: QtBot, tmp_path: Path
) -> None:
    saved: dict[Part, str | None] = {
        "kcl": "KCL",
        "course": "Old course",
        "skybox": None,
        "minimap": "Skybox",
    }
    with mapping(qtbot, tmp_path, saved=saved) as (dialog, _services, project, work):
        assert dialog.chosen() == saved, "the suggestion replaced the saved mapping"
        course = dialog.combos["course"]
        assert course.currentText() == "Old course (not in the .blend)"
        assert course.currentIndex() == course.count() - 1 == 3
        assert texts(dialog, "kcl")[-1] == "Skybox — 1 mesh, 1 selectable, 0 flagged"
        assert dialog.combos["skybox"].currentText() == "(none)"
        assert (
            "Warning: 'Old course', saved for the course model, is not in the .blend any more; "
            "choose another collection."
        ) in plain(dialog.notes.text()).splitlines()
        before = project.manifest_path.read_bytes()
        dialog.save_button.click()
        assert plain(dialog.problem.text()) == (
            "'Old course' is not in the .blend any more.\n"
            "Next: choose another collection for the course model."
        )
        assert work.saves == [] and dialog.isVisible() and not dialog.saved
        assert project.manifest_path.read_bytes() == before


def test_save_writes_exactly_the_choice_and_publishes_only_after_the_join(
    qtbot: QtBot, tmp_path: Path
) -> None:
    with mapping(qtbot, tmp_path) as (dialog, services, project, work):
        before = project.manifest
        pick(dialog, "skybox", None)
        pick(dialog, "minimap", "Skybox")
        seen: list[tuple[list[str], object]] = []

        def finished(_result: int) -> None:
            alive = [thread.name for thread in threading.enumerate()]
            seen.append((alive, project.manifest))

        dialog.finished.connect(finished)
        work.save_gate = threading.Event()
        dialog.save_button.click()
        assert settled(qtbot, lambda: len(work.saves) == 1)
        assert dialog.busy and dialog.progress.isVisible()
        assert plain(dialog.problem.text()) == "Saving the Blender collections…"
        assert not dialog.save_button.isEnabled()
        assert not any(combo.isEnabled() for combo in dialog.combos.values())
        cancel = dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert not cancel.isEnabled()
        dialog.reject()
        assert not dialog.close() and dialog.isVisible(), "closed while saving"
        assert project.manifest is before, "published before the save finished"
        work.save_gate.set()
        assert settled(qtbot, lambda: not dialog.isVisible())
        [(chosen, thread)] = work.saves
        assert chosen == {"kcl": "KCL", "course": "Course", "skybox": None, "minimap": "Skybox"}
        assert thread is not threading.main_thread()
        assert dialog.saved and dialog.result() == QDialog.DialogCode.Accepted.value
        expected = BlenderCollections(
            course="Course", kcl="KCL", skybox="", minimap="Skybox", reviewed=True
        )
        assert project.manifest.blender.collections == expected
        assert manifest_io.load(project.manifest_path) == project.manifest
        [(alive, published)] = seen
        assert WORKER_NAME not in alive, "the dialog finished before its worker had joined"
        assert published is project.manifest
        assert not services.editing


@pytest.mark.parametrize(
    ("fault", "shown"),
    [
        (
            ProjectError("Could not save the Blender collections.", hint="Check permissions."),
            "Could not save the Blender collections.\nNext: Check permissions.",
        ),
        (RuntimeError(), "RuntimeError\nNext: close this window and try again."),
    ],
)
def test_a_failed_save_is_explained_and_the_dialog_stays_open(
    qtbot: QtBot, tmp_path: Path, fault: Exception, shown: str
) -> None:
    with mapping(qtbot, tmp_path) as (dialog, _services, project, work):
        before = project.manifest
        work.save_error = fault
        dialog.save_button.click()
        assert settled(qtbot, lambda: not dialog.busy)
        assert plain(dialog.problem.text()) == f"Could not save the Blender collections. {shown}"
        assert dialog.isVisible() and not dialog.saved
        assert project.manifest is before
        assert dialog.save_button.isEnabled(), "a failed save left Save off"
        assert len(work.saves) == 1


def test_a_lost_project_drops_the_inspection(qtbot: QtBot, tmp_path: Path) -> None:
    blender = GatedBlender()
    blender.gate = threading.Event()
    with mapping(qtbot, tmp_path, blender, wait=False) as (dialog, services, project, _work):
        qtbot.waitUntil(lambda: len(blender.calls) == 1)
        services.project = None  # a stale completion, bypassing the service guard
        blender.gate.set()
        assert settled(qtbot, lambda: not dialog.busy)
        assert plain(dialog.problem.text()) == (
            "Could not read the Blender collections. The project changed.\n"
            "Next: close this window and open it again."
        )
        assert not dialog.save_button.isEnabled()
        assert all(combo.count() == 0 for combo in dialog.combos.values())
        services.project = project


def test_an_inspection_of_another_project_folder_is_refused(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = mapping_project(tmp_path / "other")
    real = GatedMapping.load

    def elsewhere(self: GatedMapping, _project: Project, **kwargs: Any) -> MappingSnapshot:
        return real(self, other, **kwargs)

    monkeypatch.setattr(GatedMapping, "load", elsewhere)
    try:
        with mapping(qtbot, tmp_path / "mine") as (dialog, _services, _project, _work):
            assert plain(dialog.problem.text()).startswith(
                "Could not read the Blender collections. The project changed."
            )
            assert not dialog.save_button.isEnabled()
            assert all(combo.count() == 0 for combo in dialog.combos.values())
    finally:
        other.close()


def test_the_window_is_the_one_the_menu_names(qtbot: QtBot, tmp_path: Path) -> None:
    with mapping(qtbot, tmp_path) as (dialog, _services, _project, _work):
        assert isinstance(dialog, MappingDialog)
        assert dialog.windowTitle() == "Blender collections"
        assert dialog.objectName() == "mappingDialog"
        assert dialog.isModal()
