"""Each track part's status, fast enough to show live (P3-T04, ARCHITECTURE §4 and §8).

``evaluate(project, tools)`` gives every part in dashboard order a ``ComponentStatus``:
a ``State`` plus short plain reasons. Parts CT Studio makes are compared with what
``.ctstudio/state.json`` says was made last (``state.py``):

- never made, or an output deleted → Missing
- an output changed or added outside CT Studio → EditedExternally (never silently rebuilt)
- its settings or an input changed since → Stale
- needs making but a tool or the .blend is missing → Error
- otherwise → Ready

A supplied (manual) file is Manual when it exists and has the right type (``formats.magic``),
Missing when not chosen or not found, and Error when it is the wrong type. Objects and track
info are Ready, or Warning when something is worth a look.

Only size+mtime is read for unchanged files; a touched file is hashed once (cached).

``present`` says whether a single-file part's file exists right now (checked here, off the
UI thread), so the dashboard never infers it from a label: an Error part may have no file.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Literal, Protocol, cast

from ctstudio.core.components.registry import COMPONENT_BY_ID, COMPONENTS, ComponentSpec
from ctstudio.core.components.state import (
    GENERATED_DIR,
    ComponentRecord,
    ProjectState,
    input_path,
    load_state,
)
from ctstudio.core.formats.magic import FileKind, identify
from ctstudio.core.pipelines.backends import OPTIONAL, REQUIRED, chosen_backend
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.tools.registry import TOOL_BY_ID

POSTEFFECT_KINDS: Mapping[str, FileKind] = {
    ".bblm": FileKind.BBLM,
    ".bdof": FileKind.BDOF,
    ".blight": FileKind.BLIGHT,
    ".blmap": FileKind.BLMAP,
}  # .bfg (fog) has no magic, so any .bfg is accepted
_NOT_FOUND = "which was not found (see the Tools page)"
# What the course model build leaves out without an optional tool (see the Tools page).
_OPTIONAL_EFFECTS: Mapping[str, str] = {
    "abmatt": "material settings (see-through, sides) are not applied",
}

type OutputChange = Literal["changed", "added", "missing"]


class State(StrEnum):
    MISSING = "missing"
    STALE = "stale"
    READY = "ready"
    WARNING = "warning"
    ERROR = "error"
    MANUAL = "manual"
    EDITED_EXTERNALLY = "edited_externally"


# Plain words shared by ``ctstudio status`` and the dashboard.
STATE_LABELS: Mapping[State, str] = {
    State.MISSING: "missing",
    State.STALE: "out of date",
    State.READY: "ready",
    State.WARNING: "warning",
    State.ERROR: "problem",
    State.MANUAL: "your own file",
    State.EDITED_EXTERNALLY: "edited outside CT Studio",
}


@dataclass(frozen=True)
class ComponentStatus:
    state: State
    reasons: tuple[str, ...] = ()
    present: bool = False  # a single-file part's file exists (never set for folders)


class ProjectLike(Protocol):
    @property
    def root(self) -> Path: ...

    @property
    def manifest(self) -> Manifest: ...


def evaluate(
    project: ProjectLike, tools: Collection[str], state: ProjectState | None = None
) -> dict[str, ComponentStatus]:
    """Every part's status. ``tools``: ids of the tools found; ``state``: read if not given."""
    known = load_state(project.root) if state is None else state
    return {spec.id: _one(spec, project, tools, known) for spec in COMPONENTS}


def settings_key(manifest: Manifest, component: str) -> str:
    """A digest of the settings a made part depends on (not which manual file is chosen)."""
    spec = COMPONENT_BY_ID[component]
    if not spec.outputs:
        raise KeyError(component)
    table = manifest_io.as_data(getattr(manifest.components, component))
    table.pop("file", None)
    used: dict[str, object] = {"component": table}
    if component == "skybox" and table["mode"] == "auto":  # made by the course model's tool
        used["backend"] = manifest.components.course_model.backend
    if "blender" in spec.tools_for(str(table["mode"])):
        used["blend"] = manifest.project.blend
        blender = manifest_io.as_data(manifest.blender)
        # whether the mapping was reviewed does not change what is exported (P6-T02c1), nor
        # whether saving the .blend exports it (P6-T05b)
        cast("dict[str, object]", blender["collections"]).pop("reviewed", None)
        blender.pop("export_on_save", None)
        used["blender"] = blender
    text = json.dumps(used, sort_keys=True, default=str)
    return hashlib.blake2b(text.encode("utf-8"), digest_size=32).hexdigest()


def _one(
    spec: ComponentSpec, project: ProjectLike, tools: Collection[str], state: ProjectState
) -> ComponentStatus:
    status = _judge(spec, project, tools, state)
    file = single_file(spec, project)
    if file is None:
        return status
    table = getattr(project.manifest.components, spec.id)
    if table.mode != "manual" and spec.id not in state.components:
        return status  # a leftover CT Studio never recorded making is not its output
    return replace(status, present=file.is_file())


def single_file(spec: ComponentSpec, project: ProjectLike) -> Path | None:
    """The one file a single-file part is: its chosen manual file or its first output."""
    if spec.kind is None or spec.manifest_table in (None, "project"):
        return None
    table = getattr(project.manifest.components, spec.manifest_table)
    if table.mode == "manual":
        return input_path(project.root, table.file) if table.file else None
    return project.root / GENERATED_DIR / spec.outputs[0]


def _judge(
    spec: ComponentSpec, project: ProjectLike, tools: Collection[str], state: ProjectState
) -> ComponentStatus:
    if spec.id == "objects":
        return _objects(project.manifest, tools, _own_object_files(project.root))
    if spec.id == "track_info":
        return _track_info(project.manifest)
    table = getattr(project.manifest.components, spec.id)
    if table.mode == "manual":
        return _manual(spec, project.root, table.file)
    status = _compare(spec, project, state.components.get(spec.id))
    if status.state not in (State.MISSING, State.STALE):
        return status
    blockers = _blockers(spec, project, table.mode, tools)
    left = _tools(spec, project.manifest, table.mode, tools)[1]  # made without: not blocking
    if blockers:
        return ComponentStatus(State.ERROR, (*status.reasons, *blockers, *left))
    return replace(status, reasons=(*status.reasons, *left))


def _compare(
    spec: ComponentSpec, project: ProjectLike, made: ComponentRecord | None
) -> ComponentStatus:
    name = spec.outputs[0]
    if made is None:
        return ComponentStatus(State.MISSING, (f"{name} has not been made yet",))
    changes = output_changes(spec, project.root / GENERATED_DIR, made)
    edited = tuple(
        f"{rel} was {'added' if change == 'added' else 'changed'} outside CT Studio"
        for rel, change in changes.items()
        if change != "missing"
    )
    gone = tuple(
        f"{rel} is gone; it will be made again"
        for rel, change in changes.items()
        if change == "missing"
    )
    stale = _stale(spec, project, made)
    if edited:
        return ComponentStatus(State.EDITED_EXTERNALLY, (*edited, *stale))
    if gone:
        return ComponentStatus(State.MISSING, gone)
    return ComponentStatus(State.STALE, stale) if stale else ComponentStatus(State.READY)


def output_changes(
    spec: ComponentSpec, stage: Path, made: ComponentRecord
) -> dict[str, OutputChange]:
    """Each output that differs from what was made, by its path inside the stage folder:
    changed or gone (in the record's order), then files added to an output folder (sorted)."""
    changes: dict[str, OutputChange] = {}
    for rel, file in made.outputs.items():
        change = file.compare(stage / rel)
        if change != "same":
            changes[rel] = change
    for folder in (out for out in spec.outputs if out.endswith("/")):
        for path in sorted((stage / folder).rglob("*")):
            rel = path.relative_to(stage).as_posix()
            if path.is_file() and rel not in made.outputs:
                changes[rel] = "added"
    return changes


def _stale(spec: ComponentSpec, project: ProjectLike, made: ComponentRecord) -> tuple[str, ...]:
    name = spec.outputs[0]
    reasons: list[str] = []
    if made.settings != settings_key(project.manifest, spec.id):
        reasons.append(f"settings changed since {name} was made")
    for key, file in made.inputs.items():
        change = file.compare(input_path(project.root, key))
        if change == "changed":
            reasons.append(f"{Path(key).name} changed since {name} was made")
        elif change == "missing":
            reasons.append(f"{Path(key).name}, used to make {name}, is gone")
    return tuple(reasons)


def _blockers(
    spec: ComponentSpec, project: ProjectLike, mode: str, tools: Collection[str]
) -> tuple[str, ...]:
    """Why the part cannot be made right now."""
    needed, _left = _tools(spec, project.manifest, mode, tools)
    missing = [f"needs {TOOL_BY_ID[t].name}, {_NOT_FOUND}" for t in needed if t not in tools]
    if "blender" in needed:
        blend = project.manifest.project.blend
        if blend is None:
            missing.append("no .blend file chosen for this project")
        elif not input_path(project.root, blend).is_file():
            missing.append(f"{blend} was not found")
    if spec.id == "skybox" and mode == "auto" and not project.manifest.blender.collections.skybox:
        missing.append("no Blender collection is chosen for it")  # the build stops (P7-T09)
    return tuple(missing)


def _tools(
    spec: ComponentSpec, manifest: Manifest, mode: str, tools: Collection[str]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The tools the part needs, and plain notes on what it is made without. A course model
    or skybox in auto mode needs Blender and the tools of the backend the build would choose
    (``backends.chosen_backend``); its optional tools are only noted (P7-T05b2, P7-T09)."""
    if spec.id not in ("course_model", "skybox") or mode != "auto":
        return spec.tools_for(mode), ()
    backend = chosen_backend(manifest.components.course_model.backend, tools.__contains__)
    left = tuple(
        f"without {TOOL_BY_ID[tool].name}, {_OPTIONAL_EFFECTS[tool]}"
        for tool in OPTIONAL[backend]
        if tool not in tools
    )
    return ("blender", *REQUIRED[backend]), left


def _manual(spec: ComponentSpec, root: Path, file: str | None) -> ComponentStatus:
    if file is None:
        return ComponentStatus(State.MISSING, ("no file chosen",))
    path = input_path(root, file)
    if not path.exists():
        return ComponentStatus(State.MISSING, (f"{file} was not found",))
    problem = type_problem(spec, path, file)
    if problem:
        return ComponentStatus(State.ERROR, (problem,))
    return ComponentStatus(State.MANUAL, (f"using {file}",))


def type_problem(spec: ComponentSpec, path: Path, shown: str) -> str | None:
    """Why the file or folder at ``path`` cannot be this part, or None (shared with the build)."""
    if spec.kind is None:
        return _folder_problem(path, shown)
    return _file_problem(path, shown, spec.kind)


def _wrong(shown: str, expected: str, found: str) -> str:
    return f"{shown} is the wrong type: expected {expected}, found {found}"


def _file_problem(path: Path, shown: str, kind: FileKind) -> str | None:
    if path.is_dir():
        return _wrong(shown, kind.label, "a folder")
    found = identify(path)
    if found is kind:
        return None
    return _wrong(shown, kind.label, found.label if found else "an unrecognised file")


def _folder_problem(path: Path, shown: str) -> str | None:
    """Post-effects: a folder whose files with a known magic must be what their name says."""
    if not path.is_dir():
        return _wrong(shown, "a folder", "a file")
    files = sorted(p for p in path.iterdir() if p.is_file())
    if not files:
        return f"{shown} is empty"
    for child in files:
        want = POSTEFFECT_KINDS.get(child.suffix.lower())
        if want is not None:
            problem = _file_problem(child, f"{shown.rstrip('/')}/{child.name}", want)
            if problem:
                return problem
    return None


def _objects(manifest: Manifest, tools: Collection[str], own: int) -> ComponentStatus:
    """Honest about what is known before a build: the build names each object still lacking."""
    yours = f"{own} file{'s' if own != 1 else ''} of your own in files/objects/"
    if not manifest.build.auto_add:
        if own:
            return ComponentStatus(State.READY, (f"{yours}; auto-add is off",))
        reason = "auto-add is off: put the files of the objects the course places in files/objects/"
        return ComponentStatus(State.WARNING, (reason,))
    if "wszst" not in tools:
        reason = f"needs {TOOL_BY_ID['wszst'].name} to add objects automatically, {_NOT_FOUND}"
        return ComponentStatus(State.WARNING, (reason,))
    library = "added from your auto-add library, if one is set up"
    if own:
        return ComponentStatus(State.READY, (f"{yours}; any others are {library}",))
    return ComponentStatus(
        State.READY, (f"{library}, or put them in files/objects/; the build names any missing",)
    )


def _own_object_files(root: Path) -> int:
    folder = root / "files" / "objects"
    if not folder.is_dir():
        return 0
    files = (p.relative_to(folder) for p in folder.rglob("*") if p.is_file())
    return sum(1 for f in files if _object_file(f.as_posix()))


def _object_file(name: str) -> bool:
    """Not a dot-name, and not a part's own file (the build refuses those)."""
    lower = name.lower()
    parts = {out.lower() for spec in COMPONENTS for out in spec.outputs}
    hidden = any(s.startswith(".") for s in name.split("/"))
    return not hidden and lower not in parts and not lower.startswith("posteffect/")


def _track_info(manifest: Manifest) -> ComponentStatus:
    if not manifest.project.author.strip():
        return ComponentStatus(State.WARNING, ("no author set",))
    return ComponentStatus(State.READY, (f"replaces {manifest.project.slot}",))
