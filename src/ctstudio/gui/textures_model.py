"""The Textures window's table (P7-T03b) over ``core/textures/rows.py``.

``TexturesModel`` holds the loaded pictures and the edited override table. Every edit goes
through ``rows.set_override`` / ``rows.reset`` and rebuilds the rows, so the table always
shows what saving would store: a choice equal to the recommendation is not an override.
``TexturesFilter`` shows every row, only the rows the user changed, or only those with a note
(a warning, an unreadable picture, a format CT Studio cannot encode).
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Literal, override

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtGui import QFont, QIcon, QPixmap

from ctstudio.core.project.manifest import MAX_MIPMAPS, TextureOverride
from ctstudio.core.textures.recommend import BLOCKS
from ctstudio.core.textures.rows import Overrides, TextureRow, reset, set_override
from ctstudio.gui.textures_service import TexturesSnapshot

COLUMNS = (
    "Texture",
    "Size",
    "Transparency",
    "Recommended",
    "Format",
    "Mipmaps",
    "Encoded",
    "Notes",
)
HEADER_TIPS = (
    "The picture the course model's last Blender export wrote.",
    "Width x height in pixels.",
    "None: solid. Cut-out: each pixel is solid or clear. See-through: partly transparent.",
    "The format and mipmap count CT Studio suggests for this picture.",
    "How the Wii stores the texture: CMPR is the smallest for colour pictures, RGBA32 keeps "
    "every colour but is 8 times larger. Double-click to change it.",
    "Smaller copies the Wii shows from far away, so repeating textures do not shimmer; 0 for "
    "none. Double-click to change it.",
    "The texture's estimated size in the track file.",
    "Warnings and problems worth a look.",
)
FORMAT, MIPMAPS, NOTES = 4, 5, 7
ROW_ROLE = Qt.ItemDataRole.UserRole + 1  # the column's TextureRow
ALPHA = {"none": "None", "binary": "Cut-out", "translucent": "See-through"}
type Shown = Literal["all", "changed", "notes"]
type Index = QModelIndex | QPersistentModelIndex


def size_text(size: int | None) -> str:
    """Bytes as people read them; "—" when not known."""
    if size is None:
        return "—"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size / (1024 * 1024):.1f} MiB"


def mipmaps_text(count: int) -> str:
    return "no mipmaps" if count == 0 else "1 mipmap" if count == 1 else f"{count} mipmaps"


def notes(row: TextureRow) -> str:
    """What the user should know about the row (empty: nothing)."""
    if row.error is not None:
        return row.error.user_message
    if not row.supported:
        return f"CT Studio cannot encode {row.format} textures. Choose another format."
    return " ".join(warning.message for warning in row.warnings)


class TexturesModel(QAbstractTableModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._snapshot: TexturesSnapshot | None = None
        self._overrides: dict[str, TextureOverride] = {}
        self._rows: tuple[TextureRow, ...] = ()
        self._icons: dict[str, QIcon] = {}

    def load(self, snapshot: TexturesSnapshot) -> None:
        self.beginResetModel()
        self._snapshot = snapshot
        self._overrides = dict(snapshot.overrides)
        self._rows = snapshot.rows()
        self._icons = {name: QIcon(QPixmap(str(path))) for name, path in snapshot.thumbs.items()}
        self.endResetModel()

    @property
    def rows(self) -> tuple[TextureRow, ...]:
        return self._rows

    @property
    def overrides(self) -> dict[str, TextureOverride]:
        return dict(self._overrides)

    @property
    def changed(self) -> bool:
        saved: Overrides = self._snapshot.overrides if self._snapshot is not None else {}
        return self._overrides != dict(saved)

    def edit_rows(
        self, rows: Collection[int], *, format: str | None = None, mipmaps: int | None = None
    ) -> None:
        """Set the format and/or mipmap count (None: left as it is) of ``rows``.
        ``ValueError`` for a format CT Studio cannot encode, a mipmap count outside 0..10 or a
        row number not in the table; nothing changes then."""
        if format is not None and format not in BLOCKS:
            raise ValueError(f"format must be one of {', '.join(BLOCKS)}, not {format!r}")
        if mipmaps is not None and (type(mipmaps) is not int or not 0 <= mipmaps <= MAX_MIPMAPS):
            raise ValueError(f"mipmaps must be a whole number from 0 to {MAX_MIPMAPS}")
        self._check(rows)
        table = self._overrides
        for at in sorted(set(rows)):
            if self._rows[at].analysis is not None:  # an unreadable picture has no choice
                table = set_override(table, self._rows[at], format=format, mipmaps=mipmaps)
        self._update(table)

    def reset_rows(self, rows: Collection[int]) -> None:
        self._check(rows)
        self._update(reset(self._overrides, [self._rows[at].name for at in rows]))

    def _check(self, rows: Collection[int]) -> None:
        if wrong := [at for at in rows if not 0 <= at < len(self._rows)]:
            raise ValueError(f"no rows {wrong} in a table of {len(self._rows)}")

    def _update(self, table: dict[str, TextureOverride]) -> None:
        if self._snapshot is None or table == self._overrides:
            return
        old, self._overrides = self._rows, table
        self._rows = self._snapshot.rows(table)
        changed = [
            at for at, (was, now) in enumerate(zip(old, self._rows, strict=True)) if was != now
        ]
        if changed:  # only the rows whose cells differ: a large table repaints less
            first, last = self.index(changed[0], 0), self.index(changed[-1], len(COLUMNS) - 1)
            self.dataChanged.emit(first, last)

    @override
    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: B008 - Qt's signature
        return 0 if parent.isValid() else len(self._rows)

    @override
    def columnCount(self, parent: Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(COLUMNS)

    @override
    def headerData(
        self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole
    ) -> object:
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return COLUMNS[section]
        return HEADER_TIPS[section] if role == Qt.ItemDataRole.ToolTipRole else None

    @override
    def flags(self, index: Index) -> Qt.ItemFlag:
        flags = super().flags(index)
        if index.column() in (FORMAT, MIPMAPS) and self._rows[index.row()].analysis is not None:
            flags |= Qt.ItemFlag.ItemIsEditable
        return flags

    @override
    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid():
            return None
        row, column = self._rows[index.row()], index.column()
        if role == ROW_ROLE:
            return row
        if role == Qt.ItemDataRole.DisplayRole:
            return _texts(row)[column]
        if role == Qt.ItemDataRole.EditRole:
            return {FORMAT: row.format, MIPMAPS: row.mipmaps}.get(column)
        return self._looks(row, column, role)

    def _looks(self, row: TextureRow, column: int, role: int) -> object:
        """The thumbnail, tooltip and bold font of a cell."""
        if role == Qt.ItemDataRole.DecorationRole and column == 0:
            return self._icons.get(row.name)
        if role == Qt.ItemDataRole.ToolTipRole:
            return str(row.path) if column == 0 else (notes(row) or None)
        if role == Qt.ItemDataRole.FontRole and _yours(row, column):
            font = QFont()
            font.setBold(True)
            return font
        return None

    @override
    def setData(self, index: Index, value: object, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if role != Qt.ItemDataRole.EditRole or not self.flags(index) & Qt.ItemFlag.ItemIsEditable:
            return False
        if index.column() == FORMAT and isinstance(value, str) and value in BLOCKS:
            self.edit_rows([index.row()], format=value)
            return True
        if index.column() == MIPMAPS and type(value) is int and 0 <= value <= MAX_MIPMAPS:
            self.edit_rows([index.row()], mipmaps=value)
            return True
        return False


def _yours(row: TextureRow, column: int) -> bool:
    """Whether the cell shows the user's choice rather than the recommendation."""
    if row.override is None:
        return False
    return (column == FORMAT and row.override.format is not None) or (
        column == MIPMAPS and row.override.mipmaps is not None
    )


def _texts(row: TextureRow) -> tuple[str, ...]:
    """The row's text in every column."""
    analysis, advice = row.analysis, row.recommendation
    measured = ("—", "—")
    if analysis is not None:
        measured = (f"{analysis.width} x {analysis.height}", ALPHA[analysis.alpha])
    advised = f"{advice.format}, {mipmaps_text(advice.mipmaps)}" if advice else "—"
    mipmaps = "—" if row.mipmaps is None else str(row.mipmaps)
    chosen = (row.format or "—", mipmaps, size_text(row.size), notes(row))
    return (row.name, *measured, advised, *chosen)


class TexturesFilter(QSortFilterProxyModel):
    """The rows the window shows: all of them, the changed ones or those with a note."""

    def __init__(self, model: TexturesModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._model = model
        self._shown: Shown = "all"
        self.setSourceModel(model)

    def show_only(self, shown: Shown) -> None:
        self.beginFilterChange()
        self._shown = shown
        self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    @override
    def filterAcceptsRow(self, source_row: int, source_parent: Index) -> bool:
        del source_parent  # a flat table
        row = self._model.rows[source_row]
        if self._shown == "changed":
            return row.overridden
        return self._shown == "all" or bool(notes(row))
