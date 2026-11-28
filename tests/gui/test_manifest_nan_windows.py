"""TD-014 in the windows: a NaN kept from ctstudio.toml no longer blocks saving settings."""

from __future__ import annotations

from pathlib import Path

import pytest
from editor_owner_helpers import outcome
from editor_request_helpers import settled
from pytestqt.qtbot import QtBot
from test_new_project_window import quiet_services

from ctstudio.core.errors import ProjectError
from ctstudio.core.project.project import Project
from ctstudio.core.project.slots import SLOTS
from ctstudio.gui.project_details import ProjectDetailsService
from ctstudio.gui.views.build_page import BuildPage

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]

NAN_KEYS = "odd_top = nan\n"
NAN_TABLE = "\n[future_nan]\nvalues = [1.0, nan, -nan]\ninner = { x = nan }\n"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    with Project.create(tmp_path / "NaN project é", "NaN project é") as project:
        raw = project.manifest_path.read_text(encoding="utf-8")
        path = project.manifest_path
    path.write_text(NAN_KEYS + raw + NAN_TABLE, encoding="utf-8")
    return path.parent


def test_details_of_a_project_with_nan_can_be_saved(root: Path) -> None:
    with Project.open(root) as project:
        service = ProjectDetailsService()
        snapshot = service.load(project)
        before = project.manifest_path.read_bytes()
        refused: ProjectError | None = None
        try:
            saved = service.save(project, snapshot, snapshot.manifest.project.slot, None)
        except ProjectError as exc:  # the old guard: "The current project settings changed"
            refused, saved = exc, None
        assert refused is None, f"an unchanged project was refused: {refused}"
        assert saved is not None and saved.backup is None, "an unchanged save rewrote the file"
        assert project.manifest_path.read_bytes() == before


def test_the_build_page_does_not_call_an_unchanged_file_changed(qtbot: QtBot, root: Path) -> None:
    services = quiet_services()
    services.adopt(Project.open(root))
    page = BuildPage(services)
    qtbot.addWidget(page)
    page.show()
    try:
        assert settled(qtbot, lambda: not page.busy), "the read never finished"
        assert page.blocked.isHidden(), f"blocked: {page.blocked.text()!r}"
        assert page.test_compression.isEnabled() and page.auto_add.isEnabled()
    finally:
        assert settled(qtbot, lambda: not page.busy)
        stopped = outcome(lambda: services.shutdown(10))
        assert stopped is True, f"cleanup shutdown gave {stopped!r}"


@pytest.fixture
def minus_root(tmp_path: Path) -> Path:
    with Project.create(tmp_path / "Minus NaN é", "Minus NaN é") as project:
        raw = project.manifest_path.read_text(encoding="utf-8")
        path = project.manifest_path
    path.write_text("odd_top = -nan\n" + raw, encoding="utf-8")
    return path.parent


def test_a_minus_nan_project_keeps_saving_after_its_first_save(minus_root: Path) -> None:
    """A save writes -nan as plain nan while the open project still holds -nan."""
    with Project.open(minus_root) as project:
        service = ProjectDetailsService()
        slots = [s for s in SLOTS if s != project.manifest.project.slot]
        refused: ProjectError | None = None
        try:
            for slot in slots[:2]:  # two real changes: the second runs after -nan became nan
                snapshot = service.load(project)
                saved = service.save(project, snapshot, slot, None)
                project.manifest = saved.manifest
        except ProjectError as exc:
            refused = exc
        assert refused is None, f"a later save was refused: {refused}"
        assert "odd_top = nan" in project.manifest_path.read_text(encoding="utf-8")


def test_the_build_page_after_a_save_of_a_minus_nan_project(qtbot: QtBot, minus_root: Path) -> None:
    services = quiet_services()
    project = Project.open(minus_root)
    services.adopt(project)
    snapshot = ProjectDetailsService().load(project)
    slot = next(s for s in SLOTS if s != project.manifest.project.slot)
    saved = ProjectDetailsService().save(project, snapshot, slot, None)  # -nan is now nan on disk
    project.manifest = saved.manifest
    # As Project details does: the saved manifest (still -nan) stays in memory; disk has nan.
    page = BuildPage(services)
    qtbot.addWidget(page)
    page.show()
    try:
        assert settled(qtbot, lambda: not page.busy), "the read never finished"
        assert page.blocked.isHidden(), f"blocked: {page.blocked.text()!r}"
        assert page.test_compression.isEnabled(), "the settings are locked as changed outside"
    finally:
        assert settled(qtbot, lambda: not page.busy)
        stopped = outcome(lambda: services.shutdown(10))
        assert stopped is True, f"cleanup shutdown gave {stopped!r}"
