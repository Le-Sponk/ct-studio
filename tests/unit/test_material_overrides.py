"""P7-T04d1: editing the material override table (``core/materials/overrides.py``)."""

from __future__ import annotations

from collections.abc import Callable
from types import MappingProxyType

import pytest

from ctstudio.core.materials import rules as r
from ctstudio.core.materials.dae_map import DaeMaterial
from ctstudio.core.materials.overrides import (
    AUTO,
    CULL_CHOICES,
    WRAP_CHOICES,
    reset_materials,
    set_material,
)
from ctstudio.core.project.manifest import MaterialOverride

pytestmark = pytest.mark.timeout(30)

ROAD = DaeMaterial("road", "road", ("road.png",))
SKY = DaeMaterial("sky", "sky", ("sky.png",))
STONE = DaeMaterial("Road Stone", "Road_Stone", ("stone.png",))
ALL = (ROAD, SKY, STONE)
FUTURE = MaterialOverride(cull="back", extra={"lightmap": 1})


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def test_choices() -> None:
    assert AUTO == "auto"
    assert CULL_CHOICES == ("auto", "front", "back", "none")
    assert WRAP_CHOICES == ("auto", "clamp", "repeat", "mirror")


def test_setting_one_field_keeps_the_others() -> None:
    table = {"road": MaterialOverride(cull="none")}
    edited = set_material(table, ROAD, ALL, wrap_u="clamp")
    assert edited == {"road": MaterialOverride(cull="none", wrap_u="clamp")}
    assert table == {"road": MaterialOverride(cull="none")}, "the given table changed"
    assert set_material(edited, ROAD, ALL, wrap_v="mirror", transparency="cutout") == {
        "road": MaterialOverride("cutout", "none", "clamp", "mirror")
    }


def test_a_new_material_gets_an_override_under_its_name() -> None:
    assert set_material({}, STONE, ALL, cull="back") == {
        "Road Stone": MaterialOverride(cull="back")
    }
    assert set_material({}, ROAD, ALL, transparency="translucent") == {
        "road": MaterialOverride(transparency="translucent")
    }


@pytest.mark.parametrize("setting", ["transparency", "cull", "wrap_u", "wrap_v"])
def test_auto_clears_and_an_empty_override_is_dropped(setting: str) -> None:
    full = {"road": MaterialOverride("opaque", "back", "clamp", "mirror"), "sky": FUTURE}
    cleared = set_material(full, ROAD, ALL, **{setting: AUTO})
    assert getattr(cleared["road"], setting) is None
    others = {"transparency", "cull", "wrap_u", "wrap_v"} - {setting}
    assert all(getattr(cleared["road"], name) is not None for name in others)
    every = {"transparency": AUTO, "cull": AUTO, "wrap_u": AUTO, "wrap_v": AUTO}
    assert set_material(full, ROAD, ALL, **every) == {"sky": FUTURE}
    assert set_material({}, ROAD, ALL, cull=AUTO) == {}


def test_a_stored_auto_counts_as_nothing() -> None:
    table = {"road": MaterialOverride(transparency="auto", cull="none")}
    assert set_material(table, ROAD, ALL, cull=AUTO) == {}
    assert set_material(table, ROAD, ALL, wrap_u="clamp") == {
        "road": MaterialOverride(cull="none", wrap_u="clamp")
    }


def test_unknown_keys_keep_an_override() -> None:
    table = {"sky": FUTURE}
    assert set_material(table, SKY, ALL, cull=AUTO) == {
        "sky": MaterialOverride(extra={"lightmap": 1})
    }
    assert set_material(table, SKY, ALL) == table


def test_extra_as_a_read_only_mapping_still_counts_as_empty() -> None:
    table = {"road": MaterialOverride(cull="back", extra=MappingProxyType({}))}
    assert set_material(table, ROAD, ALL, cull=AUTO) == {}


def test_an_override_saved_under_the_id_moves_to_the_name() -> None:
    """Review R1: editing must start from the override the rules use, not hide it."""
    table = {"Road_Stone": MaterialOverride(transparency="translucent", extra={"x": 1})}
    edited = set_material(table, STONE, ALL, cull="none")
    assert edited == {
        "Road Stone": MaterialOverride(transparency="translucent", cull="none", extra={"x": 1})
    }
    (rule,) = r.material_rules([STONE], {}, edited, naming="name")
    assert (rule.transparency, rule.transparency_source, rule.cull) == (
        "translucent",
        "yours",
        "none",
    )
    assert reset_materials(table, [STONE], ALL) == {
        "Road_Stone": MaterialOverride(extra={"x": 1})  # only unknown keys: left where they were
    }
    assert reset_materials({"Road_Stone": MaterialOverride(cull="back")}, [STONE], ALL) == {}


def test_an_id_that_is_another_materials_name_is_not_taken() -> None:
    other = DaeMaterial("Road_Stone", "Road_Stone_1", ())
    every = (*ALL, other)
    table = {"Road_Stone": MaterialOverride(cull="back")}
    assert set_material(table, STONE, every, wrap_u="clamp") == {
        "Road_Stone": MaterialOverride(cull="back"),
        "Road Stone": MaterialOverride(wrap_u="clamp"),
    }
    assert reset_materials(table, [other], every) == {}


@pytest.mark.parametrize(
    ("setting", "value", "allowed"),
    [
        ("transparency", "solid", "auto, opaque, cutout, translucent"),
        ("transparency", "", "auto, opaque, cutout, translucent"),
        ("cull", "inside", "auto, front, back, none"),
        ("wrap_u", "tile", "auto, clamp, repeat, mirror"),
        ("wrap_v", "Clamp", "auto, clamp, repeat, mirror"),
    ],
)
def test_a_value_a_setting_cannot_take(setting: str, value: str, allowed: str) -> None:
    table = {"road": MaterialOverride(cull="back")}
    chosen = {"wrap_u": "clamp", setting: value}
    refused = outcome(lambda: set_material(table, ROAD, ALL, **chosen))
    assert isinstance(refused, ValueError), refused
    assert str(refused) == f"{setting} must be one of {allowed}, not {value!r}"
    assert table == {"road": MaterialOverride(cull="back")}


def test_reset_clears_settings_and_keeps_unknown_keys() -> None:
    table = {
        "road": MaterialOverride(cull="back"),
        "sky": FUTURE,
        "water": MaterialOverride(transparency="translucent"),
    }
    gone = DaeMaterial("gone", "gone", ())
    assert reset_materials(table, [ROAD, SKY, gone], ALL) == {
        "sky": MaterialOverride(extra={"lightmap": 1}),
        "water": MaterialOverride(transparency="translucent"),
    }
    assert reset_materials(table, [], ALL) == table
    assert len(table) == 3, "the given table changed"


def test_reset_does_not_bring_back_a_hidden_id_override() -> None:
    """Review 2 R: with both keys the id's override is hidden; clearing the name's must not
    let it apply again, whatever the order of a several-row reset."""
    both = {
        "Road Stone": MaterialOverride(cull="none"),
        "Road_Stone": MaterialOverride("translucent", "back", extra={"x": 1}),
    }
    for table in (
        reset_materials(both, [STONE], ALL),
        set_material(both, STONE, ALL, cull=AUTO),
    ):
        assert table == {"Road_Stone": MaterialOverride(extra={"x": 1})}
        (rule,) = r.material_rules([STONE], {}, table, naming="name")
        assert (rule.transparency_source, rule.cull_source) == ("default", "default")
    first, second = DaeMaterial("Road", "Road", ()), DaeMaterial("Road", "Road_001", ())
    shared = {"Road": MaterialOverride(cull="back"), "Road_001": MaterialOverride("translucent")}
    pair = (first, second)
    assert reset_materials(shared, [first, second], pair) == {}
    assert reset_materials(shared, [second, first], pair) == {}


def test_editing_either_of_two_same_named_materials_clears_what_the_name_hid() -> None:
    """Review 3 R: Blender's "Road" and "Road.001" share the name's override, which hides the
    one under "Road_001"; clearing or editing through either row must not bring it back."""
    first, second = DaeMaterial("Road", "Road", ()), DaeMaterial("Road", "Road_001", ())
    pair = (first, second)
    shared = {"Road": MaterialOverride(cull="back"), "Road_001": MaterialOverride("translucent")}
    for row in pair:
        assert reset_materials(shared, [row], pair) == {}
        assert set_material(shared, row, pair, cull=AUTO) == {}
        assert set_material(shared, row, pair, cull="none") == {
            "Road": MaterialOverride(cull="none")
        }
    rules = r.material_rules(pair, {}, reset_materials(shared, [first], pair), naming="name")
    assert {(x.transparency_source, x.cull_source) for x in rules} == {("default", "default")}
    kept = {"Road": MaterialOverride(cull="back"), "Road_001": MaterialOverride(extra={"x": 1})}
    assert reset_materials(kept, [first], pair) == {"Road_001": MaterialOverride(extra={"x": 1})}
    named = DaeMaterial("Road_001", "Road_001_1", ())  # a material named like the id
    trio = (*pair, named)
    theirs = {"Road": MaterialOverride(cull="back"), "Road_001": MaterialOverride(cull="none")}
    assert reset_materials(theirs, [first], trio) == {"Road_001": MaterialOverride(cull="none")}


def test_clearing_a_row_whose_id_holds_unknown_keys_leaves_the_siblings_override() -> None:
    """Review 4 R: an override left with only unknown keys stays under its id; under the shared
    name it would hide (and a repeat would delete) the other row's override."""
    first = DaeMaterial("Road", "Road_001", ())
    second = DaeMaterial("Road", "Road_002", ())
    pair = (first, second)
    table = {
        "Road_001": MaterialOverride(cull="none"),
        "Road_002": MaterialOverride("translucent", extra={"x": 1}),
    }
    expected = {
        "Road_001": MaterialOverride(cull="none"),
        "Road_002": MaterialOverride(extra={"x": 1}),
    }
    for result in (
        reset_materials(table, [second], pair),
        set_material(table, second, pair, transparency=AUTO),
        reset_materials(table, [second, second], pair),
    ):
        assert result == expected
        mine, _ = r.material_rules(pair, {}, result, naming="name")
        assert (mine.cull, mine.cull_source) == ("none", "yours")
    three = (DaeMaterial("Road", "Road", ()), *pair)
    assert reset_materials(table, [second, three[0]], three) == expected
    assert reset_materials(table, [three[0], second], three) == expected


def test_an_id_override_not_hidden_is_left_alone() -> None:
    """Without an override under the shared name, the id's applies to its own material: an
    edit through the other row adds the name's and leaves it (then listed as unknown)."""
    first, second = DaeMaterial("Road", "Road", ()), DaeMaterial("Road", "Road_001", ())
    pair = (first, second)
    only_id = {"Road_001": MaterialOverride("translucent")}
    assert set_material(only_id, first, pair, cull="none") == {
        "Road_001": MaterialOverride("translucent"),
        "Road": MaterialOverride(cull="none"),
    }
    assert set_material(only_id, second, pair, cull="none") == {
        "Road": MaterialOverride("translucent", "none")
    }


def test_an_id_override_hidden_by_the_names_is_unknown() -> None:
    """Review R1: a hand-edited file with both keys: the id's override does nothing."""
    both = {"Road Stone": MaterialOverride(cull="none"), "Road_Stone": MaterialOverride()}
    assert r.unknown_overrides([STONE, ROAD], both) == ("Road_Stone",)
    assert r.unknown_overrides([STONE], {"Road_Stone": MaterialOverride()}) == ()
    assert r.unknown_overrides(
        [STONE], {"gone": MaterialOverride(), "road": MaterialOverride()}
    ) == (
        "gone",
        "road",
    )
