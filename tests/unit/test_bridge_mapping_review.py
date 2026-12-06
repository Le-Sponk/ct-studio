"""P6-T02c2: the notes for a collection mapping the user chose (``mapping.review``).

Over the recorded real inspections (``tests/fakes/recordings/blender/5.2.2/``) and hand-made
scenes: the dialog shows these notes for its current choice and refreshes them on each change.
"""

from __future__ import annotations

from pathlib import Path

from bridge_mapping_scenes import codes, one_note
from bridge_mapping_scenes import collection as _c
from bridge_mapping_scenes import scene as _scene

from ctstudio.core.bridge.inspection import InspectedScene, read_inspection
from ctstudio.core.bridge.mapping import review, suggest
from ctstudio.core.bridge.mapping_names import Part

RECORDINGS = Path(__file__).resolve().parents[1] / "fakes" / "recordings" / "blender" / "5.2.2"


def _recorded(name: str) -> InspectedScene:
    return read_inspection(RECORDINGS / f"inspection-{name}.json").scene


def _choice(
    kcl: str | None, course: str | None, skybox: str | None = None, minimap: str | None = None
) -> dict[Part, str | None]:
    return {"kcl": kcl, "course": course, "skybox": skybox, "minimap": minimap}


def test_the_fixtures_suggestion_only_says_where_the_minimap_comes_from() -> None:
    scene = _recorded("fixture")
    notes = review(scene, suggest(scene).collections)
    assert [(n.level, n.code, n.part) for n in notes] == [
        ("info", "MAPPING_MINIMAP_FROM_KCL", "minimap")
    ]
    assert notes[0].message == (
        "No collection is chosen for the minimap; it will be made from the collision."
    )


def test_the_working_copy_choice_warns_like_the_suggestion_for_the_chosen_collections() -> None:
    scene = _recorded("working-copy")
    chosen = suggest(scene).collections
    got = {(n.code, n.part): n for n in review(scene, chosen)}
    expected = {(n.code, n.part): n for n in suggest(scene).notes}
    del expected[("MAPPING_MINIMAP_FROM_KCL", "minimap")]  # worded for a choice, below
    assert {key: got[key] for key in expected} == expected
    assert set(got) - set(expected) == {("MAPPING_MINIMAP_FROM_KCL", "minimap")}


def test_choosing_the_course_for_the_collision_lists_its_meshes_without_a_flag() -> None:
    scene = _recorded("fixture")
    notes = review(scene, _choice("Course", "KCL", "Skybox"))
    unflagged = one_note(notes, "MAPPING_KCL_UNFLAGGED")
    assert (unflagged.level, unflagged.part) == ("warning", "kcl")
    assert unflagged.message == (
        "4 meshes in 'Course' have no KCL flag in their name and will be left out of the "
        "collision: course_road, course_grass, course_fence, course_water."
    )
    outside = one_note(notes, "MAPPING_KCL_FLAGS_OUTSIDE")
    assert outside.message == (
        "5 meshes with a KCL flag are outside 'Course' and will not be in the collision."
    )


def test_a_parent_of_another_chosen_collection_is_said_to_contain_it() -> None:
    scene = _recorded("working-copy")
    notes = review(scene, _choice("KCL", "Course", "Props"))
    overlap = one_note(notes, "MAPPING_OVERLAP")
    assert (overlap.level, overlap.part) == ("warning", "course")
    assert overlap.message == (
        "'Course' (course model) contains 'Props' (skybox), so the course model will also "
        "include the skybox meshes."
    )


def test_a_collection_nothing_can_be_selected_from_is_said_to_export_nothing() -> None:
    scene = _recorded("working-copy")
    notes = review(scene, _choice("KCL", "Course", "Locked"))
    hidden = [n for n in notes if n.code == "MAPPING_HIDDEN" and n.part == "skybox"]
    assert [n.message for n in hidden] == [
        "1 mesh in 'Locked' is hidden or cannot be selected and will not be exported."
    ]


def test_an_empty_collection_is_said_to_hold_no_meshes() -> None:
    scene = _recorded("working-copy")
    notes = review(scene, _choice("KCL", "Course", minimap="Empty"))
    empty = one_note(notes, "MAPPING_EMPTY")
    assert (empty.level, empty.part) == ("warning", "minimap")
    assert empty.message == "'Empty' holds no meshes, so the minimap would be empty."


def test_a_saved_name_the_blend_no_longer_has_is_said_to_be_missing() -> None:
    scene = _recorded("fixture")
    notes = review(scene, _choice("KCL", "Old course", "Skybox", "Gone map"))
    gone = [n for n in notes if n.code == "MAPPING_GONE"]
    assert [(n.level, n.part, n.message) for n in gone] == [
        (
            "warning",
            "course",
            "'Old course', saved for the course model, is not in the .blend any more; "
            "choose another collection.",
        ),
        (
            "warning",
            "minimap",
            "'Gone map', saved for the minimap, is not in the .blend any more; "
            "choose another collection.",
        ),
    ]
    assert "MAPPING_OVERLAP" not in [n.code for n in notes]


def test_parts_without_a_collection_say_what_the_suggestion_found() -> None:
    scene = _scene(_c("Course", 2))
    notes = review(scene, _choice(None, None))
    assert codes(notes) == [
        ("MAPPING_NO_KCL", "kcl"),
        ("MAPPING_NO_COURSE", "course"),
        ("MAPPING_NO_SKYBOX", "skybox"),
        ("MAPPING_MINIMAP_FROM_KCL", "minimap"),
    ]
    assert [(n.level, n.message) for n in notes] == [
        (
            "warning",
            "No collision collection: none is named like 'kcl', 'collision' or 'col', and no "
            "mesh has a KCL flag in its name.",
        ),
        (
            "warning",
            "No collection is chosen for the course model; 'Course' looks like it; choose it.",
        ),
        ("info", "No collection looks like the skybox; choose one, or give the skybox a file."),
        ("info", "No collection is chosen for the minimap; it will be made from the collision."),
    ]


def test_an_optional_part_left_unchosen_names_its_lookalike_as_a_note_only() -> None:
    scene = _scene(_c("KCL", flagged=1), _c("Course"), _c("Skybox"), _c("Map"))
    notes = review(scene, _choice("KCL", "Course"))
    assert [(n.level, n.code, n.message) for n in notes] == [
        (
            "info",
            "MAPPING_NO_SKYBOX",
            "No collection is chosen for the skybox; 'Skybox' looks like it; choose it.",
        ),
        (
            "info",
            "MAPPING_MINIMAP_FROM_KCL",
            "No collection is chosen for the minimap; it will be made from the collision.",
        ),
    ]


def test_a_collision_left_unchosen_names_the_collection_holding_the_flagged_meshes() -> None:
    scene = _scene(_c("Course", 5, flagged=3))  # one collection for the course and collision
    notes = review(scene, _choice(None, "Course"))
    kcl = one_note(notes, "MAPPING_NO_KCL")
    assert (kcl.level, kcl.part) == ("warning", "kcl")
    assert kcl.message == (
        "No collision collection: none is named like 'kcl', 'collision' or 'col', and the "
        "meshes with a KCL flag are in 'Course', which is named like the course model; choose "
        "it for the collision too if they share one collection."
    )


def test_a_hidden_collection_named_like_an_unchosen_part_is_explained() -> None:
    scene = _scene(_c("Course", 2, visible=0), _c("Track", 2))
    unchosen = review(scene, _choice(None, None))
    hidden = one_note(unchosen, "MAPPING_NOT_SELECTABLE")
    assert (hidden.level, hidden.part) == ("warning", "course")
    assert hidden.message == (
        "'Course' looks like the course model, but every mesh in it is hidden or cannot be "
        "selected, so an export would take nothing from it."
    )
    chosen = review(scene, _choice(None, "Track"))
    assert "MAPPING_NOT_SELECTABLE" not in [n.code for n in chosen]


def test_one_collection_chosen_for_two_parts_is_not_an_overlap() -> None:
    scene = _scene(_c("Track", 3, flagged=3), _c("Sky", 1))
    notes = review(scene, _choice("Track", "Track", "Sky", None))
    assert codes(notes) == [("MAPPING_MINIMAP_FROM_KCL", "minimap")]


def test_flagged_meshes_inside_a_collision_parent_are_said_to_join_the_collision() -> None:
    scene = _scene(_c("All", 3, flagged=1), _c("Road", 1, flagged=1, parent="All"))
    notes = review(scene, _choice("All", "Road"))
    overlap = one_note(notes, "MAPPING_OVERLAP")
    assert overlap.part == "kcl"
    assert overlap.message == (
        "'All' (collision) contains 'Road' (course model), so the 1 mesh with a KCL flag in "
        "it will also be in the collision."
    )
