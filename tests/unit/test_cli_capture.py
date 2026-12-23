"""P7-T07a: ``ctstudio capture`` keeps the course model's outside edits (CLI).

The tools are the fakes of ``test_capture``; the project is closed before the command
opens it, as when CT Studio is not running.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest
from edited_helpers import edit, made, stage, write
from test_capture import BUILT, EDITED, SAVED, FakeRszst

from ctstudio.__main__ import main
from ctstudio.core.build.course_model_step import BUILT_DIR
from ctstudio.core.components import capture as capture_module
from ctstudio.core.components import capture_report
from ctstudio.core.project.project import Project
from ctstudio.core.tools.discovery import ToolLocation

pytestmark = pytest.mark.timeout(30)


@pytest.fixture(autouse=True)
def no_gui(monkeypatch: pytest.MonkeyPatch) -> None:
    """A command that is not dispatched must fail fast, not open the real window."""
    fake = types.ModuleType("ctstudio.gui.app")

    def run_gui(*_args: object) -> int:
        raise AssertionError("the GUI must not start")

    fake.run_gui = run_gui  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ctstudio.gui.app", fake)


def edited_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, FakeRszst]:
    root = tmp_path / "Pistë 日本"
    with Project.create(root, "T") as project:
        made(project, "course_model")
        built = (stage(project) / "course_model.brres").read_bytes()
        write(root / BUILT_DIR / "course_model.brres", built)
        edit(project, "course_model")
    fake = FakeRszst({built: BUILT, EDITED: SAVED})
    monkeypatch.setattr(capture_module, "brres_to_json", fake.brres_to_json)
    monkeypatch.setattr(capture_module, "dump_presets", fake.dump_presets)
    return root, fake


def found(monkeypatch: pytest.MonkeyPatch, where: ToolLocation | None) -> list[object]:
    asked: list[object] = []

    def discover(spec: object, **options: object) -> ToolLocation | None:
        asked.append((getattr(spec, "id", spec), options.get("include_dev")))
        return where

    monkeypatch.setattr(capture_report, "discover", discover)
    return asked


RSZST = ToolLocation(Path("rszst.exe"), "5.11.5", "setting", "direct")


def test_capture_says_what_it_kept_and_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _fake = edited_project(tmp_path, monkeypatch)
    asked = found(monkeypatch, RSZST)
    assert main(["capture", str(root)]) == 0
    out = capsys.readouterr().out
    assert out == (
        "Kept your edits to 2 materials:\n"
        "  fence: lighting colours, material flags, texture filtering and wrapping, "
        "translucency\n"
        "  road: lighting colours, which faces are drawn\n"
        "Left out (only their lighting colours changed, which saving often rewrites; name one "
        "with --material to keep it): grass\n"
        "Build again to use them. They are in overrides/captured/course_model/ (CAPTURED.txt "
        "lists them).\n"
    )
    assert asked == [("rszst", True)]
    assert (root / "overrides/captured/course_model/road.rspreset").is_file()


def test_capturing_again_says_nothing_new_was_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _fake = edited_project(tmp_path, monkeypatch)
    found(monkeypatch, RSZST)
    assert main(["capture", str(root)]) == 0
    capsys.readouterr()
    assert main(["capture", str(root)]) == 0
    out = capsys.readouterr().out
    assert "  road: lighting colours, which faces are drawn (already kept)\n" in out
    assert out.endswith(
        "Nothing new was kept. They are in overrides/captured/course_model/ (CAPTURED.txt "
        "lists them).\n"
    )


def test_material_keeps_a_lighting_only_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _fake = edited_project(tmp_path, monkeypatch)
    found(monkeypatch, RSZST)
    assert main(["capture", str(root), "--material", "grass"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Kept your edits to 3 materials:\n")
    assert "  grass: lighting colours\n" in out and "Left out" not in out


def test_new_materials_are_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, fake = edited_project(tmp_path, monkeypatch)
    found(monkeypatch, RSZST)
    fake.models[EDITED] = {
        "models": [{"materials": [{"name": "road", "xlu": True}, {"name": "new one"}]}]
    }
    assert main(["capture", str(root)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Kept your edits to 1 material:\n")
    assert (
        "Not in the model CT Studio builds, so no build can apply edits to them (new or "
        "renamed in the editor): new one\n"
    ) in out


def test_without_rszst_nothing_is_captured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _fake = edited_project(tmp_path, monkeypatch)
    found(monkeypatch, None)
    try:
        code: object = main(["capture", str(root)])
    except Exception as exc:  # a crash is a wrong answer
        code = exc
    assert code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "RiiStudio CLI was not found.\nNext: Run ctstudio setup rszst, or set its path in "
        "CT Studio's Settings → Tools.\n"
    )
    assert not (root / "overrides/captured/course_model").exists()


def test_a_refusal_is_printed_with_exit_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, fake = edited_project(tmp_path, monkeypatch)
    found(monkeypatch, RSZST)
    fake.models[EDITED] = BUILT
    assert main(["capture", str(root)]) == 1
    err = capsys.readouterr().err
    assert err.startswith(
        "No material of the course model was changed, so the course model was not captured.\n"
        "Next: Your edit was not touched."
    )


def test_damaged_settings_are_reported_and_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _fake = edited_project(tmp_path, monkeypatch)
    found(monkeypatch, RSZST)
    from ctstudio.core.project import settings
    from ctstudio.core.project.settings import SettingsError

    def damaged() -> object:
        raise SettingsError(Path("settings.toml"), "it is not valid TOML")

    monkeypatch.setattr(settings, "load", damaged)
    assert main(["capture", str(root)]) == 0
    err = capsys.readouterr().err
    assert err == (
        "Warning: CT Studio's settings file settings.toml cannot be used: it is not valid "
        "TOML. Looking for the tools without it.\n"
    )
