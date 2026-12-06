"""P6-T02b: the suggested collection per part (``core/bridge/mapping.py``).

Over the two recorded real inspections (``tests/fakes/recordings/blender/5.2.2/``: the fixture
and the working-copy scene of ``test_bridge_inspect_blender.py``) and hand-made scenes.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from bridge_mapping_scenes import codes as _codes
from bridge_mapping_scenes import collection as _c
from bridge_mapping_scenes import one_note as _note
from bridge_mapping_scenes import scene as _scene

from ctstudio.core.bridge.inspection import InspectedScene, read_inspection
from ctstudio.core.bridge.mapping import suggest
from ctstudio.core.bridge.mapping_names import DEFAULT_SYNONYMS, normalized, parse_synonyms
from ctstudio.core.project.settings import COLLECTION_SYNONYMS, UserSettings, load, save

RECORDINGS = Path(__file__).resolve().parents[1] / "fakes" / "recordings" / "blender" / "5.2.2"


def _recorded(name: str) -> InspectedScene:
    return read_inspection(RECORDINGS / f"inspection-{name}.json").scene


def _refused(raw: object) -> str:
    """Why ``raw`` was refused (asserted, so an accepted or crashing value fails an assertion)."""
    try:
        parse_synonyms(raw)
    except ValueError as exc:
        return str(exc)
    except Exception as exc:  # anything but ValueError is a lost refusal
        raise AssertionError(f"refused with {type(exc).__name__}") from exc
    raise AssertionError(f"{raw!r} was accepted")


def test_the_fixture_maps_its_three_collections_and_the_minimap_comes_from_the_collision() -> None:
    got = suggest(_recorded("fixture"))
    assert dict(got.collections) == {
        "kcl": "KCL",
        "course": "Course",
        "skybox": "Skybox",
        "minimap": None,
    }
    assert [(n.level, n.code) for n in got.notes] == [("info", "MAPPING_MINIMAP_FROM_KCL")]


def test_the_working_copy_warns_about_everything_an_export_would_leave_out() -> None:
    got = suggest(_recorded("working-copy"))
    assert dict(got.collections) == {
        "kcl": "KCL",
        "course": "Course",
        "skybox": "Skybox",
        "minimap": None,
    }
    notes = {(n.code, n.part): n.message for n in got.notes}
    assert set(notes) == {
        ("MAPPING_HIDDEN", "kcl"),
        ("MAPPING_KCL_UNFLAGGED", "kcl"),
        ("MAPPING_HIDDEN", "course"),
        ("MAPPING_MINIMAP_FROM_KCL", "minimap"),
    }
    assert notes[("MAPPING_HIDDEN", "kcl")] == (
        "3 meshes in 'KCL' are hidden or cannot be selected and will not be exported."
    )
    assert notes[("MAPPING_KCL_UNFLAGGED", "kcl")] == (
        "3 meshes in 'KCL' have no KCL flag in their name and will be left out of the "
        "collision: rock, wall_1234, plain.001."
    )
    assert notes[("MAPPING_HIDDEN", "course")] == (
        "1 mesh in 'Course' is hidden or cannot be selected and will not be exported."
    )
    assert notes[("MAPPING_MINIMAP_FROM_KCL", "minimap")].startswith("No collection looks")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Course", "course"),
        ("COURSE_MODEL", "course model"),
        ("course-model.001", "course model"),
        ("  Sky  Box ", "sky box"),
        ("map.model.12", "map model 12"),
        ("KCL.001.002", "kcl 001"),
        ("CourseModel", "course model"),
        ("TrackKCL.001", "track kcl"),
        ("map2Model", "map2 model"),
    ],
)
def test_names_are_compared_without_case_separators_or_copy_suffix(
    name: str, expected: str
) -> None:
    assert normalized(name) == expected


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (("collision", "track", "sky", "map"), ("collision", "track", "sky", "map")),
        (
            ("Level_Collision", "Visual Model", "SkyDome", "Mini Map"),
            ("Level_Collision", "Visual Model", None, "Mini Map"),
        ),
        (
            ("kcl.001", "Course Model", "vrcorn", "map_model"),
            ("kcl.001", "Course Model", "vrcorn", "map_model"),
        ),
        (("Course KCL", "Track_Collision"), (None, None, None, None)),
    ],
)
def test_exact_names_then_names_containing_one_synonym(
    names: tuple[str, ...], expected: tuple[str | None, ...]
) -> None:
    got = suggest(_scene(*(_c(name) for name in names)))
    assert tuple(got.collections[p] for p in ("kcl", "course", "skybox", "minimap")) == expected


def test_an_exact_name_wins_over_one_that_only_contains_a_synonym_and_order_breaks_ties() -> None:
    got = suggest(_scene(_c("Old Course"), _c("Course"), _c("Model")))
    assert got.collections["course"] == "Course"  # "course" comes before "model"
    got = suggest(_scene(_c("Model"), _c("Track")))
    assert got.collections["course"] == "Model"
    got = suggest(_scene(_c("Main Track"), _c("Track Old")))
    assert got.collections["course"] == "Main Track"


def test_a_collection_serves_one_part_only() -> None:
    got = suggest(_scene(_c("KCL", 3, 3)))
    assert got.collections == {"kcl": "KCL", "course": None, "skybox": None, "minimap": None}
    assert ("MAPPING_NO_COURSE", "course") in _codes(got.notes)
    shared = parse_synonyms({"kcl": ["Strecke"], "course": ["Strecke"]})
    got = suggest(_scene(_c("Strecke", 2, 2)), shared)
    assert (got.collections["kcl"], got.collections["course"]) == ("Strecke", None)


def test_collision_by_flags_never_takes_a_collection_named_for_another_part() -> None:
    got = suggest(_scene(_c("Course", 3, 3), _c("Junk", 2, 1)))
    assert (got.collections["kcl"], got.collections["course"]) == ("Junk", "Course")
    # Track is named like the course model, so it is not the collision even though unused
    got = suggest(_scene(_c("Course"), _c("Track", 3, 3), _c("Junk", 2, 1)))
    assert (got.collections["kcl"], got.collections["course"]) == ("Junk", "Course")
    # a name with two parts' synonyms belongs to neither, so its flags count
    got = suggest(_scene(_c("Track", 3, 3), _c("Sky", 2, 2), _c("Course KCL", 4, 4)))
    assert (got.collections["kcl"], got.collections["course"]) == ("Course KCL", "Track")
    assert got.collections["skybox"] == "Sky"
    only_flags = suggest(_scene(_c("Stuff", 3, 3)))
    assert (only_flags.collections["kcl"], only_flags.collections["course"]) == ("Stuff", None)


def test_collision_falls_back_to_the_most_flagged_collection() -> None:
    scene = _scene(_c("Course", 4), _c("Walls", 3, 2), _c("Junk", 5, 3), _c("Floor", 3, 3))
    got = suggest(scene)
    assert got.collections["kcl"] == "Floor"  # 3 flagged like Junk, but none unflagged
    assert got.collections["course"] == "Course"
    assert ("MAPPING_KCL_FLAGS_OUTSIDE", "kcl") in _codes(got.notes)


def test_without_names_or_flags_the_collision_is_missing() -> None:
    got = suggest(_scene(_c("Course"), _c("Stuff")))
    assert got.collections["kcl"] is None
    note = _note(got.notes, "MAPPING_NO_KCL")
    assert note.level == "warning"
    assert note.message == (
        "No collision collection: none is named like 'kcl', 'collision' or 'col', and no mesh "
        "has a KCL flag in its name."
    )
    flagged_elsewhere = suggest(_scene(_c("Course"), flagged=2))
    note = _note(flagged_elsewhere.notes, "MAPPING_NO_KCL")
    assert "in no collection an export can select" in note.message


def test_a_collection_with_nothing_selectable_is_never_chosen_and_said_so() -> None:
    got = suggest(_scene(_c("KCL", 2, 2, visible=0), _c("Collision", 2, 2), _c("Course")))
    assert got.collections["kcl"] == "Collision"
    note = _note(got.notes, "MAPPING_NOT_SELECTABLE")
    assert (note.level, note.part) == ("warning", "kcl")
    assert note.message == (
        "'KCL' looks like the collision, but every mesh in it is hidden or cannot be selected, "
        "so an export would take nothing from it."
    )
    hidden_course = suggest(_scene(_c("Course", 1, visible=0), _c("Junk")))
    assert hidden_course.collections["course"] is None
    assert ("MAPPING_NOT_SELECTABLE", "course") in _codes(hidden_course.notes)
    unnamed = suggest(_scene(_c("Junk", 1, visible=0), _c("Course KCL", 1, visible=0)))
    assert "MAPPING_NOT_SELECTABLE" not in [n.code for n in unnamed.notes]


def test_missing_parts_have_their_own_notes() -> None:
    got = suggest(_scene())
    assert [(n.level, n.code, n.part) for n in got.notes] == [
        ("warning", "MAPPING_NO_KCL", "kcl"),
        ("warning", "MAPPING_NO_COURSE", "course"),
        ("info", "MAPPING_NO_SKYBOX", "skybox"),
        ("info", "MAPPING_MINIMAP_FROM_KCL", "minimap"),
    ]
    assert got.notes[1].message == (
        "No collection looks like the course model (named like 'course', 'course model' or "
        "'model'); choose one."
    )
    assert got.notes[2].message == (
        "No collection looks like the skybox; choose one, or give the skybox a file."
    )


def test_many_unflagged_meshes_are_named_up_to_five() -> None:
    scene = _scene(_c("KCL", 8, 1), _c("Course"))
    note = _note(suggest(scene).notes, "MAPPING_KCL_UNFLAGGED")
    assert note.message == (
        "7 meshes in 'KCL' have no KCL flag in their name and will be left out of the "
        "collision: KCL_mesh0, KCL_mesh1, KCL_mesh2, KCL_mesh3, KCL_mesh4 and 2 more."
    )
    one = _scene(_c("KCL", 2, 1), _c("Course"))
    note = _note(suggest(one).notes, "MAPPING_KCL_UNFLAGGED")
    assert note.message == (
        "1 mesh in 'KCL' has no KCL flag in its name and will be left out of the collision: "
        "KCL_mesh0."
    )
    exactly_five = _scene(_c("KCL", 5, 0), _c("Course"))
    note = _note(suggest(exactly_five).notes, "MAPPING_KCL_UNFLAGGED")
    assert note.message.endswith("KCL_mesh3, KCL_mesh4.")


def test_one_flagged_mesh_outside_is_counted_in_the_singular() -> None:
    note = _note(suggest(_scene(_c("KCL", 1, 1), flagged=2)).notes, "MAPPING_KCL_FLAGS_OUTSIDE")
    assert note.message == (
        "1 mesh with a KCL flag is outside 'KCL' and will not be in the collision."
    )


def test_the_users_own_names_are_tried_first() -> None:
    synonyms = parse_synonyms({"kcl": ["Kollision"], "course": ["Strecke"]})
    assert synonyms["kcl"] == ("Kollision", *DEFAULT_SYNONYMS["kcl"])
    again = parse_synonyms({"kcl": ["COLLISION", "Kollision", "kollision"]})
    assert again["kcl"] == ("COLLISION", "Kollision", "kcl", "col", "coll")
    [note] = [n for n in suggest(_scene(_c("Course")), again).notes if n.part == "kcl"]
    assert note.message.startswith(
        "No collision collection: none is named like 'COLLISION', 'Kollision' or 'kcl', and"
    )
    assert synonyms["skybox"] == DEFAULT_SYNONYMS["skybox"]
    got = suggest(_scene(_c("KCL"), _c("Kollision"), _c("Strecke"), _c("Course")), synonyms)
    assert (got.collections["kcl"], got.collections["course"]) == ("Kollision", "Strecke")
    assert parse_synonyms({}) == dict(DEFAULT_SYNONYMS)


def test_the_users_names_come_from_the_settings_file(tmp_path: Path) -> None:
    assert UserSettings().collection_synonyms() == DEFAULT_SYNONYMS
    path = tmp_path / "settings.json"
    save(UserSettings(other={COLLECTION_SYNONYMS: {"skybox": ["Himmel"]}}), path)
    synonyms = load(path).collection_synonyms()
    assert synonyms["skybox"] == ("Himmel", *DEFAULT_SYNONYMS["skybox"])
    assert synonyms["kcl"] == DEFAULT_SYNONYMS["kcl"]


@pytest.mark.parametrize(
    ("raw", "problem"),
    [
        (["kcl"], "must be a JSON object"),
        ({"collision": ["x"]}, "unknown part 'collision'"),
        ({"kcl": "Kollision"}, "the synonyms for kcl must be a list of names"),
        ({"kcl": ["ok", 3]}, "the synonyms for kcl must be names that are not blank"),
        ({"kcl": ["ok", " _ "]}, "the synonyms for kcl must be names that are not blank"),
    ],
)
def test_bad_synonyms_are_refused(raw: object, problem: str) -> None:
    assert problem in _refused(raw)
