"""P6-T03: replacing a whole folder safely (``core/build/folder_swap.py``)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ctstudio.core.build import folder_swap


def _refusing(monkeypatch: pytest.MonkeyPatch, times: int, error: OSError) -> list[float]:
    real = Path.rename
    left = [times]

    def rename(self: Path, target: Path) -> Path:
        if left[0] > 0:
            left[0] -= 1
            raise error
        return real(self, target)

    waits: list[float] = []
    monkeypatch.setattr(Path, "rename", rename)
    monkeypatch.setattr(folder_swap, "sleep", waits.append)
    return waits


def test_a_rename_refused_four_times_succeeds_on_the_fifth(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "a").mkdir()
    waits = _refusing(monkeypatch, 4, PermissionError(13, "Access is denied"))
    folder_swap.rename(tmp_path / "a", tmp_path / "b")
    assert (waits, (tmp_path / "b").is_dir()) == ([0.2] * 4, True)


def test_a_rename_refused_five_times_gives_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "a").mkdir()
    waits = _refusing(monkeypatch, 5, PermissionError(13, "Access is denied"))
    with pytest.raises(PermissionError):
        folder_swap.rename(tmp_path / "a", tmp_path / "b")
    assert (waits, (tmp_path / "a").is_dir()) == ([0.2] * 4, True)


def test_other_rename_errors_are_not_tried_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "a").mkdir()
    waits = _refusing(monkeypatch, 1, OSError(28, "No space left on device"))
    with pytest.raises(OSError, match="No space"):
        folder_swap.rename(tmp_path / "a", tmp_path / "b")
    assert waits == []


def test_a_fresh_folder_puts_back_the_newest_old_folder_and_clears_the_rest(
    tmp_path: Path,
) -> None:
    target = tmp_path / "exports"
    for name, stamp in ((".x-1.old", 3), (".x-2.old", 9), (".x-3", 5)):
        (tmp_path / name).mkdir()
        (tmp_path / name / "mark").write_text(name, encoding="utf-8")
        os.utime(tmp_path / name, ns=(stamp * 10**9, stamp * 10**9))
    (tmp_path / ".x-4.old").write_text("a file, not a folder", encoding="utf-8")
    (tmp_path / "keep").mkdir()
    fresh = folder_swap.fresh_folder(target, ".x-")
    assert target.is_dir(), "the newest old folder was not put back"
    assert (target / "mark").read_text(encoding="utf-8") == ".x-2.old"
    assert fresh.parent == tmp_path and fresh.name.startswith(".x-")
    assert list(fresh.iterdir()) == []
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        ["exports", "keep", fresh.name, ".x-4.old"]
    ), "the other leftover folders are removed"


def test_a_fresh_folder_keeps_an_existing_target(tmp_path: Path) -> None:
    target = tmp_path / "exports"
    target.mkdir()
    (target / "mine").write_text("current", encoding="utf-8")
    (tmp_path / ".x-1.old").mkdir()
    folder_swap.fresh_folder(target, ".x-")
    assert [p.name for p in target.iterdir()] == ["mine"]
    assert not (tmp_path / ".x-1.old").exists()


def test_swapping_in_replaces_the_folder_and_leaves_nothing_beside_it(tmp_path: Path) -> None:
    target, staged = tmp_path / "exports", tmp_path / ".x-1"
    for folder, mark in ((target, "old"), (staged, "new")):
        folder.mkdir()
        (folder / mark).touch()
    folder_swap.swap_in(staged, target)
    assert [p.name for p in tmp_path.iterdir()] == ["exports"]
    assert [p.name for p in target.iterdir()] == ["new"]
