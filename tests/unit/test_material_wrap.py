"""P7-T04c1: wrap settings in the project file and the materials' effective wrap."""

from __future__ import annotations

from pathlib import Path

import pytest

from ctstudio.core.materials import rules as r
from ctstudio.core.materials.dae_map import DaeMaterial
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.manifest_io import FILE_NAME, load, save

pytestmark = pytest.mark.timeout(30)

HEAD = 'schema_version = 1\n[project]\nname = "X"\n'


def test_wrap_round_trips_through_the_project_file(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    path.write_text(
        HEAD
        + '[components.course_model.materials.fence]\nwrap_u = "clamp"\nwrap_v = "mirror"\n'
        + '[components.course_model.materials."Road Main"]\ncull = "none"\n',
        encoding="utf-8",
    )
    materials = load(path).components.course_model.materials
    assert materials == {
        "fence": MaterialOverride(wrap_u="clamp", wrap_v="mirror"),
        "Road Main": MaterialOverride(cull="none"),
    }
    save(load(path), path)
    text = path.read_text(encoding="utf-8")
    assert 'wrap_u = "clamp"' in text and 'wrap_v = "mirror"' in text
    assert "wrap_u" not in text.split("Road Main")[1]  # an unset wrap is not written
    assert load(path).components.course_model.materials == materials


ROAD = DaeMaterial("road", "road", ("road.png",))
FENCE = DaeMaterial("Fence Top", "Fence_Top", ("fence.png", "rail.tex.png"))
GLASS_A = DaeMaterial("glass a", "glass_a", ("glass.png",))
GLASS_B = DaeMaterial("glass b", "glass_b", ("glass.png",))
MATERIALS = (ROAD, FENCE, GLASS_A, GLASS_B)


def rules(overrides: dict[str, MaterialOverride]) -> tuple[r.MaterialRule, ...]:
    return r.material_rules(MATERIALS, {}, overrides, naming="name")


def test_effective_wrap_and_its_source() -> None:
    found = rules(
        {
            "Fence Top": MaterialOverride(wrap_u="clamp"),
            "glass_a": MaterialOverride(wrap_u="clamp", wrap_v="clamp"),  # by id
            "glass b": MaterialOverride(wrap_v="mirror", cull="none"),
        }
    )
    assert [(x.wrap_u, x.wrap_v, x.wrap_u_source, x.wrap_v_source, x.tiles) for x in found] == [
        ("repeat", "repeat", "default", "default", True),
        ("clamp", "repeat", "yours", "default", True),
        ("clamp", "clamp", "yours", "yours", False),
        ("repeat", "mirror", "default", "yours", True),
    ]


def test_picture_tiling() -> None:
    overrides = {
        "Fence Top": MaterialOverride(wrap_u="clamp", wrap_v="clamp"),
        "glass a": MaterialOverride(wrap_u="clamp", wrap_v="clamp"),
    }
    assert r.picture_tiling(MATERIALS, overrides) == {
        "road": True,
        "fence": False,
        "rail.tex": False,  # the stem, as the importers name the texture
        "glass": True,  # glass b still repeats it
    }
    both = overrides | {"glass b": MaterialOverride(wrap_u="clamp", wrap_v="clamp")}
    assert r.picture_tiling(MATERIALS, both)["glass"] is False
    later = {"glass b": MaterialOverride(wrap_u="clamp", wrap_v="clamp")}
    assert r.picture_tiling(MATERIALS, later)["glass"] is True  # glass a, listed first, repeats
    mirrored = {"Fence Top": MaterialOverride(wrap_u="clamp", wrap_v="mirror")}
    assert r.picture_tiling(MATERIALS, mirrored)["fence"] is True
    assert r.picture_tiling((), overrides) == {}


def test_picture_tiling_by_id_and_name_clash() -> None:
    clash = (
        DaeMaterial("Road Main", "Road_Main", ("a.png",)),
        DaeMaterial("Road_Main", "Road_Main_1", ("b.png",)),
    )
    clamp = MaterialOverride(wrap_u="clamp", wrap_v="clamp")
    assert r.picture_tiling(clash, {"Road_Main": clamp}) == {"a": True, "b": False}
    assert r.picture_tiling(clash[:1], {"Road_Main": clamp}) == {"a": False}  # by id
