"""Tests for the `ctstudio` entry point (P1-T01).

P1-T01's acceptance is "`uv sync` then `uv run ctstudio --version` works". These tests pin the
parts of that which could silently drift: the installed console script, the version string's
single source (pyproject.toml), and that `--version` does not pay for a Qt import.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import sysconfig
import tomllib
import types
from collections.abc import Callable
from pathlib import Path

import pytest

from ctstudio import __version__
from ctstudio.__main__ import XCB_CURSOR_MISSING, main, missing_window_library

pytestmark = pytest.mark.timeout(30)

REPO_ROOT = Path(__file__).resolve().parents[2]
TIMEOUT_S = 25


def _pyproject_version() -> str:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return data["project"]["version"]


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - argv list built from our own interpreter/launcher
        argv,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=TIMEOUT_S,
        check=False,
    )


def test_version_comes_from_pyproject() -> None:
    assert __version__ == _pyproject_version()


def test_main_version_prints_name_and_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"ctstudio {__version__}"


def test_main_rejects_unknown_option(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--no-such-option"])
    assert exc.value.code == 2
    assert "--no-such-option" in capsys.readouterr().err


def test_installed_console_script_reports_version() -> None:
    # The `ctstudio` launcher uv sync installs next to the interpreter: this is the
    # command users type, so exercise it rather than only `python -m`.
    suffix = ".exe" if sys.platform == "win32" else ""
    script = Path(sysconfig.get_path("scripts")) / f"ctstudio{suffix}"
    assert script.is_file(), f"console script missing: {script} (run `uv sync`)"
    result = _run([str(script), "--version"])
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"ctstudio {__version__}"


def test_version_does_not_import_qt() -> None:
    # `--version` must stay cheap; P1-T06 lazy-imports PySide6 only on GUI paths.
    probe = (
        "import sys\n"
        "from ctstudio.__main__ import main\n"
        "try:\n"
        "    main(['--version'])\n"
        "except SystemExit:\n"
        "    pass\n"
        "print(sorted(m for m in sys.modules if m.split('.')[0] in {'PySide6', 'shiboken6'}))\n"
    )
    result = _run([sys.executable, "-c", probe])
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "[]"


def test_starting_does_not_read_the_package_metadata() -> None:
    """Deep Clean #1 step c: the version is read on first use, not at every start.

    ``importlib.metadata`` cost about 0.14 s of each start; CLI commands skip it unless
    ``--version`` is given (the window's side is in tests/gui/test_shell.py).
    """
    probe = (
        "import sys\n"
        "import ctstudio, ctstudio.cli\n"
        "from ctstudio.__main__ import _build_parser\n"
        "args = _build_parser().parse_args(['status', '.'])\n"
        "print('importlib.metadata' in sys.modules, 'version' in vars(args))\n"
        "print(ctstudio.__version__ == ctstudio.version())\n"
    )
    result = _run([sys.executable, "-c", probe])
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["False", "False", "True"]


def test_version_takes_no_value(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        main(["--version=x"])
    assert exited.value.code == 2
    assert "ignored explicit argument 'x'" in capsys.readouterr().err


def test_other_missing_names_are_still_missing() -> None:
    import ctstudio

    assert not hasattr(ctstudio, "__no_such_name__")
    assert ctstudio.version() == _pyproject_version()


def _finds(present: bool) -> Callable[[str], bool]:
    def loads(name: str) -> bool:
        assert name == "libxcb-cursor.so.0"
        return present

    return loads


@pytest.mark.parametrize(
    ("platform", "environ", "present", "missing"),
    [
        ("linux", {}, False, True),
        ("linux", {"QT_QPA_PLATFORM": "xcb"}, False, True),
        ("linux", {"XDG_SESSION_TYPE": "x11"}, False, True),
        ("linux", {"QT_QPA_PLATFORM": "xcb", "XDG_SESSION_TYPE": "wayland"}, False, True),
        ("linux", {}, True, False),
        ("linux", {"XDG_SESSION_TYPE": "wayland"}, False, False),
        ("linux", {"QT_QPA_PLATFORM": "offscreen"}, False, False),
        ("linux", {"QT_QPA_PLATFORM": "wayland"}, False, False),
        ("win32", {}, False, False),
        ("darwin", {}, False, False),
    ],
)
def test_a_missing_xcb_cursor_library_is_named_before_qt_starts(
    platform: str, environ: dict[str, str], present: bool, missing: bool
) -> None:
    problem = missing_window_library(platform, environ, _finds(present))
    assert problem == (XCB_CURSOR_MISSING if missing else None)


def test_the_message_says_what_to_install() -> None:
    assert XCB_CURSOR_MISSING.splitlines()[0] == (
        "CT Studio cannot open its window: the system library libxcb-cursor0 is missing."
    )
    assert "sudo apt install libxcb-cursor0" in XCB_CURSOR_MISSING


def test_the_window_does_not_start_without_the_library(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import ctstudio.__main__ as entry

    monkeypatch.setattr(entry, "missing_window_library", lambda: XCB_CURSOR_MISSING)
    started: list[object] = []
    fake_app = types.ModuleType("ctstudio.gui.app")
    fake_app.run_gui = lambda *args: started.append(args) or 0  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ctstudio.gui.app", fake_app)
    assert main([]) == 1
    assert capsys.readouterr().err == XCB_CURSOR_MISSING + "\n"
    assert started == []


@pytest.mark.parametrize(("loadable", "expected"), [(False, XCB_CURSOR_MISSING), (True, None)])
def test_the_dynamic_loader_is_asked_by_default(
    monkeypatch: pytest.MonkeyPatch, loadable: bool, expected: str | None
) -> None:
    import ctypes

    asked: list[str] = []

    def cdll(name: str) -> object:
        asked.append(name)
        if not loadable:
            raise OSError(f"{name}: cannot open shared object file")
        return object()

    monkeypatch.setattr(ctypes, "CDLL", cdll)
    assert (missing_window_library("linux", {}), asked) == (expected, ["libxcb-cursor.so.0"])


def test_commands_and_version_never_ask_for_the_window_library(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import ctstudio.__main__ as entry

    monkeypatch.setattr(entry, "missing_window_library", lambda: XCB_CURSOR_MISSING)

    def fake_cli(args: argparse.Namespace) -> int:
        return 7 if args.command == "doctor" else 8

    monkeypatch.setattr(entry, "_cli", fake_cli)
    assert main(["doctor"]) == 7
    with pytest.raises(SystemExit) as exited:
        main(["--version"])
    assert exited.value.code == 0
