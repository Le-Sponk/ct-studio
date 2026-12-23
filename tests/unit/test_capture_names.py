"""P7-T07a: names capture cannot keep apart (a name in two models, names differing only
in capital letters), so it refuses with a plain reason; same fakes as ``test_capture``."""

from __future__ import annotations

import pytest
from test_capture import EDITED, RSZST, FakeRszst, material, model, project, refused, rszst

from ctstudio.core.build.course_model_step import BUILT_DIR
from ctstudio.core.components.capture import Capture, capture_edit
from ctstudio.core.project.project import Project

pytestmark = pytest.mark.timeout(30)
FIXTURES = (project, rszst)


def test_a_name_in_two_models_is_refused(project: Project, rszst: FakeRszst) -> None:
    def two(cull: str) -> dict[str, object]:
        return {
            "models": [
                {"name": "course", "materials": [material("road")]},
                {"name": "other", "materials": [material("road", cullMode=cull)]},
            ]
        }

    rszst.models[(project.root / BUILT_DIR / "course_model.brres").read_bytes()] = two("Back")
    rszst.models[EDITED] = {
        "models": [
            {"name": "course", "materials": [material("road", xlu=True)]},
            {"name": "other", "materials": [material("road", cullMode="None")]},
        ]
    }
    error = refused(project)
    assert error.user_message == (
        "The course model has more than one material named road, so CT Studio cannot tell "
        "which one you changed, and the course model was not captured."
    )
    assert error.hint is not None and "(or remove the extra model in the editor)" in error.hint


def test_a_name_in_two_models_is_refused_when_only_its_second_changed(
    project: Project, rszst: FakeRszst
) -> None:
    def two(cull: str) -> dict[str, object]:
        return {
            "models": [
                {"name": "course", "materials": [material("road")]},
                {"name": "other", "materials": [material("road", cullMode=cull)]},
            ]
        }

    rszst.models[(project.root / BUILT_DIR / "course_model.brres").read_bytes()] = two("Back")
    rszst.models[EDITED] = two("None")
    for options in ({}, {"materials": ("road",)}):
        message = refused(project, **options).user_message
        assert message.startswith("The course model has more than one material named road"), (
            options,
            message,
        )


def test_only_the_clashing_group_of_the_kept_material_is_named(
    project: Project, rszst: FakeRszst
) -> None:
    rszst.models[(project.root / BUILT_DIR / "course_model.brres").read_bytes()] = model(
        material("Fence"), material("fence"), material("ROAD"), material("Road"), material("road")
    )
    rszst.models[EDITED] = model(
        material("Fence"),
        material("fence"),
        material("ROAD"),
        material("Road"),
        material("road", cullMode="None"),
    )
    assert refused(project).user_message.startswith(
        "The material names ROAD, Road and road differ only in capital letters,"
    )


def test_names_differing_only_in_capitals_are_refused(project: Project, rszst: FakeRszst) -> None:
    rszst.models[(project.root / BUILT_DIR / "course_model.brres").read_bytes()] = model(
        material("Road"), material("road")
    )
    rszst.models[EDITED] = model(material("Road"), material("road", cullMode="None"))
    error = refused(project)
    assert error.user_message == (
        "The material names Road and road differ only in capital letters, so their edits "
        "cannot be kept apart, and the course model was not captured."
    )
    rszst.models[EDITED] = model(material("Road"), material("road"), material("x"))
    rszst.models[EDITED]["models"][0]["materials"][0]["cullMode"] = "None"  # type: ignore[index]
    assert refused(project).user_message.startswith("The material names Road and road")


def test_a_clash_among_unchanged_names_does_not_stop_others(
    project: Project, rszst: FakeRszst
) -> None:
    rszst.models[(project.root / BUILT_DIR / "course_model.brres").read_bytes()] = model(
        material("Road"), material("road"), material("fence")
    )
    rszst.models[EDITED] = model(material("Road"), material("road"), material("fence", xlu=True))
    try:
        result: object = capture_edit(project, RSZST)
    except Exception as exc:  # a refusal is a wrong answer here
        result = exc
    assert isinstance(result, Capture), repr(result)
    assert [c.material for c in result.kept] == ["fence"]


def test_a_doubled_name_that_did_not_change_does_not_stop_others(
    project: Project, rszst: FakeRszst
) -> None:
    def two(fence: dict[str, object]) -> dict[str, object]:
        return {
            "models": [
                {"name": "course", "materials": [material("road"), fence]},
                {"name": "other", "materials": [material("road")]},
            ]
        }

    rszst.models[(project.root / BUILT_DIR / "course_model.brres").read_bytes()] = two(
        material("fence")
    )
    rszst.models[EDITED] = two(material("fence", xlu=True))
    try:
        result: object = capture_edit(project, RSZST)
    except Exception as exc:  # a refusal is a wrong answer here
        result = exc
    assert isinstance(result, Capture), repr(result)
    assert [c.material for c in result.kept] == ["fence"]
