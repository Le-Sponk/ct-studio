"""Words of the Blender collections dialog (P6-T02c2): its choices, summary and notes."""

from __future__ import annotations

from collections.abc import Iterable

from ctstudio.core.bridge.inspection import CollectionInfo, Inspection
from ctstudio.core.bridge.mapping import MappingNote

NONE = "(none)"
CHOOSE = "Choose a collection"
NOTHING_TO_SAY = "Nothing to warn about for this choice."
INTRO = (
    "Choose which Blender collection holds each part of the track. A collection's counts "
    "include its child collections, as an export does: selectable meshes are the ones an "
    "export takes, and flagged meshes have a KCL flag in their name and go into the collision."
)


def counted(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def choice(collection: CollectionInfo) -> str:
    """``Props (in Course) — 1 mesh, 1 selectable, 0 flagged``."""
    inside = f" (in {collection.parent})" if collection.parent else ""
    counts = (
        f"{counted(collection.meshes, 'mesh', 'meshes')}, "
        f"{collection.visible} selectable, {collection.flagged} flagged"
    )
    nothing = " (nothing an export can select)" if collection.visible == 0 else ""
    return f"{collection.name}{inside} — {counts}{nothing}"


def missing(name: str) -> str:
    return f"{name} (not in the .blend)"


def summary(inspection: Inspection) -> str:
    scene = inspection.scene
    meshes = counted(scene.meshes, "mesh", "meshes")
    return (
        f"Blender {inspection.blender_version} found {meshes} ({scene.flagged} with a KCL flag) "
        f"in {counted(len(scene.collections), 'collection', 'collections')}."
    )


def notes(found: Iterable[MappingNote]) -> str:
    """One line per note; warnings start with "Warning:", the rest with "Note:"."""
    lines = [f"{'Warning' if n.level == 'warning' else 'Note'}: {n.message}" for n in found]
    return "\n".join(lines) or NOTHING_TO_SAY
