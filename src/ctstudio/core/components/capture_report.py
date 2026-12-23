"""What ``ctstudio capture`` and the Materials window share around a capture (P7-T07c2).

``find_rszst``: RiiStudio CLI where Settings → Tools or the usual places have it (the build's
lookup, ``discover``); ``ToolNotFound`` says how to set it up. ``report``: what a capture
kept, left out and could not use, for a person; ``keep_one`` says how to keep a material
whose only change is its lighting colours (the CLI's option, or the command for the
window). ``brief`` says it in a few lines for the window.
"""

from __future__ import annotations

from pathlib import Path

from ctstudio.core.components.capture import SUMMARY, Capture
from ctstudio.core.errors import ToolNotFound
from ctstudio.core.tools.discovery import ToolLocation, default_dev_root, discover
from ctstudio.core.tools.registry import TOOL_BY_ID

SET_UP = "Run ctstudio setup rszst, or set its path in CT Studio's Settings → Tools."


def find_rszst(configured: Path | None) -> ToolLocation:
    found = discover(
        TOOL_BY_ID["rszst"], configured=configured, include_dev=True, dev_root=default_dev_root()
    )
    if found is None:
        raise ToolNotFound("RiiStudio CLI", hint=SET_UP)
    return found


def report(captured: Capture, root: Path, *, keep_one: str) -> str:
    """Every kept material with what changed, one per line (the CLI)."""
    kept = captured.kept
    lines = [f"Kept your edits to {len(kept)} material{'s' if len(kept) != 1 else ''}:"]
    lines += [
        f"  {change.material}: {change.described()}"
        + (" (already kept)" if change.material in captured.same else "")
        for change in kept
    ]
    if captured.left:
        names = ", ".join(change.material for change in captured.left)
        lines.append(
            f"Left out (only their lighting colours changed, which saving often rewrites; "
            f"{keep_one}): {names}"
        )
    if captured.added:
        lines.append(
            "Not in the model CT Studio builds, so no build can apply edits to them "
            f"(new or renamed in the editor): {', '.join(captured.added)}"
        )
    lines.append(
        f"{_next(captured)} They are in {_folder(captured, root)}/ ({SUMMARY} lists them)."
    )
    return "\n".join(lines)


def brief(captured: Capture, root: Path, *, keep_one: str, most: int = 3) -> str:
    """The same in a few lines, naming at most ``most`` of each (the Materials window: its
    label has room for a few lines; CAPTURED.txt lists everything)."""
    kept = [change.material for change in captured.kept]
    count = f"{len(kept)} material{'s' if len(kept) != 1 else ''}"
    if len(captured.same) < len(kept):
        lines = [f"Kept your edits to {count}: {_names(kept, most)}. Build again to use them."]
    else:
        lines = [
            f"Nothing new was kept: your edits to {count} were already kept: {_names(kept, most)}."
        ]
    if captured.left:
        names = _names([change.material for change in captured.left], most)
        lines.append(f"Left out (only their lighting colours changed; {keep_one}): {names}.")
    if captured.added:
        names = _names(list(captured.added), most)
        lines.append(
            f"Not in the model CT Studio builds (new or renamed in the editor), so no build "
            f"can use them: {names}."
        )
    lines.append(f"{SUMMARY} in {_folder(captured, root)}/ lists them and what changed.")
    return "\n".join(lines)


def _next(captured: Capture) -> str:
    new = len(captured.same) < len(captured.kept)
    return "Build again to use them." if new else "Nothing new was kept."


def _folder(captured: Capture, root: Path) -> str:
    return captured.folder.relative_to(root).as_posix()


def _names(names: list[str], most: int) -> str:
    shown = ", ".join(names[:most])
    return shown if len(names) <= most else f"{shown} and {len(names) - most} more"
