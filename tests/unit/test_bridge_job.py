"""Bridge job file (P6-T01a): round trip, refusals when writing and when reading."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from ctstudio.core.bridge.files import BridgeFileError, OptionValue
from ctstudio.core.bridge.job import (
    ExportKind,
    ExportRequest,
    Job,
    JobError,
    job_problem,
    read_job,
    write_job,
)
from ctstudio.core.errors import ProjectError


def _job(tmp_path: Path, *exports: ExportRequest, preview: bool = False) -> Job:
    out = tmp_path / "exports"
    out.mkdir(exist_ok=True)
    return Job(
        blend=tmp_path / "course.blend",
        out_dir=out,
        addon_dir=tmp_path / "addon",
        addon_commit="ffa905f",
        exports=exports,
        preview=preview,
    )


def _refusal(call: Callable[[], object]) -> str | None:
    """The reason a bridge file was refused, or None (asserted, so a lost refusal is caught)."""
    try:
        call()
    except BridgeFileError as exc:
        return exc.reason
    return None


KCL = ExportRequest("kcl", "course.kcl", "KCL", {"kclExportUnBeanCorner": "LOWER"})


def test_a_job_reads_back_exactly_as_written(tmp_path: Path) -> None:
    job = _job(
        tmp_path,
        ExportRequest(
            "kcl",
            "course.kcl",
            "KCL",
            {"kclExportUnBeanCorner": "NONE", "kclExportScale": 100.5, "kclExportDrop": True},
        ),
        ExportRequest("dae", "course_model.dae", None, {"daeExportLowerWallsBy": 30}),
        ExportRequest("obj", "collision.obj"),
        ExportRequest("minimap", "map.brres", "Minimap"),
        preview=True,
    )
    path = write_job(job)
    assert path == job.out_dir / "job.json"
    assert read_job(path) == job


def test_the_job_file_names_its_kind_and_format(tmp_path: Path) -> None:
    path = write_job(_job(tmp_path, KCL))
    document = json.loads(path.read_text(encoding="utf-8"))
    assert (document["schema"], document["version"]) == ("ctstudio-bridge-job", 1)
    assert document["exports"][0] == {
        "kind": "kcl",
        "file": "course.kcl",
        "collection": "KCL",
        "options": {"kclExportUnBeanCorner": "LOWER"},
    }
    assert document["preview"] is False


def _request(
    kind: str = "kcl",
    file: str = "course.kcl",
    collection: str | None = None,
    options: Mapping[str, object] | None = None,
) -> ExportRequest:
    """A request as untyped data might give it (the job refuses what typing would not)."""
    given = cast(Mapping[str, OptionValue], options or {})
    return ExportRequest(cast(ExportKind, kind), file, collection, given)


@pytest.mark.parametrize(
    ("request_", "problem"),
    [
        (_request("fbx", "a.fbx"), "'exports[0].kind' must be one of kcl, dae, obj, minimap"),
        (_request(file="a.dae"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file=""), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file=".kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="a/b.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="a\\b.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="C:b.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (
            _request("minimap", "map.kcl"),
            "'exports[0].file' must be a plain file name ending in .brres",
        ),
        (_request(collection="  "), "'exports[0].collection' must not be blank"),
        (_request(options={"filepath": "x"}), "'exports[0].options.filepath' is set by the bridge"),
        (
            _request(options={"use_selection": True}),
            "'exports[0].options.use_selection' is set by the bridge",
        ),
        (
            _request(options={"a": [1]}),
            "'exports[0].options.a' must be true, false, a number or text",
        ),
        (
            _request(options={"a": float("nan")}),
            "'exports[0].options.a' must be true, false, a number or text",
        ),
        (
            _request(options={"a": None}),
            "'exports[0].options.a' must be true, false, a number or text",
        ),
        (_request(file="CON.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="CONIN$.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="COM¹.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="CON .kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (
            _request(options={"a": 10**400}),
            "'exports[0].options.a' must be true, false, a number or text",
        ),
        (_request(file="nul.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="com1.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="a?.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (
            _request(file="a\x00b.kcl"),
            "'exports[0].file' must be a plain file name ending in .kcl",
        ),
        (
            _request(file="a\nb.kcl"),
            "'exports[0].file' must be a plain file name ending in .kcl",
        ),
        (_request(file=" .kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
        (_request(file="a|b.kcl"), "'exports[0].file' must be a plain file name ending in .kcl"),
    ],
)
def test_writing_refuses_an_export_the_bridge_cannot_run(
    tmp_path: Path, request_: ExportRequest, problem: str
) -> None:
    job = _job(tmp_path, request_)
    assert job_problem(job) == problem
    refused: JobError | None = None
    try:
        write_job(job)
    except JobError as exc:
        refused = exc
    assert refused is not None, "the job was written"
    assert refused.problem == problem
    assert refused.user_message == f"The Blender export request is not valid: {problem}."
    assert not (job.out_dir / "job.json").exists()


def test_writing_refuses_relative_paths_and_an_empty_job(tmp_path: Path) -> None:
    job = _job(tmp_path, KCL)
    assert job_problem(job) is None
    relative_blend = replace(job, blend=Path("course.blend"))
    assert job_problem(relative_blend) == "'blend' must be an absolute path"
    relative_out = replace(job, out_dir=Path("exports"))
    assert job_problem(relative_out) == "'out_dir' must be an absolute path"
    relative_addon = replace(job, addon_dir=Path("addon"))
    assert job_problem(relative_addon) == "'addon_dir' must be an absolute path"
    assert job_problem(replace(job, addon_commit=" ")) == "'addon_commit' must not be blank"
    assert job_problem(_job(tmp_path)) == "'exports' must name at least one export"


def test_two_exports_cannot_share_a_file_name_in_any_letter_case(tmp_path: Path) -> None:
    first, second = _request(file="Course.kcl"), _request(file="course.KCL")
    assert job_problem(_job(tmp_path, first, _request(file="other.kcl"))) is None
    problem = job_problem(_job(tmp_path, first, second))
    assert problem == "'exports[1].file' repeats another export's file name"


def _raw_job(tmp_path: Path, **changes: object) -> Path:
    document: dict[str, object] = {
        "schema": "ctstudio-bridge-job",
        "version": 1,
        "blend": str(tmp_path / "course.blend"),
        "out_dir": str(tmp_path),
        "addon_dir": str(tmp_path / "addon"),
        "addon_commit": "ffa905f",
        "preview": False,
        "inspect": False,
        "exports": [{"kind": "kcl", "file": "course.kcl"}],
    }
    document.update(changes)
    path = tmp_path / "job.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_reading_fills_in_what_an_export_may_leave_out(tmp_path: Path) -> None:
    job = read_job(_raw_job(tmp_path))
    assert job.exports == (ExportRequest("kcl", "course.kcl", None, {}),)


DAMAGED_JOBS: list[tuple[dict[str, object], str]] = [
    ({"inspect": "yes"}, "'inspect' must be true or false"),
    ({"inspect": True}, "'inspect' must not be combined with exports or a preview"),
    (
        {"inspect": True, "exports": [], "preview": True},
        "'inspect' must not be combined with exports or a preview",
    ),
    ({"preview": None}, "'preview' must be true or false"),
    ({"blend": 3}, "'blend' must be text"),
    ({"exports": []}, "'exports' must name at least one export"),
    ({"exports": [{"kind": "kcl"}]}, "'exports[0].file' is missing"),
    (
        {"exports": [{"kind": "kcl", "file": "a.kcl", "options": []}]},
        "'exports[0].options' must be a JSON object",
    ),
    (
        {"exports": [{"kind": "kcl", "file": "a.kcl", "options": {"x": {}}}]},
        "'exports[0].options.x' must be true, false, a number or text",
    ),
    (
        {"exports": [{"kind": "kcl", "file": "a.kcl", "collection": 1}]},
        "'exports[0].collection' must be text",
    ),
    (
        {"exports": [{"kind": "kcl", "file": "../a.kcl"}]},
        "'exports[0].file' must be a plain file name ending in .kcl",
    ),
    ({"blend": "course.blend"}, "'blend' must be an absolute path"),
    (
        {"exports": [{"kind": "fbx", "file": "a.fbx"}]},
        "'exports[0].kind' must be one of kcl, dae, obj, minimap",
    ),
]


@pytest.mark.parametrize(("changes", "reason"), DAMAGED_JOBS)
def test_reading_refuses_a_damaged_job(
    tmp_path: Path, changes: dict[str, object], reason: str
) -> None:
    path = _raw_job(tmp_path, **changes)
    assert _refusal(lambda: read_job(path)) == reason


def test_reading_requires_the_preview_choice(tmp_path: Path) -> None:
    path = _raw_job(tmp_path)
    document = json.loads(path.read_text(encoding="utf-8"))
    del document["preview"]
    path.write_text(json.dumps(document), encoding="utf-8")
    assert _refusal(lambda: read_job(path)) == "'preview' is missing"


def test_writing_a_job_removes_the_previous_runs_results(tmp_path: Path) -> None:
    job = _job(tmp_path, KCL)
    for name in ("export_manifest.json", "error.json"):
        (job.out_dir / name).write_text("{}", encoding="utf-8")
    write_job(job)
    assert sorted(path.name for path in job.out_dir.iterdir()) == ["job.json"]


def test_a_refused_job_leaves_the_previous_results_alone(tmp_path: Path) -> None:
    job = _job(tmp_path, _request(file="bad.dae"))
    (job.out_dir / "export_manifest.json").write_text("{}", encoding="utf-8")
    refused = None
    try:
        write_job(job)
    except JobError as exc:
        refused = exc.problem
    assert refused == "'exports[0].file' must be a plain file name ending in .kcl"
    assert (job.out_dir / "export_manifest.json").exists()


def test_results_that_cannot_be_removed_stop_the_job_with_a_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = _job(tmp_path, KCL)

    def locked(path: Path, missing_ok: bool = False) -> None:
        raise PermissionError(13, "in use", str(path))

    monkeypatch.setattr(Path, "unlink", locked)
    refused: Exception | None = None
    try:
        write_job(job)
    except (ProjectError, OSError) as exc:
        refused = exc
    assert isinstance(refused, ProjectError), refused
    assert refused.user_message == "Could not remove the previous export_manifest.json."
    assert refused.hint == "Close any program using the project's export folder, then try again."
    assert not (job.out_dir / "job.json").exists()
