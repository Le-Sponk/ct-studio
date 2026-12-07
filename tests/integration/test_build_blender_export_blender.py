"""P6-T03: the ``blender_export`` step in the chosen Blender (``tool_paths.BLENDER_SERIES``)
on the fixture track.

A project whose source is a copy of the fixture ``.blend`` (with its textures) is exported by
the build runner; two downstream steps read the exported KCL and course model (with its
textures, ``export_files``). Saving the ``.blend`` again without changes exports again,
while the downstream steps are skipped: the real exports come out byte for byte the same.
A repainted texture reaches the course model's step. Image paths saved Windows-style
(``//textures\\road.png``) are listed as the real files on every system.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from ctstudio.core.bridge.addon import addon_dir
from ctstudio.core.bridge.result import read_manifest
from ctstudio.core.build.blender_export import blender_export_step, export_file, export_files
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.events import BuildSummary
from ctstudio.core.build.graph import BuildGraph
from ctstudio.core.build.node import BuildContext, Node, NodeResult
from ctstudio.core.build.runner import BuildRequest, run_build
from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.core.tools.blender import run_script
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tool_paths  # type: ignore[reportMissingImports] - scripts path inserted above

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "generated"
STEPS = ("blender_export", "stage:kcl", "stage:course_model")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(900),
    pytest.mark.skipif(
        not tool_paths.BLENDER.is_file(),
        reason=f"local Blender {tool_paths.BLENDER_SERIES} not installed",
    ),
    pytest.mark.skipif(not tool_paths.WKCLT.is_file(), reason="Wiimm's tools not installed"),
    pytest.mark.skipif(
        not (addon_dir() / "__init__.py").is_file(), reason="add-on not checked out"
    ),
    pytest.mark.skipif(
        not (FIXTURES / "fixture_track_good.blend").is_file(), reason="fixtures not generated"
    ),
]


def _copy_step(root: Path, part: str) -> Node:
    source = export_file(root, part)
    target = root / ".ctstudio" / "stage" / source.name

    def run(_ctx: BuildContext) -> NodeResult:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        return NodeResult()

    reads = export_files(root, part)
    return Node(f"stage:{part}", reads, (target,), {}, (), frozenset(), 1, run)


def _build(root: Path, manifest: Manifest) -> BuildSummary:
    export = blender_export_step(root, manifest)
    assert export is not None
    graph = BuildGraph(root, [export, _copy_step(root, "kcl"), _copy_step(root, "course_model")])
    tools = {
        "blender": ToolLocation(tool_paths.BLENDER, tool_paths.BLENDER_SERIES, "dev", "direct"),
        "wkclt": ToolLocation(tool_paths.WKCLT, "2.42a", "dev", "direct"),
    }
    request = BuildRequest(
        manifest, "test", tools, {"blender": tool_paths.BLENDER_SERIES, "wkclt": "2.42a"}
    )
    summary = run_build(
        graph, BuildCache.load(root), request, lambda _e: None, cancel=CancelToken()
    )
    assert summary.outcome == "succeeded", summary
    return summary


RESAVE = "import bpy\nbpy.ops.wm.save_mainfile()\n"
# Every image path as a Windows-made .blend stores it, whatever the fixture holds.
BACKSLASHES = (
    "import bpy\n"
    "for image in bpy.data.images:\n"
    "    if image.filepath:\n"
    "        image.filepath = '//textures\\\\' + image.name\n"
    "bpy.ops.wm.save_mainfile()\n"
)
USED = ["fence.png", "grass.png", "road.png", "sky.png", "water.png"]


def _project(tmp_path: Path) -> tuple[Path, Manifest]:
    root = tmp_path / "projet é"
    root.mkdir()
    shutil.copyfile(FIXTURES / "fixture_track_good.blend", root / "course.blend")
    shutil.copytree(FIXTURES / "textures", root / "textures")
    return root, Manifest(project=ProjectInfo(name="T", blend="course.blend"))


def _blender(tmp_path: Path, blend: Path, code: str) -> None:
    script = tmp_path / "prepare.py"
    script.write_text(code, encoding="utf-8")
    run_script(blend, script, executable=tool_paths.BLENDER, timeout=300)


def test_an_unchanged_resave_exports_again_but_downstream_steps_skip(tmp_path: Path) -> None:
    root, manifest = _project(tmp_path)
    blend = root / "course.blend"

    assert _build(root, manifest).ran == STEPS
    exports = root / ".ctstudio" / "exports"
    made = read_manifest(exports / "export_manifest.json")
    assert [result.file for result in made.exports] == [
        "course.dae",
        "course.kcl",
        "vrcorn_model.dae",
    ]
    assert made.preview == "preview_mesh.npz"
    course = made.exports[0]
    assert sorted(course.texture_sha256) == sorted(course.textures) == USED[:3] + USED[4:]
    assert [Path(image) for image in made.images] == [root / "textures" / n for n in USED]
    first = {name: (exports / name).read_bytes() for name in ("course.kcl", "course.dae")}

    # The image list is now known (one more export) and the course step reads its textures.
    learned = _build(root, manifest)
    assert (learned.ran, learned.skipped) == (STEPS[::2], STEPS[1:2])
    assert {name: (exports / name).read_bytes() for name in first} == first
    assert _build(root, manifest).skipped == STEPS

    before = blend.read_bytes()
    _blender(tmp_path, blend, RESAVE)
    assert blend.read_bytes() != before, "Blender wrote the .blend again"
    resaved = _build(root, manifest)
    assert (resaved.ran, resaved.skipped) == (STEPS[:1], STEPS[1:])

    shutil.copyfile(root / "textures" / "fence.png", root / "textures" / "road.png")
    repainted = _build(root, manifest)
    assert (repainted.ran, repainted.skipped) == (STEPS[::2], STEPS[1:2])
    assert (exports / "course.dae").read_bytes() == first["course.dae"]
    assert (exports / "road.png").read_bytes() == (root / "textures/fence.png").read_bytes()


def test_windows_style_image_paths_are_listed_as_the_real_files(tmp_path: Path) -> None:
    root, manifest = _project(tmp_path)
    _blender(tmp_path, root / "course.blend", BACKSLASHES)
    _build(root, manifest)
    made = read_manifest(root / ".ctstudio" / "exports" / "export_manifest.json")
    assert [Path(image) for image in made.images] == [root / "textures" / n for n in USED]
    assert all(Path(image).is_file() for image in made.images)
