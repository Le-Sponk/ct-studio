"""P6-GATE M1b: choosing a .blend for a project whose mapping was never reviewed opens the review.

The plan promised that choosing a project's ``.blend`` leads to the collection review
(P6-T02/T02b/T02c2). Both ways a ``.blend`` is chosen in the window do it: the new-project
wizard, and Project details saving another ``.blend``. The review is the existing mapping
dialog, opened as Project → Blender collections… would, once the dashboard is free (its first
status check is still running when a project opens). A reviewed mapping, a project without a
``.blend`` or without a part made in Blender, and a read-only project are left alone; an
unreviewed project still exports with the default names (``core/build/blender_export.py``).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from mapping_helpers import GatedBlender, GatedMapping, mapping_project
from PySide6.QtWidgets import QWidget, QWizard
from pytestqt.qtbot import QtBot
from shiboken6 import isValid
from test_new_project_window import quiet_services
from waits import settled
from wizard_fakes import WAIT, Choices, Creator, edit, fill_first_page, wizard_button

from ctstudio.core.bridge.issues import CHOOSE_COLLECTIONS
from ctstudio.core.bridge.mapping_names import Part
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.project.project import Project
from ctstudio.gui.main_window import MainWindow
from ctstudio.gui.mapping_prompt import MappingPrompt, needs_review
from ctstudio.gui.services import AppServices
from ctstudio.gui.status_service import StatusService
from ctstudio.gui.views.mapping_dialog import MappingDialog
from ctstudio.gui.views.new_project import NewProjectWizard
from ctstudio.gui.views.project_details import ProjectDetailsDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
QUIET_MS = 300  # long enough for a review that would open to have opened


class Window:
    """A main window whose mapping review and new-project wizard are test stand-ins."""

    def __init__(self, qtbot: QtBot, folder: Path, services: AppServices | None = None) -> None:
        self.reviews: list[MappingDialog] = []
        self.creator, self.choices = Creator(), Choices()
        self.window = MainWindow(
            services if services is not None else quiet_services(),
            new_project=self._wizard,
            edit_project=self._details,
            edit_mapping=self._review,
        )
        self.folder = folder
        qtbot.addWidget(self.window)
        self.window.show()
        qtbot.waitUntil(lambda: not self.window.welcome.busy)

    def _wizard(self, parent: MainWindow) -> NewProjectWizard:
        return NewProjectWizard(
            default_location=self.folder,
            create=self.creator,
            choose_folder=self.choices.choose_folder,
            choose_blend=self.choices.choose_blend,
            parent=parent,
        )

    def _details(self, services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        return ProjectDetailsDialog(services, choose=self.choices.choose_blend, parent=parent)

    def _review(self, services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
        work = GatedMapping(GatedBlender(), self.folder)
        self.reviews.append(MappingDialog(services, service=work, parent=parent))
        return self.reviews[-1]

    def open(self, qtbot: QtBot, project: Project) -> None:
        self.window._opened(project)  # pyright: ignore[reportPrivateUsage] - welcome's signal
        qtbot.waitUntil(lambda: not self.window.dashboard.busy)

    def close(self) -> None:
        for review in self.reviews:
            if isValid(review):  # a closed review deletes itself
                review.reject()
        self.window.close()
        self.creator.close_all()


def _created(qtbot: QtBot, made: Window, blend: Path | None) -> None:
    """File → New project… with ``blend`` (None: no .blend), then Finish."""
    made.window.new_project_action.trigger()
    [wizard] = [w for w in made.window.findChildren(NewProjectWizard) if w.isVisible()]
    fill_first_page(wizard, "Piste é", made.folder)
    wizard.next()
    if blend is not None:
        edit(wizard, "blendEdit").setText(str(blend))
    for _ in range(2):
        wizard.next()
    with qtbot.waitSignal(wizard.accepted, timeout=WAIT):
        wizard_button(wizard, QWizard.WizardButton.FinishButton).click()


def _quiet(qtbot: QtBot, made: Window) -> list[MappingDialog]:
    qtbot.waitUntil(lambda: not made.window.dashboard.busy)
    qtbot.wait(QUIET_MS)
    return made.reviews


def test_a_new_project_with_a_blend_opens_the_review(qtbot: QtBot, tmp_path: Path) -> None:
    blend = tmp_path / "piste ü.blend"
    blend.write_bytes(b"BLENDER stand-in")
    made = Window(qtbot, tmp_path)
    try:
        _created(qtbot, made, blend)
        assert settled(qtbot, lambda: len(made.reviews) == 1), "no review was opened"
        review = made.reviews[0]
        assert review.isVisible() and review.parent() is made.window
        assert review.project is made.window.services.project
        assert made.window.services.editing  # opened as Project → Blender collections…
        assert settled(qtbot, lambda: not review.busy)
        review.reject()  # the user closes it without saving
        assert settled(qtbot, lambda: not made.window.services.editing)
        assert _quiet(qtbot, made) == [review], "asked again after the user closed it"
    finally:
        made.close()


def test_a_new_project_without_a_blend_opens_nothing(qtbot: QtBot, tmp_path: Path) -> None:
    made = Window(qtbot, tmp_path)
    try:
        _created(qtbot, made, None)
        assert made.window.services.project is not None
        assert _quiet(qtbot, made) == []
    finally:
        made.close()


def _save_details(qtbot: QtBot, made: Window, blend: Path | None) -> None:
    made.window.dashboard.edit_button.click()  # Project details…
    [details] = [
        d
        for d in made.window.findChildren(ProjectDetailsDialog)
        if d.isVisible() and not isinstance(d, MappingDialog)
    ]
    assert settled(qtbot, lambda: not details.busy)
    if blend is not None:
        details.source.setText(str(blend))
    details.save_button.click()
    assert settled(qtbot, lambda: not made.window.services.editing), "details did not save"
    assert details.saved


@pytest.mark.parametrize("reviewed", [False, True])
def test_choosing_another_blend_in_project_details(
    qtbot: QtBot, tmp_path: Path, reviewed: bool
) -> None:
    saved: dict[Part, str | None] = {
        "course": "Course",
        "kcl": "KCL",
        "skybox": "Skybox",
        "minimap": None,
    }
    project = mapping_project(tmp_path, blend=False, saved=saved if reviewed else None)
    other = project.root / "night é.blend"
    other.write_bytes(b"BLENDER stand-in")
    made = Window(qtbot, tmp_path)
    try:
        made.open(qtbot, project)
        _save_details(qtbot, made, other)
        assert project.manifest.project.blend == "night é.blend"
        if reviewed:
            assert _quiet(qtbot, made) == [], "a reviewed mapping was asked again"
        else:
            assert settled(qtbot, lambda: len(made.reviews) == 1), "no review was opened"
            assert made.reviews[0].isVisible()
    finally:
        made.close()
        project.close()


def test_saving_details_with_the_same_blend_opens_nothing(qtbot: QtBot, tmp_path: Path) -> None:
    project = mapping_project(tmp_path)  # unreviewed, with a .blend
    made = Window(qtbot, tmp_path)
    try:
        made.open(qtbot, project)
        assert made.reviews == [], "opening a project is not choosing its .blend"
        _save_details(qtbot, made, None)
        assert _quiet(qtbot, made) == []
    finally:
        made.close()
        project.close()


def _gated_services() -> tuple[AppServices, threading.Event]:
    gate = threading.Event()
    gate.set()

    def evaluate(_project: object, _tools: object) -> dict[str, object]:
        assert gate.wait(20)
        return {}

    services = quiet_services()
    services.status = StatusService(evaluate=evaluate, find_tools=lambda **_kw: ())  # type: ignore[arg-type]
    return services, gate


def test_the_review_waits_for_the_status_check(qtbot: QtBot, tmp_path: Path) -> None:
    blend = tmp_path / "piste.blend"
    blend.write_bytes(b"BLENDER stand-in")
    services, gate = _gated_services()
    made = Window(qtbot, tmp_path, services)
    try:
        gate.clear()  # the new project's first status check is held
        _created(qtbot, made, blend)
        assert settled(qtbot, lambda: made.window.dashboard.busy)
        qtbot.wait(QUIET_MS)
        assert made.reviews == [] and made.window.mapping_prompt.pending
        gate.set()
        assert settled(qtbot, lambda: len(made.reviews) == 1), "the review never opened"
        assert not made.window.mapping_prompt.pending
    finally:
        gate.set()
        made.close()


def test_another_project_drops_the_review(qtbot: QtBot, tmp_path: Path) -> None:
    blend = tmp_path / "piste.blend"
    blend.write_bytes(b"BLENDER stand-in")
    services, gate = _gated_services()
    made = Window(qtbot, tmp_path, services)
    other = mapping_project(tmp_path / "other")
    try:
        gate.clear()
        _created(qtbot, made, blend)
        assert settled(qtbot, lambda: made.window.mapping_prompt.pending)
        gate.set()
        made.window._opened(other)  # pyright: ignore[reportPrivateUsage]
        assert _quiet(qtbot, made) == [], "a review for the project before was opened"
        assert not made.window.mapping_prompt.pending
    finally:
        gate.set()
        made.close()
        other.close()


def _manual(manifest: Manifest) -> Manifest:
    parts = manifest.components
    for part in ("course_model", "kcl", "skybox"):
        parts = replace(parts, **{part: replace(getattr(parts, part), mode="manual")})
    return replace(manifest, components=parts)


def _reviewed(manifest: Manifest) -> Manifest:
    names = replace(manifest.blender.collections, reviewed=True)
    return replace(manifest, blender=replace(manifest.blender, collections=names))


def _no_blend(manifest: Manifest) -> Manifest:
    return replace(manifest, project=replace(manifest.project, blend=None))


@pytest.mark.parametrize("change", [_reviewed, _no_blend, _manual])
def test_only_an_unreviewed_project_making_a_part_in_blender_is_asked(
    tmp_path: Path, change: Callable[[Manifest], Manifest]
) -> None:
    project = mapping_project(tmp_path)
    try:
        assert needs_review(project)
        assert not needs_review(None)
        project.manifest = change(project.manifest)
        assert not needs_review(project)
    finally:
        project.close()


def test_a_read_only_project_is_not_asked(tmp_path: Path) -> None:
    project = mapping_project(tmp_path)
    try:
        viewer = Project.open(project.root)
        try:
            assert viewer.read_only and not needs_review(viewer)
        finally:
            viewer.close()
    finally:
        project.close()


def test_the_issue_names_the_window_texts(qtbot: QtBot, tmp_path: Path) -> None:
    """BLENDER_COLLECTION_MISSING's next step (core) names the menu and the card's button."""
    made = Window(qtbot, tmp_path)
    try:
        menu = next(a.text() for a in made.window.menuBar().actions() if a.text() == "&Project")
        action = made.window.mapping_action.text()
        card = made.window.dashboard.source
        place = (
            f"{menu.replace('&', '')} → {action.replace('&', '')} "
            f"({card.mapping_button.text()} on the {card.accessibleName()} card)"
        )
        assert CHOOSE_COLLECTIONS == place
    finally:
        made.close()


@pytest.mark.parametrize("later", ["another project", "another .blend"])
def test_a_wish_for_one_project_and_blend_is_never_used_for_another(
    qtbot: QtBot, tmp_path: Path, later: str
) -> None:
    """The window closes a project before showing another; the prompt checks it anyway."""
    services = quiet_services()
    first, second = mapping_project(tmp_path / "a"), mapping_project(tmp_path / "b")
    allowed, opened = [False], list[str]()
    prompt = MappingPrompt(services, lambda: allowed[0], lambda: opened.append("review"))
    try:
        services.project = first
        prompt.chosen(first)
        assert prompt.pending and opened == []  # not allowed yet
        if later == "another project":
            services.project = second
        else:
            first.manifest = replace(
                first.manifest, project=replace(first.manifest.project, blend="other.blend")
            )
        allowed[0] = True
        prompt.sync()
        assert (opened, prompt.pending) == ([], False)
    finally:
        services.project = None
        first.close()
        second.close()


@pytest.mark.parametrize("change", [_reviewed, _manual])
def test_a_wish_made_moot_meanwhile_is_dropped(
    qtbot: QtBot, tmp_path: Path, change: Callable[[Manifest], Manifest]
) -> None:
    """Saved names or parts made by hand while it waits: no review, now or later."""
    services, project = quiet_services(), mapping_project(tmp_path)
    allowed, opened = [False], list[str]()
    prompt = MappingPrompt(services, lambda: allowed[0], lambda: opened.append("review"))
    try:
        services.project = project
        prompt.chosen(project)
        project.manifest = change(project.manifest)
        prompt.sync()  # still not allowed: the wish is dropped all the same
        assert (opened, prompt.pending) == ([], False)
        allowed[0] = True
        prompt.sync()
        assert opened == []
    finally:
        services.project = None
        project.close()


def test_a_cancelled_editor_chooses_no_blend(qtbot: QtBot, tmp_path: Path) -> None:
    """Only a saved editor chose its ``.blend``, even when the project names another by then."""
    services, project = quiet_services(), mapping_project(tmp_path)
    opened = list[str]()
    prompt = MappingPrompt(services, lambda: True, lambda: opened.append("review"))
    try:
        services.project = project
        prompt.editing()
        info = replace(project.manifest.project, blend="other.blend")
        project.manifest = replace(project.manifest, project=info)
        prompt.edited(False)
        assert (opened, prompt.pending) == ([], False)
        prompt.edited(True)  # the same change, saved in that editor, is a choice
        assert opened == ["review"]
    finally:
        services.project = None
        project.close()
