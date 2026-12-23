"""Material rules (P7-T04a): each course-model material's effective transparency and cull.

A setting is the material's override in ``[components.course_model.materials."<name>"]``
where it sets one ("auto" sets none), else derived: transparency from the alpha class of the
pictures the material uses (none → opaque, binary → cutout, translucent → translucent; the
most transparent picture wins), else the defaults (opaque, cull front). ``source`` says which.

Cull names what is drawn: ``front`` (the default) draws the front faces, which ABMatt calls
``inside``; ``back`` draws the back faces (``outside``); ``none`` draws both. ``cutout`` is
applied as not translucent: a real alpha test is not verified with the backends yet (P7-T04
split), and the Materials window says so.

A material is known by two names: the DAE ``name`` (Blender's name without a ``.001``
suffix, which the owner sees and overrides use) and the DAE ``id`` (the add-on's safe form,
spaces and dots made ``_``). Each backend names the BRRES material after one of them
(``NAMING``, measured): captured edits and ``changes`` use that one only, so a material
named like another's id ("Road Main" → id ``Road_Main`` beside "Road_Main" → ``Road_Main_1``)
is never mixed up. An override falls back to the id only when no material has it as a name.

Materials whose BrawlCrate edits were captured keep them (P7-T05 "Captured edits win"): they
get no settings, and ``captured`` marks them.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePath
from typing import Literal

from ctstudio.core.formats.brres import BrresMaterial, BrresModel, CullMode, ModelInfo
from ctstudio.core.materials.dae_map import DaeMaterial
from ctstudio.core.pipelines.brres_backend import BackendId, MaterialSettings
from ctstudio.core.project.manifest import Cull, MaterialOverride, Wrap
from ctstudio.core.textures.analyze import AlphaClass
from ctstudio.core.tools.abmatt_edit import editable_name, layer_name_usable

type Effective = Literal["opaque", "cutout", "translucent"]
type Source = Literal["yours", "textures", "default"]
type Naming = Literal["name", "id"]

NAMING: Mapping[BackendId, Naming] = {"rszst": "name", "abmatt": "id"}  # TOOLS.md, P7-T04a

FROM_ALPHA: Mapping[AlphaClass, Effective] = {
    "none": "opaque",
    "binary": "cutout",
    "translucent": "translucent",
}
_ORDER: tuple[Effective, ...] = ("opaque", "cutout", "translucent")
TO_BACKEND: Mapping[Cull, CullMode] = {"front": "inside", "back": "outside", "none": "none"}
SEE_THROUGH = (
    "See-through materials are drawn after the solid ones and can show through each other in "
    'the wrong order (the "Harry Potter" effect). Cut-out will avoid that where edges can be '
    "hard, but it is built as solid for now."
)
BOTH_SIDES = "Drawing both sides costs more; use it only where both sides can be seen."


@dataclass(frozen=True)
class MaterialRule:
    name: str  # the DAE name: Blender's name without a .001 suffix (shown to the owner)
    id: str  # the DAE id: the add-on's safe form of the name
    textures: tuple[str, ...]  # picture file names, as the export wrote them
    unread: tuple[str, ...]  # pictures of ``textures`` that could not be read (no alpha class)
    transparency: Effective
    transparency_source: Source
    cull: Cull
    cull_source: Source
    wrap_u: Wrap  # how the textures continue past their edge across (U) and down (V)
    wrap_v: Wrap
    wrap_u_source: Source  # "yours" when the override sets it; else the importers' repeat
    wrap_v_source: Source
    captured: bool  # BrawlCrate edits were captured: the build keeps them

    def key(self, naming: Naming) -> str:
        """The BRRES material's name under ``naming``."""
        return self.name if naming == "name" else self.id

    @property
    def tiles(self) -> bool:
        """Some direction repeats or mirrors, so the textures need mipmaps."""
        return repeats(self.wrap_u, self.wrap_v)

    @property
    def hints(self) -> tuple[str, ...]:
        found = (SEE_THROUGH,) if self.transparency == "translucent" else ()
        return found + ((BOTH_SIDES,) if self.cull == "none" else ())


@dataclass(frozen=True)
class Changes:
    settings: tuple[MaterialSettings, ...]  # only what the imported model lacks
    absent: tuple[str, ...]  # rules (not captured) whose material the model lacks, by name
    unnamable: tuple[str, ...]  # rules needing settings that ABMatt cannot address, by name
    blocking: tuple[str, ...] = ()  # imported names that stop ABMatt opening the model at all


def material_rules(
    materials: Sequence[DaeMaterial],
    alpha: Mapping[str, AlphaClass],
    overrides: Mapping[str, MaterialOverride],
    *,
    captured: Collection[str] = (),
    naming: Naming,
) -> tuple[MaterialRule, ...]:
    """One rule per material of the exported DAE, in its order.

    ``alpha`` holds each readable picture's alpha class; unreadable pictures are left out.
    ``captured`` holds BRRES material names under ``naming`` (the backend that captured them:
    P7-T05 must keep that backend with the capture). An override is found by the material's
    name; one keyed by its id counts only when no material has that id as its name, and is
    ignored when the name has one too (the name wins)."""
    names = {m.name for m in materials}
    rules: list[MaterialRule] = []
    for material in materials:
        entry = _entry(material, overrides, names)
        transparency, transparency_source = _transparency(entry, material.textures, alpha)
        cull, cull_source = (entry.cull, "yours") if entry.cull else ("front", "default")
        rule = MaterialRule(
            material.name,
            material.id,
            material.textures,
            tuple(t for t in material.textures if t not in alpha),
            transparency,
            transparency_source,
            cull,
            cull_source,
            *_wrap(entry),
            (material.name if naming == "name" else material.id) in captured,
        )
        rules.append(rule)
    return tuple(rules)


def picture_tiling(
    materials: Sequence[DaeMaterial], overrides: Mapping[str, MaterialOverride]
) -> dict[str, bool]:
    """Each picture the DAE's materials use, by stem (the TEX0 name the importers give it),
    → whether some material using it repeats or mirrors it (P7-T04c1): the Textures window
    recommends mipmaps only for those."""
    names = {m.name for m in materials}
    tiling: dict[str, bool] = {}
    for material in materials:
        wrap_u, wrap_v, _, _ = _wrap(_entry(material, overrides, names))
        for picture in material.textures:
            stem = PurePath(picture).stem
            tiling[stem] = tiling.get(stem, False) or repeats(wrap_u, wrap_v)
    return tiling


def _entry(
    material: DaeMaterial, overrides: Mapping[str, MaterialOverride], names: Collection[str]
) -> MaterialOverride:
    return overrides.get(override_key(material, overrides, names)) or MaterialOverride()


def override_key(
    material: DaeMaterial, overrides: Mapping[str, MaterialOverride], names: Collection[str]
) -> str:
    """The key of ``material``'s override: its name, else its id when only the id has one and
    no material (of ``names``) is named that; the name when it has none (a new one's key)."""
    if material.name not in overrides and material.id not in names and material.id in overrides:
        return material.id
    return material.name


def repeats(wrap_u: str, wrap_v: str) -> bool:
    """A texture wrapped so repeats or mirrors in some direction (it needs mipmaps)."""
    return wrap_u != "clamp" or wrap_v != "clamp"


def _wrap(entry: MaterialOverride) -> tuple[Wrap, Wrap, Source, Source]:
    """The effective wrap and its sources: the override's, else repeat (both importers'
    default, measured)."""
    u_source: Source = "yours" if entry.wrap_u else "default"
    v_source: Source = "yours" if entry.wrap_v else "default"
    return entry.wrap_u or "repeat", entry.wrap_v or "repeat", u_source, v_source


def texture_tiling(models: Iterable[BrresModel]) -> dict[str, bool]:
    """Each texture the layers of ``models`` use → whether some layer repeats or mirrors it
    (P7-T04b); a texture only clamped layers use needs no mipmaps."""
    tiling: dict[str, bool] = {}
    layers = (layer for m in models for material in m.materials for layer in material.layers)
    for layer in (layer for layer in layers if layer.texture):
        tiles = repeats(layer.wrap_s, layer.wrap_t)
        tiling[layer.texture] = tiling.get(layer.texture, False) or tiles
    return tiling


def unknown_overrides(
    materials: Sequence[DaeMaterial], overrides: Mapping[str, MaterialOverride]
) -> tuple[str, ...]:
    """Overrides for materials the model does not have (kept: the material may come back), and
    those keyed by a material's id that its name's override hides."""
    names = {m.name for m in materials}
    used = {override_key(m, overrides, names) for m in materials}
    return tuple(name for name in overrides if name not in used)


def changes(rules: Sequence[MaterialRule], info: ModelInfo, model: str, naming: Naming) -> Changes:
    """What ``model`` in ``info`` (imported by a backend naming materials by ``naming``) needs
    to follow ``rules``: only what differs, so a model that already follows them needs no
    tool. Captured materials are left alone; rules whose material the model lacks (or a model
    ``info`` lacks) are ``absent``.

    A BRRES name with spaces or non-ASCII letters (rszst keeps Blender's; the add-on's ids
    keep non-ASCII letters) cannot be named in an ABMatt command (measured 2026-12-18): such
    rules are ``unnamable`` and get no settings; renaming the material in Blender (letters,
    digits, ``_``) fixes it. A rule that changes wrap is also ``unnamable`` when one of the
    material's pictures has such a name or is only a number; then the picture is what to
    rename. ABMatt 1.3.2 cannot open a BRRES holding a material with a
    non-ASCII name at all (measured: exit -1): then every rule needing settings is
    ``unnamable`` and ``blocking`` names the materials to rename."""
    current = _current(info, model)
    blocking = tuple(name for name in current if not name.isascii())
    plans = [
        (rule.name, _plan(rule, current.get(rule.key(naming)), model, bool(blocking)))
        for rule in rules
        if not rule.captured
    ]
    return _collect(plans, blocking)


def _collect(
    plans: Sequence[tuple[str, MaterialSettings | _Absent | _Unnamable | None]],
    blocking: tuple[str, ...],
) -> Changes:
    return Changes(
        tuple(p for _, p in plans if isinstance(p, MaterialSettings)),
        tuple(name for name, p in plans if isinstance(p, _Absent)),
        tuple(name for name, p in plans if isinstance(p, _Unnamable)),
        blocking,
    )


class _Absent:
    """The model lacks the rule's material."""


class _Unnamable:
    """The rule needs settings ABMatt cannot make."""


def _plan(
    rule: MaterialRule, material: BrresMaterial | None, model: str, blocked: bool
) -> MaterialSettings | _Absent | _Unnamable | None:
    if material is None:
        return _Absent()
    setting = _setting(rule, material, model)
    if setting is not None and (blocked or not _addressable(setting, material)):
        return _Unnamable()
    return setting


def _current(info: ModelInfo, model: str) -> dict[str, BrresMaterial]:
    """The materials of ``model`` in ``info`` by name; none when ``info`` lacks the model."""
    found = next((m for m in info.models if m.name == model), None)
    return {m.name: m for m in found.materials} if found is not None else {}


def _setting(rule: MaterialRule, material: BrresMaterial, model: str) -> MaterialSettings | None:
    """What ``material`` (as imported) lacks to follow ``rule``; None when nothing."""
    translucent = rule.transparency == "translucent"
    cull = TO_BACKEND[rule.cull]
    wrap_u = rule.wrap_u if any(x.wrap_s != rule.wrap_u for x in material.layers) else None
    wrap_v = rule.wrap_v if any(x.wrap_t != rule.wrap_v for x in material.layers) else None
    same = (material.translucent, material.cull) == (translucent, cull)
    if same and wrap_u is None and wrap_v is None:
        return None
    return MaterialSettings(
        model,
        material.name,
        translucent=None if material.translucent == translucent else translucent,
        cull=None if material.cull == cull else cull,
        wrap_u=wrap_u,
        wrap_v=wrap_v,
    )


def _addressable(setting: MaterialSettings, material: BrresMaterial) -> bool:
    """An ABMatt command can name the material and, for a wrap, each of its layers."""
    wraps = setting.wrap_u is not None or setting.wrap_v is not None
    layers = (x.texture for x in material.layers) if wraps else ()
    return editable_name(setting.material) and all(layer_name_usable(name) for name in layers)


def _transparency(
    entry: MaterialOverride, textures: Sequence[str], alpha: Mapping[str, AlphaClass]
) -> tuple[Effective, Source]:
    if entry.transparency is not None and entry.transparency != "auto":
        return entry.transparency, "yours"
    known: list[Effective] = [FROM_ALPHA[alpha[t]] for t in textures if t in alpha]
    if not known:
        return "opaque", "default"
    return max(known, key=_ORDER.index), "textures"
