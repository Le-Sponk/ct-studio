"""P7-T05a1 (review rounds 2 and 3): pictures given twice or named alike, and pictures
whose pixels need care when converted (``course_pictures``)."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from test_course_pictures import export, picture

from ctstudio.core.pipelines import course_pictures
from ctstudio.core.pipelines.course_pictures import PictureNote, prepare_export


def test_a_picture_given_twice_is_prepared_once(tmp_path: Path) -> None:
    """Review 2: a texture shared by two materials may be listed twice (in any letter case)."""
    found = export(tmp_path, {"road.jpg": ((8, 8), "JPEG")})
    other_case = found[0].with_name("ROAD.JPG")
    # on Windows and macOS that is the same file; on Linux it does not exist (another file)
    found += [found[0], *([other_case] if other_case.exists() else [])]
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert [(n.picture, n.done) for n in prepared.notes] == [("road.jpg", "converted")]
    assert sorted(p.name for p in (tmp_path / "work").iterdir()) == ["course.dae", "road.png"]
    assert list(prepared.pictures) == ["road.jpg"]
    assert "<init_from>road.png</init_from></image>" in prepared.dae.read_text(encoding="utf-8")


def test_two_pictures_of_one_name_in_two_folders(tmp_path: Path) -> None:
    found = export(tmp_path, {"grass.png": ((8, 8), "PNG")})
    (tmp_path / "exports" / "sub").mkdir()
    other = picture(tmp_path / "exports" / "sub", "Grass.png", (4, 4), "PNG")
    prepared = prepare_export(
        tmp_path / "exports" / "course.dae", [*found, other], tmp_path / "work"
    )
    assert prepared.pictures["grass.png"].copy.read_bytes() == found[0].read_bytes()
    assert list(prepared.pictures) == ["grass.png"]
    assert prepared.notes == (
        PictureNote(
            "Grass.png",
            "same_name",
            "Two pictures are named Grass.png; only the first is used. Rename one of them in "
            "Blender.",
        ),
    )


@pytest.mark.parametrize(("mode", "kept"), [("RGBa", "RGBA"), ("La", "LA"), ("CMYK", "RGB")])
def test_alpha_stored_premultiplied_is_kept(mode: str, kept: str) -> None:
    """Review 2: Pillow opens TIFFs with premultiplied alpha as RGBa / La (it cannot write
    them, so the conversion is tested on its own)."""
    ready = course_pictures._png_ready(Image.new(mode, (8, 4)))  # pyright: ignore[reportPrivateUsage]
    assert ready.mode == kept


def test_a_palette_picture_keeps_its_colours_when_made_smaller(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review 3: resizing a palette picture with filtering mixes palette numbers, not colours
    (Pillow opens some pictures as PA but cannot write one, so the opening is replaced)."""
    found = export(tmp_path, {"road.png": ((8, 8), "PNG")})
    pa = Image.new("RGBA", (2048, 8), (200, 0, 0, 128)).convert("PA")

    def opened(_picture: Path) -> tuple[Image.Image, str]:
        return pa, "converted"

    monkeypatch.setattr(course_pictures, "_opened", opened)
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    with Image.open(prepared.pictures["road.png"].copy) as image:
        assert image.size == (1024, 4)
        pixel = image.convert("RGBA").getpixel((512, 2))
        assert isinstance(pixel, tuple), pixel
        red, green, blue, alpha = pixel
        assert red >= 198 and (green, blue, alpha) == (0, 0, 128)  # alpha rounding: 199
