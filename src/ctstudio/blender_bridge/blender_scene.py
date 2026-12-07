"""The Blender side of a bridge run: :class:`runner.Scene` implemented with ``bpy``.

Only imported inside Blender (``run_job.py``); tested by the integration test on the fixture
``.blend`` (tests/integration/test_bridge_blender.py).
"""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Callable, Iterable
from dataclasses import fields
from pathlib import Path
from types import ModuleType
from typing import Any, cast

from ctstudio.blender_bridge.preview_mesh import PreviewData, from_gathered
from ctstudio.blender_bridge.runner import Exported, Report, guarded_checks
from ctstudio.blender_bridge.scene_checks import scene_checks
from ctstudio.core.bridge.inspection import CollectionInfo, InspectedScene
from ctstudio.core.bridge.job import ExportKind, ExportRequest

# Blender's own module, importable only inside Blender and without type information.
bpy: Any = importlib.import_module("bpy")
mathutils: Any = importlib.import_module("mathutils")
ADDON_MODULE = "ctstudio_mkw_utilities"  # the add-on folder's own name has hyphens
# The add-on's export function and options class per kind (obj goes through bpy.ops).
FUNCTIONS: dict[ExportKind, tuple[str, str]] = {
    "kcl": ("export_kcl", "KclExportOptions"),
    "dae": ("export_collada", "ColladaExportOptions"),
    "minimap": ("export_minimap_brres", "MinimapExportOptions"),
}
# The option that limits an export to the selected objects; the bridge selects a collection.
SELECTION: dict[ExportKind, str] = {
    "kcl": "kclExportSelection",
    "dae": "daeExportSelection",
    "minimap": "exportSelection",
    "obj": "use_selection",
}


class BlenderScene:
    """The opened ``.blend`` in this Blender, with the add-on loaded by :meth:`load_addon`."""

    def __init__(self) -> None:
        self._addon: ModuleType | None = None

    def opened_blend(self) -> Path | None:
        return Path(bpy.data.filepath) if bpy.data.filepath else None

    def blender_version(self) -> str:
        return str(bpy.app.version_string)

    def load_addon(self, addon_dir: Path) -> str:
        spec = importlib.util.spec_from_file_location(
            ADDON_MODULE, addon_dir / "__init__.py", submodule_search_locations=[str(addon_dir)]
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"no Blender add-on in {addon_dir}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[ADDON_MODULE] = module
        spec.loader.exec_module(module)
        module.register()
        self._addon = module
        return ".".join(str(part) for part in module.bl_info["version"])

    def option_names(self, kind: ExportKind) -> frozenset[str]:
        """The export's own options, minus those the bridge sets (output file, selection)."""
        if kind == "obj":
            properties = bpy.ops.export_scene.objkcl.get_rna_type().properties
            names = frozenset(name for name in properties.keys() if name != "rna_type")
        else:
            names = frozenset(field.name for field in fields(self._options_type(kind)))
        return names - {"filepath", SELECTION[kind]}

    def export(self, request: ExportRequest, path: Path) -> Exported:
        _object_mode()
        selected = self._select(request.collection)
        options: dict[str, Any] = {**request.options, "filepath": str(path)}
        options[SELECTION[request.kind]] = selected is not None
        reports: list[Report] = []
        if request.kind == "obj":
            outcome = bpy.ops.export_scene.objkcl(**options)
            objects = selected if selected is not None else _meshes(bpy.context.scene.objects)
            result = {
                "ok": "FINISHED" in outcome,
                "objects": len(objects),
                "triangles": _triangles(objects),
            }
            return Exported(result)
        function_name, options_name = FUNCTIONS[request.kind]
        addon = self._loaded()
        function: Callable[..., dict[str, object]] = getattr(addon, function_name)
        values = getattr(addon, options_name)(**options)
        result = function(bpy.context, values, _collector(reports))
        checks = guarded_checks(lambda: scene_checks(addon, request, selected, result))
        return Exported(result, tuple(reports), checks)

    def preview(self, course: ExportRequest | None) -> PreviewData:
        """Gathered with the add-on's Collada code, so it matches the course model."""
        addon = self._loaded()
        dae: Any = addon.export_dae
        _object_mode()
        selected = self._select(course.collection) if course is not None else None
        # The Collada export's own choice and order of objects, so materials match too.
        objects = addon.dae_source_objects(bpy.context, selected is not None, False)
        default = float(addon.ColladaExportOptions.daeExportScale)
        scale = default if course is None else float(course.options.get("daeExportScale", default))
        matrix = dae._Z_UP_TO_Y_UP @ mathutils.Matrix.Scale(scale, 4)
        meshes = dae._gather(objects, bpy.context.evaluated_depsgraph_get(), matrix)
        materials: dict[str, Any] = {}
        for mesh in meshes:
            for name, group in mesh["groups"].items():
                materials.setdefault(name, group["material"])
        images, file_names, _renamed = dae.resolve_images(list(materials.items()))
        textures = {
            name: str(file_names[dae.image_identity(image)]) for name, image in images.items()
        }
        return from_gathered(meshes, textures)

    def inspect(self) -> InspectedScene:
        """Counted as the exports see the scene: the KCL export's own flag test (its default
        options), and visible meshes selected the way :meth:`_select` selects them."""
        addon = self._loaded()
        legacy = bool(addon.KclExportOptions.kclHEXOther)

        def flagged(obj: Any) -> bool:
            return bool(addon.checkFlagInName001(obj.name, full=False, hex=legacy))

        _object_mode()
        meshes = _meshes(bpy.context.scene.objects)
        selectable = _selectable(meshes)
        collections: list[CollectionInfo] = []
        for found, parent in _collections(bpy.context.scene.collection):
            inside = _meshes(found.all_objects)
            collections.append(
                CollectionInfo(
                    name=found.name,
                    parent=parent,
                    meshes=len(inside),
                    visible=sum(1 for obj in inside if obj.name in selectable),
                    flagged=sum(1 for obj in inside if flagged(obj)),
                    unflagged=tuple(obj.name for obj in inside if not flagged(obj)),
                )
            )
        return InspectedScene(len(meshes), sum(map(flagged, meshes)), tuple(collections))

    def images(self) -> tuple[str, ...]:
        """Every image read from a file (not packed into the ``.blend``), as the absolute path
        Blender reads it from. ``filepath_from_user`` resolves ``//`` against the ``.blend`` (a
        linked image: its library) and gives native separators on Windows (measured, 5.2.2);
        ``native_pathsep`` turns the backslashes of a Windows-made ``//textures\\road.png``
        into ``/`` on Linux, in case ``filepath_from_user`` keeps them (not measured)."""
        found: list[str] = []
        for image in bpy.data.images:
            if image.source != "FILE" or image.packed_file is not None or not image.filepath:
                continue
            path = image.filepath_from_user()
            if not os.path.isabs(path):
                path = bpy.path.abspath(path, library=image.library)
            found.append(os.path.normpath(bpy.path.native_pathsep(path)))
        return tuple(found)

    def _loaded(self) -> ModuleType:
        if self._addon is None:
            raise RuntimeError("the add-on is not loaded")
        return self._addon

    def _options_type(self, kind: ExportKind) -> type:
        return getattr(self._loaded(), FUNCTIONS[kind][1])

    def _select(self, collection: str | None) -> list[Any] | None:
        """Select ``collection``'s visible meshes (child collections too); None: no collection.

        Returns what is selected: hidden meshes and those in excluded collections cannot be
        selected, and every export works from the selection.
        """
        if collection is None:
            return None
        found = bpy.data.collections.get(collection)
        if found is None:
            raise LookupError(f"the .blend has no collection named {collection!r}")
        bpy.ops.object.select_all(action="DESELECT")
        in_view_layer = bpy.context.view_layer.objects
        for obj in _meshes(found.all_objects):
            if in_view_layer.get(obj.name) is not None:
                obj.select_set(True)
        selected = _meshes(bpy.context.selected_objects)
        if not selected:
            raise LookupError(f"the collection {collection!r} has no visible meshes")
        return selected


def _selectable(meshes: list[Any]) -> set[str]:
    """The names of ``meshes`` an export can select, found as :meth:`BlenderScene._select`
    finds them (hidden, selection disabled or only in excluded collections: left out)."""
    bpy.ops.object.select_all(action="DESELECT")
    in_view_layer = bpy.context.view_layer.objects
    for obj in meshes:
        if in_view_layer.get(obj.name) is not None:
            obj.select_set(True)
    chosen = {obj.name for obj in _meshes(bpy.context.selected_objects)}
    bpy.ops.object.select_all(action="DESELECT")
    return chosen


def _collections(root: Any) -> list[tuple[Any, str | None]]:
    """Every collection under the scene's own, parents first in outliner order, each with its
    parent's name (None directly under the scene); one linked twice is listed once."""
    found: list[tuple[Any, str | None]] = []
    seen: set[str] = set()

    def walk(parent: Any, parent_name: str | None) -> None:
        for child in parent.children:
            if child.name not in seen:
                seen.add(child.name)
                found.append((child, parent_name))
                walk(child, child.name)

    walk(root, None)
    return found


def _object_mode() -> None:
    if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")  # a .blend saved in Edit Mode


def _meshes(objects: Iterable[Any]) -> list[Any]:
    return [obj for obj in objects if obj.type == "MESH"]


def _triangles(objects: Iterable[Any]) -> int:
    """Triangles before modifiers, counted the add-on's way (a polygon of n corners: n - 2)."""
    return sum(max(len(poly.vertices) - 2, 0) for obj in objects for poly in obj.data.polygons)


def _collector(reports: list[Report]) -> Callable[[object, str], None]:
    """The add-on's ``report(levels, text)``: one Report per level in Blender's set of levels."""

    def report(levels: object, text: str) -> None:
        if isinstance(levels, str):
            names = [levels]
        else:
            names = sorted(str(level) for level in cast(Iterable[object], levels))
        reports.extend((name, str(text)) for name in names)

    return report
