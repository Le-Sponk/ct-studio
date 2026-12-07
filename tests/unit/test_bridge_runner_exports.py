"""Bridge runner (P6-T01b1): turning one export's outcome into a result or a failure."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from bridge_scene_fake import (
    DAE,
    KCL,
    MAP,
    OBJ,
    failure_of,
    manifest_of,
    ok_result,
    run,
    setup_job,
)

from ctstudio.blender_bridge.runner import Exported, guarded_checks
from ctstudio.core.bridge.files import OptionValue
from ctstudio.core.bridge.result import BridgeFailure
from ctstudio.core.bridge.scene_checks import FarObject, SceneChecks


def test_an_option_the_add_on_does_not_have_is_refused_before_exporting(
    tmp_path: Path,
) -> None:
    options: dict[str, OptionValue] = {"daeExportScale": 1.0, "zeta": 1, "alpha": True}
    job_path, scene, _job = setup_job(tmp_path, KCL, replace(DAE, options=options))
    failure = failure_of(job_path, run(job_path, scene))
    assert failure == BridgeFailure(
        "export",
        "The add-on's Collada export has no option named alpha, zeta.",
        "dae",
        file="course.dae",
        blender_version="5.2.2",
    )
    assert scene.exported == ["course.kcl"]


def test_an_export_that_raises_stops_the_run_with_its_traceback(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path, DAE, MAP)
    scene.results = {"course.dae": RuntimeError("context is incorrect")}
    failure = failure_of(job_path, run(job_path, scene))
    assert (failure.stage, failure.kind, failure.file) == ("export", "dae", "course.dae")
    assert failure.blender_version == "5.2.2"
    assert failure.message == "The Collada export failed: context is incorrect."
    assert "RuntimeError: context is incorrect" in failure.details
    assert scene.exported == ["course.dae"]


def test_a_failed_result_is_reported_with_the_add_ons_error_reports(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path, KCL, DAE)
    reports = (
        ("ERROR_INVALID_INPUT", "Could not export. Output file would be empty."),
        ("WARNING", "w"),
        ("ERROR", "second"),
    )
    scene.results = {
        "course.kcl": Exported({"ok": False, "error": "No mesh objects matched"}, reports)
    }
    failure = failure_of(job_path, run(job_path, scene))
    assert failure == BridgeFailure(
        "export",
        "The KCL export failed: No mesh objects matched.",
        "kcl",
        reports=("Could not export. Output file would be empty.", "second"),
        file="course.kcl",
        blender_version="5.2.2",
    )
    assert scene.exported == ["course.kcl"]


@pytest.mark.parametrize("result", [{"ok": False}, {"ok": 1, "error": None}, {}])
def test_a_result_that_is_not_plainly_ok_is_a_failure(
    tmp_path: Path, result: dict[str, object]
) -> None:
    job_path, scene, _job = setup_job(tmp_path)
    scene.results = {"course.kcl": Exported(result)}
    failure = failure_of(job_path, run(job_path, scene))
    assert failure.message == "The KCL export failed: the add-on gave no reason."


def test_success_without_the_file_is_a_failure(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path, MAP)
    scene.write_files = False
    failure = failure_of(job_path, run(job_path, scene))
    assert failure == BridgeFailure(
        "export",
        "The minimap export reported success but wrote no map.brres.",
        "minimap",
        file="map.brres",
        blender_version="5.2.2",
    )


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"objects": "5"}, "the add-on returned '5' for objects"),
        ({"objects": -1}, "the add-on returned -1 for objects"),
        ({"triangles": True}, "the add-on returned True for triangles"),
        ({"triangles": None}, "the add-on returned None for triangles"),
        ({"skipped_objects": "sky"}, "the add-on returned 'sky' for skipped_objects"),
        ({"textures": 3}, "the add-on returned 3 for textures"),
        ({"textures": [None]}, "the add-on returned [None] for textures"),
        ({"skipped_objects": ["a", 3]}, "the add-on returned ['a', 3] for skipped_objects"),
    ],
)
def test_a_result_with_values_of_the_wrong_kind_is_a_failure(
    tmp_path: Path, fields: dict[str, object], reason: str
) -> None:
    job_path, scene, _job = setup_job(tmp_path)
    scene.results = {"course.kcl": Exported(ok_result(**fields))}
    failure = failure_of(job_path, run(job_path, scene))
    assert (failure.stage, failure.kind) == ("export", "kcl")
    assert failure.message == f"The KCL export failed: {reason}."


@pytest.mark.parametrize(
    ("extent", "expected"),
    [
        ([1, 2.5, 3], (1.0, 2.5, 3.0)),
        ((float("-inf"), float("-inf"), float("-inf")), None),
        ([float("nan"), 1, 2], None),
        ([1, 2], None),
        (["a", 1, 2], None),
        ([None, 1, 2], None),
        ([10**400, 1, 2], None),
        (["1", "2", "3"], None),
        ([True, 1, 2], None),
        ((0, 0.0, -1), (0.0, 0.0, -1.0)),
        ("123", None),
        (None, None),
    ],
)
def test_an_extent_is_kept_only_when_it_is_three_finite_numbers(
    tmp_path: Path, extent: object, expected: tuple[float, float, float] | None
) -> None:
    job_path, scene, job = setup_job(tmp_path)
    scene.results = {"course.kcl": Exported(ok_result(extent=extent, method=7))}
    result = manifest_of(job, run(job_path, scene)).exports[0]
    assert (result.extent, result.method) == (expected, None)


def test_the_scenes_checks_of_each_export_reach_the_manifest(tmp_path: Path) -> None:
    job_path, scene, job = setup_job(tmp_path, KCL, DAE)
    found = SceneChecks(far=(FarObject("far_F0000", "x", 140000.0),), unflagged=("rock",))
    scene.results = {"course.kcl": Exported(ok_result(), checks=found)}
    kcl, dae = manifest_of(job, run(job_path, scene)).exports
    assert (kcl.checks, dae.checks) == (found, SceneChecks())


def test_checks_that_raise_leave_the_export_good_and_say_why(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def measure() -> SceneChecks:
        raise ReferenceError("StructRNA of type Mesh has been removed\nmore")

    assert guarded_checks(measure) == SceneChecks(
        unchecked="StructRNA of type Mesh has been removed"
    )
    assert "Traceback (most recent call last):" in capsys.readouterr().err


def test_checks_that_raise_without_text_are_named_by_the_exception() -> None:
    def measure() -> SceneChecks:
        raise KeyError

    assert guarded_checks(measure) == SceneChecks(unchecked="KeyError")


def test_checks_that_succeed_are_returned_as_they_are() -> None:
    found = SceneChecks(no_material=("a",))
    assert guarded_checks(lambda: found) is found


def test_texture_names_that_core_would_refuse_fail_the_export(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path, DAE)
    scene.results = {
        "course.dae": Exported(ok_result(textures=["road.png", "sub/a.png", "a:b.png"]))
    }
    failure = failure_of(job_path, run(job_path, scene))
    assert (failure.stage, failure.kind) == ("export", "dae")
    assert failure.message == (
        "The Collada export failed: the add-on returned texture names that are not plain "
        "file names: 'sub/a.png', 'a:b.png'."
    )


@pytest.mark.parametrize(
    ("error", "message", "details"),
    [
        ("ABMatt was not found. Install it.", "ABMatt was not found. Install it.", ""),
        ("  wkclt failed\nline 2\n", "wkclt failed.", "wkclt failed\nline 2"),
        ("...", "the add-on gave no reason.", ""),
    ],
)
def test_the_add_ons_reason_reads_as_one_sentence(
    tmp_path: Path, error: str, message: str, details: str
) -> None:
    job_path, scene, _job = setup_job(tmp_path, MAP)
    scene.results = {"map.brres": Exported({"ok": False, "error": error})}
    failure = failure_of(job_path, run(job_path, scene))
    assert (failure.message, failure.details) == (f"The minimap export failed: {message}", details)


def test_an_exception_without_text_is_named_by_its_type(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path)
    scene.results = {"course.kcl": RuntimeError()}
    failure = failure_of(job_path, run(job_path, scene))
    assert failure.message == "The KCL export failed: RuntimeError."


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (
            "Error: Python: Traceback (most recent call last):\n  File x, line 3\n"
            "    raise ValueError('bad')\n\nValueError: bad\n\nlocation: <unknown location>:-1\n",
            "ValueError: bad",
        ),
        (
            "Error: Python: Traceback (most recent call last):\n  File x\n",
            "Error: Python: Traceback (most recent call last)",
        ),
        (
            "Error: Python: Traceback (most recent call last):",
            "Error: Python: Traceback (most recent call last)",
        ),
        (
            "Error: Python: Traceback (most recent call last):\n  File a\nKeyError: 'x'\n\n"
            "During handling of the above exception, another exception occurred:\n\n"
            "Traceback (most recent call last):\n  File b\nOSError: disk full\n",
            "OSError: disk full",
        ),
        ("first line\nsecond line", "first line"),
        ("The add-on said:", "The add-on said"),
    ],
)
def test_an_exception_of_several_lines_gives_the_line_that_names_it(
    tmp_path: Path, error: str, reason: str
) -> None:
    job_path, scene, _job = setup_job(tmp_path, OBJ)
    scene.results = {"collision.obj": RuntimeError(error)}
    failure = failure_of(job_path, run(job_path, scene))
    assert failure.message == f"The OBJ export failed: {reason}."
    assert error in failure.details
