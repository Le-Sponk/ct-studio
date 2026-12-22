"""Build a whole project: the steps, the tools they use, then the run (P4-T07a).

Shared by ``ctstudio build`` and the Build page. ``plan_build`` turns the manifest into the
build's steps (a stage step per part in manual mode, then assemble and validate) and finds
every tool those steps use the way doctor does: a path set in CT Studio wins and is never
silently replaced, then PATH, the usual folders and a checkout's ``.tools/``. A missing or
unusable tool stops the build before anything runs, naming it. ``only`` keeps one part's
steps (the other parts need not be buildable) and does not pack the track; ``only`` set to
``blender_export`` plans just the Blender export (P6-T05a "Export now": until the parts that
read the export are built from it, P7/P8, it is the one way to run it).
``build_project`` runs a plan; ``force`` forgets what was built before, for the steps in the
plan only, and ``jobs`` (the user's machine setting, P5-T08c) caps the steps run at once.
"""

from __future__ import annotations

import difflib
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from ctstudio.core.build.assemble import assemble_step
from ctstudio.core.build.blender_export import STEP_ID as EXPORT_STEP
from ctstudio.core.build.blender_export import blender_export_step
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.course_model_step import auto_parts
from ctstudio.core.build.events import BuildEvent, BuildSummary
from ctstudio.core.build.graph import BuildGraph, MakePart, from_manifest
from ctstudio.core.build.hook_trust import HookTrust
from ctstudio.core.build.hooks import HookScript, check_allowed, hook_scripts, hook_step
from ctstudio.core.build.node import Node, Profile
from ctstudio.core.build.object_files import object_files_step
from ctstudio.core.build.runner import BuildRequest, run_build
from ctstudio.core.build.validate import validate_step
from ctstudio.core.components.registry import COMPONENT_BY_ID, COMPONENTS, ComponentSpec
from ctstudio.core.components.state import GENERATED_DIR
from ctstudio.core.errors import BuildGraphError, ProjectError, ToolNotFound
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.project.project import Project
from ctstudio.core.tools.discovery import ToolLocation, default_dev_root, discover
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.registry import TOOL_BY_ID
from ctstudio.core.tools.versions import probe_versions
from ctstudio.core.tools.wszst_extra import HINT, problems

_TOOL_HINT = (
    "Install {product}, or set its path on the Tools page; `ctstudio doctor` shows what is missing."
)
_EXTRA_WRONG = "Nothing was built: the project's extra wszst arguments cannot be used. "
_PRODUCT = {"wszst": "Wiimms SZS Tools", "wkmpt": "Wiimms SZS Tools"}


@dataclass(frozen=True)
class BuildPlan:
    graph: BuildGraph
    request: BuildRequest


def check_buildable(project: Project) -> None:
    """ProjectError when ``project`` is open read-only: someone else may be building it."""
    if project.read_only:
        raise ProjectError(
            "This project is in use by CT Studio or another build, so it was not built.",
            hint=f"{project.read_only_reason}. Wait for that build to finish or close "
            "the project there, then build again.",
        )


def plan_build(
    root: Path,
    manifest: Manifest,
    profile: Profile,
    *,
    only: str | None = None,
    configured: Mapping[str, Path] | None = None,
    library: Path | None = None,
    trust: HookTrust | None = None,
) -> BuildPlan:
    """The steps and tools of one build; BuildGraphError / ToolNotFound when it cannot run.

    A course model in auto mode is built by the backend chosen here (``course_model_step``)."""
    known: dict[str, ToolLocation | None] = {}

    def lookup(tool: str) -> ToolLocation | None:  # each tool is looked for once per plan
        if tool not in known:
            known[tool] = _discover(tool, configured or {})
        return known[tool]

    def found(tool: str) -> bool:
        where = lookup(tool)
        return where is not None and where.launcher == "direct"  # Wine: builds cannot use it

    parts = auto_parts(root, manifest, found)
    if only is None and (wrong := problems(manifest.build.extra_wszst_args)):
        raise BuildGraphError(_EXTRA_WRONG + "; ".join(wrong) + ".", hint=HINT)
    finish = _finish(
        root, manifest, profile, library, () if only else _hooks(root, manifest, trust)
    )
    if only is None:
        graph = from_manifest(root, manifest, parts, finish)
    elif only == EXPORT_STEP:
        graph = _export_graph(root, manifest)
    else:  # just that part: the others need not be buildable (an auto course model, say)
        part = _part(only)
        graph = from_manifest(root, manifest, _just(part, parts))
        graph = graph.subgraph([f"stage:{part}"])
    needed = list(dict.fromkeys(tool for node in graph.nodes for tool in node.tools))
    tools = _tools(needed, lookup)
    return BuildPlan(graph, BuildRequest(manifest, profile, tools, _versions(tools)))


def _hooks(root: Path, manifest: Manifest, trust: HookTrust | None) -> tuple[HookScript, ...]:
    """The project's hook scripts, when the user allowed them all (P7-T06c1)."""
    scripts = hook_scripts(root, manifest)
    if scripts:
        check_allowed(root, scripts, trust if trust is not None else HookTrust.load())
    return scripts


def _finish(
    root: Path,
    manifest: Manifest,
    profile: Profile,
    library: Path | None,
    scripts: tuple[HookScript, ...],
) -> tuple[Node, ...]:
    """Object files, the post_stage hook, packing, the check and the post_build hook."""
    kinds = {script.kind: script for script in scripts}
    run_id = uuid.uuid4().hex
    pre: tuple[Node, ...] = ()
    if (first := kinds.get("post_stage")) is not None:
        pre = (hook_step(root, first, profile, (root / GENERATED_DIR,), run_id),)
    waits: tuple[Path, ...] = pre[0].outputs if pre else ()
    assemble = assemble_step(root, manifest, profile, library, waits)
    validate = validate_step(root, manifest, profile)
    post: tuple[Node, ...] = ()
    if (last := kinds.get("post_build")) is not None:
        made = (*assemble.outputs, *validate.outputs)
        post = (hook_step(root, last, profile, made, run_id, assemble.outputs[0]),)
    return (object_files_step(root), *pre, assemble, validate, *post)


def build_project(
    plan: BuildPlan,
    on_event: Callable[[BuildEvent], None],
    *,
    cancel: CancelToken,
    force: bool = False,
    jobs: int | None = None,
    keep_logs: int | None = None,
) -> BuildSummary:
    """Run ``plan``; ``jobs`` None lets the runner choose how many steps run at once, and
    ``keep_logs`` None keeps the default number of build logs."""
    cache = BuildCache.load(plan.graph.root)
    if force:
        for node in plan.graph.nodes:
            cache.invalidate(node.id)
    return run_build(
        plan.graph, cache, plan.request, on_event, cancel=cancel, jobs=jobs, keep_logs=keep_logs
    )


def _export_graph(root: Path, manifest: Manifest) -> BuildGraph:
    """Just the Blender export; BuildGraphError when no part is made in Blender."""
    step = blender_export_step(root, manifest)
    if step is None:
        raise BuildGraphError(
            "No part of this track is made in Blender, so there is nothing to export.",
            hint="Set the course model or the collision to auto mode (Change mode… on its "
            "card), then export again.",
        )
    return BuildGraph(root, [step])


def _just(part: str, make: MakePart) -> MakePart:
    """``make`` for ``part``, and no steps for every other part."""

    def just(spec: ComponentSpec, mode: str) -> Iterable[Node] | None:
        return make(spec, mode) if spec.id == part else []

    return just


def _part(only: str) -> str:
    """The part id ``only`` names when that part has a stage step, else BuildGraphError."""
    built = [spec.id for spec in COMPONENTS if spec.outputs]
    if only in built:
        return only
    if only in COMPONENT_BY_ID:
        message = f"{COMPONENT_BY_ID[only].name} is not built on its own."
    else:
        message = f"There is no part called {only!r}."
        close = difflib.get_close_matches(only, built, n=3)
        if close:
            message += f" Did you mean {' or '.join(close)}?"
    raise BuildGraphError(message, hint=f"Choose one of: {', '.join(built)}.")


def _discover(tool: str, configured: Mapping[str, Path]) -> ToolLocation | None:
    """Where ``tool`` is, the way doctor finds it; None when it is nowhere."""
    return discover(
        TOOL_BY_ID[tool],
        configured=configured.get(tool),
        include_dev=True,
        dev_root=default_dev_root(),
    )


def _tools(
    needed: list[str], lookup: Callable[[str], ToolLocation | None]
) -> dict[str, ToolLocation]:
    found: dict[str, ToolLocation] = {}
    for tool in needed:
        spec = TOOL_BY_ID[tool]
        where = lookup(tool)
        hint = _TOOL_HINT.format(product=_PRODUCT.get(tool, spec.name))
        if where is None:
            raise ToolNotFound(spec.name, hint=hint)
        if where.launcher != "direct":
            problem = "was found, but only runs through Wine, which builds cannot use yet"
            raise ToolNotFound(spec.name, hint=hint, problem=problem)
        found[tool] = where
    return found


def _versions(tools: Mapping[str, ToolLocation]) -> dict[str, str | None]:
    """Each tool's version for the cache key (a cached probe is reused); None when unknown."""
    items = [(TOOL_BY_ID[tool], where) for tool, where in tools.items()]
    results = probe_versions(items) if items else []
    return {result.tool_id: result.location.version for result in results}
