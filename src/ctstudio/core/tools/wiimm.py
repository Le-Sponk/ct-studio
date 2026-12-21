"""Thin, typed Wiimm CLI facades; no GUI imports or shell invocations.

P2-T05a/b expose ``check``, ``analyze`` and ``create_szs``; later subtasks add proven
operations. Wiimm's exit status is not a verdict: ``check`` exits 2 on valid tracks, and
``check``/``analyze``/``create`` exit 0 on some errors, so every facade reads the output.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

from ctstudio.core.errors import CTStudioError, ParseError, ToolNotFound
from ctstudio.core.tools.discovery import discover
from ctstudio.core.tools.process import CancelToken, Stream, run
from ctstudio.core.tools.registry import TOOL_BY_ID
from ctstudio.core.validation.issues import Issue
from ctstudio.core.validation.wszst_check import parse_check

# Any Wiimm tool (wszst, wkmpt, wimgt, ...) reports failures as ``!! <tool>: ERROR #N [NAME]``.
ERROR_LINE = re.compile(r"(?m)^\s*!!\s+\w+: ERROR #(\d+) \[([^\]]+)\]")
Compression = Literal["best", "fast", "none"]
_COMPRESSION_FLAGS: dict[Compression, tuple[str, ...]] = {
    "best": (),  # the recorded default (= --compr=BEST)
    "fast": ("--fast",),
    "none": ("--no-compress",),
}
_LIST_HEADER = re.compile(r"> (\d+) director(?:y|ies) \+ (\d+) files? of [\w.]+:.*")
_ARCHIVE_MAGIC: dict[Compression, bytes] = {
    "best": b"Yaz0",
    "fast": b"Yaz0",
    "none": bytes.fromhex("55aa382d"),
}


class WiimmError(CTStudioError):
    """A Wiimm CLI rejected its input, including its exit-zero ERROR diagnostics."""

    def __init__(
        self, source: Path, exit_code: int, reason: str, *, error_code: int | None, details: str
    ) -> None:
        self.source = source
        self.exit_code = exit_code
        self.error_code = error_code
        super().__init__(
            f"Wiimm failed for {source}: {reason}",
            hint="Repair the input and rerun; inspect the tool diagnostics.",
            details=details,
        )


class WiimmCheckError(WiimmError):
    """``wszst check`` rejected the input (a distinct type for callers)."""


class AutoAddUnavailable(CTStudioError):
    """Auto-add was requested with a library that was not proven usable."""

    def __init__(self, reason: str) -> None:
        super().__init__(
            f"Wiimm auto-add is not available: {reason}",
            hint="Build without auto-add, or rebuild the library from your own game files.",
        )


@dataclass(frozen=True)
class AutoAddLibrary:
    """What ``wszst autoadd --dest PATH -vv`` reported for a library folder.

    Entries are ``"<TYPE> <name>"``. Wiimm checks each file against its own list of the
    original files, so ``found`` with no ``invalid`` is evidence of real, usable content;
    exit 0, the folder existing or the search-path list are not. It is a snapshot: verify
    right before building.
    """

    path: Path
    found: tuple[str, ...]
    missed: tuple[str, ...]
    invalid: tuple[str, ...]

    @property
    def names(self) -> frozenset[str]:
        """The file names found, without their type."""
        return frozenset(entry.split(" ", 1)[-1] for entry in self.found)

    def unusable_reason(self) -> str | None:
        if self.invalid:
            shown = ", ".join(entry.split(" ", 1)[-1] for entry in self.invalid[:3])
            return f"{len(self.invalid)} file(s) in {self.path} are not the originals: {shown}"
        if not self.found:
            return f"none of the auto-add files are in {self.path}"
        return None


@dataclass(frozen=True)
class WiimmOutput:
    exit_code: int
    stdout: str
    stderr: str


def executable_for(tool: str, configured: Path | None) -> Path:
    """The configured Wiimm executable, else the discovered (including dev) one."""
    if configured is not None:
        return configured.resolve()
    location = discover(TOOL_BY_ID[tool], include_dev=True)
    if location is None:
        raise ToolNotFound(tool, hint="Configure Wiimms SZS Tools or bootstrap the pinned tools.")
    return location.path


def invoke(
    executable: Path | None,
    args: list[str],
    cwd: Path,
    timeout: float,
    cancel: CancelToken | None,
    *,
    tool: str = "wszst",
) -> WiimmOutput:
    """Run a Wiimm tool collecting complete streams (the runner keeps only bounded tails)."""
    lines: dict[Stream, list[str]] = {"stdout": [], "stderr": []}

    def collect(stream: Stream, line: str) -> None:
        lines[stream].append(line)

    result = run(
        [executable_for(tool, executable), *args],
        cwd=cwd,
        timeout=timeout,
        cancel=cancel,
        on_line=collect,
        check=False,
    )
    return WiimmOutput(result.exit_code, "\n".join(lines["stdout"]), "\n".join(lines["stderr"]))


def raise_on_error(
    out: WiimmOutput, source: Path, ok_exits: tuple[int, ...], kind: type[WiimmError] = WiimmError
) -> None:
    """``ERROR #`` fails at any exit status; so does an exit outside ``ok_exits``."""
    details = out.stderr or out.stdout
    if match := ERROR_LINE.search(f"{out.stderr}\n{out.stdout}"):
        reason = f"ERROR #{match.group(1)} [{match.group(2)}]"
        raise kind(source, out.exit_code, reason, error_code=int(match.group(1)), details=details)
    if out.exit_code not in ok_exits:
        reason = f"tool exited {out.exit_code}: {details}"
        raise kind(source, out.exit_code, reason, error_code=None, details=details)


def check(
    source: Path,
    *,
    executable: Path | None = None,
    timeout: float = 120,
    cancel: CancelToken | None = None,
) -> list[Issue]:
    """Validate an SZS or stage directory, collecting the complete tool report.

    Exit 2 can contain valid findings, while exit 0 can contain an ERROR. A prefix
    without a findings summary is incomplete, never evidence of a clean track.
    """
    source = Path(source).resolve()
    out = invoke(executable, ["check", source.name], source.parent, timeout, cancel)
    raise_on_error(out, source, (0, 2), WiimmCheckError)
    return parse_check(out.stdout, source, exit_code=out.exit_code)


def analyze(
    source: Path,
    *,
    executable: Path | None = None,
    timeout: float = 120,
    cancel: CancelToken | None = None,
) -> dict[str, object]:
    """Return ``wszst analyze --json`` for an SZS or stage directory.

    ``valid == 1`` means Wiimm could analyse the input; it is **not** a complete-track
    verdict (an empty archive is ``valid``). Use ``valid_track``, ``warn`` and the
    empty ``sha1_*`` hashes of missing components for track status. An unsupported
    file exits 0 with ``valid: 0`` and is raised as a ``WiimmError``.
    """
    source = Path(source).resolve()
    out = invoke(executable, ["analyze", "--json", source.name], source.parent, timeout, cancel)
    raise_on_error(out, source, (0,))
    try:
        parsed: object = json.loads(out.stdout)
    except json.JSONDecodeError as exc:
        raise ParseError(str(source), "wszst analyze output is not JSON") from exc
    if not isinstance(parsed, dict):
        raise ParseError(str(source), "wszst analyze JSON is not an object")
    report = cast(dict[str, object], parsed)
    if report.get("valid") != 1:
        reason = str(report.get("warning") or "input could not be analysed")
        raise WiimmError(source, out.exit_code, reason, error_code=None, details=out.stdout)
    return report


def create_szs(
    stage: Path,
    dest: Path,
    *,
    compression: Compression = "best",
    auto_add: AutoAddLibrary | None = None,
    overwrite: bool = False,
    extra: Sequence[str] = (),
    executable: Path | None = None,
    timeout: float = 300,
    cancel: CancelToken | None = None,
) -> Path:
    """Build ``dest`` from the ``stage`` directory; return it only if it was written.

    ``extra``: options checked by ``wszst_extra.problems`` (the project's
    ``extra_wszst_args``), put before CT Studio's own so those win if they ever overlap.

    Wiimm exits 0 when the destination exists or its folder is missing (``ERROR #64``/
    ``#82`` on stderr), and ``create`` does not validate: run ``check`` afterwards.
    ``auto_add`` takes a library verified by ``wiimm_autoadd.autoadd_verify``; one with no
    original files or any invalid file is refused before wszst runs, because wszst
    silently builds without the missing objects.
    """
    if auto_add is not None and (reason := auto_add.unusable_reason()) is not None:
        raise AutoAddUnavailable(reason)
    stage, dest = Path(stage).resolve(), Path(dest).resolve()
    args = ["create", stage.name, *extra, "--dest", str(dest), *_COMPRESSION_FLAGS[compression]]
    if overwrite:
        args.append("--overwrite")
    if auto_add is not None:
        args += ["--auto-add", "--autoadd-path", str(auto_add.path)]
    before = dest.stat().st_mtime_ns if dest.exists() else None
    out = invoke(executable, args, stage.parent, timeout, cancel)
    raise_on_error(out, stage, (0,))
    _require_archive(dest, before, compression, out)
    return dest


def list_files(
    archive: Path,
    *,
    executable: Path | None = None,
    timeout: float = 120,
    cancel: CancelToken | None = None,
) -> tuple[str, ...]:
    """The files inside an SZS/U8 archive, as ``a/b.ext`` paths (folders left out)."""
    archive = Path(archive).resolve()
    out = invoke(executable, ["list", archive.name], archive.parent, timeout, cancel)
    raise_on_error(out, archive, (0,))
    return parse_list(out.stdout, archive)


def parse_list(text: str, archive: Path) -> tuple[str, ...]:
    """Read ``wszst list`` (2.42a): a count header, then one entry per line; folders end in /.

    Counts that disagree with the entries mean a cut-short report, which is refused.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    header = _LIST_HEADER.fullmatch(lines[0].strip()) if lines else None
    if header is None:
        raise ParseError("wszst list", f"no '> N directories + M files' line for {archive}")
    folders = [line for line in lines[1:] if line.endswith("/")]
    files = tuple(line for line in lines[1:] if not line.endswith("/"))
    if (len(folders), len(files)) != (int(header.group(1)), int(header.group(2))):
        raise ParseError("wszst list", f"the counts for {archive} do not match its entries")
    return files


def _require_archive(
    dest: Path, before: int | None, compression: Compression, out: WiimmOutput
) -> None:
    """Exit 0 and no ERROR still do not prove a write: require a new file of the format."""
    written = dest.is_file() and dest.stat().st_mtime_ns != before
    if not written or dest.read_bytes()[:4] != _ARCHIVE_MAGIC[compression]:
        reason = f"no SZS of the requested format was written to {dest}"
        raise WiimmError(dest, out.exit_code, reason, error_code=None, details=out.stdout)
