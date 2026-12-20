"""P7-T05e1: the Materials window's Filter and LOD bias, read from the built course model.

Synthetic projects (``test_materials_service``'s DAE and pictures) with a hand-built staged
model (``brres_build``) recorded in state.json as CT Studio records a build; no tools.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from brres_build import Lay, Mat, Mdl, Tex, build
from editor_owner_helpers import outcome
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_mode_visual import dark_palette
from test_mapping_dialog_visual import picture
from test_materials_dialog import materials, materials_project
from test_materials_service import DAE
from textures_helpers import course_project

from ctstudio.core.components import state
from ctstudio.core.components.status import settings_key
from ctstudio.core.formats.brres import BrresLayer, MagFilter, MinFilter
from ctstudio.core.materials.rules import MaterialRule
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.project import Project
from ctstudio.gui import material_filters as mf
from ctstudio.gui.materials_model import FILTER, LOD, MaterialsModel
from ctstudio.gui.materials_service import MaterialsService, MaterialsSnapshot

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
TIP = Qt.ItemDataRole.ToolTipRole


def layer(
    texture: str = "road",
    minf: MinFilter = "lin_mip_lin",
    magf: MagFilter = "linear",
    bias: float = 0,
) -> BrresLayer:
    return BrresLayer(texture, "repeat", "repeat", minf, magf, bias)


def test_every_filter_reads_as_words() -> None:
    assert [mf.filter_words(layer(minf=m)) for m in mf.MIN_WORDS] == [
        "Sharp",
        "Smooth",
        "Sharp, mipmaps",
        "Smooth, mipmaps",
        "Sharp, blended mipmaps",
        "Smooth, blended mipmaps",
    ]
    assert mf.filter_words(layer(minf="linear", magf="near")) == "Smooth; blocky up close"
    assert [mf.bias_words(layer(bias=b)) for b in (0.0, -1.0, 0.5, -0.25)] == [
        "0",
        "-1",
        "0.5",
        "-0.25",
    ]


def test_cells_for_each_case() -> None:
    not_built = (mf.NOT_BUILT, mf.NOT_BUILT_TIP)
    assert mf.cells((layer(),), built=False) == (not_built, not_built)
    gone = (mf.NOT_IN_BUILD, mf.NOT_IN_BUILD_TIP)
    assert mf.cells(None, built=True) == (gone, gone)
    none = (mf.NO_PICTURES, mf.NO_PICTURES_TIP)
    assert mf.cells((), built=True) == (none, none)
    same = mf.cells((layer("road", bias=-1), layer("lines", bias=-1)), built=True)
    assert same == (
        (
            "Smooth, blended mipmaps",
            f"road: Smooth, blended mipmaps\nlines: Smooth, blended mipmaps\n{mf.KEPT}",
        ),
        ("-1", f"road: -1\nlines: -1\n{mf.KEPT}"),
    )
    mixed = mf.cells((layer("road", "near"), layer("", bias=2)), built=True)
    assert mixed == (
        (mf.VARIES, f"road: Sharp\n(no picture): Smooth, blended mipmaps\n{mf.KEPT}"),
        (mf.VARIES, f"road: 0\n(no picture): 2\n{mf.KEPT}"),
    )


def rule(name: str, ident: str) -> MaterialRule:
    return MaterialRule(
        *(name, ident, (), (), "opaque", "default", "front", "default"),
        *("repeat", "repeat", "default", "default", False),
    )


def test_the_built_material_is_found_by_name_or_by_id() -> None:
    rules = [rule("Road Main", "Road_Main"), rule("window", "window"), rule("fence", "fence")]
    road, glass = (layer("road"),), (layer("glass"),)
    assert mf.built_layers(None, rules) is None
    by_name = {"Road Main": road, "window": glass}  # RiiStudio CLI: Blender's names
    assert mf.built_layers(by_name, rules) == (road, glass, None)
    by_id = {"Road_Main": road, "window": glass}  # ABMatt: the DAE ids
    assert mf.built_layers(by_id, rules) == (road, glass, None)
    tie = {"Road Main": road, "Road_Main": glass}  # as many each way: the name wins
    assert mf.built_layers(tie, rules) == (road, None, None)


BUILT, _ = build(
    [
        Mdl(
            "course",
            (
                Mat("Road Main", layers=(Lay("road", min_filter=5, lod_bias=-1.0),)),
                Mat("window", layers=(Lay("glass", min_filter=1, mag_filter=0, lod_bias=0.0),)),
                Mat("fence", layers=(Lay("fence"), Lay("road", min_filter=0, lod_bias=0.5))),
            ),
        )
    ],
    [Tex("road"), Tex("glass"), Tex("fence")],
)


def built(project: Project, data: bytes = BUILT) -> Path:
    """The staged course model and state.json as a build that made it leaves them."""
    staged = project.root / ".ctstudio" / "stage" / "course_model.brres"
    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.write_bytes(data)
    record = state.record(
        project.root, settings_key(project.manifest, "course_model"), (staged,), ()
    )
    state.save_state(project.root, state.ProjectState({"course_model": record}))
    return staged


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    with course_project(tmp_path, ("road.png", "glass.png", "fence.png")) as opened:
        (opened.root / ".ctstudio" / "exports" / "course.dae").write_text(DAE, encoding="utf-8")
        yield opened


def test_the_service_reads_the_built_layers(project: Project) -> None:
    assert MaterialsService().load(project).built is None  # nothing built yet
    staged = built(project)
    found = MaterialsService().load(project).built
    assert found is not None and sorted(found) == ["Road Main", "fence", "window"]
    assert [x.min_filter for x in found["fence"]] == ["lin_mip_lin", "near"]
    staged.write_bytes(BUILT[:100])  # changed since the build (and unreadable)
    assert MaterialsService().load(project).built is None
    built(project, BUILT[:100])  # CT Studio made it, but its reader cannot read it
    loaded = outcome(lambda: MaterialsService().load(project))
    assert isinstance(loaded, MaterialsSnapshot), loaded
    assert loaded.built is None and len(loaded.materials) == 3  # the rest still loads


def test_the_table_shows_them_read_only(qapp: QApplication, project: Project) -> None:
    del qapp
    built(project)
    model = MaterialsModel()
    model.load(MaterialsService().load(project))
    shown = [(model.index(r, FILTER).data(), model.index(r, LOD).data()) for r in range(3)]
    assert shown == [
        ("Smooth, blended mipmaps", "-1"),
        ("Smooth; blocky up close", "0"),
        (mf.VARIES, mf.VARIES),
    ]
    assert (
        model.index(2, FILTER).data(TIP)
        == f"fence: Smooth, blended mipmaps\nroad: Sharp\n{mf.KEPT}"
    )
    assert model.index(0, LOD).data(TIP) == f"road: -1\n{mf.KEPT}"
    for column in (FILTER, LOD):
        assert not model.flags(model.index(0, column)) & Qt.ItemFlag.ItemIsEditable
        assert model.headerData(column, Qt.Orientation.Horizontal, TIP) == (
            mf.FILTER_TIP if column == FILTER else mf.LOD_TIP
        )
    model.edit_rows([0], cull="back")  # an unsaved edit keeps the last build's values
    assert model.index(0, FILTER).data() == "Smooth, blended mipmaps"


def cells_of(project: Project) -> list[str]:
    model = MaterialsModel()
    model.load(MaterialsService().load(project))
    return [model.index(row, column).data() for row in range(3) for column in (FILTER, LOD)]


SHOWN = ["Smooth, blended mipmaps", "-1", "Smooth; blocky up close", "0", mf.VARIES, mf.VARIES]


def test_before_a_build_and_after_settings_changed(qapp: QApplication, project: Project) -> None:
    del qapp
    model = MaterialsModel()
    model.load(MaterialsService().load(project))
    assert model.index(1, FILTER).data() == mf.NOT_BUILT
    assert model.index(1, LOD).data(TIP) == mf.NOT_BUILT_TIP
    staged = built(project)
    assert cells_of(project) == SHOWN
    service = MaterialsService()
    saved = service.save(project, service.load(project), {"fence": MaterialOverride(cull="back")})
    assert saved.overrides == {"fence": MaterialOverride(cull="back")}
    assert cells_of(project) == SHOWN  # a saved setting changes no filter: still as built
    course = replace(project.manifest.components.course_model, backend="abmatt")
    components = replace(project.manifest.components, course_model=course)
    project.save(replace(project.manifest, components=components))
    assert cells_of(project) == SHOWN  # nor another backend: the file's names are read
    staged.write_bytes(BUILT + b"\0")  # changed outside CT Studio
    assert cells_of(project) == [mf.NOT_BUILT] * 6


@pytest.mark.parametrize("course_first", [True, False])
def test_only_the_course_model_is_read(project: Project, course_first: bool) -> None:
    course = Mdl("course", (Mat("window", layers=(Lay("glass", min_filter=0),)),))
    other = Mdl("other", (Mat("window", layers=(Lay("glass", min_filter=1),)),))
    two, _ = build([course, other] if course_first else [other, course], [Tex("glass")])
    built(project, two)
    found = MaterialsService().load(project).built
    assert found is not None and [x.min_filter for x in found["window"]] == ["near"]


def test_the_dark_palette_greys_out_disabled_text(qapp: QApplication) -> None:
    original = dark_palette(qapp)
    try:
        palette = qapp.palette()
        role = QPalette.ColorRole.ButtonText
        assert palette.color(QPalette.ColorGroup.Disabled, role) != palette.color(
            QPalette.ColorGroup.Active, role
        )
    finally:
        qapp.setPalette(original)


@pytest.mark.parametrize("theme", ["", "-dark"])
def test_screenshots(qtbot: QtBot, tmp_path: Path, theme: str) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    original = dark_palette(app) if theme else app.palette()
    try:
        made = materials_project(tmp_path / "a")
        built(made)
        with materials(qtbot, made) as (dialog, _services):
            assert dialog.model.index(0, FILTER).data() == "Smooth, blended mipmaps"
            picture(qtbot, dialog, tmp_path / "shots", f"p7-t05e1-materials-built{theme}.png")
    finally:
        app.setPalette(original)
    assert [p.name for p in (tmp_path / "shots").iterdir()] == [
        f"p7-t05e1-materials-built{theme}.png"
    ]
