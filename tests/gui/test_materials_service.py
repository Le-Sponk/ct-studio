"""P7-T04d1: the Materials window's data on disk (``gui/materials_service.py``).

Materials come from the DAE the course model's last Blender export wrote, with the alpha
class of the pictures it wrote beside it; saving goes through Project details' stale-input
checks. Synthetic projects and generated pictures only; no external tools.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from textures_helpers import course_project

from ctstudio.core.build import blender_export
from ctstudio.core.errors import ProjectError
from ctstudio.core.materials.overrides import set_material
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.project import Project
from ctstudio.core.textures.analyze import TextureAnalyzer
from ctstudio.gui import materials_service as service_module
from ctstudio.gui.materials_service import (
    DAMAGED,
    MANUAL,
    NO_EXPORT,
    MaterialsService,
    MaterialsSnapshot,
)

pytestmark = pytest.mark.timeout(60)

DAE = """<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<library_images>
<image id="road-img"><init_from>road.png</init_from></image>
<image id="glass-img"><init_from>glass.png</init_from></image>
<image id="fence-img"><init_from>fence.png</init_from></image>
</library_images>
<library_effects>
<effect id="road-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>road-img</init_from></surface></newparam></profile_COMMON></effect>
<effect id="glass-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>glass-img</init_from></surface></newparam></profile_COMMON></effect>
<effect id="fence-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>fence-img</init_from></surface></newparam></profile_COMMON></effect>
</library_effects>
<library_materials>
<material id="Road_Main" name="Road Main"><instance_effect url="#road-fx"/></material>
<material id="window" name="window"><instance_effect url="#glass-fx"/></material>
<material id="fence" name="fence"><instance_effect url="#fence-fx"/></material>
</library_materials>
</COLLADA>
"""


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    with course_project(tmp_path, ("road.png", "glass.png", "fence.png")) as opened:
        (opened.root / ".ctstudio" / "exports" / "course.dae").write_text(DAE, encoding="utf-8")
        yield opened


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def loaded(project: Project, service: MaterialsService | None = None) -> MaterialsSnapshot:
    result = outcome(lambda: (service or MaterialsService()).load(project))
    assert isinstance(result, MaterialsSnapshot), result
    return result


def with_materials(project: Project, materials: dict[str, MaterialOverride]) -> None:
    course = replace(project.manifest.components.course_model, materials=materials)
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))


def test_load_lists_the_materials_with_their_rules(project: Project) -> None:
    snapshot = loaded(project)
    assert snapshot.note is None
    assert [(m.name, m.id, m.textures) for m in snapshot.materials] == [
        ("Road Main", "Road_Main", ("road.png",)),
        ("window", "window", ("glass.png",)),
        ("fence", "fence", ("fence.png",)),
    ]
    assert snapshot.alpha == {"road.png": "none", "glass.png": "translucent", "fence.png": "none"}
    road, window, fence = snapshot.rules()
    assert (road.name, road.transparency, road.transparency_source) == (
        "Road Main",
        "opaque",
        "textures",
    )
    assert (window.transparency, window.transparency_source) == ("translucent", "textures")
    assert window.hints and not road.hints
    assert (fence.cull, fence.cull_source, fence.wrap_u, fence.wrap_u_source) == (
        "front",
        "default",
        "repeat",
        "default",
    )
    assert not any(rule.captured for rule in snapshot.rules())
    assert snapshot.overrides == {} and snapshot.unknown() == ()


def test_load_uses_the_given_analyzer(project: Project) -> None:
    seen: list[tuple[str, ...]] = []

    class Counting(TextureAnalyzer):
        def analyze_all(self, paths, *, workers=None):  # type: ignore[no-untyped-def]
            seen.append(tuple(p.name for p in paths))
            return super().analyze_all(paths, workers=workers)

    loaded(project, MaterialsService(Counting()))
    assert seen == [("road.png", "glass.png", "fence.png")]


def test_an_unreadable_picture_has_no_alpha_class(tmp_path: Path) -> None:
    with course_project(tmp_path, ("road.png", "broken.png")) as opened:
        dae = DAE.replace("glass.png", "broken.png")
        (opened.root / ".ctstudio" / "exports" / "course.dae").write_text(dae, encoding="utf-8")
        snapshot = loaded(opened)
    assert snapshot.alpha == {"road.png": "none"}
    _, window, _ = snapshot.rules()
    assert window.unread == ("broken.png",)
    assert (window.transparency, window.transparency_source) == ("opaque", "default")


def test_saved_overrides_and_unknown_ones(project: Project) -> None:
    with_materials(
        project,
        {
            "fence": MaterialOverride(wrap_u="clamp", wrap_v="clamp"),
            "gone": MaterialOverride(cull="none"),
            "Road_Main": MaterialOverride(cull="back"),  # the id: counts, no material is named so
        },
    )
    snapshot = loaded(project)
    road, _, fence = snapshot.rules()
    assert (road.cull, road.cull_source) == ("back", "yours")
    assert (fence.wrap_u, fence.wrap_v, fence.wrap_u_source) == ("clamp", "clamp", "yours")
    assert snapshot.unknown() == ("gone",)
    assert snapshot.unknown({}) == ()


def test_rules_with_unsaved_overrides(project: Project) -> None:
    snapshot = loaded(project)
    window = snapshot.materials[1]
    edited = set_material(
        snapshot.overrides, window, snapshot.materials, transparency="cutout", cull="none"
    )
    _, window, _ = snapshot.rules(edited)
    assert (window.transparency, window.cull) == ("cutout", "none")
    assert snapshot.rules()[1].transparency == "translucent" and snapshot.overrides == {}
    assert snapshot.unknown({**edited, "old": MaterialOverride(cull="back")}) == ("old",)


def test_before_the_first_export(tmp_path: Path) -> None:
    with Project.create(tmp_path / "Leer", "Leer") as opened:
        snapshot = loaded(opened)
    assert (snapshot.materials, snapshot.alpha, snapshot.note) == ((), {}, NO_EXPORT)
    assert snapshot.rules() == () and snapshot.unknown() == ()


def test_an_export_without_the_course_model(tmp_path: Path, project: Project) -> None:
    del tmp_path
    record = project.root / ".ctstudio" / "exports" / "export_manifest.json"
    record.write_text(
        record.read_text(encoding="utf-8").replace("course.dae", "other.dae"), "utf-8"
    )
    assert loaded(project).note == NO_EXPORT
    assert NO_EXPORT == (
        "No course materials yet. CT Studio lists them after the course model is exported "
        "from Blender (Build test)."
    )


def test_the_export_record_is_read_once(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review O2: materials and pictures come from one read of the record, so a build
    finishing in between cannot mix two exports."""
    reads: list[Path] = []
    real = service_module.last_export

    def again(*_args: object) -> object:
        raise AssertionError("the export record was read a second time")

    def counted(root: Path) -> object:
        reads.append(root)
        found = real(root)
        monkeypatch.setattr(blender_export, "read_manifest", again)
        return found

    monkeypatch.setattr(service_module, "last_export", counted)
    snapshot = loaded(project)
    assert len(reads) == 1 and snapshot.note is None
    assert set(snapshot.alpha) == {"road.png", "glass.png", "fence.png"}


def test_manual_course_model_lists_nothing(project: Project) -> None:
    with_materials(project, {"gone": MaterialOverride(cull="none")})
    course = replace(project.manifest.components.course_model, mode="manual", file="mine.brres")
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    snapshot = loaded(project)
    assert (snapshot.materials, snapshot.note) == ((), MANUAL)
    assert snapshot.overrides == {"gone": MaterialOverride(cull="none")}
    assert snapshot.unknown() == (), "no export to compare with: nothing is unknown"


def test_damaged_export_record(project: Project) -> None:
    (project.root / ".ctstudio" / "exports" / "export_manifest.json").write_text("{", "utf-8")
    snapshot = loaded(project)
    assert (snapshot.materials, snapshot.alpha, snapshot.note) == ((), {}, DAMAGED)


def test_unreadable_dae(project: Project, caplog: pytest.LogCaptureFixture) -> None:
    (project.root / ".ctstudio" / "exports" / "course.dae").write_text("<COLLADA", "utf-8")
    with caplog.at_level(logging.WARNING, logger=service_module.__name__):
        snapshot = loaded(project)
    assert snapshot.materials == () and snapshot.alpha == {}
    assert snapshot.note is not None
    assert snapshot.note.startswith("CT Studio could not read the exported model course.dae")
    assert snapshot.note.endswith(" Export again from Blender (Build test), then try again.")
    assert "Course materials unknown" in caplog.text


def test_listing_failure(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    def denied(*_args: object, **_kwargs: object) -> object:
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(service_module, "last_export", denied)
    refused = outcome(lambda: MaterialsService().load(project))
    assert isinstance(refused, ProjectError), refused
    assert refused.user_message == "Could not list the course materials."
    assert "Access is denied" in str(refused.details)


def test_save_writes_only_overrides_and_keeps_the_rest(project: Project) -> None:
    with_materials(project, {"gone": MaterialOverride(cull="none", extra={"future": "é"})})
    course = replace(project.manifest.components.course_model, extra={"future_course": 1})
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    snapshot = loaded(project)
    _, window, fence = snapshot.materials
    every = snapshot.materials
    edited = set_material(snapshot.overrides, fence, every, wrap_u="clamp", wrap_v="mirror")
    edited = set_material(edited, window, every, transparency="auto")  # nothing: not stored
    before = project.manifest_path.read_bytes()
    saved = MaterialsService().save(project, snapshot, edited)
    on_disk = manifest_io.load(project.manifest_path)
    assert on_disk == saved.details.manifest
    assert on_disk.components.course_model.materials == {
        "gone": MaterialOverride(cull="none", extra={"future": "é"}),
        "fence": MaterialOverride(wrap_u="clamp", wrap_v="mirror"),
    }
    assert on_disk.components.course_model.extra == {"future_course": 1}
    assert saved.rules()[2].wrap_v == "mirror" and saved.materials == snapshot.materials
    assert project.manifest == snapshot.details.manifest, "the service published the manifest"
    assert saved.details.backup is not None and saved.details.backup.read_bytes() == before
    text = project.manifest_path.read_text(encoding="utf-8")
    assert (
        '[components.course_model.materials.fence]\nwrap_u = "clamp"\nwrap_v = "mirror"\n' in text
    )
    assert "window" not in text


def test_saving_the_same_overrides_writes_nothing(project: Project) -> None:
    snapshot = loaded(project)
    before = project.manifest_path.read_bytes()
    saved = MaterialsService().save(project, snapshot, snapshot.overrides)
    assert saved.details.backup is None and project.manifest_path.read_bytes() == before


def test_save_refused_when_the_file_changed(project: Project) -> None:
    snapshot = loaded(project)
    project.manifest_path.write_bytes(project.manifest_path.read_bytes() + b"\n# edited\n")
    edited = set_material({}, snapshot.materials[2], snapshot.materials, cull="none")
    refused = outcome(lambda: MaterialsService().save(project, snapshot, edited))
    assert isinstance(refused, ProjectError), refused
    assert "material settings" in refused.user_message


def test_save_on_a_disk_error(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot = loaded(project)

    def full(*_args: object, **_kwargs: object) -> object:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(service_module, "persist_snapshot", full)
    refused = outcome(lambda: MaterialsService().save(project, snapshot, {}))
    assert isinstance(refused, ProjectError), refused
    assert refused.user_message == "Could not save the material settings."
    assert "No space left" in str(refused.details)
