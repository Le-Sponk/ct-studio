"""The preview mesh file, written inside Blender (docs/dev/BRIDGE.md "Preview mesh").

Blender's own Python ships numpy, so the file is normally ``preview_mesh.npz``. Without numpy
the same arrays go into ``preview_mesh.bin``, a small documented binary format that CT Studio
reads the same way. Every triangle keeps its three corners (no shared vertices): a corner has
its own normal and UV, which is how the preview draws them anyway.

This module takes plain Python data, so it is tested without Blender: ``blender_scene.py``
evaluates the meshes with the add-on's own Collada gatherer (same objects, scale, axes,
triangles and materials as the course model) and hands its output to :func:`from_gathered`.
"""

from __future__ import annotations

import io
import json
import math
import struct
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from ctstudio.core.bridge.files import (
    PREVIEW_BIN,
    PREVIEW_MAGIC,
    PREVIEW_NPZ,
    PREVIEW_VERSION,
    write_file,
)

MAX_MATERIALS = 0xFFFF  # material ids are stored as unsigned 16-bit numbers


@dataclass(frozen=True)
class PreviewData:
    """Triangles as flat corner lists: 9 position and 9 normal numbers, 6 UV numbers and one
    material id per triangle. ``materials`` are (name, texture file name or "") pairs, indexed
    by the ids."""

    positions: Sequence[float]
    normals: Sequence[float]
    uvs: Sequence[float]
    material_ids: Sequence[int]
    materials: Sequence[tuple[str, str]]

    @property
    def triangles(self) -> int:
        return len(self.material_ids)


class PreviewError(ValueError):
    """The preview data is inconsistent; the message names the first problem."""


def preview_problem(data: PreviewData) -> str | None:
    """Why ``data`` cannot be written, or None."""
    count = data.triangles
    for name, values, per in (
        ("positions", data.positions, 9),
        ("normals", data.normals, 9),
        ("uvs", data.uvs, 6),
    ):
        if len(values) != per * count:
            return f"{name} has {len(values)} numbers, not {per} per triangle ({per * count})"
        if not all(math.isfinite(value) for value in values):
            return f"{name} has a number that is not finite"
    if len(data.materials) > MAX_MATERIALS:
        return f"more than {MAX_MATERIALS} materials"
    if any(not 0 <= index < len(data.materials) for index in data.material_ids):
        return "a material id names no material"
    return None


def from_gathered(meshes: Iterable[Mapping[str, Any]], textures: Mapping[str, str]) -> PreviewData:
    """The preview of the add-on's gathered meshes (``export_dae._gather``).

    Each mesh has ``positions`` (3 numbers per vertex), ``normals`` and ``uvs`` (3 and 2 per
    corner; ``uvs`` only when ``has_uv``) and ``groups``: material name to ``indices``, three
    (vertex, corner) pairs per triangle. Materials are numbered in order of first use;
    ``textures`` gives a material's texture file name. A mesh without UVs gets (0, 0).
    """
    positions: list[float] = []
    normals: list[float] = []
    uvs: list[float] = []
    ids: list[int] = []
    numbers: dict[str, int] = {}
    for mesh in meshes:
        points: Sequence[float] = mesh["positions"]
        corner_normals: Sequence[float] = mesh["normals"]
        corner_uvs: Sequence[float] | None = mesh["uvs"] if mesh["has_uv"] else None
        groups: Mapping[str, Mapping[str, Any]] = mesh["groups"]
        for name, group in groups.items():
            number = numbers.setdefault(name, len(numbers))
            corners: Sequence[tuple[int, int]] = group["indices"]
            for vertex, corner in corners:
                positions.extend(points[3 * vertex : 3 * vertex + 3])
                normals.extend(corner_normals[3 * corner : 3 * corner + 3])
                uvs.extend(
                    (0.0, 0.0) if corner_uvs is None else corner_uvs[2 * corner : 2 * corner + 2]
                )
            ids.extend([number] * (len(corners) // 3))
    materials = [(name, textures.get(name, "")) for name in numbers]
    return PreviewData(positions, normals, uvs, ids, materials)


def _numpy() -> ModuleType | None:
    try:
        import numpy  # optional: Blender ships it; the fallback does not need it
    except ImportError:
        return None
    return numpy


def write_preview(directory: Path, data: PreviewData) -> str:
    """Write the preview into ``directory`` and return its file name: the ``.npz`` with numpy,
    the binary fallback without it."""
    problem = preview_problem(data)
    if problem is not None:
        raise PreviewError(problem)
    np = _numpy()
    if np is None:
        write_file(directory / PREVIEW_BIN, binary(data))
        return PREVIEW_BIN
    write_file(directory / PREVIEW_NPZ, _npz(np, data))
    return PREVIEW_NPZ


def _npz(np: ModuleType, data: PreviewData) -> bytes:
    corners = 3 * data.triangles
    names = [name for name, _texture in data.materials]
    textures = [texture for _name, texture in data.materials]
    buffer = io.BytesIO()
    np.savez(
        buffer,
        version=np.array([PREVIEW_VERSION], dtype=np.uint32),
        positions=np.array(data.positions, dtype=np.float32).reshape(corners, 3),
        normals=np.array(data.normals, dtype=np.float32).reshape(corners, 3),
        uvs=np.array(data.uvs, dtype=np.float32).reshape(corners, 2),
        material_ids=np.array(data.material_ids, dtype=np.uint16),
        materials=np.array(names, dtype=np.str_),
        textures=np.array(textures, dtype=np.str_),
    )
    return buffer.getvalue()


def binary(data: PreviewData) -> bytes:
    """The fallback format (all little-endian):

    ``CTPM`` magic, u32 version, u32 triangles T, u32 materials M; float32 positions (9 T),
    normals (9 T) and UVs (6 T); u16 material ids (T), zero-padded to a multiple of 4 bytes;
    u32 length N, then N bytes of UTF-8 JSON: ``[[name, texture], ...]``, M entries.
    """
    count = data.triangles
    table = json.dumps([list(pair) for pair in data.materials], ensure_ascii=False)
    encoded = table.encode("utf-8")
    ids = _pack("H", data.material_ids) + bytes(2 * (count % 2))
    return b"".join(
        (
            PREVIEW_MAGIC,
            struct.pack("<III", PREVIEW_VERSION, count, len(data.materials)),
            _pack("f", data.positions),
            _pack("f", data.normals),
            _pack("f", data.uvs),
            ids,
            struct.pack("<I", len(encoded)),
            encoded,
        )
    )


def _pack(kind: str, values: Sequence[float] | Sequence[int]) -> bytes:
    return struct.pack(f"<{len(values)}{kind}", *values)
