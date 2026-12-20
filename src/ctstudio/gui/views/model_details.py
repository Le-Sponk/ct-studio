"""The course model card's last build (P7-T05c): the model's counts and the step's warnings.

``ModelDetails`` sits on the course model card under its summary (``attach``) and shows a
``ModelSummary`` the status thread read (``gui.status_service``): it never reads a file.
Hidden when there is nothing to show (not made by CT Studio, or not made yet).
"""

from __future__ import annotations

from PySide6.QtWidgets import QBoxLayout, QLabel, QVBoxLayout, QWidget

from ctstudio.core.build.model_summary import ModelSummary
from ctstudio.gui.textures_model import size_text
from ctstudio.gui.views.plain import plain_label

SHOWN = 4  # notes listed on the card; all of them are in its tooltip and the build log
LONG = 90  # characters of a note on the card; the tooltip has it whole
POINTS = "Points: the corners of the model's triangles (facepoints)."


def _count(count: int, one: str) -> str:
    return f"{count:,} {one}" if count == 1 else f"{count:,} {one}s"


def counts_text(summary: ModelSummary) -> str:
    """E.g. "4 materials, 6 textures, 3,456 points, 1.2 MiB"."""
    size = size_text(summary.size)
    if summary.materials is None or summary.textures is None or summary.facepoints is None:
        return f"{size}; CT Studio could not read the model, so its contents are not shown."
    parts = (
        _count(summary.materials, "material"),
        _count(summary.textures, "texture"),
        _count(summary.facepoints, "point"),
    )
    return f"{', '.join(parts)}, {size}"


def _short(text: str) -> str:
    return text if len(text) <= LONG else f"{text[: LONG - 1].rstrip()}…"


def warnings_text(summary: ModelSummary) -> tuple[str, str]:
    """The card's list (at most ``SHOWN``, each cut to ``LONG``) and the whole list (tooltip).

    They are what the step noted when it last made the model: a later build that failed,
    was cancelled or skipped the step leaves them (and the model) as they were.
    """
    messages = [f"• {issue.message}" for issue in summary.warnings]
    if not messages:
        return "", ""
    head = f"{_count(len(messages), 'note')} from when CT Studio last made it:"
    shown = [_short(message) for message in messages[:SHOWN]]
    if len(messages) > SHOWN:
        shown.append(f"…and {len(messages) - SHOWN} more (hover here, or see the build log)")
    return "\n".join([head, *shown]), "\n".join([head, *messages])


class ModelDetails(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("course_modelDetails")
        self.setAccessibleName("Course model details")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.counts = plain_label(self, "course_modelCounts", fill=True, selectable=True)
        self.warnings = plain_label(self, "course_modelWarnings", fill=True, selectable=True)
        self.counts.setAccessibleName("Course model contents")
        self.warnings.setAccessibleName("Course model build notes")
        layout.addWidget(self.counts)
        layout.addWidget(self.warnings)
        self.show_summary(None)

    def attach(self, card: QWidget, below: QLabel) -> None:
        """Sit in ``card``'s layout right under ``below`` (its summary line)."""
        layout = card.layout()
        if not isinstance(layout, QBoxLayout):  # every card is a column (ComponentCard)
            raise TypeError(f"{card.objectName()} has no column layout")
        self.setParent(card)
        layout.insertWidget(layout.indexOf(below) + 1, self)

    def show_summary(self, summary: ModelSummary | None) -> None:
        if summary is None:
            self.counts.clear()
            self.warnings.clear()
            self.setAccessibleDescription("")
            self.hide()
            return
        counts = counts_text(summary)
        self.counts.setText(counts)
        self.counts.setToolTip(POINTS)
        listed, every = warnings_text(summary)
        self.warnings.setText(listed)
        self.warnings.setVisible(bool(listed))
        self.warnings.setToolTip(every)
        self.warnings.setAccessibleDescription(every)
        self.setToolTip(every)
        self.setAccessibleDescription("\n".join(part for part in (counts, every) if part))
        self.show()
