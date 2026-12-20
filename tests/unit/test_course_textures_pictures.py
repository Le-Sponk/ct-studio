"""P7-T05a2 (review 1): texture plans from what ``course_pictures`` really prepares, checked
against ``texture_formats``' own refusals, and captured names in any letter case."""

from __future__ import annotations

from pathlib import Path

from test_course_pictures import export
from test_course_textures import ROAD, model, plan, seen

from ctstudio.core.pipelines import texture_formats
from ctstudio.core.pipelines.course_pictures import prepare_export
from ctstudio.core.pipelines.course_textures import TextureNote, TexturePlan, texture_plan
from ctstudio.core.project.manifest import TextureOverride
from ctstudio.core.textures.analyze import TextureAnalysis


def checked(result: TexturePlan, imported: object) -> None:
    """``set_formats`` checks these before any tool runs: a plan must pass them."""
    texture_formats._check(Path("course.brres"), imported, result.specs)  # pyright: ignore[reportPrivateUsage, reportArgumentType]


def test_two_pictures_of_one_texture_name_give_one_spec(tmp_path: Path) -> None:
    found = export(tmp_path, {"a.jpg": ((64, 64), "JPEG"), "a.png": ((64, 64), "PNG")})
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert [n.done for n in prepared.notes] == ["name_taken"]  # a.jpg stays a.jpg
    imported = model(("a", 64, 64, "CMPR", 0))
    outcomes: dict[str, TextureAnalysis] = {name: seen(64, 64) for name in prepared.pictures}
    result = texture_plan(prepared.pictures, outcomes, {}, imported)
    assert [(s.name, s.image.name) for s in result.specs] == [("a", "a.png")]
    assert result.notes == ()
    checked(result, imported)


def test_a_picture_left_as_it_was_gets_no_spec(tmp_path: Path) -> None:
    """A 32 px TGA ``course_pictures`` could not convert: the import shows its stand-in, the
    same size, and ``set_formats`` would refuse a picture that is not PNG."""
    imported = model(("c", 32, 32, "CMPR", 0))
    result = plan(imported, {"c.tga": ("c.tga", (32, 32), seen(32, 32))})
    assert result == TexturePlan((), ())
    png = plan(imported, {"c.png": ("c.png", (32, 32), seen(32, 32))})
    assert [(s.name, s.image.name) for s in png.specs] == [("c", "c.png")]  # as a PNG it would


def test_a_picture_course_pictures_could_not_read_is_not_listed_again() -> None:
    result = plan(
        model(("road", 32, 32, "CMPR", 0), ("big", 64, 64, "CMPR", 0)),
        {
            "road.png": ("road.png", None, seen(64, 64)),  # the stand-in for a damaged picture
            "big.png": ("big.png", None, seen(64, 64)),
        },
    )
    assert result == TexturePlan((), ())


def test_captured_names_match_in_any_letter_case() -> None:
    result = plan(
        model(ROAD), {"road.png": ("road.png", (64, 64), seen(64, 64))}, captured=("Road.PNG",)
    )
    assert result == TexturePlan(
        (),
        (TextureNote("road.png", "captured", "road.png: kept as your BrawlCrate edits left it."),),
    )


def test_too_many_recommended_mipmaps_say_so() -> None:
    """The analysis is of the export's picture (64 px), the texture is smaller (4 px)."""
    result = plan(
        model(("tiny", 4, 4, "CMPR", 0)), {"tiny.png": ("tiny.png", (4, 4), seen(64, 64))}
    )
    assert [(s.name, s.mipmaps) for s in result.specs] == [("tiny", 2)]
    assert result.notes == (
        TextureNote(
            "tiny.png",
            "fewer_mipmaps",
            "tiny.png is 4x4 px, so it gets 2 mipmaps, fewer than recommended.",
        ),
    )


def test_a_format_alone_chosen_keeps_the_mipmaps_recommended() -> None:
    chosen = {"tiny.png": TextureOverride(format="IA8")}
    result = plan(
        model(("tiny", 4, 4, "CMPR", 0)), {"tiny.png": ("tiny.png", (4, 4), seen(64, 64))}, chosen
    )
    assert [(s.format, s.mipmaps) for s in result.specs] == [("IA8", 2)]
    assert [n.text.endswith("fewer than recommended.") for n in result.notes] == [True]


def test_a_picture_named_in_capitals_is_planned() -> None:
    """``course_pictures`` keeps a PNG's own name, ``.PNG`` included."""
    result = plan(
        model(("Road", 64, 64, "CMPR", 0)), {"Road.PNG": ("Road.PNG", (64, 64), seen(64, 64))}
    )
    assert [(s.name, s.image.name) for s in result.specs] == [("Road", "Road.PNG")]
