"""P6-T02c1: the collection mapping on disk and in Blender (``gui/mapping_service.py``).

Blender is replaced by a recording fake returning a recorded real inspection
(``tests/fakes/recordings/blender/5.2.2/``); the real run is in
``tests/integration/test_mapping_service_blender.py``. Synthetic projects only.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from editor_owner_helpers import outcome

from ctstudio.core.bridge.addon import ADDON_COMMIT, ADDON_FOLDER, addon_dir
from ctstudio.core.bridge.inspection import Inspection, read_inspection
from ctstudio.core.bridge.job import Job
from ctstudio.core.bridge.mapping_names import Part
from ctstudio.core.bridge.run import BridgeRunError
from ctstudio.core.errors import ProjectError
from ctstudio.core.project import manifest_io, settings
from ctstudio.core.project.manifest import BlenderCollections
from ctstudio.core.project.project import Project
from ctstudio.core.tools.process import CancelToken
from ctstudio.gui.mapping_service import MappingService

REPO = Path(__file__).resolve().parents[2]
RECORDED = REPO / "tests" / "fakes" / "recordings" / "blender" / "5.2.2"
FIXTURE = read_inspection(RECORDED / "inspection-fixture.json")


class FakeBlender:
    """Records each inspection job and the executable, and returns ``result``."""

    def __init__(self, result: Inspection | Exception = FIXTURE) -> None:
        self.result = result
        self.calls: list[tuple[Job, Path | None, CancelToken | None]] = []

    def __call__(self, job: Job, executable: Path | None, cancel: CancelToken | None) -> Inspection:
        self.calls.append((job, executable, cancel))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture
def addon(tmp_path: Path) -> Path:
    folder = tmp_path / "add-on é" / ADDON_FOLDER
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text("# stand-in\n", encoding="utf-8")
    return folder


@pytest.fixture
def user_settings(tmp_path: Path) -> Path:
    return tmp_path / "settings é" / settings.FILE_NAME


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    with Project.create(tmp_path / "Mapping café 空", "Mapping café") as opened:
        (opened.root / "track ü.blend").write_bytes(b"BLENDER stand-in")
        old = opened.manifest
        opened.save(
            replace(
                old,
                project=replace(old.project, blend="track ü.blend"),
                blender=replace(
                    old.blender,
                    collections=replace(
                        old.blender.collections, kcl="Kollision", extra={"future": 1}
                    ),
                ),
            )
        )
        yield opened


def service(addon: Path, user_settings: Path, blender: FakeBlender) -> MappingService:
    return MappingService(inspect=blender, settings_path=user_settings, addon=addon)


def test_load_inspects_the_projects_blend_with_the_bundled_addon(
    project: Project, addon: Path, user_settings: Path
) -> None:
    blender = FakeBlender()
    token = CancelToken()
    loaded = service(addon, user_settings, blender).load(project, cancel=token)
    [(job, executable, cancel)] = blender.calls
    assert cancel is token, "the dialog could not stop Blender"
    assert job == Job(
        project.root / "track ü.blend",
        project.root / ".ctstudio" / "inspect",
        addon,
        ADDON_COMMIT,
        (),
        inspect=True,
    )
    assert job.out_dir.is_dir()
    assert executable is None, "no Blender configured, so the bridge finds one"
    assert loaded.inspection is FIXTURE
    assert dict(loaded.suggestion.collections) == {
        "kcl": "KCL",
        "course": "Course",
        "skybox": "Skybox",
        "minimap": None,
    }
    assert loaded.saved is None, "a mapping nobody saved was offered as saved"
    assert loaded.details.raw == project.manifest_path.read_bytes()


def test_load_uses_the_configured_blender_and_the_users_names(
    project: Project, addon: Path, user_settings: Path, tmp_path: Path
) -> None:
    blender_exe = tmp_path / "Blender ü" / "blender.exe"
    chosen = settings.UserSettings(other={settings.COLLECTION_SYNONYMS: {"course": ["Skybox"]}})
    settings.save(chosen.with_tool("blender", blender_exe), user_settings)
    blender = FakeBlender()
    loaded = service(addon, user_settings, blender).load(project)
    assert blender.calls[0][1] == blender_exe
    assert loaded.suggestion.collections["course"] == "Skybox", "the user's name was not used"


def test_a_blend_outside_the_project_is_inspected_where_it_is(
    project: Project, addon: Path, user_settings: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "elsewhere ä" / "outside.blend"
    outside.parent.mkdir()
    outside.write_bytes(b"BLENDER")
    old = project.manifest
    project.save(replace(old, project=replace(old.project, blend=str(outside))))
    blender = FakeBlender()
    service(addon, user_settings, blender).load(project)
    assert blender.calls[0][0].blend == outside


def refusal(action: object) -> Exception:
    found = outcome(action)  # type: ignore[arg-type]
    assert isinstance(found, Exception), f"not refused: {found!r}"
    return found


def test_without_a_source_or_with_a_missing_blend_nothing_runs(
    project: Project, addon: Path, user_settings: Path
) -> None:
    blender = FakeBlender()
    mapping = service(addon, user_settings, blender)
    (project.root / "track ü.blend").unlink()
    missing = refusal(lambda: mapping.load(project))
    assert isinstance(missing, ProjectError)
    assert missing.user_message == "The project's Blender source is missing."
    assert missing.details is not None and missing.details.endswith("track ü.blend")
    old = project.manifest
    project.save(replace(old, project=replace(old.project, blend=None)))
    none = refusal(lambda: mapping.load(project))
    assert (
        isinstance(none, ProjectError)
        and none.user_message == "This project has no Blender source."
    )
    assert none.hint == "Choose the .blend file in Project details first."
    assert blender.calls == []


def test_a_missing_addon_is_explained(
    project: Project, user_settings: Path, tmp_path: Path
) -> None:
    blender = FakeBlender()
    (tmp_path / "x").mkdir()  # a folder without the add-on in it (an empty submodule)
    mapping = MappingService(inspect=blender, settings_path=user_settings, addon=tmp_path / "x")
    found = refusal(lambda: mapping.load(project))
    assert isinstance(found, ProjectError)
    assert found.user_message == "The Blender add-on that comes with CT Studio is missing."
    assert found.hint == (
        "Installed copies of CT Studio do not bundle it yet; use a source checkout and run "
        "`git submodule update --init`."
    )
    assert found.details == str(tmp_path / "x")
    assert blender.calls == []


def test_a_read_only_or_closed_project_is_not_inspected(
    project: Project, addon: Path, user_settings: Path
) -> None:
    blender = FakeBlender()
    mapping = service(addon, user_settings, blender)
    project.read_only_reason = "another CT Studio has it open"
    held = refusal(lambda: mapping.load(project))
    assert isinstance(held, ProjectError)
    assert held.user_message == (
        "Cannot inspect the Blender source of a read-only or closed project."
    )
    assert held.hint == "Reopen the project for editing, then try again."
    project.read_only_reason = None
    project.close()
    assert isinstance(refusal(lambda: mapping.load(project)), ProjectError)
    assert blender.calls == []
    assert not (project.root / ".ctstudio" / "inspect").exists()


def test_blender_failures_and_damaged_settings_reach_the_caller_unchanged(
    project: Project, addon: Path, user_settings: Path
) -> None:
    failure = BridgeRunError("Blender stopped.", hint="Try again.", exit_code=3)
    assert (
        refusal(lambda: service(addon, user_settings, FakeBlender(failure)).load(project))
        is failure
    )
    user_settings.parent.mkdir(parents=True, exist_ok=True)
    user_settings.write_text("{not json", encoding="utf-8")
    kept = FakeBlender()
    damaged = refusal(lambda: service(addon, user_settings, kept).load(project))
    assert isinstance(damaged, settings.SettingsError)
    assert kept.calls == [], "Blender ran although the settings could not be read"


def test_an_unwritable_inspection_folder_is_explained(
    project: Project, addon: Path, user_settings: Path
) -> None:
    (project.root / ".ctstudio").mkdir(exist_ok=True)
    (project.root / ".ctstudio" / "inspect").write_bytes(b"a file, not a folder")
    found = refusal(lambda: service(addon, user_settings, FakeBlender()).load(project))
    assert isinstance(found, ProjectError)
    assert found.user_message == "Could not make the folder for Blender's inspection."
    assert found.details is not None and "inspect" in found.details


def test_save_writes_the_chosen_collections_and_keeps_everything_else(
    project: Project, addon: Path, user_settings: Path
) -> None:
    mapping = service(addon, user_settings, FakeBlender())
    snapshot = mapping.load(project).details
    live = project.manifest
    chosen: dict[Part, str | None] = {
        "kcl": "KCL",
        "course": "Course",
        "skybox": None,
        "minimap": "Map",
    }
    saved = mapping.save(project, snapshot, chosen)
    on_disk = manifest_io.load(project.manifest_path)
    assert on_disk == saved.manifest and saved.raw == project.manifest_path.read_bytes()
    assert on_disk.blender.collections == BlenderCollections(
        course="Course", kcl="KCL", skybox="", minimap="Map", reviewed=True, extra={"future": 1}
    )
    assert project.manifest is live, "the service published the manifest itself"
    assert saved.backup is not None and saved.backup.read_bytes() == snapshot.raw
    project.manifest = saved.manifest
    again = mapping.load(project)
    assert again.saved == chosen


def test_save_refuses_a_stale_project_file_and_an_incomplete_choice(
    project: Project, addon: Path, user_settings: Path
) -> None:
    mapping = service(addon, user_settings, FakeBlender())
    snapshot = mapping.load(project).details
    partial = refusal(lambda: mapping.save(project, snapshot, {"kcl": "KCL"}))  # type: ignore[arg-type]
    assert isinstance(partial, ValueError)
    assert "kcl, course, skybox, minimap" in str(partial)
    project.manifest_path.write_bytes(snapshot.raw + b"\n# changed outside\n")
    chosen: dict[Part, str | None] = {
        "kcl": "KCL",
        "course": "Course",
        "skybox": None,
        "minimap": None,
    }
    stale = refusal(lambda: mapping.save(project, snapshot, chosen))
    assert isinstance(stale, ProjectError)
    assert "Blender collections" in str(stale) and "nothing was saved" in str(stale)
    assert project.manifest_path.read_bytes().endswith(b"# changed outside\n")


def test_disk_errors_while_saving_are_explained(
    project: Project, addon: Path, user_settings: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mapping = service(addon, user_settings, FakeBlender())
    snapshot = mapping.load(project).details

    def broken(*_args: object, **_kwargs: object) -> Path:
        raise PermissionError(13, "Access is denied", str(project.manifest_path))

    monkeypatch.setattr("ctstudio.core.fsutil.replace_with_backup", broken)
    chosen: dict[Part, str | None] = {
        "kcl": "KCL",
        "course": "Model",
        "skybox": None,
        "minimap": None,
    }
    found = refusal(lambda: mapping.save(project, snapshot, chosen))
    assert isinstance(found, ProjectError)
    assert found.user_message == "Could not save the Blender collections."
    assert found.details is not None and "Access is denied" in found.details


def test_the_default_runner_keeps_blenders_output_and_passes_the_token(
    project: Project, addon: Path, user_settings: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[dict[str, object]] = []

    def run(job: Job, **kwargs: object) -> Inspection:
        seen.append({"job": job, **kwargs})
        return FIXTURE

    monkeypatch.setattr("ctstudio.gui.mapping_service.run_inspection", run)
    token = CancelToken()
    MappingService(settings_path=user_settings, addon=addon).load(project, cancel=token)
    [call] = seen
    out = project.root / ".ctstudio" / "inspect"
    assert call == {
        "job": call["job"],
        "executable": None,
        "cancel": token,
        "log_path": out / "blender.log",
    }


def test_the_bundled_addon_is_the_pinned_submodule() -> None:
    folder = addon_dir()
    assert folder == REPO / "vendor" / ADDON_FOLDER
    assert addon_dir(Path("base")) == Path("base") / "vendor" / ADDON_FOLDER
    git = shutil.which("git")
    if git is None or not (REPO / ".git").exists():
        pytest.skip("not a git checkout, so there is no submodule pin to compare")
    assert (folder / "__init__.py").is_file(), "the add-on submodule is not checked out"
    tree = subprocess.run(  # noqa: S603 - fixed argv, no shell
        [git, "-C", str(REPO), "ls-tree", "HEAD", f"vendor/{ADDON_FOLDER}"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout.split()
    assert tree[1] == "commit" and tree[2].startswith(ADDON_COMMIT), tree


def test_the_recordings_name_the_pinned_addon() -> None:
    for path in RECORDED.glob("inspection-*.json"):
        assert json.loads(path.read_text(encoding="utf-8"))["addon_commit"] == ADDON_COMMIT
