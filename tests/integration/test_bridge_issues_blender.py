"""P6-T04: the ``blender_export`` step's Issues for broken projects, in the chosen Blender
(``tool_paths.BLENDER_SERIES``).

Each case is one export of a project copied from a generated fixture (the broken variants
come from ``scripts/fixtures/make_broken_blends.py``): Wiimm's tools left out of the build's
tools, a minimap mesh without a material, an add-on folder missing a module, and two
different images with one file name (a warning of a finished export). On Linux CI the first
case also checks the Linux wording of a tool Blender could not start. The scene checks
(P6-T04b): a collision mesh without a KCL flag, collision beyond the coordinate limit, and
course model images (missing, generated, packed) and a mesh without a material. A collection
the ``.blend`` does not have (P6-GATE M1).
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from ctstudio.core.bridge.addon import addon_dir
from ctstudio.core.build.blender_export import blender_export_step
from ctstudio.core.build.node import BuildContext, NodeResult, StepFailed
from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.validation.issues import Issue

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tool_paths  # type: ignore[reportMissingImports] - scripts path inserted above

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures" / "generated"
ADDON = addon_dir(REPO)  # the checkout's, also when ctstudio is imported from a mutant's copy
TOOLS = {
    "blender": ToolLocation(tool_paths.BLENDER, tool_paths.BLENDER_SERIES, "dev", "direct"),
    "wkclt": ToolLocation(tool_paths.WKCLT, "2.42a", "dev", "direct"),
    "abmatt": ToolLocation(tool_paths.ABMATT, "1.3.2", "dev", "direct"),
}

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(900),
    pytest.mark.skipif(
        not tool_paths.BLENDER.is_file(),
        reason=f"local Blender {tool_paths.BLENDER_SERIES} not installed",
    ),
    pytest.mark.skipif(not tool_paths.WKCLT.is_file(), reason="Wiimm's tools not installed"),
    pytest.mark.skipif(not tool_paths.ABMATT.is_file(), reason="ABMatt not installed"),
    pytest.mark.skipif(not (ADDON / "__init__.py").is_file(), reason="add-on not checked out"),
    pytest.mark.skipif(
        not (FIXTURES / "fixture_broken_unflagged.blend").is_file(),
        reason="fixtures not generated",
    ),
]


def _manifest(minimap: bool = False) -> Manifest:
    manifest = Manifest(project=ProjectInfo(name="T", blend="course.blend"))
    if not minimap:
        return manifest
    parts = manifest.components
    parts = replace(parts, minimap=replace(parts.minimap, source="blender"))
    names = replace(manifest.blender.collections, minimap="Minimap")
    return replace(manifest, components=parts, blender=replace(manifest.blender, collections=names))


def _export(
    tmp_path: Path,
    blend: str,
    manifest: Manifest,
    tools: dict[str, ToolLocation] = TOOLS,
    addon: Path = ADDON,
) -> NodeResult | Exception:
    root = tmp_path / "projet é"
    root.mkdir()
    shutil.copyfile(FIXTURES / blend, root / "course.blend")
    for folder in ("textures", "clash"):
        shutil.copytree(FIXTURES / folder, root / folder)
    node = blender_export_step(root, manifest, addon=addon)
    assert node is not None
    ctx = BuildContext(root, manifest, "test", tools, lambda _line: None, CancelToken())
    try:
        return node.run(ctx)
    except Exception as exc:  # what the step raised is asserted on, never a crash
        return exc


def _issues(outcome: NodeResult | Exception) -> list[tuple[str, str, str]]:
    assert isinstance(outcome, StepFailed | NodeResult), repr(outcome)
    return [(i.severity, i.code, i.component) for i in outcome.issues]


def _main(outcome: NodeResult | Exception) -> Issue:
    assert isinstance(outcome, StepFailed), repr(outcome)
    return outcome.issue


# Linux names the program it could not start, in the system's language (P6-T04).
LINUX_NOT_STARTED = r"\[Errno 2\][^\n]*: '(?:[^'\n]*/)?wkclt'"


def _holds_wkclt(folder: str) -> bool:
    return any((Path(folder) / name).is_file() for name in ("wkclt", "wkclt.exe"))


def test_wiimms_tools_left_out_of_blenders_path_are_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Blender inherits PATH: a wkclt installed on it would be found anyway.
    folders = os.environ.get("PATH", "").split(os.pathsep)
    monkeypatch.setenv("PATH", os.pathsep.join(f for f in folders if f and not _holds_wkclt(f)))
    tools = {k: v for k, v in TOOLS.items() if k != "wkclt"}
    outcome = _export(tmp_path, "fixture_track_good.blend", _manifest(), tools)
    assert _issues(outcome) == [("error", "BLENDER_TOOL_MISSING", "kcl")]
    assert (
        _main(outcome).message == "Blender could not start wkclt, which the collision export needs."
    )
    # The system's own words reached core (P6-T06: Ubuntu CI proves the Linux form maps).
    assert isinstance(outcome, StepFailed)
    assert re.search(
        LINUX_NOT_STARTED if os.name != "nt" else r"\[WinError 2\]", outcome.details or ""
    )


def test_a_minimap_mesh_without_a_material_is_named(tmp_path: Path) -> None:
    outcome = _export(tmp_path, "fixture_broken_no_material.blend", _manifest(minimap=True))
    assert _issues(outcome) == [("error", "BLENDER_NO_MATERIAL", "minimap")]
    assert _main(outcome).message == (
        "Every mesh of the minimap needs a material, but these have none: map_bare."
    )


def test_an_add_on_missing_a_module_is_reported(tmp_path: Path) -> None:
    broken = tmp_path / "addon"
    shutil.copytree(ADDON, broken, ignore=shutil.ignore_patterns(".git*"))
    (broken / "export_dae.py").unlink()
    outcome = _export(tmp_path, "fixture_track_good.blend", _manifest(), addon=broken)
    assert _issues(outcome) == [("error", "BLENDER_ADDON_FAILED", "blender_export")]
    assert "export_dae" in _main(outcome).message


def test_two_images_with_one_file_name_warn_about_the_course_model(tmp_path: Path) -> None:
    outcome = _export(tmp_path, "fixture_broken_texture_clash.blend", _manifest())
    assert _issues(outcome) == [("warning", "BLENDER_ADDON_WARNING", "course_model")]
    assert isinstance(outcome, NodeResult)
    assert outcome.issues[0].message == (
        "While exporting course.dae, the add-on warned: Renamed to avoid a texture name clash: "
        "road_1.png."
    )


def test_a_mesh_of_the_collision_collection_without_a_flag_warns(tmp_path: Path) -> None:
    outcome = _export(tmp_path, "fixture_broken_unflagged.blend", _manifest())
    assert _issues(outcome) == [("warning", "BLENDER_KCL_UNFLAGGED", "kcl")]
    assert isinstance(outcome, NodeResult)
    assert outcome.issues[0].message.endswith("because its name has no KCL flag: rock.")


def test_collision_beyond_the_coordinate_limit_warns(tmp_path: Path) -> None:
    outcome = _export(tmp_path, "fixture_broken_too_big.blend", _manifest())
    assert _issues(outcome) == [("warning", "BLENDER_TOO_BIG", "kcl")]
    assert isinstance(outcome, NodeResult)
    assert "far_F0000 (153400 on Blender's X axis)" in outcome.issues[0].message


def test_a_turned_ring_inside_the_limit_is_not_reported(tmp_path: Path) -> None:
    outcome = _export(tmp_path, "fixture_broken_rotated_ring.blend", _manifest())
    assert _issues(outcome) == []


def test_only_faces_on_an_empty_material_slot_are_reported(tmp_path: Path) -> None:
    outcome = _export(tmp_path, "fixture_broken_slots.blend", _manifest())
    assert _issues(outcome) == [("warning", "BLENDER_NO_MATERIAL", "course_model")]
    assert isinstance(outcome, NodeResult)
    assert outcome.issues[0].message.endswith("without a texture: course_patch.")


def test_course_model_images_and_materials_are_checked(tmp_path: Path) -> None:
    outcome = _export(tmp_path, "fixture_broken_course_checks.blend", _manifest())
    assert _issues(outcome) == [
        ("warning", "BLENDER_NO_MATERIAL", "course_model"),
        ("warning", "BLENDER_IMAGE_UNSAVED", "course_model"),
        ("warning", "BLENDER_IMAGE_PACKED", "course_model"),
        ("error", "BLENDER_IMAGE_MISSING", "course_model"),
    ]
    assert _main(outcome).message.startswith(
        "The course model uses 1 image Blender cannot find on disk: grass.png."
    )


@pytest.mark.parametrize("reviewed", [False, True])
def test_a_collection_the_blend_lacks_says_where_to_choose_one(
    tmp_path: Path, reviewed: bool
) -> None:
    """P6-GATE M1: the next step is choosing a collection in CT Studio."""
    manifest = _manifest()
    names = replace(manifest.blender.collections, kcl="Nope", reviewed=reviewed)
    manifest = replace(manifest, blender=replace(manifest.blender, collections=names))
    outcome = _export(tmp_path, "fixture_track_good.blend", manifest)
    assert _issues(outcome) == [("error", "BLENDER_COLLECTION_MISSING", "kcl")]
    defaults = (
        " CT Studio used the default collection names because the mapping was never reviewed."
    )
    assert _main(outcome).message == (
        "The collision export needs the collection 'Nope', which the .blend does not have."
        + ("" if reviewed else defaults)
    )
