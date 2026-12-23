"""Edit slot/source with explicit Save; all project file work runs on a joined thread."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.errors import ProjectError
from ctstudio.core.project.project import Project
from ctstudio.core.project.slots import CATALOGUE
from ctstudio.gui.joined_worker import JoinedWorker
from ctstudio.gui.project_details import DetailsSnapshot, ProjectDetailsService
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.new_project_pages import Choose, choose_blend
from ctstudio.gui.views.plain import busy_bar, plain_label

_LOG = logging.getLogger(__name__)
WORKER_NAME = "ctstudio-project-details"


class ProjectDetailsDialog(QDialog):
    SUBJECT = "project details"
    worker_name = WORKER_NAME

    def __init__(
        self,
        services: AppServices,
        *,
        service: ProjectDetailsService | None = None,
        choose: Choose = choose_blend,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("projectDetailsDialog")
        self.setWindowTitle("Project details")
        self.setModal(True)
        self.resize(640, 260)
        self.services = services
        self.project = services.project
        self.service = service if service is not None else ProjectDetailsService()
        self._choose = choose
        self.saved = False
        self._saving = False
        self._snapshot: DetailsSnapshot | None = None
        self._busy = False
        self._owns_edit = False
        self.question: QMessageBox | None = None  # "Discard …?" while it is asked
        self._worker = JoinedWorker(
            self.worker_name,
            self._completed,
            logger=_LOG,
            failure=f"{self.SUBJECT.capitalize()} operation failed",
            parent=self,
        )
        self.finished.connect(self._release)
        self._make_fields()
        self.services.build.running_changed.connect(self._controls)
        project = self.project
        if (
            project is None
            or project.read_only
            or services.editing
            or services.build.running
            or services.launch.busy
        ):
            self.problem.setText(
                f"{self.SUBJECT.capitalize()} cannot be edited now. "
                "Close this window and try again with a writable project after other work finishes."
            )
            self._controls()
            return
        self._owns_edit = True
        services.editing = True
        self._start(lambda: self._load(project))

    def _make_fields(self) -> None:
        layout = QVBoxLayout(self)
        note = QLabel("Choose the original track to replace and the optional Blender source.", self)
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.slot = QComboBox(self)
        self.slot.setObjectName("detailsSlot")
        self.slot.setToolTip("The original track or arena this project replaces.")
        for slot in CATALOGUE:
            self.slot.addItem(f"{slot.name} ({slot.abbr}) — {slot.file}.szs", slot.file)
        form.addRow("&Replaces", self.slot)
        self.source = QLineEdit(self)
        self.source.setObjectName("detailsSource")
        self.source.setPlaceholderText("No Blender file chosen")
        self.source.setToolTip("Full path of a .blend file, or empty for no source.")
        form.addRow("&Blender source", self.source)
        layout.addLayout(form)
        row = QHBoxLayout()
        self.choose_button = QPushButton("Choose Blender file…", self)
        self.choose_button.setObjectName("detailsChooseSource")
        self.choose_button.setToolTip("Choose an existing .blend file without changing it.")
        self.choose_button.clicked.connect(self._browse)
        self.clear_button = QPushButton("Clear source", self)
        self.clear_button.setObjectName("detailsClearSource")
        self.clear_button.setToolTip(
            "Remove the source reference; the Blender file is not deleted."
        )
        self.clear_button.clicked.connect(self.source.clear)
        row.addWidget(self.choose_button)
        row.addWidget(self.clear_button)
        row.addStretch()
        layout.addLayout(row)
        self._make_footer(layout)

    def _make_footer(self, layout: QVBoxLayout) -> None:
        self.problem = plain_label(self, "detailsProblem")
        layout.addWidget(self.problem)
        self.progress = busy_bar(self, "detailsProgress")
        layout.addWidget(self.progress)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel, self
        )
        self.buttons.setObjectName("detailsButtons")
        self.save_button = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setObjectName("saveProjectDetails")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    @property
    def busy(self) -> bool:
        return self._busy

    def _allowed(self) -> bool:
        return (
            self._owns_edit
            and self.project is not None
            and not self.project.read_only
            and self.services.project is self.project
            and not self.services.build.running
            and not self.services.launch.busy
        )

    def _controls(self) -> None:
        editable = self._allowed() and not self._busy and self._snapshot is not None
        self._editing_controls(editable)
        self.save_button.setEnabled(editable)
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setEnabled(not self._busy)
        self.progress.setVisible(self._busy)

    def _editing_controls(self, editable: bool) -> None:
        self.slot.setEnabled(editable)
        self.source.setEnabled(editable)
        self.choose_button.setEnabled(editable)
        self.clear_button.setEnabled(editable)

    def _load(self, project: Project) -> object:
        return self.service.load(project)

    def _fill(self, snapshot: DetailsSnapshot) -> None:
        self.slot.setCurrentIndex(self.slot.findData(snapshot.manifest.project.slot))
        source = snapshot.manifest.project.blend
        self.source.setText(str(snapshot.root / source) if source else "")

    def _browse(self) -> None:
        if self._busy or not self._allowed() or self.project is None:
            return
        chosen = self._choose(self, self.project.root)
        if chosen is not None:
            self.source.setText(str(chosen))

    def accept(self) -> None:
        project, snapshot = self.project, self._snapshot
        if self._busy or not self._allowed() or project is None or snapshot is None:
            return
        slot = self.slot.currentData()
        if not isinstance(slot, str):
            self.problem.setText("Choose an original track or arena before saving.")
            return
        source = self.source.text().strip()
        blend = Path(source) if source else None
        self._start(lambda: self.service.save(project, snapshot, slot, blend), saving=True)

    def _busy_text(self, saving: bool) -> str:
        return f"{'Saving' if saving else 'Loading'} {self.SUBJECT}…"

    @staticmethod
    def _result_root(result: object) -> Path | None:
        """The project folder a worker's result was read from (None: not a result)."""
        return result.root if isinstance(result, DetailsSnapshot) else None

    def _start(self, action: Callable[[], object], *, saving: bool = False) -> None:
        self._saving = saving
        self._busy = True
        self.problem.setText(self._busy_text(saving))
        self._controls()
        project = self.project
        root = self._result_root

        def job() -> object:
            result = action()
            if project is None or root(result) != project.root.resolve():
                raise ProjectError(
                    "The project changed.", hint="Close and reopen the editor before retrying."
                )
            return result

        self._worker.start(job)

    def _completed(self, payload: object) -> None:
        self._busy = False
        if isinstance(payload, DetailsSnapshot) and self._allowed():
            self._snapshot = payload
            if self._saving and self.project is not None:
                self.project.manifest = payload.manifest
                self.saved = True
                super().accept()
                return
            self._fill(payload)
            self.problem.clear()
        else:
            operation = "save" if self._saving else "load"
            reason = str(payload) if isinstance(payload, Exception) else "The project changed."
            self.problem.setText(
                f"Could not {operation} {self.SUBJECT}. {reason} Close and reopen to retry."
            )
        self._controls()

    @property
    def unsaved(self) -> bool:
        """Choices made here and not saved (windows with a table say so)."""
        return False

    def finish_edits(self) -> None:
        """Commit a choice still open in a cell (windows with a table do), so it counts."""

    def reject(self) -> None:
        """Cancel, Escape and the title bar's close come here: ask before losing choices."""
        if self._busy or self.question is not None:
            return
        self.finish_edits()  # a choice still open in a cell is unsaved too (P7-GATE review)
        if not self.unsaved:
            super().reject()
            return
        discard, cancel = QMessageBox.StandardButton.Discard, QMessageBox.StandardButton.Cancel
        question = QMessageBox(
            QMessageBox.Icon.Question,
            "Unsaved changes",
            f"Discard your unsaved changes to the {self.SUBJECT} and close?",
            discard | cancel,
            self,
        )
        question.setObjectName("detailsUnsavedQuestion")
        question.setDefaultButton(cancel)
        self.question = question
        question.finished.connect(self._answered)
        question.open()

    def _answered(self, _result: int) -> None:
        question, self.question = self.question, None
        if question is None:
            return
        question.deleteLater()
        if question.clickedButton() is question.button(QMessageBox.StandardButton.Discard):
            self.close_now()

    def close_now(self) -> None:
        """Close without asking (Discard, the end of a test); never while work runs."""
        if not self._busy:
            QDialog.reject(self)

    def _release(self, _result: int) -> None:
        if self._owns_edit:
            self.services.editing = False
            self._owns_edit = False
