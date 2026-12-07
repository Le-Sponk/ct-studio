"""P6-T02a: an inspection job in the chosen Blender (``tool_paths.BLENDER_SERIES``) on the
fixture track, launched from core.

The fixture as generated, and a working copy the way users leave one: a hidden mesh, meshes
with selection disabled (on the object, on a collection), meshes without a KCL flag in the
KCL collection (one matching only the legacy rule), Blender's ``.001`` copies, an excluded
child collection, a collection linked under two parents, an empty one and a mesh in
another scene.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from ctstudio.core.bridge.inspection import CollectionInfo, Inspection
from ctstudio.core.bridge.job import Job
from ctstudio.core.bridge.run import BridgeRunError, run_inspection
from ctstudio.core.tools.blender import BlenderError, run_script

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tool_paths  # type: ignore[reportMissingImports] - scripts path inserted above

REPO = Path(__file__).resolve().parents[2]
ADDON = REPO / "vendor" / "blender-mkw-utilities"
FIXTURES = REPO / "tests" / "fixtures" / "generated"
COURSE = ("course_road", "course_grass", "course_fence", "course_water")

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

PREPARE = """
import bpy
objects, collections = bpy.data.objects, bpy.data.collections
objects["wall_F000C"].hide_set(True)
def mesh(name, collection):
    obj = objects.new(name, objects["road_F0000"].data.copy())
    collections[collection].objects.link(obj)
    return obj
for name in ("rock", "road_F0000.001", "wall_1234", "plain.001"):
    mesh(name, "KCL")
mesh("noselect_F0000", "KCL").hide_select = True
locked = collections.new("Locked")
collections["Course"].children.link(locked)
locked.objects.link(objects.new("lockedmesh", objects["road_F0000"].data.copy()))
locked.hide_select = True
old = collections.new("Old")
collections["KCL"].children.link(old)
old.objects.link(objects.new("old_F0000", objects["road_F0000"].data.copy()))
props = collections.new("Props")  # one collection under two parents
props.objects.link(objects.new("tree", objects["road_F0000"].data.copy()))
collections["Course"].children.link(props)
collections["Skybox"].children.link(props)
bpy.context.scene.collection.children.link(collections.new("Empty"))
other = bpy.data.scenes.new("Other")  # a mesh in another scene is not this scene's
other.collection.objects.link(objects.new("other_F0000", objects["road_F0000"].data.copy()))
def find(layer, name):
    if layer.name == name:
        return layer
    return next((f for c in layer.children if (f := find(c, name))), None)
find(bpy.context.view_layer.layer_collection, "Old").exclude = True
bpy.ops.wm.save_mainfile()
"""


def _inspect(root: Path, prepare: str | None = None) -> Inspection:
    project = root / "projet é 日本"
    project.mkdir()
    shutil.copyfile(FIXTURES / "fixture_track_good.blend", project / "course.blend")
    if prepare is not None:
        script = root / "prepare.py"
        script.write_text(prepare, encoding="utf-8")
        run_script(project / "course.blend", script, executable=tool_paths.BLENDER, timeout=300)
    out = project / "exports"
    out.mkdir()
    job = Job(project / "course.blend", out, ADDON, "ffa905f", (), inspect=True)
    try:
        return run_inspection(job, executable=tool_paths.BLENDER, timeout=300)
    except (BridgeRunError, BlenderError) as exc:  # a failed run is a failed assertion
        raise AssertionError(f"the inspection failed: {exc} {exc.details}") from exc


def test_the_fixture_is_inspected_in_well_under_five_seconds(tmp_path: Path) -> None:
    found = _inspect(tmp_path)
    assert (
        found.blender_version.startswith(tool_paths.BLENDER_SERIES)
        and found.addon_commit == "ffa905f"
    )
    assert found.seconds < 5
    assert (found.scene.meshes, found.scene.flagged) == (10, 5)
    assert found.scene.collections == (
        CollectionInfo("Course", None, 4, 4, 0, COURSE),
        CollectionInfo("KCL", None, 5, 5, 5),
        CollectionInfo("Skybox", None, 1, 1, 0, ("vrcorn_sky",)),
    )
    assert not (tmp_path / "projet é 日本" / "exports" / "export_manifest.json").exists()


def test_hidden_unflagged_excluded_and_shared_collections_are_counted_as_exports_see_them(
    tmp_path: Path,
) -> None:
    found = _inspect(tmp_path, PREPARE)
    assert (found.scene.meshes, found.scene.flagged) == (18, 8)
    names = [c.name for c in found.scene.collections]
    assert names == ["Course", "Locked", "Props", "KCL", "Old", "Skybox", "Empty"]
    by_name = {c.name: c for c in found.scene.collections}
    course, kcl = by_name["Course"], by_name["KCL"]
    assert (course.meshes, course.visible, course.flagged) == (6, 5, 0)
    assert sorted(course.unflagged) == sorted((*COURSE, "tree", "lockedmesh"))
    assert by_name["Locked"] == CollectionInfo("Locked", "Course", 1, 0, 0, ("lockedmesh",))
    assert by_name["Props"] == CollectionInfo("Props", "Course", 1, 1, 0, ("tree",))
    # not selectable by an export: the hidden wall, the excluded collection's mesh and the
    # mesh with selection disabled; road_F0000.001 is flagged, wall_1234 (legacy) is not
    assert (kcl.meshes, kcl.visible, kcl.flagged) == (11, 8, 8)
    assert sorted(kcl.unflagged) == ["plain.001", "rock", "wall_1234"]
    assert by_name["Old"] == CollectionInfo("Old", "KCL", 1, 0, 1)
    skybox = by_name["Skybox"]
    assert (skybox.parent, skybox.meshes, skybox.visible, skybox.flagged) == (None, 2, 2, 0)
    assert sorted(skybox.unflagged) == ["tree", "vrcorn_sky"]
    assert by_name["Empty"] == CollectionInfo("Empty", None, 0, 0, 0)
