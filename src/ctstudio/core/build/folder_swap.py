"""Replace a whole folder safely: build the new one beside it, then swap (P6-T03).

``fresh_folder(target, prefix)`` makes an empty folder ``<prefix>*`` beside ``target``.
First it puts back the newest ``<prefix>*.old`` when ``target`` is missing (a crash between
the two renames of a swap leaves the last good folder there), then removes every other
``<prefix>*`` folder an interrupted run left. ``swap_in(staged, target)`` moves ``target``
aside to ``<staged>.old``, moves ``staged`` in and deletes the old one; when the second move
fails the old folder is put back. Each rename is tried again on ``PermissionError`` (on
Windows a virus scanner or the indexer often holds a file for a moment): ``TRIES`` times,
``WAIT`` seconds apart. Failures raise ``OSError``; the caller words them for the user.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

TRIES = 5
WAIT = 0.2
OLD = ".old"
sleep = time.sleep  # replaced by tests


def rename(source: Path, target: Path) -> None:
    """``source.rename(target)``, tried ``TRIES`` times while it raises ``PermissionError``."""
    for attempt in range(1, TRIES + 1):
        try:
            source.rename(target)
            return
        except PermissionError:
            if attempt == TRIES:
                raise
            sleep(WAIT)


def fresh_folder(target: Path, prefix: str) -> Path:
    """A new empty folder beside ``target`` (see the module text for what is cleaned)."""
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        olds = [p for p in parent.glob(f"{prefix}*{OLD}") if p.is_dir()]
        if olds:
            rename(max(olds, key=lambda p: p.stat().st_mtime_ns), target)
    for stale in parent.glob(f"{prefix}*"):
        shutil.rmtree(stale, ignore_errors=True)
    return Path(tempfile.mkdtemp(dir=parent, prefix=prefix))


def swap_in(staged: Path, target: Path) -> None:
    """Put ``staged`` in place of ``target``; on failure ``target`` is as it was."""
    old = staged.with_name(staged.name + OLD)
    if target.exists():
        rename(target, old)
    try:
        rename(staged, target)
    except OSError:
        if old.exists():
            rename(old, target)
        raise
    shutil.rmtree(old, ignore_errors=True)
