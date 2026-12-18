"""Editing the material override table (P7-T04d1).

The table is ``[components.course_model.materials]``: material name → ``MaterialOverride``.
``set_material`` sets a material's transparency, cull or wrap; ``AUTO`` clears one, so the
material rules derive it again. An override that then sets nothing and holds no keys CT
Studio does not know is dropped: the project file keeps only real choices (a stored "auto"
counts as nothing). Unknown keys are always kept. Neither function changes the table it is
given.

A material's override is found the way the rules find it (``rules.override_key``): by its
DAE name, else by its id. An edit starts from that override and stores it under the name,
so an override saved under the id moves to the name instead of being hidden by a new one;
one left with only unknown keys stays where it was (under a name Blender's "Road" and
"Road.001" share, it would hide the other's).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import cast

from ctstudio.core.materials.dae_map import DaeMaterial
from ctstudio.core.materials.rules import override_key
from ctstudio.core.project.manifest import (
    CULLS,
    TRANSPARENCIES,
    WRAPS,
    Cull,
    MaterialOverride,
    Transparency,
    Wrap,
)

AUTO = "auto"
CULL_CHOICES = (AUTO, *CULLS)
WRAP_CHOICES = (AUTO, *WRAPS)

type Table = Mapping[str, MaterialOverride]


def set_material(
    table: Table,
    material: DaeMaterial,
    materials: Sequence[DaeMaterial],
    *,
    transparency: str | None = None,
    cull: str | None = None,
    wrap_u: str | None = None,
    wrap_v: str | None = None,
) -> dict[str, MaterialOverride]:
    """``table`` with ``material``'s settings set (``materials``: all of the export's);
    None leaves one as it is, ``AUTO`` clears it. ``ValueError`` for a value a setting cannot
    take; nothing changes then."""
    _check("transparency", transparency, TRANSPARENCIES)  # TRANSPARENCIES holds "auto"
    _check("cull", cull, CULL_CHOICES)
    _check("wrap_u", wrap_u, WRAP_CHOICES)
    _check("wrap_v", wrap_v, WRAP_CHOICES)
    result, old, key = _taken(table, material, materials)
    entry = MaterialOverride(
        cast("Transparency | None", _chosen(transparency, old.transparency)),
        cast("Cull | None", _chosen(cull, old.cull)),
        cast("Wrap | None", _chosen(wrap_u, old.wrap_u)),
        cast("Wrap | None", _chosen(wrap_v, old.wrap_v)),
        old.extra,
    )
    return _stored(result, material.name if _sets(entry) else key, entry)


def reset_materials(
    table: Table, chosen: Iterable[DaeMaterial], materials: Sequence[DaeMaterial]
) -> dict[str, MaterialOverride]:
    """``table`` with every setting of the ``chosen`` materials cleared; unknown keys stay."""
    result = dict(table)
    for material in chosen:
        result, old, key = _taken(result, material, materials)
        result = _stored(result, key, MaterialOverride(extra=old.extra))
    return result


def _taken(
    table: Table, material: DaeMaterial, materials: Sequence[DaeMaterial]
) -> tuple[dict[str, MaterialOverride], MaterialOverride, str]:
    """``table`` without ``material``'s override, that override and its key. When that is the
    override under its name, every override it hid goes too: those under the ids of the
    materials with that name (Blender's "Road" and "Road.001" share one), which would apply
    again once it is gone. Their unknown keys stay."""
    names = {m.name for m in materials}
    result = dict(table)
    key = override_key(material, table, names)
    old = result.pop(key, MaterialOverride())
    if key == material.name and key in table:
        for ident in {m.id for m in materials if m.name == key} - names:
            if hidden := result.pop(ident, None):
                result |= {ident: MaterialOverride(extra=hidden.extra)} if hidden.extra else {}
    return result, old, key


def _sets(entry: MaterialOverride) -> bool:
    """Whether ``entry`` sets something. One that only keeps unknown keys stays under its old
    key: under a shared name it would hide the overrides under the other materials' ids."""
    return entry != MaterialOverride(extra=entry.extra)


def _check(setting: str, value: str | None, allowed: tuple[str, ...]) -> None:
    if value is not None and value not in allowed:
        raise ValueError(f"{setting} must be one of {', '.join(allowed)}, not {value!r}")


def _chosen(value: str | None, old: str | None) -> str | None:
    chosen = old if value is None else value
    return None if chosen == AUTO else chosen


def _stored(table: Table, name: str, entry: MaterialOverride) -> dict[str, MaterialOverride]:
    result = dict(table)
    if entry == MaterialOverride():
        result.pop(name, None)
    else:
        result[name] = entry
    return result
