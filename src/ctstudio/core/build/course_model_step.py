"""The course model's build step in auto mode (P7-T05b1): ``stage:course_model``.

``auto_parts`` gives, for a course model in auto mode, the Blender export and this step;
a skybox in auto mode (P7-T09) is the same step for its own collection, named ``vrcorn``
with its own overrides (``[components.skybox]``) and the course model's backend; every
other part is made as ``manual`` says (``stage.manual_parts``). The backend is chosen
when the build is planned: the project file's ``backend`` when it names one, else RiiStudio
CLI when it is found, else ABMatt with wimgt (ADR-004). The step's tools are that backend's
own with wimgt and wszst for texture formats (a missing one stops the plan, naming it),
and ABMatt on the RiiStudio route when it was found: without it the run builds the model
without material settings and says so (``course_model``; ``pipelines.backends``).

The step reads the export's model, the captured BrawlCrate edits
(``overrides/captured/<part>/``), the project's ABMatt command file (P7-T06b1: the file
``post_import_commands`` names, else ``overrides/course_model.abmatt`` when there is one; a
named file that is missing or unreadable stops the step) and, once the export before it
ran, the pictures that export wrote (``export_files``, as ``Node.late_inputs``: known only
then). Its params are the course model's texture and material overrides without their
unknown keys, the backend and the model name, so the cache skips it until one of those or
an input changes (or a tool's version). The run
analyses the pictures, builds in a work folder inside ``.ctstudio/`` (one left by a killed
run is removed first; this one afterwards), and reports the run's notes as warnings. It
keeps a copy of the model in ``.ctstudio/built/`` (``BUILT_DIR``): Keep & capture compares
an outside edit with it (``components.capture``, P7-T07a). Beside it, ``<part>.backend`` says
which model tool made it: with backend "default" that is ABMatt whenever RiiStudio CLI cannot
run directly, and ABMatt cannot reapply captured edits (``made_by_abmatt``, P7-GATE review).
"""

from __future__ import annotations

import dataclasses
import shutil
import tempfile
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from ctstudio.core.build.blender_export import blender_export_step, export_file, export_files
from ctstudio.core.build.graph import MakePart
from ctstudio.core.build.node import BuildContext, Node, NodeResult, StepFailed
from ctstudio.core.build.stage import manual_parts
from ctstudio.core.components.registry import COMPONENT_BY_ID, ComponentSpec
from ctstudio.core.components.state import GENERATED_DIR
from ctstudio.core.errors import BuildGraphError, Cancelled
from ctstudio.core.fsutil import atomic_write_bytes
from ctstudio.core.pipelines.backends import Found, backend_tools, chosen_backend, make_backend
from ctstudio.core.pipelines.brres_backend import BackendId, BrresBackend, CommandFile
from ctstudio.core.pipelines.course_model import (
    MODEL,
    CourseModelInput,
    ModelNote,
    make_course_model,
)
from ctstudio.core.project.manifest import (
    CourseModel,
    Manifest,
    MaterialOverride,
    Skybox,
    TextureOverride,
)
from ctstudio.core.textures.analyze import TextureAnalyzer
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.import_args import HINT, TOOL_NAMES, problems
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.validation.issues import Issue

PART = "course_model"
SKYBOX = "skybox"
MODELS = {PART: MODEL, SKYBOX: "vrcorn"}  # the parts this step makes, and their model names
CAPTURED_DIR = "overrides/captured"
BUILT_DIR = ".ctstudio/built"  # a copy of each model the step made, for capture (P7-T07a)
COMMANDS = "overrides/course_model.abmatt"
IMPL_VERSION = 2  # 2: the kept copy's tool is recorded (P7-GATE review)
_IMPORT_WRONG = (
    "Nothing was built: the project's extra import arguments cannot be used with {}, the "
    "model tool this build uses. "
)
_CHOSEN = (
    ' CT Studio chose that tool because backend is "default"; set [components.course_model] '
    'backend to "rszst" or "abmatt" to match these arguments.'
)
_NO_SKY = "The skybox is set to come from Blender, but no collection is chosen for it."
_NO_SKY_HINT = (
    "Choose its collection in Project → Blender collections…, or set [components.skybox] "
    'mode to "template" or "manual" in ctstudio.toml.'
)
type MakeBackend = Callable[[BackendId, Mapping[str, ToolLocation], CancelToken], BrresBackend]


def auto_parts(root: Path, manifest: Manifest, found: Found) -> MakePart:
    """``stage.manual_parts`` plus the course model in auto mode."""
    manual = manual_parts(root, manifest)

    def make(spec: ComponentSpec, mode: str) -> Iterable[Node] | None:
        if spec.id not in MODELS or mode != "auto":
            return manual(spec, mode)
        if spec.id == SKYBOX and not manifest.blender.collections.skybox:
            raise BuildGraphError(_NO_SKY, hint=_NO_SKY_HINT)  # else nothing is exported
        export = blender_export_step(root, manifest)
        backend = chosen_backend(manifest.components.course_model.backend, found)
        if spec.id == PART and (
            wrong := problems(backend, manifest.components.course_model.extra_import_args)
        ):
            message = _IMPORT_WRONG.format(TOOL_NAMES[backend]) + "; ".join(wrong) + "."
            if manifest.components.course_model.backend == "default":
                message += _CHOSEN
            raise BuildGraphError(message, hint=HINT)
        tools = backend_tools(backend, found)
        step = course_model_step(
            root, manifest, backend, tools, part=spec.id, model=MODELS[spec.id]
        )
        return [step] if export is None else [export, step]  # auto: always exported

    return make


def course_model_step(
    root: Path,
    manifest: Manifest,
    backend: BackendId,
    tools: Iterable[str],
    *,
    part: str = PART,
    model: str = MODEL,
    backends: MakeBackend = make_backend,
) -> Node:
    """``stage:<part>``: ``part``'s model (named ``model``) built from its export."""
    spec = COMPONENT_BY_ID[part]
    target = root / GENERATED_DIR / spec.outputs[0]
    captured = root / CAPTURED_DIR / part

    def run(ctx: BuildContext) -> NodeResult:
        given = _given(root, part, manifest, captured)
        if ctx.cancel.cancelled:  # the pictures took a while to look at
            raise Cancelled(f"Building the {spec.name.lower()}")
        for old in (root / ".ctstudio").glob(f".{part}-*"):  # left by a killed build
            shutil.rmtree(old, ignore_errors=True)
        work = Path(tempfile.mkdtemp(dir=root / ".ctstudio", prefix=f".{part}-"))
        try:
            made = backends(backend, ctx.tools, ctx.cancel)
            result = make_course_model(made, given, work, target, model=model)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        built = root / BUILT_DIR / spec.outputs[0]
        built.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(built, target.read_bytes())  # what an outside edit is compared with
        atomic_write_bytes(built.with_name(f"{part}.backend"), backend.encode())
        return NodeResult(tuple(_issue(spec, note) for note in result.notes))

    def pictures() -> tuple[Path, ...]:
        return export_files(root, part)[1:]

    inputs = (export_file(root, part), captured)
    if part == PART:  # the command file is the course model's (P7-T06b1)
        inputs = (*inputs, command_file(root, manifest))
    return Node(
        f"stage:{part}",
        inputs,
        (target,),
        _params(manifest, part, backend, model),
        tuple(tools),
        frozenset(),
        IMPL_VERSION,
        run,
        component=part,
        late_inputs=pictures,
    )


def built_backend(root: Path, part: str = PART) -> BackendId | None:
    """The model tool that made the copy in ``BUILT_DIR``; None before one was recorded."""
    try:
        text = (root / BUILT_DIR / f"{part}.backend").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    return "abmatt" if text == "abmatt" else "rszst" if text == "rszst" else None


def made_by_abmatt(root: Path, manifest: Manifest) -> bool:
    """The project names ABMatt, or its last build used it: captured edits cannot go back."""
    return manifest.components.course_model.backend == "abmatt" or built_backend(root) == "abmatt"


def _params(manifest: Manifest, part: str, backend: BackendId, model: str) -> dict[str, object]:
    """The step's settings for its cache key: the part's overrides without their unknown
    keys, the backend, the model name and the course model's extra import arguments."""
    table = overrides(manifest, part)
    params: dict[str, object] = {
        "backend": backend,
        "model": model,
        "textures": {name: _known(entry) for name, entry in table.textures.items()},
        "materials": {name: _known(entry) for name, entry in table.materials.items()},
    }
    extra = manifest.components.course_model.extra_import_args
    if part == PART and extra:  # absent when none: older keys still match
        params["import_args"] = list(extra)
    return params


def overrides(manifest: Manifest, part: str) -> CourseModel | Skybox:
    """The project-file table holding ``part``'s texture and material overrides."""
    return manifest.components.skybox if part == SKYBOX else manifest.components.course_model


def command_file(root: Path, manifest: Manifest) -> Path:
    """The ABMatt command file the build runs when it is there (P7-T06b1)."""
    return root / (manifest.components.course_model.post_import_commands or COMMANDS)


def _commands(root: Path, manifest: Manifest) -> CommandFile | None:
    """The command file's text; None when the default one is not there."""
    path = command_file(root, manifest)
    shown = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
    named = bool(manifest.components.course_model.post_import_commands)
    if not named and not path.is_file():
        return None
    try:
        return CommandFile(path.read_text(encoding="utf-8"), shown)
    except (OSError, UnicodeDecodeError) as exc:
        problem = (
            "is not there"
            if not path.exists()
            else "is a folder, not a file"
            if path.is_dir()
            else f"cannot be read ({_why(exc)})"
        )
        raise StepFailed(
            Issue(
                "error",
                PART,
                "COURSE_MODEL_COMMANDS_UNUSABLE",
                f"The ABMatt command file {shown} {problem}, so the course model was not built.",
                "Fix the file, or the post_import_commands path in ctstudio.toml, then "
                "build again.",
                "stage",
                path,
            )
        ) from exc


def _why(exc: OSError | UnicodeDecodeError) -> str:
    return "it is not UTF-8 text" if isinstance(exc, UnicodeDecodeError) else str(exc.strerror)


def _known(entry: TextureOverride | MaterialOverride) -> dict[str, object]:
    """An override's settings, without the unknown keys kept only to save them back (a TOML
    date there is not JSON, and the build does not read them)."""
    return {f.name: getattr(entry, f.name) for f in dataclasses.fields(entry) if f.name != "extra"}


def _given(root: Path, part: str, manifest: Manifest, captured: Path) -> CourseModelInput:
    """The run's inputs, from the last export; ``StepFailed`` when there is no model."""
    dae = export_file(root, part)
    if not dae.is_file():
        spec = COMPONENT_BY_ID[part]
        raise StepFailed(
            Issue(
                "error",
                part,
                "COURSE_MODEL_NO_EXPORT",
                f"The {spec.name.lower()} was not exported from Blender, so it cannot be built.",
                "Build again; if the export fails, its message says why.",
                "stage",
                dae,
                spec.wiki,
            )
        )
    pictures = tuple(p for p in export_files(root, part)[1:] if p.is_file())
    found = TextureAnalyzer().analyze_all(pictures)
    analyses = {picture.name: outcome for picture, outcome in zip(pictures, found, strict=True)}
    table = overrides(manifest, part)
    commands = _commands(root, manifest) if part == PART else None
    extra = manifest.components.course_model.extra_import_args if part == PART else ()
    return CourseModelInput(
        dae, pictures, analyses, table.textures, table.materials, captured, commands, extra
    )


def _issue(spec: ComponentSpec, note: ModelNote) -> Issue:
    return Issue("warning", spec.id, note.code.upper(), note.text, None, "stage", None, spec.wiki)
