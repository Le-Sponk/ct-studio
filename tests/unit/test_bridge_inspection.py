"""P6-T02a: the inspection job (``inspection.json``; runner and launcher paths).

The runner uses the stand-in scene of ``bridge_scene_fake``; the launcher replaces Blender at
the adapter as ``test_bridge_run.py`` does. The real run is in
``tests/integration/test_bridge_inspect_blender.py``.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from bridge_scene_fake import FakeScene, failure_of, run
from test_bridge_run import FakeBlender, blender_exit, refusal, stopped

from ctstudio.core.bridge import run as bridge_run
from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.bridge.inspection import (
    CollectionInfo,
    InspectedScene,
    Inspection,
    read_inspection,
    scene_problem,
    write_inspection,
)
from ctstudio.core.bridge.job import Job, read_job, write_job
from ctstudio.core.bridge.run import BridgeRunError, run_inspection, run_job
from ctstudio.core.tools.blender import BlenderError

SCENE = InspectedScene(
    meshes=7,
    flagged=4,
    collections=(
        CollectionInfo("Course", None, 3, 3, 0, ("road", "grass", "tree")),
        CollectionInfo("KCL", None, 3, 2, 2, ("wall",)),
        CollectionInfo("Walls", "KCL", 1, 1, 0, ("wall",)),
        CollectionInfo("Skybox", None, 0, 0, 0),
    ),
)
INSPECTION = Inspection("5.2.2", "1.12.0", "ffa905f", 0.75, SCENE)


def _job(tmp_path: Path, **changes: object) -> Job:
    blend = tmp_path / "course.blend"
    blend.write_bytes(b"BLENDER")
    out = tmp_path / "exports"
    out.mkdir(exist_ok=True)
    job = Job(blend, out, tmp_path / "addon", "ffa905f", (), inspect=True)
    return replace(job, **changes)


def test_an_inspection_reads_back_as_written(tmp_path: Path) -> None:
    path = tmp_path / "inspection.json"
    write_inspection(path, INSPECTION)
    assert read_inspection(path) == INSPECTION
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["collections"][2] == {
        "name": "Walls",
        "parent": "KCL",
        "meshes": 1,
        "visible": 1,
        "flagged": 0,
        "unflagged": ["wall"],
    }


def _collection(index: int, **changes: object) -> InspectedScene:
    collections = list(SCENE.collections)
    collections[index] = replace(collections[index], **changes)
    return replace(SCENE, collections=tuple(collections))


INCONSISTENT: list[tuple[InspectedScene, str]] = [
    (replace(SCENE, flagged=8), "'flagged' must not be more than 'meshes'"),
    (_collection(1, name="Course"), "'collections[1].name' must be a name no other"),
    (_collection(0, name=""), "'collections[0].name' must be a name no other"),
    (_collection(2, parent="Skybox"), "'collections[2].parent' must name a collection listed"),
    (_collection(0, parent="Course"), "'collections[0].parent' must name a collection listed"),
    (_collection(1, visible=4), "'collections[1].visible' must not be more than 'meshes'"),
    (_collection(1, flagged=4), "'collections[1].flagged' must not be more than 'meshes'"),
    (_collection(1, unflagged=()), "'collections[1].unflagged' must name every mesh"),
    (_collection(1, unflagged=("a", "b")), "'collections[1].unflagged' must name every mesh"),
    (
        _collection(0, meshes=8, unflagged=("x",) * 8),
        "'collections[0].meshes' must not be more than the scene's",
    ),
    (
        _collection(2, meshes=4, unflagged=("x",) * 4),
        "'collections[2].meshes' must not be more than its parent's",
    ),
    (
        _collection(2, meshes=3, flagged=3, unflagged=()),
        "'collections[2].flagged' must not be more than its parent's",
    ),
    (replace(SCENE, flagged=1), "'collections[1].flagged' must not be more than the scene's"),
]


@pytest.mark.parametrize(("scene", "problem"), INCONSISTENT)
def test_an_inconsistent_inspection_is_refused(
    tmp_path: Path, scene: InspectedScene, problem: str
) -> None:
    assert (scene_problem(scene) or "").startswith(problem)
    path = tmp_path / "inspection.json"
    write_inspection(path, replace(INSPECTION, scene=scene))
    error = refusal(lambda: read_inspection(path))
    assert type(error) is BridgeFileError
    assert problem in error.user_message


def test_edge_values_are_consistent() -> None:
    assert scene_problem(replace(SCENE, flagged=7)) is None
    assert scene_problem(replace(SCENE, flagged=2)) is None
    assert scene_problem(replace(SCENE, meshes=3, flagged=2)) is None
    assert scene_problem(_collection(1, visible=3, flagged=3, unflagged=())) is None
    assert scene_problem(_collection(2, meshes=3, flagged=2, unflagged=("x",))) is None
    assert scene_problem(InspectedScene(0, 0, ())) is None


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"meshes": -1}, "'meshes' must be a whole number"),
        ({"collections": [{"name": "A"}]}, "'collections[0].meshes' is missing"),
        ({"collections": [{"name": "A", "parent": None, "meshes": 1}]}, "'collections[0].vis"),
        ({"seconds": "1"}, "'seconds' must be a number"),
    ],
)
def test_a_damaged_inspection_file_is_refused(
    tmp_path: Path, change: dict[str, object], problem: str
) -> None:
    path = tmp_path / "inspection.json"
    write_inspection(path, INSPECTION)
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw.update(change)
    path.write_text(json.dumps(raw), encoding="utf-8")
    error = refusal(lambda: read_inspection(path))
    assert type(error) is BridgeFileError
    assert problem in error.user_message


def test_an_inspection_job_reads_back_and_clears_old_results(tmp_path: Path) -> None:
    job = _job(tmp_path)
    write_inspection(job.out_dir / "inspection.json", INSPECTION)  # an older run's
    path = write_job(job)
    assert read_job(path) == job
    assert json.loads(path.read_text(encoding="utf-8"))["inspect"] is True
    assert not (job.out_dir / "inspection.json").exists()


def test_the_runner_writes_the_inspection_and_runs_no_export(tmp_path: Path) -> None:
    job = _job(tmp_path)
    scene = FakeScene(opened=job.blend, inspection=SCENE)
    code = run(write_job(job), scene)
    assert code == 0
    assert read_inspection(job.out_dir / "inspection.json") == replace(INSPECTION, seconds=0.5)
    assert scene.loaded == [job.addon_dir], "the flag rule is the add-on's own"
    assert scene.exported == [] and scene.previewed == []
    assert not (job.out_dir / "export_manifest.json").exists()
    assert not (job.out_dir / "error.json").exists()


@pytest.mark.parametrize(
    ("found", "reason"),
    [
        (LookupError("no scene"), "no scene"),
        (replace(SCENE, flagged=9), "the inspection is inconsistent: 'flagged' must not be"),
    ],
)
def test_an_inspection_that_fails_stops_the_run(
    tmp_path: Path, found: InspectedScene | Exception, reason: str
) -> None:
    job = _job(tmp_path)
    job_path = write_job(job)
    failure = failure_of(job_path, run(job_path, FakeScene(opened=job.blend, inspection=found)))
    assert failure.stage == "inspect"
    assert failure.message.startswith(f"The .blend could not be inspected: {reason}")
    assert not (job.out_dir / "inspection.json").exists()


def test_an_inspection_of_another_blend_is_refused(tmp_path: Path) -> None:
    job = _job(tmp_path)
    job_path = write_job(job)
    failure = failure_of(job_path, run(job_path, FakeScene(opened=tmp_path / "x.blend")))
    assert failure.stage == "blend"


def _inspected(out: Path) -> None:
    write_inspection(out / "inspection.json", INSPECTION)


def test_the_launcher_runs_the_job_and_returns_the_inspection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeBlender(_inspected)
    monkeypatch.setattr(bridge_run, "run_script", fake)
    monkeypatch.setattr(bridge_run, "bridge_tool_dirs", lambda: (tmp_path / "wiimm",))
    job = _job(tmp_path)
    try:
        got = run_inspection(job, executable=tmp_path / "blender.exe", log_path=tmp_path / "b.log")
    except BridgeRunError as exc:  # a refusal is a failed assertion, not a crash
        raise AssertionError(f"no inspection was read: {exc}") from exc
    assert got == INSPECTION
    [call] = fake.calls
    assert call["script"] == bridge_run.RUN_JOB
    assert call["args"] == [str(job.out_dir / "job.json")]
    assert call["tool_dirs"] == (), "an inspection starts no tool"
    assert (call["executable"], call["log_path"]) == (tmp_path / "blender.exe", tmp_path / "b.log")
    assert call["timeout"] == 120
    assert '"inspect": true' in str(call["job"])


def test_an_export_run_refuses_an_inspection_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeBlender(_inspected)
    monkeypatch.setattr(bridge_run, "run_script", fake)
    error = refusal(lambda: run_job(_job(tmp_path), tool_dirs=()))
    assert type(error) is ValueError and fake.calls == []


def test_the_launcher_needs_an_inspection_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeBlender(_inspected)
    monkeypatch.setattr(bridge_run, "run_script", fake)
    error = refusal(lambda: run_inspection(_job(tmp_path, inspect=False)))
    assert type(error) is ValueError and fake.calls == []


@pytest.mark.parametrize("damage", [None, "{}"])
def test_no_readable_inspection_is_a_typed_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, damage: str | None
) -> None:
    def act(out: Path) -> None:
        if damage is not None:
            (out / "inspection.json").write_text(damage, encoding="utf-8")

    monkeypatch.setattr(bridge_run, "run_script", FakeBlender(act))
    error = refusal(lambda: run_inspection(_job(tmp_path)))
    assert type(error) is BridgeRunError
    assert (error.failure, error.exit_code) == (None, 0)
    assert error.user_message == (
        "Blender finished inspecting the .blend without a readable inspection.json."
    )
    assert isinstance(error.__cause__, BridgeFileError)


def test_a_stopped_or_crashed_inspection_is_reported_as_a_run_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bridge_run, "run_script", FakeBlender(stopped))
    error = refusal(lambda: run_inspection(_job(tmp_path)))
    assert type(error) is BridgeRunError and error.failure is not None
    monkeypatch.setattr(bridge_run, "run_script", FakeBlender(blender_exit(1)))
    crashed = refusal(lambda: run_inspection(_job(tmp_path)))
    assert type(crashed) is BlenderError and crashed.exit_code == 1


def test_the_hint_covers_an_inspection_stop() -> None:
    assert bridge_run.FAILURE_HINTS["inspect"] == bridge_run.FAILURE_HINTS["job"]
