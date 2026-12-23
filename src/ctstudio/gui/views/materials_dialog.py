"""Project → Course materials… (P7-T04d3): see and choose each course material's settings.

The project details lifecycle (``ProjectDetailsDialog``: edit ownership, one joined worker,
Save/Cancel, the manifest published on the GUI thread after the join) with
``gui/materials_service.py`` as its load and save; the load analyses the pictures on the
worker, never on the GUI thread. The table (``materials_model``) edits one setting in place
with a list of its choices ("Auto" says what it gives); the row below it resets the
selected materials. Settings saved for materials the export no longer has are kept and
listed under the table.

Materials whose BrawlCrate edits are kept (P7-T07c1) show as kept and cannot be changed
here; "Forget kept edits" drops them for the selected materials (and the row below the
table for kept edits no material has now) on the window's worker, says what it did and
reads the table again. It is off while there are unsaved choices: forgetting reloads the
table, which would lose them. "Keep & capture" (P7-T07c2), on after an Open in… edit of the
built course model, keeps that edit's material changes the same way (``capture``) and
shows what was kept.
"""

from __future__ import annotations

from pathlib import Path
from typing import override

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.project.project import Project
from ctstudio.gui.materials_model import MaterialsModel
from ctstudio.gui.materials_service import (
    CaptureResult,
    ForgetResult,
    MaterialsService,
    MaterialsSnapshot,
)
from ctstudio.gui.project_details import DetailsSnapshot
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.material_editors import MaterialEditors
from ctstudio.gui.views.plain import plain_label
from ctstudio.gui.views.project_details import ProjectDetailsDialog
from ctstudio.gui.views.textures_dialog import reason

WORKER_NAME = "ctstudio-course-materials"
INTRO = (
    "How each material of the course model's last Blender export is drawn: whether it is "
    "see-through, which sides are drawn, and what its pictures do past their edges. Change "
    "any of them here; bold values are your own choices, and only those are saved. Filter and "
    "LOD bias are read from the last build and cannot be changed here. Hover a value to see "
    "where it comes from."
)
FORGET_TIP = (
    "Drop the BrawlCrate edits kept for the selected materials, so your settings apply to "
    "them again from the next build. The kept files are moved aside as backups."
)
CAPTURE_TIP = (
    "Keep the material changes made in BrawlCrate or RiiStudio to the built course model, so "
    "every later build puts them back."
)
NO_EDIT = " Open the built course model in BrawlCrate or RiiStudio (Open in… on its card) first."
ABMATT_ONLY = (
    " This project makes its course model with ABMatt, which cannot put captured edits back: "
    'set backend = "default" under [components.course_model] in ctstudio.toml first.'
)
ABMATT_BUILT = (
    " The last build made the course model with ABMatt, because RiiStudio CLI could not run "
    "directly, and ABMatt cannot put captured edits back: set up RiiStudio CLI so it runs "
    "without Wine, then build again."
)
CHANGED = "The project changed: close this window and open it again."
UNSAVED_TIP = " Save or cancel your choices first."
NAME_WIDTH = 200  # px at most for the name column
PICTURES_WIDTH = 220


def _abmatt_reason(loaded: MaterialsSnapshot | None) -> str:
    """Why Keep & capture is off because ABMatt makes (or last made) the model; else ""."""
    if loaded is None or not loaded.by_abmatt:
        return ""
    return ABMATT_ONLY if loaded.naming == "id" else ABMATT_BUILT


class MaterialsDialog(ProjectDetailsDialog):
    SUBJECT = "course materials"
    worker_name = WORKER_NAME

    def __init__(
        self,
        services: AppServices,
        *,
        service: MaterialsService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self._materials_service = service if service is not None else MaterialsService()
        self._loaded: MaterialsSnapshot | None = None
        self._forgetting = False
        self._capturing = False
        self.model = MaterialsModel()
        super().__init__(services, parent=parent)
        self.setObjectName("materialsDialog")
        self.setWindowTitle("Course materials")
        self.resize(800, 480)  # SCREEN_WIDTH in the picture tests
        self.model.edited.connect(self._footer)
        self.model.modelReset.connect(self._fit_columns)

    def _make_fields(self) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self, "materialsIntro", INTRO))
        layout.addWidget(self._make_table())
        self.details = plain_label(self, "materialsDetails")
        layout.addWidget(self.details)
        row = QHBoxLayout()
        self.reset_button = QPushButton("&Reset to auto", self)
        self.reset_button.setObjectName("materialsReset")
        self.reset_button.setToolTip("Clear your choices for the selected materials.")
        self.reset_button.setAutoDefault(False)  # Enter must not press it (keyPressEvent)
        self.reset_button.clicked.connect(lambda: self.model.reset_rows(self.selected()))
        self.forget_button = _button(self, "materialsForget", "&Forget kept edits", FORGET_TIP)
        self.forget_button.clicked.connect(lambda: self._forget(self._kept_selected()))
        self.capture_button = _button(self, "materialsCapture", "&Keep && capture", CAPTURE_TIP)
        self.capture_button.clicked.connect(self._capture)
        row.addWidget(self.capture_button)
        row.addStretch()
        row.addWidget(self.forget_button)
        row.addWidget(self.reset_button)
        layout.addLayout(row)
        self.unknown = plain_label(self, "materialsUnknown")
        layout.addWidget(self.unknown)
        unused = QHBoxLayout()
        self.unused = plain_label(self, "materialsKeptUnused")
        self.forget_unused_button = _button(
            self, "materialsForgetUnused", "Forget &those", "Drop these kept BrawlCrate edits."
        )
        self.forget_unused_button.clicked.connect(lambda: self._forget(self._unused()))
        self.forget_unused_button.setVisible(False)  # shown when a load lists kept edits
        unused.addWidget(self.unused, 1)
        unused.addWidget(self.forget_unused_button)
        layout.addLayout(unused)
        self._make_footer(layout)

    def _make_table(self) -> QTableView:
        self.table = QTableView(self)
        self.table.setObjectName("materialsTable")
        self.table.setModel(self.model)
        self.editors = MaterialEditors(self.table)
        self.table.setItemDelegate(self.editors)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setAccessibleName("Course materials")
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)  # notes
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.selectionModel().selectionChanged.connect(self._chosen)
        return self.table

    def _fit_columns(self) -> None:
        """Size the columns and rows once per load: sizing them on every edit is slow."""
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, min(self.table.columnWidth(0), NAME_WIDTH))
        self.table.setColumnWidth(1, min(self.table.columnWidth(1), PICTURES_WIDTH))
        self.table.resizeRowsToContents()

    def selected(self) -> list[int]:
        return sorted(index.row() for index in self.table.selectionModel().selectedRows())

    def _select(self, names: set[str]) -> None:
        flags = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
        for row, rule in enumerate(self.model.rules):
            if rule.name in names:
                self.table.selectionModel().select(self.model.index(row, 0), flags)

    def _chosen(self, *_: object) -> None:
        """The selected material's notes in full below the table (a cell shows only the
        start of a long note)."""
        rows = self.selected()
        note = self.model.note(rows[0]) if len(rows) == 1 else ""
        name = self.model.rules[rows[0]].name if note else ""
        self.details.setText(f"{name}: {note}" if note else "")
        self.details.setVisible(bool(note))  # an empty line takes no room from the table
        self._controls()

    def _kept_selected(self) -> tuple[str, ...]:
        """The selected kept materials, by the name the build gives them."""
        loaded, rules = self._loaded, self.model.rules
        if loaded is None:
            return ()
        return tuple(
            rules[row].key(loaded.naming) for row in self.selected() if rules[row].captured
        )

    def _unused(self) -> tuple[str, ...]:
        return self._loaded.unused if self._loaded is not None else ()

    def _footer(self) -> None:
        """Save follows whether there is anything to save; unused settings and kept edits
        are listed."""
        self._chosen()
        loaded = self._loaded
        unknown = loaded.unknown(self.model.overrides) if loaded is not None else ()
        self.unknown.setText(
            _listed("Settings saved for materials the export no longer has", unknown)
        )
        unused = self._unused()
        self.unused.setText(_listed("Kept BrawlCrate edits no material has now", unused))
        self.forget_unused_button.setVisible(bool(unused))
        self.unknown.setVisible(bool(unknown))  # empty lines take no room from the table
        self.unused.setVisible(bool(unused))

    def _controls(self) -> None:
        super()._controls()
        if not self.model.changed:
            self.save_button.setEnabled(False)

    def _editing_controls(self, editable: bool) -> None:
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.AllEditTriggers
            if editable
            else QAbstractItemView.EditTrigger.NoEditTriggers
        )
        rules = self.model.rules
        chosen = editable and any(not rules[row].captured for row in self.selected())
        self.reset_button.setEnabled(chosen)
        self._kept_controls(editable and not self.model.changed)  # they reload the table

    def _kept_controls(self, forgetting: bool) -> None:
        """Forget and Keep & capture: off while busy, read-only or with unsaved choices."""
        self.forget_button.setEnabled(forgetting and bool(self._kept_selected()))
        self.forget_unused_button.setEnabled(forgetting and bool(self._unused()))
        wait = UNSAVED_TIP if self.model.changed else ""
        self.forget_button.setToolTip(FORGET_TIP + wait)
        self._capture_controls(forgetting, wait)

    def _capture_controls(self, free: bool, wait: str) -> None:
        """Keep & capture: on after an outside edit, unless ABMatt makes the model."""
        loaded = self._loaded
        edited = loaded is not None and loaded.edited
        blocked = _abmatt_reason(loaded)
        self.capture_button.setEnabled(free and edited and not blocked)
        why = blocked or wait or ("" if edited else NO_EDIT)
        self.capture_button.setToolTip(CAPTURE_TIP + why)

    @override
    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter never saves (Save is a click: an Enter meant for a list or the table must
        not close the window)."""
        if event.key() not in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            super().keyPressEvent(event)

    @property
    def unsaved(self) -> bool:
        return self.model.changed

    @override
    def finish_edits(self) -> None:
        self.editors.finish()

    def _busy_text(self, saving: bool) -> str:
        if self._forgetting:
            return "Forgetting the kept edits…"
        if self._capturing:
            return "Keeping the material edits…"
        return "Saving the material settings…" if saving else "Reading the course materials…"

    @staticmethod
    def _result_root(result: object) -> Path | None:
        if isinstance(result, ForgetResult | CaptureResult):
            result = result.snapshot
        if isinstance(result, MaterialsSnapshot):
            result = result.details
        return result.root if isinstance(result, DetailsSnapshot) else None

    def _load(self, project: Project) -> object:
        return self._materials_service.load(project)

    def accept(self) -> None:
        project, loaded = self.project, self._loaded
        if self._busy or not self._allowed() or project is None or loaded is None:
            return
        self.editors.finish()  # a choice still open in a cell is part of what is saved
        overrides = self.model.overrides
        self._start(lambda: self._materials_service.save(project, loaded, overrides), saving=True)

    def _forget(self, materials: tuple[str, ...]) -> None:
        project = self.project
        if self._busy or not self._allowed() or project is None:
            return
        self._forgetting = True
        self._start(lambda: self._materials_service.forget(project, materials))

    def _capture(self) -> None:
        project = self.project
        if self._busy or not self._allowed() or project is None:
            return
        self._capturing = True
        self._start(lambda: self._materials_service.capture(project))

    def _completed(self, payload: object) -> None:
        self._busy = False
        action = _action(self._forgetting, self._capturing, self._saving)
        self._forgetting = self._capturing = False
        said = _said(payload)
        if isinstance(payload, ForgetResult | CaptureResult):
            payload = payload.snapshot
        project = self.project if self._allowed() else None  # None: the project changed
        if isinstance(payload, MaterialsSnapshot) and project is not None:
            if self._saving:
                project.manifest = payload.details.manifest
                self.saved = True
                QDialog.accept(self)
                return
            self._show(payload, said)
        elif said is not None:  # forgotten or captured, but the project changed meanwhile
            self.problem.setText(f"{said}\n{CHANGED}")
            self._loaded = None  # what is listed may be gone: nothing is listed until reopened
        else:
            self.problem.setText(f"Could not {action} the course materials. {reason(payload)}")
        self._footer()

    def _show(self, loaded: MaterialsSnapshot, said: str | None) -> None:
        """Fill the table from ``loaded``, keeping the selection (a forget reloads it)."""
        self._loaded, self._snapshot = loaded, loaded.details
        picked = {self.model.rules[row].name for row in self.selected()}
        self.model.load(loaded)
        self._select(picked)
        self.problem.setText(" ".join(t for t in (said, loaded.note) if t))


def _listed(what: str, names: tuple[str, ...], most: int = 3) -> str:
    """``what: 'a', 'b', 'c' and N more.``; empty without names (a long list would push the
    table off the window)."""
    if not names:
        return ""
    shown = ", ".join(repr(name) for name in names[:most])
    more = f" and {len(names) - most} more" if len(names) > most else ""
    return f"{what}: {shown}{more}."


def _button(parent: QWidget, name: str, text: str, tip: str) -> QPushButton:
    button = QPushButton(text, parent)
    button.setObjectName(name)
    button.setToolTip(tip)
    button.setAutoDefault(False)  # Enter must not press it (keyPressEvent)
    return button


def _action(forgetting: bool, capturing: bool, saving: bool) -> str:
    if forgetting:
        return "forget the kept edits of"
    if capturing:
        return "keep the edits to"
    return "save" if saving else "read"


def _said(result: object) -> str | None:
    """What a forget or capture did, before the table's own note; None when neither
    finished."""
    if isinstance(result, CaptureResult):
        return result.problem or result.summary
    if not isinstance(result, ForgetResult):
        return None
    if result.problem is not None:
        return result.problem
    names = ", ".join(result.forgotten)
    them = "it" if len(result.forgotten) == 1 else "them"
    return f"Forgot the kept edits to {names}: your settings apply to {them} from the next build."
