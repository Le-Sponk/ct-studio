"""Object files the user supplies: ``files/objects/`` is copied into the stage (HC1 repair).

A custom track often places objects whose files are not on the game disc's auto-add list,
or the user has no auto-add library: the files then come from the track they were made for.
Every file in ``files/objects/`` (sub-folders kept, so ``brasd/x/x.brasd`` lands where the
game looks) is copied into ``.ctstudio/stage/``. ``RECORD`` lists what the last run placed,
so a file the user removes is removed from the stage too; wszst skips dot-names, so the
record never reaches the track. A part's own file (``course.kcl``, ``posteffect/...``) is
refused: it comes from its card, and two copies would race for the same name.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path, PurePosixPath

from ctstudio.core import fsutil
from ctstudio.core.build.node import BuildContext, Node, NodeResult, StepFailed
from ctstudio.core.components.registry import COMPONENT_BY_ID, COMPONENTS
from ctstudio.core.components.state import GENERATED_DIR
from ctstudio.core.validation.issues import Issue

OBJECTS_DIR = "files/objects"
RECORD = ".objects.json"
# lower-case staged name -> the part that owns it ("posteffect/" owns the whole folder)
_PART_FILES = {out.lower(): spec for spec in COMPONENTS for out in spec.outputs}


def object_files_step(root: Path) -> Node:
    source = root / OBJECTS_DIR
    stage = root / GENERATED_DIR
    record = stage / RECORD
    # the copies are outputs too, so one changed or deleted in the stage is copied again;
    # a part's file or a linked-away folder is left to run(), which explains the problem
    names = (n for n in _wanted(source) if _plain(n) and _inside(stage, stage / n))
    copies = tuple(stage / name for name in names)

    def run(ctx: BuildContext) -> NodeResult:
        wanted = _wanted(source)
        _refuse_part_files(source, wanted)
        _remove(stage, _placed(record) - set(wanted))
        try:
            _copy(source, stage, wanted)
            fsutil.atomic_write_text(record, json.dumps(wanted, indent=1) + "\n")
        except OSError as exc:
            raise _failed(
                "OBJECTS_COPY_FAILED",
                f"Could not copy the object files from {OBJECTS_DIR}/: {exc.strerror or exc}.",
                "Close programs using the files and free some disk space, then build again.",
                source,
            ) from exc
        if wanted:
            ctx.log(
                f"{len(wanted)} object file{'s' if len(wanted) > 1 else ''} from {OBJECTS_DIR}/"
            )
        return NodeResult()

    outputs = (record, *copies)
    return Node("stage:objects", (source,), outputs, {}, (), frozenset(), 2, run)


def _copy(source: Path, stage: Path, wanted: list[str]) -> None:
    for name in wanted:
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not _inside(stage, target):
            raise _failed(
                "OBJECTS_STAGE_LINKED",
                f"The track stage folder for {name} is linked to a folder outside it.",
                "Delete the project's .ctstudio/stage folder, then build again.",
                target.parent,
            )
        target.unlink(missing_ok=True)  # a link there is removed, never followed
        shutil.copy2(source / name, target)


def _inside(stage: Path, path: Path) -> bool:
    """Whether ``path``'s folder really is in the stage (not reached through a link)."""
    return path.parent.resolve().is_relative_to(stage.resolve())


def _wanted(source: Path) -> list[str]:
    """Every file to copy, as ``a/b.ext``; names starting with a dot are skipped (as wszst)."""
    if not source.is_dir():
        return []
    files = (p.relative_to(source) for p in source.rglob("*") if p.is_file())
    return sorted(f.as_posix() for f in files if not any(s.startswith(".") for s in f.parts))


def _refuse_part_files(source: Path, wanted: list[str]) -> None:
    for name in wanted:
        lower = name.lower()
        spec = _PART_FILES.get(lower) or (
            _PART_FILES["posteffect/"] if lower.startswith("posteffect/") else None
        )
        if spec is not None:
            raise _failed(
                "OBJECTS_PART_FILE",
                f"{name} in {OBJECTS_DIR}/ is a file of the {spec.name}, not an object file.",
                f"Remove it from {OBJECTS_DIR}/ and choose it on the {spec.name} card instead.",
                source / name,
            )


def _placed(record: Path) -> set[str]:
    """What the last run copied: only plain relative names, never a part's file."""
    try:
        names = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    if not isinstance(names, list):
        return set()
    return {n for n in names if isinstance(n, str) and _plain(n)}  # pyright: ignore[reportUnknownVariableType]


def _plain(name: str) -> bool:
    path = PurePosixPath(name)
    lower = name.lower()
    return (
        bool(name)
        and not path.is_absolute()
        and ".." not in path.parts
        and ":" not in name
        and "\\" not in name
        and lower not in _PART_FILES
        and not lower.startswith("posteffect/")
    )


def _remove(stage: Path, names: set[str]) -> None:
    """Delete files a previous run placed, then any folder that left empty.

    StepFailed when one cannot go (in use, or now a folder of someone else's)."""
    try:
        _remove_each(stage, names)
    except OSError as exc:
        gone = Path(exc.filename) if exc.filename else stage
        name = gone.relative_to(stage).as_posix() if _inside(stage, gone) else str(gone)
        raise _failed(
            "OBJECTS_COPY_FAILED",
            f"Could not remove {name} from {GENERATED_DIR}/, which an earlier build put there: "
            f"{exc.strerror or exc}.",
            f"Close programs using it, or move it out of {GENERATED_DIR}/ yourself, then build "
            "again.",
            gone,
        ) from exc


def _remove_each(stage: Path, names: set[str]) -> None:
    for name in sorted(names):
        path = stage / name
        if not _inside(stage, path):
            continue
        path.unlink(missing_ok=True)
        folder = path.parent
        while folder != stage and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent


def _failed(code: str, message: str, hint: str, file: Path) -> StepFailed:
    wiki = COMPONENT_BY_ID["objects"].wiki
    return StepFailed(Issue("error", "objects", code, message, hint, "stage", file, wiki))
