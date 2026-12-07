"""P6-T02c1: the mapping service inspects a project's ``.blend`` in the chosen Blender
(``tool_paths.BLENDER_SERIES``).

A project whose source is a copy of the fixture track: loading inspects it with the bundled
add-on and suggests the fixture's three collections; saving another choice writes
``[blender.collections]``.
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from ctstudio.core.bridge.addon import ADDON_COMMIT, addon_dir
from ctstudio.core.bridge.mapping_names import Part
from ctstudio.core.project import manifest_io, settings
from ctstudio.core.project.project import Project
from ctstudio.gui.mapping_service import MappingService

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tool_paths  # type: ignore[reportMissingImports] - scripts path inserted above

FIXTURE = Path(__file__).resolve().parents[2] / "tests/fixtures/generated/fixture_track_good.blend"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(600),
    pytest.mark.skipif(
        not tool_paths.BLENDER.is_file(),
        reason=f"local Blender {tool_paths.BLENDER_SERIES} not installed",
    ),
    pytest.mark.skipif(
        not (addon_dir() / "__init__.py").is_file(), reason="add-on not checked out"
    ),
    pytest.mark.skipif(not FIXTURE.is_file(), reason="fixtures not generated"),
]


def test_the_service_inspects_and_saves_a_real_project(tmp_path: Path) -> None:
    user = tmp_path / "settings ü" / settings.FILE_NAME
    settings.save(settings.UserSettings().with_tool("blender", tool_paths.BLENDER), user)
    with Project.create(tmp_path / "Mapping é", "Mapping é") as project:
        shutil.copyfile(FIXTURE, project.root / "course.blend")
        old = project.manifest
        project.save(replace(old, project=replace(old.project, blend="course.blend")))
        service = MappingService(settings_path=user)
        loaded = service.load(project)
        assert loaded.inspection.addon_commit == ADDON_COMMIT
        assert loaded.inspection.blender_version.startswith(tool_paths.BLENDER_SERIES)
        assert (loaded.inspection.scene.meshes, loaded.inspection.scene.flagged) == (10, 5)
        assert dict(loaded.suggestion.collections) == {
            "kcl": "KCL",
            "course": "Course",
            "skybox": "Skybox",
            "minimap": None,
        }
        inspect = project.root / ".ctstudio" / "inspect"
        assert (inspect / "inspection.json").is_file()
        assert (inspect / "blender.log").stat().st_size > 0, "Blender's output was not kept"
        assert loaded.saved is None
        chosen: dict[Part, str | None] = {
            "kcl": "KCL",
            "course": "Course",
            "skybox": None,
            "minimap": None,
        }
        saved = service.save(project, loaded.details, chosen)
        assert manifest_io.load(project.manifest_path).blender.collections.skybox == ""
        assert saved.manifest.blender.collections.kcl == "KCL"
        project.manifest = saved.manifest
        assert service.load(project).saved == chosen
