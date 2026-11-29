"""Deep Clean #1 consistency pass: user-facing wording is plain and finished.

Messages end with a full stop, say "folder" (not "directory"), avoid "hash" and "stat",
and hints ask the user to "try again" (not "retry").
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

from ctstudio.core import fsutil
from ctstudio.core.errors import ProjectError
from ctstudio.core.fsutil import Fingerprint, ensure_inside, hash_file
from ctstudio.core.tools import folders, process

SRC = Path(__file__).resolve().parents[2] / "src" / "ctstudio"


def _refused(call: object) -> ProjectError:
    assert callable(call)
    refused: ProjectError | None = None
    try:
        call()
    except ProjectError as exc:
        refused = exc
    assert refused is not None, "nothing was refused"
    return refused


def test_opening_a_missing_folder_says_folder(tmp_path: Path) -> None:
    exc = _refused(lambda: folders.open_folder(tmp_path / "gone"))
    assert exc.user_message.endswith("is not an existing folder."), exc.user_message
    assert "directory" not in exc.user_message


def test_a_folder_opener_that_fails_says_could_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> int:
        raise OSError("no opener")

    def opener() -> tuple[Path, float]:  # any computer, with or without a desktop opener
        return Path(sys.executable), 0.0

    monkeypatch.setattr(folders, "_opener", opener)
    monkeypatch.setattr(folders.process, "launch_detached", broken)
    exc = _refused(lambda: folders.open_folder(tmp_path))
    assert exc.user_message == f"Could not open folder {tmp_path.resolve()}: no opener.", (
        exc.user_message
    )


def test_a_reason_that_already_ends_a_sentence_gets_no_second_full_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> int:
        raise RuntimeError("The opener crashed.")

    def opener() -> tuple[Path, float]:
        return Path(sys.executable), 0.0

    monkeypatch.setattr(folders, "_opener", opener)
    monkeypatch.setattr(folders.process, "launch_detached", broken)
    exc = _refused(lambda: folders.open_folder(tmp_path))
    assert exc.user_message.endswith(": The opener crashed."), exc.user_message


def test_a_missing_working_folder_is_a_finished_sentence(tmp_path: Path) -> None:
    exc = _refused(lambda: process.launch_detached([sys.executable], cwd=tmp_path / "gone"))
    assert exc.user_message == f"The working folder does not exist: {tmp_path / 'gone'}.", (
        exc.user_message
    )


def test_file_checks_avoid_hash_and_stat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing = tmp_path / "part.szs"
    assert (_refused(lambda: hash_file(missing)).user_message) == "Could not read part.szs."
    assert (
        _refused(lambda: Fingerprint.from_path(missing)).user_message
    ) == "Could not read the size and date of part.szs."

    def looping(_self: Path, strict: bool = False) -> Path:
        raise RuntimeError("Symlink loop")

    with monkeypatch.context() as patched:  # only around the call: pytest resolves paths too
        patched.setattr(Path, "resolve", looping)
        refused = _refused(lambda: ensure_inside(tmp_path, missing))
    assert refused.user_message == "Could not find the project path."


def test_a_file_gone_after_reading_names_size_and_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "part.szs"
    path.write_bytes(b"data")
    stat = path.stat()

    def read_then_delete(file: Path) -> str:
        file.unlink()
        return "digest"

    monkeypatch.setattr(fsutil, "hash_file", read_then_delete)
    fsutil._cached_digest.cache_clear()  # pyright: ignore[reportPrivateUsage]
    exc = _refused(lambda: fsutil._cached_digest(path, stat.st_size, stat.st_mtime_ns))  # pyright: ignore[reportPrivateUsage]
    assert exc.user_message == "Could not read the size and date of part.szs after reading it."


def _strings(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]


def test_hints_say_try_again_not_retry() -> None:
    ending = re.compile(r"[;,] (then )?retry\.|again, then try again")
    found = [
        f"{path.relative_to(SRC)}: {text!r}"
        for path in SRC.rglob("*.py")
        for text in _strings(path)
        if ending.search(text)
    ]
    assert found == []
