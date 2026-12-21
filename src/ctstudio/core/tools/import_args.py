"""Checking ``[components.course_model] extra_import_args`` before the import runs (P7-T06b2).

The arguments go to the import of the model tool the build uses, so they are checked against
that tool. Measured (TOOLS.md "Extra import arguments", P7-T06b2):

* RiiStudio CLI 5.11.5 ``import-brres`` stops on an unknown name, the start of a name, a
  name given twice or a stray word, but takes a wrong ``--tint`` (``red``) silently and
  ``--ai-json`` writes a debugging dump. So each argument is a whole long name from
  ``--help``, values after ``=``; the tint is checked. ``--scale`` is refused (review): the
  collision and positions keep Blender's size, so the road seen would not be the road
  driven on; ``--brawlbox-scale`` likewise.
* ABMatt 1.3.2 ``convert`` takes the words ``no-normals``, ``no-colors``, ``single-bone`` and
  ``no-uvs`` (any case) and ``include``/``exclude`` followed by a list of the model's part
  names (Blender's object names, such as ``course_water``; a material name matches nothing);
  an unknown word stops it; ``--moonview`` renames the materials.

Options CT Studio sets itself, or that would stop CT Studio's settings finding the
materials, are refused with the reason. A problem stops the build before any step runs.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from typing import Literal

type Tool = Literal["rszst", "abmatt"]

TOOL_NAMES: dict[Tool, str] = {"rszst": "RiiStudio CLI", "abmatt": "ABMatt"}
HINT = (
    "Change [components.course_model] extra_import_args in ctstudio.toml "
    "(docs/user/PROJECT_FILE.md says what each model tool takes), then build again."
)
_SETTINGS = "CT Studio's settings for each material would not find them"
_RSZST_FLAGS = frozenset(
    (
        "auto-transparency",
        "bake-uvs",
        "cull-degenerates",
        "cull-invalid",
        "recompute-normals",
        "fuse-vertices",
        "no-tristrip",
        "verbose",
    )
)
_RSZST_REFUSED = {
    "model-name": "CT Studio names the model itself",
    "preset-path": "CT Studio passes your captured BrawlCrate edits itself",
    **dict.fromkeys(("mipmaps", "min-mip", "max-mip"), "CT Studio sets the mipmaps itself"),
    "merge-mats": f"it merges materials, so {_SETTINGS}",
    "ai-json": "it is a debugging option that changes the model",
    "help": "it prints help instead of making the model",
    **dict.fromkeys(
        ("scale", "brawlbox-scale"),
        "the course's collision and positions keep Blender's size, so the road you see would "
        "not match the road you drive on (scale the course in Blender instead)",
    ),
}
_ABMATT_WORDS = frozenset(("no-normals", "no-colors", "single-bone", "no-uvs"))
_ABMATT_LISTS = frozenset(("include", "exclude"))
_ABMATT_REFUSED = {
    "patch": "it adds to an existing model; CT Studio makes the course model new each build",
    "--moonview": f"it renames the materials, so {_SETTINGS}",
}
_UNKNOWN_ABMATT = (
    "not an ABMatt convert word CT Studio knows (no-normals, no-colors, single-bone, no-uvs, "
    "include, exclude)"
)
_TINT = re.compile(r"#[0-9A-Fa-f]{6}")


def problems(tool: Tool, arguments: Sequence[str]) -> tuple[str, ...]:
    """One plain sentence per argument CT Studio will not pass to ``tool``'s import."""
    if bad := [f'"{a}": it holds a control character' for a in arguments if _control(a)]:
        return tuple(bad)
    return _rszst(arguments) if tool == "rszst" else _abmatt(arguments)


def _control(argument: str) -> bool:
    """Control characters (DEL and C1 too) and Unicode line and paragraph separators."""
    return any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in argument)


def _rszst(arguments: Sequence[str]) -> tuple[str, ...]:
    found: list[str] = []
    seen: set[str] = set()
    for argument in arguments:
        name, _equals, _value = argument.removeprefix("--").partition("=")
        wrong = _rszst_one(argument)
        if wrong is None and name in seen:
            wrong = "it is given twice"
        seen.add(name)
        if wrong is not None:
            found.append(f'"{argument}": {wrong}')
    return tuple(found)


def _rszst_one(argument: str) -> str | None:
    if not argument.startswith("--") or argument == "--":
        if argument.startswith("-") and argument != "--":
            return "write the option's whole name, starting with --"
        return "not an option (RiiStudio CLI would stop at it)"
    name, equals, value = argument[2:].partition("=")
    if (reason := _RSZST_REFUSED.get(name)) is not None:
        return reason
    if name in _RSZST_FLAGS:
        return f"--{name} takes no value" if equals else None
    check = _RSZST_VALUES.get(name)
    if check is None:
        return (
            "not a RiiStudio CLI import option CT Studio knows (write its whole name, as "
            "`rszst import-brres --help` shows it)"
        )
    return check(value)


def _tint(value: str) -> str | None:
    if _TINT.fullmatch(value):
        return None
    return "write a colour as # and six hex digits, such as --tint=#FF8800"


_RSZST_VALUES: dict[str, Callable[[str], str | None]] = {"tint": _tint}


def _abmatt(arguments: Sequence[str]) -> tuple[str, ...]:
    found: list[str] = []
    seen: set[str] = set()
    items = list(arguments)
    index = 0
    while index < len(items):
        argument = items[index]
        wrong, index = _abmatt_one(items, index, argument.lower() in seen)
        seen.add(argument.lower())
        if wrong is not None:
            found.append(f'"{argument}": {wrong}')
        index += 1
    return tuple(found)


def _abmatt_one(items: list[str], index: int, again: bool) -> tuple[str | None, int]:
    """The problem with ``items[index]``, and the index of the last item it used."""
    word = items[index].lower()
    if (reason := _ABMATT_REFUSED.get(word)) is not None:
        return reason, index
    if again:
        return "it is given twice", index
    if word in _ABMATT_LISTS:
        return _names(word, items[index + 1 : index + 2]), index + 1
    if word in _ABMATT_WORDS:
        return None, index
    return _UNKNOWN_ABMATT, index


def _names(word: str, following: list[str]) -> str | None:
    """``include``/``exclude`` need the names next."""
    names = following[0] if following else ""
    if names and names.lower() not in _ABMATT_WORDS | _ABMATT_LISTS and names[0] != "-":
        return None
    return f"write the model part names after it, such as {word} then course_water,course_fence"
