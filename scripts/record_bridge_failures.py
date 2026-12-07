#!/usr/bin/env python3
"""Record real bridge failures and warnings for the P6-T04 issue tests.

    uv run python scripts/fixtures/make_fixtures.py   # once: the fixture .blend files
    uv run python scripts/record_bridge_failures.py

Runs one bridge job per case in real Blender (``.tools/``) through core's ``run_job``, on a
copy of a generated fixture (the broken variants come from make_broken_blends.py), and writes
what the bridge left to ``tests/fakes/recordings/blender/<version>/``:
``error-<case>.json`` (``error.json`` as written), ``manifest-<case>.json`` (the manifest)
or ``blender-error-<case>.json`` (the adapter's ``BlenderError``: no result file).

Each case says what it must leave (an ``error.json`` of a given stage, a ``BlenderError`` or
a manifest, with exactly the scene checks it expects); anything else stops the script, so a
machine where a "missing" tool is found anyway cannot write a misleading recording. The
tool-missing cases run with every PATH folder holding wkclt, wszst or abmatt removed.

Paths are replaced by ``<project>`` (the case's project copy), ``<repo>`` and ``<home>``
(also without the drive: core's Blender adapter cuts a report at the drive's colon), times
are rounded, and a manifest's ``images`` are left out: they are absolute paths of this
machine, which the reader would refuse on another system once replaced.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
import tool_paths as tp
from tool_catalogue import REQUIRED_BLENDER

from ctstudio.core.bridge.addon import ADDON_COMMIT
from ctstudio.core.bridge.job import ExportRequest, Job
from ctstudio.core.bridge.run import BridgeRunError, run_job
from ctstudio.core.tools.blender import BlenderError

FIXTURES = REPO / "tests" / "fixtures" / "generated"
ADDON = REPO / "vendor" / "blender-mkw-utilities"
RECORDED = REQUIRED_BLENDER.version  # the folder the recordings go to
OUT = REPO / "tests" / "fakes" / "recordings" / "blender" / RECORDED
KCL = ExportRequest("kcl", "course.kcl", "KCL", {"kclExportUnBeanCorner": "LOWER"})
COURSE = ExportRequest("dae", "course.dae", "Course")
TOOLS = (tp.WIIMMS_BIN, tp.ABMATT_BIN)
HIDDEN = ("wkclt", "wszst", "abmatt")  # what the tool-missing cases must not find on PATH


@dataclass(frozen=True)
class Case:
    name: str
    blend: str  # a generated fixture
    exports: tuple[ExportRequest, ...]
    expect: str  # "error:<stage>", "blender-error" or "manifest"
    tools: tuple[Path, ...] = TOOLS  # () also hides every PATH folder holding a HIDDEN tool
    damage: Callable[[Path], None] | None = None  # breaks the project copy before the run
    # A manifest's first export must report exactly these scene checks (P6-T04b); "far" as
    # "object:axis" entries. Lists left out must be empty.
    checks: Mapping[str, list[str]] = field(default_factory=lambda: {})


def _broken_addon(project: Path) -> None:
    """An add-on folder missing one of its modules, as a half-copied checkout is."""
    shutil.copytree(ADDON, project / "addon", ignore=shutil.ignore_patterns(".git*"))
    (project / "addon" / "export_dae.py").unlink()


def _cut_blend(project: Path) -> None:
    blend = project / "course.blend"
    blend.write_bytes(blend.read_bytes()[:4096])


MAP = ExportRequest("minimap", "map_model.brres", "Course")
GOOD = "fixture_track_good.blend"
CASES = (
    Case("tool-missing-kcl", GOOD, (KCL,), "error:export", tools=()),
    Case("tool-missing-abmatt", GOOD, (MAP,), "error:export", tools=()),
    Case(
        "no-material",
        "fixture_broken_no_material.blend",
        (ExportRequest("minimap", "map_model.brres", "Minimap"),),
        "error:export",
    ),
    Case(
        "collection-missing",
        GOOD,
        (ExportRequest("kcl", "course.kcl", "Collision"),),
        "error:export",
    ),
    Case("addon-broken", GOOD, (KCL,), "error:addon", damage=_broken_addon),
    Case("blend-damaged", GOOD, (KCL,), "blender-error", damage=_cut_blend),
    Case("texture-clash", "fixture_broken_texture_clash.blend", (COURSE,), "manifest"),
    Case(
        "unflagged",
        "fixture_broken_unflagged.blend",
        (KCL,),
        "manifest",
        checks={"unflagged": ["rock"]},
    ),
    Case(
        "too-big",
        "fixture_broken_too_big.blend",
        (KCL,),
        "manifest",
        checks={"far": ["far_F0000:x"]},
    ),
    Case(
        "course-checks",
        "fixture_broken_course_checks.blend",
        (COURSE,),
        "manifest",
        checks={
            "no_material": ["course_bare"],
            "images_missing": ["grass.png"],
            "images_unsaved": ["painted"],
            "images_packed": ["water.png"],
        },
    ),
    Case("rotated-ring", "fixture_broken_rotated_ring.blend", (KCL,), "manifest"),
    Case(
        "slots",
        "fixture_broken_slots.blend",
        (COURSE,),
        "manifest",
        checks={"no_material": ["course_patch"]},
    ),
)
CHECK_LISTS = (
    "unflagged",
    "far",
    "no_material",
    "images_missing",
    "images_unsaved",
    "images_packed",
)


@contextmanager
def _path_without_tools(hide: bool) -> Generator[None]:
    """PATH without the folders holding a HIDDEN tool (Blender inherits it) while ``hide``."""
    saved = os.environ.get("PATH", "")
    if hide:
        folders = [f for f in saved.split(os.pathsep) if f and not _holds_tool(Path(f))]
        os.environ["PATH"] = os.pathsep.join(folders)
    try:
        yield
    finally:
        os.environ["PATH"] = saved


def _holds_tool(folder: Path) -> bool:
    return any((folder / n).is_file() or (folder / f"{n}.exe").is_file() for n in HIDDEN)


def _check(case: Case, name: str, document: dict[str, object]) -> None:
    """Stop when the run did not fail (or succeed) the way the case is about."""
    kind, _, stage = case.expect.partition(":")
    got = f"{name.removesuffix(f'-{case.name}')}:{document.get('stage', '')}".rstrip(":")
    if got != case.expect:
        raise SystemExit(f"{case.name}: expected {case.expect}, got {got}: {document}")
    if kind == "error" and stage == "export" and document.get("kind") != case.exports[0].kind:
        raise SystemExit(f"{case.name}: another export failed: {document}")
    if kind == "manifest":
        _check_scene(case, document)


def _check_scene(case: Case, document: dict[str, object]) -> None:
    exports = cast("list[dict[str, Any]]", document["exports"])
    found: dict[str, Any] = exports[0].get("checks", {})
    for name in CHECK_LISTS:
        got = found.get(name, [])
        if name == "far":
            got = [f"{item['object']}:{item['axis']}" for item in got]
        if got != case.checks.get(name, []):
            raise SystemExit(f"{case.name}: checks.{name} is {got}, expected {case.checks}")
    if found.get("unchecked"):
        raise SystemExit(f"{case.name}: the checks could not be made: {found['unchecked']}")


def _project(root: Path, case: Case) -> Path:
    project = root / case.name
    project.mkdir()
    shutil.copyfile(FIXTURES / case.blend, project / "course.blend")
    for folder in ("textures", "clash"):
        if (FIXTURES / folder).is_dir():
            shutil.copytree(FIXTURES / folder, project / folder)
    if case.damage is not None:
        case.damage(project)
    (project / "exports").mkdir()
    return project


def _normalise(value: object, project: Path) -> object:
    if isinstance(value, str):
        for path, name in ((project, "<project>"), (REPO, "<repo>"), (Path.home(), "<home>")):
            for form in (str(path), path.as_posix()):
                value = value.replace(form, name).replace(form[len(path.drive) :], name)
        return value
    if isinstance(value, list):
        return [_normalise(item, project) for item in cast("list[object]", value)]
    if isinstance(value, dict):
        entries = cast("dict[str, object]", value)
        return {key: _normalise(item, project) for key, item in entries.items()}
    if isinstance(value, float):
        return round(value, 1)
    return value


def _record(case: Case, root: Path) -> tuple[str, dict[str, object]]:
    name, document = _run(case, root)
    _check(case, name, document)
    return name, document


def _run(case: Case, root: Path) -> tuple[str, dict[str, object]]:
    project = _project(root, case)
    addon = project / "addon" if (project / "addon").is_dir() else ADDON
    job = Job(project / "course.blend", project / "exports", addon, ADDON_COMMIT, case.exports)
    try:
        with _path_without_tools(not case.tools):
            run_job(job, executable=tp.BLENDER, tool_dirs=case.tools, timeout=300)
    except BridgeRunError as exc:
        if exc.failure is None:
            raise
        document = json.loads((job.out_dir / "error.json").read_text(encoding="utf-8"))
        return f"error-{case.name}", document
    except BlenderError as exc:
        document = {"exit_code": exc.exit_code, "message": exc.user_message}
        return f"blender-error-{case.name}", {**document, "details": exc.details or ""}
    document = json.loads((job.out_dir / "export_manifest.json").read_text(encoding="utf-8"))
    return f"manifest-{case.name}", {**document, "images": []}


def wrong_blender() -> str | None:
    """Why this run would write another Blender's output under ``blender/<RECORDED>/``."""
    if tp.BLENDER_TOOL == REQUIRED_BLENDER.name:
        return None
    return (
        f"CTSTUDIO_BLENDER_TOOL chooses '{tp.BLENDER_TOOL}', but the recordings are for the "
        f"required Blender {RECORDED} ('{REQUIRED_BLENDER.name}'): unset it and run again."
    )


def main() -> int:
    wrong = wrong_blender()
    if wrong is not None:
        print(wrong, file=sys.stderr)
        return 1
    if not (FIXTURES / "fixture_broken_unflagged.blend").is_file():
        print("Run scripts/fixtures/make_fixtures.py first.", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as scratch:
        recorded = [(case, _record(case, Path(scratch))) for case in CASES]
        for case, (name, document) in recorded:
            version = str(document.get("blender_version") or RECORDED)
            if not version.startswith(RECORDED):
                print(f"{name}: recorded with Blender {version}, not {RECORDED}", file=sys.stderr)
                return 1
            target = OUT / f"{name}.json"
            text = json.dumps(_normalise(document, Path(scratch) / case.name), indent=1)
            target.write_text(text + "\n", encoding="utf-8", newline="\n")
            print(f"wrote {target.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
