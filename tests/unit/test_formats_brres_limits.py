"""The BRRES reader on hostile and oddly bounded archives (P7-T01a review R1 and O9).

Every part is read once: two entries that point at the same model, material, polygon or
texture are refused, so a small file cannot make the reader go over the same group again and
again (2,000 model entries naming one MDL0 whose 2,000 material entries name one material
took 19.8 s before). Lists must fit their section, names are at most 1024 bytes but may be
shared (BrawlCrate shares them), and nothing past the archive's declared size is read.
"""

from __future__ import annotations

import struct

import pytest
from brres_build import MODELS, TEXTURES, Mat, Mdl, Tex, build, point

from ctstudio.core.formats.brres import (
    MAX_NAME,
    OUTSIDE,
    SHARED,
    BrresReadError,
    BrresTexture,
    ModelInfo,
    read_brres,
)

SOURCE = "course_model.brres"


def outcome(data: bytes | bytearray) -> ModelInfo | Exception:
    try:
        return read_brres(bytes(data), SOURCE)
    except Exception as exc:
        return exc


def refusal(data: bytes | bytearray) -> str:
    result = outcome(data)
    assert isinstance(result, BrresReadError), result
    return result.user_message


def test_the_messages_name_the_damage_in_brackets() -> None:
    assert SHARED == "it is damaged (two entries in it point to the same part)"
    assert MAX_NAME == 1024


def test_many_model_entries_naming_one_model_are_refused_at_the_second() -> None:
    """The 19.8 s file from the review, rebuilt: it is refused, not read 2,000 x 2,000 times."""
    materials = tuple(Mat(f"m{index}") for index in range(2000))
    models = [Mdl("course", materials), *(Mdl(f"x{index}") for index in range(1, 2000))]
    data, at = build(models)
    crafted = bytearray(data)
    for material in materials[1:]:
        point(crafted, at, "mats:course", material.name, at["mat:m0"])
    for model in models[1:]:
        point(crafted, at, MODELS, model.name, at["mdl:course"])
    assert refusal(crafted) == f"CT Studio could not read {SOURCE}: {SHARED}."


@pytest.mark.parametrize(
    ("key", "name", "target"),
    [
        (MODELS, "sky", "mdl:vrcorn"),  # models without parts: only the claim refuses
        ("mats:course", "water", "mat:road"),
        ("polys:course", "course_water", "poly:course_road"),
        (TEXTURES, "water", "tex:road"),
    ],
)
def test_two_entries_naming_one_part_are_refused(key: str, name: str, target: str) -> None:
    course = Mdl("course", (Mat("road"), Mat("water")), ("course_road", "course_water"))
    data, at = build([course, Mdl("vrcorn"), Mdl("sky")], [Tex("road"), Tex("water")])
    assert isinstance(outcome(data), ModelInfo)
    shared = bytearray(data)
    point(shared, at, key, name, at[target])
    assert refusal(shared).endswith(f": {SHARED}.")


def test_a_list_longer_than_its_section_is_refused() -> None:
    data, at = build(textures=[Tex("road"), Tex("water")])
    group = at[TEXTURES]
    assert struct.unpack_from(">II", data, group) == (8 + 16 * 3, 2)  # fits exactly
    longer = bytearray(data)
    struct.pack_into(">I", longer, group + 4, 3)
    assert refusal(longer).endswith(": it is damaged (a list in it is longer than its section).")


def test_entries_may_share_one_name() -> None:
    data, at = build(textures=[Tex("road"), Tex("lava", format=1)])
    shared = bytearray(data)
    road_name = at[f"{TEXTURES}#road"] + 8
    name_offset = struct.unpack_from(">i", data, road_name)[0]
    struct.pack_into(">i", shared, at[f"{TEXTURES}#lava"] + 8, name_offset)
    assert outcome(shared) == ModelInfo(
        (), (BrresTexture("road", 64, 64, "CMPR", 0), BrresTexture("road", 64, 64, "I8", 0))
    )


def test_names_are_at_most_1024_bytes() -> None:
    longest = "t" * MAX_NAME
    data, _ = build(textures=[Tex(longest)])
    assert outcome(data) == ModelInfo((), (BrresTexture(longest, 64, 64, "CMPR", 0),))
    too_long, _ = build(textures=[Tex(longest + "t")])
    assert refusal(too_long).endswith(": it is damaged (a name in it is longer than 1024 bytes).")


def _course() -> tuple[bytes, dict[str, int]]:
    return build([Mdl("course", (Mat("road"),), ("course_road",))], [Tex("road")])


def test_bytes_after_the_declared_size_are_ignored() -> None:
    data, _ = _course()
    assert outcome(data + b"\xff" * 64) == outcome(data)


def test_nothing_past_the_declared_size_is_read() -> None:
    data, _ = _course()
    assert data.rstrip(b"\0").endswith(b"course_road")  # the last bytes are a name
    cut = bytearray(data)
    struct.pack_into(">I", cut, 8, len(data) - 8)
    assert refusal(cut).endswith(f": {OUTSIDE}.")
