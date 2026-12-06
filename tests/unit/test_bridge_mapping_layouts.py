"""P6-T02b: the suggested mapping for nested collections, copies, short words and where the
flagged meshes are (``core/bridge/mapping.py``), over hand-made scenes."""

from __future__ import annotations

import pytest
from bridge_mapping_scenes import collection as _c
from bridge_mapping_scenes import one_note as _note
from bridge_mapping_scenes import scene as _scene

from ctstudio.core.bridge.mapping import suggest
from ctstudio.core.bridge.mapping_names import Part, parse_synonyms


def test_a_collection_containing_a_chosen_one_is_passed_over_for_its_child() -> None:
    scene = _scene(
        _c("Track", 6, 2),
        _c("Visual", 3, parent="Track"),
        _c("Collision", 2, 2, parent="Track"),
        _c("Sky", 1, parent="Track"),
    )
    got = suggest(scene)
    assert dict(got.collections) == {
        "kcl": "Collision",
        "course": "Visual",
        "skybox": "Sky",
        "minimap": None,
    }
    assert "MAPPING_OVERLAP" not in [n.code for n in got.notes]


def test_a_parent_is_chosen_when_nothing_else_fits_and_the_overlap_is_said() -> None:
    got = suggest(
        _scene(_c("Course", 4, 2), _c("Road", 2, parent="Course"), _c("KCL", 2, 2, parent="Course"))
    )
    assert (got.collections["kcl"], got.collections["course"]) == ("KCL", "Course")
    note = _note(got.notes, "MAPPING_OVERLAP")
    assert (note.level, note.part) == ("warning", "course")
    assert note.message == (
        "'Course' (course model) contains 'KCL' (collision), so the course model will also "
        "include the collision meshes."
    )
    grandchild = suggest(
        _scene(_c("Course", 1, 1), _c("Mid", 1, 1, parent="Course"), _c("KCL", 1, 1, parent="Mid"))
    )
    assert _note(grandchild.notes, "MAPPING_OVERLAP").part == "course"


def test_collision_by_flags_prefers_a_collection_apart_from_the_chosen_ones() -> None:
    scene = _scene(_c("Collection", 2), _c("Course", 2, parent="Collection"), _c("Walls", 1, 1))
    assert suggest(scene).collections["kcl"] == "Walls"
    everything = _scene(_c("Collection", 4, 3), _c("Course", 2, 1, parent="Collection"))
    got = suggest(everything)
    assert (got.collections["kcl"], got.collections["course"]) == ("Collection", "Course")
    note = _note(got.notes, "MAPPING_OVERLAP")
    assert note.part == "kcl"
    assert note.message == (
        "'Collection' (collision) contains 'Course' (course model), so the 1 mesh with a KCL "
        "flag in it will also be in the collision."
    )
    unflagged_inside = suggest(_scene(_c("Collection", 4, 2), _c("Course", 2, parent="Collection")))
    assert unflagged_inside.collections["kcl"] == "Collection"
    assert "MAPPING_OVERLAP" not in [n.code for n in unflagged_inside.notes]


def test_a_course_holding_the_skybox_is_said_even_without_flags() -> None:
    got = suggest(_scene(_c("KCL", 1, 1), _c("Course", 3), _c("Skybox", 1, parent="Course")))
    assert (got.collections["course"], got.collections["skybox"]) == ("Course", "Skybox")
    assert _note(got.notes, "MAPPING_OVERLAP").message == (
        "'Course' (course model) contains 'Skybox' (skybox), so the course model will also "
        "include the skybox meshes."
    )


def test_an_exact_name_that_overlaps_beats_a_name_only_containing_a_synonym() -> None:
    for loose in ("Track Lights", "Course Backup"):
        scene = _scene(_c("Course", 3, 2), _c("KCL", 2, 2, parent="Course"), _c(loose))
        got = suggest(scene)
        assert (got.collections["kcl"], got.collections["course"]) == ("KCL", "Course"), loose
        assert _note(got.notes, "MAPPING_OVERLAP").part == "course"
    apart = suggest(_scene(_c("Track", 3, 2), _c("Collision", 2, 2, parent="Track"), _c("Model")))
    assert apart.collections["course"] == "Model"  # exact and apart before exact and overlapping


def test_a_hidden_child_of_the_chosen_collection_is_not_reported_twice() -> None:
    scene = _scene(_c("KCL", 3, 2, visible=2), _c("KCL Old", 1, 0, visible=0, parent="KCL"))
    got = suggest(scene)
    assert "MAPPING_NOT_SELECTABLE" not in [n.code for n in got.notes]
    assert _note(got.notes, "MAPPING_HIDDEN").part == "kcl"
    elsewhere = suggest(
        _scene(
            _c("KCL", 2, 2),
            _c("Course", 2, visible=1),
            _c("KCL Old", 1, visible=0, parent="Course"),
        )
    )
    assert _note(elsewhere.notes, "MAPPING_NOT_SELECTABLE").part == "kcl"


def test_an_original_wins_over_its_copy() -> None:
    got = suggest(_scene(_c("Course.001"), _c("Course"), _c("Old KCL.001"), _c("Old KCL")))
    assert (got.collections["course"], got.collections["kcl"]) == ("Course", "Old KCL")


@pytest.mark.parametrize(
    ("name", "part"),
    [
        ("Map", "minimap"),
        ("Sky", "skybox"),
        ("Col", "kcl"),
        ("Model", "course"),
        ("Map Objects", None),
        ("Sky Lights", None),
        ("Col Walls", None),
        ("Old Model", None),
        ("MiniMap", "minimap"),
        ("MapModel", "minimap"),
        ("Skybox Old", "skybox"),
        ("Discourse", None),
        ("Skyboxes", None),
        ("Background", "skybox"),
        ("Background Trees", None),
    ],
)
def test_short_common_words_match_only_a_whole_name(name: str, part: Part | None) -> None:
    got = suggest(_scene(_c(name)))
    assert [p for p, c in got.collections.items() if c == name] == ([part] if part else [])


def test_no_collision_names_the_collection_holding_the_flagged_meshes() -> None:
    got = suggest(_scene(_c("Skybox", 1, 1), _c("Course", 5, 5)))  # most flagged named
    assert got.collections["kcl"] is None
    assert _note(got.notes, "MAPPING_NO_KCL").message == (
        "No collision collection: none is named like 'kcl', 'collision' or 'col', and the meshes "
        "with a KCL flag are in 'Course', which is named like the course model; choose it for "
        "the collision too if they share one collection."
    )
    hidden = suggest(_scene(_c("Course", 2), _c("Junk", 2, 2, visible=0)))
    assert "in no collection an export can select" in _note(hidden.notes, "MAPPING_NO_KCL").message


def test_a_collection_inside_a_chosen_one_is_passed_over_too() -> None:
    scene = _scene(_c("KCL", 3, 2), _c("Course", 1, parent="KCL"), _c("Model", 2))
    got = suggest(scene)
    assert (got.collections["kcl"], got.collections["course"]) == ("KCL", "Model")
    assert "MAPPING_OVERLAP" not in [n.code for n in got.notes]


def test_the_missing_course_note_quotes_the_users_own_names() -> None:
    synonyms = parse_synonyms({"course": ["Strecke"]})
    note = _note(suggest(_scene(_c("KCL", 1, 1)), synonyms).notes, "MAPPING_NO_COURSE")
    assert note.message == (
        "No collection looks like the course model (named like 'Strecke', 'course' or "
        "'course model'); choose one."
    )
