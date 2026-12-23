"""P7-T07c2: Keep & capture in the Course materials window.

Real window, service, project file, pictures and export (``test_materials_dialog``). The
capture itself (``capture_edit``, P7-T07a: RiiStudio CLI comparing the built and the edited
model) is tested with fakes and the real tools beside it; here it is replaced by one that
writes the presets a capture keeps, and the Open in… edit by ``edited_files``' answer.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot
from test_materials_dialog import choose, materials, materials_project, select
from test_materials_forget import click, kept, row_of

from ctstudio.core.components import capture_report
from ctstudio.core.components.capture import Capture
from ctstudio.core.components.capture_diff import MaterialChange
from ctstudio.core.errors import ProjectError
from ctstudio.core.project import settings
from ctstudio.core.project.project import Project
from ctstudio.core.project.settings import SettingsError
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.gui import materials_service
from ctstudio.gui.materials_model import CULL
from ctstudio.gui.views.materials_dialog import ABMATT_BUILT

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]

RSZST = ToolLocation(Path("rszst.exe"), "5.11.5", "setting", "direct")
FENCE = MaterialChange("fence", ("xlu",))
GLOW = MaterialChange("window", ("chanData",))


class FakeCapture:
    """Writes the presets of ``kept`` as ``capture_edit`` would, and says what it did."""

    def __init__(self, *kept: MaterialChange, left: tuple[MaterialChange, ...] = ()) -> None:
        self.kept, self.left = kept, left
        self.added: tuple[str, ...] = ("new one",)
        self.same: tuple[str, ...] = ()
        self.calls: list[tuple[Path, ToolLocation]] = []

    def __call__(self, project: Project, rszst: ToolLocation) -> Capture:
        self.calls.append((project.root, rszst))
        folder = kept(project, *(change.material for change in self.kept))
        return Capture(folder, self.kept, self.left, self.added, self.same)


def changed_outside(_project: Project, _part: str) -> tuple[str, ...]:
    return ("course_model.brres",)


def nowhere(*_args: object, **_options: object) -> None:
    return None


@pytest.fixture
def edited(monkeypatch: pytest.MonkeyPatch) -> list[Path | None]:
    """The built course model was changed in BrawlCrate; RiiStudio CLI is found (the
    configured paths it was looked for with are returned)."""
    asked: list[Path | None] = []

    def find(configured: Path | None) -> ToolLocation:
        asked.append(configured)
        return RSZST

    monkeypatch.setattr(materials_service, "edited_files", changed_outside)
    monkeypatch.setattr(materials_service, "find_rszst", find)
    return asked


def captures(monkeypatch: pytest.MonkeyPatch, fake: object) -> None:
    monkeypatch.setattr(materials_service, "capture_edit", fake)


def test_without_an_outside_edit_keep_and_capture_is_off(qtbot: QtBot, tmp_path: Path) -> None:
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        assert not dialog.capture_button.isEnabled()
        assert dialog.capture_button.toolTip().endswith(
            "Open the built course model in BrawlCrate or RiiStudio (Open in… on its card) first."
        )


@pytest.mark.usefixtures("edited")
def test_keep_and_capture_keeps_the_edits_and_shows_what_it_kept(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = materials_project(tmp_path)
    fake = FakeCapture(FENCE, left=(GLOW,))
    captures(monkeypatch, fake)
    with materials(qtbot, project) as (dialog, _services):
        assert dialog.capture_button.isEnabled()
        assert dialog.capture_button.toolTip() == materials_dialog_tip()
        click(qtbot, dialog, dialog.capture_button)
        assert dialog.problem.text() == (
            "Kept your edits to 1 material: fence. Build again to use them.\n"
            "Left out (only their lighting colours changed; ctstudio capture --material NAME "
            "keeps one): window.\n"
            "Not in the model CT Studio builds (new or renamed in the editor), so no build can "
            "use them: new one.\n"
            "CAPTURED.txt in overrides/captured/course_model/ lists them and what changed."
        )
        assert [r.name for r in dialog.model.rules if r.captured] == ["fence"]
    assert fake.calls == [(project.root, RSZST)]


@pytest.mark.usefixtures("edited")
def test_a_refused_capture_is_shown_and_the_table_read_again(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = materials_project(tmp_path)
    kept(project, "fence")

    def refuse(*_args: object) -> object:
        raise ProjectError("No material of the course model was changed.", hint="Edit one.")

    captures(monkeypatch, refuse)
    with materials(qtbot, project) as (dialog, _services):
        select(dialog, row_of(dialog, "fence"))
        click(qtbot, dialog, dialog.capture_button)
        assert (
            dialog.problem.text() == "No material of the course model was changed.\nNext: Edit one."
        )
        assert [r.name for r in dialog.model.rules if r.captured] == ["fence"]
        assert dialog.selected() == [row_of(dialog, "fence")]


def test_without_riistudio_cli_it_says_how_to_set_it_up(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(materials_service, "edited_files", changed_outside)
    monkeypatch.setattr(capture_report, "discover", nowhere)
    captures(monkeypatch, FakeCapture(FENCE))
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        click(qtbot, dialog, dialog.capture_button)
        assert dialog.problem.text() == (
            "RiiStudio CLI was not found.\nNext: Run ctstudio setup rszst, or set its path in "
            "CT Studio's Settings → Tools."
        )
        assert not any(rule.captured for rule in dialog.model.rules)


@pytest.mark.usefixtures("edited")
def test_keep_and_capture_is_off_while_there_are_unsaved_choices(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captures(monkeypatch, FakeCapture(FENCE))
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        choose(dialog, row_of(dialog, "fence"), CULL, "back")
        assert not dialog.capture_button.isEnabled(), "a capture reloads the table"
        assert dialog.capture_button.toolTip().endswith("Save or cancel your choices first.")


@pytest.mark.usefixtures("edited")
def test_while_capturing_the_window_is_busy(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started, release = threading.Event(), threading.Event()
    fake = FakeCapture(FENCE)

    def slow(project: Project, rszst: ToolLocation) -> Capture:
        started.set()
        assert release.wait(20)
        return fake(project, rszst)

    captures(monkeypatch, slow)
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        QTest.mouseClick(dialog.capture_button, Qt.MouseButton.LeftButton)
        assert started.wait(20)
        try:
            assert dialog.busy and dialog.problem.text() == "Keeping the material edits…"
            assert not dialog.capture_button.isEnabled()
            dialog.capture_button.clicked.emit()  # a click that slips past the disabled button
        finally:
            release.set()
        qtbot.waitUntil(lambda: not dialog.busy)
        assert dialog.problem.text().startswith("Kept your edits to 1 material: fence. Build")
    assert len(fake.calls) == 1, "one capture at a time"


@pytest.mark.usefixtures("edited")
def test_a_capture_that_fails_is_shown(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_args: object) -> object:
        raise OSError("the disk went away")

    captures(monkeypatch, fail)
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        click(qtbot, dialog, dialog.capture_button)
        text = dialog.problem.text()
        assert text.startswith("Could not keep the edits to the course materials. "), text
        assert "the disk went away" in text
        assert not dialog.busy and dialog.capture_button.isEnabled()


def test_the_tools_page_path_is_used_and_damaged_settings_are_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Loaded:
        def configured(self) -> dict[str, Path]:
            return {"rszst": Path("C:/tools/rszst.exe"), "abmatt": Path("abmatt.exe")}

    monkeypatch.setattr(settings, "load", Loaded)
    assert outcome(materials_service.configured_rszst) == (Path("C:/tools/rszst.exe"), None)

    def damaged() -> object:
        raise SettingsError(Path("settings.json"), "it is not valid JSON")

    monkeypatch.setattr(settings, "load", damaged)
    assert outcome(materials_service.configured_rszst) == (
        None,
        "CT Studio's settings file settings.json cannot be used: it is not valid JSON.",
    )


def outcome(call: Callable[[], object]) -> object:
    try:
        return call()
    except Exception as exc:  # a crash is a wrong answer
        return exc


def test_the_capture_looks_for_riistudio_cli_where_the_tools_page_says(
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    edited: list[Path | None],
) -> None:
    captures(monkeypatch, FakeCapture(FENCE))
    project = materials_project(tmp_path)
    monkeypatch.setattr(
        materials_service, "configured_rszst", lambda: (Path("C:/my/rszst.exe"), None)
    )
    with materials(qtbot, project) as (dialog, _services):
        click(qtbot, dialog, dialog.capture_button)
    assert edited == [Path("C:/my/rszst.exe")]


def materials_dialog_tip() -> str:
    return (
        "Keep the material changes made in BrawlCrate or RiiStudio to the built course model, "
        "so every later build puts them back."
    )


@pytest.mark.usefixtures("edited")
def test_a_long_capture_summary_fits_beside_a_usable_table(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    many = tuple(MaterialChange(f"long_material_name_{n:02}", ("xlu",)) for n in range(24))
    lighting = tuple(MaterialChange(f"lit_material_{n}", ("chanData",)) for n in range(11))
    fake = FakeCapture(*many, left=lighting)
    fake.added = tuple(f"new_material_{n}" for n in range(10))
    captures(monkeypatch, fake)
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        dialog.resize(800, 480)  # the window's size when it opens
        click(qtbot, dialog, dialog.capture_button)
        qtbot.wait(50)  # the layout settles
        lines = dialog.problem.text().split("\n")
        label, table = dialog.problem, dialog.table
        fits = label.height() >= label.heightForWidth(label.width())
        rows = table.viewport().height() // table.verticalHeader().defaultSectionSize()
    assert lines == [
        "Kept your edits to 24 materials: long_material_name_00, long_material_name_01, "
        "long_material_name_02 and 21 more. Build again to use them.",
        "Left out (only their lighting colours changed; ctstudio capture --material NAME keeps "
        "one): lit_material_0, lit_material_1, lit_material_2 and 8 more.",
        "Not in the model CT Studio builds (new or renamed in the editor), so no build can "
        "use them: new_material_0, new_material_1, new_material_2 and 7 more.",
        "CAPTURED.txt in overrides/captured/course_model/ lists them and what changed.",
    ]
    assert fits, "the whole summary is shown"
    assert dialog.details.isHidden(), "no row is selected: its notes line takes no room"
    assert rows >= 3, f"the table shows {rows} rows"


@pytest.mark.usefixtures("edited")
def test_a_capture_of_nothing_new_says_so(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCapture(FENCE)
    fake.same = ("fence",)
    captures(monkeypatch, fake)
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        click(qtbot, dialog, dialog.capture_button)
        assert dialog.problem.text().startswith(
            "Nothing new was kept: your edits to 1 material were already kept: fence.\n"
        )


@pytest.mark.usefixtures("edited")
def test_unreadable_settings_are_said_with_the_capture(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captures(monkeypatch, FakeCapture(FENCE))

    def damaged() -> object:
        raise SettingsError(Path("settings.json"), "it is not valid JSON")

    monkeypatch.setattr(settings, "load", damaged)
    with materials(qtbot, materials_project(tmp_path)) as (dialog, _services):
        click(qtbot, dialog, dialog.capture_button)
        assert dialog.problem.text().endswith(
            "\nCT Studio's settings file settings.json cannot be used: it is not valid JSON. "
            "RiiStudio CLI was looked for without it."
        )
        assert dialog.problem.text().startswith("Kept your edits to 1 material: fence. Build")


@pytest.mark.usefixtures("edited")
def test_an_abmatt_project_cannot_keep_and_capture(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    course = replace(project.manifest.components.course_model, backend="abmatt")
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    with materials(qtbot, project) as (dialog, _services):
        assert not dialog.capture_button.isEnabled()
        assert dialog.capture_button.toolTip().endswith(
            'set backend = "default" under [components.course_model] in ctstudio.toml first.'
        )


@pytest.mark.usefixtures("edited")
def test_a_model_last_built_by_abmatt_cannot_keep_and_capture(qtbot: QtBot, tmp_path: Path) -> None:
    project = materials_project(tmp_path)
    assert project.manifest.components.course_model.backend == "default"
    marker = project.root / ".ctstudio" / "built" / "course_model.backend"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("abmatt", encoding="utf-8")
    with materials(qtbot, project) as (dialog, _services):
        assert not dialog.capture_button.isEnabled()
        assert dialog.capture_button.toolTip().endswith(ABMATT_BUILT)
        assert "set up RiiStudio CLI so it runs without Wine" in ABMATT_BUILT
