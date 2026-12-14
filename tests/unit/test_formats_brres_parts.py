"""Reading the parts of a BRRES a texture swap must keep (P7-T01c review): each root folder's
entries, a standalone TEX0 file, and the archive's bytes."""

from __future__ import annotations

import struct
from collections.abc import Callable
from pathlib import Path

import pytest
from brres_build import Mat, Mdl, Tex, build

from ctstudio.core.formats.brres import (
    DAMAGED_HINT,
    MODELS,
    OPEN_HINT,
    TEXTURE_FORMAT_HINT,
    TEXTURES,
    BrresReadError,
    BrresTexture,
    folder_entries,
    read_archive,
    read_tex0,
    texture_names,
)

SRT = "AnmTexSrt(NW4R)"
MODEL = Mdl("course", (Mat("road"),), ("p0",), 3, 1)


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def tex0(width: int, height: int, fmt: int, images: int, version: int = 3) -> bytes:
    data = bytearray(0x40)
    struct.pack_into(">4sII", data, 0, b"TEX0", 0x40, version)
    struct.pack_into(">HHII", data, 0x1C, width, height, fmt, images)
    return bytes(data)


def test_each_root_folder_lists_its_entries_animations_too() -> None:
    data, _ = build(
        [MODEL],
        [Tex("water"), Tex("road")],
        other=["AnmClr(NW4R)"],
        animations={SRT: ["water", "course"]},
    )
    assert folder_entries(data, "m.brres") == {
        MODELS: ("course",),
        TEXTURES: ("road", "water"),
        "AnmClr(NW4R)": (),
        SRT: ("course", "water"),
    }


def test_folder_entries_refuses_a_damaged_archive() -> None:
    data, at = build([MODEL], [Tex("road")], animations={SRT: ["course"]})
    damaged = bytearray(data)
    struct.pack_into(">I", damaged, at[SRT], 0xFFFF)  # the group claims to be far too big
    error = outcome(lambda: folder_entries(bytes(damaged), "m.brres"))
    assert isinstance(error, BrresReadError), error
    assert error.user_message == (
        "CT Studio could not read m.brres: it is damaged (a section points outside the file)."
    )
    assert error.hint == DAMAGED_HINT


def test_each_texture_is_listed_with_the_name_its_tex0_holds() -> None:
    """wszst names an entry after its file but keeps the TEX0's own name (P7-T01d)."""
    textures = [Tex("water", inner="0.tex0"), Tex("road"), Tex("grass", inner="")]
    data, _ = build([MODEL], textures)
    named = outcome(lambda: texture_names(data, "m.brres"))
    assert named == {"water": "0.tex0", "road": "road", "grass": ""}
    assert outcome(lambda: texture_names(build([MODEL])[0], "m.brres")) == {}


@pytest.mark.parametrize(
    ("data", "texture"),
    [
        (tex0(32, 64, 3, 1), BrresTexture("water", 32, 64, "IA8", 0)),
        (tex0(64, 16, 14, 5, version=1), BrresTexture("water", 64, 16, "CMPR", 4)),
    ],
)
def test_a_tex0_file_reads_as_the_texture_it_becomes(data: bytes, texture: BrresTexture) -> None:
    assert read_tex0(data, "water", "water.tex0") == texture


@pytest.mark.parametrize(
    ("data", "reason", "hint"),
    [
        (tex0(32, 64, 3, 1)[:0x26], "it is damaged (a section points outside the file)", None),
        (b"TPL0" + tex0(32, 64, 3, 1)[4:], "texture 'water' is not a TEX0 texture", None),
        (
            tex0(32, 64, 3, 1, version=2),
            "texture 'water' is TEX0 version 2; only versions 1 and 3 can be read",
            TEXTURE_FORMAT_HINT,
        ),
        (tex0(32, 64, 7, 1), "texture 'water' has an unknown format (7)", None),
    ],
    ids=["cut short", "not TEX0", "version", "format"],
)
def test_a_tex0_file_that_cannot_be_read_is_refused(
    data: bytes, reason: str, hint: str | None
) -> None:
    error = outcome(lambda: read_tex0(data, "water", "water.tex0"))
    assert isinstance(error, BrresReadError), error
    assert error.user_message == f"CT Studio could not read water.tex0: {reason}."
    assert error.hint == (hint or DAMAGED_HINT)


def test_the_archive_bytes_are_read_or_refused_plainly(tmp_path: Path) -> None:
    path = tmp_path / "course_model.brres"
    path.write_bytes(b"bres data")
    assert read_archive(path) == b"bres data"
    error = outcome(lambda: read_archive(tmp_path / "gone.brres"))
    assert isinstance(error, BrresReadError), error
    assert error.user_message.startswith("CT Studio could not read gone.brres: it could not be ")
    assert error.hint == OPEN_HINT
