"""Build the deliberately broken fixture .blend files (P6-T04).

Run inside Blender on the good fixture:

    blender -b fixture_track_good.blend --factory-startup \
        --python scripts/fixtures/make_broken_blends.py

Each variant is the good fixture with one thing users get wrong, saved beside it (its image
paths are relative, so the variants find the same textures):

* ``fixture_broken_no_material.blend``: a ``Minimap`` collection with a road and a copy of it
  that has no material (ABMatt, which makes the minimap, needs one on every mesh);
* ``fixture_broken_texture_clash.blend``: the grass material reads ``clash/road.png``, a
  different image with the same file name as the road's, so the Collada export renames one;
* ``fixture_broken_unflagged.blend``: a mesh ``rock`` without a KCL flag in the ``KCL``
  collection, which the KCL export leaves out;
* ``fixture_broken_too_big.blend``: a flagged mesh ``far_F0000`` beyond the ±131071 game
  unit coordinate limit;
* ``fixture_broken_course_checks.blend``: course model materials reading a missing
  (``gone.png``), a generated (``painted``) and a packed (``water.png``) image, and a mesh
  ``course_bare`` without a material;
* ``fixture_broken_rotated_ring.blend``: a flagged ring ``ring_F0000`` whose rotated bounding
  box reaches beyond the limit but whose vertices do not (not reported);
* ``fixture_broken_slots.blend``: an unused material slot on ``course_road`` whose image is
  missing (not reported), ``course_patch`` with a face on an empty slot (reported),
  ``course_points`` without faces and a packed ``water.png`` whose file is gone from disk
  (neither reported).

``scripts/record_bridge_failures.py`` runs bridge jobs on them; make_fixtures.py builds them.
No Nintendo assets: everything is made from the generated fixture.
"""

from __future__ import annotations

import math
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import bpy


def _copy_of_road(name: str, collection: bpy.types.Collection) -> bpy.types.Object:
    road = bpy.data.objects["road_F0000"]
    obj = bpy.data.objects.new(name, road.data.copy())
    collection.objects.link(obj)
    return obj


def no_material(_folder: Path) -> None:
    minimap = bpy.data.collections.new("Minimap")
    bpy.context.scene.collection.children.link(minimap)
    _copy_of_road("map_road", minimap)
    _copy_of_road("map_bare", minimap).data.materials.clear()


def texture_clash(folder: Path) -> None:
    clash = folder / "clash"
    clash.mkdir(exist_ok=True)
    shutil.copyfile(folder / "textures" / "fence.png", clash / "road.png")
    image = bpy.data.images.load(str(clash / "road.png"))
    image.filepath = "//clash/road.png"
    nodes = bpy.data.materials["grass"].node_tree.nodes
    next(node for node in nodes if node.bl_idname == "ShaderNodeTexImage").image = image


def unflagged(_folder: Path) -> None:
    _copy_of_road("rock", bpy.data.collections["KCL"])


def too_big(_folder: Path) -> None:
    """A flagged road 1400 Blender units out on X: 140000+ game units at the default scale."""
    _copy_of_road("far_F0000", bpy.data.collections["KCL"]).location = (1400.0, 0.0, 0.0)


def _image_node(material: str) -> bpy.types.ShaderNodeTexImage:
    nodes = bpy.data.materials[material].node_tree.nodes
    return next(node for node in nodes if node.bl_idname == "ShaderNodeTexImage")


def course_checks(_folder: Path) -> None:
    """Course model problems: a missing, a generated (never saved) and a packed image, and a
    mesh without a material."""
    _image_node("grass").image.filepath = "//textures/gone.png"
    _image_node("fence").image = bpy.data.images.new("painted", 16, 16)
    _image_node("water").image.pack()
    road = bpy.data.objects["course_road"]
    bare = bpy.data.objects.new("course_bare", road.data.copy())
    bare.data.materials.clear()
    bpy.data.collections["Course"].objects.link(bare)


def rotated_ring(_folder: Path) -> None:
    """A flagged ring of radius 1100 turned 45 degrees: its vertices reach 110000 game units
    (inside the limit), its rotated bounding box about 155600 (beyond it)."""
    corners = [(1100 * math.cos(a), 1100 * math.sin(a), 0.0) for a in _angles(64)]
    mesh = bpy.data.meshes.new("ring")
    mesh.from_pydata(corners, [], [list(range(64))])
    ring = bpy.data.objects.new("ring_F0000", mesh)
    ring.rotation_euler = (0.0, 0.0, math.radians(45))
    bpy.data.collections["KCL"].objects.link(ring)


def _angles(count: int) -> list[float]:
    return [2 * math.pi * n / count for n in range(count)]


def slots(_folder: Path) -> None:
    """Material slots the Collada export does not write from, or writes without a material:
    an unused slot whose image is missing (after joining meshes), a face on an empty slot,
    and a mesh without faces (and without material); and a packed image whose file is gone
    (the export writes the packed one)."""
    road = bpy.data.objects["course_road"]
    unused = bpy.data.materials.new("unused")
    unused.use_nodes = True
    node = unused.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new("nothere.png", 8, 8)
    node.image.source = "FILE"
    node.image.filepath = "//textures/nothere.png"
    road.data.materials.append(unused)  # every face stays on slot 0
    water = _image_node("water").image
    water.pack()
    water.filepath = "//textures/packed_only.png"  # packed, with no file of its name on disk
    patch = bpy.data.objects.new("course_patch", road.data.copy())
    patch.data.materials.pop()  # drop the unused one
    patch.data.materials.append(None)
    patch.data.polygons[0].material_index = 1
    points = bpy.data.meshes.new("points")
    points.from_pydata([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], [], [])
    course = bpy.data.collections["Course"]
    for obj in (patch, bpy.data.objects.new("course_points", points)):
        course.objects.link(obj)


VARIANTS: dict[str, Callable[[Path], None]] = {
    "no_material": no_material,
    "texture_clash": texture_clash,
    "unflagged": unflagged,
    "too_big": too_big,
    "course_checks": course_checks,
    "rotated_ring": rotated_ring,
    "slots": slots,
}


def main() -> int:
    good = Path(bpy.data.filepath)
    if good.name != "fixture_track_good.blend":
        print("open fixture_track_good.blend first", file=sys.stderr)
        return 2
    for name, make in VARIANTS.items():
        bpy.ops.wm.open_mainfile(filepath=str(good))
        make(good.parent)
        target = good.with_name(f"fixture_broken_{name}.blend")
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
        print(f"[fixture] wrote {target.name} ({target.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
