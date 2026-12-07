"""P6-T06: which Blender the integration tests use on CI, and a clear stop when they would skip.

The pinned Blender builds live in ``scripts/tool_catalogue.py`` (``REQUIRED_BLENDER``, 5.2 LTS,
for the Integration jobs; ``COMPAT_BLENDER``, the oldest supported LTS, for the weekly
compatibility job). ``tool_paths`` points the tests at ``CTSTUDIO_BLENDER_TOOL`` (a catalogue
name, default the required one); ``scripts/ci_blender.py`` checks that choice before the tests
run, so a missing or wrong Blender is a red step that says why, never a quiet skip.
"""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import ci_blender
import record_bridge_failures
import tool_catalogue as tc
import tool_paths
from ci_blender import Setup, problems

from ctstudio.core.bridge.issues import NEXT_MAJOR, OLDEST_BLENDER

PLATFORMS = ("linux-x86_64", "windows-x86_64")


def _series(version: str) -> tuple[int, int]:
    major, minor = version.split(".")[:2]
    return int(major), int(minor)


def test_the_required_blender_is_5_2_lts_on_both_oses() -> None:
    assert tc.REQUIRED_BLENDER is tc.BLENDER and tc.BLENDER.name == "blender"
    assert _series(tc.REQUIRED_BLENDER.version) == (5, 2)
    for platform in PLATFORMS:
        download = tc.REQUIRED_BLENDER.downloads[platform]
        assert download.sha256 and download.url.startswith("https://download.blender.org/")


def test_the_compatibility_blender_is_the_oldest_supported_one() -> None:
    """The weekly job tests the oldest Blender core accepts (``OLDEST_BLENDER``): one place
    decides the range, and this test makes the catalogue follow it."""
    assert _series(tc.COMPAT_BLENDER.version) == OLDEST_BLENDER
    for platform in PLATFORMS:
        download = tc.COMPAT_BLENDER.downloads[platform]
        assert download.sha256 and download.url.startswith("https://download.blender.org/")
    assert OLDEST_BLENDER <= _series(tc.REQUIRED_BLENDER.version) < (NEXT_MAJOR, 0)


def test_the_tests_use_the_required_blender_unless_told_otherwise() -> None:
    assert tool_paths.blender_tool({}) == "blender"
    assert tool_paths.blender_tool({"CTSTUDIO_BLENDER_TOOL": " blender-4.5 "}) == "blender-4.5"
    assert tool_paths.blender_tool({"CTSTUDIO_BLENDER_TOOL": ""}) == "blender"
    assert tool_paths.series("5.2.2") == "5.2" and tool_paths.series("4.5.14") == "4.5"


def test_the_chosen_blender_and_its_series_follow_the_choice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CTSTUDIO_BLENDER_TOOL", "blender-4.5")
    try:
        chosen = importlib.reload(tool_paths)
        found = (chosen.BLENDER_TOOL, chosen.BLENDER, chosen.BLENDER_SERIES)
    finally:
        monkeypatch.delenv("CTSTUDIO_BLENDER_TOOL")
        importlib.reload(tool_paths)
    folder = tool_paths.TOOLS_DIR / "blender-4.5"
    assert found == ("blender-4.5", tool_paths.exe(folder / "blender"), "4.5")
    assert tool_paths.BLENDER == tool_paths.exe(tool_paths.TOOLS_DIR / "blender" / "blender")
    assert tool_paths.BLENDER_SERIES == "5.2"


def _setup(tmp_path: Path, name: str = "blender", *, missing: str = "") -> Setup:
    blender, addon, fixture = (tmp_path / part for part in ("blender", "addon.py", "f.blend"))
    for path in (blender, addon, fixture):
        if path.name != missing:
            path.write_bytes(b"stand-in")
    return Setup(name, blender, addon, fixture)


def _reports(line: str) -> ci_blender.VersionOf:
    def version_of(_blender: Path) -> str:
        return line

    return version_of


def test_the_required_blender_ready_has_no_problem(tmp_path: Path) -> None:
    assert problems(_setup(tmp_path), compat=False, version_of=_reports("Blender 5.2.2 LTS")) == []


def test_the_compatibility_blender_ready_has_no_problem(tmp_path: Path) -> None:
    setup = _setup(tmp_path, "blender-4.5")
    assert problems(setup, compat=True, version_of=_reports("Blender 4.5.14 LTS")) == []


def test_the_required_job_refuses_another_blender(tmp_path: Path) -> None:
    setup = _setup(tmp_path, "blender-4.5")
    assert problems(setup, compat=False, version_of=_reports("Blender 4.5.14 LTS")) == [
        "This job needs the required Blender 5.2.2 ('blender'), but CTSTUDIO_BLENDER_TOOL "
        "chooses 'blender-4.5'."
    ]


def test_the_compatibility_job_refuses_the_required_blender(tmp_path: Path) -> None:
    setup = _setup(tmp_path)
    assert problems(setup, compat=True, version_of=_reports("Blender 5.2.2 LTS")) == [
        "This job needs the compatibility Blender 4.5.14 ('blender-4.5'), but "
        "CTSTUDIO_BLENDER_TOOL chooses 'blender'."
    ]


def test_a_tool_that_is_no_blender_is_named(tmp_path: Path) -> None:
    setup = _setup(tmp_path, "abmatt")
    assert problems(setup, compat=False, version_of=_reports("")) == [
        "CTSTUDIO_BLENDER_TOOL is 'abmatt', which is no Blender in scripts/tool_catalogue.py."
    ]


def test_an_unknown_choice_is_named(tmp_path: Path) -> None:
    setup = _setup(tmp_path, "blender-9")
    assert problems(setup, compat=False, version_of=_reports("")) == [
        "CTSTUDIO_BLENDER_TOOL is 'blender-9', which is no Blender in scripts/tool_catalogue.py."
    ]


def test_a_blender_not_installed_says_how_to_install_it(tmp_path: Path) -> None:
    setup = _setup(tmp_path, missing="blender")
    assert problems(setup, compat=False, version_of=_reports("Blender 5.2.2")) == [
        f"Blender 5.2.2 is not installed at {setup.blender}: run "
        "uv run python scripts/bootstrap_tools.py --only blender"
    ]


@pytest.mark.parametrize("line", ["Blender 5.1.0", "Blender 5.2.1 LTS", "Blender 5.2.22"])
def test_another_version_in_the_folder_is_named(tmp_path: Path, line: str) -> None:
    setup = _setup(tmp_path)
    assert problems(setup, compat=False, version_of=_reports(line)) == [
        f"Blender at {setup.blender} reports '{line}', not Blender 5.2.2."
    ]


def test_a_blender_that_does_not_start_is_named(tmp_path: Path) -> None:
    def broken(_blender: Path) -> str:
        raise OSError("Exec format error")

    setup = _setup(tmp_path)
    try:
        found: object = problems(setup, compat=False, version_of=broken)
    except OSError as exc:  # asserted on, never a crash
        found = exc
    assert found == [f"Blender at {setup.blender} did not start: Exec format error"]


def test_a_missing_add_on_is_named(tmp_path: Path) -> None:
    setup = _setup(tmp_path, missing="addon.py")
    found = problems(setup, compat=False, version_of=_reports("Blender 5.2.2"))
    assert found == [
        f"The add-on is not checked out ({setup.addon} is missing): check out with submodules."
    ]


def test_missing_fixtures_are_named(tmp_path: Path) -> None:
    setup = _setup(tmp_path, missing="f.blend")
    found = problems(setup, compat=False, version_of=_reports("Blender 5.2.2"))
    assert found == [
        f"The test fixtures are not generated ({setup.fixture} is missing): run "
        "uv run python scripts/fixtures/make_fixtures.py"
    ]


def test_check_says_every_problem_in_order_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = Setup("blender", tmp_path / "blender", tmp_path / "addon.py", tmp_path / "f.blend")
    monkeypatch.setattr(ci_blender, "current", lambda: setup)
    assert ci_blender.main(["check"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        f"::error::Blender 5.2.2 is not installed at {setup.blender}: run "
        "uv run python scripts/bootstrap_tools.py --only blender",
        f"::error::The add-on is not checked out ({setup.addon} is missing): check out with "
        "submodules.",
        f"::error::The test fixtures are not generated ({setup.fixture} is missing): run "
        "uv run python scripts/fixtures/make_fixtures.py",
        "::error::The Blender integration tests would be skipped or would test the wrong "
        "Blender; fix the step's errors above.",
    ]


def test_check_names_the_ready_blender(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = _setup(tmp_path, "blender-4.5")
    started: list[Path] = []

    def version_line(blender: Path) -> str:
        started.append(blender)
        return "Blender 4.5.14 LTS"

    monkeypatch.setattr(ci_blender, "current", lambda: setup)
    monkeypatch.setattr(ci_blender, "version_line", version_line)
    assert ci_blender.main(["check", "--compat"]) == 0
    assert started == [setup.blender]  # Blender started once, not again for the message
    assert capsys.readouterr().out == (
        "Blender 4.5.14 LTS (blender-4.5) is ready for the integration tests.\n"
    )


def test_compat_chooses_the_compatibility_blender_for_later_steps(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env = tmp_path / "github_env"
    env.write_text("EARLIER=1\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_ENV", str(env))
    assert ci_blender.main(["compat"]) == 0
    assert env.read_text(encoding="utf-8") == "EARLIER=1\nCTSTUDIO_BLENDER_TOOL=blender-4.5\n"
    assert capsys.readouterr().out == "blender-4.5\n"


def test_compat_outside_ci_only_prints(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ENV", raising=False)
    assert ci_blender.main(["compat"]) == 0
    assert capsys.readouterr().out == "blender-4.5\n"


def _ran(monkeypatch: pytest.MonkeyPatch, code: int, out: str, err: str) -> None:
    def run(argv: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, code, out, err)

    monkeypatch.setattr(ci_blender.subprocess, "run", run)


def test_the_version_line_is_the_first_line(monkeypatch: pytest.MonkeyPatch) -> None:
    _ran(monkeypatch, 0, "\n Blender 5.2.2 LTS \nbuild date: 2026\n", "")
    assert ci_blender.version_line(Path("blender")) == "Blender 5.2.2 LTS"


def test_no_version_says_the_exit_code_and_the_first_error_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    err = "\nblender: libXi.so.6: cannot open shared object file\nsecond line\n"
    _ran(monkeypatch, 127, "", err)
    setup = _setup(tmp_path)
    try:
        found: object = problems(setup, compat=False, version_of=ci_blender.version_line)
    except ci_blender.NoVersion as exc:  # asserted on, never a crash
        found = exc
    assert found == [
        f"Blender at {setup.blender} did not start: '--version' printed nothing (exit code "
        "127); it said: blender: libXi.so.6: cannot open shared object file"
    ]


def test_no_version_and_no_error_text_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    _ran(monkeypatch, 1, "  \n", "")
    try:
        ci_blender.version_line(Path("blender"))
    except ci_blender.NoVersion as exc:
        said = str(exc)
    else:
        said = "no error"
    assert said == "'--version' printed nothing (exit code 1); it wrote no error text"


def test_an_unknown_choice_has_a_series_no_version_starts_with(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert tool_paths.series_of("blender-9") == tool_paths.UNKNOWN_SERIES == "?"
    monkeypatch.setenv("CTSTUDIO_BLENDER_TOOL", "blender-9")
    try:
        chosen = importlib.reload(tool_paths).BLENDER_SERIES
    finally:
        monkeypatch.delenv("CTSTUDIO_BLENDER_TOOL")
        importlib.reload(tool_paths)
    assert chosen == "?" and not "5.2.2 LTS".startswith(chosen)


def test_the_recordings_are_for_the_required_blender() -> None:
    assert record_bridge_failures.RECORDED == tc.REQUIRED_BLENDER.version
    assert record_bridge_failures.OUT.name == tc.REQUIRED_BLENDER.version
    assert record_bridge_failures.wrong_blender() is None


def test_recording_with_another_blender_stops_first(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def recorded(*_args: object) -> object:
        raise AssertionError("a case was recorded")

    monkeypatch.setattr(record_bridge_failures.tp, "BLENDER_TOOL", "blender-4.5")
    monkeypatch.setattr(record_bridge_failures, "_record", recorded)
    assert record_bridge_failures.main() == 1
    assert capsys.readouterr().err == (
        "CTSTUDIO_BLENDER_TOOL chooses 'blender-4.5', but the recordings are for the required "
        "Blender 5.2.2 ('blender'): unset it and run again.\n"
    )
