"""Checking ``[build] extra_wszst_args`` before ``wszst create`` runs (P7-T06a).

Measured on 2.42a (TOOLS.md "Extra wszst create arguments"): wszst takes any unique start of
an option's name (``--des`` is ``--dest``), the last ``--dest`` wins, a word that is not an
option is one more folder to pack, and ``--test`` writes nothing. So each argument must be a
whole long name from ``wszst_options`` (``--name``, or ``--name=value`` when it takes one),
and the options CT Studio sets itself, or that would stop the track file being an SZS, are
refused with the setting to use instead. A problem stops the build before any step runs.
"""

from __future__ import annotations

from collections.abc import Sequence

from ctstudio.core.tools.wszst_options import NONE, OPTIONAL, REQUIRED

_KIND = {**dict.fromkeys(NONE, "none"), **dict.fromkeys(REQUIRED, "required")}
_KIND.update(dict.fromkeys(OPTIONAL, "optional"))
_WHERE = "CT Studio chooses where the track file is written and replaces it itself"
_REASONS = {
    **dict.fromkeys(
        ("dest", "DEST", "overwrite", "update", "remove-dest", "chdir", "esc", "number"), _WHERE
    ),
    "test": "with it wszst writes no track file",
    "zero": "CT Studio needs wszst's real exit status to report its errors",
    **dict.fromkeys(
        ("cache", "cname", "log-cache"),
        "it writes files outside the project's build (CT Studio keeps its own build cache)",
    ),
    **dict.fromkeys(
        ("no-compress", "fast", "compr"),
        "choose the compression in Build settings (Test and Release builds)",
    ),
    **dict.fromkeys(
        ("u8", "wu8", "pack", "brres", "breff", "breft", "szs", "wbz", "wlz", "xyz"),
        "CT Studio makes an SZS track file",
    ),
    **dict.fromkeys(
        ("yaz0", "yaz1", "bz", "bzip2", "cybz", "ybz", "lz", "lzma", "cylz", "ylz"),
        "CT Studio makes an SZS track file",
    ),
    **dict.fromkeys(("auto-add", "autoadd-path"), "turn auto-add on or off in Build settings"),
    **dict.fromkeys(
        ("help", "xhelp", "version", "makedoc", "sh", "bash", "json", "php", "array"),
        "it prints information instead of making the track file",
    ),
}
_WHOLE = "write its whole name, as `wszst help create` shows it"
HINT = (
    "Change [build] extra_wszst_args in ctstudio.toml (docs/user/PROJECT_FILE.md says what "
    "is allowed), then build again."
)


def problems(arguments: Sequence[str]) -> tuple[str, ...]:
    """One plain sentence per argument CT Studio will not pass to ``wszst create``."""
    return tuple(p for p in map(_problem, arguments) if p is not None)


def _problem(argument: str) -> str | None:
    shown = f'"{argument}"'
    if (wrong := _shape(argument, shown)) is not None:
        return wrong
    name, equals, value = argument[2:].partition("=")
    kind = _KIND.get(name)
    if kind is None:
        return f"{shown}: not a wszst create option CT Studio knows ({_WHOLE})"
    if (reason := _REASONS.get(name)) is not None:
        return f"{shown}: {reason}"
    return _value(shown, name, kind, (equals, value))


def _shape(argument: str, shown: str) -> str | None:
    """A problem with how the argument is written, before its name is looked at."""
    if any(ord(c) < 32 for c in argument):
        return f"{shown}: it holds a control character (such as a line break) wszst cannot take"
    if argument.startswith("--") and argument != "--":
        return None
    if argument.startswith("-") and argument not in ("-", "--"):
        return f"{shown}: write the option's whole name, starting with --"
    return f"{shown} is not an option: wszst would read it as another folder to pack"


def _value(shown: str, name: str, kind: str, written: tuple[str, str]) -> str | None:
    equals, value = written
    if kind == "required" and not value:
        return f"{shown}: --{name} needs a value, written --{name}=value"
    if kind == "none" and equals:
        return f"{shown}: --{name} takes no value"
    return None
