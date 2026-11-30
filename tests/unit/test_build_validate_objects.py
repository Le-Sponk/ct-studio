"""HC1 repair: the assemble step's object findings reach issues.json through the validate step.

A placed object whose files the track lacks crashes the game on load (a Maple Treeway cannon
in HC1). The assemble step finds it and hands it over (``objects.HANDOFF``); validate puts it
into the report the Issues panel reads and drops Wiimm's own "Missing file" lines for those
files, which said the same thing less clearly.
"""

from __future__ import annotations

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


def run(root: Path, profile: Profile = "test") -> tuple[BuildSummary, Recorder]:
    recorder = Recorder()
    summary = run_build(
        BuildGraph(root, [validate_step(root, MANIFEST, profile)]),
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
    assert summary.outcome == "succeeded"
    assert summary.issues == kept, "the build output already has them from the assemble step"


def test_without_a_handoff_wiimms_lines_stay(root: Path) -> None:
    run(root)
    assert written(root) == said(
        wiimm_missing("tree_cannon.brres"), wiimm_missing("effect/x/x.breff"), HINT
    )


def test_a_missing_object_fails_a_release_build_on_its_own(root: Path) -> None:
    handed_over(root, CANNON, missing=("tree_cannon.brres",))
    summary, recorder = run(root, "release")
    assert summary.outcome == "failed"
    [failed] = [e for e in recorder.events if isinstance(e, NodeFailed)]
    assert failed.message == "castle_course.szs has 1 error, so this release build stops here."
    assert CANNON not in failed.issues, "said once, by the assemble step"
    assert written(root)[0] == said(CANNON)[0]


def test_a_new_handoff_checks_the_track_again(root: Path) -> None:
    handed_over(root)
    assert run(root)[0].ran == ("validate",)
    assert run(root)[0].ran == ()
    handed_over(root, CANNON, missing=("tree_cannon.brres",))
    assert run(root)[0].ran == ("validate",)
    assert written(root)[0] == said(CANNON)[0]
