"""What the bridge checks in the scene of one export, beyond the add-on (P6-T04b).

Measured inside Blender (``blender_bridge/scene_checks.py``) and written into each export of
``export_manifest.json`` as ``checks`` (optional: an older manifest has none, meaning nothing
was found); ``core/bridge/scene_issues.py`` turns them into Issues. Every list names Blender
objects or images.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args

from ctstudio.core.bridge.files import Fields

# The largest coordinate a KCL should use on each axis (MKW_DOMAIN §4): items misbehave beyond.
KCL_LIMIT = 131071
Axis = Literal["x", "y", "z"]  # Blender's axes, as the user sees them in Blender
AXES: tuple[Axis, ...] = get_args(Axis)
_NAMES = ("unflagged", "no_material", "images_missing", "images_unsaved", "images_packed")


@dataclass(frozen=True)
class FarObject:
    """An object of a KCL export reaching ``reach`` game units (``kclExportScale`` applied)
    from the centre along ``axis``, beyond :data:`KCL_LIMIT`."""

    name: str
    axis: Axis
    reach: float


@dataclass(frozen=True)
class SceneChecks:
    """``unflagged``: meshes of a KCL export's collection it left out for lacking a KCL flag;
    ``far``: its objects beyond the coordinate limit (their vertices, not just their box);
    ``no_material``: meshes of a Collada export with a face on an empty or missing material
    slot; ``images_*``: images the materials its faces use take that are a file missing on
    disk, generated inside Blender and never saved, or packed into the ``.blend`` while a
    file of the same name is still on disk; ``unchecked``: why the checks could not be made
    (the export itself finished; empty when they were made)."""

    unflagged: tuple[str, ...] = ()
    far: tuple[FarObject, ...] = ()
    no_material: tuple[str, ...] = ()
    images_missing: tuple[str, ...] = ()
    images_unsaved: tuple[str, ...] = ()
    images_packed: tuple[str, ...] = ()
    unchecked: str = ""


def checks_body(checks: SceneChecks) -> dict[str, object]:
    far = [{"object": f.name, "axis": f.axis, "reach": f.reach} for f in checks.far]
    return {
        "unflagged": list(checks.unflagged),
        "far": far,
        "no_material": list(checks.no_material),
        "images_missing": list(checks.images_missing),
        "images_unsaved": list(checks.images_unsaved),
        "images_packed": list(checks.images_packed),
        "unchecked": checks.unchecked or None,
    }


def read_checks(fields: Fields) -> SceneChecks:
    """The ``checks`` of one export record; missing lists are empty."""
    far: list[FarObject] = []
    for record in fields.records("far"):
        axis = record.text("axis")
        if axis not in AXES:
            raise record.bad("axis", f"must be one of {', '.join(AXES)}")
        far.append(FarObject(record.text("object"), axis, record.seconds("reach")))
    lists = {name: fields.texts(name) for name in _NAMES}
    unchecked = fields.optional_text("unchecked") or ""
    return SceneChecks(
        unflagged=lists["unflagged"],
        far=tuple(far),
        no_material=lists["no_material"],
        images_missing=lists["images_missing"],
        images_unsaved=lists["images_unsaved"],
        images_packed=lists["images_packed"],
        unchecked=unchecked,
    )
