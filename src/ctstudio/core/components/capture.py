"""Keep & capture: an outside edit of the course model kept for every later build (P7-T07a).

ARCHITECTURE §8 choice 1. When the course model CT Studio built was edited in another
program (BrawlCrate, RiiStudio: status EditedExternally), ``capture_edit`` compares it with
the copy of the model the build kept (``course_model_step.BUILT_DIR``) through rszst
``brres-to-json`` (``capture_diff``), dumps the edited model's material presets with rszst
``dump-presets`` and keeps those of the changed materials in
``overrides/captured/course_model/``. The next build reapplies them (``import-brres
--preset-path``) and material rules and texture formats leave those materials alone
(P7-T05 "Captured edits win").

* A material whose only change is its lighting colours is left out unless named: saving
  rewrites them in every material (measured, ``capture_diff``).
* ``captured.json`` records each kept material's changes; ``CAPTURED.txt`` says the same in
  words. Both, and every replaced preset, are backed up beside them first (``.bak``).
* The edited model itself is left in place: the next build backs it up before replacing it.
* Refused with a ``ProjectError``, changing nothing, unless ``edited.checked_edit`` allows
  it, the part is the course model, the project's model tool can reapply presets (not
  ABMatt), and the kept copy is the model the last build made.

Blocking: run on a worker thread, never while a build runs.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from ctstudio.core.build.course_model_step import (
    BUILT_DIR,
    CAPTURED_DIR,
    PART,
    built_backend,
)
from ctstudio.core.components.capture_diff import Changes, MaterialChange, changed_materials
from ctstudio.core.components.edited import checked_edit
from ctstudio.core.components.state import GENERATED_DIR, FileRecord, load_state
from ctstudio.core.errors import CTStudioError, ProjectError
from ctstudio.core.fsutil import replace_with_backup
from ctstudio.core.project.project import Project
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.riistudio import brres_to_json, dump_presets

CAPTURED = "captured"
RECORD = "captured.json"
SUMMARY = "CAPTURED.txt"
_NOT_DONE = "the course model was not captured"
_UNTOUCHED = "Your edit was not touched."


@dataclass(frozen=True)
class Capture:
    folder: Path  # overrides/captured/course_model
    kept: tuple[MaterialChange, ...]  # their presets were written
    left: tuple[MaterialChange, ...]  # only their lighting colours changed: not kept
    added: tuple[str, ...]  # only in the edit: no build can apply edits to them
    same: tuple[str, ...] = ()  # kept materials whose edits were already kept, unchanged


def capture_edit(
    project: Project,
    rszst: ToolLocation,
    *,
    materials: Collection[str] = (),
    cancel: CancelToken | None = None,
) -> Capture:
    """Keep the changed materials' presets; ``materials`` also keeps lighting-only ones."""
    spec, _raw = checked_edit(project, PART, CAPTURED)
    root = project.root
    _check_backend(project)
    name = spec.outputs[0]
    edited, built = root / GENERATED_DIR / name, root / BUILT_DIR / name
    _check_built(root, name, built)
    executable = rszst.path if rszst.launcher == "direct" else None
    for old in (root / ".ctstudio").glob(".capture-*"):  # left by a killed capture
        shutil.rmtree(old, ignore_errors=True)
    work = Path(tempfile.mkdtemp(dir=root / ".ctstudio", prefix=".capture-"))
    try:
        changes = _compare(built, edited, work, executable, cancel)
        kept, left = _chosen(changes, materials)
        presets = _presets(edited, work / "presets", kept, executable, cancel)
        folder = root / CAPTURED_DIR / PART
        same = _write(folder, kept, presets)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return Capture(folder, kept, left, changes.added, same)


def _check_backend(project: Project) -> None:
    if project.manifest.components.course_model.backend == "abmatt":
        raise ProjectError(
            f"This project makes its course model with ABMatt, which cannot reapply captured "
            f"edits, so {_NOT_DONE}.",
            hint='Set backend = "default" (or "rszst") under [components.course_model] in '
            "ctstudio.toml, build again, then edit the new model.",
        )
    if built_backend(project.root) == "abmatt":  # "default" without a direct RiiStudio CLI
        raise ProjectError(
            f"The last build made the course model with ABMatt, because RiiStudio CLI could not "
            f"run directly, and ABMatt cannot reapply captured edits, so {_NOT_DONE}.",
            hint=f"{_UNTOUCHED} Set up RiiStudio CLI so it runs without Wine, or set backend = "
            '"rszst" under [components.course_model] in ctstudio.toml, build again, then edit '
            "the new model.",
        )


def _check_built(root: Path, name: str, built: Path) -> None:
    """The kept copy must be the model the last build made, or the comparison would lie."""
    made = load_state(root).components.get(PART)
    record = made.outputs.get(name) if made is not None else None
    if record is None or not built.is_file() or FileRecord.of(built).digest != record.digest:
        raise ProjectError(
            "CT Studio has no copy of the course model it last built, so it cannot tell "
            f"what you changed, and {_NOT_DONE}.",
            hint=f"{_UNTOUCHED} Lock it as your own file, or discard it, build again and "
            "edit the new model.",
        )


def _compare(
    built: Path, edited: Path, work: Path, executable: Path | None, cancel: CancelToken | None
) -> Changes:
    texts: list[dict[str, object]] = []
    for label, model in (("built", built), ("edited", edited)):
        try:
            out, _sidecar = brres_to_json(
                model, work / f"{label}.json", executable=executable, cancel=cancel
            )
            texts.append(json.loads(out.read_text(encoding="utf-8")))
        except (CTStudioError, OSError, ValueError) as exc:
            raise ProjectError(
                f"RiiStudio CLI could not read the {label} course model, so {_NOT_DONE}.",
                hint=f"{_UNTOUCHED} Save it again in the program you edited it with, then "
                "try again.",
                details=str(exc),
            ) from exc
    return changed_materials(texts[0], texts[1])


def _chosen(
    changes: Changes, materials: Collection[str]
) -> tuple[tuple[MaterialChange, ...], tuple[MaterialChange, ...]]:
    """The changes to keep (not lighting-only, or named) and those left out."""
    named = set(materials)
    _check_doubled(changes)
    _check_named(named, changes)
    kept = tuple(c for c in changes.changed if not c.lighting_only or c.material in named)
    left = tuple(c for c in changes.changed if c not in kept)
    if not kept:
        raise _nothing_changed(left)
    _check_apart(changes, kept)
    return kept, left


def _check_doubled(changes: Changes) -> None:
    """Presets are found by name: with a name in two models, one material's edit could be
    put on the other."""
    if changes.doubled:
        names = ", ".join(changes.doubled)
        raise ProjectError(
            f"The course model has more than one material named {names}, so CT Studio cannot "
            f"tell which one you changed, and {_NOT_DONE}.",
            hint=f"{_UNTOUCHED} Give each material its own name in Blender (or remove the "
            "extra model in the editor), build again, then edit the new model.",
        )


def _check_apart(changes: Changes, kept: tuple[MaterialChange, ...]) -> None:
    """Names differing only in capital letters share one preset file on Windows."""
    for change in kept:
        if change.material not in changes.clashing:
            continue
        group = [n for n in changes.clashing if n.casefold() == change.material.casefold()]
        names = f"{', '.join(group[:-1])} and {group[-1]}"
        raise ProjectError(
            f"The material names {names} differ only in capital letters, so their "
            f"edits cannot be kept apart, and {_NOT_DONE}.",
            hint=f"{_UNTOUCHED} Rename one of them in Blender, build again, then edit the new "
            "model.",
        )


def _check_named(named: set[str], changes: Changes) -> None:
    unknown = sorted(named - {change.material for change in changes.changed})
    if unknown:
        verb = "was" if len(unknown) == 1 else "were"
        raise ProjectError(
            f"{', '.join(unknown)} {verb} not changed in the edited model, so {_NOT_DONE}.",
            hint="Name only materials the edit changed (ctstudio capture lists them).",
        )


def _nothing_changed(left: tuple[MaterialChange, ...]) -> ProjectError:
    only = f" (only the lighting colours of {', '.join(c.material for c in left)})" if left else ""
    return ProjectError(
        f"No material of the course model was changed{only}, so {_NOT_DONE}.",
        hint=f"{_UNTOUCHED} Saving often rewrites lighting colours; to keep them anyway, "
        "name the material (ctstudio capture --material NAME).",
    )


def _presets(
    edited: Path,
    folder: Path,
    kept: tuple[MaterialChange, ...],
    executable: Path | None,
    cancel: CancelToken | None,
) -> Mapping[str, Path]:
    """The edited model's preset for each kept material (a preset is named after it)."""
    written = {
        path.stem: path
        for path in dump_presets(edited, folder, executable=executable, cancel=cancel)
    }
    missing = [change.material for change in kept if change.material not in written]
    if missing:
        raise ProjectError(
            f"RiiStudio CLI wrote no preset for {', '.join(missing)}, so {_NOT_DONE}.",
            hint=f"{_UNTOUCHED} Lock it as your own file instead.",
        )
    return written


def _write(
    folder: Path, kept: tuple[MaterialChange, ...], presets: Mapping[str, Path]
) -> tuple[str, ...]:
    """Save each kept preset (one already there unchanged is left alone, and returned), then
    bring the record up to date with every preset saved now or before, even when a later
    preset fails, so the record matches the folder."""
    written, same, failure = _save(folder, kept, presets)
    try:
        _record(folder, (*written, *same))
    except (ProjectError, OSError) as exc:
        missed = failure[0] if failure else []
        raise _unrecorded([c.material for c in written], missed, exc) from (
            failure[1] if failure else exc
        )
    if failure:
        raise _partly([c.material for c in written], *failure) from failure[1]
    return tuple(c.material for c in same)


def _save(
    folder: Path, kept: tuple[MaterialChange, ...], presets: Mapping[str, Path]
) -> tuple[list[MaterialChange], list[MaterialChange], tuple[list[str], BaseException] | None]:
    """The presets saved, those already there unchanged, and (on a failure) the materials
    not saved with the error; saving stops at the first failure."""
    written: list[MaterialChange] = []
    same: list[MaterialChange] = []
    for change in kept:
        target = folder / presets[change.material].name
        data = presets[change.material].read_bytes()
        if _holds(target, data):
            same.append(change)
            continue
        try:
            replace_with_backup(target, data)
        except (ProjectError, OSError) as exc:
            missed = [c.material for c in kept if c not in written and c not in same]
            return written, same, (missed, exc)
        written.append(change)
    return written, same, None


def _holds(path: Path, data: bytes) -> bool:
    try:
        return path.read_bytes() == data
    except OSError:
        return False


def _partly(written: list[str], missed: list[str], exc: BaseException) -> ProjectError:
    where = f"{CAPTURED_DIR}/{PART}"
    hint = f"Close any program using {where}, then run the capture again."
    if not written:
        return ProjectError(
            f"The edits to {', '.join(missed)} could not be saved in {where}, so {_NOT_DONE}.",
            hint=f"{_UNTOUCHED} {hint}",
            details=str(exc),
        )
    return ProjectError(
        f"Kept the edits to {', '.join(written)}, but the edits to {', '.join(missed)} could "
        f"not be saved in {where}, so the course model was only partly captured.",
        hint=f"{hint} The edits already kept stay; build again to use them.",
        details=str(exc),
    )


def _unrecorded(written: list[str], missed: list[str], exc: BaseException) -> ProjectError:
    where = f"{CAPTURED_DIR}/{PART}"
    listing = f"the list of kept edits ({SUMMARY}) could not be updated in {where}"
    if written:
        said = f"Kept the edits to {', '.join(written)}"
        if missed:
            said += f", but the edits to {', '.join(missed)} could not be saved"
        said += f", and {listing}, so it may be out of date."
    else:
        said = listing[0].upper() + listing[1:]
        if missed:
            said += f", and the edits to {', '.join(missed)} could not be saved"
        said += ", so it may be out of date."
    build = " Build again to use the edits kept." if written else ""
    return ProjectError(
        said,
        hint=f"Close any program using {where}, then run the capture again (that also brings "
        f"the list up to date).{build}",
        details=str(exc),
    )


def _record(folder: Path, saved: tuple[MaterialChange, ...]) -> None:
    """``captured.json`` and ``CAPTURED.txt`` listing every material whose preset is saved:
    fields are added to what was recorded (a later edit adds to an earlier one, which its
    preset still holds), and nothing is rewritten when the record is already right."""
    if not saved:
        return  # nothing saved now: an earlier record stays as it is
    entries = recorded_entries(folder / RECORD)
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    changed = False
    for change in saved:
        entry = entries.get(change.material)
        before = _fields(entry)
        fields = list(dict.fromkeys([*before, *change.fields]))
        if entry is None or fields != before:
            entries[change.material] = {"changed": fields, "captured": stamp}
            changed = True
    if changed:  # a lost record reads as empty, so all count as new
        data = {"format": 1, "materials": dict(sorted(entries.items()))}
        replace_with_backup(folder / RECORD, (json.dumps(data, indent=2) + "\n").encode())
    summary = summary_text(entries).encode()
    if not _holds(folder / SUMMARY, summary):
        replace_with_backup(folder / SUMMARY, summary)


def _fields(entry: Mapping[str, object] | None) -> list[str]:
    old = entry.get("changed") if entry is not None else None
    return [str(f) for f in cast(list[object], old)] if isinstance(old, list) else []


def recorded_entries(path: Path) -> dict[str, dict[str, object]]:
    """The recorded materials; a missing or damaged record counts as none (it is backed up
    before it is replaced)."""
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    materials = cast(dict[str, object], data).get("materials") if isinstance(data, dict) else None
    if not isinstance(materials, dict):
        return {}
    found = cast(dict[str, object], materials)
    return {k: cast(dict[str, object], v) for k, v in found.items() if isinstance(v, dict)}


def summary_text(entries: Mapping[str, Mapping[str, object]]) -> str:
    lines = [
        "Material edits CT Studio keeps for the course model (made outside CT Studio,",
        "reapplied by every build; material rules leave these materials alone).",
        "Each line lists what was edited at some capture; the kept file holds the whole",
        "material as last captured.",
        "",
    ]
    for material, entry in sorted(entries.items()):
        fields = entry.get("changed")
        named = cast(list[object], fields) if isinstance(fields, list) else []
        change = MaterialChange(material, tuple(str(f) for f in named))
        lines.append(
            f"{material}: {change.described() or 'changed'} (captured {entry.get('captured', '?')})"
        )
    return "\n".join(lines) + "\n"
