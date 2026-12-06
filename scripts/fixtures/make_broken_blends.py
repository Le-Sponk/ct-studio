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
  collection, which the KCL export leaves out.

``scripts/record_bridge_failures.py`` runs bridge jobs on them; make_fixtures.py builds them.
No Nintendo assets: everything is made from the generated fixture.
"""

from __future__ import annotations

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


VARIANTS: dict[str, Callable[[Path], None]] = {
    "no_material": no_material,
    "texture_clash": texture_clash,
    "unflagged": unflagged,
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
