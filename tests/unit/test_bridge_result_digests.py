"""P6-T03: each export lists the SHA-256 of the texture files it wrote (``texture_sha256``)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.bridge.result import (
    ExportManifest,
    ExportResult,
    read_manifest,
    write_manifest,
)

ROAD = "a" * 64
SKY = "0123456789abcdef" * 4


def _dae(digests: dict[str, str]) -> ExportResult:
    return ExportResult(
        "dae", "course.dae", 4, 8, 0.1, textures=("road.png", "sky.png"), texture_sha256=digests
    )


def _manifest(digests: dict[str, str]) -> ExportManifest:
    return ExportManifest("5.2.2", "1.12.0", "ffa905f", (_dae(digests),), 1.5)


def test_the_digests_read_back_exactly_as_written(tmp_path: Path) -> None:
    path = tmp_path / "export_manifest.json"
    write_manifest(path, _manifest({"road.png": ROAD, "sky.png": SKY}))
    assert read_manifest(path) == _manifest({"road.png": ROAD, "sky.png": SKY})
    written = json.loads(path.read_text(encoding="utf-8"))["exports"][0]["texture_sha256"]
    assert written == {"road.png": ROAD, "sky.png": SKY}


def test_an_export_without_digests_has_none(tmp_path: Path) -> None:
    path = tmp_path / "export_manifest.json"
    write_manifest(path, _manifest({}))
    document = json.loads(path.read_text(encoding="utf-8"))
    del document["exports"][0]["texture_sha256"]
    path.write_text(json.dumps(document), encoding="utf-8")
    assert dict(read_manifest(path).exports[0].texture_sha256) == {}


def _refusal(tmp_path: Path, digests: object) -> str | None:
    path = tmp_path / "export_manifest.json"
    write_manifest(path, _manifest({}))
    document = json.loads(path.read_text(encoding="utf-8"))
    document["exports"][0]["texture_sha256"] = digests
    path.write_text(json.dumps(document), encoding="utf-8")
    try:
        read_manifest(path)
    except BridgeFileError as exc:
        return exc.reason
    return None


BAD = "'exports[0].texture_sha256' must give a SHA-256 for listed textures only"


@pytest.mark.parametrize(
    ("digests", "reason"),
    [
        ({"grass.png": ROAD}, BAD),
        ({"road.png": ROAD.upper()}, BAD),
        ({"road.png": ROAD[:-1]}, BAD),
        ({"road.png": "g" * 64}, BAD),
        ({"road.png": 1}, "'exports[0].texture_sha256.road.png' must be text"),
        (["road.png"], "'exports[0].texture_sha256' must be a JSON object"),
    ],
)
def test_reading_refuses_digests_that_do_not_fit(
    tmp_path: Path, digests: object, reason: str
) -> None:
    assert _refusal(tmp_path, digests) == reason


@pytest.mark.parametrize("digests", [{"grass.png": ROAD}, {"road.png": "x"}])
def test_digests_the_reader_would_refuse_are_never_written(
    tmp_path: Path, digests: dict[str, str]
) -> None:
    path = tmp_path / "export_manifest.json"
    with pytest.raises(ValueError, match="texture digests"):
        write_manifest(path, _manifest(digests))
    assert not path.exists()
