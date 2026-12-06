"""Matching Blender collection names to the parts of a track, for ``mapping.py`` (P6-T02b).

Names are compared without letter case, separators (``_ - .`` and spaces), Blender's copy
suffix (``.001``) or camel case (``CourseModel`` is ``course model``). A synonym matches a name
that *is* it or a name whose words *contain* it (``Track Collision``), except the short, common
words in ``EXACT_ONLY``, which match only a whole name: a level called ``Map`` or a
``Sky Lights`` collection is not taken for the minimap or the skybox.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Literal, cast, get_args

from ctstudio.core.bridge.inspection import CollectionInfo

Part = Literal["kcl", "course", "skybox", "minimap"]
PARTS: tuple[Part, ...] = get_args(Part)  # suggestion order: collision first
DEFAULT_SYNONYMS: Mapping[Part, tuple[str, ...]] = {
    "kcl": ("kcl", "collision", "col", "coll"),
    "course": ("course", "course model", "model", "track", "visual"),
    "skybox": ("skybox", "sky", "vrcorn", "background"),
    "minimap": ("minimap", "mini map", "map model", "map"),
}
EXACT_ONLY = frozenset({"col", "model", "sky", "map", "background"})
LABELS: Mapping[Part, str] = {
    "kcl": "collision",
    "course": "course model",
    "skybox": "skybox",
    "minimap": "minimap",
}
EXAMPLES = 3  # synonyms quoted in a "none is named like ..." note
_SEPARATORS = re.compile(r"[\s_.\-]+")
_COPY = re.compile(r"\.\d{3}$")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def normalized(name: str) -> str:
    """``name`` for matching: no copy suffix, letter case, camel case or separators."""
    plain = _CAMEL.sub(" ", _COPY.sub("", name))
    return " ".join(_SEPARATORS.split(plain.casefold())).strip()


def is_copy(name: str) -> bool:
    """Whether ``name`` ends in Blender's copy suffix (``Course.001``)."""
    return _COPY.search(name) is not None


def parse_synonyms(raw: object) -> dict[Part, tuple[str, ...]]:
    """The synonyms with the user's own (``{"kcl": ["Kollision"], ...}``) tried first.

    Raises ``ValueError`` for anything else than a JSON object of known parts to lists of
    names that are not blank.
    """
    if not isinstance(raw, dict):
        raise ValueError("collection synonyms must be a JSON object")
    synonyms = dict(DEFAULT_SYNONYMS)
    for part, names in cast(dict[object, object], raw).items():
        if part not in PARTS:
            raise ValueError(f"unknown part {part!r}; known: {', '.join(PARTS)}")
        if not isinstance(names, list):
            raise ValueError(f"the synonyms for {part} must be a list of names")
        given = cast(list[object], names)
        if not all(isinstance(name, str) and normalized(name) for name in given):
            raise ValueError(f"the synonyms for {part} must be names that are not blank")
        known: Part = part
        synonyms[known] = _unique((*(str(name) for name in given), *DEFAULT_SYNONYMS[known]))
    return synonyms


def _unique(names: Iterable[str]) -> tuple[str, ...]:
    """``names`` without later ones that match an earlier one."""
    kept: dict[str, str] = {}
    for name in names:
        kept.setdefault(normalized(name), name)
    return tuple(kept.values())


def contains(name: str, synonyms: tuple[str, ...]) -> bool:
    """Whether the words of ``name`` contain a synonym that may match part of a name."""
    words = f" {normalized(name)} "
    return any(
        f" {synonym} " in words
        for synonym in map(normalized, synonyms)
        if synonym not in EXACT_ONLY
    )


def part_named(name: str, synonyms: Mapping[Part, tuple[str, ...]]) -> Part | None:
    """The one part ``name`` is named like (exactly, else by containing), or None."""
    exact: list[Part] = [p for p in PARTS if normalized(name) in map(normalized, synonyms[p])]
    contained: list[Part] = [p for p in PARTS if contains(name, synonyms[p])]
    found = exact or contained
    return found[0] if len(found) == 1 else None


def by_exact(
    part: Part, candidates: list[CollectionInfo], synonyms: Mapping[Part, tuple[str, ...]]
) -> CollectionInfo | None:
    """The first candidate named exactly like the part's earliest synonym; originals before
    copies."""
    ordered = sorted(candidates, key=lambda c: is_copy(c.name))
    for synonym in map(normalized, synonyms[part]):
        exact = next((c for c in ordered if normalized(c.name) == synonym), None)
        if exact is not None:
            return exact
    return None


def by_contained(
    part: Part, candidates: list[CollectionInfo], synonyms: Mapping[Part, tuple[str, ...]]
) -> CollectionInfo | None:
    """The first candidate whose name contains one of the part's synonyms and no other part's;
    originals before copies."""
    ordered = sorted(candidates, key=lambda c: is_copy(c.name))
    only = {part}
    return next(
        (c for c in ordered if {p for p in PARTS if contains(c.name, synonyms[p])} == only),
        None,
    )


def examples(synonyms: tuple[str, ...]) -> str:
    """The first synonyms, quoted: ``'kcl', 'collision' or 'col'``."""
    quoted = [f"'{name}'" for name in synonyms[:EXAMPLES]]
    return ", ".join(quoted[:-1]) + f" or {quoted[-1]}"
