"""P7-T06b2 with the real tools: extra import arguments change what each importer makes.

The fixture DAE is imported plain and with an argument by the real RiiStudio CLI
(``--no-tristrip``) and the real ABMatt (``no-uvs``); each argument changes the model, and the
model still reads in CT Studio's own reader.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from ctstudio.core.formats.brres import read_model
from ctstudio.core.tools.abmatt import convert_model
from ctstudio.core.tools.riistudio import import_brres

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

FIXTURES = ROOT / "tests" / "fixtures" / "generated"
pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(240),
    pytest.mark.skipif(
        not (tp.ABMATT.is_file() and tp.WIMGT.is_file() and tp.RSZST.is_file())
        or not (FIXTURES / "course.dae").is_file(),
        reason="Requires ABMatt 1.3.2, wimgt, rszst and generated fixtures",
    ),
]


def folder(tmp_path: Path) -> Path:
    made = tmp_path / "Pistë é"
    made.mkdir()
    for name in ("course.dae", "road.png", "grass.png", "water.png", "fence.png"):
        shutil.copyfile(FIXTURES / name, made / name)
    return made


def test_real_rszst_takes_the_project_s_import_options(tmp_path: Path) -> None:
    source = folder(tmp_path) / "course.dae"
    plain, strips = tmp_path / "plain.brres", tmp_path / "strips.brres"
    import_brres(source, plain, model_name="course", mipmaps=0, executable=tp.RSZST)
    extra = ("--no-tristrip",)
    import_brres(source, strips, model_name="course", mipmaps=0, extra=extra, executable=tp.RSZST)
    assert plain.read_bytes() != strips.read_bytes()
    assert [m.name for m in read_model(strips).models] == ["course"]


def test_real_abmatt_leaves_out_an_excluded_part(tmp_path: Path) -> None:
    source = folder(tmp_path) / "course.dae"
    out = tmp_path / "out.brres"
    flags = ("exclude", "course_water")
    convert_model(
        source, out, model_name="course", flags=flags, executable=tp.ABMATT, wimgt=tp.WIMGT
    )
    names = {m.name for m in read_model(out).models[0].materials}
    assert names == {"fence", "grass", "road"}


def test_real_abmatt_takes_the_project_s_convert_words(tmp_path: Path) -> None:
    source = folder(tmp_path) / "course.dae"
    plain, bare = tmp_path / "plain.brres", tmp_path / "bare.brres"
    convert_model(source, plain, model_name="course", executable=tp.ABMATT, wimgt=tp.WIMGT)
    convert_model(
        source, bare, model_name="course", flags=("NO-UVS",), executable=tp.ABMATT, wimgt=tp.WIMGT
    )
    assert plain.read_bytes() != bare.read_bytes()
    assert [m.name for m in read_model(bare).models] == ["course"]
