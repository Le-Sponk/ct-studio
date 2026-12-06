"""Suggest which Blender collection is each part of the track, from an :class:`Inspection`.

Used when a project gets its ``.blend`` (the mapping dialog, P6-T02c, shows the suggestion and
lets the user change it). Each part gets the collection named exactly like it, else one whose
name contains its synonym (``mapping_names.py``), each collection serving one part; collision
then falls back to the collection with the most meshes with a KCL flag (fewest without on a
tie) among those not named like any part. A collection an export could select nothing from is
never suggested, and one that shares meshes with an already chosen collection (its parent or
child) only when nothing else fits at that step; a note then says so, because exports include
child collections. ``review`` gives the notes for a choice the user made in that dialog.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from ctstudio.core.bridge.inspection import CollectionInfo, InspectedScene
from ctstudio.core.bridge.mapping_names import (
    DEFAULT_SYNONYMS,
    LABELS,
    PARTS,
    Part,
    by_contained,
    by_exact,
    examples,
    part_named,
)

NAMES_SHOWN = 5  # unflagged meshes named in a note before "and N more"
Level = Literal["warning", "info"]
Synonyms = Mapping[Part, tuple[str, ...]]
Chosen = Mapping[Part, CollectionInfo | None]


@dataclass(frozen=True)
class MappingNote:
    """Something the user should know about the suggestion, for one part."""

    level: Level
    code: str
    part: Part
    message: str


@dataclass(frozen=True)
class SuggestedMapping:
    """The suggested collection per part (None: no collection; the minimap is then made from
    the collision) and what to tell the user about it."""

    collections: Mapping[Part, str | None]
    notes: tuple[MappingNote, ...] = ()


def suggest(scene: InspectedScene, synonyms: Synonyms = DEFAULT_SYNONYMS) -> SuggestedMapping:
    """The suggested collection per part, and notes about each choice."""
    parents = {c.name: c.parent for c in scene.collections}
    usable = [c for c in scene.collections if c.visible > 0]
    chosen = _choose(usable, parents, synonyms)
    notes = _unselectable(scene, chosen, parents, synonyms)
    for part in PARTS:
        found = chosen[part]
        if found is None:
            notes.append(_missing(part, scene, usable, synonyms))
        else:
            notes.extend(_notes(part, found, scene))
    notes.extend(_overlaps(chosen, parents))
    return SuggestedMapping({p: c.name if c else None for p, c in chosen.items()}, tuple(notes))


def review(
    scene: InspectedScene,
    chosen: Mapping[Part, str | None],
    synonyms: Synonyms = DEFAULT_SYNONYMS,
) -> tuple[MappingNote, ...]:
    """The notes for a collection per part the user chose (None or missing: no collection).

    The same notes as ``suggest`` about each chosen collection and their overlaps; a name the
    scene does not have (a saved mapping the ``.blend`` lost) and a part without a collection
    are each said, worded for a choice rather than a suggestion. For a part without one, the
    note says what the suggestion found (a collection that looks like it, where the meshes
    with a KCL flag are, a collection named like it that has nothing selectable).
    """
    hint = suggest(scene, synonyms)
    by_name = {c.name: c for c in scene.collections}
    picked: Chosen = {part: by_name.get(chosen.get(part) or "") for part in PARTS}
    notes = [n for part in PARTS for n in _part(part, chosen.get(part), picked[part], scene, hint)]
    notes.extend(
        n for n in hint.notes if n.code == "MAPPING_NOT_SELECTABLE" and picked[n.part] is None
    )
    notes.extend(_overlaps(picked, {c.name: c.parent for c in scene.collections}))
    return tuple(notes)


def _part(
    part: Part,
    name: str | None,
    found: CollectionInfo | None,
    scene: InspectedScene,
    hint: SuggestedMapping,
) -> list[MappingNote]:
    """The notes for one part's choice: the chosen collection, a lost name, or none chosen."""
    if found is not None:
        return _empty(part, found) or _notes(part, found, scene)
    return [_gone(part, name) if name else _unchosen(part, hint)]


def _empty(part: Part, found: CollectionInfo) -> list[MappingNote]:
    if found.meshes:
        return []
    text = f"'{found.name}' holds no meshes, so the {LABELS[part]} would be empty."
    return [MappingNote("warning", "MAPPING_EMPTY", part, text)]


def _gone(part: Part, name: str) -> MappingNote:
    text = (
        f"'{name}', saved for the {LABELS[part]}, is not in the .blend any more; "
        "choose another collection."
    )
    return MappingNote("warning", "MAPPING_GONE", part, text)


_IN_BLENDER = "meshes in a collection in Blender, then choose it."
_UNCHOSEN: Mapping[Part, tuple[Level, str, str]] = {  # what to do about a part without one
    "kcl": ("warning", "MAPPING_NO_KCL", f"put the collision {_IN_BLENDER}"),
    "course": ("warning", "MAPPING_NO_COURSE", f"put the course model {_IN_BLENDER}"),
    "skybox": ("info", "MAPPING_NO_SKYBOX", "give the skybox a file, or choose one."),
    "minimap": ("info", "MAPPING_MINIMAP_FROM_KCL", "it will be made from the collision."),
}


def _unchosen(part: Part, hint: SuggestedMapping) -> MappingNote:
    level, code, then = _UNCHOSEN[part]
    name = hint.collections[part]
    if part != "minimap" and name is not None:
        then = f"'{name}' looks like it; choose it."
    elif part != "minimap":  # the suggestion said why it found none, and what to do
        said = [n for n in hint.notes if n.part == part and n.code == code]
        if said:
            return said[0]
    return MappingNote(level, code, part, f"No collection is chosen for the {LABELS[part]}; {then}")


def _choose(
    usable: list[CollectionInfo], parents: Mapping[str, str | None], synonyms: Synonyms
) -> dict[Part, CollectionInfo | None]:
    """By name for every part, each collection serving one part; then collision by flags."""
    chosen: dict[Part, CollectionInfo | None] = {}
    for part in PARTS:
        chosen[part] = _first_free(
            lambda cs, p=part: by_exact(p, cs, synonyms), usable, chosen, parents
        ) or _first_free(lambda cs, p=part: by_contained(p, cs, synonyms), usable, chosen, parents)
    if chosen["kcl"] is None:
        unnamed = [c for c in usable if part_named(c.name, synonyms) is None]
        chosen["kcl"] = _first_free(_by_flags, unnamed, chosen, parents)
    return chosen


def _first_free(
    pick: Callable[[list[CollectionInfo]], CollectionInfo | None],
    candidates: list[CollectionInfo],
    chosen: Chosen,
    parents: Mapping[str, str | None],
) -> CollectionInfo | None:
    """``pick`` among the candidates not chosen yet that share no meshes with a chosen one;
    else among those that do."""
    taken = [c.name for c in chosen.values() if c is not None]
    free = [c for c in candidates if c.name not in taken]
    apart = [c for c in free if not _shares_meshes(c.name, taken, parents)]
    return pick(apart) or pick([c for c in free if c not in apart])


def _shares_meshes(name: str, taken: list[str], parents: Mapping[str, str | None]) -> bool:
    """Whether ``name`` is inside, or holds, one of the ``taken`` collections."""
    return any(_related(name, other, parents) for other in taken)


def ancestors(name: str, parents: Mapping[str, str | None]) -> list[str]:
    """The collections ``name`` is inside of, nearest first."""
    found: list[str] = []
    parent = parents.get(name)
    while parent is not None and parent not in found:
        found.append(parent)
        parent = parents.get(parent)
    return found


def _related(one: str, other: str, parents: Mapping[str, str | None]) -> bool:
    return one in ancestors(other, parents) or other in ancestors(one, parents)


def _by_flags(candidates: list[CollectionInfo]) -> CollectionInfo | None:
    """The candidate with the most flagged meshes, then the fewest unflagged ones."""
    flagged = [c for c in candidates if c.flagged > 0]
    return min(flagged, key=lambda c: (-c.flagged, len(c.unflagged)), default=None)


def _unselectable(
    scene: InspectedScene, chosen: Chosen, parents: Mapping[str, str | None], synonyms: Synonyms
) -> list[MappingNote]:
    """A note for each collection named like a part that an export could select nothing from,
    unless it is inside the collection chosen for that part (its meshes are counted there)."""
    notes: list[MappingNote] = []
    for collection in scene.collections:
        named = part_named(collection.name, synonyms)
        if collection.visible > 0 or named is None:
            continue
        holder = chosen[named]
        if holder is not None and holder.name in ancestors(collection.name, parents):
            continue
        notes.append(
            MappingNote(
                "warning",
                "MAPPING_NOT_SELECTABLE",
                named,
                f"'{collection.name}' looks like the {LABELS[named]}, but every mesh in it is "
                "hidden or cannot be selected, so an export would take nothing from it.",
            )
        )
    return notes


def _notes(part: Part, found: CollectionInfo, scene: InspectedScene) -> list[MappingNote]:
    notes: list[MappingNote] = []
    if found.visible < found.meshes:
        hidden = found.meshes - found.visible
        notes.append(
            MappingNote(
                "warning",
                "MAPPING_HIDDEN",
                part,
                f"{_meshes(hidden)} in '{found.name}' {_are(hidden)} hidden or cannot be "
                f"selected and will not be exported.",
            )
        )
    if part == "kcl":
        notes.extend(_kcl_notes(found, scene))
    return notes


def _kcl_notes(found: CollectionInfo, scene: InspectedScene) -> list[MappingNote]:
    notes: list[MappingNote] = []
    if found.unflagged:
        count = len(found.unflagged)
        shown = ", ".join(found.unflagged[:NAMES_SHOWN])
        more = count - NAMES_SHOWN
        rest = f" and {more} more" if more > 0 else ""
        notes.append(
            MappingNote(
                "warning",
                "MAPPING_KCL_UNFLAGGED",
                "kcl",
                f"{_meshes(count)} in '{found.name}' {_have(count)} no KCL flag in "
                f"{_its(count)} name and will be left out of the collision: {shown}{rest}.",
            )
        )
    outside = scene.flagged - found.flagged
    if outside > 0:
        notes.append(
            MappingNote(
                "warning",
                "MAPPING_KCL_FLAGS_OUTSIDE",
                "kcl",
                f"{_meshes(outside)} with a KCL flag {_are(outside)} outside '{found.name}' "
                "and will not be in the collision.",
            )
        )
    return notes


def _overlaps(chosen: Chosen, parents: Mapping[str, str | None]) -> list[MappingNote]:
    """A note for each chosen collection that contains another chosen one."""
    notes: list[MappingNote] = []
    for outer in PARTS:
        for inner in PARTS:
            big, small = chosen[outer], chosen[inner]
            if big is None or small is None or big.name not in ancestors(small.name, parents):
                continue
            if outer == "kcl" and small.flagged == 0:
                continue  # meshes without a flag stay out of the collision anyway
            then = (
                f"the {_meshes(small.flagged)} with a KCL flag in it will also be in the collision"
                if outer == "kcl"
                else f"the {LABELS[outer]} will also include the {LABELS[inner]} meshes"
            )
            notes.append(
                MappingNote(
                    "warning",
                    "MAPPING_OVERLAP",
                    outer,
                    f"'{big.name}' ({LABELS[outer]}) contains '{small.name}' ({LABELS[inner]}), "
                    f"so {then}.",
                )
            )
    return notes


def _missing(
    part: Part, scene: InspectedScene, usable: Sequence[CollectionInfo], synonyms: Synonyms
) -> MappingNote:
    if part == "minimap":
        text = "No collection looks like the minimap; it will be made from the collision."
        return MappingNote("info", "MAPPING_MINIMAP_FROM_KCL", part, text)
    if part == "skybox":
        text = "No collection looks like the skybox; choose one, or give the skybox a file."
        return MappingNote("info", "MAPPING_NO_SKYBOX", part, text)
    if part == "kcl":
        why = (
            f"none is named like {examples(synonyms['kcl'])}, and {_flags(scene, usable, synonyms)}"
        )
        return MappingNote("warning", "MAPPING_NO_KCL", part, f"No collision collection: {why}.")
    text = (
        f"No collection looks like the course model (named like {examples(synonyms['course'])}); "
        "choose one."
    )
    return MappingNote("warning", "MAPPING_NO_COURSE", part, text)


def _flags(scene: InspectedScene, usable: Sequence[CollectionInfo], synonyms: Synonyms) -> str:
    """Where the meshes with a KCL flag are, when no collection was chosen for the collision."""
    if not scene.flagged:
        return "no mesh has a KCL flag in its name"
    for holder in sorted(usable, key=lambda c: -c.flagged):
        named = part_named(holder.name, synonyms)
        if holder.flagged > 0 and named is not None:
            return (
                f"the meshes with a KCL flag are in '{holder.name}', which is named like the "
                f"{LABELS[named]}; choose it for the collision too if they share one collection"
            )
    return "the meshes with a KCL flag are in no collection an export can select"


def _meshes(count: int) -> str:
    return f"{count} mesh" if count == 1 else f"{count} meshes"


def _are(count: int) -> str:
    return "is" if count == 1 else "are"


def _have(count: int) -> str:
    return "has" if count == 1 else "have"


def _its(count: int) -> str:
    return "its" if count == 1 else "their"
