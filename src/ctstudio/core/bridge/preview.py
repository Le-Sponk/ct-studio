"""Reading the preview mesh Blender wrote (docs/dev/BRIDGE.md "Preview mesh").

``preview_mesh.npz`` (numpy) or the binary fallback ``preview_mesh.bin`` both become one
:class:`PreviewMesh` of numpy arrays, every triangle with its own three corners. A damaged,
inconsistent or newer file is refused with :class:`BridgeFileError` naming the problem.

The ``.npz`` is read member by member: only the seven arrays, each header checked before its
data is read, so a file that claims a huge shape is refused instead of filling memory.
"""

from __future__ import annotations

import io
import json
import math
import struct
import tokenize
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any, cast

import numpy as np
import numpy.typing as npt

from ctstudio.core.bridge.files import (
    PREVIEW_BIN,
    PREVIEW_MAGIC,
    PREVIEW_NPZ,
    PREVIEW_VERSION,
    BridgeFileError,
)

_HEADER = struct.Struct("<4sIII")  # magic, version, triangles, materials
# What zipfile and numpy's header parser raise on a damaged member: an unknown zip version
# (NotImplementedError, a RuntimeError), an encrypted member, a header numpy cannot parse.
_DAMAGED = (
    OSError,
    ValueError,
    zipfile.BadZipFile,
    EOFError,
    RecursionError,
    RuntimeError,
    SyntaxError,
    tokenize.TokenError,
)
_ARRAYS = ("version", "positions", "normals", "uvs", "material_ids", "materials", "textures")


@dataclass(frozen=True, eq=False)
class PreviewMesh:
    """``positions`` and ``normals`` are (3 T, 3) float32, ``uvs`` (3 T, 2) float32 and
    ``material_ids`` (T,) uint16 for T triangles; ``materials`` and ``textures`` name each id's
    material and its texture file ("" for none)."""

    positions: npt.NDArray[np.float32]
    normals: npt.NDArray[np.float32]
    uvs: npt.NDArray[np.float32]
    material_ids: npt.NDArray[np.uint16]
    materials: tuple[str, ...]
    textures: tuple[str, ...]

    @property
    def triangles(self) -> int:
        return len(self.material_ids)


def read_preview(path: Path) -> PreviewMesh:
    """The preview in ``path`` (named ``preview_mesh.npz`` or ``preview_mesh.bin``)."""
    if path.name not in (PREVIEW_NPZ, PREVIEW_BIN):
        raise BridgeFileError(path, "it is not a preview mesh file")
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise BridgeFileError(path, "the file is missing") from None
    except OSError as exc:
        raise BridgeFileError(path, f"the file could not be read ({exc.strerror or exc})") from exc
    mesh = _npz(path, data) if path.name == PREVIEW_NPZ else _binary(path, data)
    problem = _mesh_problem(mesh)
    if problem is not None:
        raise BridgeFileError(path, problem)
    return mesh


def _npz(path: Path, data: bytes) -> PreviewMesh:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            arrays = {name: _member(path, archive, name) for name in _ARRAYS}
    except _DAMAGED:
        raise BridgeFileError(path, "it is not a numpy .npz file") from None
    _check_version(path, arrays["version"])
    try:
        return PreviewMesh(
            _typed("positions", arrays["positions"], np.float32),
            _typed("normals", arrays["normals"], np.float32),
            _typed("uvs", arrays["uvs"], np.float32),
            _typed("material_ids", arrays["material_ids"], np.uint16),
            _names(arrays["materials"]),
            _names(arrays["textures"]),
        )
    except TypeError as exc:
        raise BridgeFileError(path, str(exc)) from None


def _member(path: Path, archive: zipfile.ZipFile, name: str) -> npt.NDArray[Any]:
    """One array, its header checked before its data is read (numpy's own ``np.load`` sets
    aside the whole claimed shape first, and returns members not named ``.npy`` as bytes)."""
    try:
        info = archive.getinfo(f"{name}.npy")
    except KeyError:
        raise BridgeFileError(path, f"it has no '{name}' array") from None
    if info.compress_type != zipfile.ZIP_STORED:
        raise BridgeFileError(path, f"'{name}' is compressed; the bridge writes it stored")
    with archive.open(info) as stream:
        shape, fortran, dtype = _array_header(path, stream, name)
        if dtype.hasobject:
            raise BridgeFileError(path, f"'{name}' holds Python objects")
        size = math.prod(shape) * dtype.itemsize
        if size > info.compress_size:
            raise BridgeFileError(path, f"'{name}' is shorter than its shape says")
        body = stream.read(size)
        rest = stream.read(1)  # reading to the end also checks the member's checksum
    if len(body) != size or rest:
        raise BridgeFileError(path, f"'{name}' is not the length its shape says")
    return np.frombuffer(body, dtype).reshape(shape, order="F" if fortran else "C")


def _check_version(path: Path, version: npt.NDArray[Any]) -> None:
    if version.shape != (1,) or version.dtype.kind not in "iu":
        raise BridgeFileError(path, "'version' must be one whole number")
    if int(version[0]) != PREVIEW_VERSION:
        raise BridgeFileError(path, f"it is format {int(version[0])}, not {PREVIEW_VERSION}")


def _array_header(
    path: Path, stream: IO[bytes], name: str
) -> tuple[tuple[int, ...], bool, np.dtype[Any]]:
    version = np.lib.format.read_magic(stream)
    if version == (1, 0):
        return np.lib.format.read_array_header_1_0(stream)
    if version == (2, 0):
        return np.lib.format.read_array_header_2_0(stream)
    raise BridgeFileError(path, f"'{name}' is not a numpy array")


def _typed(name: str, values: npt.NDArray[Any], dtype: type[np.generic]) -> Any:
    wanted = np.dtype(dtype).newbyteorder("<")
    if values.dtype != wanted:
        raise TypeError(f"'{name}' must be little-endian {wanted.name}, not {values.dtype.str}")
    return values.astype(dtype)


def _names(values: npt.NDArray[Any]) -> tuple[str, ...]:
    if values.dtype.kind != "U" or values.ndim != 1:
        raise TypeError("material and texture names must be a list of text")
    return tuple(str(name) for name in values)


def _binary_header(path: Path, data: bytes) -> tuple[int, int]:
    """The triangle and material counts after the magic and version."""
    if len(data) < _HEADER.size:
        raise BridgeFileError(path, "it is shorter than its header")
    magic, version, count, materials = _HEADER.unpack_from(data)
    if magic != PREVIEW_MAGIC:
        raise BridgeFileError(path, "it is not a preview mesh file")
    if version != PREVIEW_VERSION:
        raise BridgeFileError(path, f"it is format {version}, not {PREVIEW_VERSION}")
    return count, materials


def _binary(path: Path, data: bytes) -> PreviewMesh:
    count, materials = _binary_header(path, data)
    offset = _HEADER.size
    floats = (9 * count, 9 * count, 6 * count)
    ids_end = offset + 4 * sum(floats) + 2 * count + 2 * (count % 2)
    if len(data) < ids_end + 4:
        raise BridgeFileError(path, "it is shorter than its triangle count says")
    parts: list[npt.NDArray[np.float32]] = []
    for size in floats:
        parts.append(np.frombuffer(data, "<f4", size, offset).astype(np.float32))
        offset += 4 * size
    ids = np.frombuffer(data, "<u2", count, offset).astype(np.uint16)
    if any(data[offset + 2 * count : ids_end]):
        raise BridgeFileError(path, "the padding after its material ids is not zero")
    (length,) = struct.unpack_from("<I", data, ids_end)
    table = _table(path, data[ids_end + 4 :], length, materials)
    return PreviewMesh(
        parts[0].reshape(-1, 3),
        parts[1].reshape(-1, 3),
        parts[2].reshape(-1, 2),
        ids,
        tuple(name for name, _texture in table),
        tuple(texture for _name, texture in table),
    )


def _table(path: Path, data: bytes, length: int, count: int) -> list[tuple[str, str]]:
    if len(data) != length:
        raise BridgeFileError(path, "its material table is not the length it says")
    try:
        table = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        raise BridgeFileError(path, "its material table is not UTF-8 JSON") from None
    if not isinstance(table, list) or len(cast(list[object], table)) != count:
        raise BridgeFileError(path, f"its material table does not list {count} materials")
    return [_pair(path, entry) for entry in cast(list[object], table)]


def _pair(path: Path, entry: object) -> tuple[str, str]:
    if isinstance(entry, list) and len(cast(list[object], entry)) == 2:
        name, texture = cast(list[object], entry)
        if isinstance(name, str) and isinstance(texture, str):
            return name, texture
    raise BridgeFileError(path, "a material entry is not [name, texture]")


def _mesh_problem(mesh: PreviewMesh) -> str | None:
    count = mesh.triangles
    if mesh.material_ids.ndim != 1:
        return "'material_ids' must be a list"
    for name, values, width in (
        ("positions", mesh.positions, 3),
        ("normals", mesh.normals, 3),
        ("uvs", mesh.uvs, 2),
    ):
        if values.shape != (3 * count, width):
            return f"'{name}' must have {3 * count} rows of {width} for {count} triangles"
        if not np.isfinite(values).all():
            return f"'{name}' has a number that is not finite"
    if len(mesh.textures) != len(mesh.materials):
        return "it does not name one texture per material"
    if count and int(mesh.material_ids.max()) >= len(mesh.materials):
        return "a material id names no material"
    return None
