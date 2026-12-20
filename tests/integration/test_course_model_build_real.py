"""P7-T05b3: the fixture track's course model built by CT Studio with the real tools.

A project whose course model is made in auto mode from a copy of the fixture ``.blend`` (its
other parts are the user's own files: the generated collision and course data, stand-in
BRRES for the skybox and minimap, a stand-in post-effect file) is planned and built the way
the app builds it: Blender exports, the backend the plan chooses (RiiStudio CLI when it can
start it, else ABMatt) builds the course model, the track is packed and checked with
``wszst check``. The next build skips the course model (the export runs once more to learn
its pictures, P6-T03), the one after skips every step; a texture override edited in
``ctstudio.toml`` builds only the course model again and reaches the built model.
"""

from __future__ import annotations

import dataclasses
import shutil
import struct
import sys
from pathlib import Path

import pytest

from ctstudio.core.bridge.addon import addon_dir
from ctstudio.core.build.events import BuildSummary
from ctstudio.core.build.project_build import BuildPlan, build_project, plan_build
from ctstudio.core.formats.brres import read_model
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import BuildSettings, Manifest, ProjectInfo, TextureOverride
from ctstudio.core.tools.process import CancelToken

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

FIXTURES = ROOT / "tests" / "fixtures" / "generated"
pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(1200),
    pytest.mark.skipif(
        not tp.BLENDER.is_file(), reason=f"local Blender {tp.BLENDER_SERIES} not installed"
    ),
    pytest.mark.skipif(
        not all(p.is_file() for p in (tp.WSZST, tp.WIMGT, tp.WKMPT, tp.ABMATT)),
        reason="Requires Wiimm 2.42a and ABMatt 1.3.2",
    ),
    pytest.mark.skipif(
        not (addon_dir() / "__init__.py").is_file(), reason="add-on not checked out"
    ),
    pytest.mark.skipif(
        not (FIXTURES / "fixture_track_good.blend").is_file(), reason="fixtures not generated"
    ),
]
# A BRRES header with no models (as test_magic.brres): enough for the type check and Wiimm.
BRRES = b"bres\xfe\xff\x00\x00" + struct.pack(">IHH", 0x80, 0x10, 1) + b"root" + bytes(0x6C)
POSTFX = b"PBLM" + struct.pack(">I", 0x50) + bytes(0x48)  # as test_magic.postfx
FILES = {
    "kcl": "files/course.kcl",
    "kmp": "files/course.kmp",
    "minimap": "files/map_model.brres",
    "skybox": "files/vrcorn_model.brres",
    "posteffect": "files/fx",
}
STAGED = Path(".ctstudio") / "stage" / "course_model.brres"


def project(tmp_path: Path) -> tuple[Path, Manifest]:
    root = tmp_path / "Pistë 日本"
    (root / "files" / "fx").mkdir(parents=True)
    shutil.copyfile(FIXTURES / "fixture_track_good.blend", root / "course.blend")
    shutil.copytree(FIXTURES / "textures", root / "textures")
    for name in ("course.kcl", "course.kmp"):
        shutil.copyfile(FIXTURES / name, root / "files" / name)
    for name in ("map_model.brres", "vrcorn_model.brres"):
        (root / "files" / name).write_bytes(BRRES)
    (root / "files" / "fx" / "posteffect.bblm").write_bytes(POSTFX)
    base = Manifest(
        project=ProjectInfo(name="Pistë", slot="castle_course", blend="course.blend"),
        build=BuildSettings(auto_add=False),
    )
    parts = {
        part: dataclasses.replace(getattr(base.components, part), mode="manual", file=file)
        for part, file in FILES.items()
    }
    manifest = dataclasses.replace(base, components=dataclasses.replace(base.components, **parts))
    assert manifest.components.course_model.mode == "auto"
    manifest_io.save(manifest, root / manifest_io.FILE_NAME)
    return root, manifest


def build(root: Path) -> tuple[BuildPlan, BuildSummary]:
    """Plan from ``ctstudio.toml`` as it is now, then build, as the app does."""
    plan = plan_build(root, manifest_io.load(root / manifest_io.FILE_NAME), "test")
    summary = build_project(plan, lambda _event: None, cancel=CancelToken())
    assert summary.outcome == "succeeded", summary
    return plan, summary


def test_the_fixture_course_model_builds_checks_and_skips_then_follows_an_override(
    tmp_path: Path,
) -> None:
    root, _manifest = project(tmp_path)
    plan, first = build(root)
    course = next(node for node in plan.graph.nodes if node.id == "stage:course_model")
    backend = course.params["backend"]
    assert backend == ("rszst" if "rszst" in plan.request.tools else "abmatt")
    if tp.RSZST.is_file():  # preferred when there (on Linux its Wine launcher starts directly)
        assert backend == "rszst"
    assert first.ran[:2] == ("blender_export", "stage:course_model")
    assert first.ran[-2:] == ("assemble", "validate")
    assert (root / "build" / "castle_course.szs").is_file()
    assert not [i for i in first.issues if i.severity == "error"], first.issues
    assert any(i.source == "wszst check" for i in first.issues), "the check ran and reported"
    built = read_model(root / STAGED)
    [model] = built.models
    assert model.name == "course"
    assert {t.name for t in built.textures} >= {"road", "grass", "fence", "water"}

    # The export learns its pictures from its first run, so it runs once more (P6-T03); the
    # course model, which reads those pictures once the export ran, is skipped already.
    _plan, learned = build(root)
    assert learned.ran == ("blender_export",), learned
    _plan, again = build(root)
    assert again.ran == (), again  # nothing changed: every step skipped
    assert again.issues == first.issues

    toml = root / manifest_io.FILE_NAME
    manifest = manifest_io.load(toml)
    table = dataclasses.replace(
        manifest.components.course_model,
        textures={"road.png": TextureOverride(format="IA8", mipmaps=1)},
    )
    manifest_io.save(
        dataclasses.replace(
            manifest, components=dataclasses.replace(manifest.components, course_model=table)
        ),
        toml,
    )
    _plan, edited = build(root)
    assert edited.ran == ("stage:course_model", "assemble", "validate"), edited
    road = next(t for t in read_model(root / STAGED).textures if t.name == "road")
    assert (road.format, road.mipmaps) == ("IA8", 1)
