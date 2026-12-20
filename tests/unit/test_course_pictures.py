"""P7-T05a1: the copy of the course model's export the import reads (``course_pictures``).

Generated pictures and a hand-written DAE; rszst's behaviour behind it is measured in
``tests/integration/test_rszst_picture_standin.py`` (TOOLS.md).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image

from ctstudio.core.materials.dae_map import material_textures
from ctstudio.core.pipelines import course_pictures
from ctstudio.core.pipelines.course_pictures import (
    MAX_SIDE,
    PictureNote,
    PreparedExport,
    prepare_export,
)

DAE = """<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<library_images>
<image id="road.jpg" name="road"><init_from>road.jpg</init_from></image>
<image id="grass-img"><init_from>file:///C:/Users/x/My%20Exports/grass.tga</init_from></image>
<image id="wall-img"><init_from>sub/wall.bmp</init_from></image>
<image id="big-img"><init_from>big.png</init_from></image>
</library_images>
<library_effects>
<effect id="road-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>road.jpg</init_from></surface></newparam></profile_COMMON></effect>
<effect id="grass-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>grass-img</init_from></surface></newparam></profile_COMMON></effect>
</library_effects>
<library_materials>
<material id="Road" name="Road"><instance_effect url="#road-fx"/></material>
<material id="Grass" name="Grass"><instance_effect url="#grass-fx"/></material>
</library_materials>
</COLLADA>
"""


def picture(folder: Path, name: str, size: tuple[int, int], kind: str) -> Path:
    path = folder / name
    mode = "RGB" if kind in ("JPEG", "BMP") else "RGBA"
    Image.new(mode, size, (200, 40, 10) if mode == "RGB" else (200, 40, 10, 255)).save(path, kind)
    return path


def export(tmp_path: Path, pictures: dict[str, tuple[tuple[int, int], str]]) -> list[Path]:
    folder = tmp_path / "exports"
    folder.mkdir()
    (folder / "course.dae").write_bytes(DAE.encode())
    return [picture(folder, name, size, kind) for name, (size, kind) in pictures.items()]


def outcome(call: Callable[[], PreparedExport]) -> PreparedExport | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def digest(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


def opened(path: Path) -> tuple[str | None, tuple[int, int]]:
    with Image.open(path) as image:
        return image.format, image.size


def test_jpg_tga_and_bmp_become_pngs_the_dae_copy_names(tmp_path: Path) -> None:
    found = export(
        tmp_path,
        {
            "road.jpg": ((64, 32), "JPEG"),
            "grass.tga": ((16, 16), "TGA"),
            "wall.bmp": ((8, 8), "BMP"),
        },
    )
    before = digest(tmp_path / "exports")
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert {name: (p.copy.name, opened(p.copy)) for name, p in prepared.pictures.items()} == {
        "road.jpg": ("road.png", ("PNG", (64, 32))),
        "grass.tga": ("grass.png", ("PNG", (16, 16))),
        "wall.bmp": ("wall.png", ("PNG", (8, 8))),
    }
    assert [(n.picture, n.done) for n in prepared.notes] == [
        ("road.jpg", "converted"),
        ("grass.tga", "converted"),
        ("wall.bmp", "converted"),
    ]
    assert prepared.notes[0].text == "road.jpg was converted to PNG, which the import reads."
    text = prepared.dae.read_text(encoding="utf-8")
    assert prepared.dae == tmp_path / "work" / "course.dae"
    assert '<image id="road.jpg" name="road"><init_from>road.png</init_from></image>' in text
    assert "<init_from>grass.png</init_from>" in text and "<init_from>wall.png</init_from>" in text
    assert '<surface type="2D">\n<init_from>road.jpg</init_from>' in text, "an image id"
    assert (
        text.replace("road.png</init_from></image>", "road.jpg</init_from></image>")
        .replace("<init_from>grass.png<", "<init_from>file:///C:/Users/x/My%20Exports/grass.tga<")
        .replace("<init_from>wall.png<", "<init_from>sub/wall.bmp<")
        == DAE
    )
    assert [m.textures for m in material_textures(prepared.dae)] == [("road.png",), ("grass.png",)]
    assert digest(tmp_path / "exports") == before, "the export is left alone"


@pytest.mark.parametrize(
    ("size", "fitted"),
    [
        ((2048, 512), (1024, 256)),
        ((1500, 1000), (750, 500)),
        ((1025, 3), (512, 1)),
        ((3, 4096), (1, 1024)),
        ((4096, 3), (1024, 1)),
    ],
)
def test_a_picture_over_1024_px_is_halved_until_it_fits(
    tmp_path: Path, size: tuple[int, int], fitted: tuple[int, int]
) -> None:
    found = export(tmp_path, {"big.png": (size, "PNG")})
    result = outcome(
        lambda: prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    )
    assert isinstance(result, PreparedExport), result  # a side never reaches 0 px
    prepared = result
    assert opened(prepared.pictures["big.png"].copy) == ("PNG", fitted)
    assert prepared.pictures["big.png"].copy == tmp_path / "work" / "big.png"
    detail = f"{size[0]}x{size[1]} → {fitted[0]}x{fitted[1]}"
    assert prepared.notes == (
        PictureNote(
            "big.png",
            "smaller",
            f"big.png was made smaller ({detail}): textures are at most 1024 px a side.",
        ),
    )
    assert prepared.dae.read_bytes() == DAE.encode(), "nothing renamed"


def test_a_large_jpg_is_converted_and_made_smaller(tmp_path: Path) -> None:
    found = export(tmp_path, {"road.jpg": ((2048, 2048), "JPEG")})
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert opened(prepared.pictures["road.jpg"].copy) == ("PNG", (1024, 1024))
    assert [(n.done, n.text.split(" (")[1][:20]) for n in prepared.notes] == [
        ("smaller", "2048x2048 → 1024x102")
    ]
    assert "<init_from>road.png</init_from></image>" in prepared.dae.read_text(encoding="utf-8")


def test_pngs_up_to_1024_px_are_copied_byte_for_byte(tmp_path: Path) -> None:
    found = export(
        tmp_path, {"big.png": ((MAX_SIDE, MAX_SIDE), "PNG"), "small.png": ((100, 60), "PNG")}
    )
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert prepared.notes == ()
    for original in found:
        assert prepared.pictures[original.name].copy.read_bytes() == original.read_bytes()
    assert prepared.dae.read_bytes() == DAE.encode()


def test_an_unreadable_picture_is_copied_with_a_note(tmp_path: Path) -> None:
    found = export(tmp_path, {})
    (tmp_path / "exports" / "road.jpg").write_bytes(b"not a picture")
    found = [tmp_path / "exports" / "road.jpg"]
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert prepared.pictures["road.jpg"].copy.read_bytes() == b"not a picture"
    assert prepared.pictures["road.jpg"].copy == tmp_path / "work" / "road.jpg"
    assert prepared.notes == (
        PictureNote(
            "road.jpg",
            "unreadable",
            "road.jpg could not be read; it is passed on as it is, and the model may show a "
            "checkerboard in its place.",
        ),
    )
    assert prepared.dae.read_bytes() == DAE.encode()


def test_a_conversion_whose_name_is_taken_is_not_made(tmp_path: Path) -> None:
    found = export(tmp_path, {"Road.PNG": ((8, 8), "PNG"), "road.jpg": ((8, 8), "JPEG")})
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert prepared.pictures["road.jpg"].copy.read_bytes() == found[1].read_bytes()
    assert prepared.notes == (
        PictureNote(
            "road.jpg",
            "name_taken",
            "road.jpg was not converted to PNG: road.png already exists. Rename one of the "
            "pictures in Blender.",
        ),
    )
    assert prepared.dae.read_bytes() == DAE.encode()


def test_two_conversions_to_one_name_make_only_the_first(tmp_path: Path) -> None:
    found = export(tmp_path, {"road.jpg": ((8, 8), "JPEG"), "road.tga": ((4, 4), "TGA")})
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert opened(prepared.pictures["road.jpg"].copy) == ("PNG", (8, 8))
    assert prepared.pictures["road.tga"].copy.name == "road.tga"
    assert [(n.picture, n.done) for n in prepared.notes] == [
        ("road.jpg", "converted"),
        ("road.tga", "name_taken"),
    ]


def test_a_large_png_keeps_its_name(tmp_path: Path) -> None:
    found = export(tmp_path, {"Big.Fence.PNG": ((2048, 64), "PNG")})
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert (
        prepared.pictures["Big.Fence.PNG"].copy.name == "Big.Fence.PNG"
    )  # str: Windows paths ignore case
    assert opened(prepared.pictures["Big.Fence.PNG"].copy) == ("PNG", (1024, 32))


def test_the_record_holds_each_copy_s_size(tmp_path: Path) -> None:
    found = export(tmp_path, {"big.png": ((2048, 64), "PNG"), "road.jpg": ((64, 32), "JPEG")})
    (tmp_path / "exports" / "bad.png").write_bytes(b"not a picture")
    found.append(tmp_path / "exports" / "bad.png")
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert {name: p.size for name, p in prepared.pictures.items()} == {
        "big.png": (1024, 32),
        "road.jpg": (64, 32),
        "bad.png": None,
    }


def test_rszst_goes_by_the_extension_not_the_content(tmp_path: Path) -> None:
    """Review 1: PNG data named .jpg is a stand-in for rszst; JPEG data named .png is read."""
    folder = tmp_path / "exports"
    found = export(tmp_path, {})
    Image.new("RGBA", (16, 8), (1, 2, 3, 255)).save(folder / "road.jpg", "PNG")
    Image.new("RGB", (8, 4), (1, 2, 3)).save(folder / "big.png", "JPEG")
    found = [folder / "road.jpg", folder / "big.png"]
    prepared = prepare_export(folder / "course.dae", found, tmp_path / "work")
    assert {n: (p.copy.name, opened(p.copy)) for n, p in prepared.pictures.items()} == {
        "road.jpg": ("road.png", ("PNG", (16, 8))),
        "big.png": ("big.png", ("PNG", (8, 4))),
    }
    assert [(n.picture, n.done) for n in prepared.notes] == [
        ("road.jpg", "converted"),
        ("big.png", "converted"),
    ]
    assert "<init_from>road.png</init_from></image>" in prepared.dae.read_text(encoding="utf-8")


def test_every_reference_names_its_copy_in_the_flat_folder(tmp_path: Path) -> None:
    """Review 1: a reference with a folder or a file URL is made bare even when the picture
    keeps its name; one in another letter case is renamed too."""
    folder = tmp_path / "exports"
    folder.mkdir()
    dae = (
        DAE.replace("sub/wall.bmp", "sub/big.png")
        .replace("<init_from>big.png</init_from>", "<init_from>file:///C:/x/Water.PNG</init_from>")
        .replace(
            "<init_from>road.jpg</init_from></image>", "<init_from>Road.JPG</init_from></image>"
        )
    )
    (folder / "course.dae").write_bytes(dae.encode())
    found = [
        picture(folder, "big.png", (2048, 16), "PNG"),
        picture(folder, "water.png", (8, 8), "PNG"),
        picture(folder, "road.jpg", (8, 8), "JPEG"),
    ]
    prepared = prepare_export(folder / "course.dae", found, tmp_path / "work")
    text = prepared.dae.read_text(encoding="utf-8")
    assert '<image id="wall-img"><init_from>big.png</init_from></image>' in text
    assert '<image id="big-img"><init_from>water.png</init_from></image>' in text
    assert '<image id="road.jpg" name="road"><init_from>road.png</init_from></image>' in text
    assert text.count("file://") == 1, "only grass.tga's, not given, is left"


def test_a_name_with_xml_entities(tmp_path: Path) -> None:
    folder = tmp_path / "exports"
    folder.mkdir()
    dae = DAE.replace(
        "<init_from>road.jpg</init_from></image>",
        "<init_from>Rock &amp; Moss.jpg</init_from></image>",
    )
    (folder / "course.dae").write_bytes(dae.encode())
    found = [picture(folder, "Rock & Moss.jpg", (8, 8), "JPEG")]
    prepared = prepare_export(folder / "course.dae", found, tmp_path / "work")
    text = prepared.dae.read_text(encoding="utf-8")
    assert "<init_from>Rock &amp; Moss.png</init_from></image>" in text
    assert material_textures(prepared.dae)[0].textures == ("Rock & Moss.png",)


def test_a_dae_that_is_not_utf8_is_kept_byte_for_byte(tmp_path: Path) -> None:
    folder = tmp_path / "exports"
    folder.mkdir()
    dae = DAE.replace('name="road"', 'name="Stra\xdfe"').encode("latin-1")
    (folder / "course.dae").write_bytes(dae)
    found = [picture(folder, "road.jpg", (8, 8), "JPEG")]
    result = outcome(lambda: prepare_export(folder / "course.dae", found, tmp_path / "work"))
    assert isinstance(result, PreparedExport), result
    assert result.dae.read_bytes() == dae.replace(
        b"<init_from>road.jpg</init_from></image>", b"<init_from>road.png</init_from></image>"
    )


def test_a_mode_png_cannot_hold_is_converted_first(tmp_path: Path) -> None:
    folder = tmp_path / "exports"
    found = export(tmp_path, {})
    Image.new("CMYK", (8, 4), (0, 255, 255, 0)).save(folder / "road.jpg", "JPEG")
    found = [folder / "road.jpg"]
    prepared = prepare_export(folder / "course.dae", found, tmp_path / "work")
    with Image.open(prepared.pictures["road.jpg"].copy) as image:
        assert (image.format, image.mode, image.size) == ("PNG", "RGB", (8, 4))


def test_a_picture_png_cannot_hold_is_passed_on_with_a_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "exports"
    found = export(tmp_path, {"road.tif": ((8, 4), "TIFF")})

    def refused(image: Image.Image, target: Path, kind: str) -> None:
        target.write_bytes(b"half a PNG")  # a save that fails part way
        raise ValueError(f"cannot write mode {image.mode} as {kind}")  # as Pillow says it

    monkeypatch.setattr(Image.Image, "save", refused)
    result = outcome(lambda: prepare_export(folder / "course.dae", found, tmp_path / "work"))
    assert isinstance(result, PreparedExport), result
    assert result.pictures["road.tif"] == course_pictures.PreparedPicture(
        tmp_path / "work" / "road.tif", (8, 4)
    )
    assert sorted(p.name for p in (tmp_path / "work").iterdir()) == ["course.dae", "road.tif"]
    assert result.notes == (
        PictureNote(
            "road.tif",
            "not_converted",
            "road.tif could not be converted to PNG; it is passed on as it is, and the model "
            "may show a checkerboard in its place. Save it as a PNG.",
        ),
    )


def test_a_picture_too_large_to_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    found = export(tmp_path, {"road.jpg": ((64, 64), "JPEG")})
    monkeypatch.setattr(course_pictures.Image, "MAX_IMAGE_PIXELS", 100)  # 64x64 is over 2x
    prepared = prepare_export(tmp_path / "exports" / "course.dae", found, tmp_path / "work")
    assert prepared.pictures["road.jpg"] == course_pictures.PreparedPicture(
        tmp_path / "work" / "road.jpg", None
    )
    assert [(n.done, n.text) for n in prepared.notes] == [
        (
            "too_large",
            "road.jpg is too large to read; it is passed on as it is, and the model may show a "
            "checkerboard in its place. Make it smaller in an image editor.",
        )
    ]
