"""The rows of the Textures window (P7-T03a): one per course texture, with its overrides.

A row joins a picture's analysis (or read error), the recommendation and the manifest's
``[components.course_model.textures."<file name>"]`` override, keyed by the picture's file
name. The chosen format and mipmap count are the override's where it sets them, else the
recommendation's. The manifest stores only what differs from the recommendation, so a
texture follows later recommendation changes unless the user chose otherwise.

``set_override`` and ``reset`` return a new override table: an entry that sets nothing and
holds no unknown keys is left out. Overrides for textures the last export no longer wrote are
kept (the picture may come back). Palette formats (C4, C8, C14X2) are valid in the manifest
but the texture route cannot encode them: such a row is ``supported = False``, without a size.

Mipmaps are recommended for tiling textures only. ``tiling`` maps a texture name (the
picture's file name without its last extension, as the importers name the TEX0) to whether a
material repeats or mirrors it (``core.materials.rules.texture_tiling``, P7-T04b); a texture
it does not list counts as tiling (``TILING``), as both importers repeat every texture.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

from ctstudio.core.project.manifest import MAX_MIPMAPS, TextureFormat, TextureOverride
from ctstudio.core.textures.analyze import TextureAnalysis, TextureReadError
from ctstudio.core.textures.recommend import (
    BLOCKS,
    Recommendation,
    TextureWarning,
    encoded_size,
    recommend,
)
from ctstudio.core.textures.recommend import total_warning as huge_total
from ctstudio.core.tools.wiimm_convert import ImageFormat

TILING = True  # a texture no material is known to clamp: both importers repeat every texture

type Overrides = Mapping[str, TextureOverride]


@dataclass(frozen=True)
class TextureRow:
    name: str  # the picture's file name, the manifest key
    path: Path
    analysis: TextureAnalysis | None  # None when the picture cannot be read (``error``)
    error: TextureReadError | None
    recommendation: Recommendation | None
    override: TextureOverride | None
    format: TextureFormat | None  # chosen: the override's, else the recommendation's
    mipmaps: int | None
    size: int | None  # estimated encoded bytes of the chosen format and mipmaps

    @property
    def overridden(self) -> bool:
        return self.override is not None and _sets_something(self.override)

    @property
    def supported(self) -> bool:
        """Whether the chosen format is one the texture route encodes (None: nothing chosen)."""
        return self.format is None or self.format in BLOCKS

    @property
    def warnings(self) -> tuple[TextureWarning, ...]:
        return () if self.recommendation is None else self.recommendation.warnings


def texture_rows(
    paths: Sequence[Path],
    outcomes: Sequence[TextureAnalysis | TextureReadError],
    overrides: Overrides,
    tiling: Mapping[str, bool] | None = None,
) -> tuple[TextureRow, ...]:
    """One row per picture, in order; ``outcomes`` is ``TextureAnalyzer.analyze_all``'s."""
    if len(paths) != len(outcomes):
        raise ValueError(f"{len(paths)} pictures but {len(outcomes)} analyses")
    tiles = tiling or {}
    return tuple(
        texture_row(path, outcome, overrides.get(path.name), tiles.get(path.stem, TILING))
        for path, outcome in zip(paths, outcomes, strict=True)
    )


def texture_row(
    path: Path,
    outcome: TextureAnalysis | TextureReadError,
    override: TextureOverride | None,
    tiling: bool = TILING,
) -> TextureRow:
    if isinstance(outcome, TextureReadError):
        analysis, error, advice = None, outcome, None
    else:
        analysis, error = outcome, None
        advice = recommend(path.name, outcome, tiling=tiling)
    format, mipmaps = _chosen(override if override is not None else TextureOverride(), advice)
    size = _size(analysis, format, mipmaps)
    return TextureRow(path.name, path, analysis, error, advice, override, format, mipmaps, size)


def total_size(rows: Sequence[TextureRow]) -> int:
    """The estimated encoded bytes of every row with a known size."""
    return sum(row.size for row in rows if row.size is not None)


def total_warning(rows: Sequence[TextureRow]) -> TextureWarning | None:
    """The warning for a course whose textures together are too large once encoded."""
    return huge_total(total_size(rows))


def set_override(
    overrides: Overrides,
    row: TextureRow,
    *,
    format: ImageFormat | None = None,
    mipmaps: int | None = None,
) -> dict[str, TextureOverride]:
    """``overrides`` with ``row``'s format and/or mipmap count set (None: left as it is).
    A value equal to the recommendation is not stored."""
    _check(format, mipmaps)
    entry = overrides.get(row.name, TextureOverride())
    advice = row.recommendation
    if format is not None:
        kept = None if advice is not None and format == advice.format else format
        entry = replace(entry, format=cast("TextureFormat | None", kept))
    if mipmaps is not None:
        entry = replace(entry, mipmaps=None if advice and mipmaps == advice.mipmaps else mipmaps)
    return _with(overrides, row.name, entry)


def reset(overrides: Overrides, names: Collection[str]) -> dict[str, TextureOverride]:
    """``overrides`` without the format and mipmaps of ``names`` (unknown keys stay)."""
    table = dict(overrides)
    for name in names:
        if name in table:
            table = _with(table, name, replace(table[name], format=None, mipmaps=None))
    return table


def _chosen(
    entry: TextureOverride, advice: Recommendation | None
) -> tuple[TextureFormat | None, int | None]:
    """The override's format and mipmap count where it sets them, else the recommendation's."""
    if advice is None:
        return entry.format, entry.mipmaps
    format = entry.format if entry.format is not None else advice.format
    mipmaps = entry.mipmaps if entry.mipmaps is not None else advice.mipmaps
    return format, mipmaps


def _check(format: ImageFormat | None, mipmaps: int | None) -> None:
    if format is not None and format not in BLOCKS:
        raise ValueError(f"format must be one of {', '.join(BLOCKS)}, not {format!r}")
    if mipmaps is not None and (type(mipmaps) is not int or not 0 <= mipmaps <= MAX_MIPMAPS):
        raise ValueError(f"mipmaps must be a whole number from 0 to {MAX_MIPMAPS}, not {mipmaps!r}")


def _with(overrides: Overrides, name: str, entry: TextureOverride) -> dict[str, TextureOverride]:
    table = dict(overrides)
    if _sets_something(entry) or entry.extra:
        table[name] = entry
    else:
        table.pop(name, None)
    return table


def _sets_something(entry: TextureOverride) -> bool:
    return entry.format is not None or entry.mipmaps is not None


def _size(
    analysis: TextureAnalysis | None, format: TextureFormat | None, mipmaps: int | None
) -> int | None:
    if analysis is None or format not in BLOCKS or mipmaps is None:
        return None
    return encoded_size(format, analysis.width, analysis.height, mipmaps=mipmaps)
