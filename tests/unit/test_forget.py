"""P7-T07b: forgetting a material's captured edits (core), so material rules apply again.

The captures are made by ``capture_edit`` with the fakes of ``test_capture``; forgetting
needs no tool. All models are synthetic.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest
from edited_helpers import everything
from test_capture import FOLDER, RSZST, FakeRszst, files, project, rszst

from ctstudio.core.components import forget as forget_module
from ctstudio.core.components.capture import RECORD, SUMMARY, capture_edit, summary_text
from ctstudio.core.components.forget import Forgotten, forget_captured, kept_materials
from ctstudio.core.errors import ProjectError
from ctstudio.core.project.project import Project

pytestmark = pytest.mark.timeout(30)
FIXTURES = (project, rszst)


@pytest.fixture
def captured(project: Project, rszst: FakeRszst) -> Path:
    """fence and road kept (grass changed only its lighting colours: left out)."""
    capture_edit(project, RSZST)
    folder = project.root / FOLDER
    assert kept_materials(folder) == ("fence", "road")
    return folder


def listed(folder: Path) -> list[str]:
    return sorted(json.loads((folder / RECORD).read_text(encoding="utf-8"))["materials"])


def outcome(project: Project, *names: str) -> Forgotten | BaseException:
    try:
        return forget_captured(project, names)
    except Exception as exc:  # a crash of another type is a wrong answer
        return exc


def refused(project: Project, *names: str) -> ProjectError:
    before = everything(project)
    error = outcome(project, *names)
    assert isinstance(error, ProjectError), f"not refused with an explanation: {error!r}"
    assert everything(project) == before, "nothing may change"
    return error


def test_forgetting_moves_the_preset_aside_and_drops_its_lines(
    project: Project, captured: Path
) -> None:
    kept = (captured / "road.rspreset").read_bytes()
    done = forget_captured(project, ["road"])
    assert done.materials == ("road",) and done.folder == captured
    assert kept_materials(captured) == ("fence",), "no build reapplies road's edits"
    (backup,) = done.backups
    assert backup.parent == captured and backup.read_bytes() == kept
    assert backup.name.startswith("road.rspreset.") and backup.name.endswith(".bak")
    assert listed(captured) == ["fence"]
    summary = (captured / SUMMARY).read_text(encoding="utf-8")
    assert "fence:" in summary and "road:" not in summary
    assert len(list(captured.glob(f"{RECORD}.*.bak"))) >= 1, "the record is backed up too"


def test_several_are_forgotten_at_once_and_a_repeat_counts_once(
    project: Project, captured: Path
) -> None:
    done = outcome(project, "road", "fence", "road")
    assert isinstance(done, Forgotten), repr(done)
    assert done.materials == ("road", "fence") and len(done.backups) == 2
    assert kept_materials(captured) == () and listed(captured) == []
    summary = (captured / SUMMARY).read_text(encoding="utf-8")
    assert "road:" not in summary and "fence:" not in summary


def test_a_material_without_kept_edits_is_refused_and_nothing_changes(
    project: Project, captured: Path
) -> None:
    error = refused(project, "road", "grass")
    assert error.user_message == "grass has no kept edits, so nothing was forgotten."
    assert error.hint == "Edits are kept for: fence, road."
    error = refused(project, "Road", "grass")
    assert error.user_message == "Road, grass have no kept edits, so nothing was forgotten."


def test_with_nothing_kept_the_hint_says_so(project: Project) -> None:
    error = refused(project, "road")
    assert error.hint == "No edits are kept for the course model."
    assert refused(project).user_message == "No material was named, so nothing was forgotten."


def test_a_read_only_project_is_refused(project: Project, captured: Path) -> None:
    copy = dataclasses.replace(project, lock=None, read_only_reason="it is open elsewhere")
    error = refused(copy, "road")
    assert error.user_message == "The project is read-only, so nothing was forgotten."
    assert error.hint == "It is open elsewhere. Reopen it for editing."


def test_a_preset_that_cannot_be_moved_stops_there_and_says_so(
    project: Project, captured: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = forget_module.os.replace

    def replace(src: Path, dst: Path) -> None:
        if Path(src).name == "road.rspreset":
            raise PermissionError(13, "held", str(src))
        real(src, dst)

    monkeypatch.setattr(forget_module.os, "replace", replace)
    error = outcome(project, "fence", "road")
    assert isinstance(error, ProjectError), repr(error)
    assert error.user_message == (
        "Forgot the edits to fence, but the edits to road could not be removed from "
        "overrides/captured/course_model, so those are still kept."
    )
    assert (
        error.hint
        == "Close any program using overrides/captured/course_model, then forget road again."
    )
    assert kept_materials(captured) == ("road",) and listed(captured) == ["road"], "record true"
    first = outcome(project, "road")
    assert isinstance(first, ProjectError)
    assert first.user_message == (
        "The kept edits to road could not be removed from overrides/captured/course_model, "
        "so nothing was forgotten."
    )


def test_a_first_move_failing_names_every_material_still_kept(
    project: Project, captured: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = forget_module.os.replace

    def replace(src: Path, dst: Path) -> None:
        if Path(src).name == "road.rspreset":
            raise PermissionError(13, "held", str(src))
        real(src, dst)

    monkeypatch.setattr(forget_module.os, "replace", replace)
    error = outcome(project, "road", "fence")
    assert isinstance(error, ProjectError), repr(error)
    assert error.user_message == (
        "The kept edits to road, fence could not be removed from "
        "overrides/captured/course_model, so nothing was forgotten."
    )
    assert kept_materials(captured) == ("fence", "road")


def test_a_record_that_could_not_be_updated_catches_up_when_forgotten_again(
    project: Project, captured: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = forget_module.replace_with_backup

    def failing(path: Path, data: bytes) -> Path | None:
        if path.name == RECORD:
            raise ProjectError("Could not write captured.json.")
        return real(path, data)

    monkeypatch.setattr(forget_module, "replace_with_backup", failing)
    error = outcome(project, "road")
    assert isinstance(error, ProjectError), repr(error)
    assert error.user_message == (
        "Forgot the edits to road, and the record (captured.json) could not be updated in "
        "overrides/captured/course_model, so it may still list them."
    )
    assert error.hint == (
        "Close any program using overrides/captured/course_model, then forget road again "
        "(that also brings the list up to date)."
    )
    assert kept_materials(captured) == ("fence",) and listed(captured) == ["fence", "road"]
    monkeypatch.setattr(forget_module, "replace_with_backup", real)
    again = outcome(project, "road")  # only the record lists it now
    assert isinstance(again, Forgotten), repr(again)
    assert again.materials == ("road",) and again.backups == ()
    assert listed(captured) == ["fence"]
    assert "road:" not in (captured / SUMMARY).read_text(encoding="utf-8")


def test_a_record_failure_after_a_move_failure_says_both(
    project: Project, captured: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_replace = forget_module.os.replace

    def replace(src: Path, dst: Path) -> None:
        if Path(src).name == "road.rspreset":
            raise PermissionError(13, "held", str(src))
        real_replace(src, dst)

    def failing(path: Path, data: bytes) -> Path | None:
        raise ProjectError(f"Could not write {path.name}.")

    monkeypatch.setattr(forget_module.os, "replace", replace)
    monkeypatch.setattr(forget_module, "replace_with_backup", failing)
    error = outcome(project, "fence", "road")
    assert isinstance(error, ProjectError), repr(error)
    assert error.user_message == (
        "Forgot the edits to fence, but the edits to road could not be removed, and the list of "
        "kept edits (CAPTURED.txt) could not be updated in overrides/captured/course_model, "
        "so it may still list them."
    )
    assert isinstance(error.__cause__, PermissionError), "the first failure is kept"
    nothing = outcome(project, "road")
    assert isinstance(nothing, ProjectError)
    assert nothing.user_message.startswith("The edits to road could not be removed, and the list")


def test_an_unchanged_record_is_not_rewritten(project: Project, captured: Path) -> None:
    forget_captured(project, ["road"])
    before = files(project)
    (captured / "road.rspreset").write_bytes(b"by hand")  # kept again, not listed
    forget_captured(project, ["road"])
    new = {k: v for k, v in files(project).items() if k not in before}
    assert [k for k in new if not k.startswith("road.rspreset.")] == [], new.keys()
    assert {k: v for k, v in files(project).items() if k in before} == before, "nothing rewritten"


def holding(monkeypatch: pytest.MonkeyPatch, held: str) -> object:
    """Saving ``held`` fails (another program has it open); returns the real save."""
    real = forget_module.replace_with_backup

    def failing(path: Path, data: bytes) -> Path | None:
        if path.name == held:
            raise ProjectError(f"Could not write {held}.")
        return real(path, data)

    monkeypatch.setattr(forget_module, "replace_with_backup", failing)
    return real


@pytest.mark.parametrize("held", [SUMMARY, RECORD])
def test_a_held_list_file_is_repaired_by_forgetting_again(
    project: Project, captured: Path, monkeypatch: pytest.MonkeyPatch, held: str
) -> None:
    real = holding(monkeypatch, held)
    error = outcome(project, "fence", "road")
    assert isinstance(error, ProjectError), repr(error)
    named = (
        "the list of kept edits (CAPTURED.txt)" if held == SUMMARY else "the record (captured.json)"
    )
    assert error.user_message == (
        f"Forgot the edits to fence, road, and {named} could not be updated in "
        "overrides/captured/course_model, so it may still list them."
    )
    assert kept_materials(captured) == ()
    assert listed(captured) == ["fence", "road"], "the record still names what to forget again"
    monkeypatch.setattr(forget_module, "replace_with_backup", real)
    again = outcome(project, "fence", "road")  # what the hint says to do
    assert isinstance(again, Forgotten), repr(again)
    assert listed(captured) == []
    assert (captured / SUMMARY).read_text(encoding="utf-8") == summary_text({})


def record_listing(folder: Path, *names: str) -> None:
    data = {"format": 1, "materials": {n: {"changed": ["cullMode"]} for n in names}}
    (folder / RECORD).write_text(json.dumps(data), encoding="utf-8")


def test_a_listed_name_differing_in_capitals_moves_no_other_file(
    project: Project, captured: Path
) -> None:
    record_listing(captured, "fence", "road", "Road")  # hand-edited or stale
    kept = (captured / "road.rspreset").read_bytes()
    done = outcome(project, "Road")
    assert isinstance(done, Forgotten), repr(done)
    assert done.backups == () and (captured / "road.rspreset").read_bytes() == kept
    assert kept_materials(captured) == ("fence", "road") and listed(captured) == ["fence", "road"]


def test_a_listed_name_holding_a_path_is_never_followed(project: Project, captured: Path) -> None:
    outside = captured.parent / "outside.rspreset"
    outside.write_bytes(b"not a kept edit")
    record_listing(captured, "fence", "road", "../outside")
    done = outcome(project, "../outside")
    assert isinstance(done, Forgotten), repr(done)
    assert done.backups == () and outside.read_bytes() == b"not a kept edit"
    assert list(captured.parent.glob("outside.rspreset.*")) == []
    assert listed(captured) == ["fence", "road"]
