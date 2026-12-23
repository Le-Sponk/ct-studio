"""P7-GATE review: pictures of the Phase 7 screens the gate found without any (light, dark).

The hook scripts question (P7-T06c2); Course materials… after Keep & capture, with kept rows
and kept edits no material has now (P7-T07c1/c2); the course model card's outside-edit banner
with Keep material edits… (P7-T08). Settings → Advanced's argument problems (P7-T06a) are in
``test_advanced_visual`` (``p5-t08e1-advanced-project-*``). Pictures go to
``tests/artifacts/screens/`` (git-ignored, never uploaded); synthetic projects only.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from outside_visual_helpers import visual_style
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_mapping_dialog_visual import picture
from test_materials_dialog import materials, materials_project
from test_materials_forget import click, kept
from wizard_fakes import SCREENS, shot

from ctstudio.core.build.hooks import HookScript, ShownText
from ctstudio.core.components.capture import Capture
from ctstudio.core.components.capture_diff import MaterialChange
from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.components.status import ComponentStatus, State
from ctstudio.core.project.project import Project
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.gui import materials_service
from ctstudio.gui.hook_question import HookQuestion
from ctstudio.gui.views.component_card import ComponentCard

pytestmark = [pytest.mark.gui, pytest.mark.timeout(90)]
THEMES = [("light", False), ("dark", True)]
SCRIPT = (
    "import shutil, sys\n# copy the finished track to the Riivolution folder\n"
    "shutil.copy(sys.argv[1], 'D:/riivolution/')\n"
)
RSZST = ToolLocation(Path("rszst.exe"), "5.11.5", "setting", "direct")


def edited(_project: Project, _part: str) -> tuple[str, ...]:
    return ("course_model.brres",)


def found(_configured: Path | None) -> ToolLocation:
    return RSZST


def app() -> QApplication:
    instance = QApplication.instance()
    assert isinstance(instance, QApplication)
    return instance


@pytest.mark.parametrize(("theme", "dark"), THEMES)
def test_the_hook_question(qtbot: QtBot, tmp_path: Path, theme: str, dark: bool) -> None:
    scripts = [
        (
            HookScript("post_build", tmp_path / "hooks" / "copy.py", "hooks/copy.py", "f"),
            ShownText(SCRIPT, truncated=False),
        )
    ]
    with visual_style(app(), dark, False):
        dialog = HookQuestion(scripts)
        qtbot.addWidget(dialog)
        dialog.resize(640, 420)
        dialog.show()
        picture(qtbot, dialog, tmp_path, f"p7-gate-hook-question-{theme}.png")
        dialog.reject()
    assert (SCREENS / f"p7-gate-hook-question-{theme}.png").stat().st_size > 0


class Captured:
    def __call__(self, project: Project, _rszst: ToolLocation) -> Capture:
        folder = kept(project, "fence")
        return Capture(
            folder,
            (MaterialChange("fence", ("xlu",)),),
            (MaterialChange("window", ("chanData",)),),
            ("new one",),
        )


@pytest.mark.parametrize(("theme", "dark"), THEMES)
def test_materials_after_keep_and_capture(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, theme: str, dark: bool
) -> None:
    monkeypatch.setattr(materials_service, "edited_files", edited)
    monkeypatch.setattr(materials_service, "find_rszst", found)
    monkeypatch.setattr(materials_service, "capture_edit", Captured())
    project = materials_project(tmp_path)
    kept(project, "gone")  # kept edits no material has now: "Forget those"
    with visual_style(app(), dark, False), materials(qtbot, project) as (dialog, _services):
        click(qtbot, dialog, dialog.capture_button)
        assert dialog.problem.text().startswith("Kept your edits to 1 material: fence.")
        assert [r.name for r in dialog.model.rules if r.captured] == ["fence"]
        assert dialog.unused.isVisible()
        dialog.resize(800, 560)
        picture(qtbot, dialog, tmp_path, f"p7-gate-materials-kept-{theme}.png")


@pytest.mark.parametrize(("theme", "dark"), THEMES)
def test_the_keep_material_edits_banner(
    qtbot: QtBot, tmp_path: Path, theme: str, dark: bool
) -> None:
    project = materials_project(tmp_path)
    with visual_style(app(), dark, False):
        card = ComponentCard(COMPONENT_BY_ID["course_model"])
        qtbot.addWidget(card)
        card.bind(project)
        card.set_actions_enabled(True)  # as on the dashboard: the buttons are on
        card.show_status(ComponentStatus(State.EDITED_EXTERNALLY))
        card.outside.offer_keep(True)
        card.resize(420, card.sizeHint().height())
        card.show()
        qtbot.waitUntil(card.outside.keep_button.isVisible)
        assert card.outside.keep_button.text().replace("&", "") == "Keep material edits…"
        assert card.outside.keep_button.isEnabled() and card.outside.lock_button.isEnabled()
        shot(card, f"p7-gate-keep-edits-banner-{theme}.png")
    assert (SCREENS / f"p7-gate-keep-edits-banner-{theme}.png").stat().st_size > 0
