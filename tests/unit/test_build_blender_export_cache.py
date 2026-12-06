"""P6-T03 acceptance: re-saving an unchanged ``.blend`` exports again, but the steps that read
a part's exported files (``export_files``: its file and textures) are skipped while those
come out the same (stand-in Blender)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from blender_export_fake import VERSIONS, ExportingBlender, addon, project, tools

from ctstudio.core.bridge import run as bridge_run
from ctstudio.core.build.blender_export import blender_export_step, export_file, export_files
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.events import BuildSummary
from ctstudio.core.build.graph import BuildGraph
from ctstudio.core.build.node import BuildContext, Node, NodeResult
from ctstudio.core.build.runner import BuildRequest, run_build
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.tools.process import CancelToken


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> ExportingBlender:
    blender = ExportingBlender(contents={"course.kcl": b"KCL-1", "course.dae": b"DAE-1"})
    monkeypatch.setattr(bridge_run, "run_script", blender)
    return blender


def _copy_step(root: Path, part: str, name: str) -> Node:
    """A downstream step: reads a part's exported files and stages a copy of the main one."""
    source, target = export_file(root, part), root / ".ctstudio" / "stage" / name
    reads = export_files(root, part)  # as planned: the textures the last export wrote

    def run(_ctx: BuildContext) -> NodeResult:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        return NodeResult()

    return Node(f"stage:{part}", reads, (target,), {}, (), frozenset(), 1, run)


def _build(root: Path, manifest: Manifest) -> BuildSummary:
    """Plan afresh (the step reads the last export's image list) and build."""
    export = blender_export_step(root, manifest, addon=addon(root.parent))
    assert export is not None
    steps = [export, _copy_step(root, "kcl", "course.kcl"), _copy_step(root, "course_model", "m")]
    request = BuildRequest(manifest, "test", tools(root.parent), VERSIONS)
    graph = BuildGraph(root, steps)
    assert graph.needs("stage:kcl") == ("blender_export",)
    return run_build(graph, BuildCache.load(root), request, lambda _e: None, cancel=CancelToken())


def _resave(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000))


def test_downstream_steps_skip_while_the_exported_files_are_unchanged(
    tmp_path: Path, fake: ExportingBlender
) -> None:
    root = tmp_path / "Pistë"
    root.mkdir()
    manifest = project(root)
    image = root / "textures" / "road.png"
    image.parent.mkdir()
    image.write_bytes(b"PNG-1")
    fake.images = (str(image),)
    fake.textures = {"course.dae": (image,)}  # copied beside course.dae, named by it
    everything = ("blender_export", "stage:kcl", "stage:course_model")

    first = _build(root, manifest)
    assert (first.outcome, first.ran) == ("succeeded", everything)
    # The export listed an image the step did not know yet, and the course step now reads
    # the texture the export wrote: both run once more.
    learned = _build(root, manifest)
    assert (learned.ran, learned.skipped) == (everything[::2], everything[1:2])
    unchanged = _build(root, manifest)
    assert (unchanged.ran, unchanged.skipped) == ((), everything)
    assert len(fake.calls) == 2

    _resave(root / "course.blend", b"BLENDER-v1 saved again")  # same scene, other bytes
    resaved = _build(root, manifest)
    assert (resaved.ran, resaved.skipped) == (everything[:1], everything[1:])

    fake.contents["course.kcl"] = b"KCL-2 (the collision changed)"
    _resave(root / "course.blend", b"BLENDER-v2 with new collision")
    edited = _build(root, manifest)
    assert (edited.ran, edited.skipped) == (everything[:2], everything[2:])
    assert (root / ".ctstudio/stage/course.kcl").read_bytes() == b"KCL-2 (the collision changed)"

    _resave(image, b"PNG-2 repainted")
    repainted = _build(root, manifest)  # course.dae is the same; its texture is not
    assert (repainted.ran, repainted.skipped) == (everything[::2], everything[1:2])
    assert (root / ".ctstudio/exports/road.png").read_bytes() == b"PNG-2 repainted"
    assert len(fake.calls) == 5
