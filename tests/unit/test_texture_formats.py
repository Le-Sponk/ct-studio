"""Texture formats and mipmap counts on the default backend (P7-T01c).

Route (measured 2026-12-14, wimgt/wszst 2.42a): wimgt encodes each source picture in the
chosen format and mipmap count, then wszst swaps the TEX0 files into the archive. The two
steps are scripted here; tests/unit/test_wiimm_brres.py covers the swap and
tests/integration/test_brres_textures_real.py the real tools.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

import pytest
from brres_build import Mat, Mdl, Tex, build

from ctstudio.core.formats.brres import ModelInfo, read_brres
from ctstudio.core.pipelines import texture_formats
from ctstudio.core.pipelines.brres_backend import (
    SET_UP_WIIMM,
    BackendUnsupported,
    BrresBackend,
    TextureSpec,
)
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.pipelines.texture_formats import TextureSpecError
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.wiimm_convert import TEX0_FORMAT, ImageFormat, Tex0

pytestmark = pytest.mark.timeout(60)

MODELS = (Mdl("course", (Mat("road"), Mat("water")), ("p0", "p1"), 30, 10),)
MODEL = build(MODELS, [Tex("road", images=3), Tex("water", 32, 64)])[0]
CHANGED = build(MODELS, [Tex("road", format=3), Tex("water", 32, 64, images=3)])[0]


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def tools(folder: Path, *names: str) -> dict[str, ToolLocation]:
    """Each tool in its own folder, so a test can tell which one a run was given."""
    return {name: ToolLocation(folder / name / name, None, "path", "direct") for name in names}


@dataclass(frozen=True)
class Encode:
    picture: Path
    dest: Path
    format: ImageFormat
    mipmaps: int | None
    executable: Path | None
    cancel: CancelToken | None


@dataclass(frozen=True)
class Swap:
    brres: Path
    tex0s: dict[str, bytes]  # each texture's TEX0 file content when the swap ran
    executable: Path | None
    cancel: CancelToken | None


class Tools:
    """Stand-ins for ``img_encode`` and ``replace_textures``, recording each call."""

    def __init__(self) -> None:
        self.encodes: list[Encode] = []
        self.swaps: list[Swap] = []

    def encode(
        self,
        png: Path,
        dest: Path,
        format: ImageFormat,
        *,
        mipmaps: int | None = None,
        executable: Path | None = None,
        cancel: CancelToken | None = None,
    ) -> Tex0:
        self.encodes.append(Encode(png, dest, format, mipmaps, executable, cancel))
        dest.write_bytes(f"{png.name} as {format}/{mipmaps}".encode())
        return Tex0(dest, 64, 64, TEX0_FORMAT[format], (mipmaps or 0) + 1)

    def swap(
        self,
        brres: Path,
        tex0s: Mapping[str, Path],
        *,
        executable: Path | None = None,
        cancel: CancelToken | None = None,
    ) -> Path:
        files = {name: path.read_bytes() for name, path in tex0s.items()}
        self.swaps.append(Swap(brres, files, executable, cancel))
        brres.write_bytes(CHANGED)
        return brres


@pytest.fixture
def runs(monkeypatch: pytest.MonkeyPatch) -> Tools:
    fake = Tools()
    monkeypatch.setattr(texture_formats, "img_encode", fake.encode)
    monkeypatch.setattr(texture_formats, "replace_textures", fake.swap)
    return fake


def png(width: int, height: int) -> bytes:
    """The start of a PNG file: the signature and the IHDR chunk, which hold the size."""
    ihdr = struct.pack(">II5B", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + bytes(4)


@pytest.fixture(autouse=True)
def pictures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The source pictures, at the texture sizes, under ``pictures/`` in the working folder."""
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "pictures"
    folder.mkdir()
    for name, size in {"road": (64, 64), "water": (32, 64), "grass": (64, 64)}.items():
        (folder / f"{name}.png").write_bytes(png(*size))
    return folder


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    path = tmp_path / "course_model.brres"
    path.write_bytes(MODEL)
    return path


def spec(name: str, fmt: ImageFormat, mipmaps: int) -> TextureSpec:
    return TextureSpec(name, fmt, mipmaps, Path("pictures") / f"{name}.png")


def test_the_default_backend_is_a_full_brres_backend(tmp_path: Path) -> None:
    backend: BrresBackend = RszstBackend(tools(tmp_path, "rszst"), CancelToken())
    assert backend.id == "rszst"


def test_each_picture_is_encoded_then_swapped_in(
    runs: Tools, archive: Path, tmp_path: Path
) -> None:
    token = CancelToken()
    found = tools(tmp_path, "rszst", "wszst", "wimgt")
    backend = RszstBackend(found, token)
    specs = [spec("road", "IA8", 0), spec("water", "CMPR", 2)]
    info = outcome(lambda: backend.set_texture_formats(archive, specs))
    assert info == read_brres(CHANGED, archive.name)
    wanted = [(Path("pictures/road.png"), "IA8", 0), (Path("pictures/water.png"), "CMPR", 2)]
    assert [(e.picture, e.format, e.mipmaps) for e in runs.encodes] == wanted
    for encode in runs.encodes:
        assert (encode.executable, encode.cancel) == (found["wimgt"].path, token)
        assert tmp_path not in encode.dest.parents, "TEX0 files belong in a work folder"
    # wimgt writes the file's name into the TEX0 and wszst keeps it; ABMatt finds a texture by
    # that name and drops one it cannot find (measured 2026-12-14), so it must be the texture's
    assert [e.dest.name for e in runs.encodes] == ["road", "water"]
    assert len({e.dest for e in runs.encodes}) == 2
    assert len(runs.swaps) == 1, runs.swaps
    [swap] = runs.swaps
    assert swap.brres == archive
    assert swap.tex0s == {"road": b"road.png as IA8/0", "water": b"water.png as CMPR/2"}
    assert (swap.executable, swap.cancel) == (found["wszst"].path, token)
    assert not runs.encodes[0].dest.parent.exists(), "the work folder is left behind"


def test_no_specs_need_no_tool(runs: Tools, archive: Path, tmp_path: Path) -> None:
    backend = RszstBackend(tools(tmp_path, "rszst"), CancelToken())
    assert outcome(lambda: backend.set_texture_formats(archive, [])) == read_brres(MODEL, "x")
    assert (runs.encodes, runs.swaps) == ([], [])


@pytest.mark.parametrize("present", [("wimgt",), ("wszst",), ()])
def test_without_wiimm_tools_formats_are_refused_before_anything_runs(
    runs: Tools, archive: Path, tmp_path: Path, present: tuple[str, ...]
) -> None:
    backend = RszstBackend(tools(tmp_path, "rszst", "abmatt", *present), CancelToken())
    error = outcome(lambda: backend.set_texture_formats(archive, [spec("road", "IA8", 0)]))
    assert isinstance(error, BackendUnsupported), error
    assert (error.backend, error.operation, error.hint) == (
        "rszst",
        "set_texture_formats",
        SET_UP_WIIMM,
    )
    assert (runs.encodes, runs.swaps) == ([], [])
    assert archive.read_bytes() == MODEL


def refusal(archive: Path, tmp_path: Path, specs: list[TextureSpec]) -> ModelInfo | Exception:
    backend = RszstBackend(tools(tmp_path, "rszst", "wszst", "wimgt"), CancelToken())
    return outcome(lambda: backend.set_texture_formats(archive, specs))


def test_a_texture_the_model_lacks_is_refused_before_anything_runs(
    runs: Tools, archive: Path, tmp_path: Path
) -> None:
    error = refusal(archive, tmp_path, [spec("road", "IA8", 0), spec("grass", "IA8", 0)])
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == "course_model.brres has no texture named 'grass'."
    assert error.hint == (
        "Export the model from Blender again, or remove the settings for that texture."
    )
    assert (runs.encodes, runs.swaps) == ([], [])


@pytest.mark.parametrize(
    ("name", "allowed", "size"),
    [("water", 5, "32x64"), ("road", 6, "64x64")],
)
def test_mipmaps_stop_at_one_pixel_on_the_shorter_side(
    runs: Tools, archive: Path, tmp_path: Path, name: str, allowed: int, size: str
) -> None:
    """wimgt stops at 1 px on the shorter side whatever ``--n-mipmaps`` asks (measured), and
    the encode check would then fail after work was done."""
    error = refusal(archive, tmp_path, [spec(name, "CMPR", allowed + 1)])
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == (
        f"Texture '{name}' is {size} pixels, so it can have at most {allowed} mipmaps, "
        f"not {allowed + 1}."
    )
    assert error.hint == "Choose fewer mipmaps for it."
    assert runs.encodes == []
    done = refusal(archive, tmp_path, [spec(name, "CMPR", allowed)])
    assert isinstance(done, ModelInfo), done
    assert [e.mipmaps for e in runs.encodes] == [allowed]


def test_a_texture_named_twice_is_a_programming_error(
    runs: Tools, archive: Path, tmp_path: Path
) -> None:
    error = refusal(archive, tmp_path, [spec("road", "IA8", 0), spec("road", "CMPR", 1)])
    assert isinstance(error, ValueError), error
    assert str(error) == "texture specs name 'road' more than once"
    assert runs.encodes == []


@pytest.mark.parametrize(
    ("picture", "message", "hint"),
    [
        (None, "The picture for texture 'water' is missing: {path}.", "BLENDER"),
        (
            b"\xff\xd8\xff\xe0 a JPEG picture" + bytes(64),
            "The picture for texture 'water' is not a PNG file: {path}.",
            "PNG",
        ),
        (png(32, 64)[:20], "The picture for texture 'water' is not a PNG file: {path}.", "PNG"),
        (
            b"\x88" + png(32, 64)[1:],
            "The picture for texture 'water' is not a PNG file: {path}.",
            "PNG",
        ),
        (
            png(32, 64).replace(b"IHDR", b"IDAT"),
            "The picture for texture 'water' is not a PNG file: {path}.",
            "PNG",
        ),
        (
            png(32, 64)[:8] + struct.pack(">I", 99) + png(32, 64)[12:],
            "The picture for texture 'water' is not a PNG file: {path}.",
            "PNG",
        ),
        (
            png(64, 32),
            "The picture for texture 'water' is 64x32 pixels, but the texture is 32x64: {path}.",
            "BLENDER",
        ),
        (
            png(32, 32),
            "The picture for texture 'water' is 32x32 pixels, but the texture is 32x64: {path}.",
            "BLENDER",
        ),
    ],
    ids=[
        "missing",
        "JPEG",
        "cut short",
        "signature",
        "no IHDR first",
        "IHDR length",
        "turned",
        "lower",
    ],
)
def test_a_picture_that_cannot_make_the_texture_is_refused_before_anything_runs(
    runs: Tools,
    archive: Path,
    tmp_path: Path,
    pictures: Path,
    picture: bytes | None,
    message: str,
    hint: str,
) -> None:
    """wimgt reads only PNG and exits 0 writing nothing for JPEG, TGA or BMP (measured), and
    a picture of another size would give the texture another size."""
    water = pictures / "water.png"
    water.unlink()
    if picture is not None:
        water.write_bytes(picture)
    error = refusal(archive, tmp_path, [spec("road", "IA8", 0), spec("water", "IA8", 0)])
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == message.format(path=Path("pictures") / "water.png")
    assert (
        error.hint
        == {
            "BLENDER": "Export the model from Blender again.",
            "PNG": "Save the picture as PNG (Wiimm's tool reads only PNG), then try again.",
        }[hint]
    )
    assert (runs.encodes, runs.swaps) == ([], [])
    assert archive.read_bytes() == MODEL


def test_a_folder_in_place_of_the_picture_is_a_missing_picture(
    runs: Tools, archive: Path, tmp_path: Path, pictures: Path
) -> None:
    (pictures / "water.png").unlink()
    (pictures / "water.png").mkdir()
    error = refusal(archive, tmp_path, [spec("water", "IA8", 0)])
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == (
        f"The picture for texture 'water' is missing: {Path('pictures') / 'water.png'}."
    )
    assert runs.encodes == []


@pytest.mark.parametrize(
    "name",
    ["../x", "a/b", "a\\b", "x:y", "C:/x", "con", "dot.", ".lead", " lead"],
    ids=["up", "folder", "backslash", "stream", "drive", "device", "dot end", "dot", "space"],
)
def test_a_texture_name_that_is_no_plain_file_name_is_refused_before_anything_runs(
    runs: Tools, tmp_path: Path, name: str
) -> None:
    """Each TEX0 is written under its texture's name (ABMatt reads that name, P7-T01d), and a
    BrawlCrate archive may hold any name: one that is no plain file name on Windows and Linux
    would put wimgt's output elsewhere (``../``, ``X:``) or change it (``con``, ``dot.``)."""
    archive = tmp_path / "course_model.brres"
    archive.write_bytes(build(MODELS, [Tex("road", images=3), Tex(name)])[0])
    picture = Path("pictures") / "road.png"
    specs = [spec("road", "IA8", 0), TextureSpec(name, "IA8", 0, picture)]
    error = refusal(archive, tmp_path, specs)
    assert isinstance(error, TextureSpecError), error
    assert error.user_message == (
        f"Texture {name!r} has a name CT Studio cannot use as a file name on Windows and Linux."
    )
    assert error.hint == (
        "Rename the texture or its picture in Blender (letters, digits, dashes and "
        "underscores are safe), then export the model again."
    )
    assert (runs.encodes, runs.swaps) == ([], [])
