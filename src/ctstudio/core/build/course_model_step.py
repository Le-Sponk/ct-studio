"""The course model's build step in auto mode (P7-T05b1): ``stage:course_model``.

``auto_parts`` gives, for a course model in auto mode, the Blender export and this step;
every other part is made as ``manual`` says (``stage.manual_parts``). The backend is chosen
when the build is planned: the project file's ``backend`` when it names one, else RiiStudio
CLI when it is found, else ABMatt with wimgt (ADR-004). The step's tools are that backend's
own (a missing one stops the plan, naming it) and its optional ones that were found: on the
RiiStudio route ABMatt and wimgt change materials and wimgt with wszst change texture
formats; without them the run builds what it can and says what it left (``course_model``).

The step reads the export's model and the captured BrawlCrate edits
(``overrides/captured/<part>/``) and, once the export before it ran, the pictures that export
wrote (``export_files``, as ``Node.late_inputs``: known only then). Its params are the course
model's texture and material overrides without their unknown keys, the backend and the model
name, so the cache skips it until one of those changes (or a tool's version). The run
analyses the pictures, builds in a work folder inside ``.ctstudio/`` (one left by a killed
run is removed first; this one afterwards), and reports the run's notes as warnings.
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
from ctstudio.core.errors import Cancelled
from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.brres_backend import BackendId, BrresBackend
from ctstudio.core.pipelines.course_model import (
    MODEL,
    CourseModelInput,
    ModelNote,
    make_course_model,
)
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.project.manifest import Backend, Manifest, MaterialOverride, TextureOverride
from ctstudio.core.textures.analyze import TextureAnalyzer
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.validation.issues import Issue

PART = "course_model"
CAPTURED_DIR = "overrides/captured"
IMPL_VERSION = 1
REQUIRED: Mapping[BackendId, tuple[str, ...]] = {"rszst": ("rszst",), "abmatt": ("abmatt", "wimgt")}
OPTIONAL: Mapping[BackendId, tuple[str, ...]] = {
    "rszst": ("abmatt", "wimgt", "wszst"),
    "abmatt": ("wszst",),
}

type Found = Callable[[str], bool]  # whether the plan can use a tool (by id)
type MakeBackend = Callable[[BackendId, Mapping[str, ToolLocation], CancelToken], BrresBackend]


def chosen_backend(named: Backend, found: Found) -> BackendId:
    """The project file's backend when it names one, else rszst when found, else ABMatt."""
    if named != "default":
        return named
    return "rszst" if found("rszst") else "abmatt"


def backend_tools(backend: BackendId, found: Found) -> tuple[str, ...]:
    """``backend``'s own tools, then its optional ones that were found."""
    return (*REQUIRED[backend], *(tool for tool in OPTIONAL[backend] if found(tool)))


def make_backend(
    backend: BackendId, tools: Mapping[str, ToolLocation], cancel: CancelToken
) -> BrresBackend:
    return RszstBackend(tools, cancel) if backend == "rszst" else AbmattBackend(tools, cancel)


def auto_parts(root: Path, manifest: Manifest, found: Found) -> MakePart:
    """``stage.manual_parts`` plus the course model in auto mode."""
    manual = manual_parts(root, manifest)

    def make(spec: ComponentSpec, mode: str) -> Iterable[Node] | None:
        if spec.id != PART or mode != "auto":
            return manual(spec, mode)
        export = blender_export_step(root, manifest)
        backend = chosen_backend(manifest.components.course_model.backend, found)
        step = course_model_step(root, manifest, backend, backend_tools(backend, found))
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
    table = manifest.components.course_model

    def run(ctx: BuildContext) -> NodeResult:
        given = _given(root, part, manifest, captured)
        if ctx.cancel.cancelled:  # the pictures took a while to look at
            raise Cancelled("Building the course model")
        for old in (root / ".ctstudio").glob(f".{part}-*"):  # left by a killed build
            shutil.rmtree(old, ignore_errors=True)
        work = Path(tempfile.mkdtemp(dir=root / ".ctstudio", prefix=f".{part}-"))
        try:
            made = backends(backend, ctx.tools, ctx.cancel)
            result = make_course_model(made, given, work, target, model=model)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return NodeResult(tuple(_issue(spec, note) for note in result.notes))

    params = {
        "backend": backend,
        "model": model,
        "textures": {name: _known(entry) for name, entry in table.textures.items()},
        "materials": {name: _known(entry) for name, entry in table.materials.items()},
    }

    def pictures() -> tuple[Path, ...]:
        return export_files(root, part)[1:]

    inputs = (export_file(root, part), captured)
    return Node(
        f"stage:{part}",
        inputs,
        (target,),
        params,
        tuple(tools),
        frozenset(),
        IMPL_VERSION,
        run,
        component=part,
        late_inputs=pictures,
    )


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
    table = manifest.components.course_model
    return CourseModelInput(dae, pictures, analyses, table.textures, table.materials, captured)


def _issue(spec: ComponentSpec, note: ModelNote) -> Issue:
    return Issue("warning", spec.id, note.code.upper(), note.text, None, "stage", None, spec.wiki)
