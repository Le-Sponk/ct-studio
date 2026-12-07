"""P6-T01c: a bridge job launched from core (``run_job``) in the chosen Blender
(``tool_paths.BLENDER_SERIES``), end to end.

The project folder has a non-ASCII name; Wiimm's tools and ABMatt are found the way the app
finds them (``bridge_tool_dirs``), not passed in.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from ctstudio.core.bridge.job import ExportRequest, Job
from ctstudio.core.bridge.run import BridgeRunError, bridge_tool_dirs, run_job

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tool_paths  # type: ignore[reportMissingImports] - scripts path inserted above

REPO = Path(__file__).resolve().parents[2]
ADDON = REPO / "vendor" / "blender-mkw-utilities"
FIXTURES = REPO / "tests" / "fixtures" / "generated"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(600),
    pytest.mark.skipif(
        not tool_paths.BLENDER.is_file(),
        reason=f"local Blender {tool_paths.BLENDER_SERIES} not installed",
    ),
    pytest.mark.skipif(not (ADDON / "__init__.py").is_file(), reason="add-on not checked out"),
    pytest.mark.skipif(
        not (FIXTURES / "fixture_track_good.blend").is_file(), reason="fixtures not generated"
    ),
]


def _job(root: Path, *exports: ExportRequest) -> Job:
    project = root / "projet é 日本"
    project.mkdir()
    shutil.copyfile(FIXTURES / "fixture_track_good.blend", project / "course.blend")
    out = project / "exports"
    out.mkdir()
    return Job(project / "course.blend", out, ADDON, "ffa905f", exports)


def test_a_job_runs_end_to_end_and_returns_its_manifest(tmp_path: Path) -> None:
    job = _job(
        tmp_path,
        ExportRequest("kcl", "course.kcl", "KCL"),
        ExportRequest("obj", "collision.obj", "KCL"),
    )
    assert any((d / tool_paths.WSZST.name).is_file() for d in bridge_tool_dirs())
    manifest = run_job(job, executable=tool_paths.BLENDER, timeout=300)
    assert [(e.kind, e.file, e.objects) for e in manifest.exports] == [
        ("kcl", "course.kcl", 5),
        ("obj", "collision.obj", 5),
    ]
    assert (
        manifest.blender_version.startswith(tool_paths.BLENDER_SERIES)
        and manifest.addon_commit == "ffa905f"
    )
    assert all(e.triangles > 0 for e in manifest.exports)
    assert (job.out_dir / "course.kcl").stat().st_size > 0
    assert (job.out_dir / "collision.obj").stat().st_size > 0
    assert not (job.out_dir / "error.json").exists()


def test_a_stopped_job_raises_the_typed_failure(tmp_path: Path) -> None:
    job = _job(tmp_path, ExportRequest("dae", "course.dae", "Nope"))
    try:
        run_job(job, executable=tool_paths.BLENDER, timeout=300)
        error: object = None
    except BridgeRunError as exc:
        error = exc
    assert isinstance(error, BridgeRunError) and error.failure is not None
    assert (error.failure.stage, error.failure.kind, error.exit_code) == ("export", "dae", 3)
    assert error.user_message == (
        "The Collada export failed: the .blend has no collection named 'Nope'."
    )
    assert not (job.out_dir / "export_manifest.json").exists()
