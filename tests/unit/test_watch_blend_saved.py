"""P6-T05b: the project watcher tells when the project's ``.blend`` itself was saved.

``watch_plan`` names the ``.blend``; ``blend_saved(plan, paths)`` (on the watcher's thread:
it looks at the disk) is True only when the reported paths include that file and it is
there. Blender saves by writing ``<name>.blend@`` and renaming it over the old file (kept as
``<name>.blend1``): only the final file counts. Synthetic folders only.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.core.project.watch import BlendMatch, WatchPlan, blend_saved, watch_plan

pytestmark = pytest.mark.timeout(30)


def _plan(root: Path, blend: str | None = "course.blend") -> WatchPlan:
    return watch_plan(root, Manifest(ProjectInfo(name="T", blend=blend)))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    made = tmp_path / "Pistë 日本"
    made.mkdir()
    (made / "course.blend").write_bytes(b"BLENDER stand-in")
    return made


def test_the_plan_names_the_blend_inside_or_outside_the_project(root: Path, tmp_path: Path) -> None:
    assert _plan(root).blend == root / "course.blend"
    outside = tmp_path / "art" / "t.blend"
    assert _plan(root, str(outside)).blend == outside
    assert _plan(root, "../art/./t.blend").blend == Path(os.path.normpath(outside))
    assert _plan(root, None).blend is None


def test_a_save_of_the_blend_counts(root: Path) -> None:
    plan = _plan(root)
    assert blend_saved(plan, frozenset({root / "course.blend"}))
    assert blend_saved(plan, frozenset({root / "course.blend@", root / "course.blend"}))


@pytest.mark.parametrize("name", ["course.blend1", "course.blend@", "other.blend", "files/x"])
def test_other_files_do_not_count(root: Path, name: str) -> None:
    assert not blend_saved(_plan(root), frozenset({root / name}))


def test_a_blend_that_is_gone_does_not_count(root: Path) -> None:
    (root / "course.blend").unlink()
    assert not blend_saved(_plan(root), frozenset({root / "course.blend"}))


def test_without_a_blend_nothing_counts(root: Path) -> None:
    assert not blend_saved(_plan(root, None), frozenset({root / "course.blend"}))


def test_a_blend_outside_the_project_counts(root: Path, tmp_path: Path) -> None:
    art = tmp_path / "art"
    art.mkdir()
    (art / "t.blend").write_bytes(b"BLENDER stand-in")
    plan = _plan(root, str(art / "t.blend"))
    assert blend_saved(plan, frozenset({art / "t.blend"}))
    assert not blend_saved(plan, frozenset({art / "t.blend1"}))


@pytest.mark.skipif(os.name != "nt", reason="Windows compares paths without case")
def test_on_windows_the_case_of_the_reported_path_does_not_matter(root: Path) -> None:
    assert blend_saved(_plan(root), frozenset({root / "COURSE.BLEND"}))


def test_a_path_that_cannot_be_looked_at_does_not_count(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_self: Path, strict: bool = False) -> Path:
        raise OSError(5, "Input/output error")

    plan = _plan(root)
    monkeypatch.setattr(Path, "resolve", broken)
    try:  # the same name in another folder: it must be looked at
        said: object = blend_saved(plan, frozenset({root / "files" / "course.blend"}))
    except OSError as exc:  # asserted on, never a crash
        said = exc
    assert said is False


def _counting(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    looked: list[Path] = []
    real = Path.resolve

    def resolve(self: Path, strict: bool = False) -> Path:
        looked.append(self)
        return real(self, strict)

    monkeypatch.setattr(Path, "resolve", resolve)
    return looked


def test_other_names_cost_no_disk_access(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    match = BlendMatch(_plan(root))
    looked = _counting(monkeypatch)
    names = ("course.blend1", "course.blend@", "files/course.kcl", "art.png")
    assert not match(frozenset(root / name for name in names))
    assert looked == []


def test_the_blend_is_looked_up_once_per_watcher(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    match = BlendMatch(_plan(root))
    looked = _counting(monkeypatch)
    for _ in range(3):
        assert match(frozenset({root / "course.blend"}))
    assert looked == [root / "course.blend"]  # once; a report written the same needs none


def test_a_windows_short_name_is_looked_at(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    match = BlendMatch(_plan(root))
    looked = _counting(monkeypatch)
    assert not match(frozenset({root / "OTHER~9.BLE"}))  # no such file: not this .blend
    assert root / "OTHER~9.BLE" in looked
