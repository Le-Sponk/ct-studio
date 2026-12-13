"""Reading and writing the bridge's JSON files, with typed refusals (docs/dev/BRIDGE.md).

Every file is one JSON object with ``schema`` (which file it is) and ``version`` (its format).
A reader refuses a newer format instead of guessing what new fields mean.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import NoReturn, TypeGuard, cast

from ctstudio.core.errors import CTStudioError
from ctstudio.core.fsutil import atomic_write_bytes, atomic_write_text

BRIDGE_VERSION = 1
# run_job.py's exit codes besides 0 (blender_bridge/runner.py; core/bridge/run.py reads them).
BRIDGE_FAILED = 3  # error.json was written
USAGE = 2  # not given exactly one path to a job.json; nothing written
JOB_NAME = "job.json"
MANIFEST_NAME = "export_manifest.json"
ERROR_NAME = "error.json"
INSPECTION_NAME = "inspection.json"  # an inspection job's result (P6-T02a)
# The preview mesh (P6-T01d): numpy's .npz, or the binary fallback written without numpy.
PREVIEW_NPZ = "preview_mesh.npz"
PREVIEW_BIN = "preview_mesh.bin"
PREVIEW_MAGIC = b"CTPM"
PREVIEW_VERSION = 1

OptionValue = bool | int | float | str


class BridgeFileError(CTStudioError):
    """A bridge file is missing, damaged, of another kind or from a newer CT Studio."""

    def __init__(self, path: Path, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(
            f"Could not read the Blender export file {path.name}: {reason}.",
            hint="Try again. If it happens again, use Copy details and report it.",
            details=str(path),
        )


def write_file(path: Path, data: bytes) -> None:
    """Write a bridge file atomically (the Blender side may import only the bridge packages)."""
    atomic_write_bytes(path, data)


def _refuse_constant(name: str) -> NoReturn:
    raise ValueError(f"{name} is not JSON")


def _finite_float(text: str) -> float:
    """A JSON number as a float; one too large for a float (``1e999``) is refused."""
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"{text} is too large")
    return value


def _fits_float(value: int) -> bool:
    try:
        float(value)
    except OverflowError:
        return False
    return True


def _finite_int(text: str) -> int:
    """A JSON whole number; one too large for a float (a 400-digit literal) is refused."""
    value = int(text)
    if not _fits_float(value):
        raise ValueError("whole number is too large")
    return value


def _object(value: object) -> Mapping[str, object] | None:
    """``value`` as a JSON object (JSON keys are always text), or None."""
    return cast(dict[str, object], value) if isinstance(value, dict) else None


def _array(value: object) -> list[object] | None:
    return cast(list[object], value) if isinstance(value, list) else None


def read_document(path: Path, schema: str) -> Fields:
    """Return the top-level fields of ``path`` after checking its kind and format version."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise BridgeFileError(path, "the file is missing") from None
    except OSError as exc:
        raise BridgeFileError(path, f"the file could not be read ({exc.strerror or exc})") from exc
    try:
        data = _object(
            json.loads(
                raw.decode("utf-8"),
                parse_constant=_refuse_constant,
                parse_float=_finite_float,
                parse_int=_finite_int,
            )
        )
    # UnicodeDecodeError and JSONDecodeError are both ValueErrors; deep nesting recurses
    except (ValueError, RecursionError):
        raise BridgeFileError(path, "it is not valid JSON") from None
    if data is None:
        raise BridgeFileError(path, "it is not a JSON object")
    if data.get("schema") != schema:
        raise BridgeFileError(path, f"it is not a {schema} file")
    _check_version(path, data.get("version"))
    return Fields(path, data)


def _check_version(path: Path, version: object) -> None:
    if type(version) is not int or version < 1:
        raise BridgeFileError(path, "its format version is missing or invalid")
    if version > BRIDGE_VERSION:
        raise BridgeFileError(
            path, f"it uses format {version}; this CT Studio reads format {BRIDGE_VERSION}"
        )


def write_document(path: Path, schema: str, body: Mapping[str, object]) -> None:
    """Write ``body`` with its ``schema`` and ``version`` atomically as UTF-8 JSON.

    ValueError for NaN, infinity or a whole number too large for a float: the reader refuses
    them, so the writer never produces them.
    """
    document = {"schema": schema, "version": BRIDGE_VERSION, **body}
    text = json.dumps(document, indent=2, allow_nan=False)
    json.loads(text, parse_int=_finite_int)
    atomic_write_text(path, text + "\n")


class Fields:
    """Typed access to one JSON object; every refusal names the file and the field."""

    def __init__(self, path: Path, raw: Mapping[str, object], where: str = "") -> None:
        self.path = path
        self._raw = raw
        self._where = where

    def bad(self, key: str, problem: str) -> BridgeFileError:
        return BridgeFileError(self.path, f"'{self._where}{key}' {problem}")

    def _get(self, key: str) -> object:
        if key not in self._raw:
            raise self.bad(key, "is missing")
        return self._raw[key]

    def text(self, key: str) -> str:
        value = self._get(key)
        if not isinstance(value, str):
            raise self.bad(key, "must be text")
        return value

    def optional_text(self, key: str) -> str | None:
        return None if self._raw.get(key) is None else self.text(key)

    def flag(self, key: str) -> bool:
        value = self._get(key)
        if not isinstance(value, bool):
            raise self.bad(key, "must be true or false")
        return value

    def count(self, key: str) -> int:
        value = self._get(key)
        if type(value) is not int or value < 0:
            raise self.bad(key, "must be a whole number of 0 or more")
        return value

    def seconds(self, key: str) -> float:
        value = self._number(key, self._get(key))
        if value < 0:
            raise self.bad(key, "must be 0 or more")
        return value

    def _number(self, key: str, value: object) -> float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise self.bad(key, "must be a number")
        return float(value)

    def texts(self, key: str) -> tuple[str, ...]:
        """A list of text; missing means empty (lists are optional everywhere)."""
        items = self._list(key)
        if not all(isinstance(item, str) for item in items):
            raise self.bad(key, "must be a list of text")
        return tuple(str(item) for item in items)

    def records(self, key: str) -> tuple[Fields, ...]:
        records: list[Fields] = []
        for index, item in enumerate(self._list(key)):
            record = _object(item)
            if record is None:
                raise self.bad(f"{key}[{index}]", "must be a JSON object")
            records.append(Fields(self.path, record, f"{self._where}{key}[{index}]."))
        return tuple(records)

    def record(self, key: str) -> Fields:
        """A nested JSON object; missing means empty (P6-T04b ``checks``)."""
        given = _object(self._raw.get(key, {}))
        if given is None:
            raise self.bad(key, "must be a JSON object")
        return Fields(self.path, given, f"{self._where}{key}.")

    def _list(self, key: str) -> list[object]:
        items = _array(self._raw.get(key, []))
        if items is None:
            raise self.bad(key, "must be a list")
        return items

    def extent(self, key: str) -> tuple[float, float, float] | None:
        value = self._raw.get(key)
        if value is None:
            return None
        items = _array(value)
        if items is None or len(items) != 3:
            raise self.bad(key, "must be a list of three numbers")
        x, y, z = (self._number(key, item) for item in items)
        return (x, y, z)

    def text_table(self, key: str) -> dict[str, str]:
        """A JSON object of text values; missing means empty."""
        given = _object(self._raw.get(key, {}))
        if given is None:
            raise self.bad(key, "must be a JSON object")
        table: dict[str, str] = {}
        for name, item in given.items():
            if not isinstance(item, str):
                raise self.bad(f"{key}.{name}", "must be text")
            table[name] = item
        return table

    def options(self, key: str) -> dict[str, OptionValue]:
        given = _object(self._raw.get(key, {}))
        if given is None:
            raise self.bad(key, "must be a JSON object")
        checked: dict[str, OptionValue] = {}
        for name, item in given.items():
            if not is_option_value(item):
                raise self.bad(f"{key}.{name}", "must be true, false, a number or text")
            checked[name] = item
        return checked


def is_option_value(value: object) -> TypeGuard[OptionValue]:
    """True for a JSON scalar the add-on's option fields accept; NaN, infinity and whole
    numbers too large for a float are not."""
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, int) and not isinstance(value, bool):
        return _fits_float(value)
    return isinstance(value, bool | str)
