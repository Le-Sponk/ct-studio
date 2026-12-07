"""Scene checks of one export, measured with ``bpy`` (P6-T04b; ``core/bridge/scene_checks.py``).

Only imported inside Blender; tested by ``tests/integration/test_bridge_issues_blender.py``.
The objects are those the export takes, captured before it runs (the KCL export changes the
selection): the selected meshes of the job's collection, or without one what the export
itself would take. Meshes are read evaluated (modifiers applied), as the exports read them.
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Generator, Iterable, Mapping
from contextlib import contextmanager
from typing import Any, cast

from ctstudio.core.bridge.job import ExportRequest
from ctstudio.core.bridge.scene_checks import AXES, KCL_LIMIT, FarObject, SceneChecks

bpy: Any = importlib.import_module("bpy")
mathutils: Any = importlib.import_module("mathutils")


def scene_checks(
    addon: Any, request: ExportRequest, chosen: list[Any] | None, result: Mapping[str, object]
) -> SceneChecks:
    """What ``request``'s export leaves for Issues; nothing for other kinds. ``chosen``: the
    collection's meshes it exported from (selected before it ran), None without one."""
    if result.get("ok") is not True:
        return SceneChecks()
    if request.kind == "kcl":
        return _kcl(addon, request, chosen, result)
    if request.kind == "dae":
        objects = chosen
        if objects is None:
            objects = addon.dae_source_objects(bpy.context, False, False)
        return _dae(addon, objects)
    return SceneChecks()


def _kcl(
    addon: Any, request: ExportRequest, chosen: list[Any] | None, result: Mapping[str, object]
) -> SceneChecks:
    """The export's own skip list within the collection (it lists every mesh of the file, so
    without a collection nothing counts as left out), and the exported objects reaching
    beyond the limit in game units."""
    skipped = _skipped(result)
    default = float(addon.KclExportOptions.kclExportScale)
    scale = float(request.options.get("kclExportScale", default))
    objects = chosen if chosen is not None else _meshes(bpy.data.objects)
    exported = [obj for obj in objects if obj.name not in skipped]
    return SceneChecks(
        unflagged=tuple(obj.name for obj in chosen or () if obj.name in skipped),
        far=tuple(far for obj in exported for far in _far(obj, scale)),
    )


def _skipped(result: Mapping[str, object]) -> set[str]:
    raw = result.get("skipped_objects")
    names = cast("Iterable[object]", raw) if isinstance(raw, list | tuple) else ()
    return {str(name) for name in names}


def _meshes(objects: Iterable[Any]) -> list[Any]:
    return [obj for obj in objects if obj.type == "MESH"]


def _evaluated(obj: Any) -> Any:
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get())


@contextmanager
def _evaluated_mesh(obj: Any) -> Generator[Any]:
    """The object's mesh with modifiers applied, freed afterwards."""
    evaluated = _evaluated(obj)
    try:
        yield evaluated.to_mesh()
    finally:
        evaluated.to_mesh_clear()


def _far(obj: Any, scale: float) -> list[FarObject]:
    """Per Blender axis, how far the object reaches from the centre in game units, when beyond
    the limit. The bounding box only picks the candidates: a rotated object's box reaches
    further than its vertices, which give the reach."""
    box = [obj.matrix_world @ mathutils.Vector(c) for c in _evaluated(obj).bound_box]
    if all(max(abs(c[k]) for c in box) * scale <= KCL_LIMIT for k in range(3)):
        return []
    reach = _vertex_reach(obj)
    return [
        FarObject(obj.name, axis, reach[index] * scale)
        for index, axis in enumerate(AXES)
        if reach[index] * scale > KCL_LIMIT
    ]


def _vertex_reach(obj: Any) -> tuple[float, float, float]:
    """The largest distance from the centre per axis of the evaluated vertices in the world;
    zero for a mesh without vertices."""
    with _evaluated_mesh(obj) as mesh:
        coords = [0.0] * (3 * len(mesh.vertices))
        mesh.vertices.foreach_get("co", coords)
    rows = [obj.matrix_world[k] for k in range(3)]
    reach = [0.0, 0.0, 0.0]
    for start in range(0, len(coords), 3):
        x, y, z = coords[start : start + 3]
        for k, row in enumerate(rows):
            reach[k] = max(reach[k], abs(row[0] * x + row[1] * y + row[2] * z + row[3]))
    return (reach[0], reach[1], reach[2])


def _dae(addon: Any, objects: list[Any]) -> SceneChecks:
    """Only the materials faces use count, as the Collada export writes only those; a face on
    an empty or missing slot gets the add-on's placeholder material (no texture)."""
    materials: dict[str, Any] = {}
    plain: list[str] = []
    for obj in objects:
        used, empty = _used_materials(obj)
        materials.update((material.name, material) for material in used)
        if empty:
            plain.append(obj.name)
    images = [addon.export_dae.material_image(m) for m in materials.values()]
    states = [_image_state(image) for image in images if image is not None]
    return SceneChecks(
        no_material=tuple(plain),
        images_missing=_named(states, "missing"),
        images_unsaved=_named(states, "unsaved"),
        images_packed=_named(states, "packed"),
    )


def _used_materials(obj: Any) -> tuple[list[Any], bool]:
    """The materials the object's faces use, and whether a face uses an empty or missing slot
    (a mesh without faces uses none)."""
    with _evaluated_mesh(obj) as mesh:
        indices = [0] * len(mesh.polygons)
        mesh.polygons.foreach_get("material_index", indices)
    slots = [slot.material for slot in obj.material_slots]
    used = sorted(set(indices))
    found = [slots[i] for i in used if i < len(slots) and slots[i] is not None]
    return found, len(found) < len(used)


def _image_state(image: Any) -> tuple[str, str] | None:
    """(image name, problem) for an image the export cannot take as it is, else None: packed
    with a file of its name still on disk (the export copies that file), generated (never
    saved), or a file not on disk (UDIM and sequences name a pattern: not checked)."""
    on_disk = _on_disk(image)
    if image.packed_file is not None:
        return (image.name, "packed") if on_disk else None
    if image.source == "GENERATED":
        return (image.name, "unsaved")
    return (image.name, "missing") if image.source == "FILE" and not on_disk else None


def _on_disk(image: Any) -> bool:
    """True when the image's file is on disk, found as ``BlenderScene.images`` finds it."""
    if not image.filepath:
        return False
    path = image.filepath_from_user()
    if not os.path.isabs(path):
        path = bpy.path.abspath(path, library=image.library)
    return os.path.isfile(bpy.path.native_pathsep(path))


def _named(states: list[tuple[str, str] | None], problem: str) -> tuple[str, ...]:
    return tuple(sorted({state[0] for state in states if state and state[1] == problem}))
