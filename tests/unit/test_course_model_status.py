"""P7-T05b2: the course model's status names the tools of the backend the build would choose
(``components.status`` with ``pipelines.backends.chosen_backend``), and its optional tools
only as what the model is made without."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from blender_export_fake import changed, project

from ctstudio.cli.status import render
from ctstudio.core.components.state import load_state
from ctstudio.core.components.status import ComponentStatus, State, evaluate
from ctstudio.core.project.manifest import Manifest

NOT_FOUND = "which was not found (see the Tools page)"
MATERIALS = "material settings (see-through, sides) are not applied"
NEVER = "course_model.brres has not been made yet"


@dataclass(frozen=True)
class Project:
    root: Path
    manifest: Manifest


def course(root: Path, tools: set[str], backend: str = "default") -> ComponentStatus:
    manifest = changed(project(root), course_model={"backend": backend})
    return evaluate(Project(root, manifest), frozenset(tools), load_state(root))["course_model"]


def needs(name: str) -> str:
    return f"needs {name}, {NOT_FOUND}"


FIVE = {"blender", "rszst", "abmatt", "wimgt", "wszst"}
IMAGE, SZS = "Wiimms Image Tool", "Wiimms SZS Tool"


@pytest.mark.parametrize(
    ("tools", "backend", "state", "reasons"),
    [
        (FIVE, "default", State.MISSING, ()),  # the RiiStudio route, ABMatt too
        # RiiStudio CLI without ABMatt: it builds, without material settings
        (FIVE - {"abmatt"}, "default", State.MISSING, (f"without ABMatt, {MATERIALS}",)),
        # the texture tools are needed: a texture it cannot re-encode stops the build
        (
            {"blender", "rszst"},
            "default",
            State.ERROR,
            (needs(IMAGE), needs(SZS), f"without ABMatt, {MATERIALS}"),
        ),
        # a required tool missing is a blocker, never also a "without" note
        ({"blender", "rszst", "abmatt"}, "default", State.ERROR, (needs(IMAGE), needs(SZS))),
        # the ABMatt route complete: no RiiStudio CLI error
        (FIVE - {"rszst"}, "default", State.MISSING, ()),
        (FIVE - {"rszst", "wszst"}, "default", State.ERROR, (needs(SZS),)),
        # nothing found: the ABMatt route's tools are named
        (
            set[str](),
            "default",
            State.ERROR,
            (needs("Blender"), needs("ABMatt"), needs(IMAGE), needs(SZS)),
        ),
        # a named backend is the one needed, whatever else is there
        (FIVE - {"rszst"}, "rszst", State.ERROR, (needs("RiiStudio CLI"),)),
        ({"blender", "rszst", "abmatt"}, "abmatt", State.ERROR, (needs(IMAGE), needs(SZS))),
        (FIVE, "abmatt", State.MISSING, ()),
    ],
)
def test_the_chosen_backends_tools(
    tmp_path: Path, tools: set[str], backend: str, state: State, reasons: tuple[str, ...]
) -> None:
    assert course(tmp_path, tools, backend) == ComponentStatus(state, (NEVER, *reasons))


def test_the_status_text(tmp_path: Path) -> None:
    manifest = changed(project(tmp_path), course_model={"backend": "default"})
    found = frozenset(FIVE - {"abmatt"})
    statuses = evaluate(Project(tmp_path, manifest), found, load_state(tmp_path))
    text = render(tmp_path, manifest, statuses)
    lines = text.splitlines()
    at = next(i for i, line in enumerate(lines) if "Course model" in line)
    assert lines[at + 1 : at + 3] == [f"        {NEVER}", f"        without ABMatt, {MATERIALS}"]


def test_a_skybox_from_blender_needs_the_course_model_s_tool(tmp_path: Path) -> None:
    """The skybox in auto mode is built by the course model's backend (P7-T09)."""
    manifest = changed(project(tmp_path), course_model={"backend": "default"})
    found = frozenset(FIVE - {"rszst"})
    statuses = evaluate(Project(tmp_path, manifest), found, load_state(tmp_path))
    assert statuses["course_model"].state is State.MISSING
    assert statuses["skybox"] == ComponentStatus(
        State.MISSING, ("vrcorn_model.brres has not been made yet",)
    )
    named = changed(project(tmp_path), course_model={"backend": "rszst"})
    statuses = evaluate(Project(tmp_path, named), found, load_state(tmp_path))
    assert statuses["skybox"] == ComponentStatus(
        State.ERROR, ("vrcorn_model.brres has not been made yet", needs("RiiStudio CLI"))
    )
    statuses = evaluate(Project(tmp_path, manifest), frozenset(FIVE - {"blender"}))
    assert statuses["skybox"].state is State.ERROR
    assert needs("Blender") in statuses["skybox"].reasons
    none = changed(manifest, collections={"skybox": ""})  # "(none)" in the mapping window
    statuses = evaluate(Project(tmp_path, none), FIVE, load_state(tmp_path))
    assert statuses["skybox"] == ComponentStatus(
        State.ERROR,
        ("vrcorn_model.brres has not been made yet", "no Blender collection is chosen for it"),
    )
    template = changed(none, skybox={"mode": "template"})  # copied, not from Blender
    statuses = evaluate(Project(tmp_path, template), FIVE, load_state(tmp_path))
    assert "no Blender collection is chosen for it" not in statuses["skybox"].reasons
    assert "no Blender collection is chosen for it" not in statuses["course_model"].reasons
