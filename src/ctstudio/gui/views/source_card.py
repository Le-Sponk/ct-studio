"""The dashboard's Blender source card (P6-T05a): the ``.blend``, the last export, actions.

Signal-only: Open in Blender, Export now and Review mapping… emit requests that the
dashboard and the main window carry out. What the card shows comes from the dashboard: the
project it binds and the last export the status run read (``StatusResult.export``).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal, SignalInstance
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from ctstudio.core.build.blender_export import LastExport
from ctstudio.core.project.project import Project
from ctstudio.gui.source_text import (
    NOT_CHECKED,
    export_action,
    mapping_action,
    open_action,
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
        self.open_button = self._button("Open in Blender", "openInBlender", self.open_requested)
        self.export_button = self._button("Export now", "exportNow", self.export_requested)
        self.mapping_button = self._button(
            "Review mapping…", "reviewMapping", self.mapping_requested
        )
        actions = [self.open_button, self.export_button, self.mapping_button]
        self.buttons = HeaderButtons(actions, self)  # one row when it fits, else two
        layout.addWidget(self.buttons)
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
