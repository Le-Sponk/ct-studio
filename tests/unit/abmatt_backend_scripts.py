"""Scripted tools for the ABMatt fallback backend's unit tests (P7-T01d).

ABMatt's ``run_collecting`` is replaced by ``Script`` (the recorded fake writes marker files
the model reader cannot read) and the texture route's ``img_encode``/``replace_textures`` by
``Wiimm``, as in test_texture_formats.py. Models are synthetic (``brres_build``): ABMatt
converts the fixture's 64x64 road with 3 mipmaps and the 32x64 fence with 2 (measured).
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

import pytest
from brres_build import Mat, Mdl, Tex, build

from ctstudio.core.pipelines import texture_formats
from ctstudio.core.tools import abmatt
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import ToolRun
from ctstudio.core.tools.wiimm_convert import TEX0_FORMAT, ImageFormat, Tex0

INPUTS = (
    Path(__file__).resolve().parents[1] / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
)
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")
TRANSLUCENT = 0x80000000
ALL = ("abmatt", "wimgt", "wszst")


def model(name: str = "course", *textures: Tex, translucent: bool = False) -> bytes:
    flags = TRANSLUCENT if translucent else 0
    mats = (Mat("road"), Mat("fence", flags=flags))
    textures = textures or (Tex("fence", 32, 64, images=3), Tex("road", images=4))
    return build([Mdl(name, mats, ("p0", "p1"), 30, 10)], textures)[0]


CONVERTED = model()  # as ABMatt converts: down to 8 px, at most 4 mipmaps (measured)
ADJUSTED = model("course", Tex("fence", 32, 64), Tex("road"))  # after the Wiimm route
EDITED = model(translucent=True)


def info(name: str = "course", fence_xlu: int = 0) -> str:
    """ABMatt's ``-c info`` report for ``model(name)``."""
    return f">{name}->road\txlu:0 cull:inside\n>{name}->fence\txlu:{fence_xlu} cull:inside\n"


def outcome[T](call: Callable[[], T]) -> T | Exception:
    """What ``call`` returned, or the exception it raised."""
    try:
        return call()
    except Exception as exc:
        return exc


def where(path: Path) -> ToolLocation:
    return ToolLocation(path, None, "path", "direct")


def tools(folder: Path, *names: str) -> dict[str, ToolLocation]:
    """Each tool in its own folder, so a test can tell which one a run was given."""
    return {name: where(folder / name / name) for name in names}


def project(tmp_path: Path) -> Path:
    """The fixture DAE with its four pictures, in a folder with a non-ASCII name."""
    folder = tmp_path / "export é"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder / "course.dae"


@dataclass(frozen=True)
class Run:
    cmd: list[object]
    staged: list[str]  # the files in the run's folder
    texts: dict[str, str]  # the command files in it
    env: Mapping[str, str] | None
    cancel: CancelToken | None


class Script:
    """A stand-in for ABMatt's ``run_collecting``: records each run, replies in turn."""

    def __init__(self, replies: list[tuple[str, dict[str, bytes]]]) -> None:
        self.runs: list[Run] = []
        self.replies = replies

    def __call__(
        self,
        cmd: list[object],
        cwd: Path,
        *,
        env: Mapping[str, str] | None = None,
        timeout: float,
        cancel: CancelToken | None,
    ) -> ToolRun:
        staged = sorted(p.relative_to(cwd).as_posix() for p in cwd.rglob("*") if p.is_file())
        texts = {p.name: p.read_text(encoding="ascii") for p in cwd.glob("*.txt")}
        self.runs.append(Run(cmd, staged, texts, env, cancel))
        stdout, writes = self.replies.pop(0)
        for name, data in writes.items():
            (cwd / name).write_bytes(data)
        return ToolRun(0, stdout, "")


def scripted(monkeypatch: pytest.MonkeyPatch, *replies: tuple[str, dict[str, bytes]]) -> Script:
    script = Script(list(replies))
    monkeypatch.setattr(abmatt, "run_collecting", script)
    return script


def converting(
    monkeypatch: pytest.MonkeyPatch, data: bytes = CONVERTED, name: str = "course"
) -> Script:
    """ABMatt converts to ``data`` and reports model ``name``."""
    return scripted(monkeypatch, ("Wrote", {"out.brres": data}), (info(name), {}))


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
    names: list[str]
    executable: Path | None
    cancel: CancelToken | None


class Wiimm:
    """Stand-ins for the texture route's ``img_encode`` and ``replace_textures``."""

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
        dest.write_bytes(b"TEX0")
        return Tex0(dest, 64, 64, TEX0_FORMAT[format], (mipmaps or 0) + 1)

    def swap(
        self,
        brres: Path,
        tex0s: Mapping[str, Path],
        *,
        executable: Path | None = None,
        cancel: CancelToken | None = None,
    ) -> Path:
        self.swaps.append(Swap(brres, sorted(tex0s), executable, cancel))
        brres.write_bytes(ADJUSTED)
        return brres


def wiimm_route(monkeypatch: pytest.MonkeyPatch) -> Wiimm:
    fake = Wiimm()
    monkeypatch.setattr(texture_formats, "img_encode", fake.encode)
    monkeypatch.setattr(texture_formats, "replace_textures", fake.swap)
    return fake
