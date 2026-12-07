"""The bridge inside the chosen Blender (``tool_paths.BLENDER_SERIES``) on the fixture track
(P6-T01b2).

Each job is one headless Blender run through core's adapter (``run_script``), the way T01c
will launch it: the project folder and its exports folder have non-ASCII names, and the add-on
is loaded straight from ``vendor/`` (its folder name is not a Python module name).
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pytest

import ctstudio.blender_bridge
from ctstudio.core.bridge.job import ExportRequest, Job, write_job
from ctstudio.core.bridge.preview import read_preview
from ctstudio.core.bridge.result import (
    BridgeFailure,
    ExportManifest,
    read_failure,
    read_manifest,
)
from ctstudio.core.tools.blender import BlenderError, run_script

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tool_paths  # type: ignore[reportMissingImports] - scripts path inserted above

REPO = Path(__file__).resolve().parents[2]
ADDON = REPO / "vendor" / "blender-mkw-utilities"
FIXTURES = REPO / "tests" / "fixtures" / "generated"
RUN_JOB = Path(ctstudio.blender_bridge.__file__).parent / "run_job.py"
KCL_MESHES = ["road_F0000", "offroad_F0003", "wall_F000C", "boost_F0006", "fall_F0010"]
COURSE_MESHES = ["course_road", "course_grass", "course_fence", "course_water"]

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


@dataclass(frozen=True)
class Run:
    exports: Path
    exit_code: int
    addon_files: tuple[set[Path], set[Path]]  # the add-on folder before and after


# Hides one KCL mesh, adds an excluded child collection holding a flagged mesh under KCL and
# an empty collection, then saves: what a user's working .blend often looks like.
PREPARE_HIDDEN = """
import bpy
bpy.data.objects["wall_F000C"].hide_set(True)
old = bpy.data.collections.new("Old")
bpy.data.collections["KCL"].children.link(old)
old.objects.link(bpy.data.objects.new("old_F0000", bpy.data.objects["road_F0000"].data.copy()))
bpy.context.scene.collection.children.link(bpy.data.collections.new("Empty"))
def find(layer, name):
    if layer.name == name:
        return layer
    return next((f for c in layer.children if (f := find(c, name))), None)
find(bpy.context.view_layer.layer_collection, "Old").exclude = True
bpy.ops.wm.save_mainfile()
"""


def _project(root: Path, prepare: str | None = None) -> Path:
    """The fixture track with its textures, as a user's project folder."""
    project = root / "projet é 日本"
    project.mkdir()
    shutil.copyfile(FIXTURES / "fixture_track_good.blend", project / "course.blend")
    for image in FIXTURES.glob("*.png"):
        shutil.copyfile(image, project / image.name)
    shutil.copytree(FIXTURES / "textures", project / "textures")
    if prepare is not None:
        script = root / "prepare.py"
        script.write_text(prepare, encoding="utf-8")
        run_script(project / "course.blend", script, executable=tool_paths.BLENDER, timeout=300)
    return project


def _run(
    root: Path, *exports: ExportRequest, prepare: str | None = None, preview: bool = False
) -> Run:
    project = _project(root, prepare)
    out = project / "exports"
    out.mkdir()
    job = write_job(Job(project / "course.blend", out, ADDON, "ffa905f", exports, preview))
    before = set(ADDON.rglob("*"))
    try:
        result = run_script(
            job.parent.parent / "course.blend",
            RUN_JOB,
            [str(job)],
            executable=tool_paths.BLENDER,
            tool_dirs=[tool_paths.WIIMMS_BIN, tool_paths.ABMATT_BIN],
            timeout=300,
        )
        code = result.exit_code
    except BlenderError as exc:
        code = -1 if exc.exit_code is None else exc.exit_code
    return Run(out, code, (before, set(ADDON.rglob("*"))))


def _manifest(run: Run) -> ExportManifest:
    assert run.exit_code == 0
    assert not (run.exports / "error.json").exists()
    return read_manifest(run.exports / "export_manifest.json")


def _failure(run: Run) -> BridgeFailure:
    assert run.exit_code == 3
    assert not (run.exports / "export_manifest.json").exists()
    return read_failure(run.exports / "error.json")


@pytest.fixture(scope="module")
def full(tmp_path_factory: pytest.TempPathFactory) -> Run:
    return _run(
        tmp_path_factory.mktemp("full"),
        ExportRequest("kcl", "course.kcl", "KCL", {"kclExportUnBeanCorner": "LOWER"}),
        ExportRequest("dae", "course.dae", "Course"),
        ExportRequest("obj", "collision.obj", "KCL", {"use_normals": True}),
        ExportRequest("minimap", "map.brres"),
        preview=True,
    )


def test_a_full_job_writes_every_file_and_a_manifest(full: Run) -> None:
    manifest = _manifest(full)
    assert manifest.blender_version.startswith(tool_paths.BLENDER_SERIES)
    assert (manifest.addon_version, manifest.addon_commit) == ("1.12.0", "ffa905f")
    assert [result.file for result in manifest.exports] == [
        "course.kcl",
        "course.dae",
        "collision.obj",
        "map.brres",
    ]
    assert manifest.preview == "preview_mesh.npz"
    for result in manifest.exports:
        assert (full.exports / result.file).stat().st_size > 0, result.file
    assert manifest.seconds >= sum(result.seconds for result in manifest.exports)


def test_the_kcl_export_takes_the_kcl_collection(full: Run) -> None:
    kcl = _manifest(full).exports[0]
    assert (kcl.objects, kcl.triangles) == (5, 292)
    assert kcl.extent == (48000.0, 48000.0, 5000.0)
    assert sorted(kcl.skipped_objects) == sorted([*COURSE_MESHES, "vrcorn_sky"])
    assert kcl.warnings == (
        "5 object(s) skipped - no KCL flag in name (e.g. 'road_F0000'). "
        "Exported 5 object(s), 292 triangles.",
    )


def test_the_collada_export_takes_the_course_collection_and_its_textures(full: Run) -> None:
    dae = _manifest(full).exports[1]
    assert (dae.objects, dae.triangles, dae.method) == (4, 196, "builtin")
    assert sorted(dae.skipped_objects) == sorted([*KCL_MESHES, "vrcorn_sky"])
    assert sorted(dae.textures) == ["fence.png", "grass.png", "road.png", "water.png"]
    for texture in dae.textures:
        assert (full.exports / texture).is_file(), texture


def test_the_obj_export_counts_what_it_selected(full: Run) -> None:
    obj = _manifest(full).exports[2]
    assert (obj.objects, obj.triangles) == (5, 292)
    text = (full.exports / "collision.obj").read_text(encoding="utf-8", errors="replace")
    assert all(f"o {name}" in text for name in KCL_MESHES)
    assert "course_road" not in text


def test_the_minimap_without_a_collection_takes_the_whole_scene(full: Run) -> None:
    minimap = _manifest(full).exports[3]
    assert (minimap.objects, minimap.triangles, minimap.method) == (10, 568, "builtin")


def test_the_add_on_folder_is_left_as_it_was(full: Run) -> None:
    before, after = full.addon_files
    assert after == before


def test_an_export_that_finds_nothing_stops_the_job_with_the_add_ons_reason(
    tmp_path: Path,
) -> None:
    run = _run(
        tmp_path,
        ExportRequest("dae", "course.dae", "Course", {"daeExportCopyTextures": False}),
        ExportRequest("kcl", "sky.kcl", "Skybox"),
        ExportRequest("minimap", "map.brres"),
    )
    failure = _failure(run)
    assert str(failure.blender_version).startswith(tool_paths.BLENDER_SERIES), (
        "core judges the version (P6-T04)"
    )
    assert replace(failure, blender_version=None) == BridgeFailure(
        "export",
        "The KCL export failed: No mesh objects matched.",
        "kcl",
        reports=("Could not export. Output file would be empty.",),
        file="sky.kcl",
    )
    assert (run.exports / "course.dae").is_file()
    assert not list(run.exports.glob("*.png"))  # the Collada option reached the add-on
    assert not (run.exports / "map.brres").exists()


@pytest.mark.parametrize(
    ("request_", "message"),
    [
        (
            ExportRequest("dae", "course.dae", "Nope"),
            "The Collada export failed: the .blend has no collection named 'Nope'.",
        ),
        (
            ExportRequest("obj", "collision.obj", None, {"use_normals": True, "bogus": 1}),
            "The add-on's OBJ export has no option named bogus.",
        ),
    ],
)
def test_a_missing_collection_or_option_is_reported(
    tmp_path: Path, request_: ExportRequest, message: str
) -> None:
    failure = _failure(_run(tmp_path, request_))
    assert (failure.stage, failure.kind, failure.message) == ("export", request_.kind, message)


def test_hidden_meshes_and_excluded_collections_are_left_out(tmp_path: Path) -> None:
    run = _run(
        tmp_path,
        ExportRequest("obj", "collision.obj", "KCL"),
        ExportRequest("kcl", "course.kcl", "KCL"),
        prepare=PREPARE_HIDDEN,
    )
    obj, kcl = _manifest(run).exports
    visible = [name for name in KCL_MESHES if name != "wall_F000C"]
    assert (obj.objects, kcl.objects) == (4, 4)
    assert obj.triangles == kcl.triangles < 292
    text = (run.exports / "collision.obj").read_text(encoding="utf-8", errors="replace")
    assert all(f"o {name}" in text for name in visible)
    assert "o wall_F000C" not in text and "o old_F0000" not in text


def test_a_collection_without_visible_meshes_is_reported(tmp_path: Path) -> None:
    failure = _failure(
        _run(tmp_path, ExportRequest("obj", "collision.obj", "Empty"), prepare=PREPARE_HIDDEN)
    )
    assert (failure.stage, failure.kind, failure.message) == (
        "export",
        "obj",
        "The OBJ export failed: the collection 'Empty' has no visible meshes.",
    )


COURSE = ("road", "grass", "fence", "water")


def test_the_preview_is_the_course_model(full: Run) -> None:
    """P6-T01d: the preview mesh, read back with numpy, against the Collada export."""
    manifest = _manifest(full)
    dae = manifest.exports[1]
    assert (dae.kind, manifest.preview) == ("dae", "preview_mesh.npz")
    mesh = read_preview(full.exports / "preview_mesh.npz")
    assert mesh.triangles == dae.triangles == 196
    assert mesh.positions.shape == mesh.normals.shape == (3 * 196, 3)
    assert (mesh.uvs.shape, mesh.material_ids.shape) == ((3 * 196, 2), (196,))
    assert mesh.materials == COURSE
    assert mesh.textures == tuple(f"{name}.png" for name in COURSE)
    assert set(mesh.textures) == set(dae.textures), "the Collada export's texture files"
    assert sorted(set(mesh.material_ids.tolist())) == [0, 1, 2, 3]
    # Game units, Y up, as the Collada export writes them (Blender's metres times 100).
    assert mesh.positions.min(axis=0).tolist() == [-16800, -50, -16800]
    assert mesh.positions.max(axis=0).tolist() == [16800, 800, 16800]
    lengths = np.linalg.norm(mesh.normals, axis=1)
    assert np.allclose(lengths, 1.0, atol=1e-3), "every corner has a unit normal"
    assert ((mesh.uvs >= -64) & (mesh.uvs <= 64)).all() and np.ptp(mesh.uvs) > 0


def test_without_a_course_model_export_the_whole_scene_is_previewed(tmp_path: Path) -> None:
    run = _run(tmp_path, ExportRequest("kcl", "course.kcl", "KCL"), preview=True)
    assert _manifest(run).preview == "preview_mesh.npz"
    mesh = read_preview(run.exports / "preview_mesh.npz")
    assert mesh.triangles == 568
    assert mesh.materials == (
        *COURSE, "kcl_road", "kcl_offroad", "kcl_wall", "kcl_boost", "kcl_fall", "sky",
    )  # fmt: skip


def test_the_preview_takes_the_course_model_scale(tmp_path: Path) -> None:
    course = ExportRequest("dae", "course.dae", "Course", {"daeExportScale": 1.5})
    run = _run(tmp_path, course, preview=True)
    assert _manifest(run).exports[0].triangles == 196
    mesh = read_preview(run.exports / "preview_mesh.npz")
    assert mesh.positions.min(axis=0).tolist() == [-252, -0.75, -252]
    assert mesh.positions.max(axis=0).tolist() == [252, 12, 252]
