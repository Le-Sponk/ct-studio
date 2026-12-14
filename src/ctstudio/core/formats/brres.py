"""Read what a BRRES archive holds, without starting any tool (P7-T01a).

``read_model(path)`` / ``read_brres(data, source)`` return a ``ModelInfo``: each MDL0 model
with its materials (translucency, cull mode) and polygon totals, and each TEX0 texture with
its size, format and mipmap count. Every BRRES backend's ``inspect`` returns this: rszst
cannot read a model ABMatt converted (S3b) and ABMatt's ``info`` shows no texture formats,
so neither tool can describe every model the pipeline makes, and a user's BrawlCrate save
must be readable too.

Layout (big-endian), measured 2026-12-13 on rszst 5.11.5 and ABMatt 1.3.2 output for the
fixture model (tests/integration/test_brres_reader_real.py checks it against both tools):

* Header ``bres``, byte-order mark FE FF, file size at 8, root offset (u16) at 12. The
  ``root`` section holds an index group of folders; ``3DModels(NW4R)`` and
  ``Textures(NW4R)`` are read, other folders (animations) are left out.
* Index group: total size, entry count, then count + 1 entries of 16 bytes (the first is
  the group's own root). An entry's name and data offsets (at 8 and 12) are relative to the
  group; a name is preceded by its length.
* MDL0 version 11: 14 section offsets from 0x10 (materials 8, polygons 10; 0 when absent),
  the name offset, then the info header at 0x4C whose words 4 and 5 are the facepoint and
  triangle totals. Info header, materials and polygons point back to their MDL0 (offset at
  4), which shows the right section was read. A material's word 0x10 has the translucency
  bit 31; word 0x18 is the cull mode 0-3 (ABMatt's none/outside/inside/all; rszst's JSON
  calls them None/Front/Back/All).
* TEX0 version 3 (rszst, ABMatt) or 1 (retail Mario Kart Wii; the same header up to 0x2C
  per the Tockdom and wexos format notes, not measured here):
  width and height (u16) at 0x1C/0x1E, GX format at 0x20, images (the full-size one plus
  mipmaps) at 0x24.

``folder_entries`` lists every root folder's entry names (animation folders such as
``AnmTexSrt(NW4R)`` too, which the model view leaves out), ``read_tex0`` reads a standalone
TEX0 file as wimgt writes one (the same header at offset 0) and ``texture_names`` the name
each TEX0 holds itself (offset at 0x14, P7-T01d), so a texture swap (P7-T01c) can check
that the rebuilt archive holds what it should.

Hostile input (review R1): every model, material, polygon and texture is read once (a second
entry pointing at one is refused), so no group is walked twice and reading stays linear in
the file size; a group's entries must fit the size it declares; names are at most
``MAX_NAME`` bytes but may be shared, as BrawlCrate shares them; nothing past the archive's
declared size is read.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NoReturn

from ctstudio.core.errors import CTStudioError

CullMode = Literal["none", "outside", "inside", "all"]
TextureFormat = Literal[
    "I4", "I8", "IA4", "IA8", "RGB565", "RGB5A3", "RGBA32", "C4", "C8", "C14X2", "CMPR"
]
CULL_MODES: tuple[CullMode, ...] = ("none", "outside", "inside", "all")
TEXTURE_FORMATS: dict[int, TextureFormat] = {
    0: "I4",
    1: "I8",
    2: "IA4",
    3: "IA8",
    4: "RGB565",
    5: "RGB5A3",
    6: "RGBA32",
    8: "C4",
    9: "C8",
    10: "C14X2",
    14: "CMPR",
}
MODELS = "3DModels(NW4R)"
TEXTURES = "Textures(NW4R)"
_MDL0_VERSION = 11
_TEX0_VERSIONS = (1, 3)
MAX_NAME = 1024
_SECTIONS = 0x10
_MATERIALS = _SECTIONS + 4 * 8
_POLYGONS = _SECTIONS + 4 * 10
_INFO = 0x4C
_TRANSLUCENT = 0x80000000
_TEX0_NAME = 0x14


OUTSIDE = "it is damaged (a section points outside the file)"
SHARED = "it is damaged (two entries in it point to the same part)"
DAMAGED_HINT = (
    "Make the model again, or open it in BrawlCrate or RiiStudio to see whether it is damaged."
)
MODEL_FORMAT_HINT = (
    "Open it in BrawlCrate and save it as a Mario Kart Wii model (MDL0 version 11), then try again."
)
TEXTURE_FORMAT_HINT = (
    "Open it in BrawlCrate and save its textures as Mario Kart Wii textures (TEX0 version 1 "
    "or 3), then try again."
)
OPEN_HINT = (
    "Check that the file is still there and that no other program is using it, then try again."
)


class BrresReadError(CTStudioError):
    """A BRRES archive CT Studio cannot read; nothing was changed."""

    def __init__(self, source: str, reason: str, *, hint: str = DAMAGED_HINT) -> None:
        self.source = source
        super().__init__(f"CT Studio could not read {source}: {reason}.", hint=hint)


@dataclass(frozen=True)
class BrresMaterial:
    name: str
    translucent: bool
    cull: CullMode


@dataclass(frozen=True)
class BrresModel:
    name: str
    materials: tuple[BrresMaterial, ...]
    polygons: int
    facepoints: int
    triangles: int


@dataclass(frozen=True)
class BrresTexture:
    name: str
    width: int
    height: int
    format: TextureFormat
    mipmaps: int  # images below the full-size one


@dataclass(frozen=True)
class ModelInfo:
    models: tuple[BrresModel, ...]
    textures: tuple[BrresTexture, ...]


class _Reader:
    def __init__(self, data: bytes, source: str) -> None:
        self.data = data
        self.source = source
        self.seen: set[int] = set()

    def fail(self, reason: str, hint: str = DAMAGED_HINT) -> NoReturn:
        raise BrresReadError(self.source, reason, hint=hint)

    def inside(self, offset: int, size: int) -> int:
        """``offset``, after checking that ``size`` bytes from it lie in the file."""
        if offset < 0 or offset + size > len(self.data):
            self.fail(OUTSIDE)
        return offset

    def claim(self, offset: int) -> None:
        """Mark the part at ``offset`` read; a second entry pointing at it is refused."""
        if offset in self.seen:
            self.fail(SHARED)
        self.seen.add(offset)

    def _unpack(self, fmt: str, offset: int) -> int:
        self.inside(offset, struct.calcsize(fmt))
        value: int = struct.unpack_from(">" + fmt, self.data, offset)[0]
        return value

    def u16(self, offset: int) -> int:
        return self._unpack("H", offset)

    def u32(self, offset: int) -> int:
        return self._unpack("I", offset)

    def i32(self, offset: int) -> int:
        return self._unpack("i", offset)

    def has(self, offset: int, magic: bytes) -> bool:
        return self.data[self.inside(offset, len(magic)) : offset + len(magic)] == magic

    def name(self, offset: int) -> str:
        length = self.u32(offset - 4)
        if length > MAX_NAME:
            self.fail(f"it is damaged (a name in it is longer than {MAX_NAME} bytes)")
        try:
            return self.data[self.inside(offset, length) : offset + length].decode("utf-8")
        except UnicodeDecodeError:
            self.fail("it is damaged (a name in it is not readable text)")

    def group(self, start: int) -> list[tuple[str, int]]:
        """(name, absolute data offset) of each entry of the index group at ``start``."""
        size, count = self.u32(start), self.u32(start + 4)
        self.inside(start, size)
        if 8 + 16 * (count + 1) > size:
            self.fail("it is damaged (a list in it is longer than its section)")
        entries: list[tuple[str, int]] = []
        for index in range(1, count + 1):
            entry = start + 8 + 16 * index
            entries.append((self.name(start + self.i32(entry + 8)), start + self.i32(entry + 12)))
        return entries

    def owned(self, start: int, owner: int) -> bool:
        return start + self.i32(start + 4) == owner


def _header(r: _Reader) -> dict[str, int]:
    if not r.data.startswith(b"bres"):
        r.fail("it is not a BRRES file")
    mark = r.u16(4)
    if mark == 0xFFFE:
        r.fail("it is stored little-endian, which CT Studio cannot read", MODEL_FORMAT_HINT)
    if mark != 0xFEFF:
        r.fail("its byte-order mark is damaged")
    if (size := r.u32(8)) > len(r.data):
        r.fail(f"it is cut short ({len(r.data)} of {size} bytes)")
    r.data = r.data[:size]
    root = r.u16(12)
    if not r.has(root, b"root"):
        r.fail("its root section is missing")
    return dict(r.group(root + 8))


def _section(r: _Reader, start: int, slot: int) -> list[tuple[str, int]]:
    offset = r.i32(start + slot)
    return r.group(start + offset) if offset else []


def _material(r: _Reader, model: str, start: int, name: str, block: int) -> BrresMaterial:
    r.claim(block)
    if not r.owned(block, start):
        r.fail(f"material {name!r} does not belong to model {model!r}")
    cull = r.u32(block + 0x18)
    if cull >= len(CULL_MODES):
        r.fail(f"material {name!r} has an unknown cull mode ({cull})")
    return BrresMaterial(name, bool(r.u32(block + 0x10) & _TRANSLUCENT), CULL_MODES[cull])


def _model(r: _Reader, name: str, start: int) -> BrresModel:
    r.claim(start)
    if not r.has(start, b"MDL0"):
        r.fail(f"model {name!r} is not an MDL0 model")
    if (version := r.u32(start + 8)) != _MDL0_VERSION:
        r.fail(
            f"model {name!r} is MDL0 version {version}; only version {_MDL0_VERSION} "
            "(Mario Kart Wii) can be read",
            MODEL_FORMAT_HINT,
        )
    info = start + _INFO
    if not r.owned(info, start):
        r.fail(f"the header of model {name!r} is damaged")
    materials = tuple(
        _material(r, name, start, material, block)
        for material, block in _section(r, start, _MATERIALS)
    )
    polygons = _section(r, start, _POLYGONS)
    for polygon, block in polygons:
        r.claim(block)
        if not r.owned(block, start):
            r.fail(f"polygon {polygon!r} does not belong to model {name!r}")
    return BrresModel(name, materials, len(polygons), r.u32(info + 16), r.u32(info + 20))


def _texture(r: _Reader, name: str, start: int) -> BrresTexture:
    r.claim(start)
    if not r.has(start, b"TEX0"):
        r.fail(f"texture {name!r} is not a TEX0 texture")
    if (version := r.u32(start + 8)) not in _TEX0_VERSIONS:
        r.fail(
            f"texture {name!r} is TEX0 version {version}; only versions 1 and 3 can be read",
            TEXTURE_FORMAT_HINT,
        )
    code = r.u32(start + 0x20)
    if code not in TEXTURE_FORMATS:
        r.fail(f"texture {name!r} has an unknown format ({code})")
    if (images := r.u32(start + 0x24)) < 1:
        r.fail(f"texture {name!r} holds no image")
    width, height = r.u16(start + 0x1C), r.u16(start + 0x1E)
    return BrresTexture(name, width, height, TEXTURE_FORMATS[code], images - 1)


def read_brres(data: bytes, source: str) -> ModelInfo:
    """The models and textures in ``data``; ``source`` names the file in refusals."""
    r = _Reader(data, source)
    folders = _header(r)
    models = r.group(folders[MODELS]) if MODELS in folders else []
    textures = r.group(folders[TEXTURES]) if TEXTURES in folders else []
    return ModelInfo(
        tuple(_model(r, name, start) for name, start in models),
        tuple(_texture(r, name, start) for name, start in textures),
    )


def folder_entries(data: bytes, source: str) -> dict[str, tuple[str, ...]]:
    """Each root folder of ``data`` with its entry names, sorted."""
    r = _Reader(data, source)
    return {
        folder: tuple(sorted(name for name, _ in r.group(start)))
        for folder, start in _header(r).items()
    }


def read_tex0(data: bytes, name: str, source: str) -> BrresTexture:
    """A standalone TEX0 file, as the texture ``name`` it becomes inside an archive."""
    return _texture(_Reader(data, source), name, 0)


def texture_names(data: bytes, source: str) -> dict[str, str]:
    """Each texture's entry name with the name its TEX0 holds itself (offset at 0x14, from
    the TEX0's start). wszst keeps that name when it packs a TEX0 file and ABMatt finds
    textures by it (P7-T01d)."""
    r = _Reader(data, source)
    folders = _header(r)
    textures = r.group(folders[TEXTURES]) if TEXTURES in folders else []
    return {name: r.name(start + r.i32(start + _TEX0_NAME)) for name, start in textures}


def read_archive(path: Path) -> bytes:
    """The bytes of ``path``; a file that cannot be opened is refused as ``read_model`` does."""
    try:
        return path.read_bytes()
    except OSError as exc:
        reason = f"it could not be opened ({exc.strerror or exc})"
        raise BrresReadError(path.name, reason, hint=OPEN_HINT) from exc


def read_model(path: Path) -> ModelInfo:
    """``read_brres`` on a file; a file that cannot be opened is refused the same way."""
    return read_brres(read_archive(path), path.name)
