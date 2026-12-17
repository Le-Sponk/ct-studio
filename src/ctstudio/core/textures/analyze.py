"""Picture analysis for TEX0 formats (ARCHITECTURE §3 ``core/textures``, MKW_DOMAIN.md §3).

A picture is read once, hashed (BLAKE2b) and decoded with Pillow; numpy measures it in whole-
array operations: size, alpha class, grayscale and a smooth-gradient heuristic. Results are
cached in memory by content hash, so a renamed or copied picture is not measured again and an
edited one always is; one ``TextureAnalyzer`` lives as long as its owner (the Textures page,
a build run). Nothing is stored on disk: a 1024 px picture takes ~30 ms, and the build cache
(``core/build/cache.py``) already skips an unchanged course-model step as a whole.
``analyze_all`` measures many pictures on a thread pool; Pillow's decoder and numpy release
the GIL for the heavy work (100 pictures of 1024 x 1024 px in about 1 s, BENCHMARKS.md).

Memory stays bounded: a picture over ``MAX_PIXELS`` is refused from its header before any
decoding, a larger-than-1024 picture is measured at the size the Wii would get (shrunk by a
whole factor first; it reports its real size), and the pool has at most ``MAX_WORKERS``.

The thresholds are first guesses, tuned after HC2 (P7-T02).
"""

from __future__ import annotations

import hashlib
import io
import os
import struct
import threading
from collections import OrderedDict
from collections.abc import Generator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NoReturn

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from ctstudio.core.errors import CTStudioError

AlphaClass = Literal["none", "binary", "translucent"]
type Plane = NDArray[np.uint8]
type Mask = NDArray[np.bool_]

MAX_SIZE = 1024  # the largest texture side the Wii uses (= brres_backend.MAX_MIPMAP_SIZE)
MAX_PIXELS = 8192 * 8192  # larger pictures are refused unread (one decoded: up to ~256 MiB)
MAX_WORKERS = 8  # threads of analyze_all, each holding one decoded picture at a time
ALPHA_TOLERANCE = 8  # alpha up to 8 counts as clear, from 255 - 8 as solid
EDGE_SHARE = 0.02  # a cut-out may have 2 % soft pixels (anti-aliased edges) and stay binary
GRAY_TOLERANCE = 4  # a visible pixel whose R, G and B differ by at most 4 is gray
GRADIENT_STEP = 4  # a brightness (or alpha) change of 1..4 between neighbours is smooth
GRADIENT_MIN_CHANGE = 0.05  # a gradient changes in 5 % of neighbour pairs or more
GRADIENT_SMOOTH_SHARE = 0.75  # and at least 75 % of those changes are smooth
CACHE_ENTRIES = 4096  # results kept per analyzer (a few hundred bytes each)
_WIDE_GRAY = ("I", "I;16", "I;16L", "I;16B")  # 16-bit gray: Pillow clips it to 8 bits
# What Pillow raises for unknown, damaged and cut-off files (OSError for most, ValueError
# for an oversized text chunk, SyntaxError/EOFError/struct.error from some decoders).
_UNREADABLE = (OSError, ValueError, SyntaxError, EOFError, struct.error)
_TOO_BIG = (Image.DecompressionBombError, Image.DecompressionBombWarning, MemoryError)

READ_HINT = "Check that the file is there and that CT Studio may open it, then try again."
FORMAT_HINT = "Open it in an image editor and save it as PNG, then try again."
SIZE_HINT = f"Scale it down to {MAX_SIZE} pixels per side or less in an image editor."


class TextureReadError(CTStudioError):
    """A picture that could not be read or decoded; ``path`` names it."""

    def __init__(self, path: Path, message: str, hint: str, details: str) -> None:
        self.path = path
        super().__init__(message, hint=hint, details=details)


@dataclass(frozen=True)
class TextureAnalysis:
    width: int
    height: int
    alpha: AlphaClass  # none: opaque; binary: clear or solid (a cut-out); translucent
    grayscale: bool  # every visible pixel is gray
    has_gradient: bool  # smooth colour or alpha changes, which CMPR / RGB5A3 show as bands

    @property
    def power_of_two(self) -> bool:
        return all(side & (side - 1) == 0 for side in (self.width, self.height))

    @property
    def too_large(self) -> bool:
        return max(self.width, self.height) > MAX_SIZE


class TextureAnalyzer:
    """Analyses pictures, remembering the last ``max_entries`` results by content hash."""

    def __init__(self, max_entries: int = CACHE_ENTRIES) -> None:
        if max_entries < 1:
            raise ValueError(f"max_entries must be at least 1, not {max_entries}")
        self._max_entries = max_entries
        self._cache: OrderedDict[bytes, TextureAnalysis] = OrderedDict()
        self._lock = threading.Lock()

    def analyze(self, path: Path) -> TextureAnalysis:
        """Raises ``TextureReadError`` for a picture that cannot be read or decoded."""
        data = read_picture(path)
        key = hashlib.blake2b(data, digest_size=32).digest()
        with self._lock:
            known = self._cache.get(key)
            if known is not None:
                self._cache.move_to_end(key)
                return known
        size, (rgba, luma) = _decode(path, data)
        result = measure_pixels(rgba, luma, size)
        with self._lock:
            self._cache[key] = result
            while len(self._cache) > self._max_entries:
                self._cache.popitem(last=False)
        return result

    def analyze_all(
        self, paths: Sequence[Path], *, workers: int | None = None
    ) -> list[TextureAnalysis | TextureReadError]:
        """Each picture's analysis, or its read error, in the order given."""
        count = workers or min(MAX_WORKERS, os.cpu_count() or 1)
        with ThreadPoolExecutor(count, thread_name_prefix="texture-analysis") as pool:
            return list(pool.map(self._outcome, paths))

    def _outcome(self, path: Path) -> TextureAnalysis | TextureReadError:
        try:
            return self.analyze(path)
        except TextureReadError as exc:
            return exc


def measure_pixels(rgba: Plane, luma: Plane, size: tuple[int, int]) -> TextureAnalysis:
    """The analysis of a picture of ``size`` (width, height) from its RGBA pixels (height x
    width x 4, possibly shrunk) and brightness (Pillow "L")."""
    alpha = rgba[..., 3]
    visible = alpha > ALPHA_TOLERANCE
    alpha_class = _alpha_class(alpha)
    gradient = _smooth(luma, visible) or (
        alpha_class == "translucent" and _smooth(alpha, np.ones_like(visible))
    )
    return TextureAnalysis(*size, alpha_class, _grayscale(rgba, visible), gradient)


def _alpha_class(alpha: Plane) -> AlphaClass:
    clear = np.count_nonzero(alpha <= ALPHA_TOLERANCE)
    soft = alpha.size - clear - np.count_nonzero(alpha >= 255 - ALPHA_TOLERANCE)
    if clear == 0 and soft == 0:
        return "none"
    if clear > 0 and soft <= EDGE_SHARE * alpha.size:
        return "binary"
    return "translucent"


def _grayscale(rgba: Plane, visible: Mask) -> bool:
    red, green, blue = rgba[..., 0], rgba[..., 1], rgba[..., 2]
    spread = np.maximum(np.maximum(red, green), blue) - np.minimum(np.minimum(red, green), blue)
    return not np.any((spread > GRAY_TOLERANCE) & visible)


def _smooth(plane: Plane, counted: Mask) -> bool:
    """Whether neighbour pairs whose both pixels are ``counted`` change mostly in small steps."""
    pairs = changed = smooth = 0
    for one, other, both in (
        (plane[:, 1:], plane[:, :-1], counted[:, 1:] & counted[:, :-1]),
        (plane[1:], plane[:-1], counted[1:] & counted[:-1]),
    ):
        step = np.maximum(one, other) - np.minimum(one, other)
        moved = (step > 0) & both
        pairs += np.count_nonzero(both)
        changed += np.count_nonzero(moved)
        smooth += np.count_nonzero(moved & (step <= GRADIENT_STEP))
    if changed == 0:
        return False
    return bool(
        changed >= GRADIENT_MIN_CHANGE * pairs and smooth >= GRADIENT_SMOOTH_SHARE * changed
    )


def read_picture(path: Path) -> bytes:
    """The bytes of ``path``; ``TextureReadError`` when it cannot be read."""
    try:
        return path.read_bytes()
    except OSError as exc:
        reason = "it is a folder" if _is_folder(path) else exc.strerror or type(exc).__name__
        message = f"The picture {path.name} could not be read: {path} ({reason})."
        raise TextureReadError(path, message, READ_HINT, f"{path}: {exc!r}") from exc


def _is_folder(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:  # e.g. its folder may not be searched either: the read error says enough
        return False


@contextmanager
def open_picture(path: Path, data: bytes) -> Generator[Image.Image]:
    """``data`` (the bytes of ``path``) opened with Pillow, refused from its header when over
    ``MAX_PIXELS``; a Pillow failure inside the block becomes a ``TextureReadError``."""
    try:
        with Image.open(io.BytesIO(data)) as picture:
            if picture.width * picture.height > MAX_PIXELS:
                _too_big(path, picture.size)
            yield picture
    except _TOO_BIG as exc:  # Pillow's own limit is about 179 million pixels
        message = f"The picture {path.name} is too large to open: {path}."
        raise TextureReadError(path, message, SIZE_HINT, f"{path}: {exc!r}") from exc
    except _UNREADABLE as exc:
        message = f"The picture {path.name} is not a picture CT Studio can read: {path}."
        raise TextureReadError(path, message, FORMAT_HINT, f"{path}: {exc!r}") from exc


def _decode(path: Path, data: bytes) -> tuple[tuple[int, int], tuple[Plane, Plane]]:
    """The picture's size and its RGBA pixels and brightness, shrunk to at most ``MAX_SIZE``
    per side; Pillow applies palette transparency."""
    with open_picture(path, data) as picture:
        return picture.size, _planes(picture)


def _too_big(path: Path, size: tuple[int, int]) -> NoReturn:
    message = f"The picture {path.name} is too large to open: {path} ({size[0]}x{size[1]})."
    details = f"{path}: more than {MAX_PIXELS} pixels"
    raise TextureReadError(path, message, SIZE_HINT, details)


def _planes(picture: Image.Image) -> tuple[Plane, Plane]:
    """Shrunk by sampling every ``factor``-th pixel first (in the picture's own mode, before any
    conversion): no averaging, so cut-outs and exact colours keep their class; detail finer
    than ``factor`` pixels can be missed (the picture gets the too-large warning anyway)."""
    factor = -(-max(picture.size) // MAX_SIZE)
    if factor > 1:
        shrunk = (-(-picture.width // factor), -(-picture.height // factor))
        picture = picture.resize(shrunk, Image.Resampling.NEAREST)
    picture = eight_bit(picture)
    rgba = picture if picture.mode == "RGBA" else picture.convert("RGBA")
    return np.asarray(rgba), np.asarray(rgba.convert("L"))


def eight_bit(picture: Image.Image) -> Image.Image:
    """16-bit gray scaled to 8 bits (Pillow's own conversion clips it: mid-gray turns white);
    any other picture as it is."""
    if picture.mode not in _WIDE_GRAY:
        return picture
    wide = np.asarray(picture.convert("I"), dtype=np.int32)
    return Image.fromarray((np.clip(wide, 0, 65535) >> 8).astype(np.uint8))
