"""P6-T03: the manifest lists the image files the ``.blend`` uses from disk (``images``)."""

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

KCL = ExportResult("kcl", "course.kcl", 5, 292, 0.01)


def _manifest(images: tuple[str, ...]) -> ExportManifest:
    return ExportManifest("5.2.2", "1.12.0", "ffa905f", (KCL,), 1.5, images=images)


def _document(tmp_path: Path, images: object) -> Path:
    path = tmp_path / "export_manifest.json"
    write_manifest(path, _manifest(()))
    document = json.loads(path.read_text(encoding="utf-8"))
    document["images"] = images
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _refusal(path: Path) -> str | None:
    try:
        read_manifest(path)
    except BridgeFileError as exc:
        return exc.reason
    return None


def test_the_images_read_back_exactly_as_written(tmp_path: Path) -> None:
    images = (str(tmp_path / "textures é" / "road.png"), str(tmp_path / "sky.png"))
    path = tmp_path / "export_manifest.json"
    write_manifest(path, _manifest(images))
    assert read_manifest(path) == _manifest(images)
    assert json.loads(path.read_text(encoding="utf-8"))["images"] == list(images)


def test_a_manifest_without_images_lists_none(tmp_path: Path) -> None:
    path = _document(tmp_path, [])
    document = json.loads(path.read_text(encoding="utf-8"))
    del document["images"]
    path.write_text(json.dumps(document), encoding="utf-8")
    assert read_manifest(path).images == ()


@pytest.mark.parametrize(
    ("images", "reason"),
    [
        (["textures/road.png"], "'images' must list absolute paths"),
        (["road.png"], "'images' must list absolute paths"),
        ([""], "'images' must list absolute paths"),
        ("road.png", "'images' must be a list"),
        ([1], "'images' must be a list of text"),
    ],
)
def test_reading_refuses_images_that_are_not_absolute_paths(
    tmp_path: Path, images: object, reason: str
) -> None:
    assert _refusal(_document(tmp_path, images)) == reason


def test_reading_refuses_an_image_path_with_a_nul_character(tmp_path: Path) -> None:
    path = _document(tmp_path, [str(tmp_path / "road.png") + "\x00"])
    assert _refusal(path) == "'images' must list absolute paths"


@pytest.mark.parametrize("image", ["road.png", "textures/road.png", "\x00"])
def test_a_manifest_with_an_image_the_reader_would_refuse_is_never_written(
    tmp_path: Path, image: str
) -> None:
    path = tmp_path / "export_manifest.json"
    images = (str(tmp_path / "ok.png"), image if image != "\x00" else str(tmp_path / "\x00"))
    with pytest.raises(ValueError, match="images must be absolute paths"):
        write_manifest(path, _manifest(images))
    assert not path.exists()
