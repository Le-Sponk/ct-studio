"""P7-T06a: ``[build] extra_wszst_args`` reach ``wszst create``, checked first.

Each argument must be a whole long option name of ``wszst create`` 2.42a (``--name`` or
``--name=value``); those CT Studio sets itself, or that would stop the track file being an
SZS, are refused saying which setting to use. A problem stops the build before any step
runs; the arguments are part of the assemble step's cache key.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Protocol, cast

import pytest
from build_runner_helpers import make_root
from custom_wine_helpers import outcome
from test_build_assemble import RECORDINGS, manifest, no_objects, root, run
from test_build_project import all_manual

from ctstudio.core.build.events import LogLine
from ctstudio.core.build.project_build import BuildPlan, plan_build
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.tools import wszst_options
from ctstudio.core.tools.wszst_extra import HINT, problems

__all__ = ["no_objects", "root"]  # fixtures from test_build_assemble
pytestmark = pytest.mark.timeout(60)


class FakeTools(Protocol):
    """The ``fake_tools_path`` fixture (tests/conftest.py): the fakes' recorded calls."""

    def calls(self) -> list[dict[str, object]]: ...


def creates(fake_tools_path: FakeTools) -> list[list[str]]:
    made: list[list[str]] = []
    for call in fake_tools_path.calls():
        argv = call["argv"]
        assert isinstance(argv, list)
        words = [str(word) for word in cast(list[object], argv)]
        if words[0] == "create":
            made.append(words)
    return made


@pytest.mark.parametrize("system", ["windows", "linux"])
def test_the_option_list_is_wiimms_own(system: str) -> None:
    raw = json.loads((RECORDINGS / f"{system}-options.json").read_text(encoding="utf-8"))
    recorded = {**raw["global"], **raw["commands"]["CREATE"]["options"]}
    for kind in ("none", "required", "optional"):
        names = {name[2:] for name, spec in recorded.items() if spec["arg"] == kind}
        assert set(getattr(wszst_options, kind.upper())) == names, kind


def test_usable_arguments_pass() -> None:
    usable = ["--rm-aiparam", "--align-u8=32", "--pt-dir", "--pt-dir=x", "--mdl=", "--kcl=DROP"]
    assert problems(usable[:4]) == ()
    assert problems(["--kcl=DROP", "--tform-script=a b.txt", "--quiet"]) == ()


@pytest.mark.parametrize(
    ("argument", "says"),
    [
        ("--des", "not a wszst create option CT Studio knows (write its whole name, as `wszst"),
        ("--frobnicate", "not a wszst create option CT Studio knows"),
        ("--xerr", "not a wszst create option CT Studio knows (write its whole name"),
        ("--esc=Z", "CT Studio chooses where"),
        ("--number", "CT Studio chooses where"),
        ("--zero", "CT Studio needs wszst's real exit status"),
        ("--cache=C:/c", "it writes files outside the project's build"),
        ("--cname=x", "it writes files outside the project's build"),
        ("--log-cache=log.txt", "it writes files outside the project's build"),
        ("--const=a\x00b", "it holds a control character"),
        ("--tform-script=a\nb", "it holds a control character"),
        ("-d", "write the option's whole name, starting with --"),
        ("-o", "write the option's whole name, starting with --"),
        ("extra", "is not an option: wszst would read it as another folder to pack"),
        ("-", "is not an option"),
        ("--", "is not an option"),
        ("--dest=x.szs", "CT Studio chooses where the track file is written"),
        ("--DEST=x", "CT Studio chooses where"),
        ("--overwrite", "CT Studio chooses where"),
        ("--chdir=..", "CT Studio chooses where"),
        ("--test", "with it wszst writes no track file"),
        ("--compr=9", "choose the compression in Build settings"),
        ("--no-compress", "choose the compression in Build settings"),
        ("--u8", "CT Studio makes an SZS track file"),
        ("--lzma", "CT Studio makes an SZS track file"),
        ("--auto-add", "turn auto-add on or off in Build settings"),
        ("--autoadd-path=C:/lib", "turn auto-add on or off"),
        ("--json", "it prints information instead of making the track file"),
        ("--align-u8", "--align-u8 needs a value, written --align-u8=value"),
        ("--align-u8=", "--align-u8 needs a value"),
        ("--rm-aiparam=1", "--rm-aiparam takes no value"),
        ("--rm-aiparam=", "--rm-aiparam takes no value"),
    ],
)
def test_each_problem_is_said_plainly(argument: str, says: str) -> None:
    found = problems([argument])
    assert len(found) == 1, found
    [problem] = found
    assert problem.startswith(f'"{argument}"')
    assert says in problem


def test_every_problem_is_listed_in_order() -> None:
    found = problems(["--rm-aiparam", "--dest=x", "-q", "--align-u8=8", "9"])
    assert [p.split(":")[0] for p in found] == ['"--dest=x"', '"-q"', '"9" is not an option']


def test_the_arguments_go_to_wszst_create_before_ct_studios_own(
    fake_tools_path: FakeTools, root: Path
) -> None:
    summary, recorder = run(root, manifest(extra_wszst_args=("--rm-aiparam", "--align-u8=32")))
    assert summary.outcome == "succeeded"
    said = [e.text for e in recorder.events if isinstance(e, LogLine)]
    assert said[0] == "Extra wszst arguments from the project: --rm-aiparam --align-u8=32"
    [argv] = creates(fake_tools_path)
    assert argv[:5] == ["create", "stage", "--rm-aiparam", "--align-u8=32", "--dest"]
    assert argv[6:] == ["--fast"]


def test_changing_them_assembles_again(fake_tools_path: FakeTools, root: Path) -> None:
    run(root, manifest())
    assert run(root, manifest())[0].skipped == ("assemble",), "none: the cache key as before"
    changed = manifest(extra_wszst_args=("--rm-aiparam",))
    assert run(root, changed)[0].ran == ("assemble",)
    assert run(root, changed)[0].skipped == ("assemble",)
    assert len(creates(fake_tools_path)) == 2


def test_a_problem_stops_the_build_before_anything_runs(tmp_path: Path) -> None:
    project = make_root(tmp_path)
    base = all_manual(project)
    wrong = ("--rm-aiparam", "--dest=x.szs", "--des")
    bad = dataclasses.replace(base, build=dataclasses.replace(base.build, extra_wszst_args=wrong))
    raised = outcome(lambda: plan_build(project, bad, "test"))
    assert isinstance(raised, BuildGraphError), raised
    assert raised.args[0] == (
        "Nothing was built: the project's extra wszst arguments cannot be used. "
        '"--dest=x.szs": CT Studio chooses where the track file is written and replaces it '
        'itself; "--des": not a wszst create option CT Studio knows (write its whole name, '
        "as `wszst help create` shows it)."
    )
    assert raised.hint == HINT
    one = outcome(lambda: plan_build(project, bad, "test", only="kcl"))
    assert isinstance(one, BuildPlan), "building one part does not pack: not used"
    assert [n.id for n in one.graph.nodes] == ["stage:kcl"]
