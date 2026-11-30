"""Bridge runner (P6-T01b1): a whole job inside Blender, with a stand-in scene."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from bridge_scene_fake import (
    DAE,
    KCL,
    MAP,
    OBJ,
    FakeScene,
    failure_of,
    manifest_of,
    ok_result,
    run,
    setup_job,
)

from ctstudio.blender_bridge.runner import USAGE, Exported, main
from ctstudio.core.bridge.result import BridgeFailure, ExportManifest, ExportResult


def test_a_run_writes_a_manifest_built_from_the_add_ons_results(tmp_path: Path) -> None:
    job_path, scene, job = setup_job(tmp_path, KCL, DAE, OBJ, MAP)
    scene.results = {
        "course.kcl": Exported(
            ok_result(
                objects=5, triangles=292, skipped_objects=["sky"], extent=[48000, 48000.0, 5e3]
            ),
            (("WARNING", "5 object(s) skipped"), ("INFO", "done")),
        ),
        "course.dae": Exported(
            ok_result(objects=10, triangles=568, textures=("road.png",), method="builtin")
        ),
        "map.brres": Exported(ok_result(method="fbx_converter", textures=None)),
    }
    assert manifest_of(job, run(job_path, scene)) == ExportManifest(
        blender_version="5.2.2",
        addon_version="1.12.0",
        addon_commit="ffa905f",
        seconds=4.5,
        exports=(
            ExportResult(
                "kcl",
                "course.kcl",
                5,
                292,
                0.5,
                ("sky",),
                (),
                (48000.0, 48000.0, 5000.0),
                warnings=("5 object(s) skipped",),
            ),
            ExportResult(
                "dae", "course.dae", 10, 568, 0.5, textures=("road.png",), method="builtin"
            ),
            ExportResult("obj", "collision.obj", 1, 2, 0.5),
            ExportResult("minimap", "map.brres", 1, 2, 0.5, method="fbx_converter"),
        ),
    )
    assert scene.loaded == [job.addon_dir]
    assert scene.exported == ["course.kcl", "course.dae", "collision.obj", "map.brres"]


def test_a_damaged_job_is_reported_without_running_anything(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path)
    document = json.loads(job_path.read_text(encoding="utf-8"))
    document["exports"] = []
    job_path.write_text(json.dumps(document), encoding="utf-8")
    failure = failure_of(job_path, run(job_path, scene))
    assert failure == BridgeFailure(
        "job",
        "Could not read the Blender export file job.json: 'exports' must name at least one export.",
        details=str(job_path),
    )
    assert scene.loaded == [] and scene.exported == []


def test_a_job_moved_out_of_its_folder_is_refused(tmp_path: Path) -> None:
    job_path, scene, job = setup_job(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    moved = elsewhere / "job.json"
    moved.write_bytes(job_path.read_bytes())
    failure = failure_of(moved, run(moved, scene))
    assert failure.stage == "job"
    assert failure.message == (
        f"The job's output folder {job.out_dir} is not its own folder {elsewhere}."
    )


@pytest.mark.parametrize("opened", [None, "other.blend", "missing.blend"])
def test_a_job_for_another_blend_is_refused(tmp_path: Path, opened: str | None) -> None:
    job_path, scene, job = setup_job(tmp_path)
    scene.opened = None if opened is None else tmp_path / opened
    if opened == "other.blend":
        (tmp_path / opened).write_bytes(b"BLENDER")
    failure = failure_of(job_path, run(job_path, scene))
    shown = "no .blend file" if opened is None else str(tmp_path / opened)
    assert failure == BridgeFailure(
        "blend", f"Blender opened {shown}, but the job is for {job.blend}."
    )
    assert scene.loaded == []


def test_an_add_on_that_will_not_load_stops_the_run(tmp_path: Path) -> None:
    job_path, scene, job = setup_job(tmp_path)
    scene.addon_error = ImportError("No module named 'blender_mkw_utilities'")
    failure = failure_of(job_path, run(job_path, scene))
    assert failure.stage == "addon"
    assert failure.message == (
        f"The Blender add-on could not be loaded from {job.addon_dir}: "
        "No module named 'blender_mkw_utilities'."
    )
    assert "Traceback" in failure.details
    assert scene.exported == []


def test_a_preview_request_is_refused_until_the_preview_exists(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path, KCL, preview=True)
    failure = failure_of(job_path, run(job_path, scene))
    assert failure == BridgeFailure("preview", "The preview mesh is not available yet.")
    assert scene.exported == ["course.kcl"]


@pytest.mark.parametrize(
    "argv",
    [
        ["blender", "-b", "x.blend"],
        ["blender", "--"],
        ["blender", "--", "a/job.json", "b/job.json"],
        ["blender", "--", "a/other.json"],
    ],
)
def test_the_script_needs_exactly_one_job_file(
    tmp_path: Path, argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    scene = FakeScene(opened=None)
    assert main(argv, scene) == USAGE
    assert capsys.readouterr().err == "usage: run_job.py -- <folder>/job.json\n"
    assert scene.loaded == []


def test_the_script_runs_the_job_it_is_given(tmp_path: Path) -> None:
    job_path, scene, job = setup_job(tmp_path)
    code = main(["blender", "-b", str(job.blend), "--", str(job_path)], scene)
    assert manifest_of(job, code).exports[0].file == "course.kcl"


def test_a_blender_version_that_cannot_be_read_is_not_blamed_on_the_add_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    job_path, scene, _job = setup_job(tmp_path)

    def broken() -> str:
        raise AttributeError("bpy.app has no version_string")

    monkeypatch.setattr(scene, "blender_version", broken)
    failure = failure_of(job_path, run(job_path, scene))
    assert (failure.stage, failure.message) == (
        "addon",
        "Blender's version could not be read: bpy.app has no version_string.",
    )
    assert scene.loaded == []


@pytest.mark.parametrize("field_name", ["blend", "out_dir"])
def test_a_path_with_a_nul_character_still_writes_an_error_file(
    tmp_path: Path, field_name: str
) -> None:
    job_path, scene, _job = setup_job(tmp_path)
    document = json.loads(job_path.read_text(encoding="utf-8"))
    document[field_name] += "\x00"
    job_path.write_text(json.dumps(document), encoding="utf-8")
    failure = failure_of(job_path, run(job_path, scene))
    assert failure.stage == {"blend": "blend", "out_dir": "job"}[field_name]
