"""The BRRES reader (P7-T01a) on what the real tools make from the fixture model.

Each case checks the reader against the tool's own view of the same file: rszst's
``brres-to-json``, ABMatt's ``-c info`` and the DAE's triangle counts. It also pins the
fact the default backend rests on (ADR-004): rszst cannot read a model ABMatt converted,
but still reads an rszst model that ABMatt only edited.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ctstudio.core.formats.brres import CullMode, ModelInfo, read_model
from ctstudio.core.tools.abmatt import convert_model
from ctstudio.core.tools.abmatt_edit import MaterialEdit, edit_materials
from ctstudio.core.tools.riistudio import RiiStudioError, brres_to_json, dump_presets, import_brres

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

INPUTS = ROOT / "tests" / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")
JSON_CULL = {"None": "none", "Front": "outside", "Back": "inside", "All": "all"}
GX_FORMATS = {"CMPR": 14}
ABMATT_CULL: dict[str, CullMode] = {c: c for c in ("none", "outside", "inside", "all")}
JSON_WRAP = {"Clamp": "clamp", "Repeat": "repeat", "Mirror": "mirror"}
JSON_FILTER = {"Near": "near", "Linear": "linear"}  # the mipmap filters keep their own names

pytestmark = [pytest.mark.integration, pytest.mark.timeout(300)]
needs_rszst = pytest.mark.skipif(not tp.RSZST.is_file(), reason="pinned rszst not bootstrapped")
needs_abmatt = pytest.mark.skipif(
    not tp.ABMATT.is_file() or not tp.WIMGT.is_file(),
    reason="Requires ABMatt 1.3.2 and Wiimm 2.42a",
)


@pytest.fixture
def dae(tmp_path: Path) -> Path:
    folder = tmp_path / "model"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder / "course.dae"


def dae_triangles(dae: Path) -> int:
    counts = re.findall(r'<triangles\b[^>]*\bcount="(\d+)"', dae.read_text(encoding="utf-8"))
    assert len(counts) == 4, counts
    return sum(int(count) for count in counts)


def tool_view(model: Path, work: Path) -> dict[str, object]:
    """What rszst's own JSON says about the textures and materials of ``model``."""
    json_path, _ = brres_to_json(model, work / f"{model.stem}.json", executable=tp.RSZST)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    [mdl0] = data["models"]
    return {
        "textures": [
            (t["name"], t["width"], t["height"], t["format"], t["number_of_images"] - 1)
            for t in data["textures"]
        ],
        "materials": [(m["name"], m["xlu"], JSON_CULL[m["cullMode"]]) for m in mdl0["materials"]],
        "polygons": len(mdl0["meshes"]),
        "layers": [
            [
                (
                    s["mTexture"],
                    JSON_WRAP[s["mWrapU"]],
                    JSON_WRAP[s["mWrapV"]],
                    JSON_FILTER.get(s["mMinFilter"], s["mMinFilter"]),
                    JSON_FILTER[s["mMagFilter"]],
                    s["mLodBias"],
                )
                for s in m["samplers"]
            ]
            for m in mdl0["materials"]
        ],
    }


def reader_view(info: ModelInfo) -> dict[str, object]:
    [mdl0] = info.models
    return {
        "textures": [
            (t.name, t.width, t.height, GX_FORMATS[t.format], t.mipmaps) for t in info.textures
        ],
        "materials": [(m.name, m.translucent, m.cull) for m in mdl0.materials],
        "polygons": mdl0.polygons,
        "layers": [
            [
                (x.texture, x.wrap_s, x.wrap_t, x.min_filter, x.mag_filter, x.lod_bias)
                for x in m.layers
            ]
            for m in mdl0.materials
        ],
    }


@needs_rszst
@pytest.mark.parametrize(("min_mip", "mipmaps"), [(None, [0, 1, 1, 1]), (8, [2, 3, 3, 3])])
def test_an_rszst_import_reads_as_rszst_itself_reads_it(
    dae: Path, tmp_path: Path, min_mip: int | None, mipmaps: list[int]
) -> None:
    model = import_brres(
        dae,
        tmp_path / "course_model.brres",
        model_name="course",
        min_mip=min_mip,
        executable=tp.RSZST,
    )
    info = read_model(model)
    assert reader_view(info) == tool_view(model, tmp_path)
    assert [t.mipmaps for t in info.textures] == mipmaps
    assert [(t.name, t.width, t.height) for t in info.textures][:1] == [("fence", 32, 64)]
    [mdl0] = info.models
    assert (mdl0.name, mdl0.triangles) == ("course", dae_triangles(dae))
    # Facepoints are the reader's own count (MDL0 info header); no tool prints a total to check
    # it against: rszst's JSON keeps primitives in its binary sidecar and ABMatt 1.3.2's `info`
    # has no polygon key (both measured 2026-12-13). This pins the value measured then.
    assert mdl0.facepoints == 320


@needs_abmatt
def test_an_abmatt_conversion_reads_as_abmatt_itself_reads_it(dae: Path, tmp_path: Path) -> None:
    conversion = convert_model(
        dae,
        tmp_path / "course_model.brres",
        model_name="course",
        executable=tp.ABMATT,
        wimgt=tp.WIMGT,
    )
    info = read_model(conversion.path)
    [mdl0] = info.models
    assert [(m.name, m.translucent, m.cull) for m in mdl0.materials] == [
        (m.material, m.xlu, ABMATT_CULL[m.cull]) for m in conversion.materials
    ]
    # ABMatt's info lists each material's layer names; rszst cannot read this file (below).
    assert [tuple(x.texture for x in m.layers) for m in mdl0.materials] == [
        m.layers for m in conversion.materials
    ]
    layers = {
        (x.wrap_s, x.wrap_t, x.min_filter, x.mag_filter, x.lod_bias)
        for m in mdl0.materials
        for x in m.layers
    }
    assert layers == {("repeat", "repeat", "lin_mip_lin", "linear", 0.0)}  # measured 2026-12-18
    assert (mdl0.name, mdl0.polygons, mdl0.triangles) == ("course", 4, dae_triangles(dae))
    # ABMatt shares vertices differently per platform (392 on Windows, 332 on Linux with
    # 1.3.2), so only the bounds any triangle list obeys are pinned here.
    assert 3 <= mdl0.facepoints <= 3 * mdl0.triangles
    # ABMatt 1.3.2 orders the textures differently on Linux; the reader keeps the file's order.
    sizes = sorted((t.name, t.width, t.height, t.format, t.mipmaps) for t in info.textures)
    assert sizes == [
        ("fence", 32, 64, "CMPR", 2),
        ("grass", 64, 64, "CMPR", 3),
        ("road", 64, 64, "CMPR", 3),
        ("water", 64, 64, "CMPR", 3),
    ]


@needs_rszst
@needs_abmatt
def test_abmatt_edits_on_an_rszst_model_read_as_both_tools_read_them(
    dae: Path, tmp_path: Path
) -> None:
    model = import_brres(
        dae, tmp_path / "course_model.brres", model_name="course", executable=tp.RSZST
    )
    edits = [
        MaterialEdit("fence", "course", cull="none"),
        MaterialEdit("grass", "course", cull="outside"),
        MaterialEdit("road", "course", cull="all"),
        MaterialEdit("water", "course", xlu=True),
    ]
    edited = edit_materials(model, edits, executable=tp.ABMATT, wimgt=tp.WIMGT)
    info = read_model(model)
    assert [(m.name, m.translucent, m.cull) for m in info.models[0].materials] == [
        (m.material, m.xlu, ABMATT_CULL[m.cull]) for m in edited.materials
    ]
    assert [(m.name, m.translucent, m.cull) for m in info.models[0].materials] == [
        ("fence", False, "none"),
        ("grass", False, "outside"),
        ("road", False, "all"),
        ("water", True, "inside"),
    ]
    assert reader_view(info) == tool_view(model, tmp_path)  # rszst still reads it
    presets = dump_presets(model, tmp_path / "captured", executable=tp.RSZST)
    assert [p.name for p in presets] == [
        f"{m}.rspreset" for m in ("fence", "grass", "road", "water")
    ]
    assert all(p.read_bytes().startswith(b"bres") for p in presets)  # P7-T01b captures here


@needs_rszst
@needs_abmatt
def test_rszst_cannot_read_a_model_abmatt_converted(dae: Path, tmp_path: Path) -> None:
    converted = convert_model(
        dae,
        tmp_path / "course_model.brres",
        model_name="course",
        executable=tp.ABMATT,
        wimgt=tp.WIMGT,
    )
    try:
        brres_to_json(converted.path, tmp_path / "a.json", executable=tp.RSZST)
        error: Exception | None = None
    except Exception as exc:
        error = exc
    assert isinstance(error, RiiStudioError), error
    assert "Invalid quantization for normal data: U16" in (error.details or "")
    assert read_model(converted.path).models[0].name == "course"  # the reader still can


@needs_rszst
@needs_abmatt
def test_wrap_and_bias_set_by_abmatt_read_as_rszst_reads_them(dae: Path, tmp_path: Path) -> None:
    """P7-T04b: clamp and mirror on an rszst model (ABMatt ``set layer``, measured 2026-12-18;
    ``minfilter`` is left out: every ABMatt save sets it to match the texture's mipmaps,
    TOOLS.md)."""
    model = import_brres(
        dae, tmp_path / "course_model.brres", model_name="course", executable=tp.RSZST
    )
    commands = "".join(
        f"set layer:{material} {key}:{value} for ^{material}$ in model ^course$\n"
        for material, key, value in (
            ("fence", "uwrap", "clamp"),
            ("fence", "vwrap", "mirror"),
            ("water", "uwrap", "mirror"),
            ("water", "vwrap", "clamp"),
            ("grass", "lodbias", "0.5"),
            ("road", "magfilter", "nearest"),
        )
    )
    (tmp_path / "edit.txt").write_text(commands, encoding="ascii", newline="\n")
    done = subprocess.run(  # noqa: S603 - the pinned ABMatt, fixed argv, no shell
        [str(tp.ABMATT), "-b", model.name, "-f", "edit.txt", "-o"],
        cwd=model.parent,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
        env={**os.environ, "PATH": f"{tp.WIMGT.parent}{os.pathsep}{os.environ.get('PATH', '')}"},
    )
    assert done.returncode == 0, done.stdout + done.stderr
    info = read_model(model)
    assert reader_view(info) == tool_view(model, tmp_path)
    assert [
        (x.texture, x.wrap_s, x.wrap_t, x.mag_filter, x.lod_bias)
        for m in info.models[0].materials
        for x in m.layers
    ] == [
        ("fence", "clamp", "mirror", "linear", -1.0),
        ("grass", "repeat", "repeat", "linear", 0.5),
        ("road", "repeat", "repeat", "near", -1.0),
        ("water", "mirror", "clamp", "linear", -1.0),
    ]
