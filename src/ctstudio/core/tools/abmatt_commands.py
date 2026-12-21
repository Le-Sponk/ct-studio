"""A project's own ABMatt command file, run on the course model (P7-T06b1).

Measured on ABMatt 1.3.2 (TOOLS.md "ABMatt command files", P7-T06b1): a run is all or
nothing, so a failing line writes nothing; a line matching no material exits 1 ("No items
found in selection! (<line>)"); an unknown command exits -1 ("Failed to parse: '<line>'
..."); a UTF-8 byte-order mark (Notepad's) makes the first line an unknown command; ``#``
lines, blank lines and CRLF line ends are fine; a file that changes nothing writes nothing.
So the text goes to ABMatt without a byte-order mark, a failure says ABMatt's own sentence,
and the archive is replaced (keeping a backup) only when ABMatt wrote something new.

Lines that work with another file are refused before ABMatt runs (P7-T06b1 review, measured):
``save`` writes a copy anywhere and leaves the model unchanged, so the build would succeed
without the user's lines; ``convert``, ``-b ...`` and ``... in file ...`` do nothing; a
relative ``load`` looks in CT Studio's work folder.
"""

from __future__ import annotations

import re
from pathlib import Path

from ctstudio.core.errors import CTStudioError
from ctstudio.core.tools.abmatt import AbmattError, runner
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import deliver, stage

_OTHER_FILE = re.compile(r"^(?:-|save|convert|load)|\bin\s+file\b", re.IGNORECASE)
# ABMatt's sentences about a failing line (P7-T06b1 reviews: measured on 1.3.2).
_REASON = re.compile(
    r"(No items found in selection!.*|Failed to parse:.*|No such file .*|No texture matching .*"
    r"|Failed to find image .*)$",
    re.MULTILINE,
)


class CommandFileError(CTStudioError):
    """ABMatt refused the project's command file; the model was not changed."""

    def __init__(self, shown: str, reason: str, details: str | None) -> None:
        super().__init__(
            f"Your ABMatt command file {shown} could not be run: {reason}",
            hint="Fix that line in the file, then build again.",
            details=details,
        )


def run_command_file(
    archive: Path,
    text: str,
    shown: str,
    *,
    executable: Path | None = None,
    wimgt: Path | None = None,
    timeout: float = 300,
    cancel: CancelToken | None = None,
) -> bool:
    """Run ``text`` (the file ``shown``) on ``archive``; whether it changed the archive."""
    if (line := _other_file(text)) is not None:
        raise CommandFileError(shown, line, None)
    path = Path(archive).resolve()
    tool = runner(executable, wimgt, timeout, cancel)
    with stage("abmatt") as work:
        before = path.read_bytes()
        (work / "in.brres").write_bytes(before)
        commands = work / "commands.txt"
        commands.write_text(text.removeprefix("\ufeff"), encoding="utf-8", newline="")
        try:
            tool.run(work, path, ["-b", "in.brres", "-f", commands.name, "-o"])
        except AbmattError as exc:
            raise CommandFileError(shown, _reason(exc), exc.details) from exc
        data = (work / "in.brres").read_bytes()
        if data == before:
            return False
        deliver(path, data)
        return True


def _other_file(text: str) -> str | None:
    """Why the first line that works with another file is refused; None when none does."""
    for number, raw in enumerate(text.removeprefix("\ufeff").splitlines(), start=1):
        if _OTHER_FILE.search(raw.split("#", 1)[0].strip()):  # "#" starts a comment
            return (
                f"line {number} ({raw.strip()}) works with another file; CT Studio opens and saves "
                "the course model itself, so remove that line"
            )
    return None


def _reason(error: AbmattError) -> str:
    """ABMatt's own sentence about the failing line, else a plain one (details: its output)."""
    found = _REASON.search(error.details or "")
    if found is not None:
        return found.group(1).strip()
    return "ABMatt stopped without saying which line was wrong (the details show its output)"
