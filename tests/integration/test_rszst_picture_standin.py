"""P7-T05a1: rszst puts a 32x32 checkerboard in place of a picture it cannot read, and the
prepared copy of the export (``course_pictures.prepare_export``) avoids it.

Measured 2026-12-20 (TOOLS.md "Pictures rszst cannot read become a stand-in"): JPG and TGA
pictures, and pictures with a side over 1024 px, become a 32x32 CMPR texture; exit 0.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

from ctstudio.core.formats.brres import read_model
from ctstudio.core.pipelines.brres_backend import ImportOptions
from ctstudio.core.pipelines.course_pictures import prepare_export
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

INPUTS = ROOT / "tests" / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(300),
    pytest.mark.skipif(not tp.RSZST.is_file(), reason="pinned rszst not bootstrapped"),
]


def imported(dae: Path, target: Path) -> list[tuple[str, int, int]]:
    tools = {"rszst": ToolLocation(tp.RSZST, None, "path", "direct")}
    RszstBackend(tools, CancelToken()).import_model(dae, target, "course", ImportOptions(0, 8))
    return sorted((t.name, t.width, t.height) for t in read_model(target).textures)


@pytest.fixture
def export(tmp_path: Path) -> list[Path]:
    """The fixture DAE naming road.jpg, grass.tga and a 2048x1024 fence.png."""
    folder = tmp_path / "exports"
    folder.mkdir()
    text = (INPUTS / "course.dae").read_text(encoding="utf-8")
    text = text.replace(">road.png<", ">road.jpg<").replace(">grass.png<", ">grass.tga<")
    (folder / "course.dae").write_text(text, encoding="utf-8")
    Image.new("RGB", (64, 64), (200, 40, 10)).save(folder / "road.jpg")
    Image.new("RGBA", (64, 32), (10, 200, 10, 255)).save(folder / "grass.tga")
    Image.new("RGBA", (2048, 1024), (250, 250, 0, 255)).save(folder / "fence.png")
    shutil.copyfile(INPUTS / "water.png", folder / "water.png")
    return [folder / n for n in ("road.jpg", "grass.tga", "fence.png", "water.png")]


def test_rszst_puts_a_stand_in_for_pictures_it_cannot_read(
    export: list[Path], tmp_path: Path
) -> None:
    textures = imported(export[0].parent / "course.dae", tmp_path / "raw" / "course_model.brres")
    assert textures == [("fence", 32, 32), ("grass", 32, 32), ("road", 32, 32), ("water", 64, 64)]


def test_the_prepared_copy_imports_every_picture(export: list[Path], tmp_path: Path) -> None:
    prepared = prepare_export(export[0].parent / "course.dae", export, tmp_path / "work")
    assert [n.done for n in prepared.notes] == ["converted", "converted", "smaller"]
    textures = imported(prepared.dae, tmp_path / "out" / "course_model.brres")
    assert textures == [
        ("fence", 1024, 512),
        ("grass", 64, 32),
        ("road", 64, 64),
        ("water", 64, 64),
    ]
