"""Settings → Advanced (P5-T08e1, e2, e3): tool commands in the build log, build logs kept,
developer mode, and the open project's extra Wiimm arguments.

Tab This computer holds three machine settings in ``settings.json``, in one section so a
damaged file is explained once. "Tool commands in the build log" (``show_tool_commands``):
Shown (the default) or Hidden; the next GUI build reads it, and the build log file on disk
always lists the commands. "Build logs kept per project" (``build_logs_kept``): 20 (the
default) or another number; after the next build, in CT Studio or by ``ctstudio build``,
only that many ``.ctstudio/logs/build-*.log`` remain in the project built. "Developer mode"
(``developer_mode``): Off (the default) or On; from the next start CT Studio runs the stall
watchdog, which logs where its window got stuck (``CTSTUDIO_DEV=1`` also turns it on). Saving,
damaged files and the keyboard work as in every machine choice (``machine_choice``).

The open project's ``[build] extra_wszst_args`` go to ``wszst create`` (P7-T06a); any CT
Studio will not pass is said below them (``wszst_extra.problems``: builds stop until it is
changed). They are shown read-only, from the project as CT Studio
holds it (read when the project opened, updated by CT Studio's own saves), at every opening
of the page. The two parts are two tabs, This computer and This project: together they are
taller than a 600 px screen at large fonts when the settings file's path is long.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import cast

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from ctstudio.core.build.build_log import KEEP
from ctstudio.core.project.project import Project
from ctstudio.core.tools.commands import command_text
from ctstudio.core.tools.wszst_extra import problems
from ctstudio.gui.advanced import (
    BUILD_LOGS_KEPT,
    DEVELOPER_MODE,
    TOOL_COMMANDS,
    AdvancedService,
)
from ctstudio.gui.views.machine_choice import ChoiceRow, ChoiceTexts, MachineChoiceSection
from ctstudio.gui.views.plain import plain_label
from ctstudio.gui.views.wrap_text import breakable

COMMANDS = ChoiceTexts(
    name=TOOL_COMMANDS,
    intro="The same for every project on this computer; a choice is saved at once.",
    label="&Tool commands in the build log",
    tooltip="The build log file in the project's .ctstudio/logs folder always lists them.",
    subject="the Advanced settings",
)
COMMAND_CHOICES: tuple[tuple[str, object], ...] = (("Shown", True), ("Hidden", False))
LOGS = ChoiceRow(
    name=BUILD_LOGS_KEPT,
    label="&Build logs kept per project",
    tooltip=(
        "After each build, in CT Studio and by ctstudio build, older build logs in the"
        " project's .ctstudio/logs folder are deleted."
    ),
    choices=((f"{KEEP} (default)", None), ("5", 5), ("10", 10), ("50", 50), ("100", 100)),
)
DEVELOPER = ChoiceRow(
    name=DEVELOPER_MODE,
    label="&Developer mode",
    tooltip=(
        "From the next start, CT Studio's log (ctstudio.log) records where its window got"
        " stuck for over 100 ms, for bug reports. Setting CTSTUDIO_DEV=1 also turns it on."
    ),
    choices=(("Off", False), ("On", True)),
)
RESERVED_TITLE = "Extra arguments for wszst create"
NO_PROJECT = "Open a project to see the extra wszst arguments saved in it."
NONE_SAVED = "None saved in this project."
RESERVED_NOTE = (
    "Saved in the project file as [build] extra_wszst_args. CT Studio checks them, then passes "
    "them to Wiimm's SZS Tools each time it makes the track file."
)
PROBLEM = "Builds stop until this is changed: {}."
MORE = " (A build lists {} more.)"


class ComputerSection(MachineChoiceSection):
    """Tab This computer: tool commands in the build log, build logs kept, developer mode."""

    def __init__(self, service: AdvancedService, parent: QWidget | None = None) -> None:
        self.service = service
        super().__init__(COMMANDS, COMMAND_CHOICES, parent, more=(LOGS, DEVELOPER))
        self.logs = self.rows[BUILD_LOGS_KEPT][1]
        self.developer = self.rows[DEVELOPER_MODE][1]

    def _load(self) -> Callable[[], Mapping[str, object]]:
        return self.service.load

    def _save(self, name: str, value: object) -> Callable[[], object]:
        service = self.service
        if name == BUILD_LOGS_KEPT:
            kept = cast("int | None", value)
            return lambda: service.save_build_logs_kept(kept)
        if name == DEVELOPER_MODE:
            on = cast("bool", value)
            return lambda: service.save_developer_mode(on)
        shown = cast("bool", value)
        return lambda: service.save_tool_commands(shown)

    def _saved(self, name: str, value: object) -> str:
        if name == BUILD_LOGS_KEPT:
            kept = KEEP if value is None else value
            logs = "build log" if kept == 1 else f"{kept} build logs"
            return f"Saved. After the next build each project keeps only its newest {logs}."
        if name == DEVELOPER_MODE:
            if value:
                return "Saved. From the next start CT Studio logs where its window gets stuck."
            return "Saved. From the next start developer mode is off (unless CTSTUDIO_DEV=1)."
        if value:
            return "Saved. The next build's log shows the tool commands."
        return "Saved. The next build's log leaves the tool commands out."

    def _offer(self, name: str, value: object) -> None:
        """A saved number of build logs outside the list is offered too, in order."""
        if name != BUILD_LOGS_KEPT or not isinstance(value, int) or self.logs.findData(value) >= 0:
            return
        numbers = [self.logs.itemData(i) for i in range(1, self.logs.count())]
        at = 1 + sum(1 for number in numbers if isinstance(number, int) and number < value)
        self.logs.insertItem(at, str(value), value)


class AdvancedPage(QWidget):
    """The page: a tab for the machine choices, a tab for the open project's arguments."""

    def __init__(
        self,
        project: Callable[[], Project | None],
        service: AdvancedService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("advancedPage")
        self._project = project
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName("advancedTabs")
        QVBoxLayout(self).addWidget(self.tabs)
        self.computer = ComputerSection(service, self.tabs)
        # A refused keyboard pick hides the choices: the keyboard goes to the tabs, not Close.
        self.computer.keyboard_lost.connect(self.tabs.tabBar().setFocus)
        self.tabs.addTab(self.computer, "This co&mputer")
        self.project_tab = QWidget(self.tabs)
        layout = QVBoxLayout(self.project_tab)
        title = QLabel(RESERVED_TITLE, self.project_tab)
        title.setObjectName("reservedTitle")
        layout.addWidget(title)
        self.reserved = self._text("reservedWszstArgs", layout)
        self.reserved_note = self._text("reservedNote", layout)
        self.reserved_note.setText(RESERVED_NOTE)
        layout.addStretch()
        self.tabs.addTab(self.project_tab, "This &project")

    def _text(self, name: str, layout: QVBoxLayout) -> QLabel:
        label = plain_label(self.project_tab, name)
        layout.addWidget(label)
        return label

    @staticmethod
    def _note(project: Project | None) -> str:
        """The note, or in its place the first problem (a build lists them all): the page
        is no taller than the This computer tab, for an 800x600 screen at large fonts."""
        if project is None:
            return RESERVED_NOTE
        wrong = list(problems(project.manifest.build.extra_wszst_args))
        if not wrong:
            return RESERVED_NOTE
        first, rest = wrong[0], wrong[1:]
        more = MORE.format(len(rest)) if rest else ""
        return f"{breakable(PROBLEM.format(first))}{more}"  # in place of the note

    @property
    def busy(self) -> bool:
        return self.computer.busy

    def reload(self) -> None:
        """Read the settings again and show the open project's extra wszst arguments."""
        self.computer.reload()
        project = self._project()
        self.reserved_note.setHidden(project is None)
        self.reserved_note.setText(self._note(project))
        if project is None:
            self.reserved.setText(NO_PROJECT)
            return
        arguments = project.manifest.build.extra_wszst_args
        self.reserved.setText(breakable(command_text(arguments)) if arguments else NONE_SAVED)
