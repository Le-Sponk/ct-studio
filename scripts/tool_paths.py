"""Where bootstrap_tools.py (and the S3a recipe) put each tool, on Linux and Windows.

Shared by scripts/, spikes/ and tests/ so a tool path is spelled once. Windows
executables carry ``.exe``; checking ``Path("…/wszst").is_file()`` there is always
False, which silently skipped every integration test on the first Windows run.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping
from pathlib import Path

from tool_catalogue import ALL_TOOLS

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / ".tools"


# How a tool's exit(-1) reaches the parent: POSIX keeps the low byte, Windows the full
# 32-bit value. rszst uses it for help, usage errors and real failures (P0-T13).
EXIT_MINUS_ONE = 0xFFFFFFFF if os.name == "nt" else 255


def exe(path: Path) -> Path:
    """Return path with the platform's executable suffix (``.exe`` on Windows only)."""
    return path.with_name(path.name + ".exe") if os.name == "nt" else path


def first_existing(*candidates: Path) -> Path:
    """The first candidate that exists, else the first one (so errors name a real path)."""
    return next((c for c in candidates if c.is_file()), candidates[0])


WIIMMS_BIN = TOOLS_DIR / "wiimms-szs-tools" / "bin"
WSZST = exe(WIIMMS_BIN / "wszst")
WKCLT = exe(WIIMMS_BIN / "wkclt")
WKMPT = exe(WIIMMS_BIN / "wkmpt")
WIMGT = exe(WIIMMS_BIN / "wimgt")


def blender_tool(environ: Mapping[str, str]) -> str:
    """The catalogue name of the Blender the tests use: ``CTSTUDIO_BLENDER_TOOL`` (the weekly
    compatibility job sets ``blender-4.5``, P6-T06), else the required ``blender``."""
    return environ.get("CTSTUDIO_BLENDER_TOOL", "").strip() or "blender"


def series(version: str) -> str:
    """``major.minor`` of a version: what Blender reports as its series (``5.2.2`` -> ``5.2``)."""
    return ".".join(version.split(".")[:2])


BLENDER_TOOL = blender_tool(os.environ)
BLENDER = exe(TOOLS_DIR / BLENDER_TOOL / "blender")
# What the chosen Blender reports (``bpy.app.version_string`` starts with it); UNKNOWN_SERIES
# when the choice is no catalogue Blender (scripts/ci_blender.py says so), which no version
# starts with, so a version assertion cannot pass by comparing with "".
UNKNOWN_SERIES = "?"


def series_of(tool: str) -> str:
    """The series of catalogue tool ``tool``, else ``UNKNOWN_SERIES``."""
    return series(ALL_TOOLS[tool].version) if tool in ALL_TOOLS else UNKNOWN_SERIES


BLENDER_SERIES = series_of(BLENDER_TOOL)
ABMATT_BIN = TOOLS_DIR / "abmatt" / "bin"
ABMATT = exe(ABMATT_BIN / "abmatt")


def rszst_path(tools: Path, os_name: str) -> Path:
    """Where rszst is: a native build first (S3a recipe), then per OS.

    Linux: the official rszst.exe through Wine, a ``rszst`` launcher written by
    ``wine_rszst.py`` (P2-T08d). Windows: the release zip from
    ``bootstrap_tools.py --only riistudio`` (P0-T13).
    """
    suffix = ".exe" if os_name == "nt" else ""
    native = tools / "riistudio-build-pinned" / "source" / "cli" / f"rszst{suffix}"
    if os_name == "nt":
        return first_existing(native, tools / "riistudio" / "rszst.exe")
    return first_existing(native, tools / "riistudio-wine" / "bin" / "rszst")


def through_wine(rszst: Path) -> bool:
    """Is this the ``wine_rszst.py`` launcher for the Windows rszst.exe?"""
    return rszst.parent.name == "bin" and rszst.parent.parent.name == "riistudio-wine"


RSZST = rszst_path(TOOLS_DIR, os.name)


def tools_env(*dirs: Path) -> dict[str, str]:
    """os.environ with dirs (default: the Wiimms bin) prepended to PATH.

    ABMatt shells out to wimgt and the Blender add-on to wkclt, so both need it there.
    """
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([*(str(d) for d in dirs or (WIIMMS_BIN,)), env.get("PATH", "")])
    return env


def resolve(argv: list[str], env: dict[str, str]) -> list[str]:
    """Make argv[0] absolute using env's PATH.

    Windows CreateProcess searches the *parent's* PATH, not the one passed in env, so a
    bare ["wszst", ...] that works on Linux fails there with FileNotFoundError.
    """
    found = shutil.which(argv[0], path=env.get("PATH"))
    return [found, *argv[1:]] if found else argv
