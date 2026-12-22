"""P7-T06c1: the project's ``[hooks]`` scripts run during full builds, once allowed.

Owner, 2026-12-21: a project's scripts run only after the user allowed them (asked again
when a script changes) and a failing script stops the build. ``post_stage`` runs once every
part is staged and before packing; ``post_build`` once the track file is made and checked;
both in the project folder with TS_PROJECT, TS_STAGE, TS_PROFILE (and TS_OUTPUT after).
"""

from __future__ import annotations

import dataclasses
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest
from build_runner_helpers import make_root
from custom_wine_helpers import outcome
from test_build_project import (
    STAGES,
    Recorder,
    all_manual,
    no_settings,
    packed,
    quiet_validate,
)

from ctstudio.core.build import hooks
from ctstudio.core.build.hook_trust import HookTrust
from ctstudio.core.build.hooks import (
    HookScript,
    HooksNotAllowed,
    command_for,
    hook_scripts,
)
from ctstudio.core.build.node import StepFailed
from ctstudio.core.build.project_build import BuildPlan, build_project, plan_build
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.project.manifest import Hooks, Manifest
from ctstudio.core.tools.process import CancelToken

pytestmark = pytest.mark.timeout(120)
# Each hook writes what it was given, as JSON, beside the project; a non-zero FAIL fails it.
SCRIPT = """import json, os, sys
from pathlib import Path
seen = {k: os.environ.get(k) for k in ("TS_PROJECT", "TS_STAGE", "TS_PROFILE", "TS_OUTPUT")}
seen["cwd"] = os.getcwd()
seen["staged"] = sorted(p.name for p in Path(seen["TS_STAGE"]).iterdir())
out = seen["TS_OUTPUT"]
seen["track"] = Path(out).is_file() if out else None
Path(sys.argv[0]).with_suffix(".json").write_text(json.dumps(seen), encoding="utf-8")
print("hello from", Path(sys.argv[0]).name)
sys.exit(int(os.environ.get("FAIL", "0")))
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return make_root(tmp_path)


FIXTURES = (no_settings, quiet_validate, packed)  # used by name below
BUILDS = pytest.mark.usefixtures("fake_tools_path", *(f.__name__ for f in FIXTURES))


def with_hooks(manifest: Manifest, post_stage: str = "", post_build: str = "") -> Manifest:
    return dataclasses.replace(manifest, hooks=Hooks(post_stage, post_build))


def written(root: Path, name: str, text: str = SCRIPT) -> Path:
    path = root / "hooks" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def trusting(tmp_path: Path, root: Path, manifest: Manifest) -> HookTrust:
    trust = HookTrust(tmp_path / "config" / "hook_trust.json", {})
    trust.allow(root, {s.kind: s.fingerprint for s in hook_scripts(root, manifest)})
    return trust


def test_no_hooks_need_no_trust_and_add_no_step(root: Path) -> None:
    assert hook_scripts(root, all_manual(root)) == ()


def test_a_named_script_that_is_missing_stops_the_build(root: Path) -> None:
    manifest = with_hooks(all_manual(root), post_build="hooks/after.py")
    missing = outcome(lambda: plan_build(root, manifest, "test"))
    assert isinstance(missing, BuildGraphError) and not isinstance(missing, HooksNotAllowed)
    assert missing.user_message == (
        "Nothing was built: the post_build hook script hooks/after.py is not there."
    )
    assert missing.hint == "Fix the [hooks] path in ctstudio.toml, or empty it, then build again."


def test_the_fingerprint_follows_the_kind_the_path_and_the_text(root: Path) -> None:
    written(root, "a.py")
    manifest = with_hooks(all_manual(root), post_stage="hooks/a.py", post_build="hooks/a.py")
    first, second = hook_scripts(root, manifest)
    assert (first.kind, first.shown, first.path) == (
        "post_stage",
        "hooks/a.py",
        root.resolve() / "hooks" / "a.py",
    )
    assert first.fingerprint != second.fingerprint, "the same file for the other hook"
    written(root, "a.py", SCRIPT + "# changed\n")
    assert hook_scripts(root, manifest)[0].fingerprint != first.fingerprint
    outside = root.parent / "elsewhere.py"
    outside.write_text(SCRIPT, encoding="utf-8")
    [far] = hook_scripts(root, with_hooks(all_manual(root), post_stage=str(outside)))
    assert far.shown == str(outside.resolve()), "a script elsewhere is shown in full"


def test_scripts_not_allowed_stop_the_build_before_anything_runs(
    root: Path, tmp_path: Path
) -> None:
    written(root, "a.py")
    written(root, "b.py")
    manifest = with_hooks(all_manual(root), post_stage="hooks/a.py", post_build="hooks/b.py")
    trust = HookTrust(tmp_path / "t.json", {})
    refused = outcome(lambda: plan_build(root, manifest, "test", trust=trust))
    assert isinstance(refused, HooksNotAllowed), refused
    assert refused.user_message == (
        "Nothing was built: this project runs its own scripts during the build (post_stage: "
        "hooks/a.py; post_build: hooks/b.py), and you have not allowed them yet."
    )
    assert refused.hint is not None and "ctstudio build --allow-hooks" in refused.hint
    assert [s.kind for s in refused.scripts] == ["post_stage", "post_build"]
    one = hook_scripts(root, manifest)[0]
    trust.allow(root, {one.kind: one.fingerprint})
    again = outcome(lambda: plan_build(root, manifest, "test", trust=trust))
    assert isinstance(again, HooksNotAllowed) and [s.kind for s in again.scripts] == ["post_build"]
    alone = outcome(lambda: plan_build(root, manifest, "test", only="kcl", trust=trust))
    assert isinstance(alone, BuildPlan) and [n.id for n in alone.graph.nodes] == ["stage:kcl"]


def test_a_changed_script_is_asked_about_again(root: Path, tmp_path: Path) -> None:
    written(root, "a.py")
    manifest = with_hooks(all_manual(root), post_build="hooks/a.py")
    trust = trusting(tmp_path, root, manifest)
    written(root, "a.py", SCRIPT + "print('more')\n")
    assert isinstance(
        outcome(lambda: plan_build(root, manifest, "test", trust=trust)), HooksNotAllowed
    )


def test_the_trust_file_is_the_user_s_and_survives_damage(root: Path, tmp_path: Path) -> None:
    path = tmp_path / "config" / "hook_trust.json"
    assert HookTrust.load(path).projects == {}
    trust = HookTrust.load(path)
    trust.allow(root, {"post_build": "abc"})
    again = HookTrust.load(path)
    assert again.allows(root / ".", "post_build", "abc")
    assert not again.allows(root, "post_stage", "abc")
    assert not again.allows(root.parent, "post_build", "abc")
    assert json.loads(path.read_text(encoding="utf-8"))["format"] == 1
    for damaged in (
        "{not json",
        '{"format": 9, "projects": {"x": {"post_build": "s"}}}',
        "[]",
        '{"format": 1, "projects": []}',
    ):
        path.write_text(damaged, encoding="utf-8")
        assert HookTrust.load(path).projects == {}
    path.write_text(
        '{"format": 1, "projects": {"x": {"post_build": 3, "post_stage": "s"}, "y": 1}}',
        encoding="utf-8",
    )
    assert HookTrust.load(path).projects == {"x": {"post_stage": "s"}}


@BUILDS
def test_allowed_hooks_run_around_packing_with_their_variables(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def python(script: HookScript, **_: object) -> list[str]:
        return [sys.executable, str(script.path)]

    monkeypatch.setattr(hooks, "command_for", python)
    written(root, "pre.py")
    written(root, "post.py")
    manifest = with_hooks(all_manual(root), post_stage="hooks/pre.py", post_build="hooks/post.py")
    trust = trusting(tmp_path, root, manifest)
    plan = plan_build(root, manifest, "release", trust=trust)
    ids = [node.id for node in plan.graph.nodes]
    assert ids == [
        *STAGES,
        "stage:objects",
        "hook:post_stage",
        "assemble",
        "validate",
        "hook:post_build",
    ]
    recorder = Recorder()
    first = build_project(plan, recorder, cancel=CancelToken())
    assert first.outcome == "succeeded", first
    pre = json.loads((root / "hooks" / "pre.json").read_text(encoding="utf-8"))
    post = json.loads((root / "hooks" / "post.json").read_text(encoding="utf-8"))
    stage = root / ".ctstudio" / "stage"
    assert pre["TS_PROJECT"] == str(root) and pre["cwd"] == str(root)
    assert (pre["TS_STAGE"], pre["TS_PROFILE"], pre["TS_OUTPUT"]) == (str(stage), "release", None)
    assert "course.kcl" in pre["staged"]
    track = root / "build" / "castle_course.szs"
    assert (post["TS_OUTPUT"], post["track"]) == (str(track), True)
    log = (root / ".ctstudio" / "hooks" / "post_build.log").read_text(encoding="utf-8")
    assert "exit 0" in log and "hello from post.py" in log
    again = build_project(
        plan_build(root, manifest, "release", trust=trust), Recorder(), cancel=CancelToken()
    )
    assert set(again.ran) == {"hook:post_stage", "assemble", "hook:post_build"}, (
        "hooks run every build"
    )


@BUILDS
def test_a_failing_hook_stops_the_build_with_its_output(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def python(script: HookScript, **_: object) -> list[str]:
        return [sys.executable, str(script.path)]

    monkeypatch.setattr(hooks, "command_for", python)
    monkeypatch.setenv("FAIL", "3")
    written(root, "pre.py")
    manifest = with_hooks(all_manual(root), post_stage="hooks/pre.py")
    plan = plan_build(root, manifest, "test", trust=trusting(tmp_path, root, manifest))
    failed = build_project(plan, Recorder(), cancel=CancelToken())
    assert failed.outcome == "failed" and failed.failed == ("hook:post_stage",)
    assert "assemble" in failed.not_run and not (root / "build" / "castle_course.szs").exists()
    [issue] = [i for i in failed.issues if i.code == "HOOK_FAILED"]
    assert issue.message == (
        "The post_stage hook script hooks/pre.py stopped with exit status 3, so the build stopped."
    )
    assert issue.hint == "Fix the script, then build again; the details show its last output."
    assert issue.file == root.resolve() / "hooks" / "pre.py"
    log = (root / ".ctstudio" / "hooks" / "post_stage.log").read_text(encoding="utf-8")
    assert "exit 3" in log and "hello from pre.py" in log


def script(name: str) -> HookScript:
    return HookScript("post_build", Path("C:/p/hooks") / name, f"hooks/{name}", "x")


def found(*names: str) -> Any:
    def which(name: str) -> str | None:
        return f"/bin/{name}" if name in names else None

    return which


@pytest.mark.parametrize(
    ("name", "windows", "tools", "command"),
    [
        ("a.py", True, ("py", "python"), ["/bin/py", "-3"]),
        ("a.PY", True, ("python",), ["/bin/python"]),
        ("a.py", False, ("python3", "python"), ["/bin/python3"]),
        ("a.py", False, ("python",), ["/bin/python"]),
        (
            "a.ps1",
            True,
            ("powershell", "pwsh"),
            ["/bin/powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"],
        ),
        (
            "a.ps1",
            False,
            ("powershell", "pwsh"),
            ["/bin/pwsh", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"],
        ),
        ("a.sh", False, ("sh",), ["/bin/sh"]),
        ("a.exe", True, (), []),
        ("a.bat", False, (), []),
        ("run", False, (), []),
    ],
)
def test_the_command_follows_the_extension(
    name: str, windows: bool, tools: tuple[str, ...], command: list[str]
) -> None:
    given = script(name)
    assert command_for(given, which=found(*tools), windows=windows) == [*command, str(given.path)]


def test_batch_files_go_to_cmd_on_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMSPEC", "C:/Windows/system32/cmd.exe")
    for name in ("a.bat", "a.CMD"):
        given = script(name)
        assert command_for(given, which=found(), windows=True) == [
            "C:/Windows/system32/cmd.exe", "/c", str(given.path),
        ]  # fmt: skip


@pytest.mark.parametrize(
    ("name", "product"), [("a.py", "Python"), ("a.sh", "sh"), ("a.ps1", "PowerShell")]
)
def test_a_missing_runner_is_said_plainly(name: str, product: str) -> None:
    missing = outcome(lambda: command_for(script(name), which=found(), windows=False))
    assert isinstance(missing, StepFailed), missing
    assert missing.issue.code == "HOOK_NO_RUNNER"
    assert missing.issue.message == (
        f"The post_build hook script hooks/{name} needs {product}, which was not found on "
        "this computer, so the build stopped."
    )
    assert missing.issue.hint == f"Install {product} (so it is on the PATH), then build again."


@pytest.mark.skipif(os.name != "nt", reason="cmd runs .bat files on Windows")
def test_a_real_batch_file_runs_with_cmd(tmp_path: Path) -> None:
    import subprocess

    folder = tmp_path / "Pistë é"
    folder.mkdir()
    bat = folder / "hook one.bat"
    bat.write_text("@echo off\r\necho %TS_PROFILE%> out.txt\r\nexit /b 4\r\n", encoding="utf-8")
    env = {**os.environ, "TS_PROFILE": "test"}
    done = subprocess.run(  # noqa: S603 - the test's own script
        command_for(HookScript("post_build", bat, "x", "y")), cwd=folder, env=env, check=False
    )
    assert done.returncode == 4
    assert (folder / "out.txt").read_text(encoding="utf-8").strip() == "test"


@pytest.mark.skipif(os.name == "nt", reason="sh runs .sh files on Linux")
def test_a_real_shell_script_runs_with_sh(tmp_path: Path) -> None:
    import subprocess

    folder = tmp_path / "Pistë é"
    folder.mkdir()
    sh = folder / "hook one.sh"
    sh.write_text('echo "$TS_PROFILE" > out.txt\nexit 4\n', encoding="utf-8")
    env = {**os.environ, "TS_PROFILE": "test"}
    done = subprocess.run(  # noqa: S603 - the test's own script
        command_for(HookScript("post_build", sh, "x", "y")), cwd=folder, env=env, check=False
    )
    assert done.returncode == 4
    assert (folder / "out.txt").read_text(encoding="utf-8").strip() == "test"


def test_allow_hooks_on_the_command_line_remembers_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from test_cli_build import Builds, summary

    from ctstudio.__main__ import main
    from ctstudio.core.build.events import BuildFinished
    from ctstudio.core.project.project import Project

    users = tmp_path / "users"
    for name in ("WIN_PD_OVERRIDE_LOCAL_APPDATA", "WIN_PD_OVERRIDE_APPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(users / name))
    project = tmp_path / "Pistë 日本"
    Project.create(project, "Pistë", slot="castle_course").close()
    toml = project / "ctstudio.toml"
    text = toml.read_text(encoding="utf-8")
    hooks_table = '[hooks]\npost_build = "hooks/after.py"\n'
    if "[hooks]" in text:
        text = text.replace('post_build = ""', 'post_build = "hooks/after.py"')
    else:
        text += "\n" + hooks_table
    toml.write_text(text, encoding="utf-8")
    written(project, "after.py")
    builds = Builds(monkeypatch)
    builds.events = [BuildFinished(summary(root=project))]
    assert main(["build", str(project)]) == 0, "the stand-in plan does not check"
    assert builds.planned[0]["trust"] is None, "without the flag the plan checks the file"
    assert main(["build", str(project), "--allow-hooks"]) == 0
    trust = builds.planned[1]["trust"]
    assert isinstance(trust, HookTrust)
    with Project.open(project) as opened:
        [one] = hook_scripts(project, opened.manifest)
    assert HookTrust.load().allows(project, "post_build", one.fingerprint), "saved for next time"
    err = capsys.readouterr().err
    assert (
        "Allowed this project's hook scripts as they are now (post_build: hooks/after.py)." in err
    )
