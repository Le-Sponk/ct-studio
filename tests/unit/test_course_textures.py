"""P7-T05a2: which course textures the build re-encodes (``course_textures.texture_plan``)."""

from __future__ import annotations

from pathlib import Path

import pytest
from abmatt_backend_scripts import outcome

from ctstudio.core.formats.brres import BrresTexture, ModelInfo
from ctstudio.core.pipelines.brres_backend import TextureSpec
from ctstudio.core.pipelines.course_pictures import PreparedPicture
from ctstudio.core.pipelines.course_textures import TextureNote, TexturePlan, texture_plan
from ctstudio.core.project.manifest import TextureFormat, TextureOverride
from ctstudio.core.textures.analyze import AlphaClass, TextureAnalysis, TextureReadError

WORK = Path("work")


def seen(width: int, height: int, alpha: AlphaClass = "none") -> TextureAnalysis:
    return TextureAnalysis(width, height, alpha, False, False)


def model(*textures: tuple[str, int, int, TextureFormat, int]) -> ModelInfo:
    return ModelInfo((), tuple(BrresTexture(*texture) for texture in textures))


def copy(name: str, size: tuple[int, int] | None) -> PreparedPicture:
    return PreparedPicture(WORK / name, size)


def plan(
    imported: ModelInfo,
    pictures: dict[str, tuple[str, tuple[int, int] | None, TextureAnalysis | TextureReadError]],
    overrides: dict[str, TextureOverride] | None = None,
    *,
    captured: tuple[str, ...] = (),
    tiling: dict[str, bool] | None = None,
) -> TexturePlan:
    prepared = {name: copy(file, size) for name, (file, size, _seen) in pictures.items()}
    outcomes = {name: outcome for name, (_file, _size, outcome) in pictures.items()}
    return texture_plan(
        prepared, outcomes, overrides or {}, imported, captured=captured, tiling=tiling
    )


ROAD = ("road", 64, 64, "CMPR", 3)  # what the recommendation gives a 64 px opaque picture


def test_a_texture_as_recommended_and_imported_is_left_alone() -> None:
    assert plan(model(ROAD), {"road.png": ("road.png", (64, 64), seen(64, 64))}) == TexturePlan(
        (), ()
    )


def test_an_override_wins_over_the_recommendation() -> None:
    chosen = {"road.jpg": TextureOverride(format="IA8")}  # saved under the export's name
    result = plan(model(ROAD), {"road.jpg": ("road.png", (64, 64), seen(64, 64))}, chosen)
    assert result == TexturePlan((TextureSpec("road", "IA8", 3, WORK / "road.png"),), ())


def test_the_recommendation_differs_from_what_the_import_made() -> None:
    imported = model(("road", 64, 64, "CMPR", 1), ("glass", 64, 32, "CMPR", 0))
    result = plan(
        imported,
        {
            "road.png": ("road.png", (64, 64), seen(64, 64)),
            "glass.png": ("glass.png", (64, 32), seen(64, 32, "translucent")),
        },
    )
    assert [(s.name, s.format, s.mipmaps) for s in result.specs] == [
        ("road", "CMPR", 3),
        ("glass", "RGB5A3", 2),
    ]


def test_a_clamped_texture_gets_no_mipmaps() -> None:
    result = plan(
        model(ROAD), {"road.png": ("road.png", (64, 64), seen(64, 64))}, tiling={"road": False}
    )
    assert result.specs == (TextureSpec("road", "CMPR", 0, WORK / "road.png"),)


def test_a_captured_material_s_texture_is_kept_and_listed() -> None:
    chosen = {"road.png": TextureOverride(format="IA8")}
    result = plan(
        model(ROAD),
        {"road.png": ("road.png", (64, 64), seen(64, 64))},
        chosen,
        captured=("road.png",),
    )
    assert result == TexturePlan(
        (),
        (TextureNote("road.png", "captured", "road.png: kept as your BrawlCrate edits left it."),),
    )


def test_the_stand_in_checkerboard_is_listed() -> None:
    imported = model(("road", 32, 32, "CMPR", 0), ("small", 32, 32, "CMPR", 0))
    result = plan(
        imported,
        {
            "road.png": ("road.png", (64, 64), seen(64, 64)),
            "small.png": ("small.png", (32, 32), seen(32, 32)),  # really 32 px: no stand-in
        },
    )
    assert result.specs == (TextureSpec("small", "CMPR", 2, WORK / "small.png"),)
    assert result.notes == (
        TextureNote(
            "road.png",
            "stand_in",
            "road.png did not reach the model: the import put a checkerboard in its place. "
            "Save it as a PNG of at most 1024 px a side.",
        ),
    )


def test_a_picture_of_another_size_than_the_texture_is_left() -> None:
    result = plan(
        model(("fence", 64, 32, "CMPR", 0)), {"fence.png": ("fence.png", (100, 60), seen(100, 60))}
    )
    assert result == TexturePlan(
        (),
        (
            TextureNote(
                "fence.png",
                "size",
                "fence.png is 100x60 px, but the model holds it at 64x32; its texture keeps "
                "the format the import gave it.",
            ),
        ),
    )


def test_a_texture_name_that_is_no_plain_file_name() -> None:
    result = plan(
        model(("con", 64, 64, "CMPR", 0)), {"con.png": ("con.png", (64, 64), seen(64, 64))}
    )
    assert [(n.kept, n.text) for n in result.notes] == [
        (
            "name",
            "con.png: the texture name 'con' cannot be used as a file name; its texture keeps "
            "the format the import gave it. Rename the picture in Blender (letters, digits, - "
            "and _).",
        )
    ]
    assert result.specs == ()


def test_a_palette_format_is_listed_not_failed() -> None:
    chosen = {"road.png": TextureOverride(format="C8")}
    result = outcome(
        lambda: plan(model(ROAD), {"road.png": ("road.png", (64, 64), seen(64, 64))}, chosen)
    )
    assert result == TexturePlan(
        (),
        (
            TextureNote(
                "road.png",
                "palette",
                "road.png: CT Studio cannot make C8 textures; its texture keeps the format the "
                "import gave it.",
            ),
        ),
    )


@pytest.mark.parametrize(("imported", "specs"), [(3, 1), (6, 0)])
def test_too_many_mipmaps_are_lowered(imported: int, specs: int) -> None:
    chosen = {"road.png": TextureOverride(mipmaps=9)}
    result = plan(
        model(("road", 64, 64, "CMPR", imported)),
        {"road.png": ("road.png", (64, 64), seen(64, 64))},
        chosen,
    )
    assert result.specs == (TextureSpec("road", "CMPR", 6, WORK / "road.png"),)[:specs]
    assert result.notes == (
        TextureNote(
            "road.png",
            "fewer_mipmaps",
            "road.png is 64x64 px, so it gets 6 mipmaps, fewer than chosen.",
        ),
    )


def test_pictures_without_a_texture_an_outcome_or_a_reading() -> None:
    failed = TextureReadError(WORK / "road.png", "Could not read it.", "Try again.", "")
    result = outcome(
        lambda: plan(
            model(ROAD, ("bad", 8, 8, "CMPR", 0)),
            {
                "road.png": ("road.png", (64, 64), failed),  # read by Pillow, analysis failed
                "bad.png": ("bad.png", None, failed),  # not read at all: course_pictures said so
                "unused.png": ("unused.png", (8, 8), seen(8, 8)),  # the model has no such texture
            },
        )
    )
    assert result == TexturePlan(
        (),
        (
            TextureNote(
                "road.png",
                "unanalysed",
                "road.png could not be looked at; its texture keeps the format the import gave it.",
            ),
        ),
    )
    prepared = {"road.png": copy("road.png", (64, 64))}
    chosen = {"road.png": TextureOverride(format="IA8")}
    assert outcome(lambda: texture_plan(prepared, {}, chosen, model(ROAD))) == TexturePlan((), ())
