"""P7-T05c: the course model card's summary, read from the staged model and the build cache
(``build.model_summary``): only a model CT Studio made, with the current settings."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from blender_export_fake import changed, project
from brres_build import Mat, Mdl, Tex, build

from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.model_summary import PART, STEP, ModelSummary, course_model_summary
from ctstudio.core.build.node import BuildContext, Node, NodeResult
from ctstudio.core.components import state
from ctstudio.core.components.status import settings_key
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.validation.issues import Issue

ARCHIVE, _AT = build(
    [
        Mdl("course", (Mat("road"), Mat("grass")), facepoints=300),
        Mdl("extra", (Mat("sign"),), facepoints=45),
    ],
    [Tex("road"), Tex("grass"), Tex("sign"), Tex("sky")],
)
NOTE = Issue(
    "warning", "course_model", "PICTURE_CONVERTED", "fence.jpg became a PNG.", None, "stage"
)


def staged(root: Path, data: bytes) -> Path:
    path = root / ".ctstudio" / "stage" / "course_model.brres"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def made(root: Path, manifest: Manifest, data: bytes) -> Path:
    """What a build that made the course model with ``manifest`` leaves in state.json."""
    path = staged(root, data)
    record = state.record(root, settings_key(manifest, PART), (path,), ())
    state.save_state(root, state.ProjectState({PART: record}))
    return path


def nothing(_ctx: BuildContext) -> NodeResult:
    return NodeResult()


def ran(root: Path, *issues: Issue) -> None:
    """What the build runner keeps after ``stage:course_model`` ran with ``issues``."""

    def run(_ctx: BuildContext) -> NodeResult:
        return NodeResult()

    out = root / "out.brres"
    out.write_bytes(b"made")
    node = Node(STEP, (), (out,), {}, (), frozenset(), 1, run)
    cache = BuildCache.load(root)
    cache.store(node, cache.check(node, {}), issues)
    cache.save()


def test_counts_size_and_the_steps_warnings(tmp_path: Path) -> None:
    manifest = project(tmp_path)
    made(tmp_path, manifest, ARCHIVE)
    ran(tmp_path, NOTE)
    assert course_model_summary(tmp_path, manifest) == ModelSummary(
        len(ARCHIVE), 3, 4, 345, (NOTE,)
    )


def test_no_summary_unless_ct_studio_made_it(tmp_path: Path) -> None:
    manifest = project(tmp_path)
    assert course_model_summary(tmp_path, manifest) is None  # not made yet
    staged(tmp_path, ARCHIVE)
    assert course_model_summary(tmp_path, manifest) is None  # no record of making it
    made(tmp_path, manifest, ARCHIVE)
    manual = changed(manifest, course_model={"mode": "manual", "file": "files/m.brres"})
    assert course_model_summary(tmp_path, manual) is None  # the user's own file


def test_a_manual_file_left_staged_is_not_shown_in_auto(tmp_path: Path) -> None:
    auto = project(tmp_path)
    manual = changed(auto, course_model={"mode": "manual", "file": "files/m.brres"})
    made(tmp_path, manual, ARCHIVE)  # staged by a manual-mode build
    assert course_model_summary(tmp_path, auto) is None
    assert course_model_summary(tmp_path, manual) is None  # still the user's own file
    made(tmp_path, auto, ARCHIVE)
    assert course_model_summary(tmp_path, auto) is not None


def test_changed_settings_or_file_hide_the_old_counts(tmp_path: Path) -> None:
    manifest = project(tmp_path)
    path = made(tmp_path, manifest, ARCHIVE)
    redone = changed(manifest, course_model={"mode": "auto", "extra": {"scale": 2}})
    assert settings_key(redone, PART) != settings_key(manifest, PART)
    assert course_model_summary(tmp_path, redone) is None  # made with other settings
    path.write_bytes(ARCHIVE[:-1] + b"\x01")  # edited by hand since
    assert course_model_summary(tmp_path, manifest) is None
    path.unlink()
    assert course_model_summary(tmp_path, manifest) is None


def test_an_unreadable_model_shows_its_size_only(tmp_path: Path) -> None:
    manifest = project(tmp_path)
    made(tmp_path, manifest, ARCHIVE[:100])
    assert course_model_summary(tmp_path, manifest) == ModelSummary(100, None, None, None, ())


def test_a_step_that_never_ran_has_no_warnings(tmp_path: Path) -> None:
    assert BuildCache.load(tmp_path).issues(STEP) == ()
    ran(tmp_path)
    assert BuildCache.load(tmp_path).issues(STEP) == ()
    ran(tmp_path, NOTE, dataclasses.replace(NOTE, code="TEXTURE_SIZE"))
    assert [i.code for i in BuildCache.load(tmp_path).issues(STEP)] == [
        "PICTURE_CONVERTED",
        "TEXTURE_SIZE",
    ]


def test_forget_keeps_the_last_warnings_until_the_step_runs(tmp_path: Path) -> None:
    ran(tmp_path, NOTE)
    cache = BuildCache.load(tmp_path)
    cache.invalidate(STEP)  # "Forget" / a forced build: it runs next time
    out = tmp_path / "out.brres"
    node = Node(STEP, (), (out,), {}, (), frozenset(), 1, nothing)
    assert cache.check(node, {}).issues == ()  # it runs: nothing is replayed
    cache.save()
    assert BuildCache.load(tmp_path).issues(STEP) == (NOTE,)
    ran(tmp_path)  # it ran again and noted nothing
    assert BuildCache.load(tmp_path).issues(STEP) == ()
