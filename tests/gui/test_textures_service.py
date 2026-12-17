"""P7-T03a: the Textures window's data on disk (``gui/textures_service.py``).

Pictures come from a written export manifest (what the last Blender export of the course
model wrote); saving goes through Project details' stale-input checks. Synthetic projects
and generated pictures only; no external tools.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from editor_owner_helpers import outcome
from PIL import Image

from ctstudio.core.bridge.files import BRIDGE_VERSION
from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.errors import ProjectError
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import TextureOverride
from ctstudio.core.project.project import Project
from ctstudio.core.textures.analyze import TextureAnalysis, TextureAnalyzer, TextureReadError
from ctstudio.core.textures.rows import set_override
from ctstudio.gui import textures_service as service_module
from ctstudio.gui.textures_service import (
    DAMAGED,
    MANUAL,
    NO_EXPORT,
    TexturesService,
    TexturesSnapshot,
)

pytestmark = pytest.mark.timeout(60)


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    with Project.create(tmp_path / "Texturen é 空", "Texturen") as opened:
        yield opened


def exported(project: Project, *names: str) -> Path:
    """An export manifest whose course model wrote ``names`` (pictures made for the .png ones)."""
    exports = project.root / ".ctstudio" / "exports"
    exports.mkdir(parents=True, exist_ok=True)
    colours = {"road.png": (200, 40, 10, 255), "glass.png": (90, 90, 250, 128)}
    for name in names:
        if name in colours:
            Image.new("RGBA", (64, 32), colours[name]).save(exports / name)
    results = (
        ExportResult("dae", "course.dae", 4, 8, 0.1, textures=names),
        ExportResult("dae", "vrcorn_model.dae", 1, 2, 0.1, textures=("sky.png",)),
    )
    write_manifest(exports / "export_manifest.json", ExportManifest("5", "1", "x", results, 1.0))
    return exports


def loaded(project: Project) -> TexturesSnapshot:
    result = outcome(lambda: TexturesService().load(project))
    assert isinstance(result, TexturesSnapshot), result
    return result


def test_load_lists_the_course_textures(project: Project) -> None:
    exports = exported(project, "road.png", "glass.png", "missing.png")
    snapshot = loaded(project)
    assert snapshot.note is None
    assert snapshot.paths == (exports / "road.png", exports / "glass.png", exports / "missing.png")
    assert [type(o) for o in snapshot.outcomes] == [
        TextureAnalysis,
        TextureAnalysis,
        TextureReadError,
    ]
    assert set(snapshot.thumbs) == {"road.png", "glass.png"}
    thumbs = project.root / ".ctstudio" / "thumbs"
    assert all(path.parent == thumbs and path.is_file() for path in snapshot.thumbs.values())
    rows = snapshot.rows()
    assert [(row.name, row.format, row.mipmaps) for row in rows] == [
        ("road.png", "CMPR", 2),
        ("glass.png", "RGB5A3", 2),
        ("missing.png", None, None),
    ]
    assert snapshot.details.manifest == project.manifest


def test_load_uses_the_given_analyzer(project: Project) -> None:
    exports = exported(project, "road.png")
    canned = TextureAnalysis(8, 8, "none", True, False)
    seen: list[Sequence[Path]] = []

    class Canned(TextureAnalyzer):
        def analyze_all(
            self, paths: Sequence[Path], *, workers: int | None = None
        ) -> list[TextureAnalysis | TextureReadError]:
            seen.append(paths)
            return [canned]

    snapshot = TexturesService(Canned()).load(project)
    assert (seen, snapshot.outcomes) == ([(exports / "road.png",)], (canned,))


def test_before_the_first_export(project: Project) -> None:
    snapshot = loaded(project)
    assert (snapshot.paths, snapshot.outcomes, snapshot.thumbs, snapshot.rows()) == ((), (), {}, ())
    assert snapshot.note == NO_EXPORT
    exported(project)  # an export that wrote no textures
    assert loaded(project).note == NO_EXPORT


def test_manual_course_model_lists_nothing(project: Project) -> None:
    exported(project, "road.png")
    course = replace(project.manifest.components.course_model, mode="manual")
    project.save(
        replace(
            project.manifest, components=replace(project.manifest.components, course_model=course)
        )
    )
    snapshot = loaded(project)
    assert (snapshot.paths, snapshot.note) == ((), MANUAL)
    assert not (project.root / ".ctstudio" / "thumbs").exists()


def test_rows_with_unsaved_overrides(project: Project) -> None:
    exported(project, "road.png")
    snapshot = loaded(project)
    (row,) = snapshot.rows()
    edited = set_override(snapshot.overrides, row, format="RGBA32")
    assert snapshot.rows(edited)[0].format == "RGBA32"
    assert snapshot.rows()[0].format == "CMPR" and snapshot.overrides == {}


def test_save_writes_only_overrides_and_keeps_the_rest(project: Project) -> None:
    exported(project, "road.png", "glass.png")
    course = replace(
        project.manifest.components.course_model,
        textures={"gone.png": TextureOverride(mipmaps=1, extra={"future": "é"})},
        extra={"future_course": 1},
    )
    project.save(
        replace(
            project.manifest, components=replace(project.manifest.components, course_model=course)
        )
    )
    snapshot = loaded(project)
    road, glass = snapshot.rows()
    edited = set_override(snapshot.overrides, road, format="CMPR", mipmaps=0)
    edited = set_override(edited, glass, format="RGB5A3")  # the recommendation: not stored
    before = project.manifest_path.read_bytes()
    saved = TexturesService().save(project, snapshot, edited)
    on_disk = manifest_io.load(project.manifest_path)
    assert on_disk == saved.details.manifest
    assert on_disk.components.course_model.textures == {
        "gone.png": TextureOverride(mipmaps=1, extra={"future": "é"}),
        "road.png": TextureOverride(mipmaps=0),
    }
    assert on_disk.components.course_model.extra == {"future_course": 1}
    assert saved.rows()[0].mipmaps == 0 and saved.paths == snapshot.paths
    assert project.manifest == snapshot.details.manifest, "the service published the manifest"
    assert saved.details.backup is not None and saved.details.backup.read_bytes() == before
    text = project.manifest_path.read_text(encoding="utf-8")
    assert '[components.course_model.textures."road.png"]\nmipmaps = 0\n' in text
    assert "glass.png" not in text


def test_saving_the_same_overrides_writes_nothing(project: Project) -> None:
    exported(project, "road.png")
    snapshot = loaded(project)
    before = project.manifest_path.read_bytes()
    saved = TexturesService().save(project, snapshot, snapshot.overrides)
    assert saved.details.backup is None and project.manifest_path.read_bytes() == before


def test_save_refused_when_the_file_changed(project: Project) -> None:
    exported(project, "road.png")
    snapshot = loaded(project)
    project.manifest_path.write_bytes(project.manifest_path.read_bytes() + b"\n# edited\n")
    (row,) = snapshot.rows()
    refused = outcome(
        lambda: TexturesService().save(project, snapshot, set_override({}, row, mipmaps=0))
    )
    assert isinstance(refused, ProjectError), refused
    assert "texture settings" in refused.user_message


def test_save_on_a_disk_error(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    exported(project, "road.png")
    snapshot = loaded(project)

    def full(*_args: object, **_kwargs: object) -> object:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(service_module, "persist_snapshot", full)
    refused = outcome(lambda: TexturesService().save(project, snapshot, {}))
    assert isinstance(refused, ProjectError), refused
    assert refused.user_message == "Could not save the texture settings."
    assert "No space left" in str(refused.details)


def test_listing_failure(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    def denied(_root: Path, _part: str) -> object:
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(service_module, "export_files", denied)
    refused = outcome(lambda: TexturesService().load(project))
    assert isinstance(refused, ProjectError), refused
    assert refused.user_message == "Could not list the course textures."


def test_thumbnail_write_failure_leaves_the_row(
    project: Project, caplog: pytest.LogCaptureFixture
) -> None:
    exports = exported(project, "road.png", "glass.png")
    data = (exports / "road.png").read_bytes()
    key = hashlib.blake2b(data, digest_size=16).hexdigest()
    (project.root / ".ctstudio" / "thumbs" / f"{key}-64.png").mkdir(parents=True)  # in the way
    snapshot = loaded(project)
    assert set(snapshot.thumbs) == {"glass.png"}
    assert [row.format for row in snapshot.rows()] == ["CMPR", "RGB5A3"]
    assert "No thumbnail for" in caplog.text and "road.png" in caplog.text


def test_thumbs_folder_cannot_be_made(project: Project, caplog: pytest.LogCaptureFixture) -> None:
    exported(project, "road.png")
    (project.root / ".ctstudio" / "thumbs").write_bytes(b"a file in the way")
    snapshot = loaded(project)
    assert snapshot.thumbs == {} and snapshot.rows()[0].format == "CMPR"
    assert "Could not use the thumbnails folder" in caplog.text


def newer_format(record: dict[str, object]) -> dict[str, object]:
    return {**record, "version": BRIDGE_VERSION + 1}


def bad_exports(record: dict[str, object]) -> dict[str, object]:
    return {**record, "exports": "not a list"}


@pytest.mark.parametrize("damage", [None, newer_format, bad_exports])
def test_damaged_export_record(
    project: Project, damage: Callable[[dict[str, object]], dict[str, object]] | None
) -> None:
    exports = exported(project, "road.png")
    record = exports / "export_manifest.json"
    if damage is None:
        record.write_bytes(b"not json")
    else:
        record.write_text(json.dumps(damage(json.loads(record.read_text("utf-8")))), "utf-8")
    snapshot = loaded(project)
    assert (snapshot.paths, snapshot.note) == ((), DAMAGED)
