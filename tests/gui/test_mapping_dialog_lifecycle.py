"""P6-T02c2: the Blender collections dialog's inspection: failures, Cancel, blocked saves."""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

import pytest
from mapping_helpers import FIXTURE, GatedBlender, GatedMapping, mapping, pick, plain, texts
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox
from pytestqt.qtbot import QtBot
from test_new_project_window import quiet_services
from waits import settled

from ctstudio.core.bridge.inspection import CollectionInfo, InspectedScene
from ctstudio.core.bridge.run import BridgeRunError
from ctstudio.core.errors import ToolNotFound
from ctstudio.core.project import settings
from ctstudio.core.project.project import Project
from ctstudio.core.project.settings import COLLECTION_SYNONYMS, UserSettings
from ctstudio.gui.views.mapping_dialog import ASKING, STOPPING, WORKER_NAME, MappingDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
READ = "Could not read the Blender collections. "


def _cancel_button(dialog: MappingDialog) -> bool:
    return dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel).isEnabled()


@pytest.mark.parametrize(
    ("case", "shown"),
    [
        ("no source", "This project has no Blender source.\nNext: Choose the .blend file in"),
        ("blender failed", "Blender stopped early.\nNext: Read blender.log in .ctstudio/inspect."),
        ("no blender", "Blender was not found.\nNext: Set its path in Settings → Tools."),
        ("settings", "CT Studio's settings file "),
    ],
)
def test_a_failed_inspection_is_explained_with_its_next_step(
    qtbot: QtBot, tmp_path: Path, case: str, shown: str
) -> None:
    blender = GatedBlender()
    if case == "blender failed":
        blender.result = BridgeRunError(
            "Blender stopped early.", hint="Read blender.log in .ctstudio/inspect.", exit_code=1
        )
    elif case == "no blender":
        blender.result = ToolNotFound("Blender", "Set its path in Settings → Tools.")
    settings_file = tmp_path / "settings é" / "settings.json"
    if case == "settings":
        settings_file.parent.mkdir(parents=True)
        settings_file.write_text("{not json", encoding="utf-8")
    with mapping(qtbot, tmp_path, blender, blend=case != "no source") as (dialog, *_rest, work):
        assert work.settings_path == settings_file
        problem = plain(dialog.problem.text())
        assert problem.startswith(READ + shown.split("\n")[0]), problem
        assert shown in problem
        if case == "settings":
            assert f"{settings_file} cannot be used: it is not valid JSON." in problem
            assert problem.endswith(
                "\nNext: Fix or delete that file; CT Studio will not overwrite it."
            )
        assert not dialog.save_button.isEnabled() and _cancel_button(dialog)
        assert not dialog.progress.isVisible()
        assert all(combo.count() == 0 for combo in dialog.combos.values())
        assert dialog.notes.text() == "" and dialog.summary.text() == ""
        assert not dialog.summary.isVisible(), "an empty summary line takes room"
        dialog.accept()
        assert work.saves == [] and dialog.isVisible()


@pytest.mark.parametrize("how", ["cancel button", "close", "escape"])
def test_closing_while_inspecting_stops_blender_and_closes_after_the_join(
    qtbot: QtBot, tmp_path: Path, how: str
) -> None:
    blender = GatedBlender()
    blender.gate, blender.release = threading.Event(), threading.Event()
    with mapping(qtbot, tmp_path, blender, wait=False) as (dialog, services, project, work):
        before = project.manifest_path.read_bytes()
        qtbot.waitUntil(lambda: len(blender.calls) == 1)
        assert dialog.busy and dialog.progress.isVisible()
        assert dialog.problem.text() == ASKING
        assert not dialog.save_button.isEnabled() and _cancel_button(dialog)
        seen: list[list[str]] = []

        def closed(_result: int) -> None:
            seen.append([t.name for t in threading.enumerate()])

        dialog.finished.connect(closed)
        if how == "cancel button":
            dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel).click()
        elif how == "close":
            dialog.close()
        else:
            QTest.keyClick(dialog, Qt.Key.Key_Escape)
        assert blender.saw_cancel.wait(10), "Blender was not asked to stop"
        [(token, _thread)] = blender.calls
        assert token is not None and token.cancelled
        assert dialog.isVisible() and dialog.busy, "closed before the worker had joined"
        assert dialog.problem.text() == STOPPING and not _cancel_button(dialog)
        assert services.editing
        dialog.reject()  # a second request changes nothing
        assert dialog.isVisible()
        blender.release.set()
        assert settled(qtbot, lambda: not dialog.isVisible())
        assert seen and WORKER_NAME not in seen[0], "the window closed with its worker running"
        assert dialog.result() == QDialog.DialogCode.Rejected.value and not dialog.saved
        assert not services.editing and work.saves == []
        assert project.manifest_path.read_bytes() == before


def test_a_running_build_turns_save_off_until_it_ends(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with mapping(qtbot, tmp_path) as (dialog, services, _project, work):
        assert dialog.save_button.isEnabled()
        with monkeypatch.context() as patcher:
            patcher.setattr(type(services.build), "running", property(lambda _self: True))
            services.build.running_changed.emit(True)
            assert not dialog.save_button.isEnabled()
            assert not any(combo.isEnabled() for combo in dialog.combos.values())
            dialog.accept()
            assert work.saves == []
        services.build.running_changed.emit(False)
        assert dialog.save_button.isEnabled()
        assert all(combo.isEnabled() for combo in dialog.combos.values())


def test_a_read_only_project_is_neither_inspected_nor_saved(qtbot: QtBot, tmp_path: Path) -> None:
    services = quiet_services()
    project = Project.create(tmp_path / "Held é", "Held é")
    held = Project.open(project.root)
    assert held.read_only
    services.adopt(held)
    work = GatedMapping(GatedBlender(), tmp_path)
    dialog = MappingDialog(services, service=work)
    qtbot.addWidget(dialog)
    dialog.open()
    try:
        assert not dialog.busy and not dialog.save_button.isEnabled()
        assert "cannot be edited now" in dialog.problem.text()
        dialog.accept()
        assert work.blender.calls == [] and work.saves == []
        assert not services.editing
    finally:
        dialog.reject()
        assert services.shutdown(10)
        project.close()
        held.close()


def test_without_collections_save_explains_what_to_do_in_blender(
    qtbot: QtBot, tmp_path: Path
) -> None:
    bare = replace(FIXTURE, scene=InspectedScene(2, 0, ()))
    with mapping(qtbot, tmp_path, GatedBlender(bare)) as (dialog, _services, _project, work):
        assert texts(dialog, "kcl") == [] and texts(dialog, "skybox") == ["(none)"]
        dialog.save_button.click()
        assert plain(dialog.problem.text()) == (
            "The .blend has no collections, so nothing can be chosen for the collision.\n"
            "Next: put the meshes in collections in Blender, save the .blend, then open this "
            "window again."
        )
        assert work.saves == [] and dialog.isVisible()


def test_the_notes_use_the_users_own_collection_names(qtbot: QtBot, tmp_path: Path) -> None:
    own = UserSettings(other={COLLECTION_SYNONYMS: {"kcl": ["Kollision"]}})
    settings.save(own, tmp_path / "settings é" / settings.FILE_NAME)  # GatedMapping's file
    course = CollectionInfo("Course", None, 2, 2, 0, ("road", "grass"))
    only = replace(FIXTURE, scene=InspectedScene(2, 0, (course,)))
    with mapping(qtbot, tmp_path, GatedBlender(only)) as (dialog, _services, _project, _work):
        assert plain(dialog.notes.text()).startswith(
            "Warning: No collision collection: none is named like 'Kollision', 'kcl'"
        )


def test_a_part_without_a_suggestion_starts_unchosen_and_must_be_chosen(
    qtbot: QtBot, tmp_path: Path
) -> None:
    course = CollectionInfo("Course", None, 2, 2, 0, ("road", "grass"))
    only = replace(FIXTURE, scene=InspectedScene(2, 0, (course,)))
    with mapping(qtbot, tmp_path, GatedBlender(only)) as (dialog, _services, project, work):
        assert dialog.combos["kcl"].currentIndex() == -1
        assert dialog.chosen()["kcl"] is None and dialog.chosen()["course"] == "Course"
        assert plain(dialog.notes.text()).startswith(
            "Warning: No collision collection: none is named like"
        )
        assert dialog.combos["kcl"].placeholderText() == "Choose a collection"
        assert dialog.combos["skybox"].placeholderText() == ""
        dialog.save_button.click()
        assert (
            plain(dialog.problem.text()) == "Choose a collection for the collision before saving."
        )
        assert work.saves == []
        pick(dialog, "kcl", "Course")
        assert dialog.problem.text() == ""  # the changed choice answers it
        dialog.save_button.click()
        assert settled(qtbot, lambda: not dialog.isVisible())
        assert dialog.saved and project.manifest.blender.collections.kcl == "Course"
