"""P7-T08: Open in… for the course model says what happens after an edit, and its card's
outside-edit banner offers Keep material edits… (Project → Course materials…)."""

# pyright: reportPrivateUsage=false
# (the window test opens a project the way the Materials window's own window test does)

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from editor_owner_helpers import BUILTIN
from editor_request_helpers import dashboard_for, owned_editors, settled
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot
from reconcile_helpers import owned
from test_materials_dialog import materials_project
from test_materials_dialog_window import Recorded
from test_new_project_window import quiet_services

from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.components.status import ComponentStatus, State
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.project.project import Project
from ctstudio.gui.editor_launch import EditorOption, PreparedEditors
from ctstudio.gui.launch_text import ABMATT_EDIT_NOTE, EDIT_NOTE, edit_note
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.component_card import ComponentCard
from ctstudio.gui.views.dashboard import Dashboard
from ctstudio.gui.views.editor_choices import EditorChoices
from ctstudio.gui.views.materials_dialog import MaterialsDialog
from ctstudio.gui.views.outside_edit_banner import KEEP_TIP
from ctstudio.gui.views.project_details import ProjectDetailsDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
EDITED = ComponentStatus(State.EDITED_EXTERNALLY)
NOTE = (
    "After you open it, edit and save it in BrawlCrate or RiiStudio. CT Studio will notice the "
    "change, and the Course model card then asks what to keep: the whole file (Lock as manual) "
    "or only the material edits (Keep material edits…)."
)


def backend(manifest: Manifest, name: str) -> Manifest:
    course = replace(manifest.components.course_model, backend=name)
    return replace(manifest, components=replace(manifest.components, course_model=course))


def card_for(qtbot: QtBot, part: str, project: Project) -> ComponentCard:
    card = ComponentCard(COMPONENT_BY_ID[part])
    qtbot.addWidget(card)
    card.bind(project)
    card.set_actions_enabled(True)
    return card


def test_only_the_course_model_banner_offers_keep_material_edits(
    qtbot: QtBot, tmp_path: Path
) -> None:
    with Project.create(tmp_path / "Pistë 日本", "T") as project:
        course, kcl = card_for(qtbot, "course_model", project), card_for(qtbot, "kcl", project)
        asked = QSignalSpy(course.reconcile_requested)
        assert course.outside.keep_button.isHidden(), "offered before an outside edit"
        for card in (course, kcl):
            card.show_status(EDITED)
        keep = course.outside.keep_button
        assert not keep.isHidden() and keep.isEnabled() and keep.text() == "Keep material edits…"
        assert keep.toolTip() == KEEP_TIP and "Course materials…" in KEEP_TIP
        assert kcl.outside.keep_button.isHidden(), "Collision has no materials to keep"
        keep.click()
        assert [asked.at(n) for n in range(asked.count())] == [["course_model", "keep"]]
        course.show_status(ComponentStatus(State.READY, present=True))
        assert course.outside.keep_button.isHidden()


def test_keep_material_edits_is_off_in_a_read_only_project(qtbot: QtBot, tmp_path: Path) -> None:
    with Project.create(tmp_path / "Pistë 日本", "T") as project:
        project.read_only_reason = "Opened elsewhere"
        card = card_for(qtbot, "course_model", project)
        asked = QSignalSpy(card.reconcile_requested)
        card.show_status(EDITED)
        assert not card.outside.keep_button.isHidden()
        assert not card.outside.keep_button.isEnabled()
        card.outside._request("keep")
        assert asked.count() == 0


def test_keep_material_edits_asks_for_the_materials_window_and_starts_no_work(
    qtbot: QtBot, tmp_path: Path
) -> None:
    with owned(tmp_path) as (services, project, work):
        page = Dashboard(services)
        qtbot.addWidget(page)
        page.set_project(project)
        assert settled(qtbot, lambda: not page.busy and not services.status.busy)
        asked = QSignalSpy(page.materials_requested)
        card = page.cards["course_model"]
        card.show_status(EDITED)
        card.outside.keep_button.click()
        assert asked.count() == 1
        assert not services.launch.busy and work.calls == [], "keeping is the window's work"
        assert not page.outside_edits.pending and card.outside.activity.text() == ""
        page.outside_edits.request("course_model", "unknown")
        page.cards["kcl"].outside.keep_button.click()  # hidden there: does nothing
        assert asked.count() == 1


def test_keep_material_edits_needs_an_edited_card(qtbot: QtBot, tmp_path: Path) -> None:
    with owned(tmp_path) as (services, project, _work):
        page = Dashboard(services)
        qtbot.addWidget(page)
        page.set_project(project)
        assert settled(qtbot, lambda: not page.busy and not services.status.busy)
        asked = QSignalSpy(page.materials_requested)
        page.outside_edits.request("course_model", "keep")  # not edited: refused
        assert asked.count() == 0


def test_the_request_opens_the_materials_window(qtbot: QtBot, tmp_path: Path) -> None:
    made: list[MaterialsDialog] = []

    def make(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        made.append(MaterialsDialog(services, service=Recorded(), parent=parent))
        return made[-1]

    window = MainWindow(quiet_services(), edit_materials=make)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window.welcome.busy)
    window._opened(materials_project(tmp_path))
    qtbot.waitUntil(lambda: not window.dashboard.busy)
    try:
        window.dashboard.materials_requested.emit()
        assert len(made) == 1 and made[0].isVisible() and made[0].parent() is window
        assert settled(qtbot, lambda: not made[0].busy)
        window.dashboard.materials_requested.emit()  # one project window at a time
        assert len(made) == 1
        made[0].reject()
    finally:
        window.close()


def test_the_course_model_note_is_the_app_s_own(tmp_path: Path) -> None:
    with Project.create(tmp_path / "Pistë", "T") as project:
        manifest = project.manifest
        root = project.root
        assert EDIT_NOTE == NOTE and edit_note("course_model", manifest, root) == NOTE
        abmatt = backend(manifest, "abmatt")
        assert edit_note("kcl", manifest, root) == "" and edit_note("kcl", abmatt, root) == ""
        assert edit_note("course_model", abmatt, root) == ABMATT_EDIT_NOTE
        assert edit_note("course_model", backend(manifest, "rszst"), root) == NOTE
        marker = root / ".ctstudio" / "built" / "course_model.backend"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("abmatt", encoding="utf-8")  # "default", but built with ABMatt
        assert edit_note("course_model", manifest, root) == ABMATT_EDIT_NOTE
        assert edit_note("kcl", manifest, root) == ""
    assert "Keep material edits" not in ABMATT_EDIT_NOTE and "Discard" in ABMATT_EDIT_NOTE


def test_an_abmatt_project_offers_no_keep_material_edits(qtbot: QtBot, tmp_path: Path) -> None:
    with owned(tmp_path) as (services, project, _work):
        project.manifest = backend(project.manifest, "abmatt")
        page = Dashboard(services)
        qtbot.addWidget(page)
        page.set_project(project)
        assert settled(qtbot, lambda: not page.busy and not services.status.busy)
        asked = QSignalSpy(page.materials_requested)
        card = page.cards["course_model"]
        card.show_status(EDITED)
        banner = card.outside
        assert not banner.lock_button.isHidden() and banner.keep_button.isHidden()
        assert not banner.keep_button.isEnabled()
        banner.keep_button.click()
        assert asked.count() == 0
        project.manifest = backend(project.manifest, "default")
        page.set_project(project, changed=True)
        assert settled(qtbot, lambda: not page.busy and not services.status.busy)
        card.show_status(EDITED)
        assert not banner.keep_button.isHidden() and banner.keep_button.isEnabled()


def options(state: str) -> PreparedEditors:
    crate = EditorOption(BUILTIN, "BrawlCrate", state, "Why.", "Next.")  # pyright: ignore
    return PreparedEditors(Path("course_model.brres"), ".brres", (crate,))


@pytest.mark.parametrize(("state", "said"), [("available", True), ("missing", False)])
def test_the_note_needs_an_editor_that_can_open_it(qtbot: QtBot, state: str, said: bool) -> None:
    dialog = EditorChoices(options(state), can_open=True, note=NOTE)
    qtbot.addWidget(dialog)
    assert (NOTE in dialog.notes.text()) is said


def test_the_choice_dialog_says_what_happens_after_an_edit(qtbot: QtBot, tmp_path: Path) -> None:
    with owned_editors(tmp_path) as (services, project, _document, work, _other):
        work.gate.set()
        page = dashboard_for(qtbot, services, project)
        card = page.cards["course_model"]
        card.show_status(ComponentStatus(State.READY, present=True))
        assert card.can_open(), "fixture: the course model card cannot open its file"
        card.open_action.trigger()
        assert settled(qtbot, lambda: page.editors.dialog is not None)
        dialog = page.editors.dialog
        assert isinstance(dialog, EditorChoices)
        assert dialog.windowTitle().startswith("Open Course model (")
        assert dialog.notes.text().endswith(f"\n{NOTE}")
        dialog.reject()
        page.editors.open(BUILTIN)
        assert settled(qtbot, lambda: not services.launch.busy and len(work.calls) == 2)
        text = page.launch_notice.text()
        assert "was started (process" in text and text.endswith(f"\n{NOTE}")
        project.manifest = backend(project.manifest, "abmatt")  # rebinds: choices retire
        page.set_project(project, changed=True)
        assert settled(qtbot, lambda: not page.busy)
        card.show_status(ComponentStatus(State.READY, present=True))
        card.open_action.trigger()
        assert settled(qtbot, lambda: page.editors.dialog is not None)
        dialog = page.editors.dialog
        assert isinstance(dialog, EditorChoices)
        assert dialog.notes.text().endswith(f"\n{ABMATT_EDIT_NOTE}")
        dialog.reject()
        page.editors.open(BUILTIN)
        assert settled(qtbot, lambda: not services.launch.busy and len(work.calls) == 4)
        text = page.launch_notice.text()
        assert text.endswith(f"\n{ABMATT_EDIT_NOTE}")


def test_other_parts_and_failed_opens_say_nothing_more(qtbot: QtBot, tmp_path: Path) -> None:
    with owned_editors(tmp_path) as (services, project, document, work, _other):
        work.gate.set()
        page = dashboard_for(qtbot, services, project)
        card = page.cards["kcl"]
        card.show_status(ComponentStatus(State.READY, present=True))
        card.open_action.trigger()
        assert settled(qtbot, lambda: page.editors.dialog is not None)
        dialog = page.editors.dialog
        assert isinstance(dialog, EditorChoices)
        assert NOTE not in dialog.notes.text()
        dialog.reject()
        page.editors.prepare(document, part="Course model", note=NOTE)
        assert settled(qtbot, lambda: page.editors.choices is not None)
        assert NOTE not in page.launch_notice.text(), "said before anything was started"
        work.error = RuntimeError("Fixture: the editor did not start.")
        page.editors.open(BUILTIN)
        assert settled(qtbot, lambda: not services.launch.busy and len(work.calls) == 3)
        assert page.launch_notice.text().startswith("Could not open")
        assert NOTE not in page.launch_notice.text()


def test_a_model_last_built_by_abmatt_offers_no_keep_material_edits(
    qtbot: QtBot, tmp_path: Path
) -> None:
    """P7-GATE review: backend "default", but the last build used ABMatt."""
    with owned(tmp_path) as (services, project, _work):
        marker = project.root / ".ctstudio" / "built" / "course_model.backend"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("abmatt", encoding="utf-8")
        page = Dashboard(services)
        qtbot.addWidget(page)
        page.set_project(project)
        assert settled(qtbot, lambda: not page.busy and not services.status.busy)
        card = page.cards["course_model"]
        card.show_status(EDITED)
        assert card.outside.keep_button.isHidden() and not card.outside.lock_button.isHidden()
        marker.write_text("rszst", encoding="utf-8")
        page.set_project(project, changed=True)
        assert settled(qtbot, lambda: not page.busy and not services.status.busy)
        card.show_status(EDITED)
        assert not card.outside.keep_button.isHidden()


def test_the_choice_dialog_names_abmatt_after_a_build_that_used_it(
    qtbot: QtBot, tmp_path: Path
) -> None:
    """P7-GATE verification 2: backend "default", but the last build used ABMatt; the
    dashboard passes the project folder, where that is recorded."""
    with owned_editors(tmp_path) as (services, project, _document, work, _other):
        work.gate.set()
        assert project.manifest.components.course_model.backend == "default"
        marker = project.root / ".ctstudio" / "built" / "course_model.backend"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("abmatt", encoding="utf-8")
        page = dashboard_for(qtbot, services, project)
        card = page.cards["course_model"]
        card.show_status(ComponentStatus(State.READY, present=True))
        card.open_action.trigger()
        assert settled(qtbot, lambda: page.editors.dialog is not None)
        dialog = page.editors.dialog
        assert isinstance(dialog, EditorChoices)
        assert dialog.notes.text().endswith(f"\n{ABMATT_EDIT_NOTE}")
        dialog.reject()
