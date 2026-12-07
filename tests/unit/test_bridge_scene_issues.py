"""P6-T04b: the scene checks of a finished export become Issues, over recorded real runs.

``manifest-unflagged``, ``manifest-too-big``, ``manifest-course-checks``,
``manifest-rotated-ring`` and ``manifest-slots`` are what real Blender 5.2 measured on the
broken fixtures (``scripts/fixtures/make_broken_blends.py``,
recorded by ``scripts/record_bridge_failures.py``); more names are made by hand.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from bridge_issue_recordings import PARTS, SOURCE, manifest

from ctstudio.core.bridge.issues import run_issues
from ctstudio.core.bridge.result import ExportManifest, ExportResult
from ctstudio.core.bridge.scene_checks import FarObject, SceneChecks
from ctstudio.core.bridge.scene_issues import scene_issues
from ctstudio.core.validation.issues import Issue

NO_MATERIAL_HINT = (
    "In Blender, select those faces in Edit Mode and assign them a material with an image "
    "texture, then build again."
)


def found(result: ExportResult) -> list[Issue]:
    try:
        return scene_issues(result, PARTS.get(result.file, SOURCE), SOURCE)
    except Exception as exc:  # a crash of the mapping is a failed assertion
        raise AssertionError(f"the mapping raised {exc!r}") from exc


def checked(name: str) -> ExportResult:
    return manifest(name).exports[0]


def test_meshes_of_the_collision_collection_without_a_flag_warn() -> None:
    assert found(checked("unflagged")) == [
        Issue(
            "warning",
            "kcl",
            "BLENDER_KCL_UNFLAGGED",
            "The collision leaves out 1 mesh of its collection because its name has no KCL "
            "flag: rock.",
            "In Blender, add a KCL flag to each name (like _F0000 in road_F0000), or move the "
            "mesh out of the collision collection if karts should not touch it, then build "
            "again.",
            SOURCE,
        )
    ]


def test_objects_beyond_the_coordinate_limit_warn() -> None:
    assert found(checked("too-big")) == [
        Issue(
            "warning",
            "kcl",
            "BLENDER_TOO_BIG",
            "The collision reaches past the 131071 game units the game allows from the centre "
            "on each axis: far_F0000 (153400 on Blender's X axis). Items may misbehave out there.",
            "In Blender, move these objects closer to the centre of the scene, or scale the "
            "whole track down, then build again.",
            SOURCE,
        )
    ]


def test_course_model_problems_are_each_named_with_what_to_do_in_blender() -> None:
    assert found(checked("course-checks")) == [
        Issue(
            "warning",
            "course_model",
            "BLENDER_NO_MATERIAL",
            "1 mesh of the course model has faces without a material, so they are exported "
            "plain, without a texture: course_bare.",
            NO_MATERIAL_HINT,
            SOURCE,
        ),
        Issue(
            "error",
            "course_model",
            "BLENDER_IMAGE_MISSING",
            "The course model uses 1 image Blender cannot find on disk: grass.png. The exported "
            "model still names it, so building the course model from it fails.",
            "In Blender, use File > External Data > Find Missing Files, or pick each image's "
            "file again in the Image Editor (Image > Replace), then save the .blend and build "
            "again.",
            SOURCE,
        ),
        Issue(
            "warning",
            "course_model",
            "BLENDER_IMAGE_UNSAVED",
            "The course model uses 1 image that exists only inside Blender and was never saved "
            "as a file: painted. The export gets Blender's plain generated image; paint on it "
            "is lost when the .blend is closed.",
            "In Blender, open each image in the Image Editor and use Image > Save As to save it "
            "next to the .blend, then save the .blend and build again.",
            SOURCE,
        ),
        Issue(
            "warning",
            "course_model",
            "BLENDER_IMAGE_PACKED",
            "The course model uses 1 packed image that also exists as a file on disk: "
            "water.png. The export copies the file on disk, not the packed image, and the file "
            "may be older.",
            "In Blender, use File > External Data > Unpack Resources and choose to write the "
            "files to the current folder, then save the .blend and build again.",
            SOURCE,
        ),
    ]


def test_a_ring_whose_turned_box_reaches_far_but_whose_vertices_do_not_is_fine() -> None:
    assert found(checked("rotated-ring")) == []


def test_only_faces_on_an_empty_slot_count_not_unused_slots_or_meshes_without_faces() -> None:
    assert found(checked("slots")) == [
        Issue(
            "warning",
            "course_model",
            "BLENDER_NO_MATERIAL",
            "1 mesh of the course model has faces without a material, so they are exported "
            "plain, without a texture: course_patch.",
            NO_MATERIAL_HINT,
            SOURCE,
        )
    ]


def test_checks_that_could_not_be_made_warn_and_say_why() -> None:
    reason = "ReferenceError: StructRNA of type Mesh has been removed"
    assert found(_with(SceneChecks(unchecked=reason))) == [
        Issue(
            "warning",
            "course_model",
            "BLENDER_CHECK_FAILED",
            f"CT Studio could not check the course model for problems in the .blend: {reason}. "
            "The export itself finished.",
            "Nothing needs changing in Blender for this. If it keeps happening, report it with "
            "the Blender log (.ctstudio/logs/blender_export.log).",
            SOURCE,
        )
    ]


def _with(checks: SceneChecks) -> ExportResult:
    return replace(checked("course-checks"), checks=checks)


@pytest.mark.parametrize(
    ("checks", "said"),
    [
        (SceneChecks(unflagged=("a", "b")),
         "leaves out 2 meshes of its collection because their names"),
        (SceneChecks(no_material=("a", "b")),
         "2 meshes of the course model have faces without a material, so they"),
        (SceneChecks(images_missing=("a", "b")),
         "uses 2 images Blender cannot find on disk: a, b. The exported model still names them"),
        (SceneChecks(images_unsaved=("a", "b")),
         "uses 2 images that exist only inside Blender and were"),
        (SceneChecks(images_packed=("a", "b")),
         "uses 2 packed images that also exist as files on disk: a, b. The export copies the "
         "files on disk, not the packed images, and the files may be older."),
    ],
)  # fmt: skip
def test_several_names_are_counted_in_the_plural(checks: SceneChecks, said: str) -> None:
    [issue] = found(_with(checks))
    assert said in issue.message


def test_a_long_list_names_five_and_counts_the_rest() -> None:
    [issue] = found(_with(SceneChecks(unflagged=tuple(f"m{n}" for n in range(8)))))
    assert issue.message.endswith(": m0, m1, m2, m3, m4 and 3 more.")


def test_each_axis_an_object_reaches_too_far_on_is_named() -> None:
    far = (FarObject("a_F0000", "x", 140000.2), FarObject("b_F0000", "z", 131071.01))
    [issue] = found(replace(checked("too-big"), checks=SceneChecks(far=far)))
    assert ": a_F0000 (140001 on Blender's X axis), b_F0000 (131072 on Blender's Z axis)." in (
        issue.message
    )  # rounded up: a reach just past the limit never reads as the limit itself


def test_an_export_no_part_makes_is_named_by_its_file() -> None:
    result = replace(checked("unflagged"), file="other.kcl")
    [issue] = found(result)
    assert issue.component == SOURCE
    assert issue.message.startswith("The other.kcl export leaves out 1 mesh")


def test_an_export_without_checks_gives_none() -> None:
    assert found(ExportResult("kcl", "course.kcl", 1, 1, 0.1)) == []


def test_the_issues_of_one_export_come_in_a_fixed_order() -> None:
    every = SceneChecks(
        unchecked="why",
        unflagged=("u",),
        far=(FarObject("f_F0000", "y", 200000.0),),
        no_material=("n",),
        images_missing=("m",),
        images_unsaved=("s",),
        images_packed=("p",),
    )
    assert [i.code for i in found(_with(every))] == [
        "BLENDER_CHECK_FAILED",
        "BLENDER_KCL_UNFLAGGED",
        "BLENDER_TOO_BIG",
        "BLENDER_NO_MATERIAL",
        "BLENDER_IMAGE_MISSING",
        "BLENDER_IMAGE_UNSAVED",
        "BLENDER_IMAGE_PACKED",
    ]


def test_a_finished_runs_issues_include_each_exports_scene_checks() -> None:
    made: ExportManifest = manifest("course-checks")
    codes = [i.code for i in run_issues(made, parts=PARTS, source=SOURCE)]
    assert codes == [
        "BLENDER_NO_MATERIAL",
        "BLENDER_IMAGE_MISSING",
        "BLENDER_IMAGE_UNSAVED",
        "BLENDER_IMAGE_PACKED",
    ]
    too_big = run_issues(manifest("too-big"), parts=PARTS, source=SOURCE)
    assert [(i.severity, i.code) for i in too_big] == [("warning", "BLENDER_TOO_BIG")]
