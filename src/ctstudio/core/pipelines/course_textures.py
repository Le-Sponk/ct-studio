"""Which course textures the build re-encodes, and why the others are left (P7-T05a2).

After the import (P7-T05a3), each picture of the prepared export (``course_pictures``) is
joined with its analysis and the texture override saved under the export's picture name
(``textures.rows.texture_row``: the override's format and mipmaps, else the
recommendation's). A texture whose chosen format or mipmap count differs from what the import
made gets a ``TextureSpec`` for ``texture_formats.set_formats``; the TEX0 is named after the
copy's file name without its last extension, as both importers name it. The rest are left as
imported, with a note in plain words when the user should know:

- a captured material uses it (its BrawlCrate edits win, P7-T05 "Captured edits win");
- the import put rszst's 32x32 checkerboard in its place (``course_pictures``: measured);
- the picture is not the size the model holds, or its name is no plain file name (the TEX0
  is written under it), or the chosen format is a palette one CT Studio cannot encode;
- its analysis failed though the picture was read.

Pictures ``course_pictures`` could not read, or left as they were (not PNG), already have a
note from that step and are not listed again; their textures keep what the import made. So
of two pictures sharing a texture name (``a.png`` and ``a.jpg`` left as it was) only the PNG
is planned: ``course_pictures`` gives at most one PNG copy per name in any letter case.

A chosen mipmap count over what the texture's size allows (``max_mipmaps``) is lowered to it,
with a note. Pure: no disk, no tools.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Literal, cast

from ctstudio.core.bridge.job import plain_name
from ctstudio.core.formats.brres import BrresTexture, ModelInfo
from ctstudio.core.pipelines.brres_backend import TextureSpec
from ctstudio.core.pipelines.course_pictures import PreparedPicture
from ctstudio.core.pipelines.texture_formats import max_mipmaps
from ctstudio.core.textures.analyze import TextureAnalysis, TextureReadError
from ctstudio.core.textures.rows import TILING, Overrides, TextureRow, texture_row
from ctstudio.core.tools.wiimm_convert import ImageFormat

STAND_IN = (32, 32, "CMPR", 0)  # what rszst puts in place of a picture it cannot read
type Kept = Literal[
    "captured", "stand_in", "size", "name", "palette", "unanalysed", "fewer_mipmaps"
]


@dataclass(frozen=True)
class TextureNote:
    picture: str  # the export's picture file name
    kept: Kept
    text: str  # plain words for the build log and the card


@dataclass(frozen=True)
class TexturePlan:
    specs: tuple[TextureSpec, ...]
    notes: tuple[TextureNote, ...]


def texture_plan(
    pictures: Mapping[str, PreparedPicture],
    outcomes: Mapping[str, TextureAnalysis | TextureReadError],
    overrides: Overrides,
    model: ModelInfo,
    *,
    captured: Collection[str] = (),
    tiling: Mapping[str, bool] | None = None,
) -> TexturePlan:
    """``pictures`` and ``outcomes`` by the export's picture file name; ``outcomes`` are the
    analyses of the export's own pictures, as the Textures window shows them (a picture
    without one is not planned). ``captured``: the export's picture file names a captured
    material uses (``dae_map.material_textures``), in any letter case; ``tiling`` by texture
    name (``rules.texture_tiling``)."""
    textures = {texture.name: texture for texture in model.textures}
    held = {name.casefold() for name in captured}
    specs: list[TextureSpec] = []
    notes: list[TextureNote] = []
    for name, prepared in pictures.items():
        texture = textures.get(prepared.copy.stem)
        outcome = outcomes.get(name)
        if texture is None or outcome is None:
            continue
        if name.casefold() in held:
            notes.append(_note(name, "captured", texture))
            continue
        spec, note = _planned(name, prepared, outcome, overrides, texture, tiling)
        specs.extend([spec] if spec else [])
        notes.extend([note] if note else [])
    return TexturePlan(tuple(specs), tuple(notes))


def _png(prepared: PreparedPicture) -> bool:
    return prepared.copy.suffix.casefold() == ".png"


def _planned(
    name: str,
    prepared: PreparedPicture,
    outcome: TextureAnalysis | TextureReadError,
    overrides: Overrides,
    texture: BrresTexture,
    tiling: Mapping[str, bool] | None,
) -> tuple[TextureSpec | None, TextureNote | None]:
    if prepared.size is None or not _png(prepared):  # course_pictures said why
        return None, None
    if _stand_in(texture, prepared):
        return None, _note(name, "stand_in", texture)
    if isinstance(outcome, TextureReadError):
        return None, _note(name, "unanalysed", texture)
    tiles = (tiling or {}).get(texture.name, TILING)
    row = texture_row(prepared.copy, outcome, overrides.get(name), tiles)
    return _spec(name, row, prepared, texture)


def _spec(
    name: str, row: TextureRow, prepared: PreparedPicture, texture: BrresTexture
) -> tuple[TextureSpec | None, TextureNote | None]:
    if prepared.size != (texture.width, texture.height):
        return None, _note(name, "size", texture, prepared.size)
    if not plain_name(texture.name):
        return None, _note(name, "name", texture)
    if row.format is None or row.mipmaps is None:  # nothing chosen: no recommendation
        return None, None
    if not row.supported:
        return None, _note(name, "palette", texture, chosen=row.format)
    mipmaps = min(row.mipmaps, max_mipmaps(texture))
    chosen = row.override is not None and row.override.mipmaps is not None
    word = "chosen" if chosen else "recommended"
    note = _note(name, "fewer_mipmaps", texture, chosen=word) if mipmaps < row.mipmaps else None
    if (row.format, mipmaps) == (texture.format, texture.mipmaps):
        return None, note
    image_format = cast("ImageFormat", row.format)  # supported: one of BLOCKS
    return TextureSpec(texture.name, image_format, mipmaps, prepared.copy), note


def _stand_in(texture: BrresTexture, prepared: PreparedPicture) -> bool:
    looks = (texture.width, texture.height, texture.format, texture.mipmaps) == STAND_IN
    return looks and prepared.size != (texture.width, texture.height)


def _note(
    name: str,
    kept: Kept,
    texture: BrresTexture,
    size: tuple[int, int] | None = None,
    *,
    chosen: str = "",
) -> TextureNote:
    held = f"{texture.width}x{texture.height}"
    left = "its texture keeps the format the import gave it"
    texts: dict[Kept, str] = {
        "captured": f"{name}: kept as your BrawlCrate edits left it.",
        "stand_in": f"{name} did not reach the model: the import put a checkerboard in its "
        "place. Save it as a PNG of at most 1024 px a side.",
        "size": f"{name} is {size[0]}x{size[1]} px, but the model holds it at {held}; {left}."
        if size
        else "",
        "name": f"{name}: the texture name {texture.name!r} cannot be used as a file name; "
        f"{left}. Rename the picture in Blender (letters, digits, - and _).",
        "palette": f"{name}: CT Studio cannot make {chosen} textures; {left}.",
        "unanalysed": f"{name} could not be looked at; {left}.",
        "fewer_mipmaps": f"{name} is {held} px, so it gets {max_mipmaps(texture)} mipmaps, "
        f"fewer than {chosen}.",
    }
    return TextureNote(name, kept, texts[kept])
