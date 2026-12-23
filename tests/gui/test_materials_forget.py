"""P7-T07c1: the Course materials window shows kept BrawlCrate edits and forgets them.

Real service, project file, pictures and export (``test_materials_dialog``); kept edits are
preset files where a capture puts them (``overrides/captured/course_model``), named after
their material as the build names it (by name: no project here names ABMatt).
"""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot
from test_materials_dialog import choose, materials, materials_project, select

from ctstudio.core.build.course_model_step import CAPTURED_DIR, PART
from ctstudio.core.components import forget as forget_module
from ctstudio.core.errors import ProjectError
from ctstudio.core.project.project import Project
from ctstudio.gui.materials_model import CAPTURED, CULL
from ctstudio.gui.views.materials_dialog import MaterialsDialog

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def kept(project: Project, *names: str) -> Path:
    folder = project.root / CAPTURED_DIR / PART
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / f"{name}.rspreset").write_bytes(b"preset")
    return folder


def row_of(dialog: MaterialsDialog, name: str) -> int:
    return [rule.name for rule in dialog.model.rules].index(name)


def click(qtbot: QtBot, dialog: MaterialsDialog, button: object) -> None:
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)  # type: ignore[arg-type]
    qtbot.waitUntil(lambda: not dialog.busy)


def test_a_kept_material_is_marked_and_cannot_be_changed(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    kept(project, "Road Main")
    with materials(qtbot, project) as (dialog, _services):
        road, fence = row_of(dialog, "Road Main"), row_of(dialog, "fence")
        assert [rule.captured for rule in dialog.model.rules] == [
            rule.name == "Road Main" for rule in dialog.model.rules
        ]
        index = dialog.model.index(road, CULL)
        assert not dialog.model.flags(index) & Qt.ItemFlag.ItemIsEditable
        assert dialog.model.flags(dialog.model.index(fence, CULL)) & Qt.ItemFlag.ItemIsEditable
        assert str(index.data(Qt.ItemDataRole.ToolTipRole)).endswith(CAPTURED)
        select(dialog, fence)
        assert not dialog.forget_button.isEnabled(), "fence has no kept edits"
        select(dialog, road, fence)
        assert dialog.forget_button.isEnabled()
        select(dialog, road)
        assert not dialog.reset_button.isEnabled(), "a kept row has no choices to clear"
        assert dialog.forget_unused_button.isHidden() and dialog.unused.text() == ""
        assert not dialog.forget_unused_button.isEnabled(), "nothing unused to forget"
        assert dialog.unknown.isHidden() and dialog.unused.isHidden(), "empty lines take no room"


def test_forget_drops_the_selected_kept_edits_and_reads_the_table_again(
    qtbot: QtBot, tmp_path: Path
) -> None:
    project = materials_project(tmp_path)
    folder = kept(project, "Road Main", "fence")
    with materials(qtbot, project) as (dialog, _services):
        select(dialog, row_of(dialog, "Road Main"))
        click(qtbot, dialog, dialog.forget_button)
        assert dialog.problem.text() == (
            "Forgot the kept edits to Road Main: your settings apply to it from the next build."
        )
        assert [r.name for r in dialog.model.rules if r.captured] == ["fence"]
        road = row_of(dialog, "Road Main")
        assert dialog.model.flags(dialog.model.index(road, CULL)) & Qt.ItemFlag.ItemIsEditable
        assert dialog.selected() == [road], "the forgotten material stays selected"
        assert not dialog.forget_button.isEnabled() and dialog.reset_button.isEnabled()
    left = sorted(p.name for p in folder.iterdir())
    assert left[0].startswith("Road Main.rspreset.") and left[0].endswith(".bak"), left
    assert left[1:] == ["fence.rspreset"]


def test_forget_is_off_while_there_are_unsaved_choices(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    kept(project, "Road Main", "Old")
    with materials(qtbot, project) as (dialog, _services):
        road = row_of(dialog, "Road Main")
        select(dialog, road)
        assert dialog.forget_button.isEnabled() and dialog.forget_unused_button.isEnabled()
        choose(dialog, row_of(dialog, "fence"), CULL, "back")
        select(dialog, road)
        assert dialog.model.changed
        assert not dialog.forget_button.isEnabled(), "a forget reloads the table"
        assert not dialog.forget_unused_button.isEnabled()
        assert dialog.forget_button.toolTip().endswith("Save or cancel your choices first.")


def test_kept_edits_no_material_has_are_listed_and_forgotten(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    folder = kept(project, "Old", "fence")
    with materials(qtbot, project) as (dialog, _services):
        assert dialog.unused.text() == "Kept BrawlCrate edits no material has now: 'Old'."
        assert not dialog.forget_unused_button.isHidden()
        click(qtbot, dialog, dialog.forget_unused_button)
        assert dialog.problem.text().startswith("Forgot the kept edits to Old:")
        assert dialog.unused.text() == "" and dialog.forget_unused_button.isHidden()
        assert [r.name for r in dialog.model.rules if r.captured] == ["fence"]
    assert not (folder / "Old.rspreset").exists() and (folder / "fence.rspreset").exists()


def test_a_refused_forget_is_shown_and_the_table_read_again(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = materials_project(tmp_path)
    kept(project, "Road Main")

    def refuse(*_args: object) -> object:
        raise ProjectError("Could not move Road Main.rspreset aside.")

    monkeypatch.setattr("ctstudio.gui.materials_service.forget_captured", refuse)
    with materials(qtbot, project) as (dialog, _services):
        select(dialog, row_of(dialog, "Road Main"))
        click(qtbot, dialog, dialog.forget_button)
        assert dialog.problem.text().startswith("Could not move Road Main.rspreset aside.")
        assert [r.name for r in dialog.model.rules if r.captured] == ["Road Main"]
        assert dialog.forget_button.isEnabled(), "the selection is kept: forget can be retried"


def test_a_forget_that_fails_is_shown(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = materials_project(tmp_path)
    kept(project, "Road Main")

    def fail(*_args: object) -> object:
        raise OSError("the disk went away")

    monkeypatch.setattr("ctstudio.gui.materials_service.forget_captured", fail)
    with materials(qtbot, project) as (dialog, _services):
        select(dialog, row_of(dialog, "Road Main"))
        click(qtbot, dialog, dialog.forget_button)
        text = dialog.problem.text()
        assert text.startswith("Could not forget the kept edits of the course materials. "), text
        assert "the disk went away" in text
        assert not dialog.busy and dialog.forget_button.isEnabled()


def test_with_abmatt_the_kept_edit_named_by_id_is_forgotten(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    course = replace(project.manifest.components.course_model, backend="abmatt")
    project.save(
        replace(
            project.manifest, components=replace(project.manifest.components, course_model=course)
        )
    )
    folder = kept(project, "Road_Main")  # ABMatt names Road Main by its id
    with materials(qtbot, project) as (dialog, _services):
        select(dialog, row_of(dialog, "Road Main"))
        click(qtbot, dialog, dialog.forget_button)
        assert dialog.problem.text().startswith("Forgot the kept edits to Road_Main:")
        assert not any(rule.captured for rule in dialog.model.rules)
    assert not (folder / "Road_Main.rspreset").exists()


def test_while_forgetting_the_window_is_busy(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = materials_project(tmp_path)
    kept(project, "Road Main", "Old")
    started, release = threading.Event(), threading.Event()
    real = forget_module.forget_captured

    def slow(*args: object) -> object:
        started.set()
        assert release.wait(20)
        return real(*args)  # type: ignore[arg-type]

    monkeypatch.setattr("ctstudio.gui.materials_service.forget_captured", slow)
    with materials(qtbot, project) as (dialog, _services):
        select(dialog, row_of(dialog, "Road Main"))
        QTest.mouseClick(dialog.forget_button, Qt.MouseButton.LeftButton)
        assert started.wait(20)
        try:
            assert dialog.busy and dialog.problem.text() == "Forgetting the kept edits…"
            assert not dialog.forget_button.isEnabled()
            assert not dialog.forget_unused_button.isEnabled()
        finally:
            release.set()
        qtbot.waitUntil(lambda: not dialog.busy)
        assert dialog.problem.text().startswith("Forgot the kept edits to Road Main:")


def test_a_forget_of_two_says_them(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    kept(project, "Road Main", "fence")
    with materials(qtbot, project) as (dialog, _services):
        assert not dialog.forget_button.toolTip().endswith("first.")
        select(dialog, row_of(dialog, "Road Main"), row_of(dialog, "fence"))
        click(qtbot, dialog, dialog.forget_button)
        assert dialog.problem.text() == (
            "Forgot the kept edits to Road Main, fence: your settings apply to them from the "
            "next build."
        )


def test_a_forget_that_finished_after_the_project_changed_says_both(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = materials_project(tmp_path)
    folder = kept(project, "Road Main", "Old")
    release = threading.Event()
    real = forget_module.forget_captured
    lost = threading.Event()  # the window lost the project meanwhile

    def changing(*args: object) -> object:
        done = real(*args)  # type: ignore[arg-type]
        lost.set()
        assert release.wait(20)
        return done

    monkeypatch.setattr("ctstudio.gui.materials_service.forget_captured", changing)
    with materials(qtbot, project) as (dialog, _services):
        allowed = getattr(dialog, "_allowed")  # noqa: B009 - the edit check, faked below
        monkeypatch.setattr(dialog, "_allowed", lambda: allowed() and not lost.is_set())
        select(dialog, row_of(dialog, "Road Main"))
        QTest.mouseClick(dialog.forget_button, Qt.MouseButton.LeftButton)
        release.set()
        qtbot.waitUntil(lambda: not dialog.busy)
        assert dialog.problem.text() == (
            "Forgot the kept edits to Road Main: your settings apply to it from the next build.\n"
            "The project changed: close this window and open it again."
        )
        assert dialog.unused.text() == "" and dialog.forget_unused_button.isHidden()
        lost.clear()  # for the fixture's tidy close
    assert not (folder / "Road Main.rspreset").exists()


def test_a_long_list_of_unused_kept_edits_names_a_few(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    kept(project, *(f"old{n}" for n in range(7)))
    with materials(qtbot, project) as (dialog, _services):
        assert dialog.unused.text() == (
            "Kept BrawlCrate edits no material has now: 'old0', 'old1', 'old2' and 4 more."
        )
        click(qtbot, dialog, dialog.forget_unused_button)
        assert dialog.problem.text().startswith(
            "Forgot the kept edits to old0, old1, old2, old3, old4, old5, old6:"
        )
        assert dialog.unused.isHidden() and dialog.forget_unused_button.isHidden()
