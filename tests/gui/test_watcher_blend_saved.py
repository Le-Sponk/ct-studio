"""P6-T05b: the watcher bridge says, on the UI thread, when the project's ``.blend`` was saved.

``blend_saved`` carries the project's root, after ``changed`` (which every change still
sends); it comes only for the ``.blend`` itself, worked out on the watcher's thread. The
watcher is scripted (``test_watcher_bridge.Watchers``); the folders are synthetic.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication
from pytestqt.qtbot import QtBot
from test_watcher_bridge import Watchers, emitted

from ctstudio.core.project import watch
from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.gui.watcher_bridge import WatcherBridge

pytestmark = [pytest.mark.gui, pytest.mark.timeout(30)]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    made = tmp_path / "Pistë 日本"
    made.mkdir()
    (made / "course.blend").write_bytes(b"BLENDER stand-in")
    return made


def _bridge(root: Path, watchers: Watchers, blend: str | None = "course.blend") -> WatcherBridge:
    bridge = WatcherBridge(make=watchers)
    assert bridge.follow(root, Manifest(ProjectInfo(name="T", blend=blend)))
    return bridge


def test_a_save_of_the_blend_is_said_with_the_projects_root(qtbot: QtBot, root: Path) -> None:
    watchers = Watchers()
    bridge = _bridge(root, watchers)
    (made,) = watchers.made
    order: list[tuple[str, object]] = []

    def changed(where: object) -> None:
        order.append(("changed", where))

    def saved(where: object) -> None:
        order.append(("saved", where))

    bridge.changed.connect(changed)
    bridge.blend_saved.connect(saved)
    made.report(root / "course.blend")
    QCoreApplication.sendPostedEvents()
    assert order == [("changed", root), ("saved", root)]  # statuses are still asked first


@pytest.mark.parametrize("name", ["course.blend1", "course.blend@", "files/course.kcl"])
def test_other_changes_say_nothing_of_a_save(qtbot: QtBot, root: Path, name: str) -> None:
    watchers = Watchers()
    bridge = _bridge(root, watchers)
    (made,) = watchers.made
    changed = emitted(bridge.changed, lambda: made.report(root / name))
    assert changed == [root]
    assert emitted(bridge.blend_saved, lambda: made.report(root / name)) == []


def test_without_a_blend_nothing_is_a_save(qtbot: QtBot, root: Path) -> None:
    watchers = Watchers()
    bridge = _bridge(root, watchers, None)
    (made,) = watchers.made
    assert emitted(bridge.blend_saved, lambda: made.report(root / "course.blend")) == []


def test_the_save_is_worked_out_on_the_watchers_thread(
    qtbot: QtBot, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    threads: list[threading.Thread] = []
    real = watch.BlendMatch.__call__

    def recorded(self: watch.BlendMatch, paths: frozenset[Path]) -> bool:
        threads.append(threading.current_thread())
        return real(self, paths)

    monkeypatch.setattr(watch.BlendMatch, "__call__", recorded)
    watchers = Watchers()
    bridge = _bridge(root, watchers)
    (made,) = watchers.made
    assert emitted(bridge.blend_saved, lambda: made.report(root / "course.blend")) == [root]
    assert len(threads) == 1 and threads[0] is not threading.main_thread()


def test_news_from_a_replaced_watcher_is_dropped(qtbot: QtBot, root: Path) -> None:
    watchers = Watchers()
    bridge = _bridge(root, watchers)
    old = watchers.made[0]
    bridge.stop()
    assert emitted(bridge.blend_saved, lambda: old.report(root / "course.blend")) == []
