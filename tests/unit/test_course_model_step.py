"""P7-T05b1: the course model's build step in auto mode (``build.course_model_step``), with a
fake backend; the real tools build it in ``tests/integration`` (P7-T05b3)."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest
from blender_export_fake import changed, project
from PIL import Image
from test_build_project import all_manual
from test_course_model_pipeline import ARCHIVE, DAE, FakeBackend

from ctstudio.core.bridge.files import MANIFEST_NAME
from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.build import project_build
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.course_model_step import (
    auto_parts,
    built_backend,
    course_model_step,
    made_by_abmatt,
)
from ctstudio.core.build.graph import BuildGraph, from_manifest
from ctstudio.core.build.node import BuildContext, Node, NodeResult, StepFailed
from ctstudio.core.errors import BuildGraphError, Cancelled
from ctstudio.core.pipelines.backends import backend_tools, chosen_backend, make_backend
from ctstudio.core.pipelines.brres_backend import BackendId, BrresBackend
from ctstudio.core.project.manifest import Manifest, MaterialOverride, TextureOverride
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def found(*tools: str) -> Callable[[str], bool]:
    return lambda tool: tool in tools


@pytest.mark.parametrize(
    ("named", "there", "backend", "tools"),
    [
        (
            "default",
            ("rszst", "abmatt", "wimgt", "wszst"),
            "rszst",
            ("rszst", "wimgt", "wszst", "abmatt"),
        ),
        ("default", ("rszst", "wszst"), "rszst", ("rszst", "wimgt", "wszst")),  # plan names wimgt
        ("default", ("abmatt", "wimgt", "wszst"), "abmatt", ("abmatt", "wimgt", "wszst")),
        ("default", (), "abmatt", ("abmatt", "wimgt", "wszst")),  # the plan names ABMatt missing
        ("abmatt", ("rszst", "abmatt", "wimgt"), "abmatt", ("abmatt", "wimgt", "wszst")),
        ("rszst", (), "rszst", ("rszst", "wimgt", "wszst")),  # named, not found: the plan stops
    ],
)
def test_the_backend_and_its_tools(
    named: str, there: tuple[str, ...], backend: str, tools: tuple[str, ...]
) -> None:
    has = found(*there)
    chosen = chosen_backend(named, has)  # type: ignore[arg-type]
    assert (chosen, backend_tools(chosen, has)) == (backend, tools)  # type: ignore[arg-type]


def exported(root: Path, pictures: Sequence[str] = ("road.png",)) -> Manifest:
    """A project whose course model is in auto mode, with a finished export."""
    manifest = project(root)
    export(root, pictures)
    return manifest


def export(root: Path, pictures: Sequence[str]) -> None:
    """What the Blender export writes: the model, its pictures and the export record."""
    out = root / ".ctstudio" / "exports"
    out.mkdir(parents=True, exist_ok=True)
    (out / "course.dae").write_bytes(DAE.encode())
    for name in pictures:
        Image.new("RGB", (64, 64), (90, 90, 90)).save(out / name)
    result = ExportResult("dae", "course.dae", 3, 12, 0.5, textures=tuple(pictures))
    write_manifest(out / MANIFEST_NAME, ExportManifest("5.2.2", "1", "abc", (result,), 1.0))


def step(root: Path, manifest: Manifest, backend: BackendId = "rszst", **made: object) -> Node:
    fake = FakeBackend(archive=ARCHIVE, **made)  # type: ignore[arg-type]
    calls: list[str] = []

    def backends(
        chosen: BackendId, tools: Mapping[str, ToolLocation], cancel: CancelToken
    ) -> BrresBackend:
        calls.append(chosen)
        return fake

    return course_model_step(root, manifest, backend, ("rszst",), backends=backends)


def context(root: Path, manifest: Manifest) -> BuildContext:
    return BuildContext(root, manifest, "test", {}, lambda _line: None)


def test_the_graph_exports_then_builds_the_course_model(tmp_path: Path) -> None:
    manifest = changed(all_manual(tmp_path), course_model={"mode": "auto", "file": None})
    made = outcome(
        lambda: from_manifest(tmp_path, manifest, auto_parts(tmp_path, manifest, found("rszst")))
    )
    assert isinstance(made, BuildGraph), made
    graph = made
    ids = [node.id for node in graph.nodes]
    assert ids[:2] == ["blender_export", "stage:course_model"]
    assert graph.needs("stage:course_model") == ("blender_export",)
    course = graph.nodes[1]
    assert course.component == "course_model"
    assert course.outputs == (tmp_path / ".ctstudio" / "stage" / "course_model.brres",)
    assert course.tools == ("rszst", "wimgt", "wszst")  # the plan then names both missing


def test_the_step_builds_and_reports_its_notes(tmp_path: Path) -> None:
    manifest = exported(tmp_path, ("road.png", "fence.jpg"))
    node = step(tmp_path, manifest)
    result = node.run(context(tmp_path, manifest))
    target = tmp_path / ".ctstudio" / "stage" / "course_model.brres"
    assert target.read_bytes() == ARCHIVE
    kept = tmp_path / ".ctstudio" / "built" / "course_model.brres"
    assert kept.is_file() and kept.read_bytes() == ARCHIVE, "a copy for capture to compare with"
    assert [(i.severity, i.code, i.component) for i in result.issues] == [
        ("warning", "PICTURE_CONVERTED", "course_model")
    ]
    assert [p.name for p in (tmp_path / ".ctstudio").iterdir() if p.name.startswith(".")] == []


def test_the_work_folder_goes_on_failure_and_cancel(tmp_path: Path) -> None:
    manifest = exported(tmp_path)

    def cancelled() -> None:
        raise Cancelled("Import")

    with pytest.raises(Cancelled):
        step(tmp_path, manifest, fail=cancelled).run(context(tmp_path, manifest))
    assert sorted(p.name for p in (tmp_path / ".ctstudio").iterdir()) == ["exports"]


def test_no_export_fails_the_step_plainly(tmp_path: Path) -> None:
    manifest = project(tmp_path)
    (tmp_path / ".ctstudio").mkdir()
    failed = outcome(lambda: step(tmp_path, manifest).run(context(tmp_path, manifest)))
    assert isinstance(failed, StepFailed), failed
    assert failed.issue.code == "COURSE_MODEL_NO_EXPORT"
    assert failed.issue.message == (
        "The course model was not exported from Blender, so it cannot be built."
    )


def key(root: Path, node: Node) -> str:
    return BuildCache.load(root).check(node, {"rszst": "5.11.5"}).key


def test_the_key_follows_overrides_backend_and_pictures_only(tmp_path: Path) -> None:
    manifest = exported(tmp_path)
    first = key(tmp_path, step(tmp_path, manifest))
    table = manifest.components.course_model
    keys = {
        "texture": dataclasses.replace(table, textures={"road.png": TextureOverride(format="IA8")}),
        "material": dataclasses.replace(table, materials={"Road": MaterialOverride(cull="none")}),
    }
    for edited in keys.values():
        other = dataclasses.replace(
            manifest, components=dataclasses.replace(manifest.components, course_model=edited)
        )
        assert key(tmp_path, step(tmp_path, other)) != first
    assert key(tmp_path, step(tmp_path, manifest, "abmatt")) != first
    renamed = changed(manifest, kcl={"unbean": "upper"})
    assert key(tmp_path, step(tmp_path, renamed)) == first  # other settings: same key
    scaled = changed(manifest, course_model={"extra_import_args": ("--no-tristrip",)})
    assert key(tmp_path, step(tmp_path, scaled)) != first, "import arguments count (P7-T06b2)"
    commands = tmp_path / "overrides" / "course_model.abmatt"
    commands.parent.mkdir()
    commands.write_text("set material xlu:true for Road\n", encoding="utf-8")
    with_commands = key(tmp_path, step(tmp_path, manifest))
    assert with_commands != first, "the default command file counts once it is there"
    commands.write_text("set material xlu:false for Road\n", encoding="utf-8")
    assert key(tmp_path, step(tmp_path, manifest)) != with_commands, "and so does its text"
    named = changed(manifest, course_model={"post_import_commands": "edit.txt"})
    assert key(tmp_path, step(tmp_path, named)) != with_commands, "a named file is another"
    commands.unlink()
    picture = tmp_path / ".ctstudio" / "exports" / "road.png"
    Image.new("RGB", (64, 64), (1, 2, 3)).save(picture)
    repainted = key(tmp_path, step(tmp_path, manifest))
    assert repainted != first
    captured = tmp_path / "overrides" / "captured" / "course_model"
    captured.mkdir(parents=True)
    (captured / "Road.rspreset").write_bytes(b"preset")
    assert key(tmp_path, step(tmp_path, manifest)) != repainted  # captured edits count too


def test_only_the_course_model_plans_its_export_and_its_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = exported(tmp_path)
    there = {"blender", "wkclt", "abmatt", "wimgt", "wszst"}  # no RiiStudio CLI: ABMatt
    looked: list[str] = []

    def where(tool: str, _configured: Mapping[str, Path]) -> ToolLocation | None:
        looked.append(tool)
        place = ToolLocation(tmp_path / f"{tool}.exe", None, "setting", "direct")
        return place if tool in there else None

    def versions(tools: Mapping[str, ToolLocation]) -> dict[str, str | None]:
        return dict.fromkeys(tools, "1")

    monkeypatch.setattr(project_build, "_discover", where)
    monkeypatch.setattr(project_build, "_versions", versions)
    plan = project_build.plan_build(tmp_path, manifest, "test", only="course_model")
    assert [n.id for n in plan.graph.nodes] == ["blender_export", "stage:course_model"]
    assert plan.graph.nodes[1].tools == ("abmatt", "wimgt", "wszst")
    assert plan.graph.nodes[1].params["backend"] == "abmatt"
    assert sorted(looked) == sorted(set(looked))  # each tool looked for once


def test_each_backend_is_made_for_its_route(tmp_path: Path) -> None:
    tools = {
        tool: ToolLocation(tmp_path / f"{tool}.exe", None, "setting", "direct")
        for tool in ("rszst", "abmatt", "wimgt")
    }
    assert make_backend("rszst", tools, CancelToken()).id == "rszst"
    assert make_backend("abmatt", tools, CancelToken()).id == "abmatt"


def test_a_picture_the_export_no_longer_has_is_left_out(tmp_path: Path) -> None:
    manifest = exported(tmp_path, ("road.png", "gone.png"))
    (tmp_path / ".ctstudio" / "exports" / "gone.png").unlink()
    ran = outcome(lambda: step(tmp_path, manifest).run(context(tmp_path, manifest)))
    assert isinstance(ran, NodeResult), ran
    assert (tmp_path / ".ctstudio" / "stage" / "course_model.brres").read_bytes() == ARCHIVE


def test_a_tool_only_wine_can_start_is_not_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = exported(tmp_path)

    def where(tool: str, _configured: Mapping[str, Path]) -> ToolLocation | None:
        launcher = "wine" if tool == "rszst" else "direct"
        return ToolLocation(tmp_path / f"{tool}.exe", None, "setting", launcher)

    def versions(tools: Mapping[str, ToolLocation]) -> dict[str, str | None]:
        return dict.fromkeys(tools, "1")

    monkeypatch.setattr(project_build, "_discover", where)
    monkeypatch.setattr(project_build, "_versions", versions)
    plan = outcome(
        lambda: project_build.plan_build(tmp_path, manifest, "test", only="course_model")
    )
    assert isinstance(plan, project_build.BuildPlan), plan
    assert plan.graph.nodes[1].params["backend"] == "abmatt"  # rszst only through Wine


def test_only_the_course_model_is_made_in_auto_mode_here(tmp_path: Path) -> None:
    manifest = changed(all_manual(tmp_path), kcl={"mode": "auto", "file": None})
    made = outcome(
        lambda: from_manifest(tmp_path, manifest, auto_parts(tmp_path, manifest, found("rszst")))
    )
    assert isinstance(made, BuildGraphError), made
    assert str(made).startswith("CT Studio cannot make the Collision in auto mode yet.")


def test_the_build_after_the_first_export_skips_the_step(tmp_path: Path) -> None:
    """Review 1: the pictures an export writes are known only after it ran (late inputs), so
    planning before the first export must not make the next build run the step again."""
    manifest = project(tmp_path)
    versions = {"rszst": "5.11.5"}
    first = step(tmp_path, manifest)  # planned before any export
    export(tmp_path, ("road.png",))  # the export runs in the same build
    cache = BuildCache.load(tmp_path)
    lookup = cache.check(first, versions)
    first.run(context(tmp_path, manifest))
    cache.store(first, lookup)
    assert sorted(lookup.inputs) == [".ctstudio/exports/course.dae", ".ctstudio/exports/road.png"]
    assert cache.check(step(tmp_path, manifest), versions).fresh  # the next build


def test_unknown_override_keys_do_not_count(tmp_path: Path) -> None:
    """Review 1: a TOML date kept in an override's unknown keys is not JSON."""
    manifest = exported(tmp_path)
    plain = key(tmp_path, step(tmp_path, manifest))
    when = datetime(1979, 5, 27, 7, 32, tzinfo=UTC)
    extra = {"when": when, "table": {"day": when}}
    dated = changed(
        manifest,
        course_model={
            "textures": {"road.png": TextureOverride(extra=extra)},
            "materials": {"Road": MaterialOverride(extra=extra)},
        },
    )
    unset = changed(
        manifest,
        course_model={
            "textures": {"road.png": TextureOverride()},
            "materials": {"Road": MaterialOverride()},
        },
    )
    keyed = outcome(lambda: key(tmp_path, step(tmp_path, dated)))
    assert keyed == key(tmp_path, step(tmp_path, unset)), keyed
    assert plain != ""


def test_a_work_folder_left_by_a_killed_build_is_removed(tmp_path: Path) -> None:
    manifest = exported(tmp_path)
    left = tmp_path / ".ctstudio" / ".course_model-old"
    (left / "export").mkdir(parents=True)
    step(tmp_path, manifest).run(context(tmp_path, manifest))
    assert not left.exists()


def test_cancel_after_the_pictures_were_looked_at(tmp_path: Path) -> None:
    manifest = exported(tmp_path)
    cancel = CancelToken()
    cancel.cancel()
    ctx = BuildContext(tmp_path, manifest, "test", {}, lambda _line: None, cancel)
    node = step(tmp_path, manifest)
    stopped = outcome(lambda: node.run(ctx))
    assert isinstance(stopped, Cancelled), stopped
    assert not (tmp_path / ".ctstudio" / "stage").exists()


def test_late_inputs_come_after_the_others_once_each(tmp_path: Path) -> None:
    model, picture = tmp_path / "course.dae", tmp_path / "road.png"

    def late() -> tuple[Path, ...]:
        return (picture, model, picture)

    def run(_ctx: BuildContext) -> NodeResult:
        return NodeResult()

    node = Node(
        "x", (model,), (tmp_path / "out.brres",), {}, (), frozenset(), 1, run, late_inputs=late
    )
    assert node.read_inputs() == (model, picture)


@pytest.mark.parametrize("backend", ["rszst", "abmatt"])
def test_the_kept_copy_says_which_tool_made_it(tmp_path: Path, backend: BackendId) -> None:
    """P7-GATE review: "default" uses ABMatt when RiiStudio CLI cannot run directly, and
    ABMatt cannot reapply captured edits, so capture must know what made the kept copy."""
    manifest = exported(tmp_path)
    assert built_backend(tmp_path) is None and not made_by_abmatt(tmp_path, manifest)
    # 2: the record is new, so projects built before it rebuild once and get one
    assert step(tmp_path, manifest, backend).impl_version == 2
    step(tmp_path, manifest, backend).run(context(tmp_path, manifest))
    assert built_backend(tmp_path) == backend
    assert made_by_abmatt(tmp_path, manifest) is (backend == "abmatt")
    step(tmp_path, manifest, "rszst").run(context(tmp_path, manifest))
    assert built_backend(tmp_path) == "rszst", "the next build's tool replaces it"


@pytest.mark.parametrize("text", [b"wine", b"\xff\xfe", b""])
def test_a_damaged_tool_record_is_not_known(tmp_path: Path, text: bytes) -> None:
    marker = tmp_path / ".ctstudio" / "built" / "course_model.backend"
    marker.parent.mkdir(parents=True)
    marker.write_bytes(text)
    assert built_backend(tmp_path) is None
