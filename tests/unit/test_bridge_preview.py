"""P6-T01d1: the preview mesh file, written (``blender_bridge/preview_mesh.py``) and read back
(``core/bridge/preview.py``), as numpy's ``.npz`` and as the binary fallback."""

from __future__ import annotations

import io
import json
import struct
import zipfile
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from ctstudio.blender_bridge import preview_mesh
from ctstudio.blender_bridge.preview_mesh import (
    PreviewData,
    PreviewError,
    binary,
    from_gathered,
    preview_problem,
    write_preview,
)
from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.bridge.job import ExportRequest, Job, write_job
from ctstudio.core.bridge.preview import PreviewMesh, read_preview

# Two triangles: the first textured "road", the second "fence" without a texture.
DATA = PreviewData(
    positions=[0, 0, 0, 1, 0, 0, 0, 1, 0, 5, 5, 5, 6, 5, 5, 5, 6, 5.5],
    normals=[0, 0, 1] * 3 + [0, 1, 0] * 3,
    uvs=[0, 0, 1, 0, 0, 1, 0.25, 0.5, 0.75, 0.5, 0.25, 1],
    material_ids=[1, 0],
    materials=[("fence", ""), ("road", "road.png")],
)


def read(path: Path) -> PreviewMesh:
    """``read_preview``, with a refusal as a failed assertion rather than a crash."""
    try:
        return read_preview(path)
    except Exception as exc:
        raise AssertionError(f"the preview was refused: {exc}") from exc


def refusal_free(call: Callable[[], str]) -> str:
    try:
        return call()
    except Exception as exc:
        raise AssertionError(f"refused: {exc!r}") from exc


def refusal(call: Callable[[], object]) -> BaseException:
    try:
        value = call()
    except BaseException as exc:  # the caller asserts the exact type
        return exc
    raise AssertionError(f"expected a refusal, got {value!r}")


@pytest.mark.parametrize("kind", ["npz", "bin"])
def test_both_formats_read_back_as_the_same_mesh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    """DATA written with numpy (.npz) or without it (the binary fallback)."""
    if kind == "bin":
        monkeypatch.setattr(preview_mesh, "_numpy", lambda: None)
    name = refusal_free(lambda: write_preview(tmp_path, DATA))
    assert name == f"preview_mesh.{kind}"
    assert [p.name for p in tmp_path.iterdir()] == [name], "one file, nothing left over"
    mesh = read(tmp_path / name)
    assert mesh.triangles == 2
    assert (mesh.positions.dtype, mesh.positions.shape) == (np.float32, (6, 3))
    assert (mesh.normals.dtype, mesh.normals.shape) == (np.float32, (6, 3))
    assert (mesh.uvs.dtype, mesh.uvs.shape) == (np.float32, (6, 2))
    assert (mesh.material_ids.dtype, mesh.material_ids.shape) == (np.uint16, (2,))
    assert mesh.positions.tolist() == [
        [0, 0, 0], [1, 0, 0], [0, 1, 0], [5, 5, 5], [6, 5, 5], [5, 6, 5.5],
    ]  # fmt: skip
    assert mesh.normals[3:].tolist() == [[0, 1, 0]] * 3
    assert mesh.uvs[3:].tolist() == [[0.25, 0.5], [0.75, 0.5], [0.25, 1]]
    assert mesh.material_ids.tolist() == [1, 0]
    assert (mesh.materials, mesh.textures) == (("fence", "road"), ("", "road.png"))


def test_the_binary_format_is_byte_for_byte_as_documented() -> None:
    data = binary(PreviewData([1.0] * 9, [2.0] * 9, [3.0] * 6, [1], [("é", "t.png"), ("m", "")]))
    table = json.dumps([["é", "t.png"], ["m", ""]], ensure_ascii=False).encode("utf-8")
    assert data == b"".join(
        (
            b"CTPM",
            struct.pack("<III", 1, 1, 2),  # version, triangles, materials
            struct.pack("<9f", *[1.0] * 9),
            struct.pack("<9f", *[2.0] * 9),
            struct.pack("<6f", *[3.0] * 6),
            struct.pack("<H", 1) + b"\0\0",  # one id, padded to 4 bytes
            struct.pack("<I", len(table)),
            table,
        )
    )
    even = binary(PreviewData([0.0] * 18, [0.0] * 18, [0.0] * 12, [0, 0], [("m", "")]))
    ids_at = 16 + 4 * 48
    table_length = len(b'[["m", ""]]')
    assert even[ids_at : ids_at + 8] == struct.pack("<2H", 0, 0) + struct.pack("<I", table_length)


def test_an_empty_preview_is_valid(tmp_path: Path) -> None:
    mesh = read(tmp_path / write_preview(tmp_path, PreviewData([], [], [], [], [])))
    assert mesh.triangles == 0 and mesh.positions.shape == (0, 3) and mesh.materials == ()


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"positions": [0.0] * 17}, "positions has 17 numbers, not 9 per triangle (18)"),
        ({"normals": [0.0] * 19}, "normals has 19 numbers, not 9 per triangle (18)"),
        ({"uvs": [0.0] * 11}, "uvs has 11 numbers, not 6 per triangle (12)"),
        ({"uvs": [float("nan")] * 12}, "uvs has a number that is not finite"),
        ({"positions": [float("inf")] * 18}, "positions has a number that is not finite"),
        ({"material_ids": [2, 0]}, "a material id names no material"),
        ({"material_ids": [-1, 0]}, "a material id names no material"),
        ({"materials": [("m", "")] * 65536}, "more than 65535 materials"),
    ],
)
def test_inconsistent_data_is_never_written(
    tmp_path: Path, change: dict[str, object], problem: str
) -> None:
    fields = {
        "positions": DATA.positions,
        "normals": DATA.normals,
        "uvs": DATA.uvs,
        "material_ids": DATA.material_ids,
        "materials": DATA.materials,
        **change,
    }
    data = PreviewData(**fields)  # type: ignore[arg-type]
    assert preview_problem(data) == problem
    error = refusal(lambda: write_preview(tmp_path, data))
    assert type(error) is PreviewError and str(error) == problem
    assert list(tmp_path.iterdir()) == []


def test_numpy_is_used_when_blender_has_it() -> None:
    found = preview_mesh._numpy()  # pyright: ignore[reportPrivateUsage]
    assert isinstance(found, ModuleType) and found is np


def _npz(**arrays: object) -> bytes:
    good: dict[str, object] = {
        "version": np.array([1], dtype=np.uint32),
        "positions": np.zeros((3, 3), np.float32),
        "normals": np.zeros((3, 3), np.float32),
        "uvs": np.zeros((3, 2), np.float32),
        "material_ids": np.zeros(1, np.uint16),
        "materials": np.array(["m"]),
        "textures": np.array([""]),
    }
    good.update(arrays)
    buffer = io.BytesIO()
    np.savez(buffer, **{k: v for k, v in good.items() if v is not None})  # pyright: ignore[reportArgumentType]
    return buffer.getvalue()


def _members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _zip(members: dict[str, bytes], method: int = zipfile.ZIP_STORED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", method) as archive:
        for name, body in members.items():
            archive.writestr(name, body)
    return buffer.getvalue()


def _with(**members: bytes | None) -> bytes:
    """The good .npz with members replaced (raw .npy bytes), added, or removed (None)."""
    found = _members(_npz())
    for name, body in members.items():
        found.pop(f"{name}.npy", None)
        if body is not None:
            found[name.replace("__", ".")] = body
    return _zip(found)


def _header(shape: tuple[int, ...], descr: str = "<f4", major: int = 1) -> bytes:
    buffer = io.BytesIO()
    header = {"descr": descr, "fortran_order": False, "shape": shape}
    if major == 1:
        np.lib.format.write_array_header_1_0(buffer, header)  # pyright: ignore[reportArgumentType]
    else:
        np.lib.format.write_array_header_2_0(buffer, header)  # pyright: ignore[reportArgumentType]
    return buffer.getvalue()


POSITIONS = _members(_npz())["positions.npy"]


def _central(data: bytes, offset: int, value: bytes) -> bytes:
    """``data`` with ``value`` at ``offset`` in every central directory record."""
    out = bytearray(data)
    at = out.find(b"PK\x01\x02")
    while at != -1:
        out[at + offset : at + offset + len(value)] = value
        at = out.find(b"PK\x01\x02", at + 4)
    return bytes(out)


def _raw_header(text: bytes) -> bytes:
    """A version 1.0 .npy header holding ``text`` as its dictionary, padded as numpy pads."""
    body = text + b" " * (63 - (10 + len(text)) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(body)) + body


NPZ_DAMAGE: list[tuple[bytes, str]] = [
    (b"not a zip", "it is not a numpy .npz file"),
    (_npz(textures=None), "it has no 'textures' array"),
    (_npz(version=np.array([2], dtype=np.uint32)), "it is format 2, not 1"),
    (_npz(version=np.array([1.0])), "'version' must be one whole number"),
    (_npz(version=np.array([1, 1])), "'version' must be one whole number"),
    (_npz(positions=np.zeros((3, 3), np.float64)), "'positions' must be little-endian float32"),
    (_npz(positions=np.zeros((3, 3), ">f4")), "'positions' must be little-endian float32, not >f4"),
    (_npz(material_ids=np.zeros(1, np.int32)), "'material_ids' must be little-endian uint16, not"),
    (_npz(material_ids=np.zeros(1, ">u2")), "'material_ids' must be little-endian uint16, not >u2"),
    # Hand-built members: numpy's own np.load would crash or fill memory on these.
    (_with(positions=None, positions__npy=None, positions__bin=POSITIONS), "it has no 'positions'"),
    (
        _with(positions__npy=_header((2**40, 3)) + bytes(36)),
        "'positions' is shorter than its shape says",
    ),
    (
        _with(positions__npy=_header((3, 3), major=2) + bytes(35)),
        "'positions' is not the length its shape says",
    ),
    (_with(positions__npy=POSITIONS + b"junk"), "'positions' is not the length its shape says"),
    # What zipfile and numpy's header parser raise past ValueError, refused all the same.
    (_central(_npz(), 6, struct.pack("<H", 123)), "it is not a numpy .npz file"),
    (_central(_npz(), 8, struct.pack("<H", 1)), "it is not a numpy .npz file"),
    (
        _with(positions__npy=_raw_header(b"{'descr': '<f4', (") + bytes(36)),
        "it is not a numpy .npz file",
    ),
    (_with(positions__npy=b"\x93NUMPY\x03\x00" + bytes(40)), "'positions' is not a numpy array"),
    (_with(positions__npy=b"not an array at all"), "it is not a numpy .npz file"),
    (_with(positions__npy=_header((3, 3), descr="|O")), "'positions' holds Python objects"),
    (_npz(materials=np.array([1])), "material and texture names must be a list of text"),
    (_npz(textures=np.array([["a"]])), "material and texture names must be a list of text"),
    (_npz(positions=np.zeros((4, 3), np.float32)), "'positions' must have 3 rows of 3 for 1"),
    (_npz(uvs=np.zeros((3, 3), np.float32)), "'uvs' must have 3 rows of 2 for 1 triangles"),
    (_npz(material_ids=np.zeros((1, 1), np.uint16)), "'material_ids' must be a list"),
    (_npz(normals=np.full((3, 3), np.nan, np.float32)), "'normals' has a number that is not"),
    (_npz(textures=np.array(["", ""])), "it does not name one texture per material"),
    (_npz(material_ids=np.ones(1, np.uint16)), "a material id names no material"),
]


@pytest.mark.parametrize(("data", "reason"), NPZ_DAMAGE, ids=[r for _d, r in NPZ_DAMAGE])
def test_a_damaged_npz_is_refused(tmp_path: Path, data: bytes, reason: str) -> None:
    path = tmp_path / "preview_mesh.npz"
    path.write_bytes(data)
    error = refusal(lambda: read_preview(path))
    assert type(error) is BridgeFileError and error.path == path
    assert error.reason.startswith(reason), error.reason


def test_a_pickled_npz_is_never_loaded(tmp_path: Path) -> None:
    path = tmp_path / "preview_mesh.npz"
    path.write_bytes(_npz(materials=np.array([object()], dtype=object)))
    error = refusal(lambda: read_preview(path))
    assert type(error) is BridgeFileError and error.reason == "'materials' holds Python objects"


def test_a_compressed_npz_is_refused_and_extra_members_are_never_read(tmp_path: Path) -> None:
    path = tmp_path / "preview_mesh.npz"
    path.write_bytes(_zip(_members(_npz()), zipfile.ZIP_DEFLATED))
    error = refusal(lambda: read_preview(path))
    assert type(error) is BridgeFileError
    assert error.reason == "'version' is compressed; the bridge writes it stored"
    huge = _header((2**40, 3))  # an unknown member claiming 12 TiB is left alone
    path.write_bytes(_with(extra__npy=huge, other=b"x"))
    assert read(path).triangles == 1


def test_a_fortran_order_array_reads_as_the_same_rows(tmp_path: Path) -> None:
    rows = np.arange(9, dtype=np.float32).reshape(3, 3)
    path = tmp_path / "preview_mesh.npz"
    path.write_bytes(_npz(positions=np.asfortranarray(rows)))
    assert read(path).positions.tolist() == rows.tolist()


GOOD_BIN = binary(PreviewData([0.0] * 9, [0.0] * 9, [0.0] * 6, [0], [("m", "")]))
TABLE_AT = 16 + 4 * 24 + 4


def _table(text: bytes) -> bytes:
    return GOOD_BIN[:TABLE_AT] + struct.pack("<I", len(text)) + text


BIN_DAMAGE: list[tuple[bytes, str]] = [
    (b"CTPM", "it is shorter than its header"),
    (b"XXXX" + GOOD_BIN[4:], "it is not a preview mesh file"),
    (GOOD_BIN[:4] + struct.pack("<I", 2) + GOOD_BIN[8:], "it is format 2, not 1"),
    (GOOD_BIN[:8] + struct.pack("<I", 2) + GOOD_BIN[12:], "it is shorter than its triangle count"),
    (GOOD_BIN[:TABLE_AT + 3], "it is shorter than its triangle count says"),
    (GOOD_BIN + b"x", "its material table is not the length it says"),
    (_table(b"\xff"), "its material table is not UTF-8 JSON"),
    (_table(b"{}"), "its material table does not list 1 materials"),
    (_table(b"[]"), "its material table does not list 1 materials"),
    (_table(b'[["m"]]'), "a material entry is not [name, texture]"),
    (_table(b'[["m", "", ""]]'), "a material entry is not [name, texture]"),
    (_table(b'["m"]'), "a material entry is not [name, texture]"),
    (_table(b'[["m", 1]]'), "a material entry is not [name, texture]"),
    (_table(b"[" * 100_000), "its material table is not UTF-8 JSON"),
    (GOOD_BIN[: TABLE_AT - 2] + b"\xff\xff" + GOOD_BIN[TABLE_AT:],
     "the padding after its material ids is not zero"),
    (_table(b'[[1, ""]]'), "a material entry is not [name, texture]"),
    (GOOD_BIN[:12] + struct.pack("<I", 0) + GOOD_BIN[16:TABLE_AT] + struct.pack("<I", 2) + b"[]",
     "a material id names no material"),
]  # fmt: skip


@pytest.mark.parametrize(("data", "reason"), BIN_DAMAGE, ids=[r for _d, r in BIN_DAMAGE])
def test_a_damaged_binary_is_refused(tmp_path: Path, data: bytes, reason: str) -> None:
    path = tmp_path / "preview_mesh.bin"
    path.write_bytes(data)
    error = refusal(lambda: read_preview(path))
    assert type(error) is BridgeFileError and error.path == path
    assert error.reason.startswith(reason), error.reason


def test_the_good_binary_reads(tmp_path: Path) -> None:
    path = tmp_path / "preview_mesh.bin"
    path.write_bytes(GOOD_BIN)
    assert read(path).materials == ("m",)


def test_a_missing_unreadable_or_misnamed_file_is_refused(tmp_path: Path) -> None:
    missing = refusal(lambda: read_preview(tmp_path / "preview_mesh.npz"))
    assert type(missing) is BridgeFileError and missing.reason == "the file is missing"
    (tmp_path / "preview_mesh.bin").mkdir()
    folder = refusal(lambda: read_preview(tmp_path / "preview_mesh.bin"))
    assert type(folder) is BridgeFileError
    assert folder.reason.startswith("the file could not be read (")
    (tmp_path / "preview.bin").write_bytes(GOOD_BIN)  # readable, but not the bridge's name
    other = refusal(lambda: read_preview(tmp_path / "preview.bin"))
    assert type(other) is BridgeFileError and other.reason == "it is not a preview mesh file"


def test_gathered_meshes_become_one_list_of_triangles() -> None:
    quad = {  # two triangles sharing vertices 0 and 2; corners carry normals and UVs
        "positions": [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0],
        "normals": [n for corner in range(6) for n in (0, 0, corner)],
        "uvs": [u for corner in range(6) for u in (corner, -corner)],
        "has_uv": True,
        "groups": {
            "road": {"material": None, "indices": [(0, 0), (1, 1), (2, 2)]},
            "grass": {"material": None, "indices": [(0, 3), (2, 4), (3, 5)]},
        },
    }
    plain = {  # no UVs; reuses "road"
        "positions": [7, 7, 7, 8, 8, 8, 9, 9, 9],
        "normals": [0, 1, 0] * 3,
        "uvs": [],
        "has_uv": False,
        "groups": {"road": {"material": None, "indices": [(2, 0), (1, 1), (0, 2)]}},
    }
    data = from_gathered([quad, plain], {"road": "road.png", "unused": "x.png"})
    assert data.positions == [
        0, 0, 0, 1, 0, 0, 1, 1, 0,
        0, 0, 0, 1, 1, 0, 0, 1, 0,
        9, 9, 9, 8, 8, 8, 7, 7, 7,
    ]  # fmt: skip
    assert data.normals == [0, 0, 0, 0, 0, 1, 0, 0, 2, 0, 0, 3, 0, 0, 4, 0, 0, 5] + [0, 1, 0] * 3
    assert data.uvs == [0, 0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5] + [0.0] * 6
    assert data.material_ids == [0, 1, 0]
    assert data.materials == [("road", "road.png"), ("grass", "")]
    assert preview_problem(data) is None


def test_a_new_job_removes_the_previous_preview(tmp_path: Path) -> None:
    out = tmp_path / "exports"
    out.mkdir()
    for name in ("preview_mesh.npz", "preview_mesh.bin", "preview_mesh.keep"):
        (out / name).write_bytes(b"old")
    blend = tmp_path / "course.blend"
    blend.write_bytes(b"BLENDER")
    write_job(Job(blend, out, tmp_path, "ffa905f", (ExportRequest("kcl", "course.kcl"),)))
    assert sorted(path.name for path in out.iterdir()) == ["job.json", "preview_mesh.keep"]


def test_the_mesh_type_has_no_value_equality() -> None:
    assert PreviewMesh.__eq__ is object.__eq__, "numpy arrays cannot be compared with =="
