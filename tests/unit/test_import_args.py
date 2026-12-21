"""P7-T06b2: ``[components.course_model] extra_import_args`` reach the model tool's import,
checked first against the tool the build uses.

Measured (``import_args``): RiiStudio CLI takes whole long names, values after ``=`` here,
and silently takes a wrong ``--tint``; ABMatt's ``convert`` takes a few words in any case and
``include``/``exclude`` with names. Options CT Studio sets itself, or that would stop its
material settings finding the materials, are refused with the reason.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import pytest
from blender_export_fake import changed
from custom_wine_helpers import outcome
from test_course_model_pipeline import ARCHIVE, FakeBackend, export, run
from test_course_model_step import context, exported

from ctstudio.core.build.course_model_step import auto_parts, course_model_step
from ctstudio.core.build.node import Node
from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.pipelines import abmatt_backend, rszst_backend
from ctstudio.core.pipelines.backends import make_backend
from ctstudio.core.pipelines.brres_backend import BackendId, BrresBackend, ImportOptions
from ctstudio.core.tools import abmatt, riistudio
from ctstudio.core.tools.abmatt import MaterialInfo
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.import_args import HINT, problems
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import ToolRun

pytestmark = pytest.mark.timeout(60)
UNKNOWN_RSZST = (
    "not a RiiStudio CLI import option CT Studio knows (write its whole name, as "
    "`rszst import-brres --help` shows it)"
)
SETTINGS = "CT Studio's settings for each material would not find them"
SCALE = (
    "the course's collision and positions keep Blender's size, so the road you see would not "
    "match the road you drive on (scale the course in Blender instead)"
)
NAMES = "write the model part names after it, such as {} then course_water,course_fence"


def test_rszst_takes_its_import_options() -> None:
    fine = ["--tint=#ff8800", "--no-tristrip", "--verbose", "--bake-uvs", "--fuse-vertices"]
    assert problems("rszst", fine) == ()
    assert problems("rszst", []) == ()


@pytest.mark.parametrize(
    ("argument", "problem"),
    [
        ("--frobnicate", UNKNOWN_RSZST),
        ("--sca=2", UNKNOWN_RSZST),
        ("--tint", "write a colour as # and six hex digits, such as --tint=#FF8800"),
        ("-s", "write the option's whole name, starting with --"),
        ("2", "not an option (RiiStudio CLI would stop at it)"),
        ("--", "not an option (RiiStudio CLI would stop at it)"),
        ("--scale=2", SCALE),
        ("--brawlbox-scale", SCALE),
        ("--tint=red", "write a colour as # and six hex digits, such as --tint=#FF8800"),
        ("--tint=#FF88001", "write a colour as # and six hex digits, such as --tint=#FF8800"),
        ("--no-tristrip=yes", "--no-tristrip takes no value"),
        ("--model-name=other", "CT Studio names the model itself"),
        ("--preset-path=x", "CT Studio passes your captured BrawlCrate edits itself"),
        ("--mipmaps", "CT Studio sets the mipmaps itself"),
        ("--min-mip=8", "CT Studio sets the mipmaps itself"),
        ("--max-mip=2", "CT Studio sets the mipmaps itself"),
        ("--merge-mats", f"it merges materials, so {SETTINGS}"),
        ("--ai-json", "it is a debugging option that changes the model"),
        ("--help", "it prints help instead of making the model"),
    ],
)
def test_rszst_refuses_with_a_reason(argument: str, problem: str) -> None:
    assert problems("rszst", [argument]) == (f'"{argument}": {problem}',)


def test_an_option_given_twice_is_refused_once() -> None:
    found = problems("rszst", ["--tint=#000000", "--verbose", "--tint=#FFFFFF"])
    assert found == ('"--tint=#FFFFFF": it is given twice',)
    assert problems("abmatt", ["no-uvs", "NO-UVS"]) == ('"NO-UVS": it is given twice',)


def test_a_control_character_is_refused_for_both_tools() -> None:
    for tool in ("rszst", "abmatt"):
        for odd in ("\n", "\x7f", "\x85", "\u2028", "\u2029"):
            assert problems(tool, [f"--verbose{odd}", "no-uvs"]) == (
                f'"--verbose{odd}": it holds a control character',
            )


def test_abmatt_takes_its_convert_words() -> None:
    fine = ["NO-NORMALS", "exclude", "course_water,course_fence", "single-bone", "include", "x"]
    assert problems("abmatt", fine) == ()
    assert problems("abmatt", ["no-colors", "no-uvs"]) == ()


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        (
            ["frobnicate"],
            '"frobnicate": not an ABMatt convert word CT Studio knows (no-normals, '
            "no-colors, single-bone, no-uvs, include, exclude)",
        ),
        (
            ["--scale=2"],
            '"--scale=2": not an ABMatt convert word CT Studio knows (no-normals, '
            "no-colors, single-bone, no-uvs, include, exclude)",
        ),
        (
            ["patch"],
            '"patch": it adds to an existing model; CT Studio makes the course model '
            "new each build",
        ),
        (["--MoonView"], f'"--MoonView": it renames the materials, so {SETTINGS}'),
        (["exclude"], f'"exclude": {NAMES.format("exclude")}'),
        (
            ["include", "no-uvs"],
            f'"include": {NAMES.format("include")}',
        ),
        (
            ["exclude", "-x"],
            f'"exclude": {NAMES.format("exclude")}',
        ),
    ],
)
def test_abmatt_refuses_with_a_reason(arguments: list[str], problem: str) -> None:
    assert problems("abmatt", arguments) == (problem,)


def every_tool(_tool: str) -> bool:
    return True


def planned(root: Path, backend: str, args: tuple[str, ...]) -> object:
    manifest = changed(exported(root), course_model={"backend": backend, "extra_import_args": args})
    make = auto_parts(root, manifest, every_tool)
    return outcome(lambda: list(make(COMPONENT_BY_ID["course_model"], "auto") or ()))


def test_wrong_arguments_stop_the_build_before_any_step(tmp_path: Path) -> None:
    wrong = planned(tmp_path, "rszst", ("--verbose", "no-uvs", "--merge-mats"))
    assert isinstance(wrong, BuildGraphError), wrong
    assert wrong.user_message == (
        "Nothing was built: the project's extra import arguments cannot be used with RiiStudio "
        "CLI, the model tool this build uses. "
        '"no-uvs": not an option (RiiStudio CLI would stop at it); '
        f'"--merge-mats": it merges materials, so {SETTINGS}.'
    )
    assert wrong.hint == HINT
    assert "default" not in wrong.user_message, "a chosen backend needs no explanation"
    other = planned(tmp_path, "abmatt", ("--verbose",))
    assert isinstance(other, BuildGraphError), other
    assert "cannot be used with ABMatt, the model tool" in other.user_message
    chosen = planned(tmp_path, "default", ("no-uvs",))  # every tool found: RiiStudio CLI
    assert isinstance(chosen, BuildGraphError), chosen
    assert chosen.user_message.endswith(
        ' CT Studio chose that tool because backend is "default"; set '
        '[components.course_model] backend to "rszst" or "abmatt" to match these arguments.'
    )
    fine = planned(tmp_path, "abmatt", ("no-uvs",))
    assert isinstance(fine, list), fine
    assert [node.id for node in cast(list[Node], fine)][-1] == "stage:course_model"


def test_the_arguments_are_in_the_key_only_when_given(tmp_path: Path) -> None:
    manifest = exported(tmp_path)
    plain = course_model_step(tmp_path, manifest, "rszst", ("rszst",))
    assert "import_args" not in plain.params, "older cache keys still match"
    given = changed(manifest, course_model={"extra_import_args": ("--no-tristrip",)})
    node = course_model_step(tmp_path, given, "rszst", ("rszst",))
    assert node.params["import_args"] == ["--no-tristrip"]


def test_the_pipeline_gives_them_to_the_import(tmp_path: Path) -> None:
    backend = FakeBackend()
    given = dataclasses.replace(export(tmp_path), import_args=("--scale=2",))
    run(tmp_path, given, backend)
    imports = [c[1] for c in backend.calls if c[0] == "import"]
    assert len(imports) == 1
    options = imports[0][2]  # type: ignore[index]
    assert isinstance(options, ImportOptions) and options.extra_args == ("--scale=2",)


def test_the_step_gives_them_to_the_pipeline(tmp_path: Path) -> None:
    manifest = changed(exported(tmp_path), course_model={"extra_import_args": ("--verbose",)})
    fake = FakeBackend(archive=ARCHIVE)

    def backends(
        chosen: BackendId, tools: Mapping[str, ToolLocation], cancel: CancelToken
    ) -> BrresBackend:
        return fake

    node = course_model_step(tmp_path, manifest, "rszst", ("rszst",), backends=backends)
    outcome(lambda: node.run(context(tmp_path, manifest)))
    imports = [c[1] for c in fake.calls if c[0] == "import"]
    assert [cast(ImportOptions, i[2]).extra_args for i in imports] == [("--verbose",)]  # type: ignore[index]


class Stop(Exception):
    pass


def tool(name: str) -> ToolLocation:
    return ToolLocation(Path(f"C:/tools/{name}.exe"), "1", "path", "direct")


@pytest.mark.parametrize(("made", "keyword"), [("rszst", "extra"), ("abmatt", "flags")])
def test_each_backend_passes_them_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, made: BackendId, keyword: str
) -> None:
    seen: list[object] = []

    def imported(*_args: object, **kwargs: object) -> object:
        seen.append(kwargs[keyword])
        raise Stop

    module, name = (rszst_backend, "import_brres")
    if made == "abmatt":
        module, name = (abmatt_backend, "convert_model")
    monkeypatch.setattr(module, name, imported)
    tools = {n: tool(n) for n in ("rszst", "abmatt", "wimgt")}
    backend = make_backend(made, tools, CancelToken())
    options = ImportOptions(4, 8, None, ("x",))
    dest = tmp_path / "o.brres"
    stopped = outcome(lambda: backend.import_model(tmp_path / "m.dae", dest, "course", options))
    assert isinstance(stopped, Stop), stopped
    assert seen == [("x",)]


def dae(tmp_path: Path) -> Path:
    path = tmp_path / "course.dae"
    path.write_text(
        '<?xml version="1.0"?><COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema">'
        "</COLLADA>",
        encoding="utf-8",
    )
    return path


def test_rszst_gets_them_after_ct_studio_s_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[object] = []

    def fake_run(cmd: list[object], cwd: Path, **_: object) -> ToolRun:
        seen.append(cmd[1:])
        (cwd / "out.brres").write_bytes(b"bres")
        return ToolRun(0, "", "")

    monkeypatch.setattr(riistudio, "run_collecting", fake_run)
    riistudio.import_brres(
        dae(tmp_path),
        tmp_path / "a.brres",
        model_name="c",
        mipmaps=0,
        extra=("--scale=2", "--verbose"),
        executable=tmp_path / "rszst",
    )
    assert seen == [
        [
            "import-brres",
            "model.dae",
            "out.brres",
            "--model-name",
            "c",
            "--max-mip",
            "1",
            "--scale=2",
            "--verbose",
        ],
    ]


def test_abmatt_gets_them_before_its_overwrite_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[list[str]] = []

    @dataclasses.dataclass
    class Runner:
        def run(self, work: Path, source: Path, args: list[str]) -> ToolRun:
            seen.append(args)
            (work / "out.brres").write_bytes(b"bres")
            return ToolRun(0, "", "")

        def info(self, work: Path, source: Path, name: str) -> tuple[MaterialInfo, ...]:
            return (MaterialInfo("course", "road", False, "outside"),)

    def made(*_args: object) -> Runner:
        return Runner()

    monkeypatch.setattr(abmatt, "runner", made)
    dest = tmp_path / "o.brres"
    abmatt.convert_model(dae(tmp_path), dest, model_name="course", flags=("no-uvs",))
    assert seen == [["convert", "course.dae", "to", "out.brres", "no-uvs", "-o"]]


@pytest.mark.parametrize(
    ("details", "reason"),
    [
        (
            "ConvertError: No geometries found to encode!\n",
            "none of the model's parts were left to convert",
        ),
        ("something else\n", "abmatt exited -1"),
    ],
)
def test_a_failed_convert_with_project_words_points_at_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, details: str, reason: str
) -> None:
    class Runner:
        def run(self, work: Path, source: Path, args: list[str]) -> ToolRun:
            raise abmatt.AbmattError(source, "abmatt exited -1", exit_code=-1, details=details)

    def made(*_args: object) -> Runner:
        return Runner()

    monkeypatch.setattr(abmatt, "runner", made)
    source, dest = dae(tmp_path), tmp_path / "o.brres"
    failed = outcome(
        lambda: abmatt.convert_model(source, dest, model_name="course", flags=("include", "road"))
    )
    assert isinstance(failed, abmatt.AbmattError), failed
    assert failed.user_message == f"ABMatt could not convert course.dae: {reason}"
    assert failed.hint is not None and failed.hint.startswith(
        "The project's extra import arguments were given to ABMatt: a name after include or "
        "exclude must be one of the model's parts (such as course_road)."
    )
    assert failed.details == details
    plain = outcome(lambda: abmatt.convert_model(source, dest, model_name="course"))
    assert isinstance(plain, abmatt.AbmattError), plain
    assert plain.hint == "Fix the file named above; the details hold ABMatt's own report."
    assert plain.user_message == "ABMatt could not convert course.dae: abmatt exited -1"
