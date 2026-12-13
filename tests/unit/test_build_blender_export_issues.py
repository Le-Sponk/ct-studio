"""P6-T04a: the ``blender_export`` step reports what stopped Blender as Issues.

A stand-in for ``run_script`` leaves what real Blender left for a deliberately broken project
(the recordings in ``tests/fakes/recordings/blender/5.2.2/``, see
``bridge_issue_recordings.py``): the recorded ``error.json`` with the bridge's exit code 3, or
the recorded manifest.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest
from blender_export_fake import addon, changed, project, tools
from bridge_issue_recordings import RECORDED

from ctstudio.core.bridge import run as bridge_run
from ctstudio.core.bridge.job import read_job
from ctstudio.core.build import folder_swap
from ctstudio.core.build.blender_export import blender_export_step
from ctstudio.core.build.node import BuildContext, NodeResult, StepFailed
from ctstudio.core.errors import ToolTimedOut
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.tools.blender import BlenderError
from ctstudio.core.tools.process import CancelToken, RunResult
from ctstudio.core.validation.issues import Issue


class RecordedBlender:
    """Leaves ``document`` in the job's folder as Blender's bridge run would."""

    def __init__(self, name: str) -> None:
        self.name = name
        path = RECORDED / f"{name}.json"
        self.document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))

    def __call__(
        self, blend: Path | None, script: Path, args: Sequence[str] = (), **_: object
    ) -> RunResult:
        job = read_job(Path(args[0]))
        text = json.dumps(self.document)
        if self.name.startswith("blender-error-"):
            reason = str(self.document["message"]).split(": ", 1)[1]
            raise BlenderError(script, reason, exit_code=self.document["exit_code"])
        if self.name.startswith("error-"):
            (job.out_dir / "error.json").write_text(text, encoding="utf-8")
            raise BlenderError(script, "the bridge stopped", exit_code=3, details="Blender log")
        for request in job.exports:
            (job.out_dir / request.file).write_bytes(b"export")
        (job.out_dir / "export_manifest.json").write_text(text, encoding="utf-8")
        return RunResult(0, 0.1, "", "", None)


def _project(tmp_path: Path) -> tuple[Path, Manifest]:
    root = tmp_path / "Pistë"
    root.mkdir()
    manifest = changed(project(root), {"minimap": "Map"}, minimap={"source": "blender"})
    exports = root / ".ctstudio" / "exports"
    exports.mkdir(parents=True)
    (exports / "old.dae").write_bytes(b"last good export")
    return root, manifest


def _outcome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blender: Callable[..., RunResult]
) -> tuple[Path, NodeResult | Exception]:
    root, manifest = _project(tmp_path)
    monkeypatch.setattr(bridge_run, "run_script", blender)
    node = blender_export_step(root, manifest, addon=addon(tmp_path))
    assert node is not None
    ctx = BuildContext(root, manifest, "test", tools(tmp_path), lambda _line: None, CancelToken())
    try:
        return root, node.run(ctx)
    except Exception as exc:  # what the step raised is asserted on, never a crash
        return root, exc


def _failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blender: RecordedBlender
) -> tuple[Path, StepFailed]:
    return _failed_with(tmp_path, monkeypatch, blender)


def _failed_with(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blender: Callable[..., RunResult]
) -> tuple[Path, StepFailed]:
    root, outcome = _outcome(tmp_path, monkeypatch, blender)
    assert isinstance(outcome, StepFailed), outcome
    exports = root / ".ctstudio" / "exports"
    assert [p.name for p in exports.iterdir()] == ["old.dae"], "the last good export is kept"
    assert sorted(p.name for p in (root / ".ctstudio").iterdir()) == ["exports", "logs"]
    return root, outcome


@pytest.mark.parametrize(
    ("name", "code", "part"),
    [
        ("error-tool-missing-kcl", "BLENDER_TOOL_MISSING", "kcl"),
        ("error-tool-missing-abmatt", "BLENDER_TOOL_MISSING", "minimap"),
        ("error-no-material", "BLENDER_NO_MATERIAL", "minimap"),
        ("error-collection-missing", "BLENDER_COLLECTION_MISSING", "kcl"),
        ("error-addon-broken", "BLENDER_ADDON_FAILED", "blender_export"),
    ],
)
def test_a_stopped_bridge_run_fails_the_step_with_its_issue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, code: str, part: str
) -> None:
    _root, failed = _failed(tmp_path, monkeypatch, RecordedBlender(name))
    assert [(i.severity, i.code, i.component, i.source) for i in failed.issues] == [
        ("error", code, part, "blender_export")
    ]
    assert failed.user_message == failed.issue.message
    assert failed.hint == failed.issue.hint
    reports: list[str] = RecordedBlender(name).document["reports"]
    assert failed.details is not None
    assert all(r in failed.details for r in reports), "Copy details has the add-on's reports"


def test_a_blend_blender_cannot_open_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, failed = _failed(tmp_path, monkeypatch, RecordedBlender("blender-error-blend-damaged"))
    issue = failed.issue
    assert (issue.code, issue.component, issue.file) == (
        "BLENDER_RUN_FAILED",
        "blender_export",
        root / "course.blend",
    )


def test_a_source_refused_before_blender_starts_keeps_the_reason_in_copy_details(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refusing(blend: Path | None, script: Path, *_args: object, **_kw: object) -> RunResult:
        assert blend is not None
        raise BlenderError(script, f"{blend.name} is not a .blend file")  # no exit code

    root, failed = _failed_with(tmp_path, monkeypatch, refusing)
    issue = failed.issue
    assert (issue.code, issue.file) == ("BLENDER_RUN_FAILED", root / "course.blend")
    assert issue.message == "Blender could not run run_job.py: course.blend is not a .blend file"
    assert failed.details == issue.message, "Copy details is never empty"


def test_an_unsupported_blender_is_named_before_the_failure_it_caused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blender = RecordedBlender("error-addon-broken")
    blender.document["blender_version"] = "4.2.1 LTS"
    _root, failed = _failed(tmp_path, monkeypatch, blender)
    assert failed.issue.code == "BLENDER_VERSION_UNSUPPORTED"
    assert [i.code for i in failed.issues] == ["BLENDER_ADDON_FAILED", failed.issue.code]


def test_the_add_ons_warnings_come_with_a_finished_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, outcome = _outcome(tmp_path, monkeypatch, RecordedBlender("manifest-texture-clash"))
    assert isinstance(outcome, NodeResult), outcome
    assert [(i.severity, i.code, i.component) for i in outcome.issues] == [
        ("warning", "BLENDER_ADDON_WARNING", "course_model")
    ]
    assert (root / ".ctstudio" / "exports" / "course.dae").is_file(), "the export was kept"


def test_the_warnings_are_reported_when_the_export_cannot_be_put_in_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(_staged: Path, _target: Path) -> None:
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(folder_swap, "swap_in", refused)
    _root, failed = _failed(tmp_path, monkeypatch, RecordedBlender("manifest-texture-clash"))
    assert [i.code for i in failed.issues] == ["BLENDER_ADDON_WARNING", "EXPORT_WRITE_FAILED"]


def test_a_finished_export_with_only_warnings_returns_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, outcome = _outcome(tmp_path, monkeypatch, RecordedBlender("manifest-unflagged"))
    assert isinstance(outcome, NodeResult), outcome
    assert [(i.severity, i.code) for i in outcome.issues] == [("warning", "BLENDER_KCL_UNFLAGGED")]
    assert (root / ".ctstudio" / "exports" / "course.kcl").is_file(), "the export was kept"


def test_collision_beyond_the_limit_warns_and_keeps_the_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, outcome = _outcome(tmp_path, monkeypatch, RecordedBlender("manifest-too-big"))
    assert isinstance(outcome, NodeResult), outcome
    assert [(i.severity, i.code, i.component) for i in outcome.issues] == [
        ("warning", "BLENDER_TOO_BIG", "kcl")
    ]
    assert (root / ".ctstudio" / "exports" / "course.kcl").is_file(), "the export was kept"


def test_checks_that_could_not_be_made_do_not_fail_a_good_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blender = RecordedBlender("manifest-unflagged")
    blender.document["exports"][0]["checks"] = {"unchecked": "ReferenceError: removed"}
    _root, outcome = _outcome(tmp_path, monkeypatch, blender)
    assert isinstance(outcome, NodeResult), outcome
    assert [(i.severity, i.code) for i in outcome.issues] == [("warning", "BLENDER_CHECK_FAILED")]


def test_the_first_scene_error_is_the_main_issue_and_the_rest_come_with_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _root, failed = _failed(tmp_path, monkeypatch, RecordedBlender("manifest-course-checks"))
    assert failed.issue.code == "BLENDER_IMAGE_MISSING"
    assert [i.code for i in failed.issues] == [
        "BLENDER_NO_MATERIAL",
        "BLENDER_IMAGE_UNSAVED",
        "BLENDER_IMAGE_PACKED",
        "BLENDER_IMAGE_MISSING",
    ]


def test_with_errors_in_two_exports_the_first_exports_error_is_the_main_issue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blender = RecordedBlender("manifest-course-checks")
    course: list[dict[str, Any]] = blender.document["exports"]
    second: dict[str, Any] = {**course[0], "file": "vrcorn_model.dae", "textures": []}
    second.update(texture_sha256={}, checks={"images_missing": ["sky.png"]})
    course.append(second)
    _root, failed = _failed(tmp_path, monkeypatch, blender)
    assert failed.issue.message.endswith(
        "cannot find on disk: grass.png. The exported model "
        "still names it, so building the course model from it "
        "fails."
    )
    assert [i.code for i in failed.issues][-2:] == [
        "BLENDER_IMAGE_MISSING",
        "BLENDER_IMAGE_MISSING",
    ]


def test_a_texture_clash_is_reported_with_the_warnings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blender = RecordedBlender("manifest-texture-clash")
    exports: list[dict[str, Any]] = blender.document["exports"]
    textures: list[str] = exports[0]["textures"]
    sky: dict[str, Any] = {**exports[0], "file": "vrcorn_model.dae", "warnings": []}
    sky["texture_sha256"] = {name: "0" * 64 for name in textures}
    exports.append(sky)
    _root, failed = _failed(tmp_path, monkeypatch, blender)
    assert [i.code for i in failed.issues] == ["BLENDER_ADDON_WARNING", "EXPORT_TEXTURE_CLASH"]


@pytest.mark.parametrize(
    "error", [ToolTimedOut(("blender.exe",), 600, None), OSError(28, "No space left on device")]
)
def test_errors_that_are_not_blenders_pass_through(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def failing(*_args: object, **_kwargs: object) -> RunResult:
        raise error

    _root, outcome = _outcome(tmp_path, monkeypatch, failing)
    assert outcome is error


@pytest.mark.parametrize("reviewed", [False, True])
def test_a_missing_collection_says_whether_the_names_were_the_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reviewed: bool
) -> None:
    """P6-GATE M1: an unreviewed project exports with the default names; the Issue says so."""
    root, manifest = _project(tmp_path)
    manifest = changed(manifest, {"reviewed": reviewed})  # type: ignore[dict-item]
    monkeypatch.setattr(bridge_run, "run_script", RecordedBlender("error-collection-missing"))
    node = blender_export_step(root, manifest, addon=addon(tmp_path))
    assert node is not None
    ctx = BuildContext(root, manifest, "test", tools(tmp_path), lambda _line: None, CancelToken())
    try:
        node.run(ctx)
    except StepFailed as exc:
        failed: object = exc.issue
    else:
        failed = "no failure"
    needs = "The collision export needs the collection 'Collision', which the .blend does not have."
    defaults = (
        " CT Studio used the default collection names because the mapping was never reviewed."
    )
    assert isinstance(failed, Issue)
    assert (failed.code, failed.message) == (
        "BLENDER_COLLECTION_MISSING",
        needs if reviewed else needs + defaults,
    )
