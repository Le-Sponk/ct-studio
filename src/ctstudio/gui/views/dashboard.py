"""The live project overview (P5-T03b) with launch requests (P5-T03i) and issues (P5-T05b).

The Blender source card (P6-T05a) is the grid's first cell: Export now runs just the Blender
export through the build owner; Open in Blender and Review mapping… are requests. Saving the
.blend exports it when the project says so (P6-T05b, ``gui/export_on_save.py``).

Disk work belongs to StatusService and LaunchController; this view only emits requests and
shows their results. Launch results have their own notice, so a status check never hides them.
"""

from __future__ import annotations

from functools import partial

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFormLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.components.registry import COMPONENTS
from ctstudio.core.errors import CTStudioError
from ctstudio.core.project.project import Project
from ctstudio.core.project.slots import UnknownSlot
from ctstudio.core.project.slots import find as find_slot
from ctstudio.gui.dashboard_assign import DashboardAssign
from ctstudio.gui.dashboard_builds import DashboardBuilds
from ctstudio.gui.dashboard_editors import DashboardEditors
from ctstudio.gui.dashboard_outside import DashboardOutside
from ctstudio.gui.export_on_save import ExportOnSave
from ctstudio.gui.launch_controller import LaunchResult
from ctstudio.gui.launch_text import component_name
from ctstudio.gui.launch_text import describe_launch as describe_launch
from ctstudio.gui.services import AppServices
from ctstudio.gui.status_service import StatusResult
from ctstudio.gui.views.card_focus import focus_card
from ctstudio.gui.views.component_card import ComponentCard
from ctstudio.gui.views.copy_details import CopyDetails, details_of
from ctstudio.gui.views.dashboard_watch import DashboardWatch
from ctstudio.gui.views.header_buttons import HeaderButtons
from ctstudio.gui.views.issues_panel import IssuesPanel
from ctstudio.gui.views.model_details import ModelDetails
from ctstudio.gui.views.path_label import PathLabel
from ctstudio.gui.views.plain import busy_bar, plain_label
from ctstudio.gui.views.source_card import SourceCard


def _explain(widget: QWidget, text: str) -> None:
    """The tooltip and the screen reader's description say the same thing."""
    widget.setToolTip(text)
    widget.setAccessibleDescription(text)


def _label(name: str, parent: QWidget) -> QLabel:
    return plain_label(parent, name, fill=True, selectable=True)


def _path(name: str, parent: QWidget) -> PathLabel:
    label = PathLabel(parent)  # one line, shortened in the middle (P5-T10c)
    label.setObjectName(name)
    return label


class Dashboard(QWidget):
    edit_requested = Signal()
    mode_requested = Signal(str, str)
    blender_requested = Signal()
    mapping_requested = Signal()  # Review mapping… (P6-T05a): Project → Blender collections…
    reveal_requested = Signal(str)
    tools_requested = Signal(str)  # a tool id to set up in Settings → Tools (P5-T07e2)
    materials_requested = Signal()  # Keep material edits… (P7-T08): Project → Course materials…

    def __init__(self, services: AppServices, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.services = services
        self._project: Project | None = None
        self._checking = False
        self.outside_edits = DashboardOutside(self)
        self.editors = DashboardEditors(self)
        self.assigns = DashboardAssign(self)
        self.setObjectName("dashboard")
        self._layout = QVBoxLayout(self)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.name_label = _label("dashboardName", self)
        font = self.name_label.font()
        font.setPointSize(18)
        font.setBold(True)
        self.name_label.setFont(font)
        self._layout.addWidget(self.name_label)
        form = QFormLayout()
        self.folder_label = _path("dashboardFolder", self)
        self.slot_label = _label("dashboardSlot", self)
        form.addRow("Project folder", self.folder_label)
        form.addRow("Replaces", self.slot_label)
        self._layout.addLayout(form)
        self._make_cards()
        self.watch = DashboardWatch(services, self._shown, self._begin_check, self)
        self._layout.insertWidget(self._layout.indexOf(self.notice_details) + 1, self.watch.notice)
        self.issues = IssuesPanel(self)
        self.issues.part_requested.connect(partial(focus_card, self.cards))
        self._layout.addWidget(self.issues)
        self.builds = DashboardBuilds(self)
        self.source.export_requested.connect(lambda: self.builds.start(export=True))
        self._layout.addWidget(self.builds.log)
        self._layout.addWidget(self.builds.controls)
        self.export_on_save = ExportOnSave(self)
        self.services.status.updated.connect(self._updated)
        self.services.status.failed.connect(self._failed)
        self.services.build.running_changed.connect(self.sync)
        self.services.build.finished.connect(self._after_build)
        self.services.build.failed.connect(self._after_build)
        self.services.launch.busy_changed.connect(self.sync)
        self.services.launch.completed.connect(self._launched)

    def set_project(self, project: Project, *, changed: bool = False) -> None:
        if project is self._project and not changed:
            self.refresh()  # retain last good results, including during an existing check/build
            return
        self.outside_edits.bind(project)
        self.editors.clear()
        self._project = project
        self.builds.clear()
        self.issues.clear()
        self.model_details.show_summary(None)
        self.watch.clear()
        self.export_on_save.bind()
        self._checking = False
        self._show_launch_text("")  # clears the text and its tooltip, and hides it
        info = project.manifest.project
        self.name_label.setText(info.name)
        self.folder_label.set_path(str(project.root))
        try:
            track = find_slot(info.slot)
            self.slot_label.setText(track.label)
            _explain(self.slot_label, f"{info.slot}.szs")
        except UnknownSlot:  # a hand-edited manifest: the file name is all there is
            self.slot_label.setText(f"{info.slot}.szs")
            _explain(self.slot_label, "")
        self.source.bind(project)
        self.access_label.setText(  # only a read-only project needs an access line (P5-T10d)
            f"Read-only — {project.read_only_reason}. You can inspect and copy paths."
            if project.read_only
            else ""
        )
        self.access_label.setVisible(project.read_only)
        self.sync()
        for card in self.cards.values():
            card.bind(project)
        self.refresh()

    def _make_cards(self) -> None:
        self.access_label = _label("dashboardAccess", self)
        self._layout.addWidget(self.access_label)
        self.work_label = _label("dashboardWork", self)
        self._layout.addWidget(self.work_label)
        self.notice = _label("dashboardNotice", self)
        self.notice.hide()  # shown only with something to say (_say)
        self._layout.addWidget(self.notice)
        self.notice_details = CopyDetails(
            "dashboardCopyDetails", "dashboard message", self
        )  # P5-T10f
        self._layout.addWidget(self.notice_details, alignment=Qt.AlignmentFlag.AlignLeft)
        self.checking = busy_bar(self, "dashboardChecking")
        self.checking.hide()
        self._layout.addWidget(self.checking)
        self.launch_notice = _label("dashboardLaunchNotice", self)
        self.launch_notice.hide()
        self._layout.addWidget(self.launch_notice)
        self.launch_progress = busy_bar(self, "dashboardLaunching")
        self.launch_progress.hide()
        self._layout.addWidget(self.launch_progress)
        self._layout.addWidget(self._controls())
        self._make_grid()

    def _controls(self) -> HeaderButtons:
        self.refresh_button = QPushButton("Refresh statuses", self)
        self.refresh_button.setObjectName("refreshStatuses")
        self.refresh_button.setEnabled(False)
        _explain(self.refresh_button, "Check every part's files and the tools again.")
        self.refresh_button.clicked.connect(self.refresh)
        self.copy_project = QPushButton("Copy project folder", self)
        self.copy_project.setObjectName("copyProjectFolder")
        self.copy_project.setEnabled(False)
        _explain(self.copy_project, "Copy this project's folder path to the clipboard.")
        self.copy_project.clicked.connect(self._copy_project)
        self.edit_button = QPushButton("Project details…", self)
        self.edit_button.setObjectName("editProjectDetails")
        self.edit_button.setToolTip("Change the track to replace and the Blender source file.")
        self.edit_button.clicked.connect(self.edit_requested)
        # One row when it fits, else two; labels are never squeezed (P5-T10d).
        buttons = [self.refresh_button, self.copy_project, self.edit_button]
        self.header_buttons = HeaderButtons(buttons, self)
        return self.header_buttons

    def _make_grid(self) -> None:
        grid = QGridLayout()
        self.source = SourceCard(self)
        self.source_label, self.open_blender = self.source.path_label, self.source.open_button
        self.source.open_requested.connect(self.blender_requested)
        self.source.mapping_requested.connect(self.mapping_requested)
        grid.addWidget(self.source, 0, 0)
        self.cards: dict[str, ComponentCard] = {}
        for index, spec in enumerate(COMPONENTS, start=1):
            card = ComponentCard(spec, self)
            card.mode_requested.connect(self.mode_requested)
            card.reveal_requested.connect(self.reveal_requested)
            card.assign_requested.connect(self.assigns.request)
            card.open_requested.connect(self.editors.request)
            card.reconcile_requested.connect(self.outside_edits.request)
            card.setFocusPolicy(Qt.FocusPolicy.ClickFocus)  # the Issues panel can go to it
            card.setAccessibleName(spec.name)
            self.cards[spec.id] = card
            grid.addWidget(card, index // 2, index % 2)
        self._layout.addLayout(grid)
        self.model_details = ModelDetails()  # the course model's last build (P7-T05c)
        self.model_details.attach(self.cards["course_model"], self.cards["course_model"].summary)

    @property
    def busy(self) -> bool:
        return self._checking

    def refresh(self) -> None:
        project = self._project
        self.watch.follow()  # the manifest may name other outside files now; retries too
        if (
            project is None
            or not self.is_current()
            or self._checking
            or self.services.build.running
            or self.services.editing
        ):
            return
        self._begin_check()
        self.services.status.request(project)

    def recheck(self) -> None:
        """Drop any status check on its way (it may predate a change) and check again."""
        self.services.status.clear()
        if self._checking:
            self._checked()  # no answer is coming for the dropped check
        self.refresh()

    def _begin_check(self) -> None:
        self._checking = True
        self._say("Checking component statuses…")
        self.checking.show()
        self.sync()

    def _checked(self) -> None:
        self._checking = False
        self.checking.hide()
        self.sync()

    def _updated(self, payload: object) -> None:
        if (
            not isinstance(payload, StatusResult)
            or not self.is_current()
            or self._project is None
            or payload.root != self._project.root
        ):
            return
        self._checked()
        self.source.show_export(payload.export, payload.export_problem)
        for name, card in self.cards.items():
            card.show_status(payload.statuses.get(name))
        self.model_details.show_summary(payload.model)
        title = self._project.manifest.project.name
        self.issues.show_report(payload.issues, payload.issues_problem, title)
        incomplete = any(name not in payload.statuses for name in self.cards)
        message = "Some parts were not checked; try Refresh." if incomplete else ""
        problem = payload.settings_problem
        self._say(problem or message, payload.settings_details if problem else None)

    def _failed(self, error: object) -> None:
        if not self.is_current():
            return
        self._checked()
        failure = f"Could not check component statuses. {error} Try Refresh."
        self._say(failure, details_of(error) if isinstance(error, BaseException) else None)

    def _say(self, text: str, details: str | None = None) -> None:
        self.notice.setText(text)  # all checked: nothing to say (the cards say it)
        self.notice.setVisible(bool(text))
        self.notice_details.offer(text, details)

    def is_current(self) -> bool:
        return self._project is not None and self.services.project is self._project

    def _shown(self) -> Project | None:
        return self._project if self.is_current() else None

    @property
    def shown_project(self) -> Project | None:
        return self._shown()

    @property
    def bound_project(self) -> Project | None:
        """The project bound to the page, whether or not it is still the current one."""
        return self._project

    def sync(self, _running: bool = False) -> None:
        self.builds.sync()
        building = self.services.build.running
        self.work_label.setText(
            "Build running — showing last checked statuses." if building else ""
        )
        self.work_label.setVisible(building)
        self.launch_progress.setVisible(self.services.launch.busy and self.is_current())
        idle = self.is_idle()
        self.refresh_button.setEnabled(idle)
        self.copy_project.setEnabled(self.is_current())
        mutable = self.mutable
        self.edit_button.setEnabled(mutable)
        self.source.sync(self._project, mutable)
        for card in self.cards.values():
            card.set_actions_enabled(mutable)
            card.set_inspection_enabled(idle)
        self.export_on_save.sync()  # a queued export starts once the page is free

    @property
    def mutable(self) -> bool:
        """Current explicit editable ownership, independent of ancestor enablement."""
        return (
            self.is_idle()
            and not self.services.status.busy
            and self._project is not None
            and not self._project.read_only
        )

    @property
    def inspectable(self) -> bool:
        """Read-only work (editor choices) may start: idle, statuses known."""
        return self.is_idle() and not self.services.status.busy

    def is_idle(self) -> bool:
        """Explicit app state only: current project and no check, build, edit or launch."""
        services = self.services
        busy = services.build.running or services.launch.busy or services.editing
        busy = busy or self.outside_edits.pending
        return self.is_current() and not self._checking and not busy

    def show_launching(self, component_id: str | None) -> None:
        """The request was accepted; nothing has opened yet."""
        text = (
            "Opening Blender…"
            if component_id is None
            else f"Opening the {component_name(component_id)} folder…"
        )
        self._show_launch_text(text)

    def show_launch_problem(self, error: CTStudioError) -> None:
        """A request refused before it started (nothing was opened)."""
        self._show_launch_text(str(error))

    def show_launch_note(self, text: str) -> None:
        """Window-level news about the launch owner, e.g. that closing must wait for it."""
        self._show_launch_text(text)

    def _launched(self, payload: object) -> None:
        project = self._project
        if (
            isinstance(payload, LaunchResult)
            and project is not None
            and self.is_current()
            and payload.project is project
            and payload.root == project.root
        ):
            if payload.editor_action is not None:  # before Blender: no component
                self.editors.completed(payload)
            elif payload.edit_action is not None:
                self.outside_edits.completed(payload)
            elif payload.source is not None:
                self.assigns.completed(project, payload)
            elif payload.manifest is project.manifest:
                self._show_launch_text(describe_launch(payload))
        self.sync()

    def _show_launch_text(self, text: str) -> None:
        self.launch_notice.setText(text)
        self.launch_notice.setToolTip(text)  # a long path cut at the edge is whole on hover
        self.launch_notice.setVisible(bool(text))

    def _after_build(self, _result: object) -> None:
        if self.is_current():
            self._begin_check()  # AppServices has already requested the post-build refresh

    def _copy_project(self) -> None:
        if self.is_current() and self._project is not None:
            QApplication.clipboard().setText(str(self._project.root))
