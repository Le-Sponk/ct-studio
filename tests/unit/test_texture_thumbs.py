"""Thumbnails of course textures (P7-T03a): made once per picture content, shape kept."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from ctstudio.core.errors import ProjectError
from ctstudio.core.textures import thumbs
from ctstudio.core.textures.analyze import FORMAT_HINT, READ_HINT, TextureReadError
from ctstudio.core.textures.thumbs import thumbnail

pytestmark = pytest.mark.timeout(60)

if sys.platform == "win32":
    AS_ROOT = False
else:
    AS_ROOT = os.geteuid() == 0


def picture(folder: Path, name: str, size: tuple[int, int], colour: tuple[int, ...]) -> Path:
    path = folder / name
    Image.new("RGBA", size, colour).save(path)
    return path


def opened(path: Path) -> Image.Image:
    with Image.open(path) as image:
        image.load()
        return image


def test_thumbnail_keeps_shape_and_transparency(tmp_path: Path) -> None:
    root = tmp_path / "Projekt é"
    source = picture(tmp_path, "road.png", (256, 128), (200, 40, 10, 128))
    made = thumbnail(root, source)
    assert made.parent == root / ".ctstudio" / "thumbs"
    assert made.name.endswith("-64.png") and len(made.stem) == 32 + 3
    image = opened(made)
    assert (image.size, image.mode) == ((64, 32), "RGBA")
    assert np.abs(np.asarray(image, np.int16)[0, 0] - (200, 40, 10, 128)).max() <= 2
    assert opened(thumbnail(root, picture(tmp_path, "s.png", (8, 4), (1, 2, 3, 255)))).size == (
        8,
        4,
    ), "a small picture was enlarged"
    assert thumbs.THUMB_SIZE == 64 and thumbs.THUMBS_DIR == ".ctstudio/thumbs"


def test_thumbnail_size(tmp_path: Path) -> None:
    source = picture(tmp_path, "road.png", (100, 300), (1, 2, 3, 255))
    made = thumbnail(tmp_path, source, size=30)
    assert made.name.endswith("-30.png") and opened(made).size == (10, 30)


def test_made_once_per_content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = picture(tmp_path, "road.png", (32, 32), (9, 9, 9, 255))
    first = thumbnail(tmp_path, source)
    stamp = first.stat().st_mtime_ns
    writes: list[Path] = []
    real = thumbs.fsutil.atomic_write_bytes

    def counted(path: Path, data: bytes, *, expected: bytes | None = None) -> None:
        writes.append(path)
        real(path, data, expected=expected)

    monkeypatch.setattr(thumbs.fsutil, "atomic_write_bytes", counted)
    copy = tmp_path / "copy.png"
    copy.write_bytes(source.read_bytes())
    assert thumbnail(tmp_path, copy) == first and thumbnail(tmp_path, source) == first
    assert writes == [] and first.stat().st_mtime_ns == stamp
    picture(tmp_path, "road.png", (32, 32), (250, 9, 9, 255))  # edited
    second = thumbnail(tmp_path, source)
    assert second != first and writes == [second]
    assert opened(second).getpixel((0, 0)) == (250, 9, 9, 255)


def test_palette_and_jpeg_pictures(tmp_path: Path) -> None:
    palette = Image.new("P", (128, 128), 1)
    palette.putpalette([255, 0, 0, 0, 0, 255] + [0] * 762)
    palette.save(tmp_path / "p.png", transparency=1)
    assert opened(thumbnail(tmp_path, tmp_path / "p.png")).getpixel((5, 5)) == (0, 0, 255, 0)
    pixels = np.zeros((512, 1024, 3), np.uint8)
    pixels[...] = (30, 120, 220)
    Image.fromarray(pixels).save(tmp_path / "j.jpg", quality=95)
    image = opened(thumbnail(tmp_path, tmp_path / "j.jpg"))
    assert image.size == (64, 32)
    assert np.abs(np.asarray(image, np.int16)[16, 32] - (30, 120, 220, 255)).max() <= 4


def test_16_bit_gray_is_scaled_not_clipped(tmp_path: Path) -> None:
    Image.fromarray(np.full((128, 128), 32768, np.uint16)).save(tmp_path / "w.png")
    pixel = opened(thumbnail(tmp_path, tmp_path / "w.png")).getpixel((10, 10))
    assert isinstance(pixel, tuple)
    assert np.abs(np.array(pixel, np.int16) - (128, 128, 128, 255)).max() <= 1, pixel


def test_thumbs_folder_that_cannot_be_looked_into(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = picture(tmp_path, "road.png", (8, 8), (1, 2, 3, 255))
    real = Path.stat

    def denied(self: Path, *, follow_symlinks: bool = True) -> os.stat_result:
        if self.name.endswith("-64.png"):
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, follow_symlinks=follow_symlinks)

    monkeypatch.setattr(Path, "stat", denied)
    try:
        refused: object = thumbnail(tmp_path, source)
    except Exception as exc:  # any other exception type must fail the assertion below
        refused = exc
    assert isinstance(refused, ProjectError), refused
    assert refused.user_message.startswith("Could not use the thumbnails folder: ")
    assert "Permission denied" in str(refused.details)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX folder permissions")
@pytest.mark.skipif(AS_ROOT, reason="root ignores folder permissions")
def test_thumbs_folder_without_search_permission(tmp_path: Path) -> None:
    source = picture(tmp_path, "road.png", (8, 8), (1, 2, 3, 255))
    folder = tmp_path / thumbs.THUMBS_DIR
    folder.mkdir(parents=True)
    folder.chmod(0o000)
    try:
        with pytest.raises(ProjectError, match="Could not use the thumbnails folder"):
            thumbnail(tmp_path, source)
    finally:
        folder.chmod(0o755)


def test_unreadable_pictures(tmp_path: Path) -> None:
    with pytest.raises(TextureReadError) as missing:
        thumbnail(tmp_path, tmp_path / "gone.png")
    assert missing.value.hint == READ_HINT
    junk = tmp_path / "junk.png"
    junk.write_bytes(b"not a picture")
    with pytest.raises(TextureReadError) as damaged:
        thumbnail(tmp_path, junk)
    assert damaged.value.hint == FORMAT_HINT
    assert not (tmp_path / thumbs.THUMBS_DIR).exists(), "a thumbnail was left for a bad picture"
