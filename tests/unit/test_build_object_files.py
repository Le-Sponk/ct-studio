"""HC1 repair: object files of the user's own, from ``files/objects/`` into the stage.

The owner's track placed a Maple Treeway cannon; its files came from the track it was made
for, and CT Studio had nowhere to put them, so the game crashed loading the track.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from build_runner_helpers import Recorder, make_root

from ctstudio.core.build import object_files
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.events import BuildSummary, LogLine, NodeFailed
from ctstudio.core.build.graph import BuildGraph
from ctstudio.core.build.object_files import object_files_step
from ctstudio.core.build.runner import BuildRequest, run_build
from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.core.tools.process import CancelToken

pytestmark = pytest.mark.timeout(60)
MANIFEST = Manifest(project=ProjectInfo(name="T", slot="castle_course"))
CANNON = (
    "tree_cannon.brres",
    "brasd/tree_cannon/tree_cannon.brasd",
    "effect/tree_cannon/rk_dkCannon.breff",
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return make_root(tmp_path)


def own(root: Path, *names: str, data: bytes = b"from the user's track") -> Path:
    folder = root / "files" / "objects"
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
    return folder


def link_folder(link: Path, target: Path) -> None:
    """A folder link: a symlink, or on Windows without the right to make one, a junction."""
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            raise
        import _winapi  # Windows only

        _winapi.CreateJunction(str(target), str(link))


def stage(root: Path) -> Path:
    return root / ".ctstudio" / "stage"


def staged(root: Path) -> list[str]:
    files = (p.relative_to(stage(root)) for p in stage(root).rglob("*") if p.is_file())
    return sorted(f.as_posix() for f in files)


def run(root: Path, recorder: Recorder | None = None) -> BuildSummary:
    return run_build(
        BuildGraph(root, [object_files_step(root)]),
        BuildCache.load(root),
        BuildRequest(MANIFEST, "test", {}, {}),
        recorder or Recorder(),
        cancel=CancelToken(),
    )


def test_every_object_file_is_staged_with_its_folders(root: Path) -> None:
    own(root, *CANNON, ".notes.txt", ".git/HEAD")
    recorder = Recorder()
    assert run(root, recorder).ran == ("stage:objects",)
    assert staged(root) == sorted([".objects.json", *CANNON])
    assert json.loads((stage(root) / ".objects.json").read_text(encoding="utf-8")) == sorted(CANNON)
    assert (stage(root) / "tree_cannon.brres").read_bytes() == b"from the user's track"
    assert [e.text for e in recorder.events if isinstance(e, LogLine)] == [
        "3 object files from files/objects/"
    ]


def test_one_file_is_said_in_the_singular_and_none_says_nothing(root: Path) -> None:
    recorder = Recorder()
    assert run(root, recorder).outcome == "succeeded"
    assert staged(root) == [".objects.json"]
    assert [e for e in recorder.events if isinstance(e, LogLine)] == []
    own(root, "pocha.brres")
    recorder = Recorder()
    run(root, recorder)
    assert [e.text for e in recorder.events if isinstance(e, LogLine)] == [
        "1 object file from files/objects/"
    ]


def test_a_removed_file_leaves_the_stage_and_so_does_its_empty_folder(root: Path) -> None:
    folder = own(root, *CANNON)
    (stage(root) / "effect" / "pocha").mkdir(parents=True)
    (stage(root) / "effect" / "pocha" / "rk_pocha.breff").write_bytes(b"someone else's")
    run(root)
    (folder / "brasd" / "tree_cannon" / "tree_cannon.brasd").unlink()
    (folder / "effect" / "tree_cannon" / "rk_dkCannon.breff").unlink()
    assert run(root).ran == ("stage:objects",)
    assert staged(root) == [".objects.json", "effect/pocha/rk_pocha.breff", "tree_cannon.brres"]
    assert not (stage(root) / "brasd").exists()
    assert not (stage(root) / "effect" / "tree_cannon").exists()


def test_a_changed_file_is_copied_again_and_an_unchanged_folder_is_skipped(root: Path) -> None:
    own(root, "pocha.brres")
    assert run(root).ran == ("stage:objects",)
    assert run(root).ran == ()
    own(root, "pocha.brres", data=b"edited")
    assert run(root).ran == ("stage:objects",)
    assert (stage(root) / "pocha.brres").read_bytes() == b"edited"


@pytest.mark.parametrize(
    ("name", "part"),
    [
        ("course.kcl", "Collision"),
        ("Course_Model.BRRES", "Course model"),
        ("posteffect/posteffect.blight", "Post-effects"),
    ],
)
def test_a_parts_own_file_is_refused(root: Path, name: str, part: str) -> None:
    folder = own(root, "pocha.brres", name)
    recorder = Recorder()
    summary = run(root, recorder)
    assert summary.outcome == "failed"
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    assert (
        failed.message == f"{name} in files/objects/ is a file of the {part}, not an object file."
    )
    assert failed.hint == f"Remove it from files/objects/ and choose it on the {part} card instead."
    [issue] = failed.issues
    assert (issue.code, issue.severity, issue.component, issue.file) == (
        "OBJECTS_PART_FILE",
        "error",
        "objects",
        folder / name,
    )
    assert not (stage(root) / "pocha.brres").exists(), "nothing is copied"


@pytest.mark.parametrize(
    "entry",
    ["../outside.txt", "posix-absolute", "native", "a\\\\b.txt", "course.kcl", "posteffect/x", ""],
)
def test_the_record_never_deletes_outside_its_own_files(root: Path, entry: str) -> None:
    stage(root).mkdir(parents=True)
    (root / ".ctstudio" / "outside.txt").write_bytes(b"keep")
    (stage(root) / "course.kcl").write_bytes(b"the Collision's")
    (stage(root) / "posteffect").mkdir()
    (stage(root) / "posteffect" / "x").write_bytes(b"keep")
    outside = root / ".ctstudio" / "outside.txt"
    entry = {  # Windows: "/Users/..." is on the current drive; "C:/..." has a drive letter
        "posix-absolute": "/" + outside.relative_to(outside.anchor).as_posix(),
        "native": outside.as_posix(),
    }.get(entry, entry)
    (stage(root) / ".objects.json").write_text(json.dumps([entry, 7]), encoding="utf-8")
    assert run(root).outcome == "succeeded"
    assert (root / ".ctstudio" / "outside.txt").exists()
    assert (stage(root) / "course.kcl").exists() and (stage(root) / "posteffect" / "x").exists()


@pytest.mark.parametrize("record", ["not json", '{"keep.brres": 1}'])
def test_a_damaged_record_removes_nothing(root: Path, record: str) -> None:
    stage(root).mkdir(parents=True)
    (stage(root) / "keep.brres").write_bytes(b"x")
    (stage(root) / ".objects.json").write_text(record, encoding="utf-8")
    assert run(root).outcome == "succeeded"
    assert (stage(root) / "keep.brres").exists()


def test_a_copy_that_fails_is_one_clear_error(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    own(root, "pocha.brres")

    def refuse(*_a: object, **_k: object) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(object_files.shutil, "copy2", refuse)
    recorder = Recorder()
    assert run(root, recorder).outcome == "failed"
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    assert failed.message == (
        "Could not copy the object files from files/objects/: Permission denied."
    )
    assert failed.issues[0].code == "OBJECTS_COPY_FAILED"


def test_the_step_reads_the_folder_and_writes_its_record_and_copies(root: Path) -> None:
    node = object_files_step(root)
    assert (node.id, node.inputs, node.outputs) == (
        "stage:objects",
        (root / "files" / "objects",),
        (root / ".ctstudio" / "stage" / ".objects.json",),
    )
    assert (node.tools, node.component) == ((), None)
    own(root, "pocha.brres", "brasd/x/x.brasd", ".notes", "course.kcl")
    assert object_files_step(root).outputs == (
        stage(root) / ".objects.json",
        stage(root) / "brasd" / "x" / "x.brasd",
        stage(root) / "pocha.brres",
    ), "a part's file is refused when the step runs, so it is not an output"


@pytest.mark.parametrize("change", ["deleted", "edited"])
def test_a_copy_changed_in_the_stage_is_copied_again(root: Path, change: str) -> None:
    own(root, *CANNON)
    run(root)
    assert run(root).ran == ()
    copy = stage(root) / "brasd" / "tree_cannon" / "tree_cannon.brasd"
    if change == "deleted":
        copy.unlink()
    else:
        copy.write_bytes(b"edited in the stage")
    assert run(root).ran == ("stage:objects",)
    assert copy.read_bytes() == b"from the user's track"


def test_a_stage_folder_linked_elsewhere_is_never_written_or_emptied(
    root: Path, tmp_path: Path
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "x.brasd").write_bytes(b"not ours")
    stage(root).mkdir(parents=True)
    link_folder(stage(root) / "brasd", elsewhere)
    (stage(root) / ".objects.json").write_text('["brasd/x.brasd"]', encoding="utf-8")
    assert run(root).outcome == "succeeded", "the old record's file is left alone"
    assert (elsewhere / "x.brasd").exists(), "not deleted through the link"
    own(root, "brasd/x.brasd", data=b"new")
    recorder = Recorder()
    try:
        summary: object = run(root, recorder)
    except Exception as exc:  # a crash must fail the assert below, not the test run
        summary = exc
    assert isinstance(summary, BuildSummary) and summary.outcome == "failed", summary
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    assert failed.issues[0].code == "OBJECTS_STAGE_LINKED"
    assert (elsewhere / "x.brasd").read_bytes() == b"not ours"


def test_a_linked_copy_is_replaced_not_written_through(root: Path, tmp_path: Path) -> None:
    """A hard link shares its bytes with the other name: writing into it would change both."""
    outside = tmp_path / "outside.brres"
    outside.write_bytes(b"not ours")
    stage(root).mkdir(parents=True)
    os.link(outside, stage(root) / "pocha.brres")  # needs no special rights, unlike symlinks
    own(root, "pocha.brres")
    assert run(root).outcome == "succeeded"
    assert outside.read_bytes() == b"not ours"
    assert (stage(root) / "pocha.brres").read_bytes() == b"from the user's track"


def _failure(root: Path) -> NodeFailed:
    recorder = Recorder()
    assert run(root, recorder).outcome == "failed"
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    return failed


def test_a_recorded_name_that_is_now_a_folder_is_one_clear_error(root: Path) -> None:
    """P6-GATE S3: removing what a previous run placed fails as an Issue, not a crash."""
    folder = own(root, "pocha.brres")
    run(root)
    (folder / "pocha.brres").unlink()
    (stage(root) / "pocha.brres").unlink()
    (stage(root) / "pocha.brres").mkdir()  # someone made a folder of that name
    (stage(root) / "pocha.brres" / "mine.txt").write_bytes(b"keep me")
    failed = _failure(root)
    assert len(failed.issues) == 1, failed.message  # not an unexpected crash
    issue = failed.issues[0]
    assert (issue.code, issue.component, issue.file) == (
        "OBJECTS_COPY_FAILED",
        "objects",
        stage(root) / "pocha.brres",
    )
    assert failed.message.startswith(
        "Could not remove pocha.brres from .ctstudio/stage/, which an earlier build put there: "
    )
    assert issue.hint == (
        "Close programs using it, or move it out of .ctstudio/stage/ yourself, then build again."
    )
    assert (stage(root) / "pocha.brres" / "mine.txt").read_bytes() == b"keep me"


def test_an_emptied_folder_that_cannot_go_is_one_clear_error(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = own(root, "effect/pocha/rk_pocha.breff")
    run(root)
    (folder / "effect" / "pocha" / "rk_pocha.breff").unlink()

    def busy(self: Path) -> None:
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(object_files.Path, "rmdir", busy)
    failed = _failure(root)
    assert len(failed.issues) == 1, failed.message
    assert failed.issues[0].code == "OBJECTS_COPY_FAILED"
    assert failed.issues[0].file == stage(root) / "effect" / "pocha"
    assert failed.message == (
        "Could not remove effect/pocha from .ctstudio/stage/, which an earlier build put there: "
        "Permission denied."
    )
