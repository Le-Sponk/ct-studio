"""Which materials an outside edit changed (P7-T07a, ARCHITECTURE §8 "Keep & capture").

Compares rszst ``brres-to-json`` output of the course model CT Studio built with the model
after it was edited elsewhere, material by material (matched by name, as presets are). A
material's texture, swap and colour animations live outside its entry (``srts``, ``pats``,
``clrs``, each naming the material it moves: measured 5.11.5), so they count as its fields.

Measured (P7-T07a): ABMatt 1.3.2 saving a plain rszst import changes every material's light
channel colours (``chanData``), even untouched ones; on the model CT Studio builds it changed
only what was edited. A material whose only change is that is reported apart
(``lighting_only``), so such a save cannot capture every material.

A name used in more than one model, or names that differ only in capital letters (one
preset file on Windows), cannot be told apart by presets: ``doubled`` and ``clashing``
name them, and capture refuses when they matter.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import cast

LIGHTING = frozenset({"chanData"})
ANIMATIONS = {"srts": "texture animation", "pats": "texture swap", "clrs": "colour animation"}
WORDS = {
    "alphaCompare": "alpha test",
    "blendMode": "blending",
    "chanData": "lighting colours",
    "colorChanControls": "lighting",
    "cullMode": "which faces are drawn",
    "dstAlpha": "destination alpha",
    "earlyZComparison": "depth test order",
    "flag": "material flags",
    "fogIndex": "fog",
    "indirectStages": "indirect texturing",
    "lightSetIndex": "light set",
    "mIndMatrices": "indirect texturing",
    "mStages": "shading stages",
    "mSwapTable": "colour swap table",
    "samplers": "texture filtering and wrapping",
    "tevColors": "colours",
    "tevKonstColors": "colours",
    "texGens": "texture coordinates",
    "texMatrices": "texture coordinates",
    "xlu": "translucency",
    "zMode": "depth test",
    **ANIMATIONS,
}
_IGNORED = frozenset({"name", "id"})  # the match itself, and the position in the model

type Json = Mapping[str, object]


@dataclass(frozen=True)
class MaterialChange:
    material: str
    fields: tuple[str, ...]  # changed JSON keys or animation kinds, sorted

    @property
    def lighting_only(self) -> bool:
        return set(self.fields) <= LIGHTING

    def described(self) -> str:
        """The changes in plain words, each once: "translucency, which faces are drawn"."""
        words = dict.fromkeys(WORDS.get(field, field) for field in self.fields)
        return ", ".join(words)


@dataclass(frozen=True)
class Changes:
    changed: tuple[MaterialChange, ...]  # by material name
    added: tuple[str, ...]  # only in the edit (new or renamed there)
    removed: tuple[str, ...]  # only in the built model
    doubled: tuple[str, ...] = ()  # in more than one model, and changed in one of them
    clashing: tuple[str, ...] = ()  # the edit's names that differ only in capital letters


def changed_materials(built: Json, edited: Json) -> Changes:
    every_before, every_after = _every_material(built), _every_material(edited)
    before = {name: found[0] for name, found in every_before.items()}
    after = {name: found[0] for name, found in every_after.items()}
    moved_before, moved_after = _animated(built), _animated(edited)
    changed: list[MaterialChange] = []
    for name in sorted(before.keys() & after.keys()):
        old, new = before[name], after[name]
        fields = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
        fields -= _IGNORED
        for kind in ANIMATIONS:
            if moved_before.get((name, kind), []) != moved_after.get((name, kind), []):
                fields.add(kind)
        if fields:
            changed.append(MaterialChange(name, tuple(sorted(fields))))
    return Changes(
        tuple(changed),
        tuple(sorted(after.keys() - before.keys())),
        tuple(sorted(before.keys() - after.keys())),
        _doubled(every_before, every_after),
        _clashing(after),
    )


def _every_material(data: Json) -> dict[str, list[Json]]:
    """Every model's materials by name, in model order (presets match the first)."""
    found: dict[str, list[Json]] = {}
    for model in _list(data.get("models")):
        for material in _list(model.get("materials")):
            name = material.get("name")
            if isinstance(name, str):
                found.setdefault(name, []).append(material)
    return found


def _doubled(before: Mapping[str, list[Json]], after: Mapping[str, list[Json]]) -> tuple[str, ...]:
    names = {n for n, found in (*before.items(), *after.items()) if len(found) > 1}
    return tuple(sorted(n for n in names if before.get(n) != after.get(n)))


def _clashing(after: Mapping[str, Json]) -> tuple[str, ...]:
    folded: dict[str, list[str]] = {}
    for name in after:
        folded.setdefault(name.casefold(), []).append(name)
    return tuple(sorted(n for names in folded.values() if len(names) > 1 for n in names))


def _animated(data: Json) -> dict[tuple[str, str], list[str]]:
    """Per (material, kind), what each animation does to it, as sorted JSON text."""
    moved: dict[tuple[str, str], list[str]] = {}
    for kind in ANIMATIONS:
        for animation in _list(data.get(kind)):
            header = {k: v for k, v in animation.items() if not isinstance(v, list)}
            for material, part in _targets(animation):
                text = json.dumps({"animation": header, "part": part}, sort_keys=True)
                moved.setdefault((material, kind), []).append(text)
    return {key: sorted(texts) for key, texts in moved.items()}


def _targets(value: object) -> Iterator[tuple[str, object]]:
    """The parts of an animation that name a material (``target.materialName``)."""
    if isinstance(value, list):
        for item in cast(list[object], value):
            yield from _targets(item)
        return
    if not isinstance(value, Mapping):
        return
    entry = cast(Json, value)  # JSON objects are str-keyed
    name = _target_name(entry)
    if name is not None:
        yield name, entry
        return
    for item in entry.values():
        yield from _targets(item)


def _target_name(entry: Json) -> str | None:
    target = entry.get("target")
    holder = cast(Json, target) if isinstance(target, Mapping) else entry
    name = holder.get("materialName")
    return name if isinstance(name, str) else None


def _list(value: object) -> list[Json]:
    if not isinstance(value, list):
        return []
    return [cast(Json, item) for item in cast(list[object], value) if isinstance(item, Mapping)]
