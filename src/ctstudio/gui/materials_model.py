"""The Materials window's table (P7-T04d2) over ``gui/materials_service.py``.

``MaterialsModel`` holds the loaded materials and the edited override table. Every edit goes
through ``overrides.set_material`` / ``reset_materials`` and recomputes the material rules,
so the table always shows what saving would store and build. A cell shows the effective
value; the user's own choice is bold, and the tooltip says where a value comes from.
``edited`` fires whenever the override table changes, even when no cell does (an override
cut down to keys CT Studio does not know), and after every load, so a Save button can follow
``changed``.

Blender's "Road" and "Road.001" export with the same name, so they share one override: an
edit through either row changes both, and both rows say so. When the shared override hides
an older choice saved for one of them alone (under its id), both rows say that too, before
anything is saved. Captured materials (BrawlCrate edits, P7-T07) are read-only: their
settings are not used, so they are not shown as anyone's choice. Filter and LOD bias are
read-only, from the last build (``material_filters``, P7-T05e1).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection
from typing import override

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
    Signal,
)
from PySide6.QtGui import QFont

from ctstudio.core.materials.overrides import (
    AUTO,
    CULL_CHOICES,
    WRAP_CHOICES,
    Table,
    reset_materials,
    set_material,
)
from ctstudio.core.materials.rules import MaterialRule, Source
from ctstudio.core.project.manifest import TRANSPARENCIES, MaterialOverride
from ctstudio.gui.material_filters import FILTER_TIP, LOD_TIP, Cell, built_layers, cells
from ctstudio.gui.materials_service import MaterialsSnapshot

COLUMNS = (
    "Material",
    "Pictures",
    "See-through",
    "Sides drawn",
    "Wrap across",
    "Wrap down",
    "Filter",
    "LOD bias",
    "Notes",
)
HEADER_TIPS = (
    "The material's name in Blender.",
    "The pictures the material uses.",
    "Solid, cut-out (each pixel solid or clear) or see-through. Auto follows the pictures' "
    "transparency. Double-click to change it.",
    "Which faces are drawn: the front (usual), the back, or both. Double-click to change it.",
    "What the pictures do past their left and right edge: repeat, mirror, or stretch the "
    "edge pixels (clamp). Double-click to change it.",
    "The same for the top and bottom edge. Double-click to change it.",
    FILTER_TIP,
    LOD_TIP,
    "Hints and warnings worth a look.",
)
TRANSPARENCY, CULL, WRAP_U, WRAP_V, FILTER, LOD, NOTES = 2, 3, 4, 5, 6, 7, 8
ROW_ROLE = Qt.ItemDataRole.UserRole + 1  # the row's MaterialRule
CHOICES_ROLE = Qt.ItemDataRole.UserRole + 2  # a setting cell's (value, words) for an editor
SETTINGS = {TRANSPARENCY: "transparency", CULL: "cull", WRAP_U: "wrap_u", WRAP_V: "wrap_v"}
CHOICES = {
    TRANSPARENCY: TRANSPARENCIES,
    CULL: CULL_CHOICES,
    WRAP_U: WRAP_CHOICES,
    WRAP_V: WRAP_CHOICES,
}
WORDS = {
    "opaque": "Solid",
    "cutout": "Cut-out",
    "translucent": "See-through",
    "front": "Front",
    "back": "Back",
    "none": "Both",
    "clamp": "Stretch edge",
    "repeat": "Repeat",
    "mirror": "Mirror",
}
SOURCES: dict[Source, str] = {
    "yours": "Your choice.",
    "textures": "From the transparency of the material's pictures.",
    "default": "CT Studio's default (what Blender's export gives).",
}
CAPTURED = "Not used: the build keeps this material's BrawlCrate edits."
type Index = QModelIndex | QPersistentModelIndex


class MaterialsModel(QAbstractTableModel):
    edited = Signal()  # the override table changed, or a load replaced it

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._snapshot: MaterialsSnapshot | None = None
        self._overrides: dict[str, MaterialOverride] = {}
        self._rules: tuple[MaterialRule, ...] = ()
        self._notes: tuple[str, ...] = ()
        self._built: tuple[tuple[Cell, Cell], ...] = ()  # each row's Filter and LOD bias

    def load(self, snapshot: MaterialsSnapshot) -> None:
        self.beginResetModel()
        self._snapshot = snapshot
        self._overrides = dict(snapshot.overrides)
        self._rules, self._notes = _computed(snapshot, self._overrides)
        layers = built_layers(snapshot.built, self._rules)
        self._built = tuple(
            cells(None if layers is None else layers[row], built=layers is not None)
            for row in range(len(self._rules))
        )
        self.endResetModel()
        self.edited.emit()  # nothing is unsaved now

    @property
    def rules(self) -> tuple[MaterialRule, ...]:
        return self._rules

    @property
    def overrides(self) -> dict[str, MaterialOverride]:
        return dict(self._overrides)

    @property
    def changed(self) -> bool:
        saved: Table = self._snapshot.overrides if self._snapshot is not None else {}
        return self._overrides != dict(saved)

    def note(self, row: int) -> str:
        """What the user should know about the row (empty: nothing)."""
        return self._notes[row]

    def edit_rows(
        self,
        rows: Collection[int],
        *,
        transparency: str | None = None,
        cull: str | None = None,
        wrap_u: str | None = None,
        wrap_v: str | None = None,
    ) -> None:
        """Set the settings of ``rows`` (None: left as it is; "auto": cleared); captured rows
        are left alone. ``ValueError`` for a value a setting cannot take or a row not in the
        table; nothing changes then."""
        snapshot = self._checked(rows)
        table = self._overrides
        for at in sorted(set(rows)):
            if not self._rules[at].captured:
                table = set_material(
                    table,
                    snapshot.materials[at],
                    snapshot.materials,
                    transparency=transparency,
                    cull=cull,
                    wrap_u=wrap_u,
                    wrap_v=wrap_v,
                )
        self._update(table)

    def reset_rows(self, rows: Collection[int]) -> None:
        snapshot = self._checked(rows)
        free = [snapshot.materials[at] for at in sorted(set(rows)) if not self._rules[at].captured]
        self._update(reset_materials(self._overrides, free, snapshot.materials))

    def _checked(self, rows: Collection[int]) -> MaterialsSnapshot:
        if wrong := [at for at in rows if not 0 <= at < len(self._rules)]:
            raise ValueError(f"no rows {wrong} in a table of {len(self._rules)}")
        if self._snapshot is None:
            raise ValueError("no materials are loaded")
        return self._snapshot

    def _update(self, table: dict[str, MaterialOverride]) -> None:
        if self._snapshot is None or table == self._overrides:
            return
        old = tuple(zip(self._rules, self._notes, strict=True))
        self._overrides = table
        self._rules, self._notes = _computed(self._snapshot, table)
        now = tuple(zip(self._rules, self._notes, strict=True))
        changed = [at for at, (was, new) in enumerate(zip(old, now, strict=True)) if was != new]
        if changed:
            first, last = self.index(changed[0], 0), self.index(changed[-1], len(COLUMNS) - 1)
            self.dataChanged.emit(first, last)
        self.edited.emit()

    def _choices(self, row: int, column: int) -> tuple[tuple[str, str], ...]:
        """The editor's choices: "auto" with what it gives this row, then every value."""
        if self._snapshot is None:  # rows exist only once loaded
            return ()
        material = self._snapshot.materials[row]
        cleared = set_material(
            self._overrides, material, self._snapshot.materials, **{SETTINGS[column]: AUTO}
        )
        auto = getattr(self._snapshot.rules(cleared)[row], SETTINGS[column])
        values = [v for v in CHOICES[column] if v != AUTO]
        return ((AUTO, f"Auto ({WORDS[auto]})"), *((v, WORDS[v]) for v in values))

    @override
    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: B008 - Qt's signature
        return 0 if parent.isValid() else len(self._rules)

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
        if index.column() in SETTINGS and not self._rules[index.row()].captured:
            flags |= Qt.ItemFlag.ItemIsEditable
        return flags

    @override
    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid():
            return None
        row, column = index.row(), index.column()
        rule = self._rules[row]
        if role == ROW_ROLE:
            return rule
        if role == Qt.ItemDataRole.DisplayRole:
            return self._texts(row)[column]
        if role == Qt.ItemDataRole.EditRole:
            return _chosen(rule, column)
        if role == CHOICES_ROLE:
            return self._choices(row, column) if column in SETTINGS else None
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._tip(row, column)
        if role == Qt.ItemDataRole.FontRole and _yours(rule, column):
            font = QFont()
            font.setBold(True)
            return font
        return None

    def _texts(self, row: int) -> tuple[str, ...]:
        (filter_text, _), (lod_text, _) = self._built[row]
        return (*_texts(self._rules[row]), filter_text, lod_text, self._notes[row])

    def _tip(self, row: int, column: int) -> str | None:
        if column in (FILTER, LOD):
            return self._built[row][column - FILTER][1]
        return _tip(self._rules[row], column, self._notes[row])

    @override
    def setData(self, index: Index, value: object, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if role != Qt.ItemDataRole.EditRole or not self.flags(index) & Qt.ItemFlag.ItemIsEditable:
            return False
        if not isinstance(value, str) or value not in CHOICES[index.column()]:
            return False
        self.edit_rows([index.row()], **{SETTINGS[index.column()]: value})
        return True


def _computed(
    snapshot: MaterialsSnapshot, table: Table
) -> tuple[tuple[MaterialRule, ...], tuple[str, ...]]:
    rules = snapshot.rules(table)
    return rules, _notes(snapshot, rules, table)


def _source(rule: MaterialRule, column: int) -> Source | None:
    sources: dict[int, Source] = {
        TRANSPARENCY: rule.transparency_source,
        CULL: rule.cull_source,
        WRAP_U: rule.wrap_u_source,
        WRAP_V: rule.wrap_v_source,
    }
    return sources.get(column)


def _yours(rule: MaterialRule, column: int) -> bool:
    return not rule.captured and _source(rule, column) == "yours"


def _chosen(rule: MaterialRule, column: int) -> str | None:
    """The editor's value: the user's choice, else "auto"."""
    if column not in SETTINGS:
        return None
    return getattr(rule, SETTINGS[column]) if _source(rule, column) == "yours" else AUTO


def _texts(rule: MaterialRule) -> tuple[str, ...]:
    """The row's text in every column but the notes."""
    pictures = ", ".join(rule.textures) or "—"
    values = (rule.transparency, rule.cull, rule.wrap_u, rule.wrap_v)
    return (rule.name, pictures, *(WORDS[v] for v in values))


def _tip(rule: MaterialRule, column: int, note: str) -> str | None:
    if column == NOTES:
        return note or None
    source = _source(rule, column)
    if source is None:
        return None
    return CAPTURED if rule.captured else SOURCES[source]


def _notes(
    snapshot: MaterialsSnapshot, rules: tuple[MaterialRule, ...], table: Table
) -> tuple[str, ...]:
    """Every row's notes: hints, unread pictures, a shared name, a hidden older choice."""
    counts = Counter(rule.name for rule in rules)
    hidden = {  # ids whose own override the name's hides, while it still sets something
        key
        for key in snapshot.unknown(table)
        if table[key] != MaterialOverride(extra=table[key].extra)
    }
    older = {rule.name for rule in rules if rule.id in hidden}
    return tuple(" ".join(_row_notes(rule, counts[rule.name], hidden, older)) for rule in rules)


def _row_notes(rule: MaterialRule, count: int, hidden: set[str], older: set[str]) -> list[str]:
    found = list(rule.hints)
    if rule.transparency == "cutout":
        found.append(
            "Cut-out is built as not see-through for now; whether its clear pixels stay clear "
            "is not checked yet."
        )
    if rule.unread:
        found.append(
            f"Cannot read {', '.join(rule.unread)}, so this material's transparency is not known."
        )
    if count > 1:
        found.append(
            f"{count} Blender materials export as {rule.name!r} and share these settings: a "
            "change here changes them all."
        )
    if rule.id in hidden:  # only ever an id: a name's override is always used
        found.append(
            "An older choice saved for this material alone is not used: the one saved for the "
            f"name {rule.name!r} wins."
        )
    elif rule.name in older:
        found.append(
            f"Another {rule.name!r} material has its own older choice, which these shared "
            "settings now replace."
        )
    if rule.captured:
        found.append("Edited in BrawlCrate: the build keeps those edits.")
    return found
