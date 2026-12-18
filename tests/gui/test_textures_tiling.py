"""P7-T04c1: the Textures window recommends mipmaps only for textures some material repeats."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from textures_helpers import course_project

from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.manifest_io import save
from ctstudio.core.project.project import Project
from ctstudio.gui.textures_service import TexturesService, TexturesSnapshot

pytestmark = pytest.mark.timeout(60)

DAE = """<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<library_images>
<image id="road-img"><init_from>road.png</init_from></image>
<image id="glass-img"><init_from>glass.png</init_from></image>
</library_images>
<library_effects>
<effect id="road-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>road-img</init_from></surface></newparam></profile_COMMON></effect>
<effect id="glass-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>glass-img</init_from></surface></newparam></profile_COMMON></effect>
</library_effects>
<library_materials>
<material id="Road_Main" name="Road Main"><instance_effect url="#road-fx"/></material>
<material id="window" name="window"><instance_effect url="#glass-fx"/></material>
</library_materials>
</COLLADA>
"""


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # any other exception type must fail the assertion below
        return exc


@pytest.fixture
def project(tmp_path: Path) -> Project:
    made = course_project(tmp_path, ("road.png", "glass.png"))
    (made.root / ".ctstudio" / "exports" / "course.dae").write_text(DAE, encoding="utf-8")
    return made


def with_materials(project: Project, materials: dict[str, MaterialOverride]) -> Project:
    manifest = project.manifest
    course = replace(manifest.components.course_model, materials=materials)
    save(
        replace(manifest, components=replace(manifest.components, course_model=course)),
        project.manifest_path,
    )
    return Project.open(project.root)


def loaded(project: Project) -> TexturesSnapshot:
    result = outcome(lambda: TexturesService().load(project))
    assert isinstance(result, TexturesSnapshot), result
    return result


def mipmaps(snapshot: TexturesSnapshot) -> list[tuple[str, int | None]]:
    return [(row.name, row.mipmaps) for row in snapshot.rows()]


def test_every_texture_tiles_by_default(project: Project) -> None:
    snapshot = loaded(project)
    assert snapshot.tiling == {"road": True, "glass": True}
    assert mipmaps(snapshot) == [("road.png", 2), ("glass.png", 3)]


def test_a_texture_only_clamped_materials_use_gets_no_mipmaps(project: Project) -> None:
    clamped = with_materials(project, {"window": MaterialOverride(wrap_u="clamp", wrap_v="clamp")})
    snapshot = loaded(clamped)
    assert snapshot.tiling == {"road": True, "glass": False}
    assert mipmaps(snapshot) == [("road.png", 2), ("glass.png", 0)]


def test_an_unreadable_dae_counts_every_texture_as_tiling(
    project: Project, caplog: pytest.LogCaptureFixture
) -> None:
    (project.root / ".ctstudio" / "exports" / "course.dae").write_text("not xml", encoding="utf-8")
    clamped = with_materials(project, {"window": MaterialOverride(wrap_u="clamp", wrap_v="clamp")})
    with caplog.at_level(logging.WARNING):
        snapshot = loaded(clamped)
    assert snapshot.tiling == {}
    assert mipmaps(snapshot) == [("road.png", 2), ("glass.png", 3)]
    assert "Texture tiling unknown" in caplog.text
