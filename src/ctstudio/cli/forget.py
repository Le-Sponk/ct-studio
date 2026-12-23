"""``ctstudio forget``: drop the kept material edits of the course model (P7-T07b).

``ctstudio capture`` keeps a material's BrawlCrate or RiiStudio edits for every build, and
material rules then leave that material alone. ``ctstudio forget --material NAME`` drops
them (``core.components.forget``; the kept file is moved aside as a backup), so the
material rules apply to it again from the next build. Exit status: 0 forgotten, 1 nothing
forgotten (the reason is printed), 2 bad command line.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ctstudio.core.components.forget import Forgotten, forget_captured
from ctstudio.core.project.project import Project


def add_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "forget",
        help="drop the course model's kept material edits, so material rules apply again",
        description="Drop the material edits ctstudio capture kept for the course model of "
        "the project in FOLDER (default: this folder), so the material rules apply to those "
        "materials again from the next build. Exit status: 0 forgotten, 1 nothing "
        "forgotten, 2 bad command line.",
    )
    parser.add_argument("folder", nargs="?", type=Path, default=Path(), help="the project folder")
    parser.add_argument(
        "--material",
        action="append",
        required=True,
        metavar="NAME",
        help="the material whose kept edits to drop (repeatable; CAPTURED.txt lists them)",
    )


def run(args: argparse.Namespace) -> int:
    root: Path = args.folder.resolve()
    with Project.open(root) as project:
        forgotten = forget_captured(project, args.material)
    print(_report(forgotten, root))
    return 0


def _report(forgotten: Forgotten, root: Path) -> str:
    names = ", ".join(forgotten.materials)
    lines = [
        f"Forgot your edits to {names}. Build again: the material rules apply to "
        f"{'it' if len(forgotten.materials) == 1 else 'them'} again."
    ]
    if forgotten.backups:
        folder = forgotten.folder.relative_to(root).as_posix()
        lines.append(f"The kept files were moved aside as backups in {folder}/:")
        lines += [f"  {backup.name}" for backup in forgotten.backups]
    return "\n".join(lines)
