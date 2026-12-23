"""P7-T07a: Keep & capture keeps the course model's outside material edits (core).

ARCHITECTURE §8 choice 1. The course model CT Studio built (``made``, with the build's kept
copy in ``.ctstudio/built/``) was edited elsewhere (``edit``). ``capture_edit`` compares the
two through rszst ``brres-to-json`` and keeps the changed materials' presets from rszst
``dump-presets`` in ``overrides/captured/course_model/``. Both tools are replaced here by
fakes that read the JSON a test assigns to each model's bytes; the real tools run in
``tests/integration/test_capture_real.py``. All models are synthetic.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest
from edited_helpers import edit, everything, made, stage, write
from test_magic import brres

from ctstudio.core.build.course_model_step import BUILT_DIR
from ctstudio.core.components import capture as capture_module
from ctstudio.core.components.capture import RECORD, SUMMARY, capture_edit
from ctstudio.core.errors import ProjectError
from ctstudio.core.project import manifest_io
from ctstudio.core.project.project import Project
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.riistudio import RiiStudioError

pytestmark = pytest.mark.timeout(30)

RSZST = ToolLocation(Path("rszst.exe"), "5.11.5", "setting", "direct")
FOLDER = "overrides/captured/course_model"
EDITED = brres(0x90)  # what edited_helpers.edit writes for the course model


def material(name: str, **changed: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": name,
        "id": 0,
        "cullMode": "Back",
        "xlu": False,
        "flag": 0,
        "chanData": [1],
        "samplers": [{"mMinFilter": "lin_mip_lin"}],
    }
    return {**base, **changed}


def model(*materials: dict[str, object], srts: list[object] | None = None) -> dict[str, object]:
    return {"models": [{"name": "course", "materials": list(materials)}], "srts": srts or []}


BUILT = model(material("fence"), material("grass"), material("road"))
SAVED = model(  # an ABMatt-like save: every material's lighting colours change
    material("fence", xlu=True, flag=2147483648, chanData=[2], samplers=[{"mMinFilter": "Linear"}]),
    material("grass", chanData=[2]),
    material("road", cullMode="None", chanData=[2]),
)


class FakeRszst:
    """``brres_to_json`` and ``dump_presets`` answering from the JSON set for each model."""

    def __init__(self, models: Mapping[bytes, Mapping[str, object]]) -> None:
        self.models = dict(models)
        self.unreadable: set[bytes] = set()
        self.no_preset: set[str] = set()
        self.executables: list[Path | None] = []

    def brres_to_json(
        self, brres_path: Path, destination: Path, *, executable: Path | None, cancel: object
    ) -> tuple[Path, Path]:
        self.executables.append(executable)
        data = brres_path.read_bytes()
        if data in self.unreadable:
            raise RiiStudioError(brres_path, "rszst exited 0 but wrote no JSON", exit_code=0)
        destination.write_text(json.dumps(self.models[data]), encoding="utf-8")
        sidecar = destination.with_suffix(".bin")
        sidecar.write_bytes(b"BIN")
        return destination, sidecar

    def dump_presets(
        self, brres_path: Path, folder: Path, *, executable: Path | None, cancel: object
    ) -> list[Path]:
        data = self.models[brres_path.read_bytes()]
        folder.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for model_entry in data["models"]:  # type: ignore[union-attr]
            for entry in model_entry["materials"]:  # type: ignore[index]
                name = entry["name"]  # type: ignore[index]
                if name in self.no_preset:
                    continue
                path = folder / f"{name}.rspreset"
                path.write_bytes(f"preset {json.dumps(entry, sort_keys=True)}".encode())
                written.append(path)
        return written


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    with Project.create(tmp_path / "Pistë 日本", "T") as opened:
        yield opened


@pytest.fixture
def rszst(monkeypatch: pytest.MonkeyPatch, project: Project) -> FakeRszst:
    made(project, "course_model")
    built = (stage(project) / "course_model.brres").read_bytes()
    write(project.root / BUILT_DIR / "course_model.brres", built)
    fake = FakeRszst({built: BUILT, EDITED: SAVED})
    monkeypatch.setattr(capture_module, "brres_to_json", fake.brres_to_json)
    monkeypatch.setattr(capture_module, "dump_presets", fake.dump_presets)
    edit(project, "course_model")
    return fake


def preset(name: str, data: Mapping[str, object] = SAVED) -> bytes:
    entries = data["models"][0]["materials"]  # type: ignore[index]
    entry = next(e for e in entries if e["name"] == name)  # type: ignore[index, union-attr]
    return f"preset {json.dumps(entry, sort_keys=True)}".encode()


def files(project: Project) -> dict[str, bytes]:
    folder = project.root / FOLDER
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir())} if folder.exists() else {}


def refused(project: Project, **options: object) -> ProjectError:
    before = everything(project)
    error: BaseException | None = None
    try:
        capture_edit(project, RSZST, **options)  # type: ignore[arg-type]
    except Exception as exc:  # a crash of another type is a wrong answer, not an error node
        error = exc
    assert isinstance(error, ProjectError), f"not refused with an explanation: {error!r}"
    assert everything(project) == before, "nothing may change"
    assert [p.name for p in (project.root / ".ctstudio").iterdir() if p.name.startswith(".")] == []
    return error


def test_the_changed_materials_are_kept_with_what_changed(
    project: Project, rszst: FakeRszst
) -> None:
    edited_before = (stage(project) / "course_model.brres").read_bytes()
    cancel = CancelToken()
    result = capture_edit(project, RSZST, cancel=cancel)
    assert [c.material for c in result.kept] == ["fence", "road"]
    assert [c.material for c in result.left] == ["grass"], "lighting colours only"
    assert result.added == ()
    assert result.folder == project.root / FOLDER
    kept = files(project)
    assert sorted(kept) == ["CAPTURED.txt", "captured.json", "fence.rspreset", "road.rspreset"]
    assert (kept["fence.rspreset"], kept["road.rspreset"]) == (preset("fence"), preset("road"))
    record = json.loads(kept[RECORD])
    assert record["format"] == 1
    assert {n: e["changed"] for n, e in record["materials"].items()} == {
        "fence": ["chanData", "flag", "samplers", "xlu"],
        "road": ["chanData", "cullMode"],
    }
    text = kept[SUMMARY].decode()
    assert "fence: lighting colours, material flags, texture filtering and wrapping, " in text
    assert "translucency (captured " in text
    assert "road: lighting colours, which faces are drawn (captured " in text
    assert "grass" not in text
    assert (stage(project) / "course_model.brres").read_bytes() == edited_before, "left as is"
    assert rszst.executables == [Path("rszst.exe")] * 2
    assert [p.name for p in (project.root / ".ctstudio").iterdir() if p.name.startswith(".")] == []


def test_a_work_folder_left_by_a_killed_capture_is_removed(
    project: Project, rszst: FakeRszst
) -> None:
    left = write(project.root / ".ctstudio" / ".capture-old" / "built.json", b"{}")
    capture_edit(project, RSZST)
    assert not left.parent.exists()


def test_a_named_lighting_only_material_is_kept_too(project: Project, rszst: FakeRszst) -> None:
    result = capture_edit(project, RSZST, materials=["grass"])
    assert [c.material for c in result.kept] == ["fence", "grass", "road"]
    assert result.left == ()
    assert files(project)["grass.rspreset"] == preset("grass")


def test_materials_only_in_the_edit_are_named(project: Project, rszst: FakeRszst) -> None:
    renamed = model(material("fence"), material("grass"), material("road2", cullMode="None"))
    rszst.models[EDITED] = model(*renamed["models"][0]["materials"], material("road", xlu=True))  # type: ignore[index]
    result = capture_edit(project, RSZST)
    assert result.added == ("road2",)
    assert [c.material for c in result.kept] == ["road"]


def test_only_lighting_changes_capture_nothing(project: Project, rszst: FakeRszst) -> None:
    rszst.models[EDITED] = model(
        material("fence", chanData=[2]), material("grass", chanData=[2]), material("road")
    )
    error = refused(project)
    assert error.user_message == (
        "No material of the course model was changed (only the lighting colours of fence, "
        "grass), so the course model was not captured."
    )
    assert error.hint is not None and "ctstudio capture --material NAME" in error.hint


def test_no_change_at_all_captures_nothing(project: Project, rszst: FakeRszst) -> None:
    rszst.models[EDITED] = BUILT
    error = refused(project)
    assert error.user_message == (
        "No material of the course model was changed, so the course model was not captured."
    )


def test_a_named_material_the_edit_did_not_change_is_refused(
    project: Project, rszst: FakeRszst
) -> None:
    error = refused(project, materials=["grass", "sky", "water"])
    assert error.user_message == (
        "sky, water were not changed in the edited model, so the course model was not captured."
    )
    one = refused(project, materials=["sky"])
    assert one.user_message.startswith("sky was not changed in the edited model")


@pytest.mark.parametrize("which", ["built", "edited"])
def test_a_model_rszst_cannot_read_is_refused(
    project: Project, rszst: FakeRszst, which: str
) -> None:
    data = (project.root / BUILT_DIR / "course_model.brres").read_bytes()
    rszst.unreadable.add(data if which == "built" else EDITED)
    error = refused(project)
    assert error.user_message == (
        f"RiiStudio CLI could not read the {which} course model, so the course model was "
        "not captured."
    )
    assert error.hint is not None and error.hint.startswith("Your edit was not touched.")
    assert error.details is not None and "wrote no JSON" in error.details


def test_a_missing_preset_is_refused(project: Project, rszst: FakeRszst) -> None:
    rszst.no_preset.add("road")
    error = refused(project)
    assert error.user_message == (
        "RiiStudio CLI wrote no preset for road, so the course model was not captured."
    )


@pytest.mark.parametrize("copy", ["missing", "different"])
def test_without_the_built_copy_nothing_is_compared(
    project: Project, rszst: FakeRszst, copy: str
) -> None:
    built = project.root / BUILT_DIR / "course_model.brres"
    if copy == "missing":
        built.unlink()
    else:
        built.write_bytes(brres(0x70))  # an older build's copy: the comparison would lie
    error = refused(project)
    assert error.user_message == (
        "CT Studio has no copy of the course model it last built, so it cannot tell what you "
        "changed, and the course model was not captured."
    )
    assert error.hint is not None and error.hint.startswith("Your edit was not touched.")


def test_a_project_using_abmatt_is_refused(project: Project, rszst: FakeRszst) -> None:
    text = project.manifest_path.read_text(encoding="utf-8")
    assert text.count('backend = "default"') == 1
    project.manifest_path.write_text(
        text.replace('backend = "default"', 'backend = "abmatt"'), encoding="utf-8"
    )
    project.manifest = manifest_io.load(project.manifest_path)
    assert project.manifest.components.course_model.backend == "abmatt"
    error = refused(project)
    assert "makes its course model with ABMatt, which cannot reapply captured edits" in (
        error.user_message
    )


def test_an_unedited_model_is_refused_like_lock_and_discard(project: Project) -> None:
    made(project, "course_model")
    error = refused(project)
    assert error.user_message == (
        "The Course model was not changed outside CT Studio, so it was not captured."
    )


def test_a_wine_rszst_is_left_to_the_adapter(project: Project, rszst: FakeRszst) -> None:
    capture_edit(project, ToolLocation(Path("rszst.exe"), None, "managed", "wine"))
    assert rszst.executables == [None, None]


def test_a_last_build_made_by_abmatt_is_refused(project: Project, rszst: FakeRszst) -> None:
    """P7-GATE review: backend "default" built with ABMatt (no direct RiiStudio CLI)."""
    assert project.manifest.components.course_model.backend == "default"
    write(project.root / BUILT_DIR / "course_model.backend", b"abmatt")
    error = refused(project)
    assert error.user_message == (
        "The last build made the course model with ABMatt, because RiiStudio CLI could not run "
        "directly, and ABMatt cannot reapply captured edits, so the course model was not captured."
    )
    assert error.hint is not None and error.hint.startswith("Your edit was not touched. Set up")
    write(project.root / BUILT_DIR / "course_model.backend", b"rszst")
    capture_edit(project, RSZST)  # a model RiiStudio CLI made is captured
