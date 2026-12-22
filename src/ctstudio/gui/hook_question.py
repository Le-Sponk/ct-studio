"""P7-T06c2: the Build page asks before a project's own scripts run.

A build of a project whose ``[hooks]`` scripts are not allowed stops before anything is
built (``HooksNotAllowed``). The Build page then shows each script (what it is for, where
it is, its text) and asks once. "Don't build" is the default button, so Enter or Escape
never allows anything, even with "Allow and build" focused (Space presses the focused
button). The text scrolls, so the buttons stay in view with large fonts or many lines; a
script longer than what is shown says so above its text, so nobody allows unread lines.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QLabel,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.build.hooks import SHOWN_LIMIT, HookScript, ShownText, visible_name

TITLE = "Run this project's scripts?"
INTRO = (
    "This project runs its own scripts during the build. A script can do anything on this "
    "computer, so read them before you allow them. CT Studio asks again when a script "
    "changes."
)
WHEN = {
    "post_stage": "Before the track file is packed (post_stage)",
    "post_build": "After the track file is made and checked (post_build)",
}
CUT = (
    "Only the start of this script is shown: it is longer than {limit:,} characters. Open "
    "{shown} and read all of it before you allow it."
)
ALLOW = "Allow and build"
REFUSE = "Don't build"
WIDTH, HEIGHT = 720, 560  # at most; never more than the screen has room for


class HookQuestion(QDialog):
    def __init__(
        self, scripts: Sequence[tuple[HookScript, ShownText]], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("hookQuestion")
        self.setWindowTitle(TITLE)
        self.area = QScrollArea(self)
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(self.area)
        layout = QVBoxLayout(content)
        layout.addWidget(_label(INTRO, content))
        self.texts: list[QPlainTextEdit] = []
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        for script, shown in scripts:
            name = visible_name(script.shown)
            label = _label(f"{WHEN.get(script.kind, script.kind)}: {name}", content)
            label.setToolTip(visible_name(str(script.path)))
            layout.addWidget(label)
            if shown.truncated:
                cut = _label(CUT.format(limit=SHOWN_LIMIT, shown=name), content)
                cut.setObjectName("hookCut")
                layout.addWidget(cut)
            body = QPlainTextEdit(shown.text, content)
            body.setReadOnly(True)
            body.setFont(mono)
            body.setAccessibleName(f"Text of {name}")
            body.setMinimumHeight(140)
            layout.addWidget(body)
            self.texts.append(body)
        self.area.setWidget(content)
        self.buttons = QDialogButtonBox(self)
        self.allow = self.buttons.addButton(ALLOW, QDialogButtonBox.ButtonRole.AcceptRole)
        self.refuse = self.buttons.addButton(REFUSE, QDialogButtonBox.ButtonRole.RejectRole)
        self.allow.setAutoDefault(False)
        self.refuse.setDefault(True)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer = QVBoxLayout(self)
        outer.addWidget(self.area, 1)
        outer.addWidget(self.buttons)
        room = (parent or self).screen().availableGeometry()  # the screen it opens on
        self.resize(min(WIDTH, room.width()), min(HEIGHT, room.height()))


def _label(text: str, parent: QWidget) -> QLabel:
    """Plain text (paths come from the project file) that wraps."""
    label = QLabel(text, parent)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def ask_hooks(parent: QWidget | None, scripts: Sequence[tuple[HookScript, ShownText]]) -> bool:
    """Show the question; True when the user chose to allow the scripts."""
    return HookQuestion(scripts, parent).exec() == QDialog.DialogCode.Accepted
