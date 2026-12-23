"""``ctstudio capture``: keep the material edits made to the course model elsewhere (P7-T07a).

The course model CT Studio built was edited in BrawlCrate or RiiStudio; this keeps the changed
materials' edits for every later build (``core.components.capture``) and says which were
kept, which were left out (only lighting colours changed) and which the model CT Studio
builds does not have. ``--material NAME`` also keeps a lighting-only change. It needs
RiiStudio CLI. Exit status: 0 captured, 1 nothing captured (the reason is printed),
2 bad command line.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ctstudio.core.components.capture import capture_edit
from ctstudio.core.components.capture_report import find_rszst, report
from ctstudio.core.project import settings
from ctstudio.core.project.project import Project
from ctstudio.core.project.settings import SettingsError
from ctstudio.core.tools.discovery import ToolLocation

KEEP_ONE = "name one with --material to keep it"


def add_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "capture",
        help="keep the course model's material edits made in another program",
        description="Keep the material edits made in BrawlCrate or RiiStudio to the course "
        "model of the project in FOLDER (default: this folder), so every later build "
        "applies them. Exit status: 0 captured, 1 nothing captured, 2 bad command line.",
    )
    parser.add_argument("folder", nargs="?", type=Path, default=Path(), help="the project folder")
    parser.add_argument(
        "--material",
        action="append",
        default=[],
        metavar="NAME",
        help="also keep this material when only its lighting colours changed (repeatable)",
    )


def run(args: argparse.Namespace) -> int:
    root: Path = args.folder.resolve()
    with Project.open(root) as project:
        captured = capture_edit(project, _rszst(), materials=args.material)
    print(report(captured, root, keep_one=KEEP_ONE))
    return 0


def _rszst() -> ToolLocation:
    try:
        configured = settings.load().configured().get("rszst")
    except SettingsError as exc:
        print(f"Warning: {exc.user_message} Looking for the tools without it.", file=sys.stderr)
        configured = None
    return find_rszst(configured)
