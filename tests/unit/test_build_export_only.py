"""P6-T05a: "Export now" plans just the Blender export, and the last export is read back.

``plan_build(..., only="blender_export")`` is the one way to run the export until the parts
that read it are built from it (P7/P8); ``last_export(root)`` is what the dashboard's source
card shows. Everything here is synthetic; the export manifest is written by the bridge's own
writer.
"""

from __future__ import annotations

import dataclasses
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from build_runner_helpers import make_root

from ctstudio.core.bridge.files import MANIFEST_NAME, BridgeFileError
from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.build import project_build
from ctstudio.core.build.blender_export import EXPORTS_DIR, STEP_ID, LastExport, last_export
from ctstudio.core.build.project_build import plan_build
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.core.tools.discovery import ToolLocation

MANIFEST = ExportManifest(
    "5.2.2 LTS",
    "1.12.0",
    "ffa905f",
    (ExportResult("kcl", "course.kcl", 5, 292, 0.5),),
    3.25,
)


def _manifest(**modes: str) -> Manifest:
    base = Manifest(project=ProjectInfo(name="Pistë", blend="course.blend"))
    parts = {
        part: dataclasses.replace(getattr(base.components, part), mode=mode)
        for part, mode in modes.items()
    }
    return dataclasses.replace(base, components=dataclasses.replace(base.components, **parts))


@pytest.fixture
def needed(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """The tools each plan asked for; none is looked for on this computer."""
    asked: list[list[str]] = []

    def tools(wanted: list[str], _configured: object) -> dict[str, ToolLocation]:
        asked.append(wanted)
        return {}

    monkeypatch.setattr(project_build, "_tools", tools)
    return asked


def test_the_export_alone_is_planned_with_the_tools_it_starts(
    tmp_path: Path, needed: list[list[str]]
) -> None:
    root = make_root(tmp_path)
    plan = plan_build(root, _manifest(), "test", only=STEP_ID)
    assert [node.id for node in plan.graph.nodes] == [STEP_ID]
    assert needed == [["blender", "wkclt"]]  # the default parts: course model and collision
    assert plan.request.profile == "test"


def test_parts_the_full_build_cannot_make_yet_do_not_stop_the_export(
    tmp_path: Path, needed: list[list[str]]
) -> None:
    root = make_root(tmp_path)  # every default part is auto: a full build refuses them
    with pytest.raises(BuildGraphError):
        plan_build(root, _manifest(), "test")
    assert plan_build(root, _manifest(), "release", only=STEP_ID).request.profile == "release"


def test_without_a_part_made_in_blender_there_is_nothing_to_export(
    tmp_path: Path, needed: list[list[str]]
) -> None:
    root = make_root(tmp_path)
    manifest = _manifest(course_model="manual", kcl="manual", skybox="manual")
    with pytest.raises(BuildGraphError) as caught:
        plan_build(root, manifest, "test", only=STEP_ID)
    assert caught.value.user_message == (
        "No part of this track is made in Blender, so there is nothing to export."
    )
    assert caught.value.hint == (
        "Set the course model or the collision to auto mode (Change mode… on its card), "
        "then export again."
    )
    assert needed == []


def test_a_project_never_exported_has_no_last_export(tmp_path: Path) -> None:
    assert last_export(make_root(tmp_path)) is None


def test_the_last_export_is_what_its_manifest_says_and_when_it_was_written(
    tmp_path: Path,
) -> None:
    root = make_root(tmp_path)
    path = root / EXPORTS_DIR / MANIFEST_NAME
    path.parent.mkdir(parents=True)
    write_manifest(path, MANIFEST)
    when = datetime(2026, 12, 7, 3, 4, 5, tzinfo=UTC)
    os.utime(path, (when.timestamp(), when.timestamp()))
    assert last_export(root) == LastExport(when, MANIFEST)


def test_a_damaged_last_export_says_why(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    path = root / EXPORTS_DIR / MANIFEST_NAME
    path.parent.mkdir(parents=True)
    path.write_text("{", encoding="utf-8")
    with pytest.raises(BridgeFileError) as caught:
        last_export(root)
    assert caught.value.path == path
