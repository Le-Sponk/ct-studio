"""P7-T07b: ``ctstudio forget`` drops a material's kept edits (CLI).

The edits are captured first with ``ctstudio capture`` and the fakes of ``test_capture``;
the project is closed before each command opens it, as when CT Studio is not running.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest
from test_cli_capture import RSZST, edited_project, found

from ctstudio.__main__ import main
from ctstudio.core.components.forget import kept_materials
from ctstudio.core.project.project import Project

pytestmark = pytest.mark.timeout(30)
FOLDER = "overrides/captured/course_model"


@pytest.fixture(autouse=True)
def no_gui(monkeypatch: pytest.MonkeyPatch) -> None:
    """A command that is not dispatched must fail fast, not open the real window."""
    fake = types.ModuleType("ctstudio.gui.app")

    def run_gui(*_args: object) -> int:
        raise AssertionError("the GUI must not start")

    fake.run_gui = run_gui  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ctstudio.gui.app", fake)


def captured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root, _fake = edited_project(tmp_path, monkeypatch)
    found(monkeypatch, RSZST)
    assert main(["capture", str(root)]) == 0
    assert kept_materials(root / FOLDER) == ("fence", "road")
    return root


def code(args: list[str]) -> object:
    try:
        return main(args)
    except BaseException as exc:  # SystemExit from argparse, or a crash: a wrong answer here
        return exc if not isinstance(exc, SystemExit) else exc.code


def test_forget_says_what_it_dropped_and_where_the_backup_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = captured(tmp_path, monkeypatch)
    capsys.readouterr()
    assert code(["forget", str(root), "--material", "road"]) == 0
    out = capsys.readouterr().out.splitlines()
    (backup,) = (root / FOLDER).glob("road.rspreset.*.bak")
    assert out == [
        "Forgot your edits to road. Build again: the material rules apply to it again.",
        f"The kept files were moved aside as backups in {FOLDER}/:",
        f"  {backup.name}",
    ]
    assert kept_materials(root / FOLDER) == ("fence",)


def test_forgetting_two_says_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = captured(tmp_path, monkeypatch)
    capsys.readouterr()
    assert code(["forget", str(root), "--material", "road", "--material", "fence"]) == 0
    first = capsys.readouterr().out.splitlines()[0]
    assert first == (
        "Forgot your edits to road, fence. Build again: the material rules apply to them again."
    )
    assert kept_materials(root / FOLDER) == ()


def test_a_refusal_is_printed_with_exit_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = captured(tmp_path, monkeypatch)
    capsys.readouterr()
    assert code(["forget", str(root), "--material", "grass"]) == 1
    err = capsys.readouterr().err
    assert err.startswith(
        "grass has no kept edits, so nothing was forgotten.\nNext: Edits are kept for: fence, road."
    )
    assert kept_materials(root / FOLDER) == ("fence", "road")


def test_a_project_open_elsewhere_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = captured(tmp_path, monkeypatch)
    capsys.readouterr()
    with Project.open(root):  # CT Studio holds the project
        assert code(["forget", str(root), "--material", "road"]) == 1
    assert "nothing was forgotten" in capsys.readouterr().err
    assert kept_materials(root / FOLDER) == ("fence", "road")


def test_without_a_material_the_command_line_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = captured(tmp_path, monkeypatch)
    assert code(["forget", str(root)]) == 2
    assert "--material" in capsys.readouterr().err
    assert kept_materials(root / FOLDER) == ("fence", "road")
