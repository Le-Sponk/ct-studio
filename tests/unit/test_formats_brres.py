"""The BRRES reader every backend's ``inspect`` uses (P7-T01a), on synthetic archives.

The layout comes from rszst 5.11.5 and ABMatt 1.3.2 output; the real files are read in
tests/integration/test_brres_reader_real.py.
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest
from brres_build import INFO, MODELS, TEXTURES, Mat, Mdl, Tex, build

from ctstudio.core.errors import CTStudioError
from ctstudio.core.formats.brres import (
    DAMAGED_HINT,
    MODEL_FORMAT_HINT,
    OPEN_HINT,
    OUTSIDE,
    TEXTURE_FORMAT_HINT,
    TEXTURE_FORMATS,
    BrresMaterial,
    BrresModel,
    BrresReadError,
    BrresTexture,
    CullMode,
    ModelInfo,
    read_brres,
    read_model,
)
from ctstudio.core.tools.wiimm_convert import TEX0_FORMAT

SOURCE = "course_model.brres"
COURSE = Mdl(
    "course",
    (Mat("road", 0, 2), Mat("water", 0x80000000, 0), Mat("fence", 0x7FFFFFFF, 3)),
    ("course_road", "course_water", "course_fence", "course_rail"),
    facepoints=320,
    triangles=196,
)
TEXTURES_IN = (Tex("fence", 32, 64, 5, 3), Tex("road", 64, 64, 14, 1))


def outcome(data: bytes) -> ModelInfo | Exception:
    try:
        return read_brres(data, SOURCE)
    except Exception as exc:
        return exc


def refused(data: bytes | bytearray) -> BrresReadError:
    result = outcome(bytes(data))
    assert isinstance(result, BrresReadError), result
    return result


def refusal(data: bytes | bytearray, hint: str = DAMAGED_HINT) -> str:
    """The refusal's message, after checking its hint."""
    error = refused(data)
    assert error.hint == hint
    return error.user_message


def damaged(at: int, fmt: str, value: int) -> bytearray:
    data, _ = build([COURSE], TEXTURES_IN)
    damaged_data = bytearray(data)
    struct.pack_into(">" + fmt, damaged_data, at, value)
    return damaged_data


def overwritten(at: int, raw: bytes) -> bytearray:
    data = bytearray(build([COURSE], TEXTURES_IN)[0])
    data[at : at + len(raw)] = raw
    return data


def offsets() -> dict[str, int]:
    return build([COURSE], TEXTURES_IN)[1]


def test_reads_models_materials_polygons_and_textures() -> None:
    data, _ = build([COURSE, Mdl("vrcorn", (Mat("sky", 0, 1),), ("sky",), 4, 2)], TEXTURES_IN)
    assert outcome(data) == ModelInfo(
        models=(
            BrresModel(
                "course",
                (
                    BrresMaterial("road", translucent=False, cull="inside"),
                    BrresMaterial("water", translucent=True, cull="none"),
                    BrresMaterial("fence", translucent=False, cull="all"),
                ),
                polygons=4,
                facepoints=320,
                triangles=196,
            ),
            BrresModel("vrcorn", (BrresMaterial("sky", False, "outside"),), 1, 4, 2),
        ),
        textures=(
            BrresTexture("fence", width=32, height=64, format="RGB5A3", mipmaps=2),
            BrresTexture("road", width=64, height=64, format="CMPR", mipmaps=0),
        ),
    )


@pytest.mark.parametrize(("cull", "word"), [("none", 0), ("outside", 1), ("inside", 2), ("all", 3)])
def test_each_cull_word_is_named_as_abmatt_names_it(cull: CullMode, word: int) -> None:
    data, _ = build([Mdl("course", (Mat("road", 0, word),))])
    result = outcome(data)
    assert isinstance(result, ModelInfo), result
    assert result.models[0].materials == (BrresMaterial("road", False, cull),)


@pytest.mark.parametrize("code", sorted(TEXTURE_FORMATS))
def test_each_gx_format_code_is_named(code: int) -> None:
    data, _ = build(textures=[Tex("t", format=code, images=4)])
    result = outcome(data)
    assert isinstance(result, ModelInfo), result
    assert result.textures == (BrresTexture("t", 64, 64, TEXTURE_FORMATS[code], 3),)


def test_format_names_agree_with_the_wimgt_encoder() -> None:
    assert {name: code for code, name in TEXTURE_FORMATS.items() if name in TEX0_FORMAT} == (
        TEX0_FORMAT
    )
    assert sorted(set(TEXTURE_FORMATS.values()) - set(TEX0_FORMAT)) == ["C14X2", "C4", "C8"]


def test_animation_folders_and_missing_sections_are_left_out() -> None:
    data, _ = build([Mdl("course")], other=["AnmTexSrt(NW4R)"])
    assert outcome(data) == ModelInfo((BrresModel("course", (), 0, 0, 0),), ())
    empty, _ = build(other=["AnmTexPat(NW4R)"])
    assert outcome(empty) == ModelInfo((), ())


def test_a_file_on_disk_is_read_and_a_missing_one_refused(tmp_path: Path) -> None:
    data, _ = build([COURSE], TEXTURES_IN)
    (tmp_path / SOURCE).write_bytes(data)
    assert read_model(tmp_path / SOURCE) == outcome(data)
    try:
        read_model(tmp_path / "gone.brres")
        error: Exception | None = None
    except Exception as exc:
        error = exc
    assert isinstance(error, BrresReadError), error
    assert error.user_message.startswith("CT Studio could not read gone.brres: it could not be")
    assert error.user_message.endswith(" opened (No such file or directory).")
    assert (
        error.hint
        == OPEN_HINT
        == (
            "Check that the file is still there and that no other program is using it, then try "
            "again."
        )
    )


def test_the_refusal_says_what_to_do_and_keeps_the_file_name() -> None:
    error = BrresReadError("course_model.brres", "it is not a BRRES file")
    assert isinstance(error, CTStudioError)
    assert error.source == "course_model.brres"
    assert (
        error.user_message == "CT Studio could not read course_model.brres: it is not a BRRES file."
    )
    assert error.hint == DAMAGED_HINT
    assert DAMAGED_HINT == (
        "Make the model again, or open it in BrawlCrate or RiiStudio to see whether it is damaged."
    )
    assert BrresReadError(SOURCE, "it is new", hint="Do this.").hint == "Do this."
    assert OUTSIDE == "it is damaged (a section points outside the file)"
    assert MODEL_FORMAT_HINT == (
        "Open it in BrawlCrate and save it as a Mario Kart Wii model (MDL0 version 11), then "
        "try again."
    )
    assert TEXTURE_FORMAT_HINT == (
        "Open it in BrawlCrate and save its textures as Mario Kart Wii textures (TEX0 version "
        "1 or 3), then try again."
    )


def _header_cases() -> list[tuple[bytes | bytearray, str, str]]:
    data, at = build([COURSE], TEXTURES_IN)
    short = bytearray(data[:-4])
    little = bytearray(data)
    struct.pack_into(">H", little, 4, 0xFFFE)
    bom = bytearray(data)
    struct.pack_into(">H", bom, 4, 0x1234)
    root = bytearray(data)
    root[at["root"] : at["root"] + 4] = b"ROOT"
    return [
        (b"MDL0" + data[4:], "it is not a BRRES file", DAMAGED_HINT),
        (little, "it is stored little-endian, which CT Studio cannot read", MODEL_FORMAT_HINT),
        (bom, "its byte-order mark is damaged", DAMAGED_HINT),
        (short, f"it is cut short ({len(data) - 4} of {len(data)} bytes)", DAMAGED_HINT),
        (root, "its root section is missing", DAMAGED_HINT),
        (b"bres", OUTSIDE, DAMAGED_HINT),
    ]


@pytest.mark.parametrize(("data", "reason", "hint"), _header_cases())
def test_a_damaged_header_is_refused(data: bytes | bytearray, reason: str, hint: str) -> None:
    assert refusal(data, hint) == f"CT Studio could not read {SOURCE}: {reason}."


def test_a_model_that_is_not_an_mdl0_version_11_is_refused() -> None:
    at = offsets()["mdl:course"]
    assert refusal(overwritten(at, b"MDLX")).endswith(": model 'course' is not an MDL0 model.")
    for version in (10, 12):
        assert refusal(damaged(at + 8, "I", version), MODEL_FORMAT_HINT).endswith(
            f": model 'course' is MDL0 version {version}; only version 11 (Mario Kart Wii) "
            "can be read."
        )


def test_parts_that_do_not_belong_to_their_model_are_refused() -> None:
    at = offsets()
    assert refusal(damaged(at["mat:water"] + 4, "i", 4)).endswith(
        ": material 'water' does not belong to model 'course'."
    )
    assert refusal(damaged(at["poly:course_fence"] + 4, "i", -4)).endswith(
        ": polygon 'course_fence' does not belong to model 'course'."
    )
    assert refusal(damaged(at["mdl:course"] + INFO + 4, "i", 0)).endswith(
        ": the header of model 'course' is damaged."
    )


def test_unknown_material_and_texture_values_are_refused() -> None:
    at = offsets()
    assert refusal(damaged(at["mat:fence"] + 0x18, "I", 4)).endswith(
        ": material 'fence' has an unknown cull mode (4)."
    )
    assert refusal(damaged(at["tex:road"] + 0x20, "I", 7)).endswith(
        ": texture 'road' has an unknown format (7)."
    )
    assert refusal(damaged(at["tex:road"] + 0x24, "I", 0)).endswith(
        ": texture 'road' holds no image."
    )


def test_a_texture_that_is_not_a_tex0_version_1_or_3_is_refused() -> None:
    at = offsets()["tex:fence"]
    assert refusal(overwritten(at, b"PLT0")).endswith(": texture 'fence' is not a TEX0 texture.")
    for version in (0, 2, 4):
        assert refusal(damaged(at + 8, "I", version), TEXTURE_FORMAT_HINT).endswith(
            f": texture 'fence' is TEX0 version {version}; only versions 1 and 3 can be read."
        )


def test_a_version_1_texture_reads_like_a_version_3_one() -> None:
    data, _ = build(textures=[Tex("road", 32, 16, 3, 2, version=1)])
    assert outcome(data) == ModelInfo((), (BrresTexture("road", 32, 16, "IA8", 1),))


def test_names_and_offsets_outside_the_file_are_refused() -> None:
    data, at = build([COURSE], TEXTURES_IN)
    root_group = at["root"] + 8
    first_entry = root_group + 8 + 16
    outside = damaged(first_entry + 12, "i", len(data))
    assert refusal(outside).endswith(f": {OUTSIDE}.")
    before = damaged(first_entry + 12, "i", -root_group - 4)
    assert refusal(before).endswith(f": {OUTSIDE}.")
    name_offset = struct.unpack_from(">i", data, first_entry + 8)[0]
    past_the_end = damaged(root_group + name_offset - 4, "I", 1024)
    assert refusal(past_the_end).endswith(f": {OUTSIDE}.")
    unreadable = bytearray(data)
    unreadable[root_group + name_offset] = 0xFF
    assert refusal(unreadable).endswith(": it is damaged (a name in it is not readable text).")


def test_folders_are_found_by_name_not_by_position() -> None:
    data, _ = build(textures=[Tex("road")], other=[MODELS + "x"])
    assert outcome(data) == ModelInfo((), (BrresTexture("road", 64, 64, "CMPR", 0),))
    assert TEXTURES == "Textures(NW4R)"


def test_an_archive_ending_right_after_its_last_name_is_read() -> None:
    data, _ = build([COURSE], TEXTURES_IN)
    trimmed = bytearray(data.rstrip(b"\0"))
    assert trimmed.endswith(b"course_rail")  # the last name, with no padding after it
    struct.pack_into(">I", trimmed, 8, len(trimmed))
    assert outcome(bytes(trimmed)) == outcome(data)


def test_a_negative_offset_never_wraps_round_to_the_end_of_the_file() -> None:
    data, at = build([COURSE], TEXTURES_IN)
    root_group = at["root"] + 8
    textures_folder = root_group + 8 + 16 * 2  # the root's second entry
    textures = root_group + struct.unpack_from(">i", data, textures_folder + 12)[0]
    road_slot = textures + 8 + 16 * 2 + 12  # the second texture's data offset
    wrapped = damaged(road_slot, "i", at["tex:road"] - len(data) - textures)
    assert refusal(wrapped).endswith(f": {OUTSIDE}.")


def test_a_group_larger_than_the_file_is_refused() -> None:
    data, at = build([COURSE], TEXTURES_IN)
    root_group = at["root"] + 8
    too_big = damaged(root_group, "I", len(data) - root_group + 1)
    assert refusal(too_big).endswith(f": {OUTSIDE}.")
    fits = damaged(root_group, "I", len(data) - root_group)
    assert outcome(bytes(fits)) == outcome(data)
