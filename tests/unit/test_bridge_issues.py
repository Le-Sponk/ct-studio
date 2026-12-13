"""P6-T04a: what a stopped Blender export becomes as Issues, from recorded real runs.

The recordings (``tests/fakes/recordings/blender/5.2.2/``) are what real Blender 5.2 left for
deliberately broken projects (``scripts/record_bridge_failures.py`` on the fixtures from
``scripts/fixtures/make_broken_blends.py``). Shapes this machine cannot produce (Linux
wording, other Blender versions) are made from them by hand.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from bridge_issue_recordings import BLEND, PARTS, RECORDED, SOURCE, issues_of, recorded, stopped

from ctstudio.core.bridge.issues import failure_issues
from ctstudio.core.bridge.result import BridgeFailure, Stage
from ctstudio.core.bridge.run import BridgeRunError
from ctstudio.core.tools.blender import BlenderError
from ctstudio.core.validation.issues import Issue

_RUN_HINT = "Build again. If it happens again, use Copy details and report it."
_EXPORT_HINT = "Fix what the message names in the .blend or the export settings, then build again."


def only_for(error: BridgeRunError | BlenderError, blend: Path) -> Issue:
    found = issues_of(error, blend)
    assert len(found) == 1, found
    return found[0]


def only(error: BridgeRunError | BlenderError) -> Issue:
    return only_for(error, BLEND)


@pytest.mark.parametrize(
    ("name", "part", "tool", "product"),
    [
        ("tool-missing-kcl", "kcl", "wkclt", "Wiimms SZS Tools"),
        ("tool-missing-abmatt", "minimap", "abmatt", "ABMatt"),
    ],
)
def test_a_tool_blender_could_not_start_is_named_with_where_to_set_it(
    name: str, part: str, tool: str, product: str
) -> None:
    what = {"kcl": "collision", "minimap": "minimap"}[part]
    assert only(stopped(recorded(name))) == Issue(
        "error",
        part,
        "BLENDER_TOOL_MISSING",
        f"Blender could not start {tool}, which the {what} export needs.",
        f"The add-on looks for a program named {tool} in the {product} folder set on the "
        f"Tools page. Check that the folder has {tool} in it (install {product} again if not), "
        "then build again.",
        SOURCE,
    )


@pytest.mark.parametrize(
    "said",
    [
        "[Errno 2] No such file or directory: 'wkclt'",
        "[Errno 2] Datei oder Verzeichnis nicht gefunden: 'wkclt'",  # LANG=de_DE
        "[Errno 2] No such file or directory: '/opt/wiimm/bin/wkclt'",
        "[WinError 2] Das System kann die angegebene Datei nicht finden",  # German Windows
    ],
)
def test_other_wordings_of_a_missing_wkclt_are_recognised(said: str) -> None:
    failure = replace(
        recorded("tool-missing-kcl"),
        message=f"The KCL export failed: {said}.",
        reports=(f"KCL export failed: {said}",),
    )
    assert only(stopped(failure)).code == "BLENDER_TOOL_MISSING"


@pytest.mark.parametrize(
    "message",
    [
        "The KCL export failed: [Errno 2] No such file or directory: 'C:/p/course.kcl1.obj'.",
        "The KCL export failed: [Errno 2] No such file or directory: '/tmp/wkclt_out.kcl'.",
        "The KCL export failed: [Errno 2] No such file or directory: '/opt/notwkclt'.",
        "The KCL export failed: wkclt: ERROR #50 [CANT_OPEN] Can't open file: x.obj.",
        # the add-on removing its temporary .obj, or a missing input: Windows names the file
        "The KCL export failed: [WinError 2] The system cannot find the file specified: "
        "'C:\\Users\\a\\p\\course.kcl1733.obj'.",
    ],
)
def test_other_kcl_failures_are_not_blamed_on_a_missing_tool(message: str) -> None:
    failure = replace(recorded("tool-missing-kcl"), message=message, reports=())
    assert only(stopped(failure)).code == "BLENDER_EXPORT_FAILED"


def test_an_older_error_file_without_the_export_file_names_the_export_kind() -> None:
    failure = replace(recorded("tool-missing-kcl"), file=None)
    issue = only(stopped(failure))
    assert (issue.code, issue.component) == ("BLENDER_TOOL_MISSING", SOURCE)
    assert issue.message == "Blender could not start wkclt, which the KCL export needs."


def test_an_export_file_of_no_part_is_named_by_its_file() -> None:
    failure = replace(recorded("tool-missing-kcl"), file="sky.kcl")
    issue = only(stopped(failure))
    assert issue.message == "Blender could not start wkclt, which the sky.kcl export needs."


def test_a_missing_tool_is_only_looked_for_in_exports_that_start_one() -> None:
    failure = replace(
        recorded("tool-missing-kcl"), kind="dae", file="course.dae", reports=()
    )  # the Collada export starts no tool
    issue = only(stopped(failure))
    assert (issue.code, issue.component) == ("BLENDER_EXPORT_FAILED", "course_model")


def test_meshes_without_a_material_are_named() -> None:
    assert only(stopped(recorded("no-material"))) == Issue(
        "error",
        "minimap",
        "BLENDER_NO_MATERIAL",
        "Every mesh of the minimap needs a material, but these have none: map_bare.",
        "Give each of them a material in Blender (any material will do), then build again.",
        SOURCE,
    )


@pytest.mark.parametrize(
    ("reports", "named"),
    [
        (
            ("ABMatt requires every exported mesh to have a material. Missing on: a, b, c, d, "
             "e...",),
            ": a, b, c, d, e and more.",
        ),
        ((), "."),
    ],
)  # fmt: skip
def test_meshes_without_a_material_are_named_as_far_as_the_add_on_names_them(
    reports: tuple[str, ...], named: str
) -> None:
    failure = replace(recorded("no-material"), reports=reports)
    issue = only(stopped(failure))
    assert issue.code == "BLENDER_NO_MATERIAL"
    start = "Every mesh of the minimap needs a material, but "
    end = "these have none" if reports else "some have none"
    assert issue.message == start + end + named


_COLLECTION_HINT = (
    "Choose the right collection in Project → Blender collections… (Review mapping… on the "
    "Blender source card), then build again."
)
_DEFAULTS = " CT Studio used the default collection names because the mapping was never reviewed."
_NEEDS = "The collision export needs the collection 'Collision', which the .blend does not have."


def test_a_missing_collection_says_where_to_choose_one() -> None:
    """P6-GATE M1: the cure is choosing a collection in CT Studio, not editing the .blend."""
    failure = recorded("collection-missing")
    assert (
        failure.message == "The KCL export failed: the .blend has no collection named 'Collision'."
    )
    assert only(stopped(failure)) == Issue(
        "error", "kcl", "BLENDER_COLLECTION_MISSING", _NEEDS, _COLLECTION_HINT, SOURCE
    )


def test_an_unreviewed_mapping_says_the_names_were_the_defaults() -> None:
    error = stopped(recorded("collection-missing"))
    try:
        issue, also = failure_issues(error, parts=PARTS, source=SOURCE, blend=BLEND, reviewed=False)
    except Exception as exc:  # a crash of the mapping is a failed assertion
        raise AssertionError(f"the mapping raised {exc!r}") from exc
    assert (issue.code, issue.message, issue.hint, also) == (
        "BLENDER_COLLECTION_MISSING",
        _NEEDS + _DEFAULTS,
        _COLLECTION_HINT,
        (),
    )


def test_a_collection_without_visible_meshes_says_where_to_choose_another() -> None:
    message = "The Collada export failed: the collection 'Course' has no visible meshes."
    failure = replace(recorded("collection-missing"), message=message, file="course.dae")
    assert only(stopped(failure)) == Issue(
        "error",
        "course_model",
        "BLENDER_COLLECTION_MISSING",
        "The collection 'Course' of the course model has no mesh an export can use: hidden "
        "meshes and meshes only in excluded collections do not count.",
        _COLLECTION_HINT,
        SOURCE,
    )


def test_a_collection_name_with_an_apostrophe_is_named_whole() -> None:
    message = """The KCL export failed: the .blend has no collection named "Bob's road"."""
    issue = only(stopped(replace(recorded("collection-missing"), message=message)))
    assert issue.code == "BLENDER_COLLECTION_MISSING"
    assert issue.message.startswith("The collision export needs the collection 'Bob's road',")


def test_any_other_export_failure_keeps_the_bridges_own_sentence() -> None:
    message = "The KCL export failed: wkclt reported an error about 'Collision'."
    failure = replace(recorded("collection-missing"), message=message)
    assert only(stopped(failure)) == Issue(
        "error", "kcl", "BLENDER_EXPORT_FAILED", message, _EXPORT_HINT, SOURCE
    )


def test_an_export_file_no_part_writes_is_reported_for_the_whole_step() -> None:
    failure = replace(recorded("collection-missing"), file="other.kcl")
    assert only(stopped(failure)).component == SOURCE


def test_an_add_on_that_would_not_load_says_what_to_check() -> None:
    failure = recorded("addon-broken")
    assert failure.message.startswith("The Blender add-on could not be loaded from <project>")
    assert only(stopped(failure)) == Issue(
        "error",
        SOURCE,
        "BLENDER_ADDON_FAILED",
        failure.message,
        "Check that the add-on folder is complete (in a source checkout run `git submodule "
        "update --init`) and that Blender is 4.5 or newer (5.2 is recommended), then build "
        "again. Copy details shows Blender's error.",
        SOURCE,
    )


def _blender_error(name: str) -> BlenderError:
    data = json.loads((RECORDED / f"blender-error-{name}.json").read_text(encoding="utf-8"))
    reason = str(data["message"]).split(": ", 1)[1]
    return BlenderError(Path("run_job.py"), reason, exit_code=data["exit_code"], details="x")


def test_a_blend_blender_cannot_open_is_named() -> None:
    assert only(_blender_error("blend-damaged")) == Issue(
        "error",
        SOURCE,
        "BLENDER_RUN_FAILED",
        "Blender could not open the .blend file: it may be damaged, or saved by a newer Blender.",
        "Open it in Blender to check. If it does not open, use a backup (the .blend1 file "
        "beside it), then build again.",
        SOURCE,
        BLEND,
    )


@pytest.mark.parametrize(
    ("code", "reason"),
    [(113, "ValueError: bad"), (113, "OSError: could not open x.png"), (-9, "blender exited -9")],
    ids=["exit-code", "script-error-not-the-blend", "killed"],
)
def test_blender_stopping_for_another_reason_says_to_try_again(code: int, reason: str) -> None:
    error = BlenderError(Path("run_job.py"), reason, exit_code=code)
    assert only(error) == Issue(
        "error",
        SOURCE,
        "BLENDER_RUN_FAILED",
        f"Blender stopped before the export finished (exit code {code}).",
        _RUN_HINT,
        SOURCE,
    )


@pytest.mark.parametrize(
    "reason", ["course.blend1 is not a .blend file", "course.blend1 not found"]
)
def test_a_source_blender_refused_before_starting_is_named_with_where_to_choose_it(
    reason: str,
) -> None:
    """``run_script`` checks the .blend before starting Blender (no exit code, no details)."""
    blend = Path("/project/course.blend1")
    issue = only_for(BlenderError(Path("run_job.py"), reason), blend)
    assert issue == Issue(
        "error",
        SOURCE,
        "BLENDER_RUN_FAILED",
        f"Blender could not run run_job.py: {reason}",
        "Choose the track's .blend file in Project details, then build again.",
        SOURCE,
        blend,
    )


def test_ct_studios_own_script_refused_before_starting_keeps_the_reason() -> None:
    issue = only(BlenderError(Path("run_job.py"), "script not found"))
    assert (issue.code, issue.file, issue.hint) == ("BLENDER_RUN_FAILED", None, _RUN_HINT)
    assert issue.message == "Blender could not run run_job.py: script not found"


@pytest.mark.parametrize("stage", ["job", "blend", "preview"])
def test_a_run_stopped_on_ct_studios_own_side_keeps_the_bridges_sentence(stage: Stage) -> None:
    failure = BridgeFailure(stage, "The preview mesh could not be written: bad.")
    issue = only(stopped(failure))
    assert (issue.code, issue.component, issue.file) == ("BLENDER_RUN_FAILED", SOURCE, None)
    assert (issue.message, issue.hint) == (failure.message, _RUN_HINT)


def test_a_run_that_left_no_readable_result_keeps_its_message() -> None:
    error = BridgeRunError("No manifest.", hint="Try again.", exit_code=0)
    issue = only(error)
    assert (issue.severity, issue.code, issue.component) == ("error", "BLENDER_RUN_FAILED", SOURCE)
    assert (issue.message, issue.hint) == ("No manifest.", _RUN_HINT)
