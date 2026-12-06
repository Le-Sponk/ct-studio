"""Hand-made inspected scenes and note lookups for the mapping tests (P6-T02b).

Counts follow the inspection's rules: a collection's meshes include its children's.
"""

from __future__ import annotations

from ctstudio.core.bridge.inspection import CollectionInfo, InspectedScene
from ctstudio.core.bridge.mapping import MappingNote
from ctstudio.core.bridge.mapping_names import Part


def scene(*collections: CollectionInfo, flagged: int | None = None) -> InspectedScene:
    meshes = sum(c.meshes for c in collections if c.parent is None)
    top_flagged = sum(c.flagged for c in collections if c.parent is None)
    return InspectedScene(meshes, top_flagged if flagged is None else flagged, collections)


def collection(
    name: str,
    meshes: int = 1,
    flagged: int = 0,
    visible: int | None = None,
    parent: str | None = None,
) -> CollectionInfo:
    unflagged = tuple(f"{name}_mesh{i}" for i in range(meshes - flagged))
    shown = meshes if visible is None else visible
    return CollectionInfo(name, parent, meshes, shown, flagged, unflagged)


def codes(notes: tuple[MappingNote, ...]) -> list[tuple[str, Part]]:
    return [(note.code, note.part) for note in notes]


def one_note(notes: tuple[MappingNote, ...], code: str) -> MappingNote:
    """The one note with ``code`` (asserted, so a missing note fails an assertion)."""
    found = [note for note in notes if note.code == code]
    assert len(found) == 1, f"{code}: {codes(notes)}"
    return found[0]
