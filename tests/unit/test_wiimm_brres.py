"""Swapping textures inside a BRRES with wszst (P7-T01c), on a scripted wszst.

The stand-in extracts and creates the way wszst 2.42a was measured to (2026-12-14): one file
per texture under ``x/Textures(NW4R)/``, named after the texture, and ``create`` builds the
archive from the folder as it finds it.
"""

from __future__ import annotations

import struct
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from brres_build import Mat, Mdl, Tex, build

from ctstudio.core.formats.brres import (
    TEXTURES,
    BrresReadError,
    BrresTexture,
    ModelInfo,
    folder_entries,
    read_model,
)
from ctstudio.core.tools import wiimm_brres
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.wiimm import WiimmError, WiimmOutput
from ctstudio.core.tools.wiimm_brres import TextureSwapError

pytestmark = pytest.mark.timeout(60)

MODELS = (Mdl("course", (Mat("road"), Mat("water")), ("p0", "p1"), 30, 10),)
ROAD = Tex("road", images=3)
WATER = Tex("water", 32, 64)
IA8 = 3
WSZST = Path("tools") / "wszst"
SRT = "AnmTexSrt(NW4R)"
ANIMATIONS = {SRT: ("course",)}  # captured presets can bring an SRT0 (P7-T07)
TOOL_HINT = (
    "Try again. If it happens again, change the texture formats by hand in BrawlCrate or "
    "RiiStudio, and report the problem."
)


def tex0(width: int, height: int, fmt: int, images: int, name: str = "") -> bytes:
    """A TEX0 file as wimgt writes one: the header fields the reader uses, at 0x1C, and
    ``name`` (wimgt writes the file's name) at 0x44, its offset at 0x14."""
    data = bytearray(0x40)
    struct.pack_into(">4sII", data, 0, b"TEX0", 0x40, 3)
    struct.pack_into(">HHII", data, 0x1C, width, height, fmt, images)
    if name:
        struct.pack_into(">i", data, 0x14, 0x44)
        data += struct.pack(">I", len(name)) + name.encode() + bytes(4)
    return bytes(data)


def own_name(data: bytes) -> str | None:
    """The name a stand-in TEX0 holds, as wszst keeps it in the archive; None if none."""
    if not (offset := struct.unpack_from(">i", data, 0x14)[0]):
        return None
    size = struct.unpack_from(">I", data, offset - 4)[0]
    return data[offset : offset + size].decode()


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


@dataclass
class Call:
    args: list[str]
    cwd: Path
    executable: Path | None
    timeout: float
    cancel: CancelToken | None
    textures: dict[str, bytes]  # the texture files in the folder when the run started


@dataclass
class FakeWszst:
    """A stand-in for ``wiimm.invoke``. ``skip`` is not extracted, ``drop`` is left out of
    the rebuilt archive, ``rename`` renames textures when rebuilding, ``stale`` rebuilds from
    the textures as extracted (ignoring the new files), ``alter`` gets one image more,
    ``models`` and ``animations`` are what the rebuilt archive holds besides textures, and
    ``replies`` give a command's exit code and output (``create`` then writes nothing)."""

    skip: str = ""
    drop: str = ""
    rename: dict[str, str] = field(default_factory=dict[str, str])
    stale: bool = False
    alter: str = ""
    models: tuple[Mdl, ...] = MODELS
    animations: dict[str, tuple[str, ...]] = field(default_factory=lambda: dict(ANIMATIONS))
    replies: dict[str, WiimmOutput] = field(default_factory=dict[str, WiimmOutput])
    calls: list[Call] = field(default_factory=list[Call])
    extracted: dict[str, bytes] = field(default_factory=dict[str, bytes])

    def __call__(
        self,
        executable: Path | None,
        args: list[str],
        cwd: Path,
        timeout: float,
        cancel: CancelToken | None,
        *,
        tool: str = "wszst",
    ) -> WiimmOutput:
        assert tool == "wszst"
        folder = cwd / "x" / TEXTURES
        files = {p.name: p.read_bytes() for p in folder.glob("*")} if folder.is_dir() else {}
        self.calls.append(Call(list(args), cwd, executable, timeout, cancel, files))
        if (reply := self.replies.get(args[0])) is not None:
            return reply
        if args[0] == "extract":
            self._extract(read_model(cwd / args[1]).textures, folder)
        elif args[0] == "create":
            self._create(folder, cwd / args[3])
        return WiimmOutput(0, "", "")

    def _extract(self, textures: tuple[BrresTexture, ...], folder: Path) -> None:
        folder.mkdir(parents=True)
        for t in textures:
            if t.name != self.skip:
                code = {"CMPR": 14, "IA8": IA8}[t.format]
                (folder / t.name).parent.mkdir(parents=True, exist_ok=True)
                (folder / t.name).write_bytes(tex0(t.width, t.height, code, t.mipmaps + 1))
                self.extracted[t.name] = (folder / t.name).read_bytes()

    def _create(self, folder: Path, dest: Path) -> None:
        textures: list[Tex] = []
        for path in sorted(folder.iterdir()):
            if path.name != self.drop:
                data = self.extracted[path.name] if self.stale else path.read_bytes()
                width, height, code, images = struct.unpack(">HHII", data[0x1C:0x28])
                images += path.name == self.alter
                name = self.rename.get(path.name, path.name)
                textures.append(Tex(name, width, height, code, images, inner=own_name(data)))
        dest.write_bytes(build(self.models, textures, animations=self.animations)[0])


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    path = tmp_path / "model é" / "course_model.brres"
    path.parent.mkdir()
    path.write_bytes(build(MODELS, [ROAD, WATER], animations=ANIMATIONS)[0])
    return path


@pytest.fixture
def new_water(tmp_path: Path) -> Path:
    path = tmp_path / "water.tex0"
    path.write_bytes(tex0(32, 64, IA8, 1, "water"))
    return path


def use(monkeypatch: pytest.MonkeyPatch, fake: FakeWszst) -> FakeWszst:
    monkeypatch.setattr(wiimm_brres, "invoke", fake)
    return fake


def textures(info: ModelInfo) -> list[tuple[str, int, int, str, int]]:
    return [(t.name, t.width, t.height, t.format, t.mipmaps) for t in info.textures]


def test_the_named_texture_is_swapped_and_the_rest_kept(
    monkeypatch: pytest.MonkeyPatch, archive: Path, new_water: Path
) -> None:
    fake = use(monkeypatch, FakeWszst())
    old, before = archive.read_bytes(), read_model(archive)
    token = CancelToken()
    done = outcome(
        lambda: wiimm_brres.replace_textures(
            archive, {"water": new_water}, executable=WSZST, timeout=7, cancel=token
        )
    )
    assert done == archive.resolve()
    after = read_model(archive)
    assert textures(after) == [("road", 64, 64, "CMPR", 2), ("water", 32, 64, "IA8", 0)]
    assert after.models == before.models
    assert folder_entries(archive.read_bytes(), "x")[SRT] == ("course",)
    backups = list(archive.parent.glob("course_model.brres.*.bak"))
    assert len(backups) == 1, "the old archive is kept as one backup"
    assert backups[0].read_bytes() == old
    assert len(fake.calls) == 2, fake.calls
    extract, create = fake.calls
    assert extract.args == ["extract", "in.brres", "--dest", "x"]
    assert create.args == ["create", "x", "--dest", "out.brres", "--no-encode"]
    assert create.textures["water"] == new_water.read_bytes()
    assert create.textures["road"] == tex0(64, 64, 14, 3)
    for call in fake.calls:
        assert (call.executable, call.timeout, call.cancel) == (WSZST, 7, token)
        assert call.cwd == extract.cwd
        assert archive.parent not in call.cwd.parents
    assert not extract.cwd.exists(), "the work folder is left behind"


def test_a_new_texture_holding_another_name_is_refused(
    monkeypatch: pytest.MonkeyPatch, archive: Path, tmp_path: Path
) -> None:
    """wszst names the entry after the file but keeps the name inside the TEX0, and ABMatt
    finds textures by that one: one it cannot find is deleted at the next material edit
    (measured 2026-12-14 with TEX0 files written as ``0.tex0``)."""
    use(monkeypatch, FakeWszst())
    old = archive.read_bytes()
    work = tmp_path / "0.tex0"
    work.write_bytes(tex0(32, 64, IA8, 1, "0.tex0"))
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {"water": work}))
    assert isinstance(error, TextureSwapError), error
    assert error.user_message == (
        "Wiimm's tool did not keep the name of texture 'water' in course_model.brres; "
        "nothing was changed."
    )
    assert error.details == "its TEX0 holds the name '0.tex0'"
    assert error.hint == TOOL_HINT
    assert archive.read_bytes() == old
    assert list(archive.parent.glob("*.bak")) == []


def test_a_texture_the_archive_lacks_is_refused_before_wszst_runs(
    monkeypatch: pytest.MonkeyPatch, archive: Path, new_water: Path
) -> None:
    fake = use(monkeypatch, FakeWszst())
    old = archive.read_bytes()
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {"grass": new_water}))
    assert isinstance(error, TextureSwapError), error
    assert error.user_message == (
        "course_model.brres has no texture named 'grass'; nothing was changed."
    )
    assert error.hint == (
        "Export the model from Blender again, or remove the settings for that texture."
    )
    assert fake.calls == []
    assert archive.read_bytes() == old


def test_a_new_texture_file_that_cannot_be_read_is_refused_before_wszst_runs(
    monkeypatch: pytest.MonkeyPatch, archive: Path, tmp_path: Path
) -> None:
    fake = use(monkeypatch, FakeWszst())
    old = archive.read_bytes()
    bad = tmp_path / "water.tex0"
    bad.write_bytes(tex0(32, 64, 7, 1))
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {"water": bad}))
    assert isinstance(error, BrresReadError), error
    assert error.user_message == (
        "CT Studio could not read water.tex0: texture 'water' has an unknown format (7)."
    )
    assert fake.calls == []
    assert archive.read_bytes() == old


@pytest.mark.parametrize(
    ("name", "fake"),
    [
        ("water", FakeWszst(skip="water")),
        ("../3DModels(NW4R)/course", FakeWszst()),
    ],
    ids=["not extracted", "outside the texture folder"],
)
def test_a_texture_wszst_did_not_extract_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, new_water: Path, name: str, fake: FakeWszst
) -> None:
    """A name with a path in it (a BrawlCrate archive may hold one) must not reach a file
    outside the texture folder, here the model itself."""
    archive = tmp_path / "course_model.brres"
    archive.write_bytes(build(MODELS, [ROAD, Tex(name, 32, 64)])[0])
    old = archive.read_bytes()
    use(monkeypatch, fake)
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {name: new_water}))
    assert isinstance(error, TextureSwapError), error
    assert error.user_message == (
        f"Wiimm's tool could not put the new texture {name!r} into course_model.brres; "
        "nothing was changed."
    )
    assert error.hint == TOOL_HINT
    assert [call.args[0] for call in fake.calls] == ["extract"]
    assert archive.read_bytes() == old


@pytest.mark.parametrize(
    ("replies", "ran", "reason"),
    [
        ({"extract": WiimmOutput(1, "", "no")}, 1, "tool exited 1: no"),
        (
            {"create": WiimmOutput(0, "", "!! wszst: ERROR #64 [FILE ALREADY EXISTS]")},
            2,
            "ERROR #64 [FILE ALREADY EXISTS]",
        ),
    ],
    ids=["extract fails", "create error at exit 0"],
)
def test_a_failed_wszst_run_changes_nothing(
    monkeypatch: pytest.MonkeyPatch,
    archive: Path,
    new_water: Path,
    replies: dict[str, WiimmOutput],
    ran: int,
    reason: str,
) -> None:
    fake = use(monkeypatch, FakeWszst(replies=replies))
    old = archive.read_bytes()
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {"water": new_water}))
    assert isinstance(error, WiimmError), error
    assert error.user_message.endswith(reason)
    assert len(fake.calls) == ran
    assert archive.read_bytes() == old
    assert list(archive.parent.glob("*.bak")) == []


def test_a_create_that_writes_nothing_changes_nothing(
    monkeypatch: pytest.MonkeyPatch, archive: Path, new_water: Path
) -> None:
    use(monkeypatch, FakeWszst(replies={"create": WiimmOutput(0, "", "")}))
    old = archive.read_bytes()
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {"water": new_water}))
    assert isinstance(error, TextureSwapError), error
    assert error.user_message == (
        "Wiimm's tool did not rebuild course_model.brres; nothing was changed."
    )
    assert error.hint == TOOL_HINT
    assert archive.read_bytes() == old
    assert list(archive.parent.glob("*.bak")) == []


@pytest.mark.parametrize(
    "fake",
    [
        FakeWszst(drop="road"),
        FakeWszst(rename={"road": "roads"}),
        FakeWszst(
            models=(Mdl("course", (Mat("road"), Mat("water", cull=0)), ("p0", "p1"), 30, 10),)
        ),
        FakeWszst(animations={}),
        FakeWszst(animations={SRT: ("other",)}),
    ],
    ids=[
        "a texture left out",
        "a texture renamed",
        "the model changed",
        "the animation left out",
        "the animation renamed",
    ],
)
def test_a_rebuild_that_lost_or_changed_a_part_is_refused(
    monkeypatch: pytest.MonkeyPatch, archive: Path, new_water: Path, fake: FakeWszst
) -> None:
    """wszst silently leaves out files it skips (dot-names, measured P4-T05a; a missing
    texture file, measured P7-T01c), so the rebuilt archive must hold the same models and the
    same entries in every folder, animations (SRT0 from captured presets) included."""
    use(monkeypatch, fake)
    old = archive.read_bytes()
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {"water": new_water}))
    assert isinstance(error, TextureSwapError), error
    assert error.user_message == (
        "Wiimm's tool changed more than the textures in course_model.brres; nothing was changed."
    )
    assert error.hint == TOOL_HINT
    assert archive.read_bytes() == old


@pytest.mark.parametrize(
    "fake",
    [FakeWszst(stale=True), FakeWszst(alter="road"), FakeWszst(alter="water")],
    ids=["the old texture put back", "another texture changed", "the new texture changed"],
)
def test_a_rebuild_whose_textures_are_not_as_asked_is_refused(
    monkeypatch: pytest.MonkeyPatch, archive: Path, new_water: Path, fake: FakeWszst
) -> None:
    """Each swapped texture must be what its TEX0 file says, every other one as it was."""
    use(monkeypatch, fake)
    old = archive.read_bytes()
    error = outcome(lambda: wiimm_brres.replace_textures(archive, {"water": new_water}))
    assert isinstance(error, TextureSwapError), error
    assert error.user_message == (
        "Wiimm's tool did not rebuild the textures of course_model.brres as asked; nothing was "
        "changed."
    )
    assert error.hint == TOOL_HINT
    assert archive.read_bytes() == old
