"""P7-T09: the skybox made in auto mode from its Blender collection.

It is the course model's step for another part: the export's ``vrcorn_model.dae`` becomes
``vrcorn_model.brres`` with a model named ``vrcorn``, built by the course model's backend,
with the skybox's own texture and material overrides (``[components.skybox]``).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import cast

import pytest
from blender_export_fake import changed, project
from PIL import Image
from test_build_project import all_manual
from test_course_model_pipeline import ARCHIVE, DAE, FakeBackend

from ctstudio.core.bridge.files import MANIFEST_NAME
from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.course_model_step import auto_parts, course_model_step
from ctstudio.core.build.graph import BuildGraph, from_manifest
from ctstudio.core.build.node import BuildContext, Node, StepFailed
from ctstudio.core.components.status import settings_key
from ctstudio.core.errors import BuildGraphError, Cancelled
from ctstudio.core.pipelines.brres_backend import BackendId, BrresBackend, ImportOptions
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import Manifest, MaterialOverride, TextureOverride
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken

STAGE = Path(".ctstudio") / "stage"


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def has(*tools: str) -> Callable[[str], bool]:
    return lambda tool: tool in tools


def sky_only(root: Path) -> Manifest:
    """Every part manual except the skybox, made from Blender."""
    manifest = all_manual(root)
    (root / "course.blend").write_bytes(b"BLENDER-v1")
    blend = dataclasses.replace(manifest.project, blend="course.blend")
    return changed(
        dataclasses.replace(manifest, project=blend), skybox={"mode": "auto", "file": None}
    )


def graph(root: Path, manifest: Manifest, *tools: str) -> BuildGraph | Exception:
    return outcome(lambda: from_manifest(root, manifest, auto_parts(root, manifest, has(*tools))))


def test_the_skybox_is_exported_then_built_as_vrcorn(tmp_path: Path) -> None:
    made = graph(tmp_path, sky_only(tmp_path), "rszst")
    assert isinstance(made, BuildGraph), made
    ids = [node.id for node in made.nodes]
    assert ids.index("blender_export") < ids.index("stage:skybox")
    assert "stage:course_model" in ids, "the course model is the user's file"
    assert made.needs("stage:skybox") == ("blender_export",)
    sky = made.nodes[ids.index("stage:skybox")]
    assert sky.component == "skybox"
    assert sky.outputs == (tmp_path / STAGE / "vrcorn_model.brres",)
    assert sky.params["model"] == "vrcorn"
    assert sky.params["backend"] == "rszst" and sky.tools == ("rszst", "wimgt", "wszst")
    [export] = made.nodes[ids.index("blender_export")].params["exports"]  # type: ignore[misc]
    assert export["file"] == "vrcorn_model.dae" and export["collection"] == "Skybox"


def test_with_the_course_model_both_share_one_export_and_backend(tmp_path: Path) -> None:
    manifest = changed(
        sky_only(tmp_path), course_model={"mode": "auto", "file": None, "backend": "abmatt"}
    )
    made = graph(tmp_path, manifest, "rszst", "abmatt")
    assert isinstance(made, BuildGraph), made
    ids = [node.id for node in made.nodes]
    assert ids.count("blender_export") == 1
    assert made.needs("stage:course_model") == made.needs("stage:skybox") == ("blender_export",)
    sky = next(node for node in made.nodes if node.id == "stage:skybox")
    assert sky.params["backend"] == "abmatt", "the course model's backend"
    assert "import_args" not in sky.params


def test_import_arguments_are_the_course_model_s_alone(tmp_path: Path) -> None:
    wrong = changed(sky_only(tmp_path), course_model={"extra_import_args": ("--bogus",)})
    made = graph(tmp_path, wrong, "rszst")
    assert isinstance(made, BuildGraph), "a manual course model's arguments are not checked"
    sky = next(node for node in made.nodes if node.id == "stage:skybox")
    assert "import_args" not in sky.params


def test_no_collection_for_the_skybox_stops_the_plan(tmp_path: Path) -> None:
    manifest = changed(sky_only(tmp_path), collections={"skybox": ""})
    made = graph(tmp_path, manifest, "rszst")
    assert isinstance(made, BuildGraphError), made
    assert made.user_message == (
        "The skybox is set to come from Blender, but no collection is chosen for it."
    )
    assert made.hint is not None
    assert "Project → Blender collections…" in made.hint and '"template"' in made.hint


def export(root: Path, pictures: Sequence[str] = ("sky.png",)) -> None:
    """What the Blender export writes for the skybox: its model, pictures and record."""
    out = root / ".ctstudio" / "exports"
    out.mkdir(parents=True, exist_ok=True)
    (out / "vrcorn_model.dae").write_bytes(DAE.encode())
    for name in pictures:
        Image.new("RGB", (64, 64), (90, 120, 200)).save(out / name)
    done = ExportResult("dae", "vrcorn_model.dae", 3, 12, 0.5, textures=tuple(pictures))
    write_manifest(out / MANIFEST_NAME, ExportManifest("5.2.2", "1", "abc", (done,), 1.0))


def step(root: Path, manifest: Manifest, fake: FakeBackend | None = None) -> Node:
    used = fake or FakeBackend(archive=ARCHIVE)

    def backends(
        _chosen: BackendId, _tools: Mapping[str, ToolLocation], _cancel: CancelToken
    ) -> BrresBackend:
        return used

    return course_model_step(
        root, manifest, "rszst", ("rszst",), part="skybox", model="vrcorn", backends=backends
    )


def context(root: Path, manifest: Manifest) -> BuildContext:
    return BuildContext(root, manifest, "test", {}, lambda _line: None)


def test_the_step_builds_vrcorn_with_the_skybox_s_overrides(tmp_path: Path) -> None:
    manifest = changed(
        sky_only(tmp_path),
        skybox={"textures": {"sky.png": TextureOverride(format="RGB5A3", mipmaps=0)}},
        course_model={
            "textures": {"sky.png": TextureOverride(format="I4")},
            "extra_import_args": ("--no-tristrip",),
        },
    )
    export(tmp_path)
    commands = tmp_path / "overrides" / "course_model.abmatt"  # the course model's own
    commands.parent.mkdir()
    commands.write_text("set material xlu:true for sky\n", encoding="utf-8")
    fake = FakeBackend(archive=ARCHIVE)
    result = step(tmp_path, manifest, fake).run(context(tmp_path, manifest))
    assert (tmp_path / STAGE / "vrcorn_model.brres").read_bytes() == ARCHIVE
    built = tmp_path / ".ctstudio" / "built" / "vrcorn_model.brres"
    assert built.read_bytes() == ARCHIVE
    assert not (tmp_path / STAGE / "course_model.brres").exists()
    imports = [c[1] for c in fake.calls if c[0] == "import"]
    assert len(imports) == 1
    src, name, options = cast("tuple[Path, str, ImportOptions]", imports[0])
    assert name == "vrcorn" and src.name == "vrcorn_model.dae"
    assert options.extra_args == (), "extra import arguments are the course model's"
    textures = step(tmp_path, manifest).params["textures"]
    assert textures == {"sky.png": {"format": "RGB5A3", "mipmaps": 0}}, "the skybox's own"
    assert {issue.component for issue in result.issues} <= {"skybox"}
    assert not any(c[0] == "commands" for c in fake.calls)


def test_no_export_names_the_skybox(tmp_path: Path) -> None:
    manifest = sky_only(tmp_path)
    (tmp_path / ".ctstudio").mkdir(exist_ok=True)
    failed = outcome(lambda: step(tmp_path, manifest).run(context(tmp_path, manifest)))
    assert isinstance(failed, StepFailed), failed
    assert (failed.issue.component, failed.issue.code) == ("skybox", "COURSE_MODEL_NO_EXPORT")
    assert (
        failed.issue.message == "The skybox was not exported from Blender, so it cannot be built."
    )


def test_cancel_names_the_skybox(tmp_path: Path) -> None:
    manifest = sky_only(tmp_path)
    export(tmp_path)
    token = CancelToken()
    token.cancel()
    ran = BuildContext(tmp_path, manifest, "test", {}, lambda _line: None, token)
    failed = outcome(lambda: step(tmp_path, manifest).run(ran))
    assert isinstance(failed, Cancelled) and "the skybox" in str(failed), failed


def key(root: Path, node: Node) -> str:
    return BuildCache.load(root).check(node, {"rszst": "5.11.5"}).key


def test_the_key_follows_the_skybox_s_own_overrides_only(tmp_path: Path) -> None:
    manifest = sky_only(tmp_path)
    export(tmp_path)
    first = key(tmp_path, step(tmp_path, manifest))
    sky = {"sky.png": TextureOverride(format="CMPR")}
    assert key(tmp_path, step(tmp_path, changed(manifest, skybox={"textures": sky}))) != first
    material = {"sky": MaterialOverride(cull="none")}
    assert key(tmp_path, step(tmp_path, changed(manifest, skybox={"materials": material}))) != (
        first
    )
    course = changed(manifest, course_model={"textures": sky, "materials": material})
    assert key(tmp_path, step(tmp_path, course)) == first, "the course model's are its own"
    commands = tmp_path / "overrides" / "course_model.abmatt"
    commands.parent.mkdir()
    commands.write_text("set material xlu:true for sky\n", encoding="utf-8")
    assert key(tmp_path, step(tmp_path, manifest)) == first, "the course model's command file"
    captured = tmp_path / "overrides" / "captured" / "skybox"
    captured.mkdir(parents=True)
    (captured / "sky.rspreset").write_bytes(b"preset")
    assert key(tmp_path, step(tmp_path, manifest)) != first, "its own captured edits count"


def test_the_skybox_overrides_are_saved_and_read_back(tmp_path: Path) -> None:
    manifest = changed(
        project(tmp_path),
        skybox={
            "textures": {"sky.png": TextureOverride(format="RGB5A3", mipmaps=2)},
            "materials": {"sky": MaterialOverride(cull="front", transparency="opaque")},
        },
    )
    file = tmp_path / manifest_io.FILE_NAME
    manifest_io.save(manifest, file)
    text = file.read_text(encoding="utf-8")
    assert '[components.skybox.textures."sky.png"]' in text
    assert "[components.skybox.materials.sky]" in text
    assert manifest_io.load(file).components.skybox == manifest.components.skybox
    plain = project(tmp_path / "plain")
    manifest_io.save(plain, tmp_path / "plain.toml")
    assert "skybox.textures" not in (tmp_path / "plain.toml").read_text(encoding="utf-8")


def test_a_skybox_from_blender_is_stale_when_the_backend_changes(tmp_path: Path) -> None:
    manifest = project(tmp_path)
    first = settings_key(manifest, "skybox")
    assert settings_key(changed(manifest, course_model={"backend": "abmatt"}), "skybox") != first
    manual = changed(manifest, skybox={"mode": "manual", "file": "files/vrcorn_model.brres"})
    named = changed(manual, course_model={"backend": "abmatt"})
    assert settings_key(manual, "skybox") == settings_key(named, "skybox"), "a file of yours"


@pytest.mark.parametrize("mode", ["template", "manual"])
def test_other_skybox_modes_are_not_built_by_the_step(tmp_path: Path, mode: str) -> None:
    manifest = changed(
        sky_only(tmp_path), skybox={"mode": mode, "file": "files/vrcorn_model.brres"}
    )
    made = graph(tmp_path, manifest, "rszst")
    nodes = made.nodes if isinstance(made, BuildGraph) else ()
    assert not any(node.params.get("model") == "vrcorn" for node in nodes)
