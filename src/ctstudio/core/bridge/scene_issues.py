"""The scene checks of a finished export as Issues (P6-T04b; BRIDGE.md "Problems as Issues").

Severities: only an image Blender cannot find stops the build (``error``): the Collada file
still names it (``<init_from>``), so building the course model from it (ABMatt) fails. The
rest warns, as it still exports and the game does not crash: collision beyond the coordinate
limit (items may misbehave out there; boundary planes often reach far), meshes the KCL export
leaves out for lacking a flag, Collada faces without a material (exported plain), images
generated inside Blender and never saved (exported plain), packed images that also exist as
a file on disk (the export copies that file, which may be older), and checks that could not
be made.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ctstudio.core.bridge.result import ExportResult
from ctstudio.core.bridge.scene_checks import KCL_LIMIT, SceneChecks
from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.validation.issues import Issue, Severity

SHOWN = 5  # names listed in a message; the rest are counted


@dataclass(frozen=True)
class _Rule:
    """One list of :class:`SceneChecks` as an Issue: ``one``/``many`` take ``{part}``,
    ``{n}`` and ``{names}``."""

    field: str
    code: str
    severity: Severity
    one: str
    many: str
    hint: str


_SAVE = "then save the .blend and build again."
_RULES = (
    _Rule(
        "unflagged",
        "BLENDER_KCL_UNFLAGGED",
        "warning",
        "The {part} leaves out 1 mesh of its collection because its name has no KCL flag: {names}.",
        "The {part} leaves out {n} meshes of its collection because their names have no KCL "
        "flag: {names}.",
        "In Blender, add a KCL flag to each name (like _F0000 in road_F0000), or move the mesh "
        "out of the collision collection if karts should not touch it, then build again.",
    ),
    _Rule(
        "no_material",
        "BLENDER_NO_MATERIAL",
        "warning",
        "1 mesh of the {part} has faces without a material, so they are exported plain, "
        "without a texture: {names}.",
        "{n} meshes of the {part} have faces without a material, so they are exported plain, "
        "without a texture: {names}.",
        "In Blender, select those faces in Edit Mode and assign them a material with an image "
        "texture, then build again.",
    ),
    _Rule(
        "images_missing",
        "BLENDER_IMAGE_MISSING",
        "error",
        "The {part} uses 1 image Blender cannot find on disk: {names}. The exported model "
        "still names it, so building the {part} from it fails.",
        "The {part} uses {n} images Blender cannot find on disk: {names}. The exported model "
        "still names them, so building the {part} from it fails.",
        "In Blender, use File > External Data > Find Missing Files, or pick each image's file "
        f"again in the Image Editor (Image > Replace), {_SAVE}",
    ),
    _Rule(
        "images_unsaved",
        "BLENDER_IMAGE_UNSAVED",
        "warning",
        "The {part} uses 1 image that exists only inside Blender and was never saved as a "
        "file: {names}. The export gets Blender's plain generated image; paint on it is lost "
        "when the .blend is closed.",
        "The {part} uses {n} images that exist only inside Blender and were never saved as "
        "files: {names}. The export gets Blender's plain generated images; paint on them is "
        "lost when the .blend is closed.",
        "In Blender, open each image in the Image Editor and use Image > Save As to save it "
        f"next to the .blend, {_SAVE}",
    ),
    _Rule(
        "images_packed",
        "BLENDER_IMAGE_PACKED",
        "warning",
        "The {part} uses 1 packed image that also exists as a file on disk: {names}. The "
        "export copies the file on disk, not the packed image, and the file may be older.",
        "The {part} uses {n} packed images that also exist as files on disk: {names}. The "
        "export copies the files on disk, not the packed images, and the files may be older.",
        "In Blender, use File > External Data > Unpack Resources and choose to write the files "
        f"to the current folder, {_SAVE}",
    ),
)
_TOO_BIG_HINT = (
    "In Blender, move these objects closer to the centre of the scene, or scale the whole "
    "track down, then build again."
)
_UNCHECKED_HINT = (
    "Nothing needs changing in Blender for this. If it keeps happening, report it with the "
    "Blender log (.ctstudio/logs/blender_export.log)."
)


def scene_issues(result: ExportResult, part: str, source: str) -> list[Issue]:
    """The Issues of ``result``'s checks, about ``part`` (a component id, or the step's)."""
    checks = result.checks
    what = _what(part, result.file)
    found = [_issue(rule, getattr(checks, rule.field), what, part, source) for rule in _RULES]
    found.insert(1, _too_big(checks, what, part, source))
    found.insert(0, _unchecked(checks, what, part, source))
    return [issue for issue in found if issue is not None]


def _what(part: str, file: str) -> str:
    """The part as the user knows it ("collision"), else the export by its file."""
    spec = COMPONENT_BY_ID.get(part)
    return spec.name.lower() if spec is not None else f"{file} export"


def _names(names: tuple[str, ...]) -> str:
    shown = ", ".join(names[:SHOWN])
    rest = len(names) - SHOWN
    return f"{shown} and {rest} more" if rest > 0 else shown


def _issue(rule: _Rule, names: tuple[str, ...], what: str, part: str, source: str) -> Issue | None:
    if not names:
        return None
    template = rule.one if len(names) == 1 else rule.many
    message = template.format(part=what, n=len(names), names=_names(names))
    return Issue(rule.severity, part, rule.code, message, rule.hint, source)


def _too_big(checks: SceneChecks, what: str, part: str, source: str) -> Issue | None:
    if not checks.far:
        return None
    reaches = tuple(
        f"{far.name} ({math.ceil(far.reach)} on Blender's {far.axis.upper()} axis)"
        for far in checks.far
    )
    message = (
        f"The {what} reaches past the {KCL_LIMIT} game units the game allows from the centre "
        f"on each axis: {_names(reaches)}. Items may misbehave out there."
    )
    return Issue("warning", part, "BLENDER_TOO_BIG", message, _TOO_BIG_HINT, source)


def _unchecked(checks: SceneChecks, what: str, part: str, source: str) -> Issue | None:
    if not checks.unchecked:
        return None
    message = (
        f"CT Studio could not check the {what} for problems in the .blend: {checks.unchecked}. "
        "The export itself finished."
    )
    return Issue("warning", part, "BLENDER_CHECK_FAILED", message, _UNCHECKED_HINT, source)
