"""``inspection.json``: what a ``.blend`` holds, for choosing its collections (BRIDGE.md).

An inspection job (``Job.inspect``) runs no export; the script inside Blender reports the
scene's mesh objects and its collections, counted with the add-on's own KCL flag rule, so CT
Studio can suggest which collection is the course, the collision, the skybox and the minimap.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ctstudio.core.bridge.files import BridgeFileError, Fields, read_document, write_document

INSPECTION_SCHEMA = "ctstudio-bridge-inspection"


@dataclass(frozen=True)
class CollectionInfo:
    """One Blender collection. Counts take in its child collections, as an export does.

    ``parent`` is None for a collection directly under the scene's own collection.
    ``visible`` meshes are those an export of the collection selects (not hidden, selection
    not disabled, not only in an excluded collection); ``unflagged`` names its meshes without a
    KCL flag in their name.
    """

    name: str
    parent: str | None
    meshes: int
    visible: int
    flagged: int
    unflagged: tuple[str, ...] = ()


@dataclass(frozen=True)
class InspectedScene:
    """The scene's mesh objects (all of them, in a collection or not) and its collections in
    Blender's outliner order, parents before their children."""

    meshes: int
    flagged: int
    collections: tuple[CollectionInfo, ...]


@dataclass(frozen=True)
class Inspection:
    """A finished inspection run."""

    blender_version: str
    addon_version: str
    addon_commit: str
    seconds: float
    scene: InspectedScene


def scene_problem(scene: InspectedScene) -> str | None:
    """The first inconsistency in ``scene``, or None."""
    if scene.flagged > scene.meshes:
        return "'flagged' must not be more than 'meshes'"
    earlier: dict[str, CollectionInfo] = {}
    for index, collection in enumerate(scene.collections):
        problem = _collection_problem(collection, earlier) or _within_problem(
            collection, scene, earlier
        )
        if problem is not None:
            return f"'collections[{index}].{problem[0]}' {problem[1]}"
        earlier[collection.name] = collection
    return None


def _within_problem(
    collection: CollectionInfo, scene: InspectedScene, earlier: dict[str, CollectionInfo]
) -> tuple[str, str] | None:
    """A collection holds no more than the scene, nor than its parent (which includes it)."""
    if collection.meshes > scene.meshes:
        return ("meshes", "must not be more than the scene's 'meshes'")
    if collection.flagged > scene.flagged:
        return ("flagged", "must not be more than the scene's 'flagged'")
    parent = earlier.get(collection.parent or "")
    if parent is not None and collection.meshes > parent.meshes:
        return ("meshes", "must not be more than its parent's")
    if parent is not None and collection.flagged > parent.flagged:
        return ("flagged", "must not be more than its parent's")
    return None


def _collection_problem(
    collection: CollectionInfo, earlier: dict[str, CollectionInfo]
) -> tuple[str, str] | None:
    if not collection.name or collection.name in earlier:
        return ("name", "must be a name no other collection has")
    if collection.parent is not None and collection.parent not in earlier:
        return ("parent", "must name a collection listed before it")
    if collection.visible > collection.meshes:
        return ("visible", "must not be more than 'meshes'")
    if collection.flagged > collection.meshes:
        return ("flagged", "must not be more than 'meshes'")
    if len(collection.unflagged) != collection.meshes - collection.flagged:
        return ("unflagged", "must name every mesh without a KCL flag")
    return None


def write_inspection(path: Path, inspection: Inspection) -> None:
    write_document(
        path,
        INSPECTION_SCHEMA,
        {
            "blender_version": inspection.blender_version,
            "addon_version": inspection.addon_version,
            "addon_commit": inspection.addon_commit,
            "seconds": inspection.seconds,
            "meshes": inspection.scene.meshes,
            "flagged": inspection.scene.flagged,
            "collections": [
                {
                    "name": collection.name,
                    "parent": collection.parent,
                    "meshes": collection.meshes,
                    "visible": collection.visible,
                    "flagged": collection.flagged,
                    "unflagged": list(collection.unflagged),
                }
                for collection in inspection.scene.collections
            ],
        },
    )


def read_inspection(path: Path) -> Inspection:
    """The inspection in ``path``; :class:`BridgeFileError` names the first problem."""
    fields = read_document(path, INSPECTION_SCHEMA)
    scene = InspectedScene(
        meshes=fields.count("meshes"),
        flagged=fields.count("flagged"),
        collections=tuple(_collection(record) for record in fields.records("collections")),
    )
    problem = scene_problem(scene)
    if problem is not None:
        raise BridgeFileError(path, problem)
    return Inspection(
        blender_version=fields.text("blender_version"),
        addon_version=fields.text("addon_version"),
        addon_commit=fields.text("addon_commit"),
        seconds=fields.seconds("seconds"),
        scene=scene,
    )


def _collection(record: Fields) -> CollectionInfo:
    return CollectionInfo(
        name=record.text("name"),
        parent=record.optional_text("parent"),
        meshes=record.count("meshes"),
        visible=record.count("visible"),
        flagged=record.count("flagged"),
        unflagged=record.texts("unflagged"),
    )
