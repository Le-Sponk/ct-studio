"""Texture analysis (P7-T02): every class measured on generated pictures, cache, refusals."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from PIL import Image

from ctstudio.core.textures import analyze
from ctstudio.core.textures.analyze import TextureAnalysis, TextureAnalyzer

pytestmark = pytest.mark.timeout(60)

type Pixels = NDArray[np.uint8]
TOL = analyze.ALPHA_TOLERANCE
TOL_GRAY = analyze.GRAY_TOLERANCE
EDGE = analyze.EDGE_SHARE


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # the test asserts on the outcome
        return exc


def rgba(height: int, width: int, colour: tuple[int, int, int, int]) -> Pixels:
    return np.tile(np.array(colour, dtype=np.uint8), (height, width, 1))


def save(folder: Path, name: str, pixels: Pixels) -> Path:
    """A PNG of ``pixels``: (h, w) is L, (h, w, 2) LA, (h, w, 3) RGB, (h, w, 4) RGBA."""
    path = folder / name
    Image.fromarray(pixels).save(path)
    return path


def measure(folder: Path, pixels: Pixels) -> TextureAnalysis:
    result = outcome(lambda: TextureAnalyzer().analyze(save(folder, "pic.png", pixels)))
    assert isinstance(result, TextureAnalysis), result
    return result


def alpha_plane(
    clear: float = 0.0, soft: float = 0.0, *, solid: int = 255, clear_value: int = 0
) -> Pixels:
    """100 x 100 alpha values: a ``clear`` share at ``clear_value``, a ``soft`` share at 128,
    the rest at ``solid``."""
    alpha = np.full(10_000, solid, dtype=np.uint8)
    clear_end = round(clear * 10_000)
    alpha[:clear_end] = clear_value
    alpha[clear_end : clear_end + round(soft * 10_000)] = 128
    return alpha.reshape(100, 100)


def with_alpha(alpha: Pixels) -> Pixels:
    pixels = rgba(alpha.shape[0], alpha.shape[1], (200, 40, 10, 255))
    pixels[..., 3] = alpha
    return pixels


def test_picture_without_alpha_band_is_opaque(tmp_path: Path) -> None:
    result = measure(tmp_path, rgba(32, 64, (200, 40, 10, 255))[..., :3].copy())
    assert (result.width, result.height) == (64, 32)
    assert result.alpha == "none"
    assert not result.grayscale


ALPHA_CASES = {
    "opaque": (alpha_plane(), "none"),
    "opaque-within-tolerance": (alpha_plane(solid=255 - TOL), "none"),
    "just-below-tolerance": (alpha_plane(solid=254 - TOL), "translucent"),
    "half-transparent": (alpha_plane(solid=128), "translucent"),
    "all-clear": (alpha_plane(clear=1.0), "binary"),
    "cut-out": (alpha_plane(clear=0.5), "binary"),
    "cut-out-within-tolerance": (alpha_plane(clear=0.5, clear_value=TOL), "binary"),
    "cut-out-just-outside-tolerance": (alpha_plane(0.5, clear_value=TOL + 1), "translucent"),
    "cut-out-on-near-opaque": (alpha_plane(clear=0.5, solid=255 - TOL), "binary"),
    "cut-out-with-soft-edges": (alpha_plane(clear=0.5, soft=EDGE), "binary"),
    "too-many-soft-pixels": (alpha_plane(clear=0.5, soft=EDGE + 0.0001), "translucent"),
    "soft-pixels-but-none-clear": (alpha_plane(soft=0.0001), "translucent"),
}


@pytest.mark.parametrize(("alpha", "expected"), ALPHA_CASES.values(), ids=ALPHA_CASES.keys())
def test_alpha_class(tmp_path: Path, alpha: Pixels, expected: str) -> None:
    assert measure(tmp_path, with_alpha(alpha)).alpha == expected


def test_grayscale_modes_and_tolerance(tmp_path: Path) -> None:
    gray = (np.arange(64 * 64) % 256).astype(np.uint8).reshape(64, 64)
    assert measure(tmp_path, gray).grayscale
    assert measure(tmp_path, np.dstack([gray, np.full_like(gray, 255)])).grayscale
    assert measure(tmp_path, rgba(8, 8, (100, 100 + TOL_GRAY, 100, 255))).grayscale
    for colour in [
        (101 + TOL_GRAY, 100, 100),
        (99 - TOL_GRAY, 100, 100),
        (100, 101 + TOL_GRAY, 100),
    ]:
        assert not measure(tmp_path, rgba(8, 8, (*colour, 255))).grayscale, colour
    assert not measure(tmp_path, rgba(8, 8, (100, 100, 101 + TOL_GRAY, 255))).grayscale


def test_one_coloured_pixel_makes_colour(tmp_path: Path) -> None:
    pixels = rgba(32, 32, (90, 90, 90, 255))
    pixels[31, 31] = (90, 200, 90, 255)
    assert not measure(tmp_path, pixels).grayscale


def test_colour_under_clear_pixels_does_not_count(tmp_path: Path) -> None:
    pixels = rgba(16, 16, (90, 90, 90, 255))
    pixels[:8] = (255, 0, 0, TOL)  # invisible, colour left by the editor
    result = measure(tmp_path, pixels)
    assert result.alpha == "binary"
    assert result.grayscale
    pixels[:8, :, 3] = TOL + 1  # faintly visible: its colour counts
    assert not measure(tmp_path, pixels).grayscale


def test_palette_picture_with_transparency(tmp_path: Path) -> None:
    picture = Image.new("P", (16, 16), 0)
    picture.putpalette([255, 0, 0, 0, 0, 255] + [0] * 762)
    picture.paste(1, (0, 0, 16, 8))
    path = tmp_path / "palette.png"
    picture.save(path, transparency=1)
    result = outcome(lambda: TextureAnalyzer().analyze(path))
    assert isinstance(result, TextureAnalysis), result
    assert (result.alpha, result.grayscale) == ("binary", False)


def test_palette_transparency_per_entry_gives_no_warning(tmp_path: Path) -> None:
    picture = Image.new("P", (16, 16), 0)
    picture.putpalette([255, 0, 0, 0, 0, 255] + [0] * 762)
    picture.paste(1, (0, 0, 16, 8))
    path = tmp_path / "palette.png"
    picture.save(path, transparency=bytes([255, 0]))  # tRNS bytes: entry 1 clear
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = outcome(lambda: TextureAnalyzer().analyze(path))
    assert isinstance(result, TextureAnalysis), result
    assert result.alpha == "binary"


def ramp(width: int, height: int) -> Pixels:
    line = np.linspace(0, 255, width).round().astype(np.uint8)
    return np.tile(line, (height, 1))


def test_gradient(tmp_path: Path) -> None:
    assert measure(tmp_path, ramp(256, 64)).has_gradient
    assert measure(tmp_path, ramp(1024, 16)).has_gradient  # changes every 4th pixel
    assert measure(tmp_path, ramp(256, 64).T.copy()).has_gradient  # top to bottom
    colour = np.dstack([ramp(256, 64), np.zeros((64, 256), np.uint8), ramp(256, 64)[:, ::-1]])
    assert measure(tmp_path, colour.copy()).has_gradient


def test_no_gradient(tmp_path: Path) -> None:
    assert not measure(tmp_path, rgba(64, 64, (10, 120, 30, 255))).has_gradient  # flat
    blocks = np.kron(np.indices((8, 8)).sum(axis=0) % 2 * 255, np.ones((8, 8))).astype(np.uint8)
    assert not measure(tmp_path, blocks).has_gradient  # hard edges only
    noise = np.random.default_rng(7).integers(0, 256, (64, 64), dtype=np.uint8)
    assert not measure(tmp_path, noise).has_gradient
    assert not measure(tmp_path, rgba(1, 1, (5, 5, 5, 255))).has_gradient  # no neighbours


def test_gradient_thresholds(tmp_path: Path) -> None:
    step = analyze.GRADIENT_STEP
    steps = np.zeros((64, 64), np.uint8)
    steps[:, 32:] = step  # one small step per row: too few changes
    assert not measure(tmp_path, steps).has_gradient
    wide = np.tile((np.arange(48) * (step + 1)).astype(np.uint8), (64, 1))
    assert not measure(tmp_path, wide).has_gradient  # every change too big to be smooth
    fine = np.tile((np.arange(48) * step).astype(np.uint8), (64, 1))
    assert measure(tmp_path, fine).has_gradient


def line(*values: int) -> Pixels:
    return np.array([values], dtype=np.uint8)


def test_gradient_boundaries(tmp_path: Path) -> None:
    """One row: 5 % of the pairs changing is enough, and 75 % of the changes smooth."""
    assert measure(tmp_path, line(*[0] * 20, 1)).has_gradient  # 1 change in 20 pairs
    assert not measure(tmp_path, line(*[0] * 21, 1)).has_gradient  # 1 in 21
    assert measure(tmp_path, line(0, 1, 2, 3, 100)).has_gradient  # 3 of 4 smooth
    assert not measure(tmp_path, line(0, 1, 2, 100, 200)).has_gradient  # 2 of 4


def test_alpha_fade_is_a_gradient(tmp_path: Path) -> None:
    """A shadow or fade: one colour, alpha ramping, which RGB5A3's 3-bit alpha bands."""
    fade = rgba(64, 256, (20, 40, 200, 255))
    fade[..., 3] = ramp(256, 64)
    assert measure(tmp_path, fade).has_gradient


def test_gradient_counts_visible_pixels_only(tmp_path: Path) -> None:
    gray_ramp = np.dstack([ramp(256, 32)] * 3)
    visible_ramp = rgba(64, 256, (0, 0, 0, 255))
    visible_ramp[:32, :, :3] = gray_ramp
    visible_ramp[32:, :, 3] = 0  # lower half clear, holding noise
    visible_ramp[32:, :, :3] = np.random.default_rng(4).integers(0, 256, (32, 256, 3), np.uint8)
    assert measure(tmp_path, visible_ramp).has_gradient
    hidden_ramp = rgba(64, 256, (90, 90, 90, 255))
    hidden_ramp[32:, :, :3] = gray_ramp
    hidden_ramp[32:, :, 3] = 0  # a ramp nobody sees under a flat visible half
    assert not measure(tmp_path, hidden_ramp).has_gradient
    mostly_clear = rgba(64, 256, (0, 0, 0, 0))
    mostly_clear[:2, :, :3] = gray_ramp[:2]
    mostly_clear[:2, :, 3] = 255  # two visible rows: their pairs alone decide
    assert measure(tmp_path, mostly_clear).has_gradient


def test_noise_within_the_alpha_tolerance_is_no_gradient(tmp_path: Path) -> None:
    """A cut-out whose solid and clear parts wobble by a few levels: no band to show."""
    cut_out = rgba(64, 256, (200, 40, 10, 255))
    noise = np.random.default_rng(5).integers(0, 4, (64, 256), np.uint8)
    cut_out[..., 3] = np.where(ramp(256, 64) < 128, noise, 255 - noise)
    result = measure(tmp_path, cut_out)
    assert (result.alpha, result.has_gradient) == ("binary", False)


def test_16_bit_gray_brightness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    counting = Counting(monkeypatch)
    for value in (65535, 32768):
        path = tmp_path / f"flat{value}.png"
        Image.fromarray(np.full((8, 8), value, np.uint16)).save(path)
        TextureAnalyzer().analyze(path)
    assert counting.brightness == [255, 128]


def test_16_bit_gray_is_scaled_not_clipped(tmp_path: Path) -> None:
    wide = np.tile(np.linspace(0, 65535, 256).round().astype(np.uint16), (32, 1))
    path = tmp_path / "wide.png"
    Image.fromarray(wide).save(path)
    with Image.open(path) as opened:
        assert opened.mode.startswith("I")
    result = outcome(lambda: TextureAnalyzer().analyze(path))
    assert isinstance(result, TextureAnalysis), result
    assert (result.grayscale, result.has_gradient, result.alpha) == (True, True, "none")


def test_gradient_needs_mostly_smooth_changes(tmp_path: Path) -> None:
    """Every other change is a ramp step, the others jump by about 100: half are smooth."""
    columns = np.arange(64)
    line = np.where(columns % 4 < 2, columns, columns + 100).astype(np.uint8)
    assert not measure(tmp_path, np.tile(line, (64, 1))).has_gradient


@pytest.mark.parametrize(
    ("size", "power_of_two", "too_large"),
    [
        ((64, 32), True, False),
        ((1, 1), True, False),
        ((100, 60), False, False),
        ((64, 60), False, False),
        ((60, 64), False, False),
        ((1024, 1024), True, False),
        ((2048, 16), True, True),
        ((16, 2048), True, True),
        ((1025, 8), False, True),
    ],
)
def test_dimensions(
    tmp_path: Path, size: tuple[int, int], power_of_two: bool, too_large: bool
) -> None:
    result = measure(tmp_path, rgba(size[1], size[0], (0, 0, 0, 255)))
    assert (result.width, result.height) == size
    assert result.power_of_two is power_of_two
    assert result.too_large is too_large


def test_large_picture_is_measured_shrunk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Measured at the size the Wii would get (memory stays bounded); its own size reported."""
    counting = Counting(monkeypatch)
    pixels = rgba(1100, 2050, (200, 40, 10, 255))
    pixels[:, :1025, 3] = 0  # a cut-out: left half clear
    result = measure(tmp_path, pixels)
    assert (result.width, result.height, result.alpha) == (2050, 1100, "binary")
    assert counting.shapes == [(367, 684, 4)]  # shrunk by 3: 2050 / 1024 rounded up
    small = measure(tmp_path, rgba(16, 1024, (1, 2, 3, 255)))
    assert (small.width, small.height) == (1024, 16)
    assert counting.shapes[1] == (16, 1024, 4)  # 1024 px: not shrunk
    measure(tmp_path, rgba(16, 2048, (1, 2, 3, 255)))
    assert counting.shapes[2] == (8, 1024, 4)  # shrunk by 2


def test_shrinking_keeps_fine_cut_outs(tmp_path: Path) -> None:
    """Sampled, not averaged: 2 px fence wires stay a cut-out of one exact colour (finer
    detail than the shrink factor can be missed; such a picture is too large anyway)."""
    fence = rgba(2048, 2048, (100, 100, 100, 0))
    for offset in (0, 1):
        fence[offset::8, :, 3] = fence[:, offset::8, 3] = 255
    result = measure(tmp_path, fence)
    assert (result.alpha, result.grayscale, result.has_gradient) == ("binary", True, False)
    keyed = rgba(2048, 2048, (90, 90, 90, 255))
    key = np.kron(np.indices((1024, 1024)).sum(axis=0) % 2, np.ones((2, 2))).astype(bool)
    keyed[key] = (255, 0, 255, 255)  # a magenta colour key (2 px squares) in a gray picture
    assert not measure(tmp_path, keyed).grayscale
    keyed[key, 3] = 0
    assert measure(tmp_path, keyed).grayscale  # the key is clear: gray, nothing bled in


def test_large_palette_picture_keeps_its_transparency(tmp_path: Path) -> None:
    picture = Image.new("P", (2048, 64), 0)
    picture.putpalette([255, 0, 0, 0, 0, 255] + [0] * 762)
    picture.paste(1, (0, 0, 2048, 32))
    path = tmp_path / "palette.png"
    picture.save(path, transparency=1)
    result = outcome(lambda: TextureAnalyzer().analyze(path))
    assert isinstance(result, TextureAnalysis), result
    assert (result.width, result.alpha) == (2048, "binary")


def test_max_size_is_the_backend_limit() -> None:
    from ctstudio.core.pipelines.brres_backend import MAX_MIPMAP_SIZE

    assert analyze.MAX_SIZE == MAX_MIPMAP_SIZE == 1024


class Counting:
    """Counts measurements (cache misses) and keeps the pixel shapes they saw."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls = 0
        self.shapes: list[tuple[int, ...]] = []
        self.brightness: list[int] = []  # the brightest pixel each measurement saw
        real = analyze.measure_pixels

        def counted(rgba: Pixels, luma: Pixels, size: tuple[int, int]) -> TextureAnalysis:
            self.calls += 1
            self.shapes.append(rgba.shape)
            self.brightness.append(int(luma.max()))
            return real(rgba, luma, size)

        monkeypatch.setattr(analyze, "measure_pixels", counted)


def test_cache_by_content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    counting = Counting(monkeypatch)
    analyzer = TextureAnalyzer()
    first = save(tmp_path, "a.png", rgba(8, 8, (1, 2, 3, 255)))
    copy = tmp_path / "copy of a.png"
    copy.write_bytes(first.read_bytes())
    assert analyzer.analyze(first) == analyzer.analyze(copy) == analyzer.analyze(first)
    assert counting.calls == 1
    save(tmp_path, "a.png", rgba(8, 8, (1, 2, 3, 0)))  # same name, new content
    assert analyzer.analyze(first).alpha == "binary"
    assert counting.calls == 2
    assert TextureAnalyzer().analyze(copy).alpha == "none"  # each analyzer has its own cache
    assert counting.calls == 3


def test_cache_keeps_the_most_recently_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    counting = Counting(monkeypatch)
    analyzer = TextureAnalyzer(max_entries=2)
    a, b, c = (save(tmp_path, f"{n}.png", rgba(4, 4, (n, 0, 0, 255))) for n in range(3))
    analyzer.analyze(a)
    analyzer.analyze(b)
    analyzer.analyze(a)  # a is now the most recent
    analyzer.analyze(c)  # evicts b
    assert counting.calls == 3
    analyzer.analyze(a)
    assert counting.calls == 3
    analyzer.analyze(b)
    assert counting.calls == 4


def test_max_entries_must_be_positive() -> None:
    raised = outcome(lambda: TextureAnalyzer(max_entries=0))
    assert isinstance(raised, ValueError)
    assert "max_entries" in str(raised)
