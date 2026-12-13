"""P6-T03: running the ``blender_export`` step with a stand-in Blender (``run_script``)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from blender_export_fake import ExportingBlender, addon, changed, project, tools

from ctstudio.core.bridge import run as bridge_run
from ctstudio.core.bridge.addon import ADDON_COMMIT
from ctstudio.core.build import folder_swap
from ctstudio.core.build.blender_export import LOG_FILE, blender_export_step, export_requests
from ctstudio.core.build.node import BuildContext, Node, StepFailed
from ctstudio.core.errors import Cancelled, CTStudioError, ToolNotFound, ToolTimedOut
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.tools.process import CancelToken


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> ExportingBlender:
    blender = ExportingBlender()
    monkeypatch.setattr(bridge_run, "run_script", blender)
    return blender


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "Pistë 日本"
    root.mkdir()
    return root


def _old_exports(root: Path) -> Path:
    exports = root / ".ctstudio" / "exports"
    exports.mkdir(parents=True)
    (exports / "old.dae").write_bytes(b"last good export")
    return exports


def _run(
    node: Node, root: Path, manifest: Manifest, *, without: str = ""
) -> tuple[BuildContext, list[str]]:
    lines: list[str] = []
    found = {k: v for k, v in tools(root.parent).items() if k != without}
    ctx = BuildContext(root, manifest, "test", found, lines.append, CancelToken())
    node.run(ctx)
    return ctx, lines


def _step(root: Path, manifest: Manifest) -> Node:
    node = blender_export_step(root, manifest, addon=addon(root.parent))
    assert node is not None
    return node


def _staging_left(root: Path) -> list[str]:
    return sorted(p.name for p in (root / ".ctstudio").iterdir() if p.name != "exports")


def test_a_run_exports_everything_into_a_fresh_exports_folder(
    tmp_path: Path, fake: ExportingBlender
) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    exports = _old_exports(root)
    ctx, lines = _run(_step(root, manifest), root, manifest)
    assert sorted(p.name for p in exports.iterdir()) == [
        "course.dae", "course.kcl", "export_manifest.json", "job.json", "preview_mesh.npz",
        "vrcorn_model.dae",
    ]  # fmt: skip
    [call] = fake.calls
    job = fake.job()
    assert (call["blend"], job.blend) == (root / "course.blend", root / "course.blend")
    assert (job.addon_dir, job.addon_commit) == (tmp_path / "addon", ADDON_COMMIT)
    assert (job.exports, job.preview, job.inspect) == (export_requests(manifest), True, False)
    assert job.out_dir.parent == root / ".ctstudio" and job.out_dir != exports
    apps = tmp_path / "apps"
    assert call["executable"] == apps / "blender" / "blender.exe"
    assert call["tool_dirs"] == (apps / "wiimm",), "the folders of the tools the add-on starts"
    assert call["cancel"] is ctx.cancel
    assert call["log_path"] == root / LOG_FILE == root / ".ctstudio/logs/blender_export.log"
    assert _staging_left(root) == ["logs"]
    assert lines == [
        "Exported course.dae: 4 objects, 2 triangles.",
        "Exported course.kcl: 1 object, 2 triangles.",
        "Exported vrcorn_model.dae: 4 objects, 2 triangles.",
    ]


def test_a_minimap_export_puts_abmatts_folder_on_blenders_path(
    tmp_path: Path, fake: ExportingBlender
) -> None:
    root = _root(tmp_path)
    manifest = changed(project(root), {"minimap": "Map"}, minimap={"source": "blender"})
    _run(_step(root, manifest), root, manifest)
    apps = tmp_path / "apps"
    assert fake.calls[0]["tool_dirs"] == (apps / "wiimm", apps / "abmatt")


@pytest.mark.parametrize(
    "error", [Cancelled("Blender"), ToolTimedOut(("blender.exe",), 600, None)]
)  # a failed Blender run: test_build_blender_export_issues.py
def test_a_cancelled_or_timed_out_export_keeps_the_last_good_one(
    tmp_path: Path, fake: ExportingBlender, error: CTStudioError
) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    exports = _old_exports(root)
    fake.error = error
    with pytest.raises(type(error)) as raised:
        _run(_step(root, manifest), root, manifest)
    assert raised.value is error
    assert [(p.name, p.read_bytes()) for p in exports.iterdir()] == [
        ("old.dae", b"last good export")
    ]
    assert _staging_left(root) == ["logs"], "the half-made export was removed"


def _failed(node: Node, root: Path, manifest: Manifest, without: str = "") -> StepFailed:
    with pytest.raises(StepFailed) as raised:
        _run(node, root, manifest, without=without)
    return raised.value


def test_a_project_without_a_blend_is_not_exported(tmp_path: Path, fake: ExportingBlender) -> None:
    root = _root(tmp_path)
    manifest = project(root, None)
    issue = _failed(_step(root, manifest), root, manifest).issue
    assert (issue.severity, issue.code, issue.component) == (
        "error",
        "EXPORT_NO_BLEND",
        "blender_export",
    )
    assert issue.message == (
        "This project has no Blender source, so the parts made in Blender cannot be exported."
    )
    assert issue.hint == (
        "Choose the .blend file in Project details, or set those parts to manual mode."
    )
    assert fake.calls == []


def test_a_missing_blend_is_named(tmp_path: Path, fake: ExportingBlender) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    node = _step(root, manifest)
    (root / "course.blend").unlink()
    issue = _failed(node, root, manifest).issue
    assert (issue.code, issue.file) == ("EXPORT_BLEND_MISSING", root / "course.blend")
    assert issue.message == "The Blender source course.blend was not found."
    assert issue.hint == "Find the .blend file again in Project details, then build again."
    assert fake.calls == []


def test_a_missing_add_on_is_named(tmp_path: Path, fake: ExportingBlender) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    node = _step(root, manifest)
    shutil.rmtree(tmp_path / "addon")
    issue = _failed(node, root, manifest).issue
    assert (issue.code, issue.file) == ("EXPORT_NO_ADDON", tmp_path / "addon")
    assert issue.message == "The Blender add-on that comes with CT Studio is missing."
    assert issue.hint == (
        "Installed copies of CT Studio do not bundle it yet; use a source checkout and run "
        "`git submodule update --init`."
    )  # the mapping review's words too (core/bridge/addon.require_addon)
    assert fake.calls == []


def test_blender_not_found_says_where_to_set_it(tmp_path: Path, fake: ExportingBlender) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    with pytest.raises(ToolNotFound) as raised:
        _run(_step(root, manifest), root, manifest, without="blender")
    assert raised.value.user_message == "Blender was not found."
    assert raised.value.hint == (
        "Install Blender, or set its path on the Tools page; `ctstudio doctor` shows what is "
        "missing."
    )
    assert fake.calls == []


def _rename_fails(monkeypatch: pytest.MonkeyPatch, source: str, times: int) -> list[float]:
    """``times`` PermissionErrors for renames of ``source`` ("exports" or "staged"); returns
    the waits between tries."""
    real = Path.rename
    left = [times]

    def rename(self: Path, target: Path) -> Path:
        name = "staged" if self.name.startswith(".exports-") else self.name
        name = "old" if self.name.endswith(".old") else name
        if name == source and left[0] > 0:
            left[0] -= 1
            raise PermissionError(13, "Access is denied")
        return real(self, target)

    waits: list[float] = []
    monkeypatch.setattr(Path, "rename", rename)
    monkeypatch.setattr(folder_swap, "sleep", waits.append)
    return waits


@pytest.mark.parametrize("failing", ["exports", "staged"])
def test_exports_that_cannot_be_put_in_place_keep_the_old_ones(
    tmp_path: Path, fake: ExportingBlender, monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    exports = _old_exports(root)
    node = _step(root, manifest)
    waits = _rename_fails(monkeypatch, failing, 99)
    issue = _failed(node, root, manifest).issue
    assert issue.code == "EXPORT_WRITE_FAILED"
    assert issue.message == "Could not put the new Blender exports in place: Access is denied."
    assert issue.hint == "Close programs using files in .ctstudio/exports, then build again."
    assert waits == [0.2] * 4, "five tries, 0.2 s apart"
    assert exports.is_dir()
    assert [(p.name, p.read_bytes()) for p in exports.iterdir()] == [
        ("old.dae", b"last good export")
    ]
    assert _staging_left(root) == ["logs"]
    assert len(fake.calls) == 1


@pytest.mark.parametrize("failing", ["exports", "staged"])
def test_a_rename_refused_for_a_moment_is_tried_again(
    tmp_path: Path, fake: ExportingBlender, monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    exports = _old_exports(root)
    node = _step(root, manifest)
    waits = _rename_fails(monkeypatch, failing, 4)
    _run(node, root, manifest)
    assert waits == [0.2] * 4
    assert (exports / "course.dae").is_file() and not (exports / "old.dae").exists()
    assert _staging_left(root) == ["logs"]


def test_the_last_good_export_a_crash_left_aside_is_put_back_first(
    tmp_path: Path, fake: ExportingBlender
) -> None:
    """A crash between the swap's two renames leaves ``exports`` missing and the old
    folder beside it; the newest one comes back, so a failing export still keeps it."""
    root = _root(tmp_path)
    manifest = project(root)
    older, newer = root / ".ctstudio" / ".exports-a.old", root / ".ctstudio" / ".exports-b.old"
    for folder, data in ((newer, b"newest good"), (older, b"older good")):
        folder.mkdir(parents=True)
        (folder / "course.dae").write_bytes(data)
    os.utime(older, ns=(1_000_000_000, 1_000_000_000))
    fake.error = Cancelled("Blender")
    with pytest.raises(Cancelled):
        _run(_step(root, manifest), root, manifest)
    exports = root / ".ctstudio" / "exports"
    assert exports.is_dir(), "the last good export was not put back"
    assert [(p.name, p.read_bytes()) for p in exports.iterdir()] == [("course.dae", b"newest good")]
    assert _staging_left(root) == ["logs"]


@pytest.mark.parametrize(
    ("collections", "part", "name"),
    [({"course": ""}, "course_model", "course model"), ({"kcl": ""}, "kcl", "collision")],
)
def test_a_part_without_a_collection_is_not_exported(
    tmp_path: Path, fake: ExportingBlender, collections: dict[str, str], part: str, name: str
) -> None:
    root = _root(tmp_path)
    manifest = changed(project(root), collections)
    issue = _failed(_step(root, manifest), root, manifest).issue
    assert (issue.severity, issue.code, issue.component, issue.source) == (
        "error",
        "EXPORT_NO_COLLECTION",
        part,
        "blender_export",
    )
    assert issue.message == f"The {name} is made in Blender but has no collection chosen."
    assert issue.hint == (
        "Choose its collection in Project → Blender collections… (Review mapping… on the "
        "Blender source card), or set the part to manual mode."
    )
    assert fake.calls == []


def test_two_different_textures_under_one_name_fail_the_export(
    tmp_path: Path, fake: ExportingBlender
) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    exports = _old_exports(root)
    for folder, data in (("course", b"course road"), ("sky", b"sky road")):
        (root / folder).mkdir()
        (root / folder / "road.png").write_bytes(data)
    fake.textures = {"course.dae": (root / "course/road.png",)}
    fake.textures["vrcorn_model.dae"] = (root / "sky/road.png",)
    issue = _failed(_step(root, manifest), root, manifest).issue
    assert (issue.code, issue.component) == ("EXPORT_TEXTURE_CLASH", "blender_export")
    assert issue.message == (
        "course.dae and vrcorn_model.dae both use a texture file named road.png, but the "
        "images differ, so one would replace the other."
    )
    assert issue.hint == (
        "Rename one of the two image files (and pick it again in Blender if it loses its "
        "link), then build again."
    )
    assert [p.name for p in exports.iterdir()] == ["old.dae"], "the last good export is kept"
    assert _staging_left(root) == ["logs"]


def test_one_texture_shared_by_two_exports_is_fine(tmp_path: Path, fake: ExportingBlender) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    (root / "road.png").write_bytes(b"road")
    fake.textures = {"course.dae": (root / "road.png",), "vrcorn_model.dae": (root / "road.png",)}
    try:
        _run(_step(root, manifest), root, manifest)
        problem = None
    except StepFailed as exc:
        problem = exc.issue.code
    assert problem is None, "one image used by both exports is not a clash"
    assert (root / ".ctstudio/exports/road.png").read_bytes() == b"road"


def test_folders_left_by_an_interrupted_export_are_removed(
    tmp_path: Path, fake: ExportingBlender
) -> None:
    root = _root(tmp_path)
    manifest = project(root)
    _old_exports(root)
    for name in (".exports-abc", ".exports-abc.old"):
        (root / ".ctstudio" / name / "deep").mkdir(parents=True)
    (root / ".ctstudio" / "keep-me").mkdir()
    _run(_step(root, manifest), root, manifest)
    assert _staging_left(root) == ["keep-me", "logs"]
    assert len(fake.calls) == 1
