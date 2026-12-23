"""Forget captured edits: a material's kept outside edit is dropped (P7-T07b).

``capture_edit`` (P7-T07a) keeps a changed material's preset in
``overrides/captured/course_model/``; every build reapplies it and material rules leave that
material alone (P7-T05 "Captured edits win"). ``forget_captured`` undoes that for the named
materials: each preset is moved aside as a backup (``<name>.rspreset.<time>.<id>.bak``,
which no build reads) and its lines leave ``captured.json`` and ``CAPTURED.txt``, so from
the next build the material rules apply to it again.

* A name is found exactly as its preset is named (the material's name in the built model).
  A name with no preset counts only when the record still lists it (a forget that could not
  update the record): forgetting it again brings the record up to date.
* Every name is checked before anything changes; a failure partway says what was forgotten,
  and the record always matches the presets still kept (entries without one are dropped).
  ``CAPTURED.txt`` is written before ``captured.json``, so while either is behind the
  record still lists the names and forgetting them again repairs both.
* Only a preset whose exact file name is in the folder is moved: a name differing in
  capital letters (one file on Windows) or holding a path is never followed.
* Refused with a ``ProjectError``, changing nothing, when the project is read-only.
"""

from __future__ import annotations

import json
import os
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from ctstudio.core.build.course_model_step import CAPTURED_DIR, PART
from ctstudio.core.components.capture import RECORD, SUMMARY, recorded_entries, summary_text
from ctstudio.core.errors import ProjectError
from ctstudio.core.fsutil import replace_with_backup
from ctstudio.core.project.project import Project

PRESET = ".rspreset"
_WHERE = f"{CAPTURED_DIR}/{PART}"
_NOTHING = "nothing was forgotten"


@dataclass(frozen=True)
class Forgotten:
    folder: Path  # overrides/captured/course_model
    materials: tuple[str, ...]  # their kept edits were dropped
    backups: tuple[Path, ...]  # where their presets went (none for a record-only entry)


def forget_captured(project: Project, materials: Collection[str]) -> Forgotten:
    """Drop the kept edits of ``materials``; ProjectError (nothing changed) if one has none."""
    folder = project.root / CAPTURED_DIR / PART
    names = tuple(dict.fromkeys(materials))
    _check_writable(project)
    _check_known(folder, names)
    moved, backups, failure = _move(folder, names)
    try:
        _unrecord(folder)
    except _NotListed as exc:
        raise _unlisted(moved, failure[0] if failure else [], exc) from (
            failure[1] if failure else exc.__cause__
        )
    if failure:
        raise _partly(moved, *failure) from failure[1]
    return Forgotten(folder, tuple(moved), tuple(backups))


def _move(
    folder: Path, names: tuple[str, ...]
) -> tuple[list[str], list[Path], tuple[list[str], OSError] | None]:
    """Move each preset aside; stops at the first that cannot be moved (and says which are
    left). A name with no preset (only the record lists it) counts as moved."""
    moved: list[str] = []
    backups: list[Path] = []
    kept = set(kept_materials(folder))  # exact file names, as the folder lists them
    for name in names:
        preset = folder / f"{name}{PRESET}"
        if name in kept:
            backup = preset.with_name(f"{preset.name}.{_stamp()}.{uuid4().hex}.bak")
            try:
                os.replace(preset, backup)
            except OSError as exc:
                return moved, backups, ([n for n in names if n not in moved], exc)
            backups.append(backup)
        moved.append(name)
    return moved, backups, None


def _check_writable(project: Project) -> None:
    if project.read_only:
        reason = project.read_only_reason or "it is open elsewhere"
        raise ProjectError(
            f"The project is read-only, so {_NOTHING}.",
            hint=f"{reason[:1].upper()}{reason[1:]}. Reopen it for editing.",
        )


def _check_known(folder: Path, names: tuple[str, ...]) -> None:
    kept = kept_materials(folder)
    listed = set(recorded_entries(folder / RECORD))
    unknown = [n for n in names if n not in kept and n not in listed]
    if names and not unknown:
        return
    if not names:
        raise ProjectError(
            f"No material was named, so {_NOTHING}.", hint="Name one with --material."
        )
    what = ", ".join(unknown)
    verb = "has" if len(unknown) == 1 else "have"
    hint = (
        f"Edits are kept for: {', '.join(kept)}."
        if kept
        else "No edits are kept for the course model."
    )
    raise ProjectError(f"{what} {verb} no kept edits, so {_NOTHING}.", hint=hint)


def kept_materials(folder: Path) -> tuple[str, ...]:
    """The materials whose edits are kept (a preset is named after its material)."""
    if not folder.is_dir():
        return ()
    return tuple(sorted(p.name.removesuffix(PRESET) for p in folder.glob(f"*{PRESET}")))


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


class _NotListed(Exception):
    """``file`` (CAPTURED.txt or captured.json) could not be updated; the cause is chained."""

    def __init__(self, file: str) -> None:
        super().__init__(file)
        self.file = file


def _unrecord(folder: Path) -> None:
    """The record lists exactly the materials whose presets are still kept; the summary is
    written first, so a failure leaves captured.json still naming what to forget again."""
    entries = recorded_entries(folder / RECORD)
    kept = set(kept_materials(folder))
    left = {k: v for k, v in entries.items() if k in kept}
    if (folder / SUMMARY).exists() or left:
        _write(folder / SUMMARY, summary_text(left).encode())
    if left != entries:
        data = {"format": 1, "materials": dict(sorted(left.items()))}
        _write(folder / RECORD, (json.dumps(data, indent=2) + "\n").encode())


def _write(path: Path, data: bytes) -> None:
    """Replace ``path`` (backed up) unless it already holds ``data``."""
    try:
        same = path.read_bytes() == data
    except OSError:
        same = False
    if same:
        return
    try:
        replace_with_backup(path, data)
    except (ProjectError, OSError) as exc:
        raise _NotListed(path.name) from exc


def _partly(moved: list[str], missed: list[str], exc: OSError) -> ProjectError:
    hint = f"Close any program using {_WHERE}, then forget {', '.join(missed)} again."
    if not moved:
        return ProjectError(
            f"The kept edits to {', '.join(missed)} could not be removed from {_WHERE}, so "
            f"{_NOTHING}.",
            hint=hint,
            details=str(exc),
        )
    return ProjectError(
        f"Forgot the edits to {', '.join(moved)}, but the edits to {', '.join(missed)} could "
        f"not be removed from {_WHERE}, so those are still kept.",
        hint=hint,
        details=str(exc),
    )


def _unlisted(moved: list[str], missed: list[str], exc: _NotListed) -> ProjectError:
    what = (
        f"the list of kept edits ({SUMMARY})" if exc.file == SUMMARY else f"the record ({RECORD})"
    )
    listing = f"{what} could not be updated in {_WHERE}"
    said = f"Forgot the edits to {', '.join(moved)}" if moved else ""
    if missed:
        said += (
            ", but the" if said else "The"
        ) + f" edits to {', '.join(missed)} could not be removed"
    said = f"{said}, and {listing}" if said else listing[:1].upper() + listing[1:]
    again = ", ".join([*moved, *missed])
    return ProjectError(
        f"{said}, so it may still list them.",
        hint=f"Close any program using {_WHERE}, then forget {again} again (that also brings "
        "the list up to date).",
        details=str(exc.__cause__),
    )
