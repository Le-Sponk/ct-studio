"""The source card's words (P6-T05a): the last Blender export, and each action's tooltip.

Memory only: the export was read on the status thread, and eligibility comes from the
dashboard's explicit state (``mutable``: current, writable, nothing else running).
"""

from __future__ import annotations

from datetime import tzinfo

from ctstudio.core.build.blender_export import PART_OF, LastExport, export_requests
from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.project.project import Project
from ctstudio.gui.launch_text import blender_tip

NO_PROJECT = "Open a project first."
NO_BLEND = "No Blender file chosen yet: choose one in Project details…"
NOTHING_MADE = (
    "No part is made in Blender: set the course model or the collision to auto mode "
    "(Change mode… on its card) first."
)
WAIT = "Wait for the running build, check or request to finish."
EXPORT_TIP = (
    "Export every part made in Blender from the saved .blend file into the project now, "
    "without building the track. Changes not yet saved in Blender are not included."
)
NOT_CHECKED = "Last export not checked yet."
NO_TIME = "the export time could not be read"
MAPPING_TIP = "Choose which Blender collection is each part of the track."
OPTION_TEXT = "Export when the .blend is saved"
OPTION_TIP = (
    "Each time you save the .blend file in Blender, export it into the project, 2 seconds "
    "after the last save, without building the track. A save during a build or a check "
    "waits for it to finish. Saved in this project's file."
)

type Action = tuple[bool, str]


def when_text(export: LastExport | None, problem: str | None, zone: tzinfo | None = None) -> str:
    """When the last export finished (in ``zone``; None: this computer's time zone) and how
    long Blender took, or why that is not known."""
    if problem:
        return problem
    if export is None:
        return "Not exported yet."
    took = f"took {export.manifest.seconds:.1f} s"
    finished = _local(export, zone)
    if finished is None:
        return f"Last export {took}; {NO_TIME}."
    return f"Last export: {finished}, {took}."


def _local(export: LastExport, zone: tzinfo | None) -> str | None:
    if export.finished is None:
        return None
    try:
        return export.finished.astimezone(zone).strftime("%Y-%m-%d %H:%M")
    except (OverflowError, OSError, ValueError):  # a time zone pushes it past year 9999
        return None


def summary_text(export: LastExport | None) -> str:
    """Each exported part with its object and triangle counts; empty without an export."""
    if export is None:
        return ""
    parts = [
        f"{_name(r.file)}: {_count(r.objects, 'object')}, {_count(r.triangles, 'triangle')}."
        for r in export.manifest.exports
    ]
    return " ".join(parts)


def _name(file: str) -> str:
    part = PART_OF.get(file)
    return COMPONENT_BY_ID[part].name if part is not None else file


def _count(number: int, noun: str) -> str:
    return f"{number:,} {noun}{'' if number == 1 else 's'}"


def open_action(project: Project | None, mutable: bool) -> Action:
    """Open in Blender: whether it is on, and its tooltip (``blender_tip``, P5-T03i)."""
    why = _why_not(project, mutable)
    return (False, why) if why is not None else (True, blender_tip(project, True))


def export_action(project: Project | None, mutable: bool) -> Action:
    """Export now: on when a part is made in Blender and nothing else runs."""
    why = _why_not(project, mutable)
    if why is None and project is not None and not export_requests(project.manifest):
        why = NOTHING_MADE
    return (False, why) if why is not None else (True, EXPORT_TIP)


def option_action(project: Project | None, mutable: bool) -> Action:
    """Export when the .blend is saved: changeable whenever Export now could run."""
    enabled, why = export_action(project, mutable)
    return (True, OPTION_TIP) if enabled else (False, why)


def exports_on_save(project: Project | None) -> bool:
    """Whether a save of ``project``'s ``.blend`` exports it: chosen, and an export could
    run on a writable project (other work running only delays it)."""
    chosen = project is not None and project.manifest.blender.export_on_save
    return chosen and export_action(project, True)[0]


def mapping_action(project: Project | None, mutable: bool) -> Action:
    """Review mapping…: the Blender collections dialog reads the ``.blend``."""
    why = _why_not(project, mutable)
    return (False, why) if why is not None else (True, MAPPING_TIP)


def _why_not(project: Project | None, mutable: bool) -> str | None:
    if project is None:
        return NO_PROJECT
    if project.read_only:
        return f"Not available: this project is read-only ({project.read_only_reason})."
    if not project.manifest.project.blend:
        return NO_BLEND
    return None if mutable else WAIT
