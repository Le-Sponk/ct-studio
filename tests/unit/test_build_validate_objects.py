"""HC1 repair: the assemble step's object findings reach issues.json through the validate step.

A placed object whose files the track lacks crashes the game on load (a Maple Treeway cannon
in HC1). The assemble step finds it and hands it over (``objects.HANDOFF``); validate puts it
into the report the Issues panel reads and drops Wiimm's own "Missing file" lines for those
files, which said the same thing less clearly. Such a track would crash the game, so it stops
every build, test builds and non-strict ones included (HC1: a test build said "Build
succeeded" and the owner played a track CT Studio knew would crash).
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest
from build_runner_helpers import Recorder, make_root

from ctstudio.core.build import objects, validate
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.events import BuildSummary, NodeFailed
from ctstudio.core.build.graph import BuildGraph
from ctstudio.core.build.node import Profile
from ctstudio.core.build.runner import BuildRequest, run_build
from ctstudio.core.build.validate import ISSUES_FILE, validate_step
from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.validation.issues import Issue, issue_from_json

pytestmark = pytest.mark.timeout(60)
MANIFEST = Manifest(project=ProjectInfo(name="T", slot="castle_course"))
FOUND: dict[str, object] = {
    f"sha1_{part}": "c9" for part in ("course", "kcl", "minimap", "vrcorn", "kmp")
}
CANNON = Issue(
    "error",
    "objects",
    "OBJECTS_FILES_MISSING",
    "tree_cannon (object 0x261) needs tree_cannon.brres, which is not in the track.",
    "Put the files in files/objects/.",
    "wkmpt",
)
UNKNOWN = Issue("warning", "objects", "OBJECTS_UNKNOWN", "0x3ff is unknown.", "Check it.", "wkmpt")


def wiimm_missing(name: str) -> Issue:
    return Issue(
        "warning",
        Path(name).stem,
        "WSZST_MISSING_FILE",
        f"Missing file: ./{name}",
        "Add the missing file to the track stage and rebuild.",
        "wszst check",
        Path(name),
    )


HINT = Issue("hint", "kmp", "WSZST_HINT", "KMP defines 1 cannon.", None, "wszst check")


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    project = make_root(tmp_path)
    (project / "build").mkdir()
    (project / "build" / "castle_course.szs").write_bytes(b"Yaz0 built")
    found = [
        wiimm_missing("tree_cannon.brres"),
        wiimm_missing("effect/x/x.breff"),  # no object names it: kept
        HINT,
    ]

    def check(*_a: object, **_k: object) -> list[Issue]:
        return found

    def analyze(*_a: object, **_k: object) -> dict[str, object]:
        return FOUND

    monkeypatch.setattr(validate, "check", check)
    monkeypatch.setattr(validate, "analyze", analyze)
    return project


def handed_over(root: Path, *issues: Issue, missing: tuple[str, ...] = ()) -> None:
    check = objects.ObjectCheck(None, issues, frozenset(missing))
    objects.write_handoff(root, check)


def run(
    root: Path, profile: Profile = "test", strict: bool | None = None
) -> tuple[BuildSummary, Recorder]:
    recorder = Recorder()
    summary = run_build(
        BuildGraph(root, [validate_step(root, MANIFEST, profile, strict)]),
        BuildCache.load(root),
        BuildRequest(MANIFEST, profile, {}, {"wszst": "2.42a"}),
        recorder,
        cancel=CancelToken(),
    )
    return summary, recorder


def written(root: Path) -> list[tuple[str, str]]:
    """What issues.json says, as (code, message): a file in it is stored project-relative."""
    data = json.loads((root / ISSUES_FILE).read_text(encoding="utf-8"))
    return [(i.code, i.message) for i in (issue_from_json(item, root) for item in data["issues"])]


def said(*issues: Issue) -> list[tuple[str, str]]:
    return [(i.code, i.message) for i in issues]


def test_object_findings_join_the_report_and_replace_wiimms_lines(root: Path) -> None:
    handed_over(root, CANNON, UNKNOWN, missing=("tree_cannon.brres",))
    summary, _ = run(root)
    kept = (wiimm_missing("effect/x/x.breff"), HINT)
    assert written(root) == said(CANNON, UNKNOWN, *kept)
    *found, stop = summary.issues
    assert tuple(found) == kept, "the build output already has them from the assemble step"
    assert stop.code == "VALIDATE_OBJECTS_MISSING"


CRASH = (
    "castle_course.szs lacks the files of 1 object it places, so the game would crash when it"
    " loads the track; this build stops here."
)
CRASH_HINT = (
    "Do what each missing-object error in this build's list (and the Issues panel) says,"
    " then build again. The track was still written to the build folder so you can look"
    " inside it, but do not play it."
)


def test_a_missing_object_stops_a_test_build_too(root: Path) -> None:
    handed_over(root, CANNON, missing=("tree_cannon.brres",))
    summary, recorder = run(root)
    assert summary.outcome == "failed" and summary.failed == ("validate",)
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    assert (failed.message, failed.hint) == (CRASH, CRASH_HINT)
    stop = summary.issues[-1]
    assert (stop.severity, stop.code, stop.message, stop.hint) == (
        "error",
        "VALIDATE_OBJECTS_MISSING",
        CRASH,
        CRASH_HINT,
    )
    assert failed.issues == summary.issues
    assert written(root)[0] == said(CANNON)[0], "issues.json is written even when it stops"


def test_a_build_that_is_not_strict_still_stops_and_two_objects_are_plural(root: Path) -> None:
    hana = Issue("error", "objects", "OBJECTS_FILES_MISSING", "hanachan needs x.", "Add.", "wkmpt")
    handed_over(root, CANNON, hana, missing=("tree_cannon.brres",))
    summary, recorder = run(root, "release", strict=False)
    assert summary.outcome == "failed"
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    assert failed.message == CRASH.replace("1 object", "2 objects")


def test_other_object_findings_and_wiimms_own_errors_do_not_stop_a_test_build(
    root: Path,
) -> None:
    other = Issue("error", "kmp", "WSZST_ERROR", "Something Wiimm dislikes.", None, "wszst check")
    library = Issue("warning", "objects", "OBJECTS_LIBRARY_UNUSABLE", "Unusable.", "Fix.", "wszst")
    handed_over(root, UNKNOWN, library)
    validate_check = validate.check
    validate.check = lambda *_a, **_k: [other]  # type: ignore[assignment]
    try:
        summary, _ = run(root)
    finally:
        validate.check = validate_check
    assert summary.outcome == "succeeded" and summary.issues == (other,)


def test_without_a_handoff_wiimms_lines_stay(root: Path) -> None:
    run(root)
    assert written(root) == said(
        wiimm_missing("tree_cannon.brres"), wiimm_missing("effect/x/x.breff"), HINT
    )


def test_a_missing_object_stops_a_release_build_with_the_crash_reason(root: Path) -> None:
    handed_over(root, CANNON, missing=("tree_cannon.brres",))
    summary, recorder = run(root, "release")
    assert summary.outcome == "failed"
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    assert (failed.message, failed.hint) == (CRASH, CRASH_HINT), "a test build would not help"
    assert CANNON not in failed.issues, "said once, by the assemble step"
    assert written(root)[0] == said(CANNON)[0]


def test_a_success_cached_by_the_old_rule_is_checked_again(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    handed_over(root, CANNON, missing=("tree_cannon.brres",))
    old = dataclasses.replace(validate_step(root, MANIFEST, "test"), impl_version=2)
    with monkeypatch.context() as patched:
        patched.setattr(validate, "CRASHES", frozenset[str]())
        before = run_build(
            BuildGraph(root, [old]),
            BuildCache.load(root),
            BuildRequest(MANIFEST, "test", {}, {"wszst": "2.42a"}),
            Recorder(),
            cancel=CancelToken(),
        )
    assert before.outcome == "succeeded", "the old rule let it through"
    summary, _ = run(root)
    assert summary.failed == ("validate",), "an upgraded CT Studio kept the old success"


def test_a_new_handoff_checks_the_track_again(root: Path) -> None:
    handed_over(root)
    assert run(root)[0].ran == ("validate",)
    assert run(root)[0].ran == ()
    handed_over(root, CANNON, missing=("tree_cannon.brres",))
    assert run(root)[0].failed == ("validate",), "checked again, and stopped on the cannon"
    assert written(root)[0] == said(CANNON)[0]
    handed_over(root)
    assert run(root)[0].ran == ("validate",), "a stopped check is not cached as done"
