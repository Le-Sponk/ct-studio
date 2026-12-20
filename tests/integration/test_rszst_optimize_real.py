"""P7-T05d1: what the real ``rszst optimize`` does to CT Studio's course model.

On the rszst 5.11.5 fixture model (made by the RiiStudio CLI backend with a texture override
and material rules, in a folder whose name is not plain ASCII), optimising keeps every
material, texture and setting as CT Studio's reader reads them, the RiiStudio CLI still reads
the result, and the edits it would capture are the same bytes as before. rszst cannot read
an ABMatt conversion: optimising one fails and leaves it as it was.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from test_course_model_run_real import FILES, INPUTS, NEEDS_RSZST, backend, run, tp
from test_course_model_run_real import pytestmark as REAL_TOOLS

from ctstudio.core.formats.brres import ModelInfo, read_model
from ctstudio.core.pipelines.course_model import BRRES
from ctstudio.core.project.manifest import MaterialOverride, TextureOverride
from ctstudio.core.tools.riistudio import RiiStudioError, brres_to_json, optimize

pytestmark = [*REAL_TOOLS, NEEDS_RSZST]  # ABMatt, Wiimm and the pinned RiiStudio CLI


def made(tmp_path: Path, chosen: str) -> Path:
    export = tmp_path / "export é"
    export.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, export / name)
    target = tmp_path / "stage ü" / BRRES
    run(
        backend(chosen),  # type: ignore[arg-type] - "rszst" or "abmatt"
        export,
        target,
        textures={"road.png": TextureOverride(format="IA8", mipmaps=1)},
        materials={"road": MaterialOverride(cull="none")},
    )
    return target


def same_contents(a: ModelInfo, b: ModelInfo) -> None:
    assert [(m.name, m.materials) for m in a.models] == [(m.name, m.materials) for m in b.models]
    assert a.textures == b.textures


def test_optimising_keeps_the_model_and_its_captured_edits(tmp_path: Path) -> None:
    rszst = backend("rszst")
    model = made(tmp_path, "rszst")
    before = read_model(model)
    rszst.capture_material_state(model, tmp_path / "before")
    after = rszst.optimize(model)
    assert after == read_model(model)
    same_contents(before, after)
    # measured: nothing to gain on a model rszst made (docs/reference/TOOLS.md); a tool
    # update that changes this is worth a look (P13: release optimise)
    assert [m.facepoints for m in after.models] == [m.facepoints for m in before.models]
    [backup] = model.parent.glob(f"{BRRES}.*.bak")
    assert read_model(backup) == before  # the model before it, kept
    brres_to_json(model, tmp_path / "read" / "model.json")  # the RiiStudio CLI reads it
    rszst.capture_material_state(model, tmp_path / "after")
    captured = {p.name: p.read_bytes() for p in (tmp_path / "before").iterdir()}
    assert captured and captured == {p.name: p.read_bytes() for p in (tmp_path / "after").iterdir()}
    again = rszst.optimize(model)  # a second time changes nothing CT Studio reads
    same_contents(after, again)


def test_rszst_cannot_optimise_an_abmatt_conversion(tmp_path: Path) -> None:
    model = made(tmp_path, "abmatt")
    data = model.read_bytes()
    with pytest.raises(RiiStudioError) as failed:
        optimize(model, model, overwrite=True, executable=tp.RSZST)
    assert failed.value.exit_code != 0  # measured: exit -1, "Invalid quantization ... U16"
    assert model.read_bytes() == data and list(model.parent.glob("*.bak")) == []
