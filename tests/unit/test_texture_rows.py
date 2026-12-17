"""Rows of the Textures window (P7-T03a): chosen values, sizes and override edits."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from ctstudio.core.project.manifest import TextureOverride
from ctstudio.core.textures import rows as r
from ctstudio.core.textures.analyze import AlphaClass, TextureAnalysis, TextureReadError
from ctstudio.core.textures.recommend import HUGE_TOTAL_BYTES, encoded_size
from ctstudio.core.textures.rows import TextureRow, reset, set_override, texture_row, texture_rows

pytestmark = pytest.mark.timeout(60)

ROAD = Path("exports/road.png")
GLASS = Path("exports/glass.png")


def analysis(
    alpha: AlphaClass = "none", *, size: tuple[int, int] = (64, 64), gray: bool = False
) -> TextureAnalysis:
    return TextureAnalysis(size[0], size[1], alpha, gray, False)


def broken(path: Path) -> TextureReadError:
    return TextureReadError(path, f"The picture {path.name} is broken.", "hint", "details")


def test_recommended_row() -> None:
    row = texture_row(ROAD, analysis(), None)
    assert (row.name, row.path, row.format, row.mipmaps) == ("road.png", ROAD, "CMPR", 3)
    assert row.size == encoded_size("CMPR", 64, 64, mipmaps=3) == 2048 + 512 + 128 + 32
    assert row.recommendation is not None and row.recommendation.format == "CMPR"
    assert (row.overridden, row.supported, row.error, row.warnings) == (False, True, None, ())


def test_every_texture_counts_as_tiling_until_p7_t04() -> None:
    assert r.TILING is True
    assert texture_row(GLASS, analysis("translucent"), None).mipmaps == 3


def test_override_wins_field_by_field() -> None:
    row = texture_row(ROAD, analysis(), TextureOverride(format="RGBA32"))
    assert (row.format, row.mipmaps, row.overridden) == ("RGBA32", 3, True)
    assert row.size == encoded_size("RGBA32", 64, 64, mipmaps=3)
    row = texture_row(ROAD, analysis(), TextureOverride(mipmaps=0))
    assert (row.format, row.mipmaps, row.size) == ("CMPR", 0, 2048)


def test_override_with_unknown_keys_only_is_not_overridden() -> None:
    row = texture_row(ROAD, analysis(), TextureOverride(extra={"future": 1}))
    assert (row.format, row.overridden) == ("CMPR", False)


def test_palette_format_is_unsupported_without_size() -> None:
    row = outcome(lambda: texture_row(ROAD, analysis(), TextureOverride(format="C8")))
    assert isinstance(row, TextureRow), row
    assert (row.format, row.supported, row.size, row.overridden) == ("C8", False, None, True)


def test_unreadable_picture_row() -> None:
    error = broken(ROAD)
    row = texture_row(ROAD, error, None)
    assert (row.analysis, row.error, row.recommendation) == (None, error, None)
    assert (row.format, row.mipmaps, row.size, row.warnings) == (None, None, None, ())
    assert row.supported
    chosen = texture_row(ROAD, error, TextureOverride(format="I8", mipmaps=1))
    assert (chosen.format, chosen.mipmaps, chosen.size) == ("I8", 1, None)


def test_warnings_come_from_the_recommendation() -> None:
    row = texture_row(ROAD, analysis(size=(100, 60)), None)
    assert [w.code for w in row.warnings] == ["not_power_of_two"]


def test_rows_in_order_with_their_overrides() -> None:
    overrides = {"glass.png": TextureOverride(format="IA8"), "gone.png": TextureOverride(mipmaps=1)}
    made = texture_rows([ROAD, GLASS], [analysis(), analysis("translucent")], overrides)
    assert [(row.name, row.format) for row in made] == [("road.png", "CMPR"), ("glass.png", "IA8")]
    assert made[1].override == overrides["glass.png"]
    with pytest.raises(ValueError, match="2 pictures but 1 analyses"):
        texture_rows([ROAD, GLASS], [analysis()], {})


def test_total_size_counts_known_sizes() -> None:
    made = [
        texture_row(ROAD, analysis(), None),
        texture_row(GLASS, broken(GLASS), None),
        texture_row(Path("c.png"), analysis(), TextureOverride(format="C4")),
    ]
    assert r.total_size(made) == 2720
    assert r.total_size([]) == 0


def test_total_warning() -> None:
    def row(size: int | None) -> TextureRow:
        return replace(texture_row(ROAD, analysis(), None), size=size)

    limit = HUGE_TOTAL_BYTES
    assert r.total_warning([row(limit - 10), row(10), row(None)]) is None
    warning = r.total_warning([row(limit - 10), row(11)])
    assert warning is not None and warning.code == "huge_total"
    assert r.total_warning([]) is None


def row_of(override: TextureOverride | None = None) -> TextureRow:
    return texture_row(ROAD, analysis(), override)


def test_set_override_stores_only_differences() -> None:
    row = row_of()
    assert set_override({}, row, format="RGB5A3") == {"road.png": TextureOverride("RGB5A3")}
    assert set_override({}, row, mipmaps=1) == {"road.png": TextureOverride(mipmaps=1)}
    assert set_override({}, row, format="CMPR", mipmaps=3) == {}, "the recommendation was stored"
    both = set_override({}, row, format="I4", mipmaps=0)
    assert both == {"road.png": TextureOverride("I4", 0)}


def test_set_override_back_to_the_recommendation_removes_the_entry() -> None:
    table = {"road.png": TextureOverride("RGB5A3", 1), "other.png": TextureOverride(mipmaps=2)}
    row = row_of(table["road.png"])
    half = set_override(table, row, format="CMPR")
    assert half == {"road.png": TextureOverride(mipmaps=1), "other.png": table["other.png"]}
    assert set_override(half, row, mipmaps=3) == {"other.png": table["other.png"]}
    assert table["road.png"] == TextureOverride("RGB5A3", 1), "the input table was changed"


def test_set_override_keeps_unknown_keys() -> None:
    table = {"road.png": TextureOverride("RGB5A3", extra={"future": "é"})}
    kept = set_override(table, row_of(table["road.png"]), format="CMPR")
    assert kept == {"road.png": TextureOverride(extra={"future": "é"})}


def test_set_override_on_an_unreadable_picture_stores_the_value() -> None:
    row = texture_row(ROAD, broken(ROAD), None)
    assert set_override({}, row, format="CMPR", mipmaps=3) == {
        "road.png": TextureOverride("CMPR", 3)
    }


@pytest.mark.parametrize("value", ["C4", "PNG", "cmpr"])
def test_set_override_refuses_formats_the_route_cannot_encode(value: str) -> None:
    with pytest.raises(ValueError, match="format must be one of I4, I8"):
        set_override({}, row_of(), format=value)  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [-1, 11, 2.0, True])
def test_set_override_refuses_bad_mipmap_counts(value: object) -> None:
    with pytest.raises(ValueError, match="mipmaps must be a whole number from 0 to 10"):
        set_override({}, row_of(), mipmaps=value)  # type: ignore[arg-type]


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # a raise must become an assertion failure
        return exc


def test_set_override_accepts_the_mipmap_limits() -> None:
    for count in (0, 10):
        made = outcome(lambda count=count: set_override({}, row_of(), mipmaps=count))
        assert made == {"road.png": TextureOverride(mipmaps=count)}


def test_reset() -> None:
    table = {
        "road.png": TextureOverride("RGB5A3", 1),
        "glass.png": TextureOverride("IA8", extra={"future": 1}),
        "sky.png": TextureOverride(mipmaps=0),
    }
    left = outcome(lambda: reset(table, ["road.png", "glass.png", "missing.png"]))
    assert left == {"glass.png": TextureOverride(extra={"future": 1}), "sky.png": table["sky.png"]}
    assert reset(table, []) == table
    assert len(table) == 3, "the input table was changed"
