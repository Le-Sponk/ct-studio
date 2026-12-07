#!/usr/bin/env python3
"""Check the Blender the integration tests will use on CI, before they run (P6-T06).

    uv run python scripts/ci_blender.py check            # Integration: the required Blender
    uv run python scripts/ci_blender.py compat           # choose the compatibility Blender
    uv run python scripts/ci_blender.py check --compat   # weekly job: that Blender

The tests skip when Blender, the add-on or the generated fixtures are missing, which is right
on a developer's machine but would hide a broken CI setup. ``check`` stops the job first, with
one ``::error::`` line per problem: the Blender chosen by ``CTSTUDIO_BLENDER_TOOL`` (see
``tool_paths.blender_tool``) must be the one the job is for (``REQUIRED_BLENDER`` or
``COMPAT_BLENDER`` in ``tool_catalogue.py``, the only place naming the versions), be installed
and report that version, and the add-on and the fixtures must be there. ``compat`` prints the
compatibility Blender's name and, on GitHub, sets ``CTSTUDIO_BLENDER_TOOL`` for later steps.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import tool_paths
from tool_catalogue import ALL_TOOLS, COMPAT_BLENDER, REQUIRED_BLENDER, Tool

REPO = Path(__file__).resolve().parents[1]
ADDON_INIT = REPO / "vendor" / "blender-mkw-utilities" / "__init__.py"
# The last fixture make_fixtures.py writes for the bridge tests (the broken variants).
FIXTURE = REPO / "tests" / "fixtures" / "generated" / "fixture_broken_unflagged.blend"
CHOICE = "CTSTUDIO_BLENDER_TOOL"
VERSION_TIMEOUT_S = 120
SKIPPED = (
    "The Blender integration tests would be skipped or would test the wrong Blender; fix the "
    "step's errors above."
)

type VersionOf = Callable[[Path], str]


class NoVersion(RuntimeError):
    """``blender --version`` printed nothing: its exit code and first error line say why."""


@dataclass(frozen=True)
class Setup:
    """What the Blender integration tests need on this machine."""

    tool_name: str  # the chosen catalogue name
    blender: Path
    addon: Path  # the add-on's __init__.py
    fixture: Path


def current() -> Setup:
    return Setup(tool_paths.BLENDER_TOOL, tool_paths.BLENDER, ADDON_INIT, FIXTURE)


def version_line(blender: Path) -> str:
    """The first line ``blender --version`` prints (blocking); ``NoVersion`` when none."""
    done = subprocess.run(  # noqa: S603 - a fixed argv, no shell
        [str(blender), "--version"],
        capture_output=True,
        text=True,
        timeout=VERSION_TIMEOUT_S,
        check=False,
    )
    lines = done.stdout.strip().splitlines()
    if lines:
        return lines[0].strip()
    said = done.stderr.strip().splitlines()
    reason = f"it said: {said[0].strip()}" if said else "it wrote no error text"
    raise NoVersion(f"'--version' printed nothing (exit code {done.returncode}); {reason}")


def once(version_of: VersionOf) -> VersionOf:
    """``version_of`` that starts each Blender once, then repeats its answer."""
    seen: dict[Path, str] = {}

    def cached(blender: Path) -> str:
        if blender not in seen:
            seen[blender] = version_of(blender)
        return seen[blender]

    return cached


def _wrong_tool(name: str, *, compat: bool) -> str | None:
    if name not in ALL_TOOLS or not name.startswith("blender"):
        return f"{CHOICE} is '{name}', which is no Blender in scripts/tool_catalogue.py."
    wanted, kind = (COMPAT_BLENDER, "compatibility") if compat else (REQUIRED_BLENDER, "required")
    if name == wanted.name:
        return None
    return (
        f"This job needs the {kind} Blender {wanted.version} ('{wanted.name}'), but {CHOICE} "
        f"chooses '{name}'."
    )


def _blender_problem(tool: Tool, blender: Path, version_of: VersionOf) -> str | None:
    if not blender.is_file():
        return (
            f"Blender {tool.version} is not installed at {blender}: run "
            f"uv run python scripts/bootstrap_tools.py --only {tool.name}"
        )
    try:
        line = version_of(blender)
    except (OSError, subprocess.SubprocessError, NoVersion) as exc:
        return f"Blender at {blender} did not start: {exc}"
    if line == f"Blender {tool.version}" or line.startswith(f"Blender {tool.version} "):
        return None
    return f"Blender at {blender} reports '{line}', not Blender {tool.version}."


def problems(setup: Setup, *, compat: bool, version_of: VersionOf) -> list[str]:
    """Why the Blender integration tests would skip (or test another Blender); [] when ready."""
    wrong = _wrong_tool(setup.tool_name, compat=compat)
    if wrong is not None:
        return [wrong]
    found = [_blender_problem(ALL_TOOLS[setup.tool_name], setup.blender, version_of)]
    if not setup.addon.is_file():
        found.append(
            f"The add-on is not checked out ({setup.addon} is missing): check out with submodules."
        )
    if not setup.fixture.is_file():
        found.append(
            f"The test fixtures are not generated ({setup.fixture} is missing): run "
            "uv run python scripts/fixtures/make_fixtures.py"
        )
    return [problem for problem in found if problem is not None]


def _check(compat: bool) -> int:
    setup = current()
    version_of = once(version_line)  # Blender starts once: problems() already asked it
    found = problems(setup, compat=compat, version_of=version_of)
    if found:
        for problem in (*found, SKIPPED):
            print(f"::error::{problem}")
        return 1
    print(f"{version_of(setup.blender)} ({setup.tool_name}) is ready for the integration tests.")
    return 0


def _compat() -> int:
    github_env = os.environ.get("GITHUB_ENV")
    if github_env:
        with Path(github_env).open("a", encoding="utf-8", newline="\n") as later_steps:
            later_steps.write(f"{CHOICE}={COMPAT_BLENDER.name}\n")
    print(COMPAT_BLENDER.name)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the Blender the CI tests will use.")
    parser.add_argument("command", choices=("check", "compat"))
    parser.add_argument("--compat", action="store_true", help="check the compatibility Blender")
    args = parser.parse_args(argv)
    if args.command == "compat":
        return _compat()
    return _check(args.compat)


if __name__ == "__main__":
    sys.exit(main())
