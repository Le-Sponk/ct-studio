"""P7-T07a: how Keep & capture saves its files (backups, failures, nothing new).

Same fakes as ``test_capture``: the course model was made and edited; rszst is faked.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edited_helpers import edit, write
from test_capture import (
    FOLDER,
    RSZST,
    FakeRszst,
    files,
    material,
    model,
    preset,
    project,
    refused,
    rszst,
)
from test_magic import brres

from ctstudio.core.components import capture as capture_module
from ctstudio.core.components.capture import RECORD, SUMMARY, capture_edit
from ctstudio.core.errors import ProjectError
from ctstudio.core.project.project import Project

pytestmark = pytest.mark.timeout(30)
FIXTURES = (project, rszst)


def test_capturing_again_replaces_with_backups_and_keeps_earlier_entries(
    project: Project, rszst: FakeRszst
) -> None:
    capture_edit(project, RSZST)
    again = model(material("fence"), material("grass", cullMode="All"), material("road"))
    edited = edit(project, "course_model", brres(0xA0))
    rszst.models[edited.read_bytes()] = again
    first = files(project)
    result = capture_edit(project, RSZST)
    assert [c.material for c in result.kept] == ["grass"]
    now = files(project)
    assert now["grass.rspreset"] == preset("grass", again)
    assert now["fence.rspreset"] == first["fence.rspreset"], "earlier captures stay"
    record = json.loads(now[RECORD])["materials"]
    assert sorted(record) == ["fence", "grass", "road"]
    backups = [name for name in now if name.endswith(".bak")]
    assert sorted(b.split(".", 2)[0] + "." + b.split(".", 2)[1] for b in backups) == [
        "CAPTURED.txt",
        "captured.json",
    ], backups
    assert "grass: which faces are drawn" in now[SUMMARY].decode()


def test_a_replaced_preset_is_backed_up_beside_it(project: Project, rszst: FakeRszst) -> None:
    folder = project.root / FOLDER
    write(folder / "road.rspreset", b"an older capture")
    capture_edit(project, RSZST)
    backups = [p for p in folder.iterdir() if p.name.startswith("road.rspreset.")]
    assert [p.read_bytes() for p in backups] == [b"an older capture"]


def failing_on(monkeypatch: pytest.MonkeyPatch, names: set[str]) -> None:
    """Saving these files fails, as when another program holds them."""
    real = capture_module.replace_with_backup

    def replace(path: Path, data: bytes) -> Path | None:
        if path.name in names:
            raise ProjectError(f"Could not write {path.name}.", hint="Check the folder.")
        return real(path, data)

    monkeypatch.setattr(capture_module, "replace_with_backup", replace)


def recorded(project: Project) -> list[str]:
    path = project.root / FOLDER / RECORD
    if not path.exists():
        return []
    return sorted(json.loads(path.read_text(encoding="utf-8"))["materials"])


def presets_kept(project: Project) -> list[str]:
    return sorted(p.stem for p in (project.root / FOLDER).glob("*.rspreset"))


def test_a_save_failing_partway_keeps_the_record_true_and_says_so(
    project: Project, rszst: FakeRszst, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_on(monkeypatch, {"road.rspreset"})
    error: BaseException | None = None
    try:
        capture_edit(project, RSZST)
    except Exception as exc:
        error = exc
    assert isinstance(error, ProjectError), repr(error)
    assert error.user_message == (
        "Kept the edits to fence, but the edits to road could not be saved in "
        "overrides/captured/course_model, so the course model was only partly captured."
    )
    assert error.hint == (
        "Close any program using overrides/captured/course_model, then run the capture "
        "again. The edits already kept stay; build again to use them."
    )
    assert error.details is not None and "road.rspreset" in error.details
    assert presets_kept(project) == recorded(project) == ["fence"], "the record matches"
    assert "fence:" in (project.root / FOLDER / SUMMARY).read_text(encoding="utf-8")


def test_a_first_save_failing_keeps_nothing(
    project: Project, rszst: FakeRszst, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_on(monkeypatch, {"fence.rspreset"})
    error = refused(project)
    assert error.user_message == (
        "The edits to fence, road could not be saved in overrides/captured/course_model, "
        "so the course model was not captured."
    )
    assert error.hint is not None and error.hint.startswith("Your edit was not touched. Close")


def test_capturing_the_same_edit_again_writes_nothing(project: Project, rszst: FakeRszst) -> None:
    capture_edit(project, RSZST)
    before = files(project)
    again = capture_edit(project, RSZST)
    assert again.same == ("fence", "road")
    assert [c.material for c in again.kept] == ["fence", "road"]
    assert files(project) == before, "no new backups, nothing rewritten (no needless rebuild)"


def test_a_lost_record_is_written_again_on_the_next_capture(
    project: Project, rszst: FakeRszst
) -> None:
    capture_edit(project, RSZST)
    folder = project.root / FOLDER
    (folder / RECORD).unlink()
    (folder / SUMMARY).unlink()
    again = capture_edit(project, RSZST)
    assert again.same == ("fence", "road")
    assert recorded(project) == ["fence", "road"]
    summary = (folder / SUMMARY).read_text(encoding="utf-8")
    assert "fence:" in summary and "road:" in summary


def test_a_record_that_could_not_be_saved_catches_up_next_time(
    project: Project, rszst: FakeRszst, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = capture_module.replace_with_backup
    failing_on(monkeypatch, {RECORD})
    error: BaseException | None = None
    try:
        capture_edit(project, RSZST)
    except Exception as exc:
        error = exc
    assert isinstance(error, ProjectError), repr(error)
    assert error.user_message == (
        "Kept the edits to fence, road, and the list of kept edits (CAPTURED.txt) could not "
        "be updated in overrides/captured/course_model, so it may be out of date."
    )
    assert error.hint == (
        "Close any program using overrides/captured/course_model, then run the capture "
        "again (that also brings the list up to date). Build again to use the edits kept."
    )
    assert presets_kept(project) == ["fence", "road"] and recorded(project) == []
    monkeypatch.setattr(capture_module, "replace_with_backup", real)
    capture_edit(project, RSZST)
    assert recorded(project) == ["fence", "road"]


def test_a_record_failure_after_a_preset_failure_says_both(
    project: Project, rszst: FakeRszst, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_on(monkeypatch, {"road.rspreset", RECORD})
    error: BaseException | None = None
    try:
        capture_edit(project, RSZST)
    except Exception as exc:
        error = exc
    assert isinstance(error, ProjectError), repr(error)
    assert error.user_message == (
        "Kept the edits to fence, but the edits to road could not be saved, and the list of "
        "kept edits (CAPTURED.txt) could not be updated in overrides/captured/course_model, "
        "so it may be out of date."
    )
    assert isinstance(error.__cause__, ProjectError)
    assert "road.rspreset" in error.__cause__.user_message, "the first failure is kept"


def test_a_record_failure_with_nothing_new_saved(
    project: Project, rszst: FakeRszst, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture_edit(project, RSZST)
    (project.root / FOLDER / RECORD).unlink()
    failing_on(monkeypatch, {RECORD})
    try:
        capture_edit(project, RSZST)
        message, hint = "", ""
    except ProjectError as exc:
        message, hint = exc.user_message, exc.hint or ""
    assert message == (
        "The list of kept edits (CAPTURED.txt) could not be updated in "
        "overrides/captured/course_model, so it may be out of date."
    )
    assert "Build again" not in hint


def test_a_later_edit_adds_to_what_was_recorded(project: Project, rszst: FakeRszst) -> None:
    capture_edit(project, RSZST)
    first = json.loads(files(project)[RECORD])["materials"]["road"]["changed"]
    newer = model(
        material(
            "fence", xlu=True, flag=2147483648, chanData=[2], samplers=[{"mMinFilter": "Linear"}]
        ),
        material("grass", chanData=[2]),
        material("road", cullMode="None", xlu=True),
    )
    edited = edit(project, "course_model", brres(0xB0))
    rszst.models[edited.read_bytes()] = newer
    capture_edit(project, RSZST)
    record = json.loads(files(project)[RECORD])["materials"]["road"]["changed"]
    assert record[: len(first)] == first and "xlu" in record, record
    assert len(record) == len(set(record)), "each field once"


def test_only_the_new_edit_is_written_when_others_are_kept_already(
    project: Project, rszst: FakeRszst
) -> None:
    capture_edit(project, RSZST)
    record_before = json.loads(files(project)[RECORD])["materials"]
    newer = model(
        material(
            "fence", xlu=True, flag=2147483648, chanData=[2], samplers=[{"mMinFilter": "Linear"}]
        ),
        material("grass", chanData=[2]),
        material("road", cullMode="All", chanData=[2]),
    )
    edited = edit(project, "course_model", brres(0xB0))
    rszst.models[edited.read_bytes()] = newer
    again = capture_edit(project, RSZST)
    assert again.same == ("fence",)
    assert files(project)["road.rspreset"] == preset("road", newer)
    record = json.loads(files(project)[RECORD])["materials"]
    assert record["fence"] == record_before["fence"], "an unchanged capture keeps its time"
