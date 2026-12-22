"""The project's hook scripts (P7-T06c1, ARCHITECTURE §6 ``[hooks]``).

``post_stage`` runs once every part is staged, before the track file is packed (``assemble``
waits for it, so a script may change the staged files); ``post_build`` runs once the track
file is made and checked. Owner, 2026-12-21: a project's scripts run only after the user
allowed them, asked again when a script changes; a failing script stops the build.

* A hook runs only when the user allowed that exact script (kind, full path and contents)
  for this project (``hook_trust``); otherwise ``plan_build`` raises ``HooksNotAllowed``
  before anything is built. ``ctstudio build --allow-hooks`` allows them.
* Full builds only (not one part); each runs on every build (a new run id in its key).
* It runs in the project folder with ``TS_PROJECT`` (that folder), ``TS_STAGE`` (the staged
  files), ``TS_PROFILE`` (``test`` or ``release``) and, for ``post_build``, ``TS_OUTPUT``
  (the track file). By its extension: ``.py`` with Python (``py -3`` or ``python`` on
  Windows, ``python3`` elsewhere), ``.bat``/``.cmd`` with cmd, ``.ps1`` with PowerShell,
  ``.sh`` with sh; anything else is started itself.
* A non-zero exit stops the build; the details hold the script's last output lines, which
  are also kept in ``.ctstudio/hooks/<hook>.log``.
* Review (P7-T06c1): the script is read again just before it starts and must still be the
  one allowed (``HOOK_CHANGED`` otherwise; only the moment between that read and the start
  is left). A script in a folder CT Studio writes (``.ctstudio``, ``build``) is refused, as
  a build step could change it. A ``.bat``/``.cmd`` path cmd would split or rewrite is
  refused (``& | < > ^ @`` anywhere, two ``%``, or ``( ) , ; =`` when the path has no
  space, so cmd does not quote it). Python, sh and PowerShell are looked for only in
  absolute PATH folders outside the project (Windows would look in the current folder
  first, so a project's own ``py.bat`` would start instead), and programs a script starts
  are not looked for there first either (``NoDefaultCurrentDirectoryInExePath``). Files
  the script changes (its log too, even when it fails) are reported as ``rewrote``, so
  those steps run again without a backup.
* Only the named file is checked: what it starts or reads is the user's own business.
"""

from __future__ import annotations

import hashlib
import os
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from ctstudio.core.build.assemble import BUILD_DIR
from ctstudio.core.build.hook_trust import HookTrust
from ctstudio.core.build.node import BuildContext, Node, NodeResult, Profile, StepFailed
from ctstudio.core.components.state import GENERATED_DIR
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.fsutil import atomic_write_text
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.tools.staging import run_collecting, shown_exit
from ctstudio.core.validation.issues import Issue

KINDS = ("post_stage", "post_build")
SHOWN_LIMIT = 20_000  # characters of a script the question shows
_CMD_SPLITS = "&|<>^@"
_CMD_UNQUOTED = "(),;="
_STARTABLE = (".COM", ".EXE", ".BAT", ".CMD")
LOG_DIR = ".ctstudio/hooks"
TIMEOUT = 600.0
_FIX = "Fix the [hooks] path in ctstudio.toml, or empty it, then build again."
_ALLOW = (
    "Read the scripts first: they can do anything on this computer. To allow them, build "
    "with `ctstudio build --allow-hooks`; CT Studio asks again when a script changes."
)
type Which = Callable[[str], str | None]


@dataclass(frozen=True)
class HookScript:
    kind: str  # "post_stage" or "post_build"
    path: Path
    shown: str  # as said to the user: relative to the project folder when inside it
    fingerprint: str  # what the user allows: kind, full path and contents


class HooksNotAllowed(BuildGraphError):
    """The project names hook scripts the user has not allowed (as they are now)."""

    def __init__(self, scripts: Sequence[HookScript]) -> None:
        self.scripts = tuple(scripts)
        names = "; ".join(f"{s.kind}: {s.shown}" for s in self.scripts)
        super().__init__(
            f"Nothing was built: this project runs its own scripts during the build ({names}), "
            "and you have not allowed them yet.",
            hint=_ALLOW,
        )


def hook_scripts(root: Path, manifest: Manifest) -> tuple[HookScript, ...]:
    """The hook scripts the project names, read now; BuildGraphError when one is unusable."""
    found: list[HookScript] = []
    for kind in KINDS:
        named: str = getattr(manifest.hooks, kind)
        if not named:
            continue
        path = (root / named).resolve()
        inside = path.is_relative_to(root.resolve())
        shown = visible_name(path.relative_to(root.resolve()).as_posix() if inside else str(path))
        if any(path.is_relative_to(root.resolve() / d) for d in (".ctstudio", BUILD_DIR)):
            raise BuildGraphError(
                f"Nothing was built: the {kind} hook script {shown} is in a folder CT Studio "
                "writes, so the build itself could change it.",
                hint="Keep hook scripts elsewhere, such as a hooks folder in the project, "
                "then build again.",
            )
        try:
            data = path.read_bytes()
        except OSError:
            problem = "is not there" if not path.exists() else "cannot be read"
            raise BuildGraphError(
                f"Nothing was built: the {kind} hook script {shown} {problem}.", hint=_FIX
            ) from None
        found.append(HookScript(kind, path, shown, _fingerprint(kind, path, data)))
    return tuple(found)


def _fingerprint(kind: str, path: Path, data: bytes) -> str:
    return hashlib.sha256(f"{kind}\0{path}\0".encode() + data).hexdigest()


@dataclass(frozen=True)
class ShownText:
    text: str  # at most SHOWN_LIMIT characters, hidden characters made visible
    truncated: bool  # the script is longer than what is shown


def shown_text(script: HookScript, limit: int = SHOWN_LIMIT) -> ShownText | None:
    """The script's text to show when asking (P7-T06c2); None when it is gone or is no
    longer what ``hook_scripts`` read, so what is shown is what gets allowed."""
    try:
        data = script.path.read_bytes()
    except OSError:
        return None
    if _fingerprint(script.kind, script.path, data) != script.fingerprint:
        return None
    text = data.decode("utf-8", errors="replace")
    return ShownText(_visible(text[:limit]), len(text) > limit)


def _visible(text: str) -> str:
    """Characters that change how text looks without showing themselves (direction marks,
    control characters) written out, so the text reads as what runs."""
    return "".join(f"⟨U+{ord(c):04X}⟩" if _hidden(c) else c for c in text)


def visible_name(name: str) -> str:
    """A file name as said to the user: every control or format character written out,
    line breaks too, so a name cannot pose as another (``x\u202eyp.exe`` reading as
    ``xexe.py``) or break a message into made-up lines."""
    return "".join(
        f"⟨U+{ord(c):04X}⟩" if unicodedata.category(c) in ("Cc", "Cf") else c for c in name
    )


def _hidden(character: str) -> bool:
    return character not in "\t\n\r" and unicodedata.category(character) in ("Cc", "Cf")


def check_allowed(root: Path, scripts: Sequence[HookScript], trust: HookTrust) -> None:
    if missing := [s for s in scripts if not trust.allows(root, s.kind, s.fingerprint)]:
        raise HooksNotAllowed(missing)


def hook_step(
    root: Path,
    script: HookScript,
    profile: Profile,
    after: Sequence[Path],
    run_id: str,
    output: Path | None = None,
) -> Node:
    """``hook:<kind>``: run ``script`` once the files in ``after`` are made."""
    log = root / LOG_DIR / f"{script.kind}.log"

    def run(ctx: BuildContext) -> NodeResult:
        variables = {
            "TS_PROJECT": str(root),
            "TS_STAGE": str(root / GENERATED_DIR),
            "TS_PROFILE": profile,
            "NoDefaultCurrentDirectoryInExePath": "1",  # Windows: not the project's python.bat
            **({} if output is None else {"TS_OUTPUT": str(output)}),
        }
        ctx.log(f"{script.kind}: running {script.shown}")
        command = command_for(script, project=root)
        env = {**os.environ, **variables}
        _still_allowed(script)
        before = _digests(after)
        result = run_collecting(command, root, env=env, timeout=TIMEOUT, cancel=ctx.cancel)
        said = "\n".join(text for text in (result.stdout, result.stderr) if text)
        code = shown_exit(result.exit_code)
        log.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(log, f"run {run_id}\nexit {code}\n{said}\n")
        now = _digests(after)
        changed = tuple(path for path, d in now.items() if before.get(path) not in (None, d))
        if code != 0:
            failed = _failed(script, code)
            raise StepFailed(failed, details=said or None, rewrote=(*changed, log))
        return NodeResult(rewrote=changed)

    params: dict[str, object] = {
        "script": str(script.path),
        "fingerprint": script.fingerprint,
        "profile": profile,
        "run": run_id,  # new each build: hooks always run
    }
    inputs = (*after, script.path)
    return Node(f"hook:{script.kind}", inputs, (log,), params, (), frozenset(), 1, run)


def _still_allowed(script: HookScript) -> None:
    """The script about to start is the one the user allowed (read again now)."""
    try:
        data = script.path.read_bytes()
    except OSError:
        data = None
    if data is not None and _fingerprint(script.kind, script.path, data) == script.fingerprint:
        return
    raise StepFailed(
        Issue(
            "error",
            "hooks",
            "HOOK_CHANGED",
            f"The {script.kind} hook script {script.shown} changed since you allowed it, so "
            "it was not run and the build stopped.",
            "Build again to be asked about the script as it is now.",
            "hook",
            script.path,
        )
    )


def _digests(paths: Sequence[Path]) -> dict[Path, str]:
    """Every file in ``paths`` (folders: all their files) by its contents."""
    files: list[Path] = []
    for path in paths:
        files += sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    found: dict[Path, str] = {}
    for file in files:
        try:
            found[file] = hashlib.sha256(file.read_bytes()).hexdigest()
        except OSError:  # gone, or held by something the script started: not compared
            continue
    return found


def _failed(script: HookScript, code: int) -> Issue:
    return Issue(
        "error",
        "hooks",
        "HOOK_FAILED",
        f"The {script.kind} hook script {script.shown} stopped with exit status {code}, so "
        "the build stopped.",
        "Fix the script, then build again; the details show its last output.",
        "hook",
        script.path,
    )


def command_for(
    script: HookScript,
    *,
    which: Which | None = None,
    windows: bool = os.name == "nt",
    project: Path | None = None,
) -> list[str]:
    """How the script is started, by its extension (see the module docs)."""
    search = partial(on_path, windows=windows, project=project)
    which = _outside(project, which if which is not None else search)
    path = str(script.path)
    suffix = script.path.suffix.lower()
    if suffix == ".py":
        return [*_python(script, which, windows), path]
    if suffix in (".bat", ".cmd") and windows:
        if (odd := _cmd_splits(path)) is not None:
            raise StepFailed(_cmd_path(script, odd))
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", path]
    if suffix == ".ps1":
        names = ("powershell", "pwsh") if windows else ("pwsh",)
        shell = _found(script, "PowerShell", names, which)
        return [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path]
    if suffix == ".sh":
        return [_found(script, "sh", ("sh",), which), path]
    return [path]


def _cmd_splits(path: str) -> str | None:
    """A character cmd would split or rewrite ``path`` at, if any."""
    if odd := sorted(set(_CMD_SPLITS) & set(path)):
        return odd[0]
    if path.count("%") >= 2:
        return "%"
    if " " not in path and "\t" not in path and (odd := sorted(set(_CMD_UNQUOTED) & set(path))):
        return odd[0]
    return None


def on_path(name: str, *, windows: bool, project: Path | None = None) -> str | None:
    """Like ``shutil.which``, without Windows looking in the current folder first, only in
    absolute PATH folders, and passing over anything in ``project``."""
    inside = None if project is None else _plain(project)
    for candidate in _candidates(name, windows):
        if _usable(candidate, inside):
            return str(candidate)
    return None


def _candidates(name: str, windows: bool) -> list[Path]:
    given = (os.environ.get("PATHEXT") or ";".join(_STARTABLE)).split(";")  # empty: unset
    endings = [e for e in given if e.upper() in _STARTABLE]
    folders = [f for f in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(f)]
    return [Path(f) / f"{name}{e}" for f in folders for e in (endings if windows else [""])]


def _usable(candidate: Path, inside: Path | None) -> bool:
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        return False
    return inside is None or not _plain(candidate).is_relative_to(inside)


def _plain(path: Path) -> Path:
    """``path`` resolved, without the long-path prefix Windows may keep."""
    return Path(unprefixed(str(path.resolve())))


def unprefixed(text: str) -> str:
    """``\\\\?\\C:\\x`` as ``C:\\x`` and ``\\\\?\\UNC\\server\\share`` as
    ``\\\\server\\share``; anything else as it is."""
    if text.startswith("\\\\?\\UNC\\"):
        return "\\" + text[7:]
    return text[4:] if text.startswith("\\\\?\\") else text


def _outside(project: Path | None, which: Which) -> Which:
    """Only programs at absolute places outside the project."""

    def look(name: str) -> str | None:
        where = which(name)
        if where is None or not os.path.isabs(where):
            return None
        if project is not None and _plain(Path(where)).is_relative_to(_plain(project)):
            return None
        return where

    return look


def _cmd_path(script: HookScript, character: str) -> Issue:
    return Issue(
        "error",
        "hooks",
        "HOOK_PATH",
        f"The {script.kind} hook script {script.shown} cannot be started by cmd, because its "
        f"full path holds {character}, so the build stopped.",
        "Move the script to a folder whose path has only letters, digits, spaces, dots, "
        "dashes and underscores, then build again.",
        "hook",
        script.path,
    )


def _python(script: HookScript, which: Which, windows: bool) -> list[str]:
    if windows and (launcher := which("py")) is not None:
        return [launcher, "-3"]
    names = ("python", "python3") if windows else ("python3", "python")
    return [_found(script, "Python", names, which)]


def _found(script: HookScript, product: str, names: Sequence[str], which: Which) -> str:
    for name in names:
        if (where := which(name)) is not None:
            return where
    raise StepFailed(
        Issue(
            "error",
            "hooks",
            "HOOK_NO_RUNNER",
            f"The {script.kind} hook script {script.shown} needs {product}, which was not "
            "found on this computer, so the build stopped.",
            f"Install {product} (so it is on the PATH), then build again.",
            "hook",
            script.path,
        )
    )
