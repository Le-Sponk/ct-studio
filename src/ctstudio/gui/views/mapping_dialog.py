"""Review which Blender collection is each part of the track (P6-T02c2).

The project details lifecycle (``ProjectDetailsDialog``: edit ownership, one joined worker,
Save/Cancel, the manifest published on the GUI thread after the join) with the inspection of
the project's ``.blend`` (``gui/mapping_service.py``) as its load. Unlike a load there, the
inspection runs Blender and may take a while, so Cancel and closing the window stop it: the
window closes once the worker has joined. Closing while saving stays refused.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.bridge.mapping import review
from ctstudio.core.bridge.mapping_names import LABELS, PARTS, Part
from ctstudio.core.bridge.run import BridgeRunError
from ctstudio.core.errors import CTStudioError
from ctstudio.core.project.project import Project
from ctstudio.core.tools.process import CancelToken
from ctstudio.gui import mapping_text as text
from ctstudio.gui.mapping_service import MappingService, MappingSnapshot, inspection_log
from ctstudio.gui.project_details import DetailsSnapshot
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.copy_details import CopyDetails, details_of
from ctstudio.gui.views.plain import plain_label
from ctstudio.gui.views.project_details import ProjectDetailsDialog
from ctstudio.gui.views.wrap_text import breakable

WORKER_NAME = "ctstudio-blender-collections"
OPTIONAL: frozenset[Part] = frozenset({"skybox", "minimap"})  # may have no collection
_FIELD: dict[Part, str] = {  # access keys clash with neither Save nor Cancel
    "kcl": "Co&llision",
    "course": "Course &model",
    "skybox": "Sk&ybox",
    "minimap": "M&inimap",
}
STOPPING = "Stopping Blender… The window closes when it has stopped."
ASKING = "Asking Blender what is in the .blend…"


class MappingDialog(ProjectDetailsDialog):
    SUBJECT = "Blender collections"
    worker_name = WORKER_NAME

    def __init__(
        self,
        services: AppServices,
        *,
        service: MappingService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self._mapping_service = service if service is not None else MappingService()
        self._cancel = CancelToken()
        self._closing = False
        self._loaded: MappingSnapshot | None = None
        self.combos: dict[Part, QComboBox] = {}
        super().__init__(services, parent=parent)
        self.setObjectName("mappingDialog")
        self.setWindowTitle("Blender collections")
        self.resize(720, 420)

    def _make_fields(self) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self, "mappingIntro", text.INTRO))
        self.summary = plain_label(self, "mappingSummary")
        self.summary.hide()  # until Blender has answered
        layout.addWidget(self.summary)
        form = QFormLayout()
        for part in PARTS:
            combo = QComboBox(self)
            combo.setObjectName(f"mappingChoice_{part}")
            combo.setToolTip(f"The Blender collection exported as the {LABELS[part]}.")
            combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            combo.setMinimumContentsLength(30)
            combo.currentIndexChanged.connect(self._show_notes)
            form.addRow(_FIELD[part], combo)
            self.combos[part] = combo
        layout.addLayout(form)
        self.notes = plain_label(self, "mappingNotes", fill=True)
        layout.addWidget(self.notes)
        layout.addStretch()
        self._make_footer(layout)
        self.copy_details = CopyDetails("mappingCopyDetails", "Blender collections message", self)
        below = layout.indexOf(self.problem) + 1
        layout.insertWidget(below, self.copy_details, 0, Qt.AlignmentFlag.AlignLeft)

    def _busy_text(self, saving: bool) -> str:
        return "Saving the Blender collections…" if saving else ASKING

    @staticmethod
    def _result_root(result: object) -> Path | None:
        if isinstance(result, MappingSnapshot):
            result = result.details
        return result.root if isinstance(result, DetailsSnapshot) else None

    def _load(self, project: Project) -> object:
        return self._mapping_service.load(project, cancel=self._cancel)

    def _editing_controls(self, editable: bool) -> None:
        for combo in self.combos.values():
            combo.setEnabled(editable)

    def _controls(self) -> None:
        super()._controls()
        stoppable = self._busy and not self._saving  # Cancel stops an inspection
        cancel = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setEnabled((not self._busy or stoppable) and not self._closing)

    def chosen(self) -> dict[Part, str | None]:
        """The collection name chosen per part (None: none chosen)."""
        found: dict[Part, str | None] = {}
        for part, combo in self.combos.items():
            data: object = combo.currentData()
            found[part] = data if isinstance(data, str) else None
        return found

    def _fill_choices(self, loaded: MappingSnapshot) -> None:
        collections = loaded.inspection.scene.collections
        wanted = loaded.saved if loaded.saved is not None else loaded.suggestion.collections
        for part, combo in self.combos.items():
            combo.blockSignals(True)
            combo.clear()
            combo.setPlaceholderText("" if part in OPTIONAL else text.CHOOSE)
            if part in OPTIONAL:
                combo.addItem(text.NONE, None)
            for collection in collections:
                combo.addItem(text.choice(collection), collection.name)
            name = wanted.get(part)
            if name and combo.findData(name) < 0:
                combo.addItem(text.missing(name), name)
            combo.setCurrentIndex(combo.findData(name) if name else (0 if part in OPTIONAL else -1))
            combo.blockSignals(False)
        self.summary.setText(breakable(text.summary(loaded.inspection)))
        self.summary.show()
        self._show_notes()

    def _show_notes(self) -> None:
        if self._loaded is not None:
            found = review(self._loaded.inspection.scene, self.chosen(), self._loaded.synonyms)
            if not self._busy:  # a changed choice answers the last "choose …" problem
                self.problem.clear()
            self.notes.setText(breakable(text.notes(found)))

    @staticmethod
    def _choice_problem(chosen: dict[Part, str | None], loaded: MappingSnapshot) -> str | None:
        """Why the choice cannot be saved, with the next step; None when it can."""
        names = {c.name for c in loaded.inspection.scene.collections}
        for part, name in chosen.items():
            label = LABELS[part]
            if name is None and part not in OPTIONAL:
                if not names:
                    return (
                        "The .blend has no collections, so nothing can be chosen for the "
                        f"{label}.\nNext: put the meshes in collections in Blender, save the "
                        ".blend, then open this window again."
                    )
                return f"Choose a collection for the {label} before saving."
            if name is not None and name not in names:
                return (
                    f"'{name}' is not in the .blend any more.\nNext: choose another collection "
                    f"for the {label}."
                )
        return None

    def accept(self) -> None:
        project, loaded = self.project, self._loaded
        if self._busy or not self._allowed() or project is None or loaded is None:
            return
        snapshot, chosen = loaded.details, self.chosen()
        problem = self._choice_problem(chosen, loaded)
        if problem is not None:
            self.problem.setText(breakable(problem))
            return
        self._start(lambda: self._mapping_service.save(project, snapshot, chosen), saving=True)

    def _completed(self, payload: object) -> None:
        self._busy = False
        if self._closing:  # the inspection was stopped and its thread has joined
            QDialog.reject(self)
            return
        project = self.project if self._allowed() else None  # None: the project changed
        if self._saving and isinstance(payload, DetailsSnapshot) and project is not None:
            project.manifest = payload.manifest
            self.saved = True
            QDialog.accept(self)
            return
        if not self._saving and isinstance(payload, MappingSnapshot) and project is not None:
            self._loaded, self._snapshot = payload, payload.details
            self._fill_choices(payload)
            self.problem.clear()
        else:
            doing = "save" if self._saving else "read"
            said = f"Could not {doing} the Blender collections. {_reason(payload)}"
            self.problem.setText(breakable(said))
            self.copy_details.offer(said, self._details(payload))
        self._controls()

    def _details(self, payload: object) -> str | None:
        """What to copy besides the message: Blender's output and where its log is."""
        if not isinstance(payload, BaseException):
            return None
        found = details_of(payload)
        if isinstance(payload, BridgeRunError) and self.project is not None:
            log = f"Blender's log: {inspection_log(self.project.root)}"
            return f"{found}\n\n{log}" if found else log
        return found

    def reject(self) -> None:
        if not self._busy:
            super().reject()
        elif not self._saving and not self._closing:
            self._closing = True
            self._cancel.cancel()
            self.problem.setText(STOPPING)
            self._controls()


def _reason(payload: object) -> str:
    """What went wrong and what to do next (a CT Studio error carries its own next step)."""
    if isinstance(payload, CTStudioError):
        return str(payload)
    if isinstance(payload, Exception):
        return f"{str(payload) or type(payload).__name__}\nNext: close this window and try again."
    return "The project changed.\nNext: close this window and open it again."
