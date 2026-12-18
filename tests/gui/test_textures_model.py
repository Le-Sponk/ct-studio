"""P7-T03b: the Course textures table (``gui/textures_model.py``) without the window."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from editor_owner_helpers import outcome
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication
from textures_helpers import COURSE, course_project

from ctstudio.core.project.manifest import MAX_MIPMAPS, TextureOverride
from ctstudio.gui.textures_model import (
    COLUMNS,
    FORMAT,
    HEADER_TIPS,
    MIPMAPS,
    NOTES,
    ROW_ROLE,
    TexturesFilter,
    TexturesModel,
    mipmaps_text,
    notes,
    size_text,
)
from ctstudio.gui.textures_service import TexturesService, TexturesSnapshot

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]


def snapshot(
    folder: Path,
    overrides: dict[str, TextureOverride] | None = None,
    names: tuple[str, ...] = COURSE,
) -> TexturesSnapshot:
    with course_project(folder, names) as project:
        loaded = TexturesService().load(project)
    if overrides is None:
        return loaded
    manifest = loaded.details.manifest
    course = replace(manifest.components.course_model, textures=overrides)
    manifest = replace(manifest, components=replace(manifest.components, course_model=course))
    return replace(loaded, details=replace(loaded.details, manifest=manifest))


def model_of(
    folder: Path,
    overrides: dict[str, TextureOverride] | None = None,
    names: tuple[str, ...] = COURSE,
) -> TexturesModel:
    model = TexturesModel()
    model.load(snapshot(folder, overrides, names))
    return model


@pytest.mark.parametrize(
    ("size", "text"),
    [
        (None, "—"),
        (0, "0 B"),
        (1023, "1023 B"),
        (1024, "1.0 KiB"),
        (1024 * 1024 - 1, "1024.0 KiB"),
        (1024 * 1024, "1.0 MiB"),
        (5 * 1024 * 1024 + 300_000, "5.3 MiB"),
    ],
)
def test_size_text(size: int | None, text: str) -> None:
    assert size_text(size) == text


def test_table_shape_and_roles(qapp: QApplication, tmp_path: Path) -> None:
    del qapp  # the thumbnails' icons need one
    model = model_of(tmp_path)
    assert (model.rowCount(), model.columnCount()) == (3, len(COLUMNS))
    assert model.rowCount(model.index(0, 0)) == 0 and model.columnCount(model.index(0, 0)) == 0
    header = [model.headerData(c, Qt.Orientation.Horizontal) for c in range(len(COLUMNS))]
    assert header == list(COLUMNS)
    assert model.headerData(0, Qt.Orientation.Vertical) is None
    tips = [
        model.headerData(c, Qt.Orientation.Horizontal, Qt.ItemDataRole.ToolTipRole)
        for c in range(len(COLUMNS))
    ]
    assert tips == list(HEADER_TIPS) and all(tips)
    assert model.headerData(0, Qt.Orientation.Vertical, Qt.ItemDataRole.ToolTipRole) is None
    assert model.headerData(0, Qt.Orientation.Horizontal, Qt.ItemDataRole.FontRole) is None
    road = model.index(0, 0)
    assert road.data(ROW_ROLE) is model.rows[0]
    assert road.data(Qt.ItemDataRole.ToolTipRole) == str(model.rows[0].path)
    assert model.index(0, NOTES).data(Qt.ItemDataRole.ToolTipRole) is None  # nothing to say
    assert model.index(2, NOTES).data(Qt.ItemDataRole.ToolTipRole) == notes(model.rows[2])
    assert model.index(0, FORMAT).data(Qt.ItemDataRole.EditRole) == "CMPR"
    assert model.index(0, MIPMAPS).data(Qt.ItemDataRole.EditRole) == 2
    assert model.index(0, 1).data(Qt.ItemDataRole.EditRole) is None
    assert model.index(0, 1).data(Qt.ItemDataRole.DecorationRole) is None
    assert model.index(0, FORMAT).data(Qt.ItemDataRole.FontRole) is None
    assert model.data(QModelIndex()) is None
    assert not model.changed


def test_only_format_and_mipmaps_are_editable(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path)
    editable = [
        c for c in range(len(COLUMNS)) if model.index(0, c).flags() & Qt.ItemFlag.ItemIsEditable
    ]
    assert editable == [FORMAT, MIPMAPS]


@pytest.mark.parametrize(
    ("column", "value"),
    [
        (FORMAT, "C8"),  # valid in the manifest, not encodable
        (FORMAT, "cmpr"),
        (FORMAT, 3),
        (MIPMAPS, -1),
        (MIPMAPS, 11),
        (MIPMAPS, 10.0),
        (MIPMAPS, True),
        (MIPMAPS, "2"),
        (1, "IA8"),
    ],
)
def test_set_data_refuses(qapp: QApplication, tmp_path: Path, column: int, value: object) -> None:
    del qapp
    model = model_of(tmp_path)
    assert outcome(lambda: model.setData(model.index(0, column), value)) is False
    assert model.overrides == {} and not model.changed


def test_set_data_needs_the_edit_role(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path)
    assert not model.setData(model.index(0, FORMAT), "IA8", Qt.ItemDataRole.DisplayRole)
    assert model.setData(model.index(0, FORMAT), "IA8")
    assert model.overrides == {"road.png": TextureOverride(format="IA8")} and model.changed
    bold = model.index(0, FORMAT).data(Qt.ItemDataRole.FontRole)
    assert bold is not None and bold.bold()
    assert model.index(0, MIPMAPS).data(Qt.ItemDataRole.FontRole) is None


def test_an_edit_signals_every_cell(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path)
    signalled: list[tuple[object, ...]] = []

    def record(*args: object) -> None:
        signalled.append(args)

    model.dataChanged.connect(record)
    assert model.setData(model.index(1, MIPMAPS), 0)
    assert len(signalled) == 1
    first, last = signalled.pop()[:2]
    assert isinstance(first, QModelIndex) and isinstance(last, QModelIndex)
    assert (first.row(), first.column(), last.row(), last.column()) == (1, 0, 1, len(COLUMNS) - 1)
    model.edit_rows([0, 2], format="IA8")
    first, last = signalled.pop()[:2]
    assert isinstance(first, QModelIndex) and isinstance(last, QModelIndex)
    assert (first.row(), last.row(), last.column()) == (0, 2, len(COLUMNS) - 1)
    model.edit_rows([1], mipmaps=0)  # the same again: nothing changes
    assert signalled == [] and model.overrides == {
        "glass.png": TextureOverride(mipmaps=0),
        "road.png": TextureOverride(format="IA8"),
        "fence.png": TextureOverride(format="IA8"),
    }


type Edit = tuple[list[int], str | None, int | None]  # rows, format, mipmaps; None, None: reset


@pytest.mark.parametrize(
    "edit",
    [
        ([0], "BAD", None),
        ([0], "C4", None),  # valid in the manifest, not encodable
        ([0, 1], None, 11),
        ([0], None, True),  # a bool is not a count
        ([0, 3], "IA8", None),
        ([-1], "IA8", None),
        ([3], None, None),
        ([-1], None, None),
    ],
)
def test_wrong_edits_are_refused(qapp: QApplication, tmp_path: Path, edit: Edit) -> None:
    del qapp
    model = model_of(tmp_path, {"glass.png": TextureOverride(mipmaps=0)})
    rows, format, mipmaps = edit

    def change() -> None:
        if format is None and mipmaps is None:
            model.reset_rows(rows)
        else:
            model.edit_rows(rows, format=format, mipmaps=mipmaps)

    refused = outcome(change)
    assert isinstance(refused, ValueError), refused
    assert model.overrides == {"glass.png": TextureOverride(mipmaps=0)} and not model.changed


def test_unsupported_and_unreadable_rows(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(
        tmp_path,
        {"road.png": TextureOverride(format="C8"), "gone.png": TextureOverride(format="I4")},
    )
    road = model.rows[0]
    assert not road.supported and road.size is None
    assert notes(road) == "CT Studio cannot encode C8 textures. Choose another format."
    assert model.index(0, 6).data() == "—"
    model.reset_rows([0])
    assert model.overrides == {"gone.png": TextureOverride(format="I4")}  # kept, not shown
    assert model.rows[0].supported


def test_the_most_mipmaps_are_allowed(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path)
    assert outcome(lambda: model.edit_rows([0, 1], mipmaps=MAX_MIPMAPS)) is None
    assert model.overrides == {
        "road.png": TextureOverride(mipmaps=MAX_MIPMAPS),
        "glass.png": TextureOverride(mipmaps=MAX_MIPMAPS),
    }


def test_reset_several_rows(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path)
    model.edit_rows([0, 1, 2], format="IA8")
    model.reset_rows([0, 2])
    assert model.overrides == {"glass.png": TextureOverride(format="IA8")}
    model.reset_rows([1])
    assert model.overrides == {} and not model.changed


def test_own_mipmaps_are_bold(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path)
    model.edit_rows([1], mipmaps=0)

    def bold(column: int) -> bool:
        font = model.index(1, column).data(Qt.ItemDataRole.FontRole)
        return isinstance(font, QFont) and font.bold()

    assert (bold(FORMAT), bold(MIPMAPS)) == (False, True)


def test_overrides_are_a_copy(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path)
    model.overrides["road.png"] = TextureOverride(format="IA8")
    assert model.overrides == {} and not model.changed


def test_a_second_load_replaces_everything(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path / "a")
    model.edit_rows([0], format="IA8")

    def icon_key(row: int) -> int:
        icon = model.index(row, 0).data(Qt.ItemDataRole.DecorationRole)
        assert isinstance(icon, QIcon) and not icon.isNull()
        return icon.cacheKey()

    old = icon_key(0)
    model.load(snapshot(tmp_path / "b", names=("broken.png", "road.png")))
    assert [row.name for row in model.rows] == ["broken.png", "road.png"]
    assert model.overrides == {} and not model.changed
    assert model.index(0, 0).data(Qt.ItemDataRole.DecorationRole) is None  # no thumbnail
    assert icon_key(1) != old  # the new load's thumbnail


@pytest.mark.parametrize(("count", "text"), [(0, "no mipmaps"), (1, "1 mipmap"), (2, "2 mipmaps")])
def test_mipmaps_text(count: int, text: str) -> None:
    assert mipmaps_text(count) == text


def test_recommended_text_of_one_mipmap(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path, names=("small.png",))
    assert model.index(0, 3).data() == "IA8, 1 mipmap"


def test_unsaved_choices_start_from_the_saved_ones(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    saved = {"glass.png": TextureOverride(mipmaps=0)}
    model = model_of(tmp_path, saved)
    assert model.overrides == saved and not model.changed
    model.edit_rows([1], mipmaps=3)  # glass.png's recommendation
    assert model.overrides == {} and model.changed


def test_filter(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path, {"road.png": TextureOverride(format="IA8")})
    shown = TexturesFilter(model)

    def names() -> list[str]:
        return [str(shown.index(r, 0).data()) for r in range(shown.rowCount())]

    assert names() == ["road.png", "glass.png", "fence.png"]
    shown.show_only("changed")
    assert names() == ["road.png"]
    shown.show_only("notes")
    assert names() == ["fence.png"]
    shown.show_only("all")
    assert len(names()) == 3


def test_notes_filter_shows_every_kind_of_note(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    saved = {"road.png": TextureOverride(format="C8"), "glass.png": TextureOverride(extra={"x": 1})}
    model = model_of(tmp_path, saved, names=("road.png", "glass.png", "broken.png"))
    shown = TexturesFilter(model)

    def names() -> list[str]:
        return [str(shown.index(r, 0).data()) for r in range(shown.rowCount())]

    shown.show_only("notes")
    assert names() == ["road.png", "broken.png"]  # unsupported format, unreadable picture
    model.reset_rows([0])
    assert names() == ["broken.png"]
    shown.show_only("changed")
    assert names() == []  # glass.png's entry only holds a key CT Studio does not know


def test_every_column_text(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path, {"glass.png": TextureOverride(format="IA8")})
    texts = [[str(model.index(r, c).data()) for c in range(len(COLUMNS))] for r in range(3)]
    road, glass, fence = model.rows
    assert texts[0][:7] == [
        "road.png",
        "64 x 32",
        "None",
        "CMPR, 2 mipmaps",
        "CMPR",
        "2",
        size_text(road.size),
    ]
    assert texts[1][2:6] == ["See-through", "RGB5A3, 3 mipmaps", "IA8", "3"]
    assert texts[0][NOTES] == "" and texts[2][NOTES] == notes(fence) != ""
    assert glass.overridden and not road.overridden
    icon = model.index(0, 0).data(Qt.ItemDataRole.DecorationRole)
    assert isinstance(icon, QIcon) and not icon.isNull()  # its thumbnail
    assert model.index(0, 1).data(Qt.ItemDataRole.DecorationRole) is None


def test_an_unreadable_picture_has_no_choice(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    model = model_of(tmp_path, names=("road.png", "broken.png"))
    broken = model.rows[1]
    texts = [str(model.index(1, c).data()) for c in range(len(COLUMNS) - 1)]
    assert texts == ["broken.png", "—", "—", "—", "—", "—", "—"]
    assert broken.error is not None and notes(broken) == broken.error.user_message
    assert model.index(1, NOTES).data() == notes(broken)
    assert model.index(1, 0).data(Qt.ItemDataRole.DecorationRole) is None  # no thumbnail
    assert not model.index(1, FORMAT).flags() & Qt.ItemFlag.ItemIsEditable
    assert outcome(lambda: model.setData(model.index(1, FORMAT), "IA8")) is False
    model.edit_rows([0, 1], format="IA8")  # several rows, one unreadable
    for count in (11, -1):
        refused = outcome(lambda count=count: model.edit_rows([1], mipmaps=count))
        assert isinstance(refused, ValueError), refused
    assert isinstance(outcome(lambda: model.edit_rows([], mipmaps=11)), ValueError)
    assert isinstance(outcome(lambda: model.edit_rows([1], format="BAD")), ValueError)
    assert model.overrides == {"road.png": TextureOverride(format="IA8")}
