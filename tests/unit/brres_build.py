"""Synthetic BRRES archives for the reader's unit tests (P7-T01a).

Writes only the parts ``ctstudio.core.formats.brres`` reads, in the layout measured on
rszst 5.11.5 and ABMatt 1.3.2 output (see that module's docstring). ``build`` returns the
bytes and where each block, index group (``at[key]``) and group entry (``at[f"{key}#{name}"]``,
keys ``folders``, the folder names, ``mats:<model>``, ``polys:<model>``) starts, so a test can
damage one field with ``struct.pack_into``.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial

MODELS = "3DModels(NW4R)"
TEXTURES = "Textures(NW4R)"
MDL0_SECTIONS = 14
INFO = 0x4C  # the MDL0 info header, after 14 section offsets and the name offset
LAYER = 0x34  # one material texture layer (P7-T04b)


@dataclass(frozen=True)
class Lay:
    texture: str  # "": no texture name offset
    wrap_s: int = 1
    wrap_t: int = 1
    min_filter: int = 5
    mag_filter: int = 1
    lod_bias: float = -1.0


def _no_layers() -> tuple[Lay, ...]:
    return ()


@dataclass(frozen=True)
class Mat:
    name: str
    flags: int = 0
    cull: int = 2
    layers: tuple[Lay, ...] = field(default_factory=_no_layers)


def _no_mats() -> tuple[Mat, ...]:
    return ()


def _no_names() -> tuple[str, ...]:
    return ()


@dataclass(frozen=True)
class Mdl:
    name: str
    materials: tuple[Mat, ...] = field(default_factory=_no_mats)
    polygons: tuple[str, ...] = field(default_factory=_no_names)
    facepoints: int = 0
    triangles: int = 0
    version: int = 11


@dataclass(frozen=True)
class Tex:
    name: str
    width: int = 64
    height: int = 64
    format: int = 14
    images: int = 1
    version: int = 3
    inner: str | None = None  # the name the TEX0 holds itself; None: ``name``


class _Writer:
    def __init__(self) -> None:
        self.buf = bytearray()
        self.names: list[tuple[int, int, str]] = []  # (slot, base, text)
        self.at: dict[str, int] = {}

    def here(self) -> int:
        return len(self.buf)

    def put(self, fmt: str, *values: int | float | bytes) -> int:
        start = self.here()
        self.buf += struct.pack(">" + fmt, *values)
        return start

    def pad(self, start: int, size: int) -> None:
        self.buf += bytes(start + size - self.here())

    def link(self, slot: int, base: int, target: int) -> None:
        struct.pack_into(">i", self.buf, slot, target - base)

    def group(self, names: Sequence[str], key: str) -> tuple[int, list[int]]:
        """An index group; returns its start and each entry's data-offset slot. Records the
        start as ``at[key]`` and each entry as ``at[f"{key}#{name}"]``."""
        start = self.put("II", 8 + 16 * (len(names) + 1), len(names))
        self.at[key] = start
        self.put("HHHHii", 0xFFFF, 0, 0, 0, 0, 0)
        slots: list[int] = []
        for name in names:
            entry = self.put("HHHHii", 0, 0, 0, 0, 0, 0)
            self.at[f"{key}#{name}"] = entry
            self.names.append((entry + 8, start, name))
            slots.append(entry + 12)
        return start, slots

    def strings(self) -> None:
        for slot, base, text in self.names:
            data = text.encode()
            self.put("I", len(data))
            self.link(slot, base, self.here())
            self.buf += data + bytes(4 - len(data) % 4)


def _model(w: _Writer, model: Mdl) -> int:
    start = w.put("4sIIi", b"MDL0", 0, model.version, -w.here())
    sections = w.put("14i", *([0] * MDL0_SECTIONS))
    w.names.append((w.put("i", 0), start, model.name))
    info = w.put("IiIIII", 64, -INFO, 0, 0, model.facepoints, model.triangles)
    w.pad(info, 64)
    if model.materials:
        group, slots = w.group([m.name for m in model.materials], f"mats:{model.name}")
        w.link(sections + 4 * 8, start, group)
        for material, slot in zip(model.materials, slots, strict=True):
            size = 0x40 + LAYER * len(material.layers)
            block = w.put("IiiII", size, start - w.here(), 0, 0, material.flags)
            w.put("III", 0x01010100, material.cull, 0x01FFFF00)
            w.pad(block, 0x2C)
            w.put("Ii", len(material.layers), 0x40 if material.layers else 0)
            w.pad(block, 0x40)
            for index, layer in enumerate(material.layers):
                _layer(w, layer, f"lay:{material.name}:{index}")
            w.link(slot, group, block)
            w.at[f"mat:{material.name}"] = block
    if model.polygons:
        group, slots = w.group(model.polygons, f"polys:{model.name}")
        w.link(sections + 4 * 10, start, group)
        for name, slot in zip(model.polygons, slots, strict=True):
            block = w.put("Ii", 0x48, start - w.here())
            w.pad(block, 0x48)
            w.link(slot, group, block)
            w.at[f"poly:{name}"] = block
    w.at[f"mdl:{model.name}"] = start
    return start


def _layer(w: _Writer, layer: Lay, key: str) -> None:
    start = w.put("i", 0)
    if layer.texture:
        w.names.append((start, start, layer.texture))
    w.put("5i", 0, 0, 0, 0, 0)
    w.put("4If", layer.wrap_s, layer.wrap_t, layer.min_filter, layer.mag_filter, layer.lod_bias)
    w.pad(start, LAYER)
    w.at[key] = start


def _texture(w: _Writer, texture: Tex) -> int:
    start = w.put("4sIIi", b"TEX0", 0, texture.version, -w.here())
    w.put("i", 0)
    inner = texture.name if texture.inner is None else texture.inner
    # first among the names, so an archive still ends with its last polygon's name
    w.names.insert(0, (w.put("i", 0), start, inner))  # at 0x14, relative to the TEX0
    w.put("IHHII", 0, texture.width, texture.height, texture.format, texture.images)
    w.pad(start, 0x40)
    w.at[f"tex:{texture.name}"] = start
    return start


def point(data: bytearray, at: dict[str, int], key: str, name: str, target: int) -> None:
    """Make entry ``name`` of group ``key`` point at ``target`` (an absolute offset)."""
    struct.pack_into(">i", data, at[f"{key}#{name}"] + 12, target - at[key])


Blocks = dict[str, list[tuple[str, Callable[[], int]]]]


def _blocks(
    w: _Writer,
    models: Sequence[Mdl],
    textures: Sequence[Tex],
    animations: Mapping[str, Sequence[str]],
) -> Blocks:
    """Each folder's entries: (name, a writer of the block the entry points at)."""
    blocks: Blocks = {
        MODELS: [(m.name, partial(_model, w, m)) for m in models],
        TEXTURES: [(t.name, partial(_texture, w, t)) for t in textures],
    }
    srt0 = partial(w.put, "4sI", b"SRT0", 0)
    blocks |= {key: [(name, srt0) for name in names] for key, names in animations.items()}
    return blocks


def build(
    models: Sequence[Mdl] = (),
    textures: Sequence[Tex] = (),
    *,
    other: Sequence[str] = (),
    animations: Mapping[str, Sequence[str]] | None = None,
) -> tuple[bytes, dict[str, int]]:
    """An archive holding ``models`` and ``textures``; ``other`` names extra empty folders,
    ``animations`` extra folders whose named entries each point at a bare ``SRT0`` block."""
    animations = animations or {}
    w = _Writer()
    w.put("4sHHIHH", b"bres", 0xFEFF, 0, 0, 16, 1)
    w.at["root"] = w.put("4sI", b"root", 0)
    folders = [
        *([MODELS] if models else []),
        *([TEXTURES] if textures else []),
        *other,
        *animations,
    ]
    root, slots = w.group(folders, "folders")
    blocks = _blocks(w, models, textures, animations)
    contents: dict[str, list[int]] = {}
    for folder, slot in zip(folders, slots, strict=True):
        group, entries = w.group([name for name, _ in blocks.get(folder, [])], folder)
        w.link(slot, root, group)
        contents[folder] = [group, *entries]
    for folder in folders:
        group, *entries = contents[folder]
        for entry, (_, write) in zip(entries, blocks.get(folder, []), strict=True):
            w.link(entry, group, write())
    w.strings()
    struct.pack_into(">I", w.buf, 8, len(w.buf))
    return bytes(w.buf), w.at
