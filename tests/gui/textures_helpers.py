"""Course textures test projects (P7-T03b/c): generated pictures and the export manifest the
course model's Blender export would write. No external tools."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PIL import Image

from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.project.project import Project

PICTURES = {  # name → size, colour
    "road.png": ((64, 32), (200, 40, 10, 255)),
    "glass.png": ((64, 64), (90, 90, 250, 128)),
    "fence.png": ((100, 60), (10, 10, 10, 255)),  # not a power of two: a note
    "big.png": ((1024, 1024), (30, 160, 30, 255)),
    "small.png": ((16, 16), (1, 2, 3, 128)),  # one mipmap: 16 -> 8 px
}
COURSE = ("road.png", "glass.png", "fence.png")


def course_project(folder: Path, names: Sequence[str] = COURSE) -> Project:
    project = Project.create(folder / "Texturen é 空", "Texturen")
    exports = project.root / ".ctstudio" / "exports"
    exports.mkdir(parents=True)
    for name in names:
        if name in PICTURES:
            size, colour = PICTURES[name]
            Image.new("RGBA", size, colour).save(exports / name)
        else:
            (exports / name).write_bytes(b"not a picture")  # an unreadable picture
    results = (ExportResult("dae", "course.dae", 4, 8, 0.1, textures=tuple(names)),)
    write_manifest(exports / "export_manifest.json", ExportManifest("5", "1", "x", results, 1.0))
    return project
