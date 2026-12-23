"""P7-T07c1: the Materials window's kept BrawlCrate edits (``gui/materials_service.py``).

Kept edits are preset files where a capture puts them, named after their material as the
build names it: by name, or by id when the project names ABMatt as its model tool. Synthetic
projects only (``test_materials_service``'s export).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from test_materials_service import DAE, loaded
from textures_helpers import course_project

from ctstudio.core.build.course_model_step import CAPTURED_DIR, PART
from ctstudio.core.project.project import Project
from ctstudio.gui.materials_service import MANUAL, MaterialsService

pytestmark = pytest.mark.timeout(60)


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    with course_project(tmp_path, ("road.png", "glass.png", "fence.png")) as opened:
        (opened.root / ".ctstudio" / "exports" / "course.dae").write_text(DAE, encoding="utf-8")
        yield opened


def kept(project: Project, *names: str) -> Path:
    folder = project.root / CAPTURED_DIR / PART
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / f"{name}.rspreset").write_bytes(b"preset")
    return folder


def named(project: Project, backend: str) -> Project:
    course = replace(project.manifest.components.course_model, backend=backend)
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    return project


def captured(project: Project) -> list[str]:
    return [rule.name for rule in loaded(project).rules() if rule.captured]


def test_kept_edits_are_matched_by_material_name(project: Project) -> None:
    kept(project, "Road Main", "Road_Main", "Old")
    snapshot = loaded(project)
    assert snapshot.captured == ("Old", "Road Main", "Road_Main")
    assert snapshot.naming == "name"
    assert captured(project) == ["Road Main"]
    assert snapshot.unused == ("Old", "Road_Main")


@pytest.mark.parametrize("backend", ["default", "rszst"])
def test_rszst_and_the_default_name_materials_by_name(project: Project, backend: str) -> None:
    kept(named(project, backend), "Road_Main")
    assert loaded(project).naming == "name" and captured(project) == []


def test_with_abmatt_kept_edits_are_matched_by_material_id(project: Project) -> None:
    kept(named(project, "abmatt"), "Road_Main", "Road Main")
    snapshot = loaded(project)
    assert snapshot.naming == "id"
    assert captured(project) == ["Road Main"], "Road_Main is Road Main's id"
    assert snapshot.unused == ("Road Main",)


def test_without_a_folder_nothing_is_kept(project: Project) -> None:
    snapshot = loaded(project)
    assert snapshot.captured == () and snapshot.unused == ()


def test_a_manual_course_model_lists_no_unused_kept_edits(project: Project) -> None:
    course = replace(project.manifest.components.course_model, mode="manual")
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    kept(project, "Old")
    snapshot = loaded(project)
    assert snapshot.note == MANUAL and snapshot.unused == ()


def test_forget_drops_the_kept_edits_and_reads_again(project: Project) -> None:
    folder = kept(project, "Road Main", "fence")
    result = MaterialsService().forget(project, ("Road Main",))
    assert result.forgotten == ("Road Main",) and result.problem is None
    assert result.snapshot.captured == ("fence",)
    assert not (folder / "Road Main.rspreset").exists()


def test_a_refused_forget_says_why_and_reads_again(project: Project) -> None:
    kept(project, "fence")
    result = MaterialsService().forget(project, ("road",))
    assert result.forgotten == ()
    assert result.problem is not None and result.problem.startswith("road has no kept edits")
    assert result.snapshot.captured == ("fence",)
