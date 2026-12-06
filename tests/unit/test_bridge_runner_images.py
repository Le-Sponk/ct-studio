"""P6-T03: the bridge run lists the image files the ``.blend`` uses and the digest of each
texture file an export wrote (stand-in scene)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from bridge_scene_fake import DAE, KCL, failure_of, manifest_of, ok_result, run, setup_job

from ctstudio.blender_bridge.runner import Exported
from ctstudio.core.bridge.job import ExportRequest


def test_the_manifest_lists_each_absolute_image_once_in_order(tmp_path: Path) -> None:
    job_path, scene, job = setup_job(tmp_path, KCL, DAE)
    road, sky = str(tmp_path / "tex é" / "road.png"), str(tmp_path / "sky.png")
    scene.image_files = (sky, road, sky)
    assert manifest_of(job, run(job_path, scene)).images == tuple(sorted((road, sky)))


def test_an_image_blender_cannot_place_on_disk_is_left_out(tmp_path: Path) -> None:
    """A relative path (an image of an unsaved library, say) cannot be checked for changes,
    and a manifest listing it would be refused, failing the whole export."""
    job_path, scene, job = setup_job(tmp_path, KCL)
    road = str(tmp_path / "road.png")
    scene.image_files = ("textures/road.png", "", road, str(tmp_path / "x\x00.png"))
    assert manifest_of(job, run(job_path, scene)).images == (road,)


def test_images_that_cannot_be_listed_stop_the_run(tmp_path: Path) -> None:
    job_path, scene, _job = setup_job(tmp_path, KCL)
    scene.image_files = RuntimeError("bpy.data.images is not available")
    failure = failure_of(job_path, run(job_path, scene))
    assert (failure.stage, failure.kind) == ("blend", None)
    assert failure.message == (
        "The image files of the .blend could not be listed: bpy.data.images is not available."
    )
    assert "Traceback" in failure.details


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_each_export_gives_the_digest_of_its_textures_as_it_left_them(tmp_path: Path) -> None:
    """The skybox export overwrites the course's road.png: each keeps its own digest."""
    sky = ExportRequest("dae", "vrcorn_model.dae", "Skybox")
    job_path, scene, job = setup_job(tmp_path, DAE, KCL, sky)
    textures = Exported(ok_result(textures=["road.png", "gone.png"]))
    scene.results = {"course.dae": textures, "vrcorn_model.dae": textures}
    scene.texture_files = {
        "course.dae": {"road.png": b"course road"},
        "vrcorn_model.dae": {"road.png": b"sky road"},
    }
    course, kcl, skybox = manifest_of(job, run(job_path, scene)).exports
    assert dict(course.texture_sha256) == {"road.png": _sha(b"course road")}
    assert dict(skybox.texture_sha256) == {"road.png": _sha(b"sky road")}
    assert (course.textures, dict(kcl.texture_sha256)) == (("road.png", "gone.png"), {})
