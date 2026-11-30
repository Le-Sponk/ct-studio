"""Objects for the assemble step: auto-add only from a usable library, and name what is missing.

``wkmpt`` reads the staged KMP's object table and Wiimm's own object -> file database
(P4-T05b, measured on 2.42a). An object's files must be in the stage (the user's own come
from ``files/objects/``, ``object_files.py``) or in the auto-add library; wszst adds nothing
and says nothing when they are missing, and the game then crashes loading the track (HC1, a
Maple Treeway cannon without its files), so each such object is one error naming it and its
files. An id Wiimm
does not know is a warning. The library is checked with ``wszst autoadd -vv`` on every
assemble (a snapshot): an unusable one is a warning and the track is built without it.

The findings are also written to ``HANDOFF`` for the validate step, which puts them into
the Issues panel's report beside Wiimm's own check (whose matching "Missing file" lines
they replace).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ctstudio.core import fsutil
from ctstudio.core.build.node import BuildContext
from ctstudio.core.tools.wiimm import AutoAddLibrary
from ctstudio.core.tools.wiimm_autoadd import autoadd_verify
from ctstudio.core.tools.wiimm_objects import KmpObject, kmp_objects, object_files
from ctstudio.core.validation.issues import Issue, issue_from_json, issue_to_json

KMP = "course.kmp"
HANDOFF = ".ctstudio/object_issues.json"
_OWN_FILES = "Put the files in the project's files/objects/ folder, keeping their folders"


@dataclass(frozen=True)
class ObjectCheck:
    library: AutoAddLibrary | None  # pass to wszst create only when not None
    issues: tuple[Issue, ...]
    missing: frozenset[str] = frozenset()  # the object files the track will lack


def check_objects(ctx: BuildContext, stage: Path, library: Path | None) -> ObjectCheck:
    """The usable library (or None) and an error per object the track will lack."""
    issues: list[Issue] = []
    usable = _usable(ctx, library, issues) if library is not None else None
    if not (stage / KMP).is_file():
        return ObjectCheck(usable, tuple(issues))
    there = usable.names if usable else frozenset[str]()
    lacking, missing = _lacking(ctx, stage, there, _where(ctx, library, usable))
    issues.extend(lacking)
    return ObjectCheck(usable, tuple(issues), missing)


def write_handoff(root: Path, found: ObjectCheck) -> None:
    """``found``'s issues and missing files, for the validate step (``read_handoff``)."""
    data = {
        "format": 1,
        "issues": [issue_to_json(issue, root) for issue in found.issues],
        "missing": sorted(found.missing),
    }
    path = root / HANDOFF
    path.parent.mkdir(parents=True, exist_ok=True)
    fsutil.atomic_write_text(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def read_handoff(root: Path) -> tuple[tuple[Issue, ...], frozenset[str]]:
    """What the last assemble found about objects; nothing when there is no usable file.

    A damaged file is read as empty: the report then keeps Wiimm's own "Missing file" lines,
    and the cache runs assemble again on the next build, which writes it afresh.
    """
    try:
        data = json.loads((root / HANDOFF).read_text(encoding="utf-8"))
        issues = tuple(issue_from_json(item, root) for item in data["issues"])
        return issues, frozenset(str(name) for name in data["missing"])
    except (OSError, ValueError, KeyError, TypeError):
        return (), frozenset()


def _lacking(
    ctx: BuildContext, stage: Path, there: frozenset[str], where: tuple[str, str]
) -> tuple[list[Issue], frozenset[str]]:
    """An error per placed object whose files are in neither the stage nor ``there``."""
    wkmpt = _exe(ctx, "wkmpt")
    placed = kmp_objects(stage / KMP, executable=wkmpt, cancel=ctx.cancel)
    needs = object_files((o.id for o in placed), executable=wkmpt, cancel=ctx.cancel)
    issues: list[Issue] = []
    lacked: set[str] = set()
    for obj in placed:
        files = needs.get(obj.id)
        if files is None:
            issues.append(_unknown(obj))
            continue
        missing = [f for f in files if f not in there and not (stage / f).is_file()]
        if missing:
            issues.append(_missing(obj, missing, where))
            lacked.update(missing)
    return issues, frozenset(lacked)


def _usable(ctx: BuildContext, library: Path, issues: list[Issue]) -> AutoAddLibrary | None:
    checked = autoadd_verify(library, executable=_exe(ctx, "wszst"), cancel=ctx.cancel)
    reason = checked.unusable_reason()
    if reason is None:
        return checked
    issues.append(
        _warning(
            "OBJECTS_LIBRARY_UNUSABLE",
            f"The auto-add library is not used, so no objects are added from it: {reason}.",
            "Build the library again from your own game disc, then build the track again.",
            library,
        )
    )
    return None


def _where(
    ctx: BuildContext, library: Path | None, usable: AutoAddLibrary | None
) -> tuple[str, str]:
    """Where the files were looked for, and what the user can do about it."""
    if usable is not None:
        return (
            "the track or the auto-add library",
            f"{_OWN_FILES}: your auto-add library does not have them.",
        )
    if not ctx.manifest.build.auto_add:
        return (
            "the track (auto-add is off)",
            f"{_OWN_FILES}, or turn auto-add on in the project's build settings.",
        )
    if library is None:
        return (
            "the track, and no auto-add library is set up",
            f"{_OWN_FILES}, or set up the auto-add library from your own game disc.",
        )
    return (
        "the track, and the auto-add library cannot be used",
        f"{_OWN_FILES}, or fix the auto-add library (see the other warning).",
    )


def _unknown(obj: KmpObject) -> Issue:
    return _warning(
        "OBJECTS_UNKNOWN",
        f"The course places object {obj.id:#x}, which is not in Wiimm's object list.",
        "Check that object's id in your KMP editor: the game can freeze on an unknown object.",
        None,
    )


def _missing(obj: KmpObject, missing: list[str], where: tuple[str, str]) -> Issue:
    times = f", placed {obj.count} times" if obj.count > 1 else ""
    verb = "is" if len(missing) == 1 else "are"
    return Issue(
        "error",
        "objects",
        "OBJECTS_FILES_MISSING",
        f"{obj.name} (object {obj.id:#x}{times}) needs {', '.join(missing)}, which {verb} not"
        f" in {where[0]}, so the game crashes when it loads the track.",
        f"{where[1]} Then build again.",
        "wkmpt",
        None,
    )


def _warning(code: str, message: str, hint: str, file: Path | None) -> Issue:
    return Issue("warning", "objects", code, message, hint, "wkmpt", file)


def _exe(ctx: BuildContext, tool: str) -> Path | None:
    location = ctx.tools.get(tool)
    return location.path if location else None
