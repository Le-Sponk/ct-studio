"""P7-T09: the fixture track's skybox made from its Blender collection with the real tools.

A project whose skybox is made in auto mode from a copy of the fixture ``.blend`` (its
``Skybox`` collection: an inside-out sphere with the ``sky`` material; every other part is
the user's own file, a stand-in BRRES for the course model) is planned and built the way
the app builds it: Blender exports, the backend the plan chooses (RiiStudio CLI when it can
start it, else ABMatt) builds ``vrcorn_model.brres`` with a model named ``vrcorn``, the
track is packed and ``wszst check`` finds nothing about the skybox. A texture override in
``[components.skybox.textures]`` builds only the skybox again and reaches the built model.
"""

from __future__ import annotations

import dataclasses
import shutil
import sys
from pathlib import Path

import pytest
from test_course_model_build_real import BRRES, FIXTURES, POSTFX, build

from ctstudio.core.bridge.addon import addon_dir
from ctstudio.core.formats.brres import read_model
from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import BuildSettings, Manifest, ProjectInfo, TextureOverride

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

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
FILES = {
    "course_model": "files/course_model.brres",
    "kcl": "files/course.kcl",
    "kmp": "files/course.kmp",
    "minimap": "files/map_model.brres",
    "posteffect": "files/fx",
}
STAGED = Path(".ctstudio") / "stage" / "vrcorn_model.brres"


def project(tmp_path: Path) -> Path:
    root = tmp_path / "Ciël 空"
    (root / "files" / "fx").mkdir(parents=True)
    shutil.copyfile(FIXTURES / "fixture_track_good.blend", root / "course.blend")
    shutil.copytree(FIXTURES / "textures", root / "textures")
    for name in ("course.kcl", "course.kmp"):
        shutil.copyfile(FIXTURES / name, root / "files" / name)
    for name in ("course_model.brres", "map_model.brres"):
        (root / "files" / name).write_bytes(BRRES)
    (root / "files" / "fx" / "posteffect.bblm").write_bytes(POSTFX)
    base = Manifest(
        project=ProjectInfo(name="Ciël", slot="castle_course", blend="course.blend"),
        build=BuildSettings(auto_add=False),
    )
    parts = {
        part: dataclasses.replace(getattr(base.components, part), mode="manual", file=file)
        for part, file in FILES.items()
    }
    manifest = dataclasses.replace(base, components=dataclasses.replace(base.components, **parts))
    assert manifest.components.skybox.mode == "auto"
    assert manifest.blender.collections.skybox == "Skybox"
    manifest_io.save(manifest, root / manifest_io.FILE_NAME)
    return root


def test_the_fixture_skybox_builds_and_the_check_does_not_flag_it(tmp_path: Path) -> None:
    root = project(tmp_path)
    plan, first = build(root)
    sky = next(node for node in plan.graph.nodes if node.id == "stage:skybox")
    assert sky.params["model"] == "vrcorn"
    assert first.ran.index("blender_export") < first.ran.index("stage:skybox")
    assert first.ran[-2:] == ("assemble", "validate")
    assert (root / "build" / "castle_course.szs").is_file()
    assert not [i for i in first.issues if i.severity == "error"], first.issues
    checked = [i for i in first.issues if i.source == "wszst check"]
    assert checked, "the check ran and reported"
    flagged = [i for i in checked if i.component == "skybox" or "vrcorn" in i.message]
    assert flagged == [], flagged
    built = read_model(root / STAGED)
    [model] = built.models
    assert model.name == "vrcorn"
    assert [m.name for m in model.materials] == ["sky"]
    [texture] = built.textures
    assert texture.name == "sky"
    assert (root / ".ctstudio" / "stage" / "course_model.brres").read_bytes() == BRRES

    # A skybox texture override builds the skybox again (the export runs once more to learn
    # its pictures the first time, P6-T03) and reaches the model.
    _plan, learned = build(root)
    assert "stage:skybox" not in learned.ran
    file = root / manifest_io.FILE_NAME
    manifest = manifest_io.load(file)
    override = {"sky.png": TextureOverride(format="RGB5A3", mipmaps=0)}
    skybox = dataclasses.replace(manifest.components.skybox, textures=override)
    manifest_io.save(
        dataclasses.replace(
            manifest, components=dataclasses.replace(manifest.components, skybox=skybox)
        ),
        file,
    )
    _plan, again = build(root)
    assert "stage:skybox" in again.ran
    [texture] = read_model(root / STAGED).textures
    assert (texture.format, texture.mipmaps) == ("RGB5A3", 0)
