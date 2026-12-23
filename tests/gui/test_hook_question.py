"""P7-T06c2: the Build page asks once before a project's own scripts run.

The planner here does the real check (``hook_scripts`` + ``check_allowed`` against the
user's ``hook_trust.json``, kept in a temporary user folder) and then hands over to the
recording fake, so these tests show the question, Allow, Don't build and a changed script
without running any tool.
"""

from __future__ import annotations

import contextlib
import dataclasses
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from build_fakes import FakeBuilds
from dashboard_helpers import overview
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.exceptions import TimeoutError
from pytestqt.qtbot import QtBot

from ctstudio.core.build.hook_trust import HookTrust
from ctstudio.core.build.hooks import (
    SHOWN_LIMIT,
    HookScript,
    HooksNotAllowed,
    ShownText,
    check_allowed,
    hook_scripts,
    shown_text,
)
from ctstudio.core.build.project_build import BuildPlan
from ctstudio.core.project.manifest import Hooks, Manifest
from ctstudio.core.project.project import Project
from ctstudio.gui.hook_question import (
    ALLOW,
    CUT,
    INTRO,
    REFUSE,
    TITLE,
    HookQuestion,
    ask_hooks,
)

SCRIPT = "print('copy the track to my SD card')\n"
AFTER = Hooks("", "hooks/after.py")
type Asked = list[list[tuple[str, str]]]


class HookBuilds(FakeBuilds):
    """Plans like ``plan_build`` as far as the hooks go; ``refused`` runs (once) right
    after a refusal, before the page sees it."""

    def __init__(self) -> None:
        super().__init__()
        self.refused: list[Callable[[], object]] = []

    def plan(self, root: Path, manifest: Manifest, profile: str, **kw: Any) -> BuildPlan:
        with_hook = dataclasses.replace(manifest, hooks=AFTER)
        try:
            check_allowed(root, hook_scripts(root, with_hook), HookTrust.load())
        except HooksNotAllowed:
            if self.refused:
                self.refused.pop()()
            raise
        return super().plan(root, manifest, profile, **kw)


def until(qtbot: QtBot, done: Callable[[], bool], why: str) -> None:
    """Wait for ``done``; a plain failed check (not a timeout) when it never comes."""
    with contextlib.suppress(TimeoutError):
        qtbot.waitUntil(done, timeout=5_000)
    assert done(), why


@pytest.fixture(autouse=True)
def users(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "users"
    for name in ("WIN_PD_OVERRIDE_LOCAL_APPDATA", "WIN_PD_OVERRIDE_APPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(folder / name))
    return folder


def script_in(root: Path, text: str = SCRIPT) -> Path:
    path = root / "hooks" / "after.py"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(text.encode())  # exact bytes: no CRLF on Windows
    return path


def answering(answer: bool, asked: Asked, before: Any = None) -> Any:
    def ask(_parent: object, scripts: list[tuple[HookScript, ShownText]]) -> bool:
        asked.append([(script.shown, shown.text) for script, shown in scripts])
        if before is not None:
            before()
        return answer

    return ask


def test_allow_remembers_the_script_and_builds(qtbot: QtBot, tmp_path: Path) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        script_in(project.root)
        asked: Asked = []
        page.builds.ask_hooks = answering(True, asked)
        page.builds.start(release=True)
        until(qtbot, lambda: len(builds.ran) == 1, "waited for: lambda: len(builds.ran) == 1")
        assert asked == [[("hooks/after.py", SCRIPT)]]
        assert [p["profile"] for p in builds.planned] == ["release"], (
            "the refused plan is not recorded"
        )
        until(qtbot, page.builds.ready, "waited for: page.builds.ready")
        page.builds.start()
        until(qtbot, lambda: len(builds.ran) == 2, "waited for: lambda: len(builds.ran) == 2")
        assert len(asked) == 1, "allowed once: not asked again"


def test_don_t_build_builds_nothing_and_remembers_nothing(
    qtbot: QtBot, tmp_path: Path, users: Path
) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        script_in(project.root)
        asked: Asked = []
        page.builds.ask_hooks = answering(False, asked)
        page.builds.start()
        notice = page.builds.controls.notice
        until(
            qtbot,
            lambda: "chose not to run" in notice.text(),
            "waited for: lambda: 'chose not to run' in notice.text()",
        )
        assert notice.text() == (
            "Nothing was built: you chose not to run this project's scripts.\n"
            "Next: Build again to be asked again, or empty the [hooks] paths in ctstudio.toml."
        )
        assert builds.ran == [] and len(asked) == 1
        assert not list(users.rglob("hook_trust.json")), "nothing allowed"
        until(qtbot, page.builds.ready, "waited for: page.builds.ready")
        page.builds.start()
        until(qtbot, lambda: len(asked) == 2, "waited for: lambda: len(asked) == 2")
        assert builds.ran == [], "asked again on the next build"


def test_a_changed_script_is_asked_about_again(qtbot: QtBot, tmp_path: Path) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        path = script_in(project.root)
        asked: Asked = []
        page.builds.ask_hooks = answering(True, asked)
        page.builds.start()
        until(qtbot, lambda: len(builds.ran) == 1, "waited for: lambda: len(builds.ran) == 1")
        until(qtbot, page.builds.ready, "waited for: page.builds.ready")
        path.write_bytes((SCRIPT + "print('and more')\n").encode())
        page.builds.start()
        until(qtbot, lambda: len(builds.ran) == 2, "waited for: lambda: len(builds.ran) == 2")
        assert [shown[0][1] for shown in asked] == [SCRIPT, SCRIPT + "print('and more')\n"]


def test_a_script_changed_while_asking_is_not_the_one_allowed(qtbot: QtBot, tmp_path: Path) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        path = script_in(project.root)
        asked: Asked = []
        page.builds.ask_hooks = answering(True, asked, partial(path.write_bytes, b"x = 2\n"))
        page.builds.start()
        until(qtbot, lambda: len(asked) == 2, "waited for: lambda: len(asked) == 2")
        assert [shown[0][1] for shown in asked] == [SCRIPT, "x = 2\n"], "the new text is shown"
        until(qtbot, lambda: len(builds.ran) == 1, "waited for: lambda: len(builds.ran) == 1")
        [script] = hook_scripts(project.root, dataclasses.replace(project.manifest, hooks=AFTER))
        assert HookTrust.load().allows(project.root, "post_build", script.fingerprint)


def named(root: Path) -> tuple[HookScript, ...]:
    with Project.open(root) as project:
        return hook_scripts(root, dataclasses.replace(project.manifest, hooks=AFTER))


def test_shown_text_is_only_the_text_read_for_the_question(tmp_path: Path) -> None:
    root = tmp_path / "Pistë"
    Project.create(root, "Pistë").close()
    path = script_in(root)
    [script] = named(root)
    assert shown_text(script) == ShownText(SCRIPT, False)
    path.write_bytes(b"other\n")
    assert shown_text(script) is None, "changed since it was read"
    path.unlink()
    assert shown_text(script) is None, "gone"
    path.write_bytes("é".encode() * 15 + b"\xff")
    [big] = named(root)
    assert shown_text(big, limit=10) == ShownText("é" * 10, True), "characters, not bytes"
    assert shown_text(big, limit=16) == ShownText("é" * 15 + "\ufffd", False), "not UTF-8"
    path.write_bytes("a\u202eevil\u202c\x00b\tc\r\nd\u200b".encode())
    [odd] = named(root)
    assert shown_text(odd) == ShownText("a⟨U+202E⟩evil⟨U+202C⟩⟨U+0000⟩b\tc\r\nd⟨U+200B⟩", False), (
        "characters that hide or reorder text are written out"
    )


def test_the_question_shows_each_script_and_defaults_to_don_t_build(
    qtbot: QtBot, tmp_path: Path
) -> None:
    first = HookScript("post_stage", tmp_path / "hooks" / "pre.py", "hooks/pre.py", "a")
    second = HookScript("post_build", tmp_path / "hooks" / "after.py", "hooks/after.py", "b")
    dialog = HookQuestion(
        [(first, ShownText("print(1)\n", False)), (second, ShownText("print(2)\n", False))]
    )
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.windowTitle() == TITLE
    texts = [body.toPlainText() for body in dialog.texts]
    assert texts == ["print(1)\n", "print(2)\n"]
    assert all(body.isReadOnly() for body in dialog.texts)
    shown = "\n".join(label.text() for label in dialog.findChildren(QLabel))
    assert INTRO in shown
    assert "Before the track file is packed (post_stage): hooks/pre.py" in shown
    assert "After the track file is made and checked (post_build): hooks/after.py" in shown
    assert not dialog.findChildren(QLabel, "hookCut"), "nothing is cut"
    assert all(
        label.textFormat() == Qt.TextFormat.PlainText for label in dialog.findChildren(QLabel)
    )
    assert (dialog.allow.text(), dialog.refuse.text()) == (ALLOW, REFUSE)
    assert dialog.refuse.isDefault() and not dialog.allow.isDefault()
    QTest.keyClick(dialog, Qt.Key.Key_Return)
    assert dialog.result() == HookQuestion.DialogCode.Rejected, "Enter does not allow"


@pytest.mark.parametrize("button", ["allow", "refuse"])
def test_ask_hooks_returns_what_was_clicked(qtbot: QtBot, tmp_path: Path, button: str) -> None:
    script = HookScript("post_build", tmp_path / "after.py", "after.py", "a")

    def click() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, HookQuestion)
        getattr(dialog, button).click()

    QTimer.singleShot(0, click)
    assert ask_hooks(None, [(script, ShownText("print(1)\n", False))]) is (button == "allow")


def test_a_script_changed_before_the_question_is_shown_as_it_is_now(
    qtbot: QtBot, tmp_path: Path
) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        path = script_in(project.root)
        builds.refused.append(partial(path.write_bytes, b"x = 2\n"))
        asked: Asked = []
        page.builds.ask_hooks = answering(True, asked)
        page.builds.start()
        until(qtbot, lambda: len(builds.ran) == 1, "built once allowed")
        assert asked == [[("hooks/after.py", "x = 2\n")]], (
            "only the text it now holds is asked about"
        )


@pytest.mark.parametrize("blocked", ["trust file is a folder", "its folder is a file"])
def test_allow_that_cannot_be_saved_says_so(qtbot: QtBot, tmp_path: Path, blocked: str) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        script_in(project.root)
        folder = tmp_path / "blocked"
        if blocked == "trust file is a folder":
            folder.mkdir()
            page.builds.trust_path = folder
        else:  # P7-GATE review: mkdir raised OSError past the Build page
            folder.write_text("x", encoding="utf-8")
            page.builds.trust_path = folder / "hook_trust.json"
        page.builds.ask_hooks = answering(True, [])
        with qtbot.capture_exceptions() as escaped:
            page.builds.start()
            notice = page.builds.controls.notice
            until(qtbot, lambda: "Build failed:" in notice.text() or bool(escaped), "shown")
        assert not escaped, "the save failure did not escape the Build page"
        assert "Build failed:" in notice.text()
        assert "Next:" in notice.text(), notice.text()
        until(qtbot, page.builds.ready, "the page can build again")
        assert builds.ran == []


def test_a_script_that_keeps_changing_stops_after_one_retry(qtbot: QtBot, tmp_path: Path) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        path = script_in(project.root)
        refusals: list[int] = []

        def churn(number: int) -> None:
            refusals.append(number)
            path.write_bytes(f"x = {number}\n".encode())

        builds.refused.extend(partial(churn, n) for n in range(6))
        asked: Asked = []
        page.builds.ask_hooks = answering(True, asked)
        page.builds.start()
        notice = page.builds.controls.notice
        until(qtbot, lambda: "kept changing" in notice.text(), "said after one retry")
        assert notice.text() == (
            "Build failed: A script of this project kept changing while CT Studio read it, so "
            "nothing was built.\nNext: Wait until the scripts are saved, then build again."
        )
        qtbot.wait(300)
        assert (len(refusals), asked, builds.ran) == (2, [], []), "read again once, never asked"
        until(qtbot, page.builds.ready, "ready again")
        page.builds.start()
        until(qtbot, lambda: len(refusals) == 4, "a new request may retry once again")


def test_a_page_moved_on_while_asking_does_not_build(qtbot: QtBot, tmp_path: Path) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        script_in(project.root)
        page.builds.ask_hooks = answering(True, [], page.builds.clear)
        page.builds.start()
        until(qtbot, lambda: HookTrust.load().projects != {}, "the answer is still remembered")
        until(qtbot, page.builds.ready, "ready")
        page.builds.sync()  # what a later state change does
        qtbot.wait(300)
        assert builds.ran == [], "the page moved on: nothing starts by itself"


def test_a_long_script_says_it_is_cut_and_big_fonts_keep_the_buttons(
    qtbot: QtBot, tmp_path: Path
) -> None:
    first = HookScript(
        "post_stage", tmp_path / "pre.py", "hooks/" + "long folder name/" * 6 + "pre.py", "a"
    )
    second = HookScript("post_build", tmp_path / "after.py", "hooks/after.py", "b")
    dialog = HookQuestion(
        [(first, ShownText("x\n" * 400, True)), (second, ShownText("y\n", False))]
    )
    font = dialog.font()
    font.setPointSize(20)
    dialog.setFont(font)
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)
    cuts = dialog.findChildren(QLabel, "hookCut")
    assert len(cuts) == 1, "the cut script says so"
    cut = cuts[0]
    assert cut.text() == CUT.format(limit=SHOWN_LIMIT, shown=first.shown)
    assert all(dialog.area.isAncestorOf(body) for body in dialog.texts), "the texts scroll"
    assert cut.text().startswith("Only the start of this script is shown: it is longer than 20,000")
    area, buttons = dialog.area.geometry(), dialog.buttons.geometry()
    assert area.bottom() < buttons.top(), (area, buttons)
    assert dialog.rect().contains(buttons), (dialog.rect(), buttons)
    assert dialog.allow.isVisible() and dialog.refuse.isVisible()
    room = dialog.screen().availableGeometry()
    assert dialog.width() <= room.width() and dialog.height() <= room.height()


def test_names_with_hidden_characters_are_written_out(qtbot: QtBot, tmp_path: Path) -> None:
    sneaky = HookScript("post_stage", tmp_path / "a\u202eyp.exe", "hooks/a\u202eyp.exe", "a")
    broken = HookScript(
        "post_build", tmp_path / "b.py", "hooks/b.py\n\nOnly the start is fine", "b"
    )
    dialog = HookQuestion([(sneaky, ShownText("x\n", True)), (broken, ShownText("y\n", False))])
    qtbot.addWidget(dialog)
    texts = [label.text() for label in dialog.findChildren(QLabel)]
    assert any("hooks/a⟨U+202E⟩yp.exe" in text for text in texts), texts
    assert any("hooks/b.py⟨U+000A⟩⟨U+000A⟩Only the start is fine" in text for text in texts)
    assert not any("\u202e" in text or "b.py\n" in text for text in texts), texts
    assert all("\u202e" not in label.toolTip() for label in dialog.findChildren(QLabel))


def test_a_switched_page_forgets_a_pending_retry(qtbot: QtBot, tmp_path: Path) -> None:
    builds = HookBuilds()
    with overview(qtbot, tmp_path, builds) as (page, _services, project):
        path = script_in(project.root)
        builds.refused.append(partial(path.write_bytes, b"x = 1\n"))
        page.builds.can_start = lambda: False  # the restart waits: the page moves on first
        page.builds.ask_hooks = answering(True, [])
        page.builds.start()
        page.builds.can_start = lambda: True
        page.builds.start()  # refused: can_start was False for the first one
        until(qtbot, lambda: builds.refused == [], "the script changed once")
        page.builds.clear()
        builds.refused.append(partial(path.write_bytes, b"x = 2\n"))
        asked: Asked = []
        page.builds.ask_hooks = answering(True, asked)
        until(qtbot, page.builds.ready, "ready")
        page.builds.start()
        until(qtbot, lambda: len(builds.ran) == 1, "read again once, then asked and built")
        assert asked == [[("hooks/after.py", "x = 2\n")]]
