"""A stand-in for Blender's side of a bridge run, shared by the runner tests."""

from __future__ import annotations

import itertools
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from ctstudio.blender_bridge.runner import BRIDGE_FAILED, Exported, run_job
from ctstudio.core.bridge.job import ExportKind, ExportRequest, Job, write_job
from ctstudio.core.bridge.result import (
    BridgeFailure,
    ExportManifest,
    read_failure,
    read_manifest,
)

OPTIONS: Mapping[ExportKind, frozenset[str]] = {
    "kcl": frozenset({"kclExportUnBeanCorner", "kclExportScale"}),
    "dae": frozenset({"daeExportScale"}),
    "obj": frozenset({"use_normals"}),
    "minimap": frozenset({"exportScale"}),
}


def ok_result(**fields: object) -> dict[str, object]:
    return {"ok": True, "objects": 1, "triangles": 2, "skipped_objects": [], **fields}


def _no_results() -> dict[str, Exported | Exception]:
    return {}


def _no_files() -> list[str]:
    return []


def _no_paths() -> list[Path]:
    return []


@dataclass
class FakeScene:
    """Blender's side of a run: answers from tables and writes each export's file."""

    opened: Path | None
    results: dict[str, Exported | Exception] = field(default_factory=_no_results)
    addon_error: Exception | None = None
    write_files: bool = True
    exported: list[str] = field(default_factory=_no_files)
    loaded: list[Path] = field(default_factory=_no_paths)

    def opened_blend(self) -> Path | None:
        return self.opened

    def blender_version(self) -> str:
        return "5.2.2"

    def load_addon(self, addon_dir: Path) -> str:
        self.loaded.append(addon_dir)
        if self.addon_error is not None:
            raise self.addon_error
        return "1.12.0"

    def option_names(self, kind: ExportKind) -> frozenset[str]:
        return OPTIONS[kind]

    def export(self, request: ExportRequest, path: Path) -> Exported:
        self.exported.append(request.file)
        outcome = self.results.get(request.file, Exported(ok_result()))
        if isinstance(outcome, Exception):
            raise outcome
        if self.write_files and outcome.result.get("ok") is True:
            path.write_bytes(b"x")
        return outcome


def setup_job(
    tmp_path: Path, *exports: ExportRequest, preview: bool = False
) -> tuple[Path, FakeScene, Job]:
    blend = tmp_path / "course.blend"
    blend.write_bytes(b"BLENDER")
    out = tmp_path / "exports"
    out.mkdir()
    job = Job(blend, out, tmp_path / "addon", "ffa905f", exports or (KCL,), preview)
    return write_job(job), FakeScene(opened=blend), job


def run(job_path: Path, scene: FakeScene) -> int | Exception:
    """The exit code, or what the run raised (asserted, so a crash is caught as a failure)."""
    clock = itertools.count(10.0, 0.5)
    try:
        return run_job(job_path, scene, lambda: next(clock))
    except Exception as exc:
        return exc


def failure_of(job_path: Path, code: int | Exception) -> BridgeFailure:
    assert code == BRIDGE_FAILED
    assert not (job_path.parent / "export_manifest.json").exists()
    assert (job_path.parent / "error.json").is_file(), "no error.json"
    return read_failure(job_path.parent / "error.json")


def manifest_of(job: Job, code: int | Exception) -> ExportManifest:
    assert code == 0
    assert not (job.out_dir / "error.json").exists()
    assert (job.out_dir / "export_manifest.json").is_file(), "no manifest"
    return read_manifest(job.out_dir / "export_manifest.json")


KCL = ExportRequest("kcl", "course.kcl", "KCL", {"kclExportUnBeanCorner": "LOWER"})
DAE = ExportRequest("dae", "course.dae", "Course")
OBJ = ExportRequest("obj", "collision.obj", "KCL")
MAP = ExportRequest("minimap", "map.brres")
