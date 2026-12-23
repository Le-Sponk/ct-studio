"""P7-T04a: material rules (``core/materials/rules.py``)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from ctstudio.core.formats.brres import BrresMaterial, BrresModel, ModelInfo
from ctstudio.core.materials import rules as r
from ctstudio.core.materials.dae_map import DaeMaterial
from ctstudio.core.pipelines.brres_backend import MaterialSettings
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.textures.analyze import AlphaClass

pytestmark = pytest.mark.timeout(60)
PICTURES = {
    "road": ("road.png",),
    "fence": ("fence.png",),
    "water": ("water.png",),
    "mixed": ("road.png", "fence.png", "water.png"),
    "plain": (),
}
MATERIALS = tuple(DaeMaterial(n, n, p) for n, p in PICTURES.items())
ALPHA: dict[str, AlphaClass] = {
    "road.png": "none",
    "fence.png": "binary",
    "water.png": "translucent",
}


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # any other exception type must fail the assertion below
        return exc


def rule_of(name: str, override: MaterialOverride | None = None) -> r.MaterialRule:
    overrides = {name: override} if override is not None else {}
    captured: tuple[str, ...] = ()
    [rule] = [
        x
        for x in r.material_rules(MATERIALS, ALPHA, overrides, captured=captured, naming="name")
        if x.name == name
    ]
    return rule


@pytest.mark.parametrize(
    ("name", "transparency", "source"),
    [
        ("road", "opaque", "textures"),
        ("fence", "cutout", "textures"),
        ("water", "translucent", "textures"),
        ("mixed", "translucent", "textures"),  # the most transparent picture wins
        ("plain", "opaque", "default"),
    ],
)
def test_transparency_from_the_pictures(name: str, transparency: str, source: str) -> None:
    rule = rule_of(name)
    assert (rule.transparency, rule.transparency_source) == (transparency, source)
    assert (rule.cull, rule.cull_source, rule.captured) == ("front", "default", False)
    assert (rule.textures, rule.unread, rule.id) == (PICTURES[name], (), name)


def dae(*pictures: tuple[str, ...]) -> tuple[DaeMaterial, ...]:
    return tuple(DaeMaterial(f"m{i}", f"m{i}", p) for i, p in enumerate(pictures))


def test_the_most_transparent_picture_wins_in_any_order() -> None:
    rules = r.material_rules(
        dae(
            ("road.png", "fence.png"),
            ("fence.png", "road.png"),
            ("water.png", "road.png"),
            ("water.png", "fence.png", "road.png"),
            ("fence.png", "water.png"),
        ),
        ALPHA,
        {},
        naming="name",
    )
    assert [x.transparency for x in rules] == [
        "cutout",
        "cutout",
        "translucent",
        "translucent",
        "translucent",
    ]


def test_unreadable_pictures_are_left_out() -> None:
    rules = outcome(
        lambda: r.material_rules(
            dae(("gone.png",), ("gone.png", "fence.png")), ALPHA, {}, naming="name"
        )
    )
    assert isinstance(rules, tuple), rules
    assert [(x.transparency, x.transparency_source, x.unread) for x in rules] == [
        ("opaque", "default", ("gone.png",)),
        ("cutout", "textures", ("gone.png",)),
    ]


@pytest.mark.parametrize("transparency", ["opaque", "cutout", "translucent"])
def test_your_transparency_wins(transparency: r.Effective) -> None:
    rule = rule_of("water", MaterialOverride(transparency=transparency))
    assert (rule.transparency, rule.transparency_source) == (transparency, "yours")


def test_auto_is_not_an_override() -> None:
    rule = rule_of("water", MaterialOverride(transparency="auto", cull="none"))
    assert (rule.transparency, rule.transparency_source) == ("translucent", "textures")
    assert (rule.cull, rule.cull_source) == ("none", "yours")


def test_rules_keep_the_material_order_and_mark_captured() -> None:
    rules = r.material_rules(MATERIALS, ALPHA, {}, captured=("fence",), naming="name")
    assert [x.name for x in rules] == list(PICTURES)
    assert [x.captured for x in rules] == [False, True, False, False, False]


def test_hints() -> None:
    assert rule_of("road").hints == ()
    assert rule_of("water").hints == (r.SEE_THROUGH,)
    assert rule_of("road", MaterialOverride(cull="none")).hints == (r.BOTH_SIDES,)
    both = rule_of("water", MaterialOverride(cull="none")).hints
    assert both == (r.SEE_THROUGH, r.BOTH_SIDES)
    assert "Harry Potter" in r.SEE_THROUGH
    # P7-GATE review: cut-out is built as solid until P8-T09, so it is not recommended yet
    assert "built as solid for now" in r.SEE_THROUGH and "Use cutout" not in r.SEE_THROUGH
    assert rule_of("fence", MaterialOverride(cull="back")).hints == ()


def test_unknown_overrides() -> None:
    overrides = {"road": MaterialOverride(cull="none"), "gone": MaterialOverride(cull="back")}
    assert r.unknown_overrides(MATERIALS, overrides) == ("gone",)
    assert r.unknown_overrides(MATERIALS, {}) == ()
    renamed = (DaeMaterial("Road Main", "Road_Main", ("road.png",)),)
    by_both = {
        "Road Main": MaterialOverride(),
        "Road_Main": MaterialOverride(),
        "x": MaterialOverride(),
    }
    assert r.unknown_overrides(renamed, by_both) == ("Road_Main", "x")  # the name's hides the id's


RENAMED = (
    DaeMaterial("Road Main", "Road_Main", ("road.png",)),
    DaeMaterial("water.v2", "water_v2", ("water.png",)),
)


def test_overrides_by_name_then_id_and_captured_by_the_naming() -> None:
    by_id = r.material_rules(
        RENAMED, ALPHA, {"Road_Main": MaterialOverride(cull="none")}, naming="name"
    )
    assert (by_id[0].cull, by_id[0].cull_source) == ("none", "yours")
    both = {"Road Main": MaterialOverride(cull="back"), "Road_Main": MaterialOverride(cull="none")}
    assert r.material_rules(RENAMED, ALPHA, both, naming="name")[0].cull == "back"  # the name first
    assert [
        x.captured
        for x in r.material_rules(RENAMED, ALPHA, {}, captured=("water_v2",), naming="name")
    ] == [False, False]
    by_ids = r.material_rules(RENAMED, ALPHA, {}, captured=("water_v2",), naming="id")
    assert [x.captured for x in by_ids] == [False, True]
    assert [
        x.captured
        for x in r.material_rules(RENAMED, ALPHA, {}, captured=("Road Main",), naming="name")
    ] == [
        True,
        False,
    ]
    assert [x.key("name") for x in by_ids] == ["Road Main", "water.v2"]
    assert [x.key("id") for x in by_ids] == ["Road_Main", "water_v2"]


@pytest.mark.parametrize(
    ("naming", "names"),
    [("name", ("Road Main", "water.v2")), ("id", ("Road_Main", "water_v2"))],  # rszst, ABMatt
)
def test_changes_use_the_backends_naming(naming: r.Naming, names: tuple[str, str]) -> None:
    rules = r.material_rules(
        RENAMED, ALPHA, {"Road Main": MaterialOverride(cull="none")}, naming="name"
    )
    model = imported((names[0], False, "inside"), (names[1], False, "inside"))
    water = MaterialSettings("course", names[1], translucent=True, cull=None)
    road = MaterialSettings("course", names[0], translucent=None, cull="none")
    expected = (
        r.Changes((road, water), (), ())
        if naming == "id"
        else r.Changes((water,), (), ("Road Main",))
    )
    assert r.changes(rules, model, "course", naming) == expected
    other: r.Naming = "id" if naming == "name" else "name"
    assert r.changes(rules, model, "course", other).absent == ("Road Main", "water.v2")


def test_backend_naming() -> None:
    assert dict(r.NAMING) == {"rszst": "name", "abmatt": "id"}


# The add-on's ids for Blender materials "Road Main" then "Road_Main" (``_safe_id``).
CLASH = (
    DaeMaterial("Road Main", "Road_Main", ("road.png",)),
    DaeMaterial("Road_Main", "Road_Main_1", ("road.png",)),
)


def test_a_name_equal_to_another_id_is_never_mixed_up() -> None:
    rules = r.material_rules(
        CLASH, ALPHA, {"Road_Main": MaterialOverride(cull="back")}, naming="name"
    )
    assert [x.cull for x in rules] == ["front", "back"]
    by_id = imported(("Road_Main", False, "inside"), ("Road_Main_1", False, "inside"))
    assert r.changes(rules, by_id, "course", "id") == r.Changes(
        (MaterialSettings("course", "Road_Main_1", translucent=None, cull="outside"),), (), ()
    )
    by_name = imported(("Road Main", False, "inside"), ("Road_Main", False, "inside"))
    assert r.changes(rules, by_name, "course", "name") == r.Changes(
        (MaterialSettings("course", "Road_Main", translucent=None, cull="outside"),), (), ()
    )
    captured_id = r.material_rules(CLASH, ALPHA, {}, captured=("Road_Main",), naming="id")
    assert [x.captured for x in captured_id] == [True, False]
    captured_name = r.material_rules(CLASH, ALPHA, {}, captured=("Road_Main",), naming="name")
    assert [x.captured for x in captured_name] == [False, True]


def test_absent_and_unnamable_report_the_owners_names() -> None:
    named = (
        DaeMaterial("Zaun ü", "Zaun_ü", ("fence.png",)),
        DaeMaterial("gone one", "gone_one", ()),
    )
    rules = r.material_rules(named, ALPHA, {"Zaun ü": MaterialOverride(cull="none")}, naming="name")
    model = imported(("Zaun_ü", False, "inside"))
    assert r.changes(rules, model, "course", "id") == r.Changes(
        (), ("gone one",), ("Zaun ü",), ("Zaun_ü",)
    )


def imported(*materials: tuple[str, bool, str], model: str = "course") -> ModelInfo:
    found = tuple(BrresMaterial(n, t, c) for n, t, c in materials)  # type: ignore[arg-type]
    return ModelInfo((BrresModel(model, found, 1, 3, 1),), ())


PLAIN = imported(*((name, False, "inside") for name in PICTURES))


def test_changes_hold_only_what_differs() -> None:
    overrides = {
        "road": MaterialOverride(cull="none"),
        "fence": MaterialOverride(cull="back", transparency="translucent"),
    }
    rules = r.material_rules(MATERIALS, ALPHA, overrides, naming="name")
    assert r.changes(rules, PLAIN, "course", "name") == r.Changes(
        (
            MaterialSettings("course", "road", translucent=None, cull="none"),
            MaterialSettings("course", "fence", translucent=True, cull="outside"),
            MaterialSettings("course", "water", translucent=True, cull=None),
            MaterialSettings("course", "mixed", translucent=True, cull=None),
        ),
        (),
        (),
    )


def test_a_model_that_follows_the_rules_needs_nothing() -> None:
    rules = r.material_rules(MATERIALS, ALPHA, {}, naming="name")
    done = imported(
        ("road", False, "inside"),
        ("fence", False, "inside"),
        ("water", True, "inside"),
        ("mixed", True, "inside"),
        ("plain", False, "inside"),
    )
    assert r.changes(rules, done, "course", "name") == r.Changes((), (), ())


def test_translucent_material_made_solid_again() -> None:
    rules = r.material_rules(
        MATERIALS[2:3], ALPHA, {"water": MaterialOverride("opaque")}, naming="name"
    )
    edited = imported(("water", True, "all"))
    assert r.changes(rules, edited, "course", "name") == r.Changes(
        (MaterialSettings("course", "water", translucent=False, cull="inside"),), (), ()
    )


def test_captured_and_missing_materials_get_no_settings() -> None:
    rules = r.material_rules(MATERIALS, ALPHA, {}, captured=("water",), naming="name")
    only_some = imported(("road", False, "inside"), ("water", False, "inside"))
    assert r.changes(rules, only_some, "course", "name") == r.Changes(
        (), ("fence", "mixed", "plain"), ()
    )
    other = r.changes(rules, PLAIN, "other model", "name")
    assert other == r.Changes((), ("road", "fence", "mixed", "plain"), ())


def test_cull_names_for_the_backend() -> None:
    assert dict(r.TO_BACKEND) == {"front": "inside", "back": "outside", "none": "none"}


def test_names_abmatt_cannot_address_are_reported() -> None:
    named = (DaeMaterial("Zaun ü", "Zaun", ("fence.png",)), DaeMaterial("ok", "ok", ()))
    rules = r.material_rules(
        named, ALPHA, {n.name: MaterialOverride(cull="none") for n in named}, naming="name"
    )
    model = imported(("Zaun ü", False, "inside"), ("ok", False, "inside"))
    assert r.changes(rules, model, "course", "name") == r.Changes(
        (), (), ("Zaun ü", "ok"), ("Zaun ü",)
    )  # ABMatt cannot open a model holding a non-ASCII name
    spaced = r.material_rules(
        (DaeMaterial("a b", "a_b", ()), DaeMaterial("ok", "ok", ())),
        ALPHA,
        {"a b": MaterialOverride(cull="none"), "ok": MaterialOverride(cull="none")},
        naming="name",
    )
    model = imported(("a b", False, "inside"), ("ok", False, "inside"))
    assert r.changes(spaced, model, "course", "name") == r.Changes(
        (MaterialSettings("course", "ok", translucent=None, cull="none"),), (), ("a b",)
    )
    from ctstudio.core.tools.abmatt_edit import editable_name

    assert [editable_name(n) for n in ("road", "a.b", "road\n", "Road Main", "ü", "")] == [
        True,
        True,
        False,
        False,
        False,
        False,
    ]
    plain = imported(("Zaun ü", False, "none"), ("ok", False, "none"))
    assert r.changes(rules, plain, "course", "name") == r.Changes((), (), (), ("Zaun ü",))


def test_abmatt_info_reads_names_with_spaces() -> None:
    from ctstudio.core.tools.abmatt import MaterialInfo, parse_info

    spaced = ">course->Road Main\txlu:0 cull:none\n>course->Zaun ü\txlu:1 cull:inside\n"
    read = outcome(lambda: parse_info(spaced))
    assert read == (  # rszst keeps Blender's material names
        MaterialInfo("course", "Road Main", xlu=False, cull="none", layers=()),
        MaterialInfo("course", "Zaun ü", xlu=True, cull="inside", layers=()),
    )


def test_blocking_covers_every_material_of_the_model() -> None:
    named = (DaeMaterial("Zaun ü", "Zaun_ü", ("fence.png",)), DaeMaterial("ok", "ok", ()))
    rules = r.material_rules(
        named, ALPHA, {"ok": MaterialOverride(cull="none")}, captured=("Zaun ü",), naming="name"
    )
    model = imported(
        ("Zaun ü", False, "inside"), ("ok", False, "inside"), ("Extra ä", False, "inside")
    )
    assert r.changes(rules, model, "course", "name") == r.Changes(
        (), (), ("ok",), ("Zaun ü", "Extra ä")
    )


def test_editable_name_length() -> None:
    from ctstudio.core.tools.abmatt_edit import editable_name

    assert (editable_name("a" * 64), editable_name("a" * 65)) == (True, False)


def test_abmatt_info_reads_names_with_arrows() -> None:
    from ctstudio.core.tools.abmatt import MaterialInfo, parse_info

    read = outcome(lambda: parse_info(">course->a->b>c\txlu:0 cull:none\n"))
    assert read == (MaterialInfo("course", "a->b>c", xlu=False, cull="none", layers=()),)


def test_abmatt_info_refuses_a_name_with_a_tab() -> None:
    from ctstudio.core.tools.abmatt import AbmattError, parse_info

    refused = outcome(lambda: parse_info(">course->a\tb\txlu:0 cull:none\n"))
    assert isinstance(refused, AbmattError), refused
    assert "unexpected line in the info report" in refused.user_message
