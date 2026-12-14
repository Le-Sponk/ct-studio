"""Texture formats and mipmap counts for a model BRRES (P7-T01c).

Route, measured 2026-12-14 (wimgt/wszst 2.42a, rszst 5.11.5; docs/reference/TOOLS.md):
wimgt encodes each texture's source picture in the chosen format with exactly the chosen
number of mipmaps (``wiimm_convert.img_encode``) into a file named after the texture (wimgt
writes that name into the TEX0 and ABMatt finds textures by it), then wszst swaps the TEX0
files into the archive (``wiimm_brres.replace_textures``). The model and the other textures
are copied unchanged, so material edits stay and rszst still reads and captures the
archive. Neither rszst nor ABMatt runs, so no ABMatt conversion is ever handed to rszst
(S3b), and the pictures are encoded once from the source, never from an already compressed
texture. The ABMatt backend (P7-T01d) uses the same route; an ABMatt conversion keeps its
MDL0 byte for byte (measured 2026-12-14).
wimgt reads only PNG: for a JPEG, TGA or BMP picture it exits 0 and writes nothing
(measured), so each picture must be a PNG of the texture's size.

Captured edits win (P7-T05): the course-model node must leave out the textures of materials
with captured presets before calling this; every texture given here is re-encoded.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping, Sequence
from pathlib import Path

from ctstudio.core.bridge.job import plain_name
from ctstudio.core.errors import CTStudioError
from ctstudio.core.formats.brres import BrresTexture, ModelInfo, read_model
from ctstudio.core.pipelines.brres_backend import (
    SET_UP_WIIMM,
    TEXTURE_TOOLS,
    BackendId,
    BackendUnsupported,
    TextureSpec,
)
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import stage
from ctstudio.core.tools.wiimm_brres import replace_textures
from ctstudio.core.tools.wiimm_convert import img_encode

_PNG = b"\x89PNG\r\n\x1a\n"
_IHDR = struct.Struct(">I4sII")  # chunk length 13, "IHDR", width, height
BLENDER_HINT = "Export the model from Blender again."
PNG_HINT = "Save the picture as PNG (Wiimm's tool reads only PNG), then try again."
RENAME_HINT = (
    "Rename the texture or its picture in Blender (letters, digits, dashes and underscores "
    "are safe), then export the model again."
)


class TextureSpecError(CTStudioError):
    """A texture setting the model cannot take; nothing was changed."""


def png_size(path: Path) -> tuple[int, int] | None:
    """Width and height from a PNG file's IHDR chunk; None if it is not a PNG file."""
    with path.open("rb") as file:
        head = file.read(len(_PNG) + _IHDR.size)
    if len(head) < len(_PNG) + _IHDR.size or not head.startswith(_PNG):
        return None
    length, kind, width, height = _IHDR.unpack_from(head, len(_PNG))
    return (width, height) if (length, kind) == (13, b"IHDR") else None


def _check_picture(spec: TextureSpec, texture: BrresTexture) -> None:
    named = f"The picture for texture {spec.name!r}"
    if not spec.image.is_file():
        raise TextureSpecError(f"{named} is missing: {spec.image}.", hint=BLENDER_HINT)
    if (size := png_size(spec.image)) is None:
        raise TextureSpecError(f"{named} is not a PNG file: {spec.image}.", hint=PNG_HINT)
    if size != (texture.width, texture.height):
        raise TextureSpecError(
            f"{named} is {size[0]}x{size[1]} pixels, but the texture is "
            f"{texture.width}x{texture.height}: {spec.image}.",
            hint=BLENDER_HINT,
        )


def max_mipmaps(texture: BrresTexture) -> int:
    """wimgt stops at 1 px on the shorter side, whatever count is asked (measured)."""
    return min(texture.width, texture.height).bit_length() - 1


def _check(brres: Path, info: ModelInfo, specs: Sequence[TextureSpec]) -> None:
    textures = {texture.name: texture for texture in info.textures}
    seen: set[str] = set()
    for spec in specs:
        if spec.name in seen:
            raise ValueError(f"texture specs name {spec.name!r} more than once")
        seen.add(spec.name)
        if not plain_name(spec.name):  # its TEX0 is written under this name (_encode)
            raise TextureSpecError(
                f"Texture {spec.name!r} has a name CT Studio cannot use as a file name on "
                "Windows and Linux.",
                hint=RENAME_HINT,
            )
        if (texture := textures.get(spec.name)) is None:
            raise TextureSpecError(
                f"{brres.name} has no texture named {spec.name!r}.",
                hint="Export the model from Blender again, or remove the settings for that "
                "texture.",
            )
        _check_picture(spec, texture)
        if spec.mipmaps > (most := max_mipmaps(texture)):
            raise TextureSpecError(
                f"Texture {spec.name!r} is {texture.width}x{texture.height} pixels, so it can "
                f"have at most {most} mipmaps, not {spec.mipmaps}.",
                hint="Choose fewer mipmaps for it.",
            )


def set_formats(
    backend: BackendId,
    brres: Path,
    specs: Sequence[TextureSpec],
    tools: Mapping[str, ToolLocation],
    cancel: CancelToken,
) -> None:
    """Re-encode each texture of ``specs`` from its picture and swap it into ``brres``.

    Everything is checked before any tool runs: the Wiimm tools (else ``BackendUnsupported``
    naming ``backend``), each texture name (in the model, and a plain file name on Windows
    and Linux, ``bridge.job.plain_name``), its picture (a PNG file of the texture's size)
    and its mipmap count. The format was checked when the spec was made. No specs need no
    tool.
    """
    if not specs:
        return
    if not TEXTURE_TOOLS <= tools.keys():
        raise BackendUnsupported(backend, "set_texture_formats", hint=SET_UP_WIIMM)
    _check(brres, read_model(brres), specs)
    with stage("wimgt") as work:
        tex0s = {
            spec.name: _encode(spec, work / str(index), tools, cancel)
            for index, spec in enumerate(specs)
        }
        replace_textures(brres, tex0s, executable=tools["wszst"].path, cancel=cancel)


def _encode(
    spec: TextureSpec, folder: Path, tools: Mapping[str, ToolLocation], cancel: CancelToken
) -> Path:
    """Encode into a file named after the texture: wimgt writes the file name into the TEX0,
    wszst keeps it, and ABMatt finds a texture by it, removing one it cannot find with its
    material's layer (measured 2026-12-14 with files named ``0.tex0``)."""
    folder.mkdir()
    return img_encode(
        spec.image,
        folder / spec.name,
        spec.format,
        mipmaps=spec.mipmaps,
        executable=tools["wimgt"].path,
        cancel=cancel,
    ).path
