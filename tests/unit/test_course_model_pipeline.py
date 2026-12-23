"""P7-T05a3: the course model's pipeline run (``course_model.make_course_model``) with a
fake backend that writes archives built by ``brres_build``; the real tools run in
``tests/integration/test_course_model_real.py``."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import pytest
from brres_build import Lay, Mat, Mdl, Tex, build
from PIL import Image

from ctstudio.core.errors import Cancelled
from ctstudio.core.formats.brres import BrresReadError, ModelInfo, read_brres, read_model
from ctstudio.core.pipelines.brres_backend import (
    BackendId,
    CommandFile,
    ImportOptions,
    MaterialSettings,
    TextureSpec,
)
from ctstudio.core.pipelines.course_model import (
    CourseModelInput,
    CourseModelResult,
    ModelNote,
    make_course_model,
)
from ctstudio.core.project.manifest import MaterialOverride, TextureOverride
from ctstudio.core.textures.analyze import TextureAnalysis, TextureReadError

DAE = """<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<library_images>
<image id="road-img"><init_from>road.png</init_from></image>
<image id="glass-img"><init_from>glass.png</init_from></image>
<image id="fence-img"><init_from>fence.jpg</init_from></image>
</library_images>
<library_effects>
<effect id="road-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>road-img</init_from></surface></newparam></profile_COMMON></effect>
<effect id="glass-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>glass-img</init_from></surface></newparam></profile_COMMON></effect>
<effect id="fence-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>fence-img</init_from></surface></newparam></profile_COMMON></effect>
</library_effects>
<library_materials>
<material id="Road" name="Road"><instance_effect url="#road-fx"/></material>
<material id="Glass" name="Glass"><instance_effect url="#glass-fx"/></material>
<material id="Fence" name="Fence"><instance_effect url="#fence-fx"/></material>
</library_materials>
</COLLADA>
"""
CMPR = 14
MATERIALS = (
    Mat("Road", layers=(Lay("road"),)),
    Mat("Glass", layers=(Lay("glass"),)),
    Mat("Fence", layers=(Lay("fence"),)),
)
# as imported with the recommended mipmaps: 64 px opaque pictures get CMPR and 3
TEXTURES = (Tex("road", format=CMPR, images=4), Tex("glass", format=CMPR, images=4))
ARCHIVE, AT = build([Mdl("course", MATERIALS)], [*TEXTURES, Tex("fence", format=CMPR, images=4)])


def seen(alpha: str = "none") -> TextureAnalysis:
    return TextureAnalysis(64, 64, alpha, False, False)  # pyright: ignore[reportArgumentType]


def no_calls() -> list[tuple[str, object]]:
    return []


def no_names() -> list[str]:
    return []


@dataclass
class FakeBackend:
    """Writes ``archive`` on import (and a backup beside it, as the real ones do), records
    every call. The import reports what ``reported`` holds (a tool does not read back what
    it wrote, so only the pipeline's own check sees damage)."""

    archive: bytes = ARCHIVE
    reported: bytes | None = None  # None: ``archive``
    id: BackendId = "rszst"
    calls: list[tuple[str, object]] = field(default_factory=no_calls)
    presets: list[str] = field(default_factory=no_names)
    fail: Callable[[], None] | None = None

    def import_model(
        self, src: Path, dest: Path, model_name: str, options: ImportOptions
    ) -> ModelInfo:
        self.calls.append(("import", (src, model_name, options)))
        if options.material_state is not None:
            self.presets += sorted(p.name for p in options.material_state.iterdir())
        if self.fail is not None:
            self.fail()
        dest.write_bytes(self.archive)
        dest.with_name(dest.name + ".bak").write_bytes(b"an older model")
        return read_brres(self.reported or self.archive, dest.name)

    def inspect(self, brres: Path) -> ModelInfo:
        return read_model(brres)

    def apply_material_settings(
        self, brres: Path, settings: Sequence[MaterialSettings]
    ) -> ModelInfo:
        self.calls.append(("materials", tuple(settings)))
        return read_model(brres)

    def set_texture_formats(self, brres: Path, specs: Sequence[TextureSpec]) -> ModelInfo:
        self.calls.append(("textures", tuple(specs)))
        return read_model(brres)

    def run_material_commands(self, brres: Path, commands: CommandFile) -> ModelInfo:
        self.calls.append(("commands", commands))
        return read_model(brres)

    def capture_material_state(self, brres: Path, dest_dir: Path) -> tuple[Path, ...]:
        raise AssertionError("the pipeline never captures")

    def optimize(self, brres: Path) -> ModelInfo:
        raise AssertionError("the pipeline does not optimise yet (P7-T05d2)")


def export(tmp_path: Path) -> CourseModelInput:
    folder = tmp_path / "exports"
    folder.mkdir()
    (folder / "course.dae").write_bytes(DAE.encode())
    pictures: list[Path] = []
    for name, kind in (("road.png", "PNG"), ("glass.png", "PNG"), ("fence.jpg", "JPEG")):
        Image.new("RGB", (64, 64), (90, 90, 90)).save(folder / name, kind)
        pictures.append(folder / name)
    analyses = {"road.png": seen(), "glass.png": seen(), "fence.jpg": seen()}
    return CourseModelInput(folder / "course.dae", tuple(pictures), analyses, {}, {})


def run(tmp_path: Path, given: CourseModelInput, backend: FakeBackend) -> CourseModelResult:
    stage = tmp_path / "stage"
    stage.mkdir(exist_ok=True)
    return make_course_model(backend, given, tmp_path / "work", stage / "course_model.brres")


def test_a_course_as_recommended_is_imported_checked_and_staged(tmp_path: Path) -> None:
    given = export(tmp_path)
    backend = FakeBackend()
    result = run(tmp_path, given, backend)
    work = tmp_path / "work"
    assert backend.calls == [
        ("import", (work / "export" / "course.dae", "course", ImportOptions(4, 8, None)))
    ]
    assert result.brres == tmp_path / "stage" / "course_model.brres"
    assert result.brres.read_bytes() == ARCHIVE
    assert result.info == read_model(result.brres)
    assert sorted(p.name for p in (tmp_path / "stage").iterdir()) == ["course_model.brres"]
    assert not (work / "course_model.brres").exists()  # moved, not copied
    assert [n.code for n in result.notes] == ["picture_converted"]  # fence.jpg became a PNG


def test_overrides_reach_the_textures_and_the_materials(tmp_path: Path) -> None:
    given = export(tmp_path)
    textures = {"fence.jpg": TextureOverride(format="IA8", mipmaps=0)}
    materials = {"Glass": MaterialOverride(transparency="translucent", cull="none")}
    backend = FakeBackend()
    run(
        tmp_path,
        CourseModelInput(given.dae, given.pictures, given.analyses, textures, materials),
        backend,
    )
    work = tmp_path / "work"
    assert backend.calls[1:] == [
        ("textures", (TextureSpec("fence", "IA8", 0, work / "export" / "fence.png"),)),
        ("materials", (MaterialSettings("course", "Glass", translucent=True, cull="none"),)),
    ]


def test_captured_edits_are_passed_and_win(tmp_path: Path) -> None:
    given = export(tmp_path)
    captured = tmp_path / "captured"
    captured.mkdir()
    (captured / "Glass.rspreset").write_bytes(b"preset")
    (captured / "Glass.rspreset.20261220-101500.bak").write_bytes(b"older preset")
    textures = {"glass.png": TextureOverride(format="RGB5A3")}
    materials = {"Glass": MaterialOverride(transparency="translucent")}
    backend = FakeBackend()
    result = run(
        tmp_path,
        CourseModelInput(given.dae, given.pictures, given.analyses, textures, materials, captured),
        backend,
    )
    presets = tmp_path / "work" / "presets"
    assert backend.calls == [
        (
            "import",
            (tmp_path / "work" / "export" / "course.dae", "course", ImportOptions(4, 8, presets)),
        )
    ]
    assert backend.presets == ["Glass.rspreset"]
    assert (  # its own transparency setting is skipped, and the note says how to use it
        ModelNote(
            "material_kept",
            "Glass: kept your BrawlCrate edits, so your settings for it (transparency) were "
            "not used. To use them instead, forget those edits "
            "(Project → Course materials…, "
            "or ctstudio forget --material "
            "Glass).",
        )
        in result.notes
    )
    assert (
        ModelNote("texture_captured", "glass.png: kept as your BrawlCrate edits left it.")
        in result.notes
    )


def test_no_captured_folder_or_an_empty_one_passes_none(tmp_path: Path) -> None:
    given = export(tmp_path)
    (tmp_path / "captured").mkdir()
    (tmp_path / "captured" / "Glass.rspreset.1.bak").write_bytes(b"only a backup")
    backend = FakeBackend()
    run(
        tmp_path,
        CourseModelInput(given.dae, given.pictures, given.analyses, {}, {}, tmp_path / "captured"),
        backend,
    )
    no_presets = ImportOptions(4, 8, None)
    assert backend.calls[0][1] == (
        tmp_path / "work" / "export" / "course.dae",
        "course",
        no_presets,
    )
    assert not (tmp_path / "work" / "presets").exists()


def half(data: bytes) -> bytes:
    return data[: len(data) // 2]


def not_tex0(data: bytes) -> bytes:
    return data[: AT["tex:road"]] + b"PLT0" + data[AT["tex:road"] + 4 :]


@pytest.mark.parametrize(
    ("damage", "reason"),
    [
        (half, "it is cut short (576 of 1152 bytes)."),
        (not_tex0, "texture 'road' is not a TEX0 texture."),
    ],
)
def test_a_damaged_model_is_refused_with_the_reader_s_message(
    tmp_path: Path, damage: Callable[[bytes], bytes], reason: str
) -> None:
    given = export(tmp_path)
    with pytest.raises(BrresReadError) as refused:
        run(tmp_path, given, FakeBackend(archive=damage(ARCHIVE), reported=ARCHIVE))
    assert reason in str(refused.value)
    assert list((tmp_path / "stage").iterdir()) == []


def test_cancel_passes_through_and_stages_nothing(tmp_path: Path) -> None:
    def cancelled() -> None:
        raise Cancelled("Import")

    with pytest.raises(Cancelled):
        run(tmp_path, export(tmp_path), FakeBackend(fail=cancelled))
    assert list((tmp_path / "stage").iterdir()) == []


def test_material_notes_say_what_was_not_applied(tmp_path: Path) -> None:
    given = export(tmp_path)
    materials = (Mat("Road", layers=(Lay("road"),)), Mat("Fence", layers=(Lay("fence"),)))
    archive, _at = build(
        [Mdl("course", materials)], [*TEXTURES, Tex("fence", format=CMPR, images=4)]
    )
    wanted = {"Glass": MaterialOverride(cull="none")}
    result = run(
        tmp_path,
        CourseModelInput(given.dae, given.pictures, given.analyses, {}, wanted),
        FakeBackend(archive=archive),
    )
    assert (
        ModelNote(
            "material_absent",
            "Glass: this material is not in the built model, so its settings were not used.",
        )
        in result.notes
    )


def test_a_picture_the_analysis_could_not_read_has_no_alpha(tmp_path: Path) -> None:
    given = export(tmp_path)
    failed = TextureReadError(given.pictures[1], "Could not read it.", "Try again.", "")
    analyses = {**given.analyses, "glass.png": failed}
    backend = FakeBackend()
    result = run(tmp_path, CourseModelInput(given.dae, given.pictures, analyses, {}, {}), backend)
    assert (
        "texture_unanalysed",
        "glass.png could not be looked at; its texture keeps the format the import gave it.",
    ) in [(n.code, n.text) for n in result.notes]


def test_clamped_and_see_through_pictures_follow_the_materials(tmp_path: Path) -> None:
    """A clamped material's texture needs no mipmaps (``picture_tiling``); a picture with
    see-through pixels makes its material see-through (the analyses' alpha)."""
    given = export(tmp_path)
    analyses = {**given.analyses, "glass.png": seen("translucent")}
    clamped = {"Road": MaterialOverride(wrap_u="clamp", wrap_v="clamp")}
    backend = FakeBackend()
    run(tmp_path, CourseModelInput(given.dae, given.pictures, analyses, {}, clamped), backend)
    calls = dict(backend.calls)
    specs = cast("tuple[TextureSpec, ...]", calls.get("textures", ()))
    assert [s.mipmaps for s in specs if s.name == "road"] == [0]
    settings = cast("tuple[MaterialSettings, ...]", calls.get("materials", ()))
    assert MaterialSettings("course", "Glass", translucent=True) in settings
