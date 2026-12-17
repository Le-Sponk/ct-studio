"""Texture analysis (P7-T02): pictures that cannot be read, and many pictures at once."""

from __future__ import annotations

import struct
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from test_texture_analyze import Counting, outcome, rgba, save

from ctstudio.core.textures import analyze
from ctstudio.core.textures.analyze import TextureAnalysis, TextureAnalyzer, TextureReadError

pytestmark = pytest.mark.timeout(60)


def refused(path: Path) -> TextureReadError:
    raised = outcome(lambda: TextureAnalyzer().analyze(path))
    assert isinstance(raised, TextureReadError), raised
    return raised


def test_missing_picture(tmp_path: Path) -> None:
    raised = refused(tmp_path / "road.png")
    assert raised.user_message.startswith("The picture road.png could not be read: ")
    assert str(tmp_path / "road.png") in raised.user_message
    assert raised.hint == analyze.READ_HINT
    assert raised.path == tmp_path / "road.png"
    assert raised.details


@pytest.mark.parametrize("body", [b"not a picture", b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"])
def test_not_a_picture(tmp_path: Path, body: bytes) -> None:
    path = tmp_path / "road.png"
    path.write_bytes(body)
    raised = refused(path)
    assert raised.user_message == (
        f"The picture road.png is not a picture CT Studio can read: {path}."
    )
    assert raised.hint == analyze.FORMAT_HINT
    assert raised.path == path
    assert raised.details


def test_damaged_picture(tmp_path: Path) -> None:
    noise = np.random.default_rng(1).integers(0, 256, (64, 64, 4), np.uint8)
    path = save(tmp_path, "road.png", noise)
    data = bytearray(path.read_bytes())
    data[data.index(b"IDAT") + 10] ^= 0xFF
    path.write_bytes(bytes(data))
    assert refused(path).hint == analyze.FORMAT_HINT


def test_picture_too_large_to_open(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = save(tmp_path, "huge.png", rgba(64, 64, (0, 0, 0, 255)))
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)  # Pillow refuses over twice this
    raised = refused(path)
    assert raised.user_message == f"The picture huge.png is too large to open: {path}."
    assert (
        raised.hint
        == analyze.SIZE_HINT
        == ("Scale it down to 1024 pixels per side or less in an image editor.")
    )
    assert raised.details


def test_truncated_picture(tmp_path: Path) -> None:
    noise = np.random.default_rng(1).integers(0, 256, (64, 64, 4), np.uint8)
    path = save(tmp_path, "road.png", noise)
    path.write_bytes(path.read_bytes()[:-200])
    assert refused(path).hint == analyze.FORMAT_HINT


def test_analyze_all_keeps_order_and_reports_each_failure(tmp_path: Path) -> None:
    good = [save(tmp_path, f"{n}.png", rgba(4, 4 + n, (n, n, n, 255))) for n in range(5)]
    paths = [good[0], tmp_path / "missing.png", *good[1:]]
    results = outcome(lambda: TextureAnalyzer().analyze_all(paths, workers=3))
    assert isinstance(results, list), results
    assert len(results) == len(paths)
    missing = results[1]
    assert isinstance(missing, TextureReadError)
    assert missing.path == tmp_path / "missing.png"
    widths = [r.width for r in results if isinstance(r, TextureAnalysis)]
    assert widths == [4, 5, 6, 7, 8]


def test_analyze_all_shares_the_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    counting = Counting(monkeypatch)
    analyzer = TextureAnalyzer()
    path = save(tmp_path, "a.png", rgba(4, 4, (1, 1, 1, 255)))
    expected = analyzer.analyze(path)
    assert analyzer.analyze_all([path, path, path]) == [expected] * 3
    assert counting.calls == 1
    assert analyzer.analyze_all([]) == []


def test_folder_is_named_as_a_folder(tmp_path: Path) -> None:
    folder = tmp_path / "road.png"
    folder.mkdir()
    raised = refused(folder)
    assert (
        raised.user_message == f"The picture road.png could not be read: {folder} (it is a folder)."
    )
    assert raised.hint == analyze.READ_HINT


def test_details_name_the_file(tmp_path: Path) -> None:
    path = tmp_path / "road.png"
    path.write_bytes(b"not a picture")
    assert str(refused(path).details).startswith(f"{path}: ")
    assert str(refused(tmp_path / "gone.png").details).startswith(f"{tmp_path / 'gone.png'}: ")


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def ztxt_bomb(tmp_path: Path) -> Path:
    """A PNG whose text chunk unpacks to 2 MiB: Pillow raises ValueError, not OSError."""
    path = save(tmp_path, "text.png", rgba(4, 4, (1, 2, 3, 255)))
    data = path.read_bytes()
    after_header = 8 + 25  # signature, then the IHDR chunk
    text = chunk(b"zTXt", b"Comment\0\0" + zlib.compress(b"a" * 2 * 1024 * 1024))
    path.write_bytes(data[:after_header] + text + data[after_header:])
    return path


def test_any_decoder_failure_is_a_read_error(tmp_path: Path) -> None:
    path = ztxt_bomb(tmp_path)
    raised = refused(path)
    assert raised.hint == analyze.FORMAT_HINT
    assert "ValueError" in str(raised.details)
    good = save(tmp_path, "good.png", rgba(4, 8, (1, 1, 1, 255)))
    results = outcome(lambda: TextureAnalyzer().analyze_all([good, path, good]))
    assert isinstance(results, list), results
    assert [type(r) for r in results] == [TextureAnalysis, TextureReadError, TextureAnalysis]


def test_out_of_memory_is_a_size_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def no_memory(picture: Image.Image) -> object:
        raise MemoryError

    monkeypatch.setattr(analyze, "_planes", no_memory)
    raised = refused(save(tmp_path, "road.png", rgba(4, 4, (1, 1, 1, 255))))
    assert raised.hint == analyze.SIZE_HINT
    assert raised.user_message.startswith("The picture road.png is too large to open")


def huge_header(tmp_path: Path, width: int, height: int) -> Path:
    """A PNG that declares ``width`` x ``height`` but holds a tiny, unusable picture."""
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    body = zlib.compress(bytes(64))
    path = tmp_path / "huge.png"
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", body) + chunk(b"IEND", b"")
    )
    return path


def test_pixel_limit_refuses_before_decoding(tmp_path: Path) -> None:
    """Over 8192 x 8192 pixels is refused from the header alone (no 256 MiB decode)."""
    assert analyze.MAX_PIXELS == 8192 * 8192
    path = huge_header(tmp_path, 9000, 8000)
    raised = refused(path)
    assert raised.user_message == f"The picture huge.png is too large to open: {path} (9000x8000)."
    assert raised.hint == analyze.SIZE_HINT
    at_limit = refused(huge_header(tmp_path, 8192, 8192))  # allowed through, then unreadable
    assert at_limit.hint == analyze.FORMAT_HINT


@pytest.mark.parametrize(("cpus", "expected"), [(64, 8), (3, 3), (None, 1)])
def test_analyze_all_bounds_its_threads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cpus: int | None, expected: int
) -> None:
    sizes: list[int | None] = []

    class Recording(ThreadPoolExecutor):
        def __init__(self, max_workers: int | None = None, thread_name_prefix: str = "") -> None:
            sizes.append(max_workers)
            super().__init__(max_workers, thread_name_prefix=thread_name_prefix)

    def cpu_count() -> int | None:
        return cpus

    monkeypatch.setattr(analyze, "ThreadPoolExecutor", Recording)
    monkeypatch.setattr(analyze.os, "cpu_count", cpu_count)
    path = save(tmp_path, "a.png", rgba(4, 4, (1, 1, 1, 255)))
    assert len(TextureAnalyzer().analyze_all([path])) == 1
    assert TextureAnalyzer().analyze_all([path], workers=2)
    assert sizes == [expected, 2]


def test_unreadable_and_unsearchable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Neither the file nor its folder may be looked at: still a read error, not a crash."""
    path = tmp_path / "locked" / "road.png"

    def denied(self: Path, *_args: object, **_kwargs: object) -> object:
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "read_bytes", denied)
    monkeypatch.setattr(Path, "stat", denied)
    raised = refused(path)
    assert (
        raised.user_message
        == f"The picture road.png could not be read: {path} (Permission denied)."
    )
