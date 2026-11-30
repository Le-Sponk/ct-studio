"""HC1 repair: on Linux, a Windows editor's ``.exe`` needs no execute bit (Wine starts it).

An editor installed through Wine, or copied from a Windows drive, usually has the bit off,
and Settings -> Tools refused it as "not a program". Everything else still needs the bit.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from test_tool_discovery import environment, executable

from ctstudio.core.errors import ToolNotFound
from ctstudio.core.tools.discovery import DiscoveryEnvironment, ToolLocation, discover
from ctstudio.core.tools.registry import TOOL_BY_ID


def _no_execute_bit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every file lacks the execute bit (also on Windows, where os.access cannot show it)."""
    from ctstudio.core.tools import discovery

    def access(_path: object, _mode: int) -> bool:
        return False

    monkeypatch.setattr(discovery.os, "access", access)


def found_or_none(
    tool: str, env: DiscoveryEnvironment, configured: Path
) -> ToolLocation | ToolNotFound | None:
    """discover's answer, or the refusal it raised (so a wrong refusal fails an assert)."""
    try:
        return discover(TOOL_BY_ID[tool], configured=configured, environment=env)
    except ToolNotFound as exc:
        return exc


def test_a_windows_editor_needs_no_execute_bit_on_linux(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """HC1: an editor installed through Wine has no execute bit; Wine starts it anyway."""
    _no_execute_bit(monkeypatch)
    env = environment(tmp_path, "linux", path=str(Path("~/bin")))
    exe = executable(tmp_path / "drive_c" / "Lorenzi's KMP Editor.EXE")
    chosen = found_or_none("kmp_editor_lorenzi", env, exe)
    assert isinstance(chosen, ToolLocation), chosen
    assert (chosen.path, chosen.source, chosen.launcher) == (exe.resolve(), "setting", "wine")


def test_a_windows_editor_on_path_or_in_the_dev_folder_needs_no_execute_bit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_execute_bit(monkeypatch)
    env = environment(tmp_path, "linux")
    on_path = executable(env.home / "bin" / "BrawlCrate.exe")
    found = discover(TOOL_BY_ID["brawlcrate"], environment=env)
    assert found is not None and (found.path, found.launcher) == (on_path.resolve(), "wine")
    dev = tmp_path / "dev"
    lorenzi = executable(dev / "s7-lorenzi-win" / "Lorenzi's KMP Editor.exe")
    found = discover(
        TOOL_BY_ID["kmp_editor_lorenzi"], environment=env, include_dev=True, dev_root=dev
    )
    assert found is not None and (found.path, found.launcher) == (lorenzi.resolve(), "wine")


@pytest.mark.parametrize(
    ("tool", "name"),
    [("wszst", "wszst.exe"), ("brawlcrate", "BrawlCrate"), ("blender", "blender")],
    ids=["command-line exe", "editor without .exe", "linux program"],
)
def test_other_files_still_need_the_execute_bit_on_linux(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool: str, name: str
) -> None:
    _no_execute_bit(monkeypatch)
    env = environment(tmp_path, "linux")
    file = executable(tmp_path / "chosen" / name)
    refused = None
    try:
        discover(TOOL_BY_ID[tool], configured=file, environment=env)
    except ToolNotFound as exc:
        refused = exc
    assert refused is not None


def test_a_missing_windows_editor_is_still_refused_on_linux(tmp_path: Path) -> None:
    env = environment(tmp_path, "linux")
    refused = None
    try:
        discover(TOOL_BY_ID["brawlcrate"], configured=tmp_path / "gone.exe", environment=env)
    except ToolNotFound as exc:
        refused = exc
    assert refused is not None
