"""Texture format recommendation (P7-T02): rules table, mipmaps, encoded sizes, warnings."""

from __future__ import annotations

from typing import cast, get_args

import pytest

from ctstudio.core.textures import recommend as rec
from ctstudio.core.textures.analyze import AlphaClass, TextureAnalysis
from ctstudio.core.textures.recommend import Recommendation, TextureWarning, recommend
from ctstudio.core.tools.wiimm_convert import ImageFormat

pytestmark = pytest.mark.timeout(60)


def picture(
    alpha: AlphaClass = "none",
    grayscale: bool = False,
    *,
    size: tuple[int, int] = (64, 64),
    gradient: bool = False,
) -> TextureAnalysis:
    return TextureAnalysis(size[0], size[1], alpha, grayscale, gradient)


CLASSES = {
    "opaque-colour": ("none", False, "CMPR", (), ("RGB565",)),
    "opaque-grayscale": ("none", True, "CMPR", ("I8",), ("I8",)),
    "binary-colour": ("binary", False, "CMPR", (), ("RGB5A3",)),
    "binary-grayscale": ("binary", True, "CMPR", (), ("IA8",)),
    "translucent-colour": ("translucent", False, "RGB5A3", (), ("RGBA32",)),
    "translucent-grayscale": ("translucent", True, "IA8", (), ()),
}


@pytest.mark.parametrize(
    ("alpha", "grayscale", "chosen", "offers", "smooth_offers"),
    CLASSES.values(),
    ids=CLASSES.keys(),
)
def test_every_class(
    alpha: AlphaClass,
    grayscale: bool,
    chosen: ImageFormat,
    offers: tuple[ImageFormat, ...],
    smooth_offers: tuple[ImageFormat, ...],
) -> None:
    plain = recommend("t", picture(alpha, grayscale), tiling=False)
    assert (plain.format, plain.offers) == (chosen, offers)
    smooth = recommend("t", picture(alpha, grayscale, gradient=True), tiling=False)
    assert (smooth.format, smooth.offers) == (chosen, smooth_offers)


def test_rules_are_a_table_with_one_row_per_class() -> None:
    keys = [(rule.alpha, rule.grayscale) for rule in rec.RULES]
    assert sorted(keys) == sorted((a, g) for a in get_args(AlphaClass) for g in (False, True))
    for rule in rec.RULES:
        assert rule.format not in rule.offers + rule.smooth_offers
        assert set(rule.offers).isdisjoint(rule.smooth_offers)


@pytest.mark.parametrize(
    ("size", "count"),
    [
        ((1024, 1024), 4),
        ((2048, 2048), 4),
        ((64, 64), 3),
        ((128, 128), 4),
        ((16, 16), 1),
        ((15, 15), 0),
        ((8, 8), 0),
        ((100, 60), 2),
        ((1024, 16), 1),
        ((16, 1024), 1),
        ((32, 64), 2),
    ],
)
def test_mipmap_count_until_8_px_or_4(size: tuple[int, int], count: int) -> None:
    assert rec.mipmap_count(*size) == count


def test_mipmap_count_limits_are_parameters() -> None:
    assert rec.mipmap_count(1024, 1024, smallest=1, most=10) == 10
    assert rec.mipmap_count(1024, 1024, smallest=256, most=10) == 2
    assert (rec.MIPMAP_SMALLEST, rec.MIPMAP_MOST) == (8, 4)


def test_mipmaps_only_for_tiling_textures() -> None:
    assert recommend("t", picture(size=(256, 256)), tiling=True).mipmaps == 4
    assert recommend("t", picture(size=(256, 256)), tiling=False).mipmaps == 0
    assert recommend("t", picture(size=(100, 60)), tiling=True).mipmaps == 2


# TEX0 image data bytes written by wimgt 2.42a for generated pictures (measured 2026-12-14,
# file size from the TEX0 header minus its data offset 0x40), at 0 and 2 mipmaps.
WIMGT_SIZES: dict[tuple[int, int], dict[ImageFormat, tuple[int, int]]] = {
    (100, 60): {
        "I4": (3328, 4480),
        "I8": (6240, 8544),
        "IA4": (6240, 8544),
        "IA8": (12000, 16224),
        "RGB565": (12000, 16224),
        "RGB5A3": (12000, 16224),
        "RGBA32": (24000, 32448),
        "CMPR": (3328, 4480),
    },
    (20, 12): {
        "I4": (192, 288),
        "I8": (288, 448),
        "IA4": (288, 448),
        "IA8": (480, 736),
        "RGB565": (480, 736),
        "RGB5A3": (480, 736),
        "RGBA32": (960, 1472),
        "CMPR": (192, 288),
    },
    (64, 64): {
        "I4": (2048, 2688),
        "I8": (4096, 5376),
        "IA4": (4096, 5376),
        "IA8": (8192, 10752),
        "RGB565": (8192, 10752),
        "RGB5A3": (8192, 10752),
        "RGBA32": (16384, 21504),
        "CMPR": (2048, 2688),
    },
}


@pytest.mark.parametrize("size", WIMGT_SIZES.keys(), ids=lambda s: f"{s[0]}x{s[1]}")
def test_encoded_size_matches_wimgt(size: tuple[int, int]) -> None:
    for name, (plain, mipmapped) in WIMGT_SIZES[size].items():
        assert rec.encoded_size(name, *size, mipmaps=0) == plain, name
        assert rec.encoded_size(name, *size, mipmaps=2) == mipmapped, name
    assert set(WIMGT_SIZES[size]) == set(get_args(ImageFormat))


def test_encoded_size_of_tiny_mipmaps() -> None:
    """Images below one block still take a whole block; 1 px is the smallest image."""
    assert rec.encoded_size("RGBA32", 4, 2, mipmaps=3) == 4 * 64
    assert rec.encoded_size("CMPR", 1024, 1024, mipmaps=10) == 699_136
    assert rec.encoded_size("CMPR", 1024, 1024, mipmaps=4) == 524_288 + 174_080


def test_recommendation_lists_every_format_size() -> None:
    result = recommend("t", picture(size=(100, 60)), tiling=True)
    assert result.sizes == {
        name: WIMGT_SIZES[(100, 60)][name][1] for name in WIMGT_SIZES[(100, 60)]
    }
    assert result.size == 4480  # CMPR at 2 mipmaps


def test_square_power_of_two_has_no_warnings() -> None:
    assert recommend("road", picture(size=(1024, 512)), tiling=True).warnings == ()


def test_not_power_of_two_warning() -> None:
    result = recommend("road", picture(size=(100, 60)), tiling=False)
    assert result.warnings == (
        TextureWarning(
            "not_power_of_two",
            "Texture road is 100x60 pixels. Sides that are not a power of two (8, 16, 32, "
            "64, ... 1024) can be resized when the model is built, or look wrong in the game.",
            "Resize the picture to 128x64 pixels in an image editor.",
        ),
    )


def test_too_large_warning() -> None:
    result = recommend("sky", picture(size=(2048, 1024)), tiling=False)
    assert result.warnings == (
        TextureWarning(
            "too_large",
            "Texture sky is 2048x1024 pixels, larger than the 1024 pixels per side the Wii "
            "can use.",
            "Resize the picture to 1024x512 pixels in an image editor.",
        ),
    )


def test_too_large_and_not_power_of_two_is_one_warning() -> None:
    result = recommend("sky", picture(size=(3000, 600)), tiling=False)
    assert [(w.code, w.hint) for w in result.warnings] == [
        ("too_large", "Resize the picture to 1024x256 pixels in an image editor.")
    ]


@pytest.mark.parametrize(
    ("size", "suggested"),
    [
        ((2000, 1000), (1024, 512)),
        ((3000, 600), (1024, 256)),
        ((600, 3000), (256, 1024)),
        ((1500, 1500), (1024, 1024)),
        ((2048, 1024), (1024, 512)),
        ((100, 60), (128, 64)),
        ((64, 32), (64, 32)),
        ((5000, 3), (1024, 1)),
    ],
)
def test_suggested_size_keeps_the_shape(size: tuple[int, int], suggested: tuple[int, int]) -> None:
    """Scaled to fit 1024 first, then each side up to a power of two."""
    assert rec.suggested_size(*size) == suggested


@pytest.mark.parametrize(
    ("side", "suggested"),
    [(1, 1), (2, 2), (3, 4), (5, 8), (7, 8), (12, 16), (64, 64), (65, 128), (1500, 1024)],
)
def test_suggested_power_of_two_rounds_up_to_the_limit(side: int, suggested: int) -> None:
    """Up, as ABMatt resizes (100x60 to 128x64, measured P7-T01d), at most 1024."""
    assert rec.power_of_two_up(side) == suggested


def test_total_size_warning() -> None:
    limit = rec.HUGE_TOTAL_BYTES
    assert limit == 4 * 1024 * 1024
    assert rec.total_warning(limit) is None
    assert rec.total_warning(0) is None
    assert rec.total_warning(limit + 1) == TextureWarning(
        "huge_total",
        "The textures take 4.1 MiB once encoded, more than the 4 MiB CT Studio suggests "
        "for one track. A track that needs too much memory can fail to load on a Wii.",
        "Use smaller pictures, CMPR where it looks good enough, or fewer mipmaps.",
    )
    big = rec.total_warning(9 * 1024 * 1024 + 300_000)
    assert big is not None
    assert big.message.startswith("The textures take 9.3 MiB once encoded")
    exact = rec.total_warning(9 * 1024 * 1024 + 1024 * 1024 // 10 * 3)
    assert exact is not None
    assert exact.message.startswith("The textures take 9.3 MiB once encoded")


def test_recommendation_is_plain_data() -> None:
    result = recommend("t", picture("translucent", True), tiling=False)
    assert isinstance(result, Recommendation)
    assert (result.format, result.mipmaps, result.offers) == ("IA8", 0, ())
    assert result.size == result.sizes["IA8"] == 64 * 64 * 2
    sizes = cast("dict[ImageFormat, int]", result.sizes)  # what a caller might try
    changed: Exception | None = None
    try:
        sizes["IA8"] = 1
    except TypeError as exc:
        changed = exc
    assert changed is not None, "the sizes can be changed"
    assert result.size == 64 * 64 * 2
