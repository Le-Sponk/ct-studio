"""The course model's pipeline run (P7-T05a3): from the Blender export to the staged BRRES.

``make_course_model`` works in a fresh work folder the caller gives (and removes):

1. ``course_pictures.prepare_export`` copies the export so the import reads every picture;
2. the captured BrawlCrate edits (``*.rspreset`` only: backups beside them are not passed)
   go to the import, which reapplies them (ADR-012);
3. ``import_model`` makes model ``course`` with the mipmaps the Textures window recommends
   by default (``recommend.MIPMAP_MOST``, none below ``MIPMAP_SMALLEST``), so a repeating
   texture left as recommended needs no second encode;
4. ``course_textures.texture_plan`` → ``set_texture_formats`` (captured materials' textures
   left alone);
5. ``rules.material_rules`` → ``changes`` → ``apply_material_settings`` (captured materials
   left alone); without ABMatt (the rszst backend's material tool) the model is built without
   them, with a note (P7-T05 plan: RiiStudio CLI alone builds with a warning);
5b. the project's ABMatt command file, when there is one (P7-T06b1): after CT Studio's own
   settings, so its lines win; without ABMatt the build stops, as the file was asked for;
6. CT Studio's own reader checks the result (owner decision 2026-12-18: every build), so a
   damaged archive stops the build with the reader's message;
7. only ``course_model.brres`` is moved to ``target``: the backends' backups stay in the work
   folder, since the assemble step packs every file of the stage folder.

The result holds the model as read and plain notes for the build log and the course model
card: pictures changed or left, textures left, edits kept (and edits kept for materials the
model no longer has), settings not applied and why. ``work`` must be on the stage folder's
drive (``os.replace``): the build node makes it inside the project's ``.ctstudio`` folder.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePath

from ctstudio.core.formats.brres import ModelInfo, read_model
from ctstudio.core.materials.dae_map import material_textures
from ctstudio.core.materials.rules import (
    NAMING,
    Changes,
    MaterialRule,
    changes,
    material_rules,
    picture_tiling,
)
from ctstudio.core.pipelines.brres_backend import (
    BackendUnsupported,
    BrresBackend,
    CommandFile,
    ImportOptions,
)
from ctstudio.core.pipelines.course_pictures import prepare_export
from ctstudio.core.pipelines.course_textures import texture_plan
from ctstudio.core.project.manifest import MaterialOverride, TextureOverride
from ctstudio.core.textures.analyze import AlphaClass, TextureAnalysis, TextureReadError
from ctstudio.core.textures.recommend import MIPMAP_MOST, MIPMAP_SMALLEST
from ctstudio.core.tools.abmatt_edit import editable_name, layer_name_usable

MODEL = "course"
BRRES = "course_model.brres"
PRESET = "*.rspreset"
RENAME = "Rename it in Blender (letters, digits and _), then build again."


@dataclass(frozen=True)
class CourseModelInput:
    dae: Path  # the export's model
    pictures: tuple[Path, ...]  # the export's pictures
    analyses: Mapping[str, TextureAnalysis | TextureReadError]  # by picture file name
    textures: Mapping[str, TextureOverride]  # [components.course_model.textures]
    materials: Mapping[str, MaterialOverride]  # [components.course_model.materials]
    captured: Path | None = None  # the folder of captured edits (``*.rspreset``)
    commands: CommandFile | None = None  # the project's ABMatt command file (P7-T06b1)
    import_args: tuple[str, ...] = ()  # extra_import_args, already checked (P7-T06b2)


@dataclass(frozen=True)
class ModelNote:
    code: str  # e.g. "picture_converted", "texture_stand_in", "material_kept"
    text: str


@dataclass(frozen=True)
class CourseModelResult:
    brres: Path  # ``target``
    info: ModelInfo  # as CT Studio's reader read it
    notes: tuple[ModelNote, ...]


def make_course_model(
    backend: BrresBackend, given: CourseModelInput, work: Path, target: Path, *, model: str = MODEL
) -> CourseModelResult:
    """Build ``target`` (the stage folder's ``course_model.brres``) from ``given``, using
    ``work`` (a new empty folder); ``model`` names the model inside (P7-T09 builds others).
    Tool and reader errors pass through; ``target`` is then untouched."""
    prepared = prepare_export(given.dae, given.pictures, work / "export")
    presets = _presets(given.captured, work / "presets")
    brres = work / BRRES
    options = ImportOptions(MIPMAP_MOST, MIPMAP_SMALLEST, presets, given.import_args)
    info = backend.import_model(prepared.dae, brres, model, options)
    naming = NAMING[backend.id]
    materials = material_textures(given.dae)
    rules = material_rules(
        materials, _alpha(given), given.materials, captured=_captured(presets), naming=naming
    )
    plan = texture_plan(
        prepared.pictures,
        given.analyses,
        given.textures,
        info,
        captured=_held(rules),
        tiling=picture_tiling(materials, given.materials),
    )
    if plan.specs:
        info = backend.set_texture_formats(brres, plan.specs)
    wanted = changes(rules, info, model, naming)
    missing = _apply(backend, brres, wanted)
    if given.commands is not None:
        backend.run_material_commands(brres, given.commands)
    info = read_model(brres)  # every build is checked with CT Studio's own reader
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(brres, target)
    notes = [ModelNote(f"picture_{n.done}", n.text) for n in prepared.notes]
    notes += [ModelNote(f"texture_{n.kept}", n.text) for n in plan.notes]
    notes += _material_notes(rules, wanted, naming) + missing
    notes += _orphans(_captured(presets), info)
    return CourseModelResult(target, info, tuple(notes))


def _apply(backend: BrresBackend, brres: Path, wanted: Changes) -> list[ModelNote]:
    """Apply ``wanted``'s settings; a backend without its material tool builds without them."""
    if not wanted.settings:
        return []
    try:
        backend.apply_material_settings(brres, wanted.settings)
    except BackendUnsupported as missing:
        if missing.operation != "apply_material_settings":
            raise
        names = ", ".join(s.material for s in wanted.settings)
        text = f"Material settings were not applied ({names}): {missing.user_message}"
        return [ModelNote("material_tool_missing", f"{text} {missing.hint or ''}".rstrip())]
    return []


def _orphans(captured: Sequence[str], info: ModelInfo) -> list[ModelNote]:
    """Captured edits for materials the model no longer has: the import skips them."""
    have = {m.name for model in info.models for m in model.materials}
    return [
        ModelNote(
            "material_orphan",
            f"Your BrawlCrate edits for material {name} were kept but not used: the model has "
            "no material of that name now. Give it that name again in Blender, or forget "
            f"those edits ({FORGET_WHERE}{forget_command(name)}).",
        )
        for name in captured
        if name not in have
    ]


def forget_command(material: str) -> str:
    """The command that forgets a material's captured edits (P7-T07b), quoted when needed. A
    name no shell takes as it is inside double quotes (``"$`%!\\``, a leading ``-``,
    control characters) is not printed: CAPTURED.txt lists it."""
    if (
        not material
        or material[0] == "-"
        or not material.isprintable()
        or _UNQUOTABLE & set(material)
    ):
        return "ctstudio forget --material with the name CAPTURED.txt lists"
    plain = all(c.isalnum() or c in "_-." for c in material)
    return f"ctstudio forget --material {material if plain else f'{chr(34)}{material}{chr(34)}'}"


_UNQUOTABLE = frozenset('"$`%!\\')
FORGET_WHERE = "Project → Course materials…, or "  # the window's Forget (P7-T07c1)


def _kept(rule: MaterialRule, naming: str) -> str:
    """A captured material keeps its edits; say which of your own settings were skipped."""
    yours = [
        what
        for what, source in (
            ("transparency", rule.transparency_source),
            ("which faces are drawn", rule.cull_source),
            (
                "texture wrap",
                "yours" if "yours" in (rule.wrap_u_source, rule.wrap_v_source) else "",
            ),
        )
        if source == "yours"
    ]
    if not yours:
        return f"{rule.name}: kept your BrawlCrate edits."
    return (
        f"{rule.name}: kept your BrawlCrate edits, so your settings for it "
        f"({', '.join(yours)}) were not used. To use them instead, forget those edits "
        f"({FORGET_WHERE}{forget_command(rule.name if naming == 'name' else rule.id)})."
    )


def _alpha(given: CourseModelInput) -> dict[str, AlphaClass]:
    """Each readable picture's alpha class, by picture file name."""
    found = given.analyses.items()
    return {name: a.alpha for name, a in found if isinstance(a, TextureAnalysis)}


def _captured(presets: Path | None) -> tuple[str, ...]:
    """The materials with captured edits (a preset is named after its material)."""
    return tuple(p.stem for p in presets.glob(PRESET)) if presets else ()


def _held(rules: Sequence[MaterialRule]) -> tuple[str, ...]:
    """The pictures captured materials use: their textures keep the captured edits too."""
    return tuple(picture for rule in rules if rule.captured for picture in rule.textures)


def _presets(captured: Path | None, folder: Path) -> Path | None:
    """The captured edits copied without the backups beside them; None when there are none."""
    found = sorted(captured.glob(PRESET)) if captured is not None and captured.is_dir() else []
    if not found:
        return None
    folder.mkdir(parents=True)
    for preset in found:
        shutil.copyfile(preset, folder / preset.name)
    return folder


def _material_notes(rules: Sequence[MaterialRule], wanted: Changes, naming: str) -> list[ModelNote]:
    by_name = {rule.name: rule for rule in rules}
    notes = [ModelNote("material_kept", _kept(r, naming)) for r in rules if r.captured]
    notes += [
        ModelNote(
            "material_absent",
            f"{name}: this material is not in the built model, so its settings were not used.",
        )
        for name in wanted.absent
    ]
    if wanted.blocking:
        names = ", ".join(wanted.blocking)
        notes.append(
            ModelNote(
                "material_blocking",
                f"No material settings were applied: ABMatt cannot open a model with a "
                f"material named with letters outside A-Z ({names}). {RENAME}",
            )
        )
    notes += [
        ModelNote("material_unnamable", _unnamable(by_name[name], naming))
        for name in wanted.unnamable
        if not wanted.blocking
    ]
    return notes


def _unnamable(rule: MaterialRule, naming: str) -> str:
    """What to rename so ABMatt can name the material and its pictures' layers."""
    key = rule.name if naming == "name" else rule.id
    if not editable_name(key):
        return (
            f"{rule.name}: its settings were not applied: the name has spaces or accents. {RENAME}"
        )
    pictures = [p for p in rule.textures if not layer_name_usable(PurePath(p).stem)]
    named = ", ".join(pictures) or "its pictures"
    return (
        f"{rule.name}: its wrap setting was not applied: ABMatt cannot name the picture "
        f"{named} (spaces, accents, or only a number). Rename the picture in Blender "
        "(letters, digits and _), then build again."
    )
