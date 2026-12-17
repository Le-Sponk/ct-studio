"""TEX0 format, mipmaps and size estimates for an analysed picture (P7-T02).

``RULES`` is the recommendation, as data: one row per alpha class and grayscale, naming the
format and the alternatives the Textures page offers (more for pictures with a smooth
gradient, which CMPR's 4-colour blocks show as bands). Defaults from the phase file and
MKW_DOMAIN.md §3; the owner validates them at HC2.

Mipmaps are recommended only for **tiling** textures, which the caller says: a texture that a
material repeats (wrap mode repeat or mirror in U or V, P7-T04), where distance moiré shows.
A picture alone cannot tell. The count follows Wiimm's and ABMatt's defaults: smaller images
down to 8 px on the shorter side, at most 4 (TOOLS.md, P7-T01d).

``encoded_size`` is the TEX0 image data wimgt writes (measured on wimgt 2.42a for every format,
power-of-two and other sizes, with mipmaps; the 64-byte header is not counted): each image is
stored in whole blocks, each mipmap halves both sides down to 1 px.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from ctstudio.core.textures.analyze import MAX_SIZE, AlphaClass, TextureAnalysis
from ctstudio.core.tools.wiimm_convert import ImageFormat


@dataclass(frozen=True)
class Rule:
    alpha: AlphaClass
    grayscale: bool
    format: ImageFormat
    offers: tuple[ImageFormat, ...] = ()
    smooth_offers: tuple[ImageFormat, ...] = ()  # offered as well when it has a gradient


RULES: tuple[Rule, ...] = (
    Rule("none", False, "CMPR", smooth_offers=("RGB565",)),
    Rule("none", True, "CMPR", offers=("I8",)),
    Rule("binary", False, "CMPR", smooth_offers=("RGB5A3",)),
    Rule("binary", True, "CMPR", smooth_offers=("IA8",)),
    Rule("translucent", False, "RGB5A3", smooth_offers=("RGBA32",)),
    Rule("translucent", True, "IA8"),
)
_RULE_FOR = {(rule.alpha, rule.grayscale): rule for rule in RULES}

MIPMAP_SMALLEST = 8  # px on the shorter side
MIPMAP_MOST = 4
HUGE_TOTAL_BYTES = 4 * 1024 * 1024  # encoded textures of one model (owner question, P7-T02)
_MIB = 1024 * 1024

# Block width, block height and bits per pixel of each format (TEX0 stores whole blocks).
BLOCKS: dict[ImageFormat, tuple[int, int, int]] = {
    "I4": (8, 8, 4),
    "I8": (8, 4, 8),
    "IA4": (8, 4, 8),
    "IA8": (4, 4, 16),
    "RGB565": (4, 4, 16),
    "RGB5A3": (4, 4, 16),
    "RGBA32": (4, 4, 32),
    "CMPR": (8, 8, 4),
}

WarningCode = Literal["not_power_of_two", "too_large", "huge_total"]


@dataclass(frozen=True)
class TextureWarning:
    code: WarningCode
    message: str
    hint: str


@dataclass(frozen=True)
class Recommendation:
    format: ImageFormat
    mipmaps: int
    offers: tuple[ImageFormat, ...]  # other formats worth offering, best first
    sizes: Mapping[ImageFormat, int]  # estimated encoded bytes of every format (read-only)
    warnings: tuple[TextureWarning, ...]

    @property
    def size(self) -> int:
        return self.sizes[self.format]


def recommend(name: str, analysis: TextureAnalysis, *, tiling: bool) -> Recommendation:
    """The format and mipmap count for texture ``name``; ``tiling``: a material repeats it."""
    rule = _RULE_FOR[(analysis.alpha, analysis.grayscale)]
    width, height = analysis.width, analysis.height
    mipmaps = mipmap_count(width, height) if tiling else 0
    offers = rule.offers + rule.smooth_offers if analysis.has_gradient else rule.offers
    sizes: dict[ImageFormat, int] = {
        each: encoded_size(each, width, height, mipmaps=mipmaps) for each in BLOCKS
    }
    warnings = texture_warnings(name, analysis)
    return Recommendation(rule.format, mipmaps, offers, MappingProxyType(sizes), warnings)


def mipmap_count(
    width: int, height: int, *, smallest: int = MIPMAP_SMALLEST, most: int = MIPMAP_MOST
) -> int:
    """Halvings until the shorter side would go below ``smallest`` px, at most ``most``."""
    halvings = (min(width, height) // smallest).bit_length() - 1
    return max(0, min(most, halvings))


def encoded_size(format: ImageFormat, width: int, height: int, *, mipmaps: int) -> int:
    """Bytes of TEX0 image data for the picture and ``mipmaps`` smaller images."""
    block_width, block_height, bits = BLOCKS[format]
    total = 0
    for level in range(mipmaps + 1):
        columns = -(-max(1, width >> level) // block_width)
        rows = -(-max(1, height >> level) // block_height)
        total += columns * block_width * rows * block_height * bits // 8
    return total


def power_of_two_up(side: int) -> int:
    """The next power of two from ``side`` (ABMatt resizes up, P7-T01d), at most 1024."""
    return min(MAX_SIZE, 1 << (side - 1).bit_length())


def suggested_size(width: int, height: int) -> tuple[int, int]:
    """Powers of two for a resize: the picture scaled to fit ``MAX_SIZE`` (keeping its shape),
    then each side rounded up."""
    scale = min(1.0, MAX_SIZE / max(width, height))
    return power_of_two_up(max(1, round(width * scale))), power_of_two_up(
        max(1, round(height * scale))
    )


def texture_warnings(name: str, analysis: TextureAnalysis) -> tuple[TextureWarning, ...]:
    """At most one warning: a picture that is too large is also told its power-of-two size."""
    size = f"{analysis.width}x{analysis.height}"
    suggested = "x".join(str(side) for side in suggested_size(analysis.width, analysis.height))
    if analysis.too_large:
        message = (
            f"Texture {name} is {size} pixels, larger than the {MAX_SIZE} pixels per side "
            "the Wii can use."
        )
        hint = f"Resize the picture to {suggested} pixels in an image editor."
        return (TextureWarning("too_large", message, hint),)
    if not analysis.power_of_two:
        message = (
            f"Texture {name} is {size} pixels. Sides that are not a power of two (8, 16, 32, "
            "64, ... 1024) can be resized when the model is built, or look wrong in the game."
        )
        hint = f"Resize the picture to {suggested} pixels in an image editor."
        return (TextureWarning("not_power_of_two", message, hint),)
    return ()


def total_warning(total_bytes: int) -> TextureWarning | None:
    """A warning when one model's encoded textures together pass ``HUGE_TOTAL_BYTES``."""
    if total_bytes <= HUGE_TOTAL_BYTES:
        return None
    message = (
        f"The textures take {math.ceil(total_bytes * 10 / _MIB) / 10:.1f} MiB once encoded, "
        f"more than the "
        f"{HUGE_TOTAL_BYTES // _MIB} MiB CT Studio suggests for one track. A track that "
        "needs too much memory can fail to load on a Wii."
    )
    hint = "Use smaller pictures, CMPR where it looks good enough, or fewer mipmaps."
    return TextureWarning("huge_total", message, hint)
