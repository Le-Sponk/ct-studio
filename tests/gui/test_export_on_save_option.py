"""P6-T05b: the choice "Export when the .blend is saved" on the Blender source card.

Ticking it saves ``[blender] export_on_save`` in the project file on a worker (owning the
project's editing while it saves) and publishes the saved manifest; a refusal or a failure
puts the box back as saved and says why. Off where an export could not run, with the reason.
"""

from __future__ import annotations

import threading
import tomllib
from dataclasses import replace
from pathlib import Path

import pytest
from export_on_save_helpers import board, made_project
from pytestqt.qtbot import QtBot
from waits import settled

from ctstudio.core.errors import CTStudioError, ProjectError
from ctstudio.core.project.project import Project
from ctstudio.gui.export_on_save import WORKER_NAME, ExportOptionService
from ctstudio.gui.project_details import DetailsSnapshot
from ctstudio.gui.source_text import NO_BLEND, OPTION_TIP, WAIT

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def _saved(project: Project) -> object:
    data = tomllib.loads(project.manifest_path.read_text(encoding="utf-8"))
    return data["blender"].get("export_on_save")


class Recording(ExportOptionService):
    def __init__(self, error: BaseException | None = None) -> None:
        self.threads: list[str] = []
        self.error = error

    def save(self, project: Project, on: bool) -> DetailsSnapshot:
        self.threads.append(threading.current_thread().name)
        if self.error is not None:
            raise self.error
        return super().save(project, on)


def test_the_box_names_what_it_does(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, on=False) as made:
        box = made.page.source.option
        assert box.text() == "Export when the .blend is saved"
        assert not box.isChecked() and box.isEnabled()
        assert (box.toolTip(), box.accessibleDescription()) == (OPTION_TIP, OPTION_TIP)
        assert made.page.source.option_note.isHidden()


def test_ticking_it_saves_the_choice_in_the_project_file(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, on=False) as made:
        service = Recording()
        made.page.export_on_save.service = service
        box = made.page.source.option
        box.click()
        assert box.isChecked()
        assert made.services.editing and not box.isEnabled()  # while it saves
        assert settled(qtbot, lambda: not made.services.editing)
        assert service.threads == [WORKER_NAME]
        assert _saved(made.project) is True
        assert made.project.manifest.blender.export_on_save is True
        assert box.isChecked()
        assert settled(qtbot, box.isEnabled)  # after the statuses are checked again
        assert made.page.source.option_note.text() == ""
        box.click()
        assert settled(qtbot, lambda: not made.services.editing)
        assert _saved(made.project) is None and not box.isChecked()  # off: not written
        assert made.project.manifest.blender.export_on_save is False


def test_turning_it_off_drops_a_waiting_save(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.save()
        assert settled(qtbot, lambda: made.page.export_on_save.timer.isActive())
        # the save's status check makes the page busy for a moment, and a click on the then
        # disabled box does nothing (seen 2 in 40 runs): click once it can take the click
        assert settled(qtbot, made.page.source.option.isEnabled)
        made.page.source.option.click()
        assert not made.page.export_on_save.timer.isActive()
        assert settled(qtbot, lambda: not made.services.editing)
        assert made.no_more(qtbot, 0), made.exports()


def test_a_failed_save_puts_the_box_back_and_says_why(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, on=False) as made:
        error = ProjectError(
            "Could not save the export settings.",
            hint="Check the project folder's permissions and free disk space, then try again.",
            details="[Errno 28] No space left on device",
        )
        made.page.export_on_save.service = Recording(error)
        box = made.page.source.option
        box.click()
        assert settled(qtbot, lambda: not made.services.editing)
        assert not box.isChecked()
        note = made.page.source.option_note
        assert note.text() == (  # P6-GATE S2: the refusal's own words, said once
            "Could not save the export settings.\n"
            "Next: Check the project folder's permissions and free disk space, then try again."
        )
        assert not note.isHidden() and note.toolTip() == note.text()
        assert made.project.manifest.blender.export_on_save is False
        assert box.accessibleDescription() == f"{note.text()}\n{OPTION_TIP}"  # read out too
        made.page.export_on_save.service = Recording()
        box.click()  # a later save works: the note goes, from the description too
        assert settled(qtbot, lambda: not made.services.editing)
        assert note.isHidden()
        assert settled(qtbot, lambda: box.accessibleDescription() == OPTION_TIP)


def test_another_editor_keeps_the_choice_as_it_was(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, on=False) as made:
        service = Recording()
        made.page.export_on_save.service = service
        made.services.editing = True  # e.g. Project details opened meanwhile
        try:
            made.page.export_on_save.choose(True)
            assert service.threads == []
            assert not made.page.source.option.isChecked()
            assert made.page.source.option_note.text() == (
                "Another window is editing this project. Close it first."
            )
        finally:
            made.services.editing = False


def test_without_a_blend_the_box_is_off_with_the_reason(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, blend=None) as made:
        box = made.page.source.option
        assert (box.isEnabled(), box.toolTip()) == (False, NO_BLEND)
        assert box.isChecked()  # the saved choice is still shown


def test_during_a_build_the_box_is_off_with_the_reason(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path) as made:
        made.builds.gate = threading.Event()
        made.page.builds.controls.test_button.click()
        assert settled(qtbot, lambda: made.builds.sent == 1)
        box = made.page.source.option
        assert (box.isEnabled(), box.toolTip(), box.accessibleDescription()) == (False, WAIT, WAIT)
        made.page.export_on_save.choose(False)  # stale: the build started after the click
        assert box.isChecked() and _saved(made.project) is True


def test_an_older_project_shows_it_off(qtbot: QtBot, tmp_path: Path) -> None:
    project = made_project(tmp_path / "Old", on=False)
    assert "export_on_save" not in project.manifest_path.read_text(encoding="utf-8")
    project.close()
    reopened = Project.open(project.root)
    with board(qtbot, tmp_path, project=reopened) as made:
        assert not made.page.source.option.isChecked()


def test_showing_a_choice_saved_elsewhere_saves_nothing(qtbot: QtBot, tmp_path: Path) -> None:
    with board(qtbot, tmp_path, on=False) as made:
        asked: list[bool] = []
        made.page.source.export_on_save_requested.connect(asked.append)
        project = made.project
        blender = replace(project.manifest.blender, export_on_save=True)
        project.manifest = replace(project.manifest, blender=blender)
        made.page.sync()
        assert made.page.source.option.isChecked()
        made.page.source.show_choice("")
        assert asked == [] and not made.services.editing


def _refusal(service: ExportOptionService, project: Project) -> tuple[str, str]:
    try:
        service.save(project, True)
    except ProjectError as exc:
        return exc.user_message, exc.hint or ""
    raise AssertionError("the export settings were saved")


def test_refusals_name_the_export_settings(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with board(qtbot, tmp_path, on=False) as made:
        project, service = made.project, ExportOptionService()
        saved = project.manifest
        project.manifest = replace(saved, project=replace(saved.project, name="Changed"))
        assert _refusal(service, project) == (
            "The current project settings changed; its export settings were not saved.",
            "Close and reopen the project before editing its export settings.",
        )
        project.manifest = saved
        viewer = Project.open(project.root)
        try:
            assert _refusal(service, viewer)[0] == (
                "The project is read-only or closed; its export settings were not saved."
            )
        finally:
            viewer.close()

        def full(*_args: object, **_kw: object) -> DetailsSnapshot:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr("ctstudio.gui.export_on_save.persist_snapshot", full)
        assert _refusal(service, project) == (
            "Could not save the export settings.",
            "Check the project folder's permissions and free disk space, then try again.",
        )
        assert _saved(project) is None


def test_after_the_choice_is_saved_statuses_are_checked_again(qtbot: QtBot, tmp_path: Path) -> None:
    """Binding the cards to the saved manifest clears their outside-edit offers; a check shows
    them again, even when no watcher reports the project file (scripted here)."""
    with board(qtbot, tmp_path, on=False) as made:
        before = made.statuses.calls
        made.page.source.option.click()
        assert settled(qtbot, lambda: not made.services.editing and not made.page.busy)
        assert made.statuses.calls == before + 1


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (
            CTStudioError(
                "The project is read-only or closed; its export settings were not saved."
            ),
            "The project is read-only or closed; its export settings were not saved.",
        ),
        (
            RuntimeError("disk on fire"),
            "Could not save the export settings: disk on fire\nNext: Try again.",
        ),
        (
            RuntimeError(),
            "Could not save the export settings: RuntimeError\nNext: Try again.",
        ),
    ],
)
def test_the_failure_note_says_each_part_once(
    qtbot: QtBot, tmp_path: Path, error: Exception, said: str
) -> None:
    """P6-GATE S2: no hint, no "Next:" line; an unexpected error still names the settings."""
    with board(qtbot, tmp_path, on=False) as made:
        made.page.export_on_save.service = Recording(error)
        made.page.source.option.click()
        assert settled(qtbot, lambda: not made.services.editing)
        assert made.page.source.option_note.text() == said
