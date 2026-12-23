"""HookTrust on its own (P7-GATE review): the folder key and a trust folder that cannot be made."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ctstudio.core.build.hook_trust import HookTrust
from ctstudio.core.errors import ProjectError


def test_the_same_folder_however_it_is_written_is_one_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "Pistë"
    (root / "sub").mkdir(parents=True)
    trust = HookTrust(tmp_path / "config" / "hook_trust.json", {})
    trust.allow(root, {"post_stage": "f1"})
    assert trust.allows(root / "sub" / "..", "post_stage", "f1")
    monkeypatch.chdir(tmp_path)
    assert trust.allows(Path("Pistë"), "post_stage", "f1")
    if os.name == "nt":  # one folder on Windows whatever its letter case
        assert trust.allows(Path(str(root).upper()), "post_stage", "f1")
    assert not trust.allows(tmp_path / "other", "post_stage", "f1")
    assert not trust.allows(root, "post_build", "f1")
    assert not trust.allows(root, "post_stage", "f2")
    again = HookTrust.load(trust.path)
    assert again.allows(root / "sub" / "..", "post_stage", "f1")


def test_a_trust_folder_that_cannot_be_made_is_said_plainly(tmp_path: Path) -> None:
    blocker = tmp_path / "config"
    blocker.write_text("a file where the folder should be", encoding="utf-8")
    trust = HookTrust(blocker / "hook_trust.json", {})
    with pytest.raises(ProjectError) as caught:
        trust.allow(tmp_path, {"post_stage": "f"})
    assert caught.value.user_message == (
        "Could not make the folder for hook_trust.json, so the scripts were not allowed."
    )
    assert caught.value.hint == f"Check that {blocker} can be a folder you may write to."
    assert blocker.read_text(encoding="utf-8") == "a file where the folder should be"
