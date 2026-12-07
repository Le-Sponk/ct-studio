"""P6-T03: planning the ``blender_export`` step (what it exports, reads and keys on)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from blender_export_fake import VERSIONS, addon, changed, project

from ctstudio.core.bridge.addon import ADDON_COMMIT
from ctstudio.core.bridge.files import BRIDGE_VERSION, BridgeFileError
from ctstudio.core.bridge.job import ExportRequest
from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.build import blender_export
from ctstudio.core.build.blender_export import (
    EXPORT_FILES,
    blender_export_step,
    export_file,
    export_files,
    export_requests,
)
from ctstudio.core.build.cache import BuildCache
from ctstudio.core.build.graph import BuildGraph
from ctstudio.core.build.node import Node
from ctstudio.core.project.manifest import Manifest

COURSE = ExportRequest("dae", "course.dae", "Course")
KCL = ExportRequest("kcl", "course.kcl", "KCL", {"kclExportUnBeanCorner": "LOWER"})
SKYBOX = ExportRequest("dae", "vrcorn_model.dae", "Skybox")


MANUAL = {part: {"mode": "manual"} for part in ("course_model", "kcl", "skybox", "minimap")}


@pytest.mark.parametrize(
    ("collections", "parts", "wanted"),
    [
        ({}, {}, [COURSE, KCL, SKYBOX]),
        ({}, MANUAL, []),
        ({}, {"kcl": {"mode": "manual"}}, [COURSE, SKYBOX]),
        ({}, {"course_model": {"mode": "manual"}, "skybox": {"mode": "template"}}, [KCL]),
        ({}, {"kcl": {"unbean": "both"}}, [COURSE, replace(KCL, options={
            "kclExportUnBeanCorner": "BOTH"}), SKYBOX]),
        ({"course": "Track", "kcl": "Col", "skybox": "Sky"}, {}, [
            replace(COURSE, collection="Track"), replace(KCL, collection="Col"),
            replace(SKYBOX, collection="Sky")]),
        ({"course": "", "kcl": ""}, {}, [
            replace(COURSE, collection=None), replace(KCL, collection=None), SKYBOX]),
        ({"skybox": ""}, {}, [COURSE, KCL]),
        ({"minimap": "Map"}, {"minimap": {"source": "blender"}}, [
            COURSE, KCL, SKYBOX, ExportRequest("minimap", "map_model.brres", "Map")]),
        ({"minimap": "Map"}, {}, [COURSE, KCL, SKYBOX]),
        ({}, {"minimap": {"source": "blender"}}, [COURSE, KCL, SKYBOX]),
        ({"minimap": "Map"}, {"minimap": {"source": "blender", "mode": "manual"}}, [
            COURSE, KCL, SKYBOX]),
    ],
)  # fmt: skip
def test_each_part_made_from_blender_asks_for_its_export(
    tmp_path: Path,
    collections: dict[str, str],
    parts: dict[str, dict[str, object]],
    wanted: list[ExportRequest],
) -> None:
    assert list(export_requests(changed(project(tmp_path), collections, **parts))) == wanted


def test_the_export_files_are_where_downstream_steps_read_them(tmp_path: Path) -> None:
    assert dict(EXPORT_FILES) == {
        "course_model": "course.dae",
        "kcl": "course.kcl",
        "skybox": "vrcorn_model.dae",
        "minimap": "map_model.brres",
    }
    assert export_file(tmp_path, "kcl") == tmp_path / ".ctstudio" / "exports" / "course.kcl"


def step(root: Path, manifest: Manifest) -> Node:
    node = blender_export_step(root, manifest, addon=addon(root.parent))
    assert node is not None
    return node


def test_the_step_is_one_blender_run_into_the_exports_folder(tmp_path: Path) -> None:
    node = step(tmp_path / "p", project(tmp_path / "p"))
    root = tmp_path / "p"
    assert (node.id, node.impl_version, node.component) == ("blender_export", 2, None)
    assert node.inputs == (root / "course.blend",)
    assert node.outputs == (root / ".ctstudio" / "exports",)
    assert node.resources == frozenset({"blender"})
    assert node.tools == ("blender", "wkclt")
    assert dict(node.params) == {
        "exports": [
            {"kind": "dae", "file": "course.dae", "collection": "Course", "options": {}},
            {
                "kind": "kcl",
                "file": "course.kcl",
                "collection": "KCL",
                "options": {"kclExportUnBeanCorner": "LOWER"},
            },
            {"kind": "dae", "file": "vrcorn_model.dae", "collection": "Skybox", "options": {}},
        ],
        "preview": True,
        "addon_commit": ADDON_COMMIT,
        "bridge": BRIDGE_VERSION,
    }


@pytest.mark.parametrize(
    ("parts", "tools", "preview"),
    [
        ({"kcl": {"mode": "manual"}}, ("blender",), True),
        ({"course_model": {"mode": "manual"}}, ("blender", "wkclt"), False),
        ({"minimap": {"source": "blender"}}, ("blender", "wkclt", "abmatt"), True),
    ],
)
def test_the_step_starts_the_tools_its_exports_need(
    tmp_path: Path, parts: dict[str, dict[str, object]], tools: tuple[str, ...], preview: bool
) -> None:
    manifest = changed(project(tmp_path / "p"), {"minimap": "Map"}, **parts)
    node = step(tmp_path / "p", manifest)
    assert node.tools == tools
    assert node.params["preview"] is preview, "the preview is of the course model"


def test_without_a_part_made_from_blender_there_is_no_step(tmp_path: Path) -> None:
    assert blender_export_step(tmp_path, changed(project(tmp_path), **MANUAL)) is None


def test_the_blend_may_be_outside_the_project_or_not_chosen(tmp_path: Path) -> None:
    outside = tmp_path / "elsewhere" / "track.blend"
    assert step(tmp_path / "p", project(tmp_path / "p", str(outside))).inputs == (outside,)
    assert step(tmp_path / "p", project(tmp_path / "p", None)).inputs == ()


def test_two_parts_asking_for_the_export_get_the_same_step(tmp_path: Path) -> None:
    root = tmp_path / "p"
    manifest = project(root)
    first, second = step(root, manifest), step(root, manifest)
    assert first == second
    assert [node.id for node in BuildGraph(root, [first, second]).nodes] == ["blender_export"]


def _previous(root: Path, images: list[str]) -> None:
    exports = root / ".ctstudio" / "exports"
    exports.mkdir(parents=True, exist_ok=True)
    kcl = ExportResult("kcl", "course.kcl", 1, 2, 0.1)
    manifest = ExportManifest("5.2.2", "1.12.0", "x", (kcl,), 1.0, images=tuple(images))
    write_manifest(exports / "export_manifest.json", manifest)


def _inputs(root: Path, manifest: Manifest) -> object:
    """The step's inputs, or the error planning it raised (so a test can compare it)."""
    try:
        return step(root, manifest).inputs
    except (BridgeFileError, ValueError) as exc:
        return repr(exc)


def test_the_images_the_last_export_listed_are_read(tmp_path: Path) -> None:
    root = tmp_path / "p"
    manifest = project(root)
    inside, outside = root / "textures" / "road.png", tmp_path / "shared" / "sky.png"
    exported = root / ".ctstudio" / "exports" / "road.png"  # written by the step itself
    listed = [str(inside), str(outside), str(exported), str(root / "course.blend"), str(inside)]
    _previous(root, listed)
    assert _inputs(root, manifest) == (root / "course.blend", inside, outside)


def test_folders_and_paths_holding_the_exports_are_not_read(tmp_path: Path) -> None:
    """A listed ``//`` (the project) or ``.ctstudio`` would make the step read what it
    writes, which the graph refuses as a step waiting for itself."""
    root = tmp_path / "p"
    manifest = project(root)
    (root / "textures").mkdir()
    road = root / "textures" / "road.png"
    listed = [str(root), str(root / ".ctstudio"), str(root / "textures"), str(road)]
    _previous(root, listed)
    node = step(root, manifest)
    assert node.inputs == (root / "course.blend", road)
    assert [n.id for n in BuildGraph(root, [node]).nodes] == ["blender_export"]


def test_a_path_holding_the_exports_is_not_read_even_when_not_seen_as_a_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``is_dir`` is False for a folder CT Studio may not look into; it still holds exports."""
    root = tmp_path / "p"
    manifest = project(root)
    _previous(root, [str(root), str(root / ".ctstudio")])

    def no_folder(_self: Path) -> bool:
        return False

    monkeypatch.setattr(Path, "is_dir", no_folder)
    assert step(root, manifest).inputs == (root / "course.blend",)


def _exported(root: Path, *results: ExportResult) -> None:
    exports = root / ".ctstudio" / "exports"
    exports.mkdir(parents=True, exist_ok=True)
    manifest = ExportManifest("5.2.2", "1.12.0", "x", results, 1.0)
    write_manifest(exports / "export_manifest.json", manifest)


def test_a_parts_export_files_are_its_file_and_the_textures_it_wrote(tmp_path: Path) -> None:
    exports = tmp_path / ".ctstudio" / "exports"
    textures = ("road.png", "grass.png", "road.png", "course.dae")
    _exported(
        tmp_path,
        ExportResult("kcl", "course.kcl", 1, 2, 0.1),
        ExportResult("dae", "course.dae", 4, 8, 0.1, textures=textures),
        ExportResult("dae", "vrcorn_model.dae", 1, 2, 0.1, textures=("sky.png",)),
    )
    assert export_files(tmp_path, "course_model") == (
        exports / "course.dae",
        exports / "road.png",
        exports / "grass.png",
    )
    assert export_files(tmp_path, "skybox") == (exports / "vrcorn_model.dae", exports / "sky.png")
    assert export_files(tmp_path, "kcl") == (exports / "course.kcl",)
    assert export_files(tmp_path, "minimap") == (exports / "map_model.brres",)


@pytest.mark.parametrize("damage", [None, "not json"])
def test_before_a_readable_export_the_export_files_are_the_main_file(
    tmp_path: Path, damage: str | None
) -> None:
    exports = tmp_path / ".ctstudio" / "exports"
    if damage is not None:
        exports.mkdir(parents=True)
        (exports / "export_manifest.json").write_text(damage, "utf-8")
    assert export_files(tmp_path, "course_model") == (exports / "course.dae",)


@pytest.mark.parametrize("damage", [None, "not json", '{"schema": "other"}'])
def test_without_a_readable_last_manifest_no_images_are_read(
    tmp_path: Path, damage: str | None
) -> None:
    root = tmp_path / "p"
    manifest = project(root)
    if damage is not None:
        (root / ".ctstudio" / "exports").mkdir(parents=True)
        (root / ".ctstudio" / "exports" / "export_manifest.json").write_text(damage, "utf-8")
    assert _inputs(root, manifest) == (root / "course.blend",)


def _key(root: Path, manifest: Manifest, versions: dict[str, str] | None = None) -> str:
    node = step(root, manifest)
    return BuildCache.load(root).check(node, versions or VERSIONS).key


def test_the_key_changes_with_each_input_and_only_then(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "p"
    manifest = project(root)
    image = root / "textures" / "road.png"
    image.parent.mkdir()
    image.write_bytes(b"PNG-1")
    _previous(root, [str(image)])
    base = _key(root, manifest)
    assert _key(root, manifest) == base, "nothing changed"
    keys = {
        "collection": _key(root, changed(manifest, {"kcl": "Collision"})),
        "option": _key(root, changed(manifest, kcl={"unbean": "none"})),
        "blender": _key(root, manifest, {**VERSIONS, "blender": "5.2.3"}),
        "wkclt": _key(root, manifest, {**VERSIONS, "wkclt": "2.43a"}),
    }
    monkeypatch.setattr(blender_export, "ADDON_COMMIT", "0123abc")
    keys["addon"] = _key(root, manifest)
    monkeypatch.undo()
    monkeypatch.setattr(blender_export, "BRIDGE_VERSION", BRIDGE_VERSION + 1)
    keys["bridge"] = _key(root, manifest)
    monkeypatch.undo()
    image.write_bytes(b"PNG-22")
    keys["image"] = _key(root, manifest)
    (root / "course.blend").write_bytes(b"BLENDER-v22")
    keys["blend"] = _key(root, manifest)
    assert all(key != base for key in keys.values()), keys
    assert len(set(keys.values())) == len(keys), keys
