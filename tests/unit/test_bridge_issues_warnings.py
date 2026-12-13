"""P6-T04a: a finished Blender export's warnings, and Blender versions CT Studio supports.

Over the recorded real manifests (``tests/fakes/recordings/blender/5.2.2/manifest-*.json``,
``scripts/record_bridge_failures.py``) and the recorded add-on failure with other versions.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from bridge_issue_recordings import BLEND, PARTS, SOURCE, issues_of, manifest, recorded, stopped

from ctstudio.core.bridge.issues import run_issues
from ctstudio.core.bridge.result import ExportManifest
from ctstudio.core.validation.issues import Issue

_VERSION_HINT = "Install Blender 5.2 LTS and set its path on the Tools page, then build again."
_WARNING_HINT = (
    "The export finished; if the result looks wrong, check what the warning names in the .blend."
)


def warnings_of(made: ExportManifest) -> tuple[Issue, ...]:
    try:
        return run_issues(made, parts=PARTS, source=SOURCE)
    except Exception as exc:  # a crash of the mapping is a failed assertion
        raise AssertionError(f"the mapping raised {exc!r}") from exc


def test_an_add_on_warning_becomes_a_warning_about_its_part() -> None:
    assert warnings_of(manifest("texture-clash")) == (
        Issue(
            "warning",
            "course_model",
            "BLENDER_ADDON_WARNING",
            "While exporting course.dae, the add-on warned: Renamed to avoid a texture name "
            "clash: road_1.png.",
            _WARNING_HINT,
            SOURCE,
        ),
    )


def test_the_kcl_exports_own_count_of_meshes_without_a_flag_is_left_out() -> None:
    """It counts every mesh outside the collision collection too (BRIDGE.md); the bridge's own
    list of the collection's unflagged meshes takes its place (P6-T04b)."""
    made = manifest("unflagged")
    assert made.exports[0].warnings[0].startswith("6 object(s) skipped - no KCL flag in name")
    assert [i.code for i in warnings_of(made)] == ["BLENDER_KCL_UNFLAGGED"]


def test_warnings_of_the_run_and_of_unknown_files_concern_the_whole_step() -> None:
    clash = manifest("texture-clash")
    other = replace(clash.exports[0], file="other.dae", warnings=("Odd thing!",))
    made = replace(clash, exports=(other,), warnings=("Something to know",))
    found = warnings_of(made)
    assert [(i.component, i.message) for i in found] == [
        (SOURCE, "While exporting from Blender, the add-on warned: Something to know."),
        (SOURCE, "While exporting other.dae, the add-on warned: Odd thing!"),
    ]
    assert {(i.severity, i.code, i.hint) for i in found} == {
        ("warning", "BLENDER_ADDON_WARNING", _WARNING_HINT)
    }


def test_a_kcl_skip_count_is_only_left_out_of_the_kcl_export() -> None:
    clash = manifest("texture-clash")
    text = "6 object(s) skipped - no KCL flag in name (e.g. 'road_F0000')."
    made = replace(clash, exports=(replace(clash.exports[0], warnings=(text,)),))
    assert [i.message for i in warnings_of(made)] == [
        f"While exporting course.dae, the add-on warned: {text}"
    ]


@pytest.mark.parametrize("version", ["4.5.0", "4.5.3 LTS", "5.0.1", "5.2.2 LTS", "5.9"])
def test_supported_blenders_get_no_version_issue(version: str) -> None:
    made = replace(manifest("unflagged"), blender_version=version)
    assert [i.code for i in warnings_of(made)] == ["BLENDER_KCL_UNFLAGGED"]
    failure = replace(recorded("addon-broken"), blender_version=version)
    assert [i.code for i in issues_of(stopped(failure))] == ["BLENDER_ADDON_FAILED"]


@pytest.mark.parametrize("version", ["", "unknown", "five", None])
def test_a_version_that_cannot_be_read_is_not_judged(version: str | None) -> None:
    failure = replace(recorded("addon-broken"), blender_version=version)
    assert [i.code for i in issues_of(stopped(failure))] == ["BLENDER_ADDON_FAILED"]


_OLD = "is older than CT Studio supports (4.5 or newer; 5.2 is recommended)."
_NEW = "is newer than CT Studio has been tested with (up to 5.x; 5.2 is recommended)."


@pytest.mark.parametrize(
    ("version", "said"),
    [
        ("4.4.9", _OLD),
        ("4.2.1 LTS", _OLD),
        ("3.6", _OLD),
        ("6.0.0", _NEW),
        ("10.1", _NEW),
    ],
)
def test_an_unsupported_blender_that_failed_is_named_first(version: str, said: str) -> None:
    failure = replace(recorded("addon-broken"), blender_version=version)
    *also, issue = issues_of(stopped(failure))
    assert issue == Issue(
        "error",
        SOURCE,
        "BLENDER_VERSION_UNSUPPORTED",
        f"Blender {version} {said}",
        _VERSION_HINT,
        SOURCE,
    )
    assert [i.code for i in also] == ["BLENDER_ADDON_FAILED"], "the failure itself is kept"


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("tool-missing-kcl", "BLENDER_TOOL_MISSING"),
        ("tool-missing-abmatt", "BLENDER_TOOL_MISSING"),
        ("no-material", "BLENDER_NO_MATERIAL"),
        ("collection-missing", "BLENDER_COLLECTION_MISSING"),  # P6-GATE M1
    ],
)
def test_a_failure_no_blender_version_explains_stays_first_on_an_unsupported_one(
    name: str, code: str
) -> None:
    failure = replace(recorded(name), blender_version="4.2.1 LTS")
    found = issues_of(stopped(failure))
    assert [i.code for i in found] == ["BLENDER_VERSION_UNSUPPORTED", code], "main issue last"
    assert found[0].severity == "error"


def test_an_export_failure_on_an_unsupported_blender_names_the_version_first() -> None:
    failure = replace(
        recorded("collection-missing"),
        message="The KCL export failed: wkclt reported an error.",
        blender_version="6.0.0",
    )
    found = issues_of(stopped(failure))
    assert [i.code for i in found] == ["BLENDER_EXPORT_FAILED", "BLENDER_VERSION_UNSUPPORTED"]


def test_an_unsupported_blender_that_succeeded_is_a_warning() -> None:
    made = replace(manifest("texture-clash"), blender_version="4.2.1 LTS")
    found = warnings_of(made)
    assert found[0] == Issue(
        "warning",
        SOURCE,
        "BLENDER_VERSION_UNSUPPORTED",
        f"Blender 4.2.1 LTS {_OLD}",
        _VERSION_HINT,
        SOURCE,
    )
    assert [i.code for i in found[1:]] == ["BLENDER_ADDON_WARNING"]


@pytest.mark.parametrize("blank", ["", "   ", "\n"])
def test_a_blank_add_on_warning_is_left_out(blank: str) -> None:
    clash = manifest("texture-clash")
    export = replace(clash.exports[0], warnings=(blank, *clash.exports[0].warnings))
    made = replace(clash, exports=(export,), warnings=(blank,))
    assert [i.code for i in warnings_of(made)] == ["BLENDER_ADDON_WARNING"]


def test_the_blend_is_only_named_when_blender_could_not_open_it() -> None:
    assert BLEND == Path("/project/course.blend")
    assert all(i.file is None for i in issues_of(stopped(recorded("no-material"))))
