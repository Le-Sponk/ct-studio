"""P7-T06b1: the project's ABMatt command file runs on the course model after CT Studio's own
material settings.

The file is ``[components.course_model] post_import_commands`` when it names one, else
``overrides/course_model.abmatt`` when that is there; a named file that is missing or not
UTF-8 text stops the step. ABMatt runs it all or nothing (measured): its own sentence about
the failing line is said, a UTF-8 byte-order mark is dropped, and the model is replaced only
when ABMatt wrote something new. Without ABMatt the build stops (the file was asked for).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import pytest
from blender_export_fake import changed
from custom_wine_helpers import outcome
from test_course_model_pipeline import ARCHIVE, FakeBackend, export, run
from test_course_model_step import context, exported

from ctstudio.core.build.course_model_step import COMMANDS, command_file, course_model_step
from ctstudio.core.build.node import Node, StepFailed
from ctstudio.core.pipelines import abmatt_backend, material_settings, rszst_backend
from ctstudio.core.pipelines.backends import make_backend
from ctstudio.core.pipelines.brres_backend import (
    BackendId,
    BackendUnsupported,
    BrresBackend,
    CommandFile,
)
from ctstudio.core.pipelines.course_model import CourseModelInput
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.tools import abmatt_commands
from ctstudio.core.tools.abmatt import AbmattError
from ctstudio.core.tools.abmatt_commands import CommandFileError, run_command_file
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import ToolRun

pytestmark = pytest.mark.timeout(60)
LINE = "set material xlu:true for road"
NO_ITEMS = f"RuntimeError: No items found in selection! ({LINE})"


def no_texts() -> list[str]:
    return []


@dataclass
class FakeAbmatt:
    """Stands in for ``AbmattRunner``: records the command text, then writes ``writes`` into
    the staged model (None: leaves it) or fails with ``failure`` in ABMatt's report."""

    writes: bytes | None = b"edited model"
    failure: str | None = None
    texts: list[str] = field(default_factory=no_texts)
    args: list[str] = field(default_factory=no_texts)

    def run(self, work: Path, source: Path, args: list[str]) -> ToolRun:
        self.args[:] = args
        self.texts.append((work / "commands.txt").read_bytes().decode("utf-8"))
        if self.failure is not None:
            raise AbmattError(source, "abmatt exited 1", exit_code=1, details=self.failure)
        if self.writes is not None:
            (work / "in.brres").write_bytes(self.writes)
        return ToolRun(0, "", "")


@pytest.fixture
def abmatt(monkeypatch: pytest.MonkeyPatch) -> FakeAbmatt:
    fake = FakeAbmatt()

    def made(*_args: object) -> FakeAbmatt:
        return fake

    monkeypatch.setattr(abmatt_commands, "runner", made)
    return fake


def model(tmp_path: Path) -> Path:
    path = tmp_path / "course_model.brres"
    path.write_bytes(b"built model")
    return path


def test_the_file_runs_without_a_byte_order_mark(tmp_path: Path, abmatt: FakeAbmatt) -> None:
    path = model(tmp_path)
    ran = outcome(lambda: run_command_file(path, f"\ufeff# mine\r\n{LINE}\r\n", "c.abmatt"))
    assert ran is True
    assert abmatt.texts == [f"# mine\r\n{LINE}\r\n"]
    assert abmatt.args == ["-b", "in.brres", "-f", "commands.txt", "-o"]
    assert path.read_bytes() == b"edited model"


def test_a_file_that_changes_nothing_leaves_the_model(tmp_path: Path, abmatt: FakeAbmatt) -> None:
    path = model(tmp_path)
    abmatt.writes = None
    assert outcome(lambda: run_command_file(path, LINE, "c.abmatt")) is False
    assert path.read_bytes() == b"built model"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["course_model.brres"], "no backup"


@pytest.mark.parametrize(
    ("report", "reason"),
    [
        (f"ERROR: Traceback\n  File x\n{NO_ITEMS}\n", f"No items found in selection! ({LINE})"),
        (
            "abmatt.command.ParsingException: Failed to parse: 'frob x' Unknown command 'frob'\n"
            "[5400] Failed to execute script __main__\n",
            "Failed to parse: 'frob x' Unknown command 'frob'",
        ),
        (
            'abmatt.command.NoSuchFile: No such file "road.png"\n',
            'No such file "road.png"',
        ),
        ("No texture matching road\n", "No texture matching road"),
        (
            "something else went wrong\n",
            "ABMatt stopped without saying which line was wrong (the details show its output)",
        ),
    ],
)
def test_a_failing_file_says_abmatt_s_reason_and_changes_nothing(
    tmp_path: Path, abmatt: FakeAbmatt, report: str, reason: str
) -> None:
    path = model(tmp_path)
    abmatt.failure = report
    failed = outcome(lambda: run_command_file(path, LINE, "overrides/course_model.abmatt"))
    assert isinstance(failed, CommandFileError), failed
    assert failed.user_message == (
        f"Your ABMatt command file overrides/course_model.abmatt could not be run: {reason}"
    )
    assert failed.hint == "Fix that line in the file, then build again."
    assert failed.details == report
    assert path.read_bytes() == b"built model"


@pytest.mark.parametrize(
    ("text", "number", "line"),
    [
        (f"{LINE}\nsave as C:/elsewhere/copy.brres\n", 2, "save as C:/elsewhere/copy.brres"),
        ("# not in file other.brres, a comment\n\nSave\n", 3, "Save"),
        ("convert course.dae to out.brres\n", 1, "convert course.dae to out.brres"),
        (f"\ufeffload extra.txt\n{LINE}\n", 1, "load extra.txt"),
        ("  -b other.brres\n", 1, "-b other.brres"),
        (
            "set material xlu:true for water in file other.brres\n",
            1,
            "set material xlu:true for water in file other.brres",
        ),
    ],
)
def test_a_line_working_with_another_file_is_refused_before_abmatt(
    tmp_path: Path, abmatt: FakeAbmatt, text: str, number: int, line: str
) -> None:
    path = model(tmp_path)
    failed = outcome(lambda: run_command_file(path, text, "c.abmatt"))
    assert isinstance(failed, CommandFileError), failed
    assert failed.user_message == (
        f"Your ABMatt command file c.abmatt could not be run: line {number} ({line}) works with "
        "another file; CT Studio opens and saves the course model itself, so remove that line"
    )
    assert abmatt.texts == [], "ABMatt never ran"
    assert path.read_bytes() == b"built model"


def test_names_that_only_contain_those_words_are_fine(tmp_path: Path, abmatt: FakeAbmatt) -> None:
    path = model(tmp_path)
    text = (
        "set material xlu:true for saved_road\nset material xlu:true for unloaded\n"
        "set material xlu:true for water  # keep it in file\n"
    )
    assert outcome(lambda: run_command_file(path, text, "c.abmatt")) is True
    assert abmatt.texts == [text]


def tool(name: str) -> ToolLocation:
    return ToolLocation(Path(f"C:/tools/{name}.exe"), "1", "path", "direct")


def test_without_abmatt_the_command_file_stops_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[object, ...]] = []

    def ran(*args: object, **kwargs: object) -> bool:
        seen.append((*args, kwargs["executable"], kwargs["wimgt"]))
        return True

    monkeypatch.setattr(material_settings, "run_command_file", ran)
    commands = CommandFile(LINE, "c.abmatt")
    path = model(tmp_path)
    for tools in ({"rszst": tool("rszst")}, {"abmatt": tool("abmatt")}):
        missing = outcome(
            lambda t=tools: material_settings.run_commands(
                "rszst", path, commands, t, CancelToken()
            )
        )
        assert isinstance(missing, BackendUnsupported), missing
        assert missing.operation == "run_material_commands"
        assert missing.user_message == (
            "The RiiStudio CLI model backend cannot run your ABMatt command file."
        )
    both = {"abmatt": tool("abmatt"), "wimgt": tool("wimgt")}
    material_settings.run_commands("abmatt", path, commands, both, CancelToken())
    assert seen == [(path, LINE, "c.abmatt", tool("abmatt").path, tool("wimgt").path)]


@pytest.mark.parametrize("made", ["rszst", "abmatt"])
def test_both_backends_run_it_and_read_the_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, made: BackendId
) -> None:
    seen: list[tuple[object, ...]] = []

    def ran(*args: object) -> None:
        seen.append(args)

    module = rszst_backend if made == "rszst" else abmatt_backend
    monkeypatch.setattr(module, "run_commands", ran)
    tools = {name: tool(name) for name in ("rszst", "abmatt", "wimgt")}
    backend = make_backend(made, tools, CancelToken())
    path = tmp_path / "course_model.brres"
    path.write_bytes(ARCHIVE)
    commands = CommandFile(LINE, "c.abmatt")
    info = backend.run_material_commands(path, commands)
    assert [s[:4] for s in seen] == [(made, path, commands, tools)]
    assert [m.name for m in info.models] == ["course"]


def test_the_pipeline_runs_it_last_before_its_own_check(tmp_path: Path) -> None:
    given = export(tmp_path)
    commands = CommandFile(LINE, "c.abmatt")
    backend = FakeBackend()
    run(tmp_path, dataclasses.replace(given, commands=commands), backend)
    assert [c[0] for c in backend.calls][-1] == "commands"
    assert backend.calls[-1] == ("commands", commands)
    alone = FakeBackend()
    run(tmp_path / "again", export_again(tmp_path / "again"), alone)
    assert "commands" not in [c[0] for c in alone.calls], "no file: not run"


def export_again(folder: Path) -> CourseModelInput:
    folder.mkdir()
    return export(folder)


def built_by(root: Path, manifest: Manifest) -> tuple[Node, FakeBackend]:
    fake = FakeBackend(archive=ARCHIVE)

    def backends(
        chosen: BackendId, tools: Mapping[str, ToolLocation], cancel: CancelToken
    ) -> BrresBackend:
        return fake

    return course_model_step(root, manifest, "rszst", ("rszst",), backends=backends), fake


def given_commands(root: Path, manifest: Manifest) -> CommandFile | Exception | None:
    node, fake = built_by(root, manifest)
    result = outcome(lambda: node.run(context(root, manifest)))
    if isinstance(result, Exception):
        return result
    found = [c[1] for c in fake.calls if c[0] == "commands"]
    assert len(found) <= 1 and all(isinstance(f, CommandFile) for f in found)
    return cast(CommandFile, found[0]) if found else None


def named(manifest: Manifest, path: str) -> Manifest:
    return changed(manifest, course_model={"post_import_commands": path})


def test_the_default_file_is_run_when_it_is_there(tmp_path: Path) -> None:
    manifest = exported(tmp_path)
    assert given_commands(tmp_path, manifest) is None, "none there: none run"
    default = tmp_path / COMMANDS
    default.parent.mkdir()
    default.write_text(f"\ufeff{LINE}\n", encoding="utf-8")
    assert command_file(tmp_path, manifest) == default
    found = given_commands(tmp_path, manifest)
    assert found == CommandFile(f"\ufeff{LINE}\n", "overrides/course_model.abmatt")


def test_a_named_file_is_run_instead(tmp_path: Path) -> None:
    manifest = exported(tmp_path)
    (tmp_path / COMMANDS).parent.mkdir()
    (tmp_path / COMMANDS).write_text("# not this one\n", encoding="utf-8")
    (tmp_path / "mine é.txt").write_text(LINE, encoding="utf-8")
    found = given_commands(tmp_path, named(manifest, "mine é.txt"))
    assert found == CommandFile(LINE, "mine é.txt")
    outside = tmp_path.parent / f"{tmp_path.name}-commands.txt"
    outside.write_text(LINE, encoding="utf-8")
    found = given_commands(tmp_path, named(manifest, str(outside)))
    assert found == CommandFile(LINE, str(outside)), "a file elsewhere is shown in full"


def not_utf8(path: Path) -> None:
    path.write_bytes(b"set material \xff for road")


def a_folder(path: Path) -> None:
    path.mkdir()


WRITES: dict[str, tuple[Callable[[Path], None] | None, str]] = {
    "missing": (None, "is not there"),
    "not UTF-8": (not_utf8, "cannot be read (it is not UTF-8 text)"),
    "a folder": (a_folder, "is a folder, not a file"),
}


@pytest.mark.parametrize("case", list(WRITES))
def test_a_named_file_that_cannot_be_used_stops_the_step(tmp_path: Path, case: str) -> None:
    write, problem = WRITES[case]
    manifest = named(exported(tmp_path), "edit.txt")
    if write is not None:
        write(tmp_path / "edit.txt")
    failed = given_commands(tmp_path, manifest)
    assert isinstance(failed, StepFailed), failed
    assert failed.issue.code == "COURSE_MODEL_COMMANDS_UNUSABLE"
    assert failed.issue.message.startswith(f"The ABMatt command file edit.txt {problem}")
    assert failed.issue.message.endswith(", so the course model was not built.")
    assert failed.issue.file == tmp_path / "edit.txt"
    assert not (tmp_path / ".ctstudio" / "stage" / "course_model.brres").exists()
