"""The dashboard's Blender source card (P6-T05a): the ``.blend``, the last export, actions.

Signal-only: Open in Blender, Export now and Review mapping… emit requests that the
dashboard and the main window carry out, and so does the choice "Export when the .blend is
saved" (P6-T05b, ``export_on_save_requested``; ``gui/export_on_save.py`` saves it). What
the card shows comes from the dashboard: the project it binds and the last export the
status run read (``StatusResult.export``).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal, SignalInstance
from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton, QVBoxLayout, QWidget

from ctstudio.core.build.blender_export import LastExport
from ctstudio.core.project.project import Project
from ctstudio.gui.source_text import (
    NOT_CHECKED,
    OPTION_TEXT,
    export_action,
    mapping_action,
    open_action,
    option_action,
    summary_text,
    when_text,
)
from ctstudio.gui.views.header_buttons import HeaderButtons
from ctstudio.gui.views.path_label import PathLabel
from ctstudio.gui.views.plain import plain_label


def _show(label: QLabel, text: str) -> None:
    """Text, tooltip and screen-reader description together; hidden when empty."""
    label.setText(text)
    label.setToolTip(text)
    label.setAccessibleDescription(text)
    label.setVisible(bool(text))


class SourceCard(QWidget):
    open_requested = Signal()
    export_requested = Signal()
    mapping_requested = Signal()
    export_on_save_requested = Signal(bool)  # the user ticked or cleared the choice

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card_source")
        self.setAccessibleName("Blender source")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)
        title = plain_label(self, "sourceName", "Blender source")
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        self.path_label = PathLabel(self)  # one line, shortened in the middle (P5-T10c)
        self.path_label.setObjectName("dashboardSource")
        layout.addWidget(self.path_label)
        self.export_label = plain_label(self, "sourceLastExport", fill=True, selectable=True)
        self.summary_label = plain_label(self, "sourceExportSummary", fill=True, selectable=True)
        self.summary_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.export_label)
        layout.addWidget(self.summary_label)
        layout.addStretch(1)
        self._project: Project | None = None
        self._wanted: bool | None = None  # the choice being saved, shown until it is
        self._tip = ""  # why the choice can or cannot change now
        self.open_button = self._button("Open in Blender", "openInBlender", self.open_requested)
        self.export_button = self._button("Export now", "exportNow", self.export_requested)
        self.mapping_button = self._button(
            "Review mapping…", "reviewMapping", self.mapping_requested
        )
        actions = [self.open_button, self.export_button, self.mapping_button]
        self.buttons = HeaderButtons(actions, self)  # one row when it fits, else two
        layout.addWidget(self.buttons)
        # The choice after the actions: Tab reaches Open in Blender first (P5-T03i).
        self.option = QCheckBox(OPTION_TEXT, self)
        self.option.setObjectName("exportOnSave")
        self.option.clicked.connect(self.export_on_save_requested)  # the user's clicks only
        layout.addWidget(self.option)
        self.option_note = plain_label(self, "exportOnSaveNote", fill=True, selectable=True)
        layout.addWidget(self.option_note)
        self.bind(None)

    def _button(self, text: str, name: str, request: SignalInstance) -> QPushButton:
        button = QPushButton(text, self)
        button.setObjectName(name)
        button.clicked.connect(request)
        return button

    def bind(self, project: Project | None) -> None:
        """Show ``project``'s source; the last export is unknown until its status comes (and
        stays so when the status check fails)."""
        blend = project.manifest.project.blend if project is not None else None
        source = str(project.root / blend) if project is not None and blend else None
        self.path_label.set_path(source or "No Blender file chosen", is_path=source is not None)
        _show(self.export_label, NOT_CHECKED if project is not None else "")
        _show(self.summary_label, "")
        self.show_choice("")
        self.sync(project, False)

    def show_export(self, export: LastExport | None, problem: str | None) -> None:
        """The last export as the status run read it (or why it could not be read)."""
        _show(self.export_label, when_text(export, problem))
        _show(self.summary_label, "" if problem else summary_text(export))

    def sync(self, project: Project | None, mutable: bool) -> None:
        """Each action on or off with its reason, from the dashboard's explicit state."""
        for button, action in (
            (self.open_button, open_action),
            (self.export_button, export_action),
            (self.mapping_button, mapping_action),
        ):
            enabled, tip = action(project, mutable)
            button.setEnabled(enabled)
            button.setToolTip(tip)
            button.setAccessibleDescription(tip)
        self._project = project
        enabled, self._tip = option_action(project, mutable)
        self.option.setEnabled(enabled)
        self.option.setToolTip(self._tip)
        self._show_choice()

    def hold_choice(self, on: bool) -> None:
        """Keep showing ``on`` while it is being saved."""
        self._wanted = on
        self._show_choice()

    def show_choice(self, note: str) -> None:
        """Show the saved choice again (after a save, a refusal or a failure) and ``note``."""
        self._wanted = None
        _show(self.option_note, note)
        self._show_choice()

    def _show_choice(self) -> None:
        note = self.option_note.text()  # a screen reader hears a failure with the box
        self.option.setAccessibleDescription(f"{note}\n{self._tip}" if note else self._tip)
        saved = self._project is not None and self._project.manifest.blender.export_on_save
        self.option.setChecked(saved if self._wanted is None else self._wanted)
