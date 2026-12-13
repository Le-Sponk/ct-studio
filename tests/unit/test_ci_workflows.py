"""P1-T07: workflow contracts so CI cannot silently drop a platform or network signal."""

from __future__ import annotations

import ast
from fnmatch import fnmatchcase
from functools import cache
from pathlib import Path
from typing import Any

import yaml  # Dev dependency via xenon, present in the locked environment.

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"


def _workflow(name: str) -> dict[str, Any]:
    data: dict[Any, Any] = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    # PyYAML's YAML 1.1 resolver turns GitHub's `on:` key into a boolean.
    if True in data:
        data["on"] = data.pop(True)
    return data


def test_local_gate_runs_on_both_oses_and_uploads_evidence() -> None:
    workflow = _workflow("ci.yml")
    assert {"push", "pull_request"} <= workflow["on"].keys()
    job = workflow["jobs"]["check"]
    assert job["strategy"]["matrix"]["os"] == ["ubuntu-latest", "windows-latest"]
    steps = job["steps"]
    assert any(
        step.get("uses", "").startswith("astral-sh/setup-uv@")
        and step.get("with", {}).get("enable-cache") is True
        for step in steps
    )
    assert any("uv sync --locked" in step.get("run", "") for step in steps)
    assert any("python scripts/check.py" in step.get("run", "") for step in steps)
    assert any("fonts-dejavu-core" in step.get("run", "") for step in steps)
    assert any("coverage xml" in step.get("run", "") for step in steps)
    uploads = [
        step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")
    ]
    assert len(uploads) == 1 and uploads[0].get("if") == "always()"
    # Generated images stay local; only coverage is allowed off this machine.
    assert uploads[0]["with"]["path"].splitlines() == ["tests/artifacts/coverage.xml"]


def _steps_running(steps: list[dict[str, Any]], text: str) -> list[dict[str, Any]]:
    return [step for step in steps if text in step.get("run", "")]


def test_nightly_integration_bootstraps_real_tools_and_explains_every_skip() -> None:
    workflow = _workflow("integration.yml")
    triggers = workflow["on"]
    assert "workflow_dispatch" in triggers and triggers["schedule"][0]["cron"]
    watched = triggers["push"]["paths"]
    for path in (
        ".github/workflows/integration.yml",
        "scripts/ci_network.py",
        "scripts/tool_catalogue.py",
        "tests/integration/expected_skips.toml",
        "scripts/wine_rszst.py",
        "scripts/tool_paths.py",
        # P2-GATE Should fix 2: code the real-tool tests exercise, so a change runs them.
        "src/ctstudio/core/tools/**",
        "src/ctstudio/core/bridge/**",  # P6-T01c: the bridge runs in real Blender there
        "src/ctstudio/blender_bridge/**",
        "src/ctstudio/core/errors.py",
        "src/ctstudio/cli/**",
        "tests/integration/**",
        "tests/fakes/**",
        "scripts/fixtures/**",
    ):
        assert path in watched
    job = workflow["jobs"]["integration"]
    assert job["strategy"]["matrix"]["os"] == ["ubuntu-latest", "windows-latest"]
    assert job["strategy"]["fail-fast"] is False
    assert job["env"]["QT_QPA_PLATFORM"] == "offscreen"
    assert job["env"]["CTSTUDIO_RSZST_WINE"] == "1"
    steps = job["steps"]
    caches = [s for s in steps if s.get("uses", "").startswith("actions/cache@")]
    assert len(caches) == 1
    assert caches[0]["with"]["path"] == ".tools/_downloads"
    assert "hashFiles('scripts/tool_catalogue.py')" in caches[0]["with"]["key"]
    linux = [s for s in steps if s.get("if") == "runner.os == 'Linux'"]
    assert any("wine" in s.get("run", "") and "libegl1" in s.get("run", "") for s in linux)
    assert _steps_running(steps, "python scripts/bootstrap_tools.py")
    windows = [s for s in steps if s.get("if") == "runner.os == 'Windows'"]
    assert any("bootstrap_tools.py --only riistudio" in s.get("run", "") for s in windows)
    # P2-T08d: Linux runs the same pinned rszst.exe through Wine, before any test needs it.
    [wine_rszst] = _steps_running(steps, "python scripts/wine_rszst.py")
    assert wine_rszst["if"] == "runner.os == 'Linux'"
    assert steps.index(wine_rszst) < steps.index(_steps_running(steps, "pytest")[0])
    assert _steps_running(steps, "python scripts/fixtures/make_fixtures.py")
    assert _steps_running(steps, "python spikes/s2_blender.py")
    tests = _steps_running(steps, "pytest")
    assert len(tests) == 1
    assert '-m "(integration or network) and not slow and not realdata"' in tests[0]["run"]
    assert "--junitxml=tests/artifacts/integration.xml" in tests[0]["run"]
    reporters = _steps_running(steps, "scripts/ci_network.py")
    assert len(reporters) == 1 and reporters[0].get("if") == "always()"
    assert "--expected tests/integration/expected_skips.toml" in reporters[0]["run"]
    assert "--os ${{ runner.os == 'Windows' && 'windows' || 'linux' }}" in reporters[0]["run"]
    uploads = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 1 and uploads[0].get("if") == "always()"
    assert "tests/artifacts/integration.xml" in uploads[0]["with"]["path"]


def test_the_expected_skip_list_parses_for_both_oses() -> None:
    import sys

    sys.path.insert(0, str(WORKFLOWS.parents[1] / "scripts"))
    from ci_network import load_expected

    listed = WORKFLOWS.parents[1] / "tests" / "integration" / "expected_skips.toml"
    for os_name in ("linux", "windows"):
        assert load_expected(listed, os_name)  # each OS has explained skips


def test_linux_recording_job_records_and_uploads_only_linux_recordings() -> None:
    workflow = _workflow("record-linux.yml")
    assert "workflow_dispatch" in workflow["on"]
    assert ".github/workflows/record-linux.yml" in workflow["on"]["push"]["paths"]
    assert "schedule" not in workflow["on"]  # recording is deliberate, never nightly
    assert workflow["permissions"] == {"contents": "read"}  # it never pushes
    job = workflow["jobs"]["record"]
    assert job["runs-on"] == "ubuntu-latest"
    steps = job["steps"]
    assert _steps_running(steps, "python scripts/bootstrap_tools.py")
    assert _steps_running(steps, "python scripts/fixtures/make_fixtures.py")
    assert _steps_running(steps, "python scripts/record_tool_help.py")
    ops = _steps_running(steps, "python scripts/record_tool_outputs.py")
    assert len(ops) == 1
    for toolset in ("wiimms-szs-tools", "blender", "riistudio", "abmatt"):
        assert f"--only {toolset}" in ops[0]["run"]
    # P2-T08e: rszst (and ABMatt, which runs it) through Wine, set up before recording.
    installs = [s["run"] for s in steps if "apt-get install" in s.get("run", "")]
    assert any(" wine" in run and "--add-architecture i386" in run for run in installs)
    [wine_rszst] = _steps_running(steps, "python scripts/wine_rszst.py")
    assert steps.index(wine_rszst) < steps.index(ops[0])
    uploads = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 1
    assert uploads[0]["with"]["path"] == "tests/fakes/recordings/**/linux-*.json"
    assert uploads[0]["with"]["if-no-files-found"] == "error"


@cache
def _imported(source: Path) -> frozenset[str]:
    """The modules a file imports by name (``from a.b import c``: ``a.b`` and ``a.b.c``)."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.module and not node.level, f"{source}: relative imports are not followed"
            found |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
    return frozenset(found)


@cache
def _source_file(module: str) -> str | None:
    """The repository file of a CT Studio module, a script or an integration helper, if any."""
    parts = module.split(".")
    for candidate in (
        REPO / "src" / Path(*parts).with_suffix(".py"),
        REPO / "src" / Path(*parts) / "__init__.py",
        REPO / "scripts" / f"{module}.py",
        REPO / "tests" / "integration" / f"{module}.py",  # beside the tests, on their path
    ):
        if candidate.is_file():
            return candidate.relative_to(REPO).as_posix()
    return None


def _files_run(module: str) -> set[str]:
    """``module``'s file and each enclosing package's ``__init__.py``, which runs first."""
    parts = module.split(".")
    files = {_source_file(".".join(parts[:end])) for end in range(1, len(parts) + 1)}
    return {file for file in files if file is not None}


def _reached(test: Path) -> set[str]:
    """Every repository file that importing ``test`` runs: its imports, and theirs in turn."""
    reached: set[str] = set()
    todo = [test]
    while todo:
        for module in _imported(todo.pop()):
            for file in _files_run(module) - reached:
                reached.add(file)
                todo.append(REPO / file)
    return reached


def test_a_change_to_what_an_integration_test_imports_runs_them() -> None:
    """P6-GATE S5: each module a real-tool test imports, directly or through other modules, is
    in the push paths (``**`` and ``*`` match across folders as GitHub's globs do for these
    patterns)."""
    watched = _workflow("integration.yml")["on"]["push"]["paths"]
    unwatched: dict[str, list[str]] = {}
    for test in sorted((REPO / "tests" / "integration").glob("*.py")):
        for file in sorted(_reached(test)):
            if not any(fnmatchcase(file, glob) for glob in watched):
                unwatched.setdefault(file, []).append(test.name)
    assert unwatched == {}
    assert "src/ctstudio/gui/mapping_service.py" in watched  # the mapping review's service


def test_imports_are_followed_through_modules_and_packages() -> None:
    """P6-GATE O3: the mapping service's own imports, and the packages a module sits in."""
    reached = _reached(REPO / "tests" / "integration" / "test_mapping_service_blender.py")
    assert {
        "src/ctstudio/gui/mapping_service.py",  # imported by the test
        "src/ctstudio/gui/project_details.py",  # imported by the mapping service
        "src/ctstudio/core/__init__.py",  # the package of every core module
        "src/ctstudio/__init__.py",
    } <= reached
