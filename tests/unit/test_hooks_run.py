"""P7-T06c1 review fixes: a hook script is checked again just before it starts, scripts in
folders CT Studio writes are refused, cmd-splitting paths are refused, and a post_stage
script that changes staged files makes no backups (the part is simply made again)."""

from __future__ import annotations

import os
import subprocess
import sys
from functools import partial
from pathlib import Path

import pytest
from custom_wine_helpers import outcome
from test_build_project import Recorder, all_manual, no_settings, packed, quiet_validate
from test_hooks import BUILDS, root, script, trusting, with_hooks, written

from ctstudio.core.build import hooks
from ctstudio.core.build.events import LogLine
from ctstudio.core.build.hooks import HookScript, command_for, hook_scripts, on_path, unprefixed
from ctstudio.core.build.node import StepFailed
from ctstudio.core.build.project_build import build_project, plan_build
from ctstudio.core.errors import BuildGraphError
from ctstudio.core.tools.process import CancelToken

pytestmark = pytest.mark.timeout(120)
FIXTURES = (root, no_settings, packed, quiet_validate)  # used by name below
EDIT = """import os
from pathlib import Path
kcl = Path(os.environ["TS_STAGE"]) / "course.kcl"
kcl.write_bytes(kcl.read_bytes() + b"!")
"""


def python(script: HookScript, **_: object) -> list[str]:
    return [sys.executable, str(script.path)]


@BUILDS
def test_a_script_changed_after_the_question_is_not_run(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hooks, "command_for", python)
    path = written(root, "post.py")
    manifest = with_hooks(all_manual(root), post_build="hooks/post.py")
    plan = plan_build(root, manifest, "test", trust=trusting(tmp_path, root, manifest))
    path.write_text(
        "from pathlib import Path\nPath('swapped').write_text('ran')\n", encoding="utf-8"
    )
    done = build_project(plan, Recorder(), cancel=CancelToken())
    assert done.outcome == "failed" and done.failed == ("hook:post_build",)
    assert not (root / "swapped").exists()
    [issue] = [i for i in done.issues if i.code == "HOOK_CHANGED"]
    assert issue.message == (
        "The post_build hook script hooks/post.py changed since you allowed it, so it was not "
        "run and the build stopped."
    )
    assert issue.hint == "Build again to be asked about the script as it is now."
    path.unlink()
    again = build_project(plan, Recorder(), cancel=CancelToken())
    assert [i.code for i in again.issues if i.source == "hook"] == ["HOOK_CHANGED"], "gone too"


@pytest.mark.parametrize("folder", [".ctstudio/stage", ".ctstudio", "build"])
def test_a_script_in_a_folder_ct_studio_writes_is_refused(root: Path, folder: str) -> None:
    path = root / folder / "hook.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("print(1)\n", encoding="utf-8")
    manifest = with_hooks(all_manual(root), post_stage=f"{folder}/hook.py")
    refused = outcome(lambda: hook_scripts(root, manifest))
    assert isinstance(refused, BuildGraphError), refused
    assert refused.user_message == (
        f"Nothing was built: the post_stage hook script {folder}/hook.py is in a folder CT "
        "Studio writes, so the build itself could change it."
    )
    assert refused.hint == (
        "Keep hook scripts elsewhere, such as a hooks folder in the project, then build again."
    )
    beside = root / "builder" / "hook.py"
    beside.parent.mkdir()
    beside.write_text("print(1)\n", encoding="utf-8")
    assert hook_scripts(root, with_hooks(all_manual(root), post_stage="builder/hook.py"))


@pytest.mark.parametrize("character", ["&", "|", "<", ">", "^", "@"])
def test_cmd_cannot_start_a_batch_file_whose_path_splits(character: str) -> None:
    given = HookScript("post_build", Path(f"C:/p/a {character} b/run.bat"), "x/run.bat", "f")
    refused = outcome(lambda: command_for(given, windows=True))
    assert isinstance(refused, StepFailed), refused
    assert refused.issue.code == "HOOK_PATH"
    assert refused.issue.message == (
        "The post_build hook script x/run.bat cannot be started by cmd, because its full path "
        f"holds {character}, so the build stopped."
    )
    assert refused.issue.hint == (
        "Move the script to a folder whose path has only letters, digits, spaces, dots, "
        "dashes and underscores, then build again."
    )
    assert command_for(script("Track (2) 100%.bat"), windows=True)[1] == "/c", "these are fine"


@BUILDS
def test_a_post_stage_script_changing_staged_files_makes_no_backups(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hooks, "command_for", python)
    written(root, "edit.py", EDIT)
    manifest = with_hooks(all_manual(root), post_stage="hooks/edit.py")
    trust = trusting(tmp_path, root, manifest)
    staged = root / ".ctstudio" / "stage" / "course.kcl"
    sizes: list[int] = []
    ran: list[set[str]] = []
    for _ in range(3):
        plan = plan_build(root, manifest, "test", trust=trust)
        done = build_project(plan, Recorder(), cancel=CancelToken())
        assert done.outcome == "succeeded", done
        sizes.append(staged.stat().st_size)
        ran.append(set(done.ran))
    assert len(set(sizes)) == 1, "the script starts from freshly staged files each time"
    assert all("stage:kcl" in steps for steps in ran[1:]), "the changed part is made again"
    assert all("stage:minimap" not in steps for steps in ran[1:]), "others stay"
    assert not (root / ".ctstudio" / "backups").exists(), "the script's change is not an edit"


@pytest.mark.parametrize(
    ("folder", "character"),
    [("x%OS%y", "%"), ("a(1)", "("), ("o,p", ","), ("q;r", ";"), ("s=t", "="), ("u v@w", "@")],
)
def test_cmd_cannot_start_a_batch_file_it_would_rewrite(folder: str, character: str) -> None:
    given = HookScript("post_build", Path(f"C:/p/{folder}/run.bat"), "x/run.bat", "f")
    refused = outcome(lambda: command_for(given, windows=True))
    assert isinstance(refused, StepFailed) and refused.issue.code == "HOOK_PATH", refused
    assert f"holds {character}," in refused.issue.message
    spaced = HookScript("post_build", Path(f"C:/p q/{folder.replace('%', '')}/run.bat"), "x", "f")
    if character not in "%@":
        assert command_for(spaced, windows=True)[1] == "/c", "quoted by cmd: fine"


@pytest.mark.skipif(os.name != "nt", reason="cmd runs .bat files on Windows")
@pytest.mark.parametrize("folder", ["New folder (2)", "Track 100%", "plain"])
def test_real_cmd_runs_the_batch_files_it_allows(tmp_path: Path, folder: str) -> None:
    here = tmp_path / folder
    here.mkdir()
    bat = here / "run.bat"
    bat.write_text("@echo off\r\necho ran-%~dp0\r\nexit /b 3\r\n", encoding="utf-8")
    done = subprocess.run(  # noqa: S603 - the test's own script
        command_for(HookScript("post_build", bat, "x", "y")),
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 3, done
    assert done.stdout.strip() == f"ran-{here}\\"


def test_runners_are_never_taken_from_the_project(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    names = ["py", "python", "python3", "sh", "powershell", "pwsh"]
    for name in names:
        for ending in (".bat", ".cmd", ""):
            fake = root / f"{name}{ending}"
            fake.write_text("@echo off\r\n", encoding="utf-8")
            fake.chmod(0o755)
    monkeypatch.chdir(root)
    monkeypatch.setenv("PATH", os.pathsep.join([".", str(root), os.environ.get("PATH", "")]))
    for ending in (".py", ".sh", ".ps1"):
        given = HookScript("post_build", root / "hooks" / f"a{ending}", "x", "f")
        got = outcome(partial(command_for, given, project=root))
        if isinstance(got, StepFailed):
            assert got.issue.code == "HOOK_NO_RUNNER"
            continue
        assert isinstance(got, list), got
        assert os.path.isabs(got[0]) and not Path(got[0]).resolve().is_relative_to(root.resolve())


def test_relative_or_project_answers_from_which_are_ignored(root: Path) -> None:
    answers = {"py": ".\\py.BAT", "python": str(root / "python.bat"), "python3": None}

    def which(name: str) -> str | None:
        return answers.get(name)

    given = HookScript("post_build", root / "a.py", "a.py", "f")
    refused = outcome(lambda: command_for(given, which=which, windows=True, project=root))
    assert isinstance(refused, StepFailed) and refused.issue.code == "HOOK_NO_RUNNER", refused
    answers["python3"] = str(root.parent / "elsewhere" / "python3.exe")
    assert command_for(given, which=which, windows=True, project=root)[0] == answers["python3"]


def test_on_path_skips_relative_folders_and_uses_the_endings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "tool.EXE").write_text("x", encoding="utf-8")
    (tools / "tool.EXE").chmod(0o755)  # Linux checks it may be run
    (tools / "tool").write_text("x", encoding="utf-8")
    (tools / "tool").chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATHEXT", ".COM;.EXE")
    monkeypatch.setenv("PATH", os.pathsep.join(["tools", "", str(tools)]))
    assert on_path("tool", windows=True) == str(tools / "tool.EXE")
    assert on_path("missing", windows=True) is None
    if os.name != "nt":
        assert on_path("tool", windows=False) == str(tools / "tool")
    monkeypatch.setenv("PATH", "tools")
    assert on_path("tool", windows=True) is None, "a relative PATH folder is not searched"
    later = tmp_path / "later"
    later.mkdir()
    (later / "tool.EXE").write_text("x", encoding="utf-8")
    (later / "tool.EXE").chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([str(tools), str(later)]))
    assert on_path("tool", windows=True, project=tmp_path / "tools") == str(later / "tool.EXE")


@BUILDS
def test_a_failing_post_stage_script_makes_no_backups_either(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hooks, "command_for", python)
    written(root, "edit.py", EDIT + 'import sys\nsys.exit(int(os.environ.get("FAIL", "0")))\n')
    manifest = with_hooks(all_manual(root), post_stage="hooks/edit.py")
    trust = trusting(tmp_path, root, manifest)
    said: list[str] = []
    for fail in ("0", "1", "1", "0", "0"):
        monkeypatch.setenv("FAIL", fail)
        recorder = Recorder()
        done = build_project(
            plan_build(root, manifest, "test", trust=trust), recorder, cancel=CancelToken()
        )
        assert done.outcome == ("failed" if fail == "1" else "succeeded"), done
        said += [e.text for e in recorder.events if isinstance(e, LogLine)]
    assert not (root / ".ctstudio" / "backups").exists()
    assert not [text for text in said if "Backed up" in text], said


@BUILDS
def test_a_real_build_never_starts_the_project_s_own_python(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    windows = os.name == "nt"
    for name in ("py", "python", "python3"):
        fake = root / (f"{name}.bat" if windows else name)
        body = (
            "@echo off\r\necho fake> fake.txt\r\n"
            if windows
            else "#!/bin/sh\necho fake > fake.txt\n"
        )
        fake.write_text(body, encoding="utf-8")
        fake.chmod(0o755)
    monkeypatch.chdir(root)
    real = str(Path(sys.executable).parent)
    monkeypatch.setenv("PATH", os.pathsep.join([str(root), real, os.environ.get("PATH", "")]))
    written(root, "post.py")
    manifest = with_hooks(all_manual(root), post_build="hooks/post.py")
    plan = plan_build(root, manifest, "test", trust=trusting(tmp_path, root, manifest))
    done = build_project(plan, Recorder(), cancel=CancelToken())
    assert done.outcome == "succeeded", [(i.code, i.message) for i in done.issues]
    assert not (root / "fake.txt").exists(), "the project's own python was started"
    assert (root / "hooks" / "post.json").is_file(), "the real Python ran the script"


@pytest.mark.skipif(os.name != "nt", reason="cmd runs .bat files on Windows")
def test_real_cmd_never_runs_a_decoy_beside_the_allowed_batch_file(tmp_path: Path) -> None:
    for i, character in enumerate("!#$'()+,;=@[]`{}~"):
        here = tmp_path / f"d{i}" / f"a b{character}c"
        here.mkdir(parents=True)
        (here.parent / "a.bat").write_text("@echo off\r\necho DECOY\r\n", encoding="utf-8")
        bat = here / f"x{character}y.bat"
        bat.write_text("@echo off\r\necho ALLOWED\r\n", encoding="utf-8")
        got = outcome(partial(command_for, HookScript("post_build", bat, "x", "y")))
        if isinstance(got, StepFailed):
            assert got.issue.code == "HOOK_PATH", character
            continue
        assert isinstance(got, list), got
        done = subprocess.run(got, capture_output=True, text=True, check=False)  # noqa: S603
        assert done.stdout.strip() == "ALLOWED", (character, done)


@pytest.mark.skipif(os.name != "nt", reason="the Windows current-folder lookup")
@BUILDS
def test_a_batch_hook_calling_python_gets_the_real_one(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (root / "python.bat").write_text("@echo off\r\necho PROJECT> which.txt\r\n", encoding="utf-8")
    real = str(Path(sys.executable).parent)
    monkeypatch.setenv("PATH", os.pathsep.join([real, os.environ.get("PATH", "")]))
    written(root, "call.bat", "@echo off\r\npython -c \"open('which.txt','w').write('REAL')\"\r\n")
    manifest = with_hooks(all_manual(root), post_build="hooks/call.bat")
    plan = plan_build(root, manifest, "test", trust=trusting(tmp_path, root, manifest))
    done = build_project(plan, Recorder(), cancel=CancelToken())
    assert done.outcome == "succeeded", [(i.code, i.message) for i in done.issues]
    assert (root / "which.txt").read_text(encoding="utf-8").strip() == "REAL"


def test_on_path_takes_only_endings_windows_can_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "pwsh.TXT").write_text("x", encoding="utf-8")
    (tools / "pwsh.TXT").chmod(0o755)  # Linux checks it may be run
    monkeypatch.setenv("PATHEXT", ".LNK;.TXT;.exe")
    monkeypatch.setenv("PATH", str(tools))
    assert on_path("pwsh", windows=True) is None
    (tools / "pwsh.exe").write_text("x", encoding="utf-8")
    (tools / "pwsh.exe").chmod(0o755)
    assert on_path("pwsh", windows=True) == str(tools / "pwsh.exe")
    monkeypatch.setenv("PATHEXT", "")
    (tools / "pwsh.EXE").write_text("x", encoding="utf-8")  # the usual ending's case (Linux)
    (tools / "pwsh.EXE").chmod(0o755)
    found = on_path("pwsh", windows=True)
    assert found is not None and found.lower() == str(tools / "pwsh.exe").lower(), "empty: usual"


@pytest.mark.skipif(os.name != "nt", reason="the \\\\?\\ long-path form is Windows only")
def test_on_path_sees_the_project_through_a_long_path_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "Proj One"
    tools = project / "bin"
    tools.mkdir(parents=True)
    (tools / "py.EXE").write_text("x", encoding="utf-8")
    monkeypatch.setenv("PATHEXT", ".EXE")
    monkeypatch.setenv("PATH", "\\\\?\\" + str(tools))
    assert on_path("py", windows=True, project=project) is None


@pytest.mark.parametrize(
    ("given", "plain"),
    [
        ("\\\\?\\UNC\\server\\share\\proj", "\\\\server\\share\\proj"),
        ("\\\\?\\C:\\Proj One\\bin", "C:\\Proj One\\bin"),
        ("\\\\server\\share\\proj", "\\\\server\\share\\proj"),
        ("C:\\Proj", "C:\\Proj"),
        ("/home/me/proj", "/home/me/proj"),
    ],
)
def test_long_path_prefixes_are_taken_off(given: str, plain: str) -> None:
    assert unprefixed(given) == plain


def test_script_names_cannot_pose_as_others(root: Path) -> None:
    from ctstudio.core.build.hooks import visible_name

    assert visible_name("hooks/a\u202eyp.exe") == "hooks/a⟨U+202E⟩yp.exe"
    assert visible_name("a\nb\tc\u200b") == "a⟨U+000A⟩b⟨U+0009⟩c⟨U+200B⟩"
    assert visible_name("Pistë 日本/after.py") == "Pistë 日本/after.py"
    named = root / "hooks" / "a\u202eyp.py"
    named.parent.mkdir(exist_ok=True)
    named.write_text("print(1)\n", encoding="utf-8")
    [script] = hook_scripts(root, with_hooks(all_manual(root), post_build="hooks/a\u202eyp.py"))
    assert script.shown == "hooks/a⟨U+202E⟩yp.py"
