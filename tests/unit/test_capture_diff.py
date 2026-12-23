"""P7-T07a: which materials an outside edit changed (``capture_diff``, pure Python).

The JSON is shaped like rszst 5.11.5 ``brres-to-json`` output (measured, TOOLS.md
"Capturing outside edits"); see ``test_capture`` for the capture itself.
"""

from __future__ import annotations

from test_capture import material, model

from ctstudio.core.components.capture_diff import MaterialChange, changed_materials


def animation(material_name: str, value: float) -> dict[str, object]:
    return {
        "name": "course",
        "frameDuration": 1,
        "matrices": [
            {
                "matrix": {"rot": {"keyframes": [{"frame": 0.0, "value": value}]}},
                "target": {"indirect": False, "materialName": material_name, "matrixIndex": 0},
            }
        ],
    }


def test_animations_count_for_the_material_they_move() -> None:
    built = model(material("water"), material("road"), srts=[animation("water", 0.0)])
    edited = model(material("water"), material("road"), srts=[animation("water", 90.0)])
    assert changed_materials(built, edited).changed == (MaterialChange("water", ("srts",)),)
    added = model(material("water"), material("road"), srts=[animation("road", 0.0)])
    assert [c.material for c in changed_materials(built, added).changed] == ["road", "water"]
    assert changed_materials(built, added).changed[0].described() == "texture animation"


def test_name_and_position_do_not_count_and_removed_materials_are_listed() -> None:
    built = model(material("road", id=0), material("fence", id=1))
    edited = model(material("road", id=1))
    changes = changed_materials(built, edited)
    assert (changes.changed, changes.added, changes.removed) == ((), (), ("fence",))


def test_a_name_in_two_models_is_matched_by_its_first() -> None:
    def two(first_cull: str) -> dict[str, object]:
        models = [
            {"name": "course", "materials": [material("road", cullMode=first_cull)]},
            {"name": "other", "materials": [material("road", xlu=True)]},
        ]
        return {"models": models}

    changes = changed_materials(two("Back"), two("None"))
    assert changes.changed == (MaterialChange("road", ("cullMode",)),), "first with first"
    assert changes.doubled == ("road",)


def test_a_doubled_name_counts_only_when_it_changed() -> None:
    both = {
        "models": [
            {"name": "course", "materials": [material("road"), material("fence")]},
            {"name": "other", "materials": [material("road")]},
        ]
    }
    edited = {
        "models": [
            {"name": "course", "materials": [material("road"), material("fence", xlu=True)]},
            {"name": "other", "materials": [material("road")]},
        ]
    }
    changes = changed_materials(both, edited)
    assert (changes.changed, changes.doubled) == ((MaterialChange("fence", ("xlu",)),), ())


def test_words_are_said_once() -> None:
    change = MaterialChange("m", ("tevColors", "tevKonstColors", "zMode", "mystery"))
    assert change.described() == "colours, depth test, mystery"
    assert not change.lighting_only
    assert MaterialChange("m", ("chanData",)).lighting_only
