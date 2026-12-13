"""P6-T06: the Blender parts of the CI workflows (checked here; proven only by a run on GitHub).

Integration requires the pinned Blender 5.2 LTS and stops with a clear error before the tests
when it, the add-on or the fixtures are missing (``scripts/ci_blender.py check``). A separate
weekly job runs the Blender bridge integration tests with the compatibility Blender (4.5 LTS)
on both OSes. A dispatchable Linux job re-records the bridge failure recordings and uploads them
with their difference to the committed (Windows) ones; nothing is ever pushed.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml  # Dev dependency via xenon, present in the locked environment.

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
BRIDGE_TESTS = "tests/integration/test_*_blender.py"
COMPAT_SKIPS = "tests/integration/expected_skips_blender_compat.toml"

type Step = dict[str, Any]


def _workflow(name: str) -> dict[str, Any]:
    data: dict[Any, Any] = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    if True in data:  # PyYAML reads GitHub's `on:` key as a boolean
        data["on"] = data.pop(True)
    return data


def _running(steps: list[Step], text: str) -> list[Step]:
    return [step for step in steps if text in step.get("run", "")]


def _one(steps: list[Step], text: str) -> Step:
    found = _running(steps, text)
    assert len(found) == 1, f"{len(found)} steps run {text!r}"
    return found[0]


def _index(steps: list[Step], text: str) -> int:
    return steps.index(_one(steps, text))


def test_integration_checks_the_required_blender_before_the_tests() -> None:
    workflow = _workflow("integration.yml")
    assert "scripts/ci_blender.py" in workflow["on"]["push"]["paths"]
    steps: list[Step] = workflow["jobs"]["integration"]["steps"]
    check = _one(steps, "python scripts/ci_blender.py check")
    assert "--compat" not in check["run"] and "if" not in check  # both OSes, always
    assert _index(steps, "make_fixtures.py") < steps.index(check) < _index(steps, "pytest")
    env: dict[str, str] = workflow["jobs"]["integration"]["env"]
    assert "CTSTUDIO_BLENDER_TOOL" not in env  # the required Blender


def test_the_compatibility_job_is_weekly_and_separate() -> None:
    workflow = _workflow("blender-compat.yml")
    triggers = workflow["on"]
    assert set(triggers) == {"schedule", "workflow_dispatch", "push"}
    _minute, _hour, day, month, weekday = triggers["schedule"][0]["cron"].split()
    assert (day, month) == ("*", "*") and weekday.isdigit()  # once a week
    assert triggers["push"] == {
        "branches": ["main"],
        "paths": [  # its own change, and what decides which Blender it tests and how
            ".github/workflows/blender-compat.yml",
            "scripts/tool_catalogue.py",
            "scripts/ci_blender.py",
            "scripts/tool_paths.py",
            COMPAT_SKIPS,
            "src/ctstudio/blender_bridge/**",  # P6-GATE: the code that runs inside Blender
            "src/ctstudio/core/bridge/**",
        ],
    }
    assert workflow["permissions"] == {"contents": "read"}
    assert list(workflow["jobs"]) == ["compat"]
    job = workflow["jobs"]["compat"]
    assert job["name"] == "Blender compatibility (${{ matrix.os }})"
    assert job["strategy"]["matrix"]["os"] == ["ubuntu-latest", "windows-latest"]
    assert job["strategy"]["fail-fast"] is False
    assert job["env"]["QT_QPA_PLATFORM"] == "offscreen"


def test_the_compatibility_job_tests_the_compatibility_blender() -> None:
    job = _workflow("blender-compat.yml")["jobs"]["compat"]
    steps: list[Step] = job["steps"]
    checkout = next(s for s in steps if s.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"] == {"submodules": True, "persist-credentials": False}
    libraries = _one(steps, "apt-get install")
    assert libraries["if"] == "runner.os == 'Linux'"
    for library in ("libegl1", "libgl1", "libxi6", "libxkbcommon0", "libsm6"):
        assert f" {library} " in f" {libraries['run'].replace(chr(92), ' ')} "
    choose = _index(steps, "python scripts/ci_blender.py compat")
    install = _one(steps, "python scripts/bootstrap_tools.py")
    for tool in ("wiimms-szs-tools", "abmatt", "${{ env.CTSTUDIO_BLENDER_TOOL }}"):
        assert f"--only {tool}" in install["run"]
    assert "--only blender " not in f"{install['run']} "  # not the required one too
    fixtures = _index(steps, "python scripts/fixtures/make_fixtures.py")
    check = _index(steps, "python scripts/ci_blender.py check --compat")
    tests = _one(steps, "pytest")
    order = [steps.index(libraries), choose, steps.index(install), fixtures, check]
    assert [*order, steps.index(tests)] == sorted([*order, steps.index(tests)])
    assert tests.get("shell") == "bash"  # the glob is expanded on Windows too
    assert f"-m integration {BRIDGE_TESTS}" in tests["run"]
    assert "--junitxml=tests/artifacts/blender-compat.xml" in tests["run"]
    report = _one(steps, "scripts/ci_network.py")
    assert report["if"] == "always()" and f"--expected {COMPAT_SKIPS}" in report["run"]
    caches = [s for s in steps if s.get("uses", "").startswith("actions/cache@")]
    assert len(caches) == 1 and caches[0]["with"]["path"] == ".tools/_downloads"
    # its own cache (not Integration's), new whenever a pinned download changes
    assert caches[0]["with"]["key"] == (
        "tools-compat-${{ runner.os }}-${{ hashFiles('scripts/tool_catalogue.py') }}"
    )


def test_the_compatibility_run_covers_every_bridge_test_and_allows_no_skip() -> None:
    import sys

    sys.path.insert(0, str(REPO / "scripts"))
    from ci_network import load_expected

    found = sorted(path.name for path in REPO.glob(BRIDGE_TESTS))
    assert found == [
        "test_bridge_blender.py",
        "test_bridge_inspect_blender.py",
        "test_bridge_issues_blender.py",
        "test_bridge_run_blender.py",
        "test_build_blender_export_blender.py",
        "test_mapping_service_blender.py",
    ]
    for os_name in ("linux", "windows"):
        assert load_expected(REPO / COMPAT_SKIPS, os_name) == ()


def test_the_linux_bridge_recording_is_uploaded_never_pushed() -> None:
    workflow = _workflow("record-linux.yml")
    assert "schedule" not in workflow["on"] and "workflow_dispatch" in workflow["on"]
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["bridge"]
    assert job["runs-on"] == "ubuntu-latest"
    steps: list[Step] = job["steps"]
    checkout = next(s for s in steps if s.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"] == {"submodules": True, "persist-credentials": False}
    assert not _running(steps, "git push") and not _running(steps, "git commit")
    order = [
        _index(steps, "python scripts/bootstrap_tools.py"),
        _index(steps, "python scripts/fixtures/make_fixtures.py"),
        _index(steps, "python scripts/ci_blender.py check"),
        _index(steps, "python scripts/record_bridge_failures.py"),
        _index(steps, "git diff"),
    ]
    assert order == sorted(order)
    diff = _one(steps, "git diff")
    assert (
        "git diff -- tests/fakes/recordings/blender > tests/artifacts/bridge-linux.diff"
        in (diff["run"])
    )
    uploads = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 1
    upload = uploads[0]
    assert upload.get("if") == "always()"  # a failed recording uploads what it wrote
    # ... under another name, so a partial set is never taken for the recording
    assert upload["with"]["name"] == (
        "${{ job.status == 'success' && 'linux-bridge-recordings' "
        "|| 'linux-bridge-recordings-incomplete' }}"
    )
    assert upload["with"]["if-no-files-found"] == "error"
    paths = upload["with"]["path"].splitlines()  # one path per line, as the action reads it
    assert "tests/artifacts/bridge-linux.diff" in paths
    for kind in ("error", "manifest", "blender-error"):
        assert f"tests/fakes/recordings/blender/*/{kind}-*.json" in paths


def test_the_blender_workflows_name_no_blender_version() -> None:
    """The versions live in scripts/tool_catalogue.py only (a step name or comment naming one
    would go stale when the pin moves)."""
    for name in ("integration.yml", "blender-compat.yml", "record-linux.yml"):
        text = (WORKFLOWS / name).read_text(encoding="utf-8")
        assert re.findall(r"\b(?:4\.5|5\.2)(?:\.\d+)?\b", text) == [], name
