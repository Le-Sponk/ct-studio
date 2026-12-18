"""P7-T04b: material texture layers in the BRRES reader, and the textures' tiling flag."""

from __future__ import annotations

import struct
from collections.abc import Callable
from pathlib import Path

import pytest
from brres_build import LAYER, Lay, Mat, Mdl, build

from ctstudio.core.formats.brres import (
    MAX_LAYERS,
    BrresLayer,
    BrresMaterial,
    BrresModel,
    BrresReadError,
    read_brres,
)
from ctstudio.core.materials.rules import texture_tiling
from ctstudio.core.textures.analyze import TextureAnalysis
from ctstudio.core.textures.rows import texture_rows

pytestmark = pytest.mark.timeout(60)


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # any other exception type must fail the assertion below
        return exc


def materials(*mats: Mat) -> tuple[BrresMaterial, ...]:
    data, _ = build([Mdl("course", mats)])
    read = outcome(lambda: read_brres(data, "course.brres"))
    assert not isinstance(read, Exception), read
    return read.models[0].materials


def test_layers_are_read() -> None:
    [road, plain] = materials(
        Mat(
            "road",
            layers=(
                Lay("road"),
                Lay("dirt", wrap_s=0, wrap_t=2, min_filter=1, mag_filter=0, lod_bias=0.5),
            ),
        ),
        Mat("plain"),
    )
    assert road.layers == (
        BrresLayer("road", "repeat", "repeat", "lin_mip_lin", "linear", -1.0),
        BrresLayer("dirt", "clamp", "mirror", "linear", "near", 0.5),
    )
    assert plain.layers == ()


@pytest.mark.parametrize(
    ("code", "name"),
    [
        (0, "near"),
        (1, "linear"),
        (2, "near_mip_near"),
        (3, "lin_mip_near"),
        (4, "near_mip_lin"),
        (5, "lin_mip_lin"),
    ],
)
def test_min_filters(code: int, name: str) -> None:
    [material] = materials(Mat("m", layers=(Lay("t", min_filter=code),)))
    assert material.layers[0].min_filter == name


def test_a_layer_without_a_texture_name() -> None:
    data, at = build([Mdl("course", (Mat("m", layers=(Lay(""),)),))])
    out = bytearray(data)
    struct.pack_into(">I", out, at["mat:m"] + 0x3C, 4)  # a word a name's length could be read from
    read = outcome(lambda: read_brres(bytes(out), "course.brres"))
    assert not isinstance(read, Exception), read
    assert read.models[0].materials[0].layers[0].texture == ""


def test_eight_layers_are_the_most() -> None:
    [material] = materials(Mat("m", layers=tuple(Lay(f"t{i}") for i in range(MAX_LAYERS))))
    assert [x.texture for x in material.layers] == [f"t{i}" for i in range(MAX_LAYERS)]


def refused(data: bytes) -> str:
    error = outcome(lambda: read_brres(data, "course.brres"))
    assert isinstance(error, BrresReadError), error
    return error.user_message


def damaged(field: int, value: int, *layers: Lay) -> bytes:
    data, at = build([Mdl("course", (Mat("m", layers=layers or (Lay("t"),)),))])
    out = bytearray(data)
    struct.pack_into(">I", out, at["mat:m"] + field, value)
    return bytes(out)


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        (0x2C, MAX_LAYERS + 1, "material 'm' has 9 texture layers; at most 8 can be used"),
        (0x2C, 2, "the texture layers of material 'm' lie outside it"),
        (0x30, 0, "the texture layers of material 'm' lie outside it"),
        (0x30, 0xFFFFFFFC, "the texture layers of material 'm' lie outside it"),
        (0x30, 4, "the texture layers of material 'm' lie outside it"),
        (0x30, 0x3C, "the texture layers of material 'm' lie outside it"),
        (0x30, 0x3F, "the texture layers of material 'm' lie outside it"),
        (0x40 + 0x28, 0x7FC00000, "material 'm' has a damaged texture LOD bias"),
        (0x40 + 0x28, 0x7F800000, "material 'm' has a damaged texture LOD bias"),
        (0x40 + 0x28, 0xFF800000, "material 'm' has a damaged texture LOD bias"),
        (0x40 + 0x18, 3, "material 'm' has an unknown texture wrap mode (3, 1)"),
        (0x40 + 0x1C, 3, "material 'm' has an unknown texture wrap mode (1, 3)"),
        (0x40 + 0x20, 6, "material 'm' has an unknown texture filter (6, 1)"),
        (0x40 + 0x24, 2, "material 'm' has an unknown texture filter (5, 2)"),
    ],
)
def test_damaged_layers_are_refused(field: int, value: int, reason: str) -> None:
    assert refused(damaged(field, value)) == f"CT Studio could not read course.brres: {reason}."


def test_layers_must_fit_the_material_exactly() -> None:
    data, at = build([Mdl("course", (Mat("m", layers=(Lay("a"), Lay("b"))),))])
    out = bytearray(data)
    struct.pack_into(">I", out, at["mat:m"], 0x40 + 2 * LAYER - 1)  # the material is one byte short
    assert "lie outside it" in refused(bytes(out))
    struct.pack_into(">I", out, at["mat:m"], 0x40 + 2 * LAYER)
    assert read_brres(bytes(out), "x").models[0].materials[0].layers[1].texture == "b"


def model(*layers: BrresLayer) -> BrresModel:
    return BrresModel("course", (BrresMaterial("m", False, "inside", layers),), 1, 3, 1)


def layer(texture: str, s: str = "repeat", t: str = "repeat") -> BrresLayer:
    return BrresLayer(texture, s, t, "lin_mip_lin", "linear", -1.0)  # type: ignore[arg-type]


def test_texture_tiling() -> None:
    models = (
        model(layer("road"), layer("fence", "clamp", "clamp"), layer("rail", "clamp", "mirror")),
        model(
            layer("sky", "clamp", "clamp"),
            layer("sky", "clamp", "clamp"),
            layer("both", "clamp", "clamp"),
        ),
        model(layer("both", "repeat", "clamp"), layer("wall", "mirror", "clamp")),
        model(layer("wall", "clamp", "clamp")),  # repeated earlier: a later clamp keeps it tiling
        model(layer("", "clamp", "clamp")),  # a layer without a texture is left out
    )
    assert texture_tiling(models) == {
        "road": True,
        "fence": False,
        "rail": True,
        "sky": False,
        "both": True,  # one material clamps it, another repeats it
        "wall": True,
    }
    assert texture_tiling(()) == {}


def test_clamped_textures_get_no_mipmaps() -> None:
    picture = TextureAnalysis(256, 256, "none", False, False)
    paths = [Path("road.png"), Path("fence.png"), Path("sky.tex.png")]
    rows = texture_rows(paths, [picture] * 3, {}, {"fence": False, "sky.tex": False, "road": True})
    assert [row.mipmaps for row in rows] == [4, 0, 0]
    assert [row.mipmaps for row in texture_rows(paths, [picture] * 3, {})] == [4, 4, 4]


def test_a_texture_swap_check_accepts_an_unchanged_model_with_layers(tmp_path: Path) -> None:
    from ctstudio.core.tools.wiimm_brres import _check_rebuild  # type: ignore[reportPrivateUsage]

    data, _ = build([Mdl("course", (Mat("m", layers=(Lay("t", lod_bias=0.5),)),))])
    assert outcome(lambda: _check_rebuild(tmp_path / "c.brres", data, data, [], ())) is None
