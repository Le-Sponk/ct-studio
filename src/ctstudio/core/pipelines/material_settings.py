"""Material settings for either BRRES backend: ABMatt edits the model (P7-T01b, P7-T01d).

ABMatt only edits, so rszst still reads an rszst model afterwards (measured 2026-12-13).
Settings that set nothing need no tool; any other change needs ABMatt and wimgt
(``POST_PROCESS_TOOLS``), else ``BackendUnsupported`` before anything runs.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from ctstudio.core.pipelines.brres_backend import (
    POST_PROCESS_TOOLS,
    SET_UP_ABMATT,
    BackendId,
    BackendUnsupported,
    CommandFile,
    MaterialSettings,
)
from ctstudio.core.tools.abmatt_commands import run_command_file
from ctstudio.core.tools.abmatt_edit import MaterialEdit, edit_materials
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken


def apply_settings(
    backend: BackendId,
    brres: Path,
    settings: Sequence[MaterialSettings],
    tools: Mapping[str, ToolLocation],
    cancel: CancelToken,
) -> None:
    """Apply ``settings`` to ``brres`` with ABMatt (one command file, checked afterwards)."""
    if edits := _edits(settings):
        if not POST_PROCESS_TOOLS <= tools.keys():
            raise BackendUnsupported(backend, "apply_material_settings", hint=SET_UP_ABMATT)
        edit_materials(
            brres,
            edits,
            executable=tools["abmatt"].path,
            wimgt=tools["wimgt"].path,
            cancel=cancel,
        )


def run_commands(
    backend: BackendId,
    brres: Path,
    commands: CommandFile,
    tools: Mapping[str, ToolLocation],
    cancel: CancelToken,
) -> None:
    """Run the project's ABMatt command file on ``brres`` (P7-T06b1); it always needs ABMatt
    and wimgt: the file was asked for, so a build without them stops rather than skip it."""
    if not POST_PROCESS_TOOLS <= tools.keys():
        raise BackendUnsupported(backend, "run_material_commands", hint=SET_UP_ABMATT)
    run_command_file(
        brres,
        commands.text,
        commands.shown,
        executable=tools["abmatt"].path,
        wimgt=tools["wimgt"].path,
        cancel=cancel,
    )


def _edits(settings: Sequence[MaterialSettings]) -> list[MaterialEdit]:
    """ABMatt edits for the settings that set something (``None`` leaves a setting as is)."""
    return [
        MaterialEdit(s.material, s.model, s.translucent, s.cull, s.wrap_u, s.wrap_v)
        for s in settings
        if any(v is not None for v in (s.translucent, s.cull, s.wrap_u, s.wrap_v))
    ]
