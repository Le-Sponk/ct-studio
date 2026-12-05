"""Bridge files in general (P6-T01a): kind, format version and damaged-file refusals."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ctstudio.core.bridge.files import BRIDGE_VERSION, BridgeFileError
from ctstudio.core.bridge.result import read_failure, read_manifest

ERROR = {"schema": "ctstudio-bridge-error", "version": 1, "stage": "job", "message": "m"}


def _write(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "error.json"
    path.write_bytes(data)
    return path


def _refusal(path: Path) -> str | None:
    """The reason ``path`` was refused, or None (asserted, so a lost refusal is caught)."""
    try:
        read_failure(path)
    except BridgeFileError as exc:
        assert exc.path == path
        return exc.reason
    except Exception as exc:  # any other error is a lost refusal: a failed assertion
        raise AssertionError(f"refused with {type(exc).__name__}, not BridgeFileError") from exc
    return None


def test_a_well_formed_file_is_read(tmp_path: Path) -> None:
    assert read_failure(_write(tmp_path, json.dumps(ERROR).encode())).message == "m"


def test_a_missing_file_is_named_and_explained(tmp_path: Path) -> None:
    path = tmp_path / "export_manifest.json"
    error: BridgeFileError | None = None
    try:
        read_manifest(path)
    except BridgeFileError as exc:
        error = exc
    assert error is not None, "a missing file was read"
    assert error.reason == "the file is missing"
    assert error.user_message == (
        "Could not read the Blender export file export_manifest.json: the file is missing."
    )
    assert error.hint == "Export again. If it keeps happening, copy the details and report it."
    assert error.details == str(path)


def test_a_file_that_cannot_be_read_says_why(tmp_path: Path) -> None:
    folder = tmp_path / "error.json"
    folder.mkdir()
    assert (_refusal(folder) or "").startswith("the file could not be read (")


@pytest.mark.parametrize(
    "data",
    [
        b"{",
        b"\xff\xfe{}",
        b'{"schema": NaN}',
        b'{"version": Infinity}',
        b'{"schema": 1e999}',
        b'{"schema": 1' + b"0" * 400 + b"}",
        b"",
        b"[" * 100_000,
    ],
    ids=["cut-off", "not-utf8", "nan", "infinity", "overflow", "int-overflow", "empty", "deep"],
)
def test_text_that_is_not_json_is_refused(tmp_path: Path, data: bytes) -> None:
    assert _refusal(_write(tmp_path, data)) == "it is not valid JSON"


def test_json_that_is_not_an_object_is_refused(tmp_path: Path) -> None:
    assert _refusal(_write(tmp_path, b'["error"]')) == "it is not a JSON object"


@pytest.mark.parametrize("schema", ["ctstudio-bridge-manifest", None, 1])
def test_another_kind_of_file_is_refused(tmp_path: Path, schema: object) -> None:
    path = _write(tmp_path, json.dumps({**ERROR, "schema": schema}).encode())
    assert _refusal(path) == "it is not a ctstudio-bridge-error file"


@pytest.mark.parametrize("version", [None, "1", True, 0, -1, 1.0])
def test_a_missing_or_invalid_format_version_is_refused(tmp_path: Path, version: object) -> None:
    path = _write(tmp_path, json.dumps({**ERROR, "version": version}).encode())
    assert _refusal(path) == "its format version is missing or invalid"


def test_a_newer_format_is_refused_rather_than_guessed(tmp_path: Path) -> None:
    newer = BRIDGE_VERSION + 1
    path = _write(tmp_path, json.dumps({**ERROR, "version": newer}).encode())
    assert _refusal(path) == f"it uses format {newer}; this CT Studio reads format 1"


def test_a_file_without_a_version_is_refused(tmp_path: Path) -> None:
    document = {key: value for key, value in ERROR.items() if key != "version"}
    path = _write(tmp_path, json.dumps(document).encode())
    assert _refusal(path) == "its format version is missing or invalid"
