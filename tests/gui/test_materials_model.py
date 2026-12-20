"""P7-T04d2: the Course materials table (``gui/materials_model.py``) without the window.

Synthetic projects: generated pictures and a hand-written DAE (``test_materials_service``'s);
rows for same-named materials and captured edits are made by replacing the snapshot's
materials. No external tools.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from editor_owner_helpers import outcome
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
from test_materials_service import DAE
from textures_helpers import course_project

from ctstudio.core.materials import rules as rules_module
from ctstudio.core.materials.dae_map import DaeMaterial
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.gui.material_filters import NOT_BUILT
from ctstudio.gui.materials_model import (
    CAPTURED,
    COLUMNS,
    CULL,
    HEADER_TIPS,
    NOTES,
    ROW_ROLE,
    SOURCES,
    TRANSPARENCY,
    WRAP_U,
    WRAP_V,
    MaterialsModel,
)
from ctstudio.gui.materials_service import MaterialsService, MaterialsSnapshot

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]

ROAD_PAIR = (DaeMaterial("Road", "Road", ("road.png",)), DaeMaterial("Road", "Road_001", ()))


@pytest.fixture
def loaded(tmp_path: Path) -> Iterator[MaterialsSnapshot]:
    with course_project(tmp_path, ("road.png", "glass.png", "fence.png")) as project:
        (project.root / ".ctstudio" / "exports" / "course.dae").write_text(DAE, encoding="utf-8")
        yield MaterialsService().load(project)


def with_table(
    snapshot: MaterialsSnapshot,
    table: dict[str, MaterialOverride],
    materials: tuple[DaeMaterial, ...] | None = None,
) -> MaterialsSnapshot:
    manifest = snapshot.details.manifest
    course = replace(manifest.components.course_model, materials=table)
    manifest = replace(manifest, components=replace(manifest.components, course_model=course))
    found = replace(snapshot, details=replace(snapshot.details, manifest=manifest))
    return found if materials is None else replace(found, materials=materials)


def model_of(snapshot: MaterialsSnapshot) -> MaterialsModel:
    model = MaterialsModel()
    model.load(snapshot)
    return model


def texts(model: MaterialsModel, row: int) -> list[object]:
    return [model.index(row, column).data() for column in range(len(COLUMNS))]


def test_table_shape_and_texts(qapp: QApplication, loaded: MaterialsSnapshot) -> None:
    del qapp
    model = model_of(loaded)
    assert (model.rowCount(), model.columnCount()) == (3, 9)
    assert model.rowCount(model.index(0, 0)) == 0 and model.columnCount(model.index(0, 0)) == 0
    assert [model.headerData(c, Qt.Orientation.Horizontal) for c in range(9)] == list(COLUMNS)
    tips = [
        model.headerData(c, Qt.Orientation.Horizontal, Qt.ItemDataRole.ToolTipRole)
        for c in range(9)
    ]
    assert tips == list(HEADER_TIPS)
    assert model.headerData(0, Qt.Orientation.Vertical) is None
    assert model.headerData(0, Qt.Orientation.Horizontal, Qt.ItemDataRole.DecorationRole) is None
    assert texts(model, 0) == [
        *("Road Main", "road.png", "Solid", "Front", "Repeat", "Repeat"),
        *(NOT_BUILT, NOT_BUILT, ""),  # filter and LOD bias: nothing built in this snapshot
    ]
    window = texts(model, 1)
    assert window[:6] == ["window", "glass.png", "See-through", "Front", "Repeat", "Repeat"]
    assert window[NOTES] == rules_module.SEE_THROUGH
    assert model.index(1, 0).data(ROW_ROLE) == model.rules[1] and model.rules[1].name == "window"
    assert model.data(QModelIndex()) is None
    assert model.index(0, 0).data(Qt.ItemDataRole.DecorationRole) is None
    assert not model.changed and model.overrides == {}


def test_tooltips_say_where_a_value_comes_from(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    del qapp
    model = model_of(with_table(loaded, {"fence": MaterialOverride(wrap_u="clamp")}))
    tip = Qt.ItemDataRole.ToolTipRole
    assert model.index(1, TRANSPARENCY).data(tip) == SOURCES["textures"]
    assert model.index(1, CULL).data(tip) == SOURCES["default"]
    assert model.index(2, WRAP_U).data(tip) == SOURCES["yours"] == "Your choice."
    assert model.index(2, WRAP_V).data(tip) == SOURCES["default"]
    assert model.index(1, NOTES).data(tip) == rules_module.SEE_THROUGH
    assert model.index(0, NOTES).data(tip) is None and model.index(0, 0).data(tip) is None


def test_own_choices_are_bold_and_edit_values(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    del qapp
    model = model_of(with_table(loaded, {"fence": MaterialOverride(cull="none", wrap_v="mirror")}))
    font = model.index(2, CULL).data(Qt.ItemDataRole.FontRole)
    assert isinstance(font, QFont) and font.bold()
    assert model.index(2, WRAP_V).data(Qt.ItemDataRole.FontRole) is not None
    assert model.index(2, WRAP_U).data(Qt.ItemDataRole.FontRole) is None
    assert model.index(1, TRANSPARENCY).data(Qt.ItemDataRole.FontRole) is None  # from pictures
    edit = Qt.ItemDataRole.EditRole
    assert [model.index(2, c).data(edit) for c in (TRANSPARENCY, CULL, WRAP_U, WRAP_V)] == [
        "auto",
        "none",
        "auto",
        "mirror",
    ]
    assert model.index(2, 0).data(edit) is None and model.index(2, NOTES).data(edit) is None
    assert texts(model, 2)[3:6] == ["Both", "Repeat", "Mirror"]
    assert rules_module.BOTH_SIDES in model.note(2)


def test_only_settings_are_editable(qapp: QApplication, loaded: MaterialsSnapshot) -> None:
    del qapp
    model = model_of(loaded)
    editable = [bool(model.flags(model.index(0, c)) & Qt.ItemFlag.ItemIsEditable) for c in range(9)]
    assert editable == [False, False, True, True, True, True, False, False, False]


@pytest.mark.parametrize(
    ("column", "value", "texts_after"),
    [
        (TRANSPARENCY, "cutout", ["Cut-out", "Front", "Repeat", "Repeat"]),
        (CULL, "back", ["Solid", "Back", "Repeat", "Repeat"]),
        (WRAP_U, "clamp", ["Solid", "Front", "Stretch edge", "Repeat"]),
        (WRAP_V, "mirror", ["Solid", "Front", "Repeat", "Mirror"]),
    ],
)
def test_set_data_edits_one_setting(
    qapp: QApplication, loaded: MaterialsSnapshot, column: int, value: str, texts_after: list[str]
) -> None:
    del qapp
    model = model_of(loaded)
    seen: list[tuple[int, int, int, int]] = []
    model.dataChanged.connect(
        lambda a, b: seen.append((a.row(), a.column(), b.row(), b.column()))  # type: ignore[no-untyped-call]
    )
    assert model.setData(model.index(0, column), value)
    assert texts(model, 0)[2:6] == texts_after
    assert seen == [(0, 0, 0, NOTES)]
    assert model.changed and set(model.overrides) == {"Road Main"}
    assert model.setData(model.index(0, column), "auto")
    assert not model.changed and model.overrides == {}


@pytest.mark.parametrize(
    ("column", "value"),
    [
        (TRANSPARENCY, "solid"),
        (CULL, "inside"),
        (WRAP_U, 1),
        (WRAP_V, None),
        (0, "x"),
        (NOTES, "x"),
    ],
)
def test_set_data_refuses(
    qapp: QApplication, loaded: MaterialsSnapshot, column: int, value: object
) -> None:
    del qapp
    model = model_of(loaded)
    assert outcome(lambda: model.setData(model.index(0, column), value)) is False
    assert model.overrides == {}


def test_set_data_needs_the_edit_role(qapp: QApplication, loaded: MaterialsSnapshot) -> None:
    del qapp
    model = model_of(loaded)
    assert not model.setData(model.index(0, CULL), "back", Qt.ItemDataRole.DisplayRole)
    assert model.overrides == {}


def test_edit_and_reset_several_rows(qapp: QApplication, loaded: MaterialsSnapshot) -> None:
    del qapp
    model = model_of(with_table(loaded, {"gone": MaterialOverride(cull="back")}))
    model.edit_rows([0, 2], wrap_u="clamp", cull="none")
    assert [r.wrap_u for r in model.rules] == ["clamp", "repeat", "clamp"]
    assert model.overrides == {
        "gone": MaterialOverride(cull="back"),
        "Road Main": MaterialOverride(cull="none", wrap_u="clamp"),
        "fence": MaterialOverride(cull="none", wrap_u="clamp"),
    }
    model.reset_rows([2, 0])
    assert model.overrides == {"gone": MaterialOverride(cull="back")} and not model.changed


@pytest.mark.parametrize(
    ("rows", "chosen", "message"),
    [
        ([3], {"cull": "back"}, "no rows [3] in a table of 3"),
        ([-1], {"cull": "back"}, "no rows [-1] in a table of 3"),
        ([0], {"cull": "inside"}, "cull must be one of auto, front, back, none, not 'inside'"),
    ],
)
def test_wrong_edits_are_refused(
    qapp: QApplication,
    loaded: MaterialsSnapshot,
    rows: list[int],
    chosen: dict[str, str],
    message: str,
) -> None:
    del qapp
    model = model_of(loaded)
    refused = outcome(lambda: model.edit_rows(rows, **chosen))
    assert isinstance(refused, ValueError) and str(refused) == message
    assert model.overrides == {}
    assert isinstance(outcome(lambda: model.reset_rows([5])), ValueError)


def test_nothing_loaded(qapp: QApplication) -> None:
    del qapp
    model = MaterialsModel()
    assert model.rowCount() == 0 and not model.changed and model.rules == ()
    refused = outcome(lambda: model.edit_rows([], cull="back"))
    assert isinstance(refused, ValueError) and str(refused) == "no materials are loaded"


def test_captured_rows_are_read_only(
    qapp: QApplication, loaded: MaterialsSnapshot, monkeypatch: pytest.MonkeyPatch
) -> None:
    del qapp
    real = rules_module.material_rules

    def captured_road(*args: object, **kwargs: object) -> object:
        return real(*args, **{**kwargs, "captured": ("Road Main",)})  # type: ignore[arg-type]

    monkeypatch.setattr("ctstudio.gui.materials_service.material_rules", captured_road)
    model = model_of(with_table(loaded, {"Road Main": MaterialOverride(cull="back")}))
    assert model.rules[0].captured and not model.rules[2].captured
    assert not model.flags(model.index(0, CULL)) & Qt.ItemFlag.ItemIsEditable
    assert not model.setData(model.index(0, CULL), "back")
    model.edit_rows([0, 2], wrap_u="mirror")
    model.reset_rows([0])
    assert model.overrides == {
        "Road Main": MaterialOverride(cull="back"),
        "fence": MaterialOverride(wrap_u="mirror"),
    }
    assert model.note(0) == "Edited in BrawlCrate: the build keeps those edits."
    tip = Qt.ItemDataRole.ToolTipRole
    assert model.index(0, CULL).data(tip) == CAPTURED
    assert model.index(0, CULL).data(Qt.ItemDataRole.FontRole) is None
    assert model.index(0, TRANSPARENCY).data(tip) == CAPTURED
    assert model.index(2, WRAP_U).data(tip) == "Your choice."


def test_notes_for_cutout_and_unread_pictures(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    del qapp
    unread = replace(loaded, alpha={"glass.png": "binary", "fence.png": "none"})
    model = model_of(unread)
    assert model.note(0) == "Cannot read road.png, so this material's transparency is not known."
    assert model.note(1) == (
        "Cut-out is built as not see-through for now; whether its clear pixels stay clear is "
        "not checked yet."
    )
    two = replace(loaded, materials=(DaeMaterial("pair", "pair", ("a.png", "b.png")),), alpha={})
    assert model_of(two).note(0) == (
        "Cannot read a.png, b.png, so this material's transparency is not known."
    )
    assert texts(model, 1)[2] == "Cut-out"
    empty = model_of(replace(loaded, materials=(DaeMaterial("bare", "bare", ()),)))
    assert texts(empty, 0)[:2] == ["bare", "—"]


def test_overrides_are_a_copy_and_a_second_load_replaces_everything(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    del qapp
    model = model_of(loaded)
    model.overrides["x"] = MaterialOverride(cull="back")
    assert model.overrides == {}
    model.edit_rows([0], cull="back")
    model.load(with_table(loaded, {"fence": MaterialOverride(cull="none")}))
    assert model.overrides == {"fence": MaterialOverride(cull="none")} and not model.changed
    assert model.rules[0].cull == "front"


def test_an_edit_that_changes_nothing_signals_nothing(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    del qapp
    model = model_of(with_table(loaded, {"fence": MaterialOverride(cull="back")}))
    seen: list[object] = []
    edited: list[bool] = []
    model.dataChanged.connect(lambda *a: seen.append(a))  # type: ignore[no-untyped-call]
    model.edited.connect(lambda: edited.append(model.changed))
    model.edit_rows([2], cull="back")
    assert (seen, edited) == ([], [])
    model.edit_rows([0], cull="front")  # the effective value, but now your choice: stored
    assert len(seen) == 1 and edited == [True]
    assert model.overrides["Road Main"] == MaterialOverride(cull="front")


def test_edited_fires_when_only_the_table_changes(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    """Review O2: an empty override dropped changes no cell; a Save button must still see it."""
    del qapp
    model = model_of(with_table(loaded, {"fence": MaterialOverride()}))
    seen: list[object] = []
    edited: list[bool] = []
    model.dataChanged.connect(lambda *a: seen.append(a))  # type: ignore[no-untyped-call]
    model.edited.connect(lambda: edited.append(model.changed))
    model.reset_rows([2])
    assert seen == [] and edited == [True] and model.overrides == {}
