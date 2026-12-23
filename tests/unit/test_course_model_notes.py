"""P7-T05a3: the course model run's notes on material settings it could not apply."""

from __future__ import annotations

import argparse
import shlex
import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest
from brres_build import Lay, Mat, Mdl, Tex, build
from PIL import Image
from test_course_model_pipeline import ARCHIVE, CMPR, FakeBackend, export, run, seen

from ctstudio.cli import forget as cli_forget
from ctstudio.core.formats.brres import ModelInfo
from ctstudio.core.pipelines.brres_backend import (
    BackendUnsupported,
    CommandFile,
    MaterialSettings,
    TextureSpec,
)
from ctstudio.core.pipelines.course_model import (
    CourseModelInput,
    CourseModelResult,
    ModelNote,
    forget_command,
)
from ctstudio.core.project.manifest import MaterialOverride, TextureOverride

DAE = """<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<library_images>
<image id="a-img"><init_from>road.png</init_from></image>
<image id="b-img"><init_from>12.png</init_from></image>
</library_images>
<library_effects>
<effect id="a-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>a-img</init_from></surface></newparam></profile_COMMON></effect>
<effect id="b-fx"><profile_COMMON><newparam sid="s"><surface type="2D">
<init_from>b-img</init_from></surface></newparam><newparam sid="t"><surface type="2D">
<init_from>a-img</init_from></surface></newparam></profile_COMMON></effect>
</library_effects>
<library_materials>
<material id="{a_id}" name="{a}"><instance_effect url="#a-fx"/></material>
<material id="Numbered" name="Numbered"><instance_effect url="#b-fx"/></material>
</library_materials>
</COLLADA>
"""


def outcome(call: Callable[[], CourseModelResult]) -> CourseModelResult | Exception:
    try:
        return call()
    except Exception as exc:
        return exc


def course(tmp_path: Path, name: str, wanted: dict[str, MaterialOverride]) -> list[ModelNote]:
    folder = tmp_path / "exports"
    folder.mkdir()
    safe = name.replace(" ", "_")
    (folder / "course.dae").write_bytes(DAE.format(a=name, a_id=safe).encode())
    for picture in ("road.png", "12.png"):
        Image.new("RGB", (64, 64)).save(folder / picture)
    materials = (Mat(name, layers=(Lay("road"),)), Mat("Numbered", layers=(Lay("12"), Lay("road"))))
    textures = (Tex("road", format=CMPR, images=4), Tex("12", format=CMPR, images=4))
    archive, _at = build([Mdl("course", materials)], textures)
    given = CourseModelInput(
        folder / "course.dae",
        (folder / "road.png", folder / "12.png"),
        {"road.png": seen(), "12.png": seen()},
        {},
        wanted,
    )
    backend = FakeBackend(archive=archive)
    notes = run(tmp_path, given, backend).notes
    assert [call for call, _ in backend.calls] == ["import"]  # nothing ABMatt could do
    return [n for n in notes if n.code.startswith("material")]


def test_a_material_name_abmatt_cannot_write(tmp_path: Path) -> None:
    notes = course(tmp_path, "Big Road", {"Big Road": MaterialOverride(cull="none")})
    assert notes == [
        ModelNote(
            "material_unnamable",
            "Big Road: its settings were not applied: the name has spaces or accents. Rename "
            "it in Blender (letters, digits and _), then build again.",
        )
    ]


def test_a_picture_name_abmatt_cannot_write_stops_a_wrap(tmp_path: Path) -> None:
    notes = course(tmp_path, "Road", {"Numbered": MaterialOverride(wrap_u="clamp")})
    assert notes == [
        ModelNote(
            "material_unnamable",
            "Numbered: its wrap setting was not applied: ABMatt cannot name the picture 12.png "
            "(spaces, accents, or only a number). Rename the picture in Blender (letters, "
            "digits and _), then build again.",
        )
    ]


def test_a_name_that_stops_abmatt_opening_the_model(tmp_path: Path) -> None:
    notes = course(tmp_path, "Straße", {"Numbered": MaterialOverride(cull="none")})
    assert notes == [
        ModelNote(
            "material_blocking",
            "No material settings were applied: ABMatt cannot open a model with a material "
            "named with letters outside A-Z (Straße). Rename it in Blender (letters, digits "
            "and _), then build again.",
        )
    ]


@dataclass
class NoAbmatt(FakeBackend):
    """The rszst backend without ABMatt: material settings are refused, textures work."""

    def apply_material_settings(
        self, brres: Path, settings: Sequence[MaterialSettings]
    ) -> ModelInfo:
        self.calls.append(("materials", tuple(settings)))
        raise BackendUnsupported("rszst", "apply_material_settings", hint="Set up ABMatt.")


def test_without_abmatt_the_model_is_built_without_material_settings(tmp_path: Path) -> None:
    given = export(tmp_path)
    wanted = {"Glass": MaterialOverride(cull="none")}
    textures = {"road.png": TextureOverride(format="IA8")}
    backend = NoAbmatt()
    given = CourseModelInput(given.dae, given.pictures, given.analyses, textures, wanted)
    result = outcome(lambda: run(tmp_path, given, backend))
    assert isinstance(result, CourseModelResult), result
    assert [call for call, _ in backend.calls] == ["import", "textures", "materials"]
    assert result.brres.read_bytes() == ARCHIVE
    assert [n for n in result.notes if n.code == "material_tool_missing"] == [
        ModelNote(
            "material_tool_missing",
            "Material settings were not applied (Glass): The RiiStudio CLI model backend cannot "
            "change material settings (translucency and cull mode). Set up ABMatt.",
        )
    ]


@dataclass
class NoTextureTools(FakeBackend):
    def set_texture_formats(self, brres: Path, specs: Sequence[TextureSpec]) -> ModelInfo:
        raise BackendUnsupported("rszst", "set_texture_formats", hint="Set up Wiimm's tools.")

    def run_material_commands(self, brres: Path, commands: CommandFile) -> ModelInfo:
        raise AssertionError("these runs have no command file")

    def apply_material_settings(
        self, brres: Path, settings: Sequence[MaterialSettings]
    ) -> ModelInfo:
        raise BackendUnsupported("rszst", "set_texture_formats", hint="Set up Wiimm's tools.")


def test_only_missing_material_tools_are_built_around(tmp_path: Path) -> None:
    given = export(tmp_path)
    wanted = {"Glass": MaterialOverride(cull="none")}
    textures = {"road.png": TextureOverride(format="IA8")}
    for chosen, changed in (({}, wanted), (textures, {})):
        with pytest.raises(BackendUnsupported):
            run(
                tmp_path,
                CourseModelInput(given.dae, given.pictures, given.analyses, chosen, changed),
                NoTextureTools(),
            )
        assert list((tmp_path / "stage").iterdir()) == []
        shutil.rmtree(tmp_path / "work")


def test_edits_kept_for_a_material_the_model_no_longer_has(tmp_path: Path) -> None:
    given = export(tmp_path)
    captured = tmp_path / "captured"
    captured.mkdir()
    for name in ("Glass", "Old"):
        (captured / f"{name}.rspreset").write_bytes(b"preset")
    result = run(
        tmp_path,
        CourseModelInput(given.dae, given.pictures, given.analyses, {}, {}, captured),
        FakeBackend(),
    )
    assert [n for n in result.notes if n.code == "material_orphan"] == [
        ModelNote(
            "material_orphan",
            "Your BrawlCrate edits for material Old were kept but not used: the model has no "
            "material of that name now. Give it that name again in Blender, or forget those "
            "edits (Project → Course materials…, or ctstudio forget --material Old).",
        )
    ]


def test_a_kept_material_names_each_setting_of_yours_it_skipped(tmp_path: Path) -> None:
    given = export(tmp_path)
    captured = tmp_path / "captured"
    captured.mkdir()
    (captured / "Glass.rspreset").write_bytes(b"preset")
    for override, skipped in (
        (MaterialOverride(cull="none"), "which faces are drawn"),
        (MaterialOverride(wrap_v="clamp"), "texture wrap"),
        (
            MaterialOverride(transparency="opaque", cull="back", wrap_u="mirror"),
            "transparency, which faces are drawn, texture wrap",
        ),
    ):
        result = run(
            tmp_path,
            CourseModelInput(
                given.dae, given.pictures, given.analyses, {}, {"Glass": override}, captured
            ),
            FakeBackend(),
        )
        assert [n.text for n in result.notes if n.code == "material_kept"] == [
            f"Glass: kept your BrawlCrate edits, so your settings for it ({skipped}) were not "
            "used. To use them instead, forget those edits "
            "(Project → Course materials…, "
            "or ctstudio forget --material Glass)."
        ]
        shutil.rmtree(tmp_path / "work", ignore_errors=True)
        shutil.rmtree(tmp_path / "stage", ignore_errors=True)


def test_under_the_id_naming_the_command_names_the_kept_file(tmp_path: Path) -> None:
    """A backend naming materials by id keeps "Road Main"'s edits as Road_Main.rspreset."""
    folder = tmp_path / "exports"
    folder.mkdir()
    (folder / "course.dae").write_bytes(DAE.format(a="Road Main", a_id="Road_Main").encode())
    for picture in ("road.png", "12.png"):
        Image.new("RGB", (64, 64)).save(folder / picture)
    materials = (
        Mat("Road_Main", layers=(Lay("road"),)),
        Mat("Numbered", layers=(Lay("12"), Lay("road"))),
    )
    archive, _at = build(
        [Mdl("course", materials)],
        (Tex("road", format=CMPR, images=4), Tex("12", format=CMPR, images=4)),
    )
    captured = tmp_path / "captured"
    captured.mkdir()
    (captured / "Road_Main.rspreset").write_bytes(b"preset")
    given = CourseModelInput(
        folder / "course.dae",
        (folder / "road.png", folder / "12.png"),
        {"road.png": seen(), "12.png": seen()},
        {},
        {"Road Main": MaterialOverride(cull="none")},
        captured,
    )
    notes = run(tmp_path, given, FakeBackend(archive=archive, id="abmatt")).notes
    assert [n.text for n in notes if n.code == "material_kept"] == [
        "Road Main: kept your BrawlCrate edits, so your settings for it (which faces are drawn) "
        "were not used. To use them instead, forget those edits "
        "(Project → Course materials…, "
        "or ctstudio forget --material "
        "Road_Main)."
    ]


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("road_1", "ctstudio forget --material road_1"),
        ("Pistë-2.b", "ctstudio forget --material Pistë-2.b"),
        ("Road Main", 'ctstudio forget --material "Road Main"'),
        ("a&b", 'ctstudio forget --material "a&b"'),
        ("it's (old)", 'ctstudio forget --material "it\'s (old)"'),
    ],
)
def test_the_forget_command_quotes_a_name_the_shell_would_split(name: str, shown: str) -> None:
    assert forget_command(name) == shown
    words = shlex.split(shown)  # what a shell hands the command
    assert words[:2] == ["ctstudio", "forget"]
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command")
    cli_forget.add_parser(commands)
    assert parser.parse_args(words[1:]).material == [name]


@pytest.mark.parametrize("name", ['a"b', "$x", "x`y", "a%PATH%b", "-x", "wow!", "a\\b", "a\tb", ""])
def test_a_name_no_shell_takes_safely_is_not_printed(name: str) -> None:
    assert forget_command(name) == "ctstudio forget --material with the name CAPTURED.txt lists"
