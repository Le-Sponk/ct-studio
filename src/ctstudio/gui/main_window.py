"""Minimal native-palette Qt Widgets shell, with no build logic on the UI thread."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path

from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.errors import CTStudioError
from ctstudio.core.project.project import Project
from ctstudio.gui.mapping_prompt import MappingPrompt
from ctstudio.gui.project_menu import (
    MakeEditor,
    details_dialog,
    mapping_dialog,
    materials_dialog,
    project_menu,
    textures_dialog,
    view_menu,
)
from ctstudio.gui.recent_projects import RecentProjects
from ctstudio.gui.services import AppServices
from ctstudio.gui.settings_window import SettingsWindow
from ctstudio.gui.views.dashboard import Dashboard
from ctstudio.gui.views.dashboard_page import DashboardPage
from ctstudio.gui.views.new_project import NewProjectWizard
from ctstudio.gui.views.project_details import ProjectDetailsDialog
from ctstudio.gui.views.welcome_page import WelcomePage, choose_project
from ctstudio.gui.window_dialogs import EditorsWindow, ToolsWindow, about_dialog

MakeWizard = Callable[["MainWindow"], NewProjectWizard]
MakeMode = Callable[[AppServices, str, str, QWidget], ProjectDetailsDialog]
_SHUTDOWN_WAIT = 10.0  # seconds a running build gets to stop when the window closes
TOOLS_LATER = "Close the other window first, then choose Settings → Tools…."


def _new_project_wizard(parent: MainWindow) -> NewProjectWizard:
    return NewProjectWizard(default_location=Path.home(), parent=parent)


def _component_mode_dialog(
    services: AppServices, component: str, mode: str, parent: QWidget
) -> ProjectDetailsDialog:
    from ctstudio.gui.views.component_mode import ComponentModeDialog

    return ComponentModeDialog(services, component, initial_mode=mode or None, parent=parent)


class MainWindow(QMainWindow):
    """Welcome, project navigation and the native application menus."""

    def __init__(
        self,
        services: AppServices | None = None,
        *,
        new_project: MakeWizard = _new_project_wizard,
        edit_project: MakeEditor = details_dialog,
        edit_component: MakeMode = _component_mode_dialog,
        edit_mapping: MakeEditor = mapping_dialog,
        edit_textures: MakeEditor = textures_dialog,
        edit_materials: MakeEditor = materials_dialog,
        recent_projects: RecentProjects | None = None,
        choose_folder: Callable[[QWidget], Path | None] = choose_project,
    ) -> None:
        super().__init__()
        self.services = services if services is not None else AppServices()
        self.settings_window = SettingsWindow(self.services, self, build_saved=self._republish)
        self.tools_window = ToolsWindow(self.settings_window)
        self.editors_window = EditorsWindow(self.settings_window)
        self._make_wizard = new_project
        self._make_details = edit_project
        self._make_mode = edit_component
        self._make_mapping = edit_mapping
        self._make_textures, self._make_materials = edit_textures, edit_materials
        self._details: ProjectDetailsDialog | None = None
        self.setWindowTitle("CT Studio")
        self.resize(960, 600)
        self.setMinimumSize(720, 480)

        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 24, 32, 24)
        heading = QLabel("CT Studio", page)
        heading_font = heading.font()
        heading_font.setPointSize(18)
        heading_font.setBold(True)
        heading.setFont(heading_font)
        layout.addWidget(heading)
        layout.addStretch()

        self.welcome = WelcomePage(
            recent_projects if recent_projects is not None else RecentProjects(),
            choose_folder=choose_folder,
            open_project=self._open_from_disk,
            parent=page,
        )
        self.welcome.new_requested.connect(self._new_project)
        self.welcome.opened.connect(self._opened)
        self.welcome.checked.connect(self._welcome_checked)
        self._empty_title = self.welcome.title
        layout.addWidget(self.welcome, 1)
        layout.addStretch()
        self.pages = QStackedWidget(self)
        self.pages.addWidget(page)
        self.dashboard = Dashboard(self.services, self)
        self.pages.addWidget(self._route_dashboard())
        self.setCentralWidget(self.pages)

        self._build_menus()
        self._show_project()

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        self.new_project_action = QAction("New project…", self)
        self.new_project_action.setObjectName("newProjectAction")
        self.new_project_action.setShortcut("Ctrl+N")
        self.new_project_action.setToolTip("Make a new track project.")
        self.new_project_action.triggered.connect(self._new_project)
        file_menu.addAction(self.new_project_action)
        self.open_project_action = QAction("Open project…", self)
        self.open_project_action.setObjectName("openProjectAction")
        self.open_project_action.setShortcut("Ctrl+O")
        self.open_project_action.setToolTip("Open a CT Studio project folder.")
        self.open_project_action.triggered.connect(self._browse)
        file_menu.addAction(self.open_project_action)
        editors = (partial(self._edit_with, m) for m in (self._make_textures, self._make_materials))
        actions = project_menu(self.menuBar(), self, self._can_edit, self._edit_mapping, *editors)
        self.mapping_action, self.textures_action, self.materials_action = actions
        self.mapping_prompt = MappingPrompt(self.services, self._can_edit, self._edit_mapping, self)
        self.welcome.busy_changed.connect(self.mapping_prompt.sync)
        self.welcome.busy_changed.connect(self._navigation)
        self.services.build.running_changed.connect(self._navigation)
        self.services.launch.busy_changed.connect(self._navigation)

        settings_menu = self.menuBar().addMenu("&Settings")
        self.settings_action = QAction("Settings…", self)
        self.settings_action.setObjectName("settingsAction")
        self.settings_action.setShortcut(QKeySequence("Ctrl+,"))
        self.settings_action.triggered.connect(self._open_settings)
        settings_menu.addAction(self.settings_action)
        self.tools_action = QAction("Tools…", self)
        self.tools_action.setObjectName("toolsAction")
        self.tools_action.triggered.connect(self._open_tools)
        settings_menu.addAction(self.tools_action)
        self.editors_action = QAction("Editors…", self)
        self.editors_action.setObjectName("editorsAction")
        self.editors_action.setToolTip(
            "Choose editors for Open in…: their order, your own editors and Wine prefixes."
        )
        self.editors_action.triggered.connect(self.editors_window.open)
        settings_menu.addAction(self.editors_action)

        views = view_menu(self.menuBar(), self, self._go_home, self._show_project)
        self.home_action, self.dashboard_action = views
        self._about: QDialog | None = None
        help_menu = self.menuBar().addMenu("&Help")  # last, as on every desktop
        self.about_action = QAction("About CT Studio", self)
        self.about_action.setObjectName("aboutAction")
        self.about_action.triggered.connect(lambda: self.about_dialog.open())
        help_menu.addAction(self.about_action)
        self._navigation()

    @property
    def about_dialog(self) -> QDialog:
        """Help → About, built when first shown: its version line reads package metadata."""
        if self._about is None:
            self._about = about_dialog(self)
        return self._about

    def _welcome_checked(self) -> None:
        if self.welcome.problem:
            self._home()  # keep ancillary history failures visible after adopting a project

    def _home(self) -> None:
        self.pages.setCurrentIndex(0)

    def _go_home(self) -> None:
        """View → Recent projects; refused while a launch reports back to the dashboard."""
        if not self.services.launch.busy:
            self._home()

    def _blocked(self) -> bool:
        services = self.services
        busy = services.build.running or services.editing or services.launch.busy
        return self.welcome.busy or busy

    def _browse(self) -> None:
        if not self._blocked():
            self._home()
            self.welcome.browse()

    def _new_project(self) -> None:
        """File → New project…: a fresh wizard each time; the new project becomes current."""
        if self._blocked():
            return
        wizard = self._make_wizard(self)
        wizard.accepted.connect(lambda: self._created(wizard))
        wizard.finished.connect(wizard.deleteLater)
        wizard.open()

    def _created(self, wizard: NewProjectWizard) -> None:
        if wizard.project is not None:
            self._opened(wizard.project)
            self.welcome.remember(wizard.project.root)
            self.mapping_prompt.chosen(wizard.project)  # its .blend, chosen in the wizard

    def _open_from_disk(self, root: Path) -> Project:
        current = self.services.project
        if current is not None and current.root == root:
            return current
        return Project.open(root)

    def _opened(self, project: Project) -> None:
        try:
            if project is not self.services.project:
                self.services.adopt(project)
            self._show_project()
        except CTStudioError as exc:
            self._home()
            self.welcome.show_problem(str(exc))

    def _navigation(self, _busy: bool = False) -> None:
        building = self.services.build.running
        launching = self.services.launch.busy
        navigating = not self.welcome.busy and not self.services.editing and not launching
        available = navigating and not building
        self.new_project_action.setEnabled(available)
        self.open_project_action.setEnabled(available)
        self.welcome.setEnabled(not building and not self.services.editing and not launching)
        self.dashboard_page.setEnabled(not self.welcome.busy)  # the cards and the build bar
        self.home_action.setEnabled(navigating)
        self.dashboard_action.setEnabled(self.services.project is not None and navigating)

    def _show_project(self) -> None:
        project = self.services.project
        if project is None:
            self.setWindowTitle("CT Studio")
            self._empty_title.setText("No project open")
            self._home()
            return
        name = project.manifest.project.name
        self.setWindowTitle(f"{name} — CT Studio")
        mode = " (read-only)" if project.read_only else ""
        self._empty_title.setText(f"{name} is open{mode}")
        self.dashboard.set_project(project)
        self.pages.setCurrentIndex(1)
        self._navigation()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Stop the build and the status work, then give the project's lock back."""
        if self._details is not None:
            if self._details.busy:
                self._details.problem.setText("Work is still finishing. Wait, then close again.")
                event.ignore()
                return
            self._details.finish_edits()  # a choice still open in a cell counts
            if self._details.unsaved:  # it asks Discard or Cancel; the window stays open
                self._details.reject()
                event.ignore()
                return
        # no export on save or collection review starts meanwhile, not even when closing the
        # details frees the page or the stopped build or launch frees the window
        self.dashboard.export_on_save.closing(True)
        self.mapping_prompt.closing(True)
        if self._details is not None:
            self._details.reject()
        if not self.welcome.shutdown(_SHUTDOWN_WAIT) or not self.services.shutdown(_SHUTDOWN_WAIT):
            self.dashboard.export_on_save.closing(False)
            self.mapping_prompt.closing(False)
            self._still_stopping()
            event.ignore()
            return
        super().closeEvent(event)

    def _still_stopping(self) -> None:
        text = "Work is still stopping. Wait a moment, then close again."
        if self.services.build.running and self.services.project is not None:
            self.pages.setCurrentIndex(1)
            self.dashboard.builds.controls.show_notice(text)
            return
        if self.services.launch.busy and self.services.project is not None:
            self.dashboard.show_launch_note(text)  # navigation is held: the dashboard is shown
            return
        self._home()
        self.welcome.show_problem(text)

    def _route_dashboard(self) -> DashboardPage:
        self.dashboard_page = DashboardPage(self.dashboard, self.pages)
        self.dashboard.builds.follow.attach(self.dashboard_page.cards_area)
        self.dashboard.builds.can_start = lambda: not self.welcome.busy
        self.dashboard.edit_requested.connect(self._edit_project)
        self.dashboard.mode_requested.connect(self._edit_component)
        self.dashboard.blender_requested.connect(self._open_blender)
        self.dashboard.mapping_requested.connect(self._edit_mapping)
        self.dashboard.reveal_requested.connect(self._launch)
        self.dashboard.tools_requested.connect(self._show_tools)
        self.dashboard.materials_requested.connect(partial(self._edit_with, self._make_materials))
        return self.dashboard_page

    def _edit_project(self) -> None:
        self._edit_with(self._make_details)

    def _edit_mapping(self) -> None:
        self._edit_with(self._make_mapping)

    def _edit_with(self, make: MakeEditor) -> None:
        if self._can_edit():
            self._open_editor(make(self.services, self))

    def _can_edit(self) -> bool:
        project = self.services.project
        return (
            project is not None
            and not project.read_only
            and not self.services.editing
            and not self.services.build.running
            and not self.services.launch.busy
            and not self.welcome.busy
            and not self.dashboard.busy
        )

    def _open_blender(self) -> None:
        self._launch(None)

    def _launch(self, component: str | None = None) -> None:
        """Ask the launch owner for Blender (None) or one component's folder."""
        if self.welcome.busy or self.services.editing or self.dashboard.busy:
            return
        try:
            started = self.services.start_launch(component)
        except CTStudioError as exc:
            self.dashboard.show_launch_problem(exc)
            return
        if started:
            self.dashboard.show_launching(component)

    def _edit_component(self, component: str, mode: str = "") -> None:
        spec = COMPONENT_BY_ID.get(component)
        if (
            not self._can_edit()
            or spec is None
            or spec.manifest_table in (None, "project")
            or len(spec.modes) < 2
            or (mode != "" and mode not in spec.modes)
        ):
            return
        self._open_editor(self._make_mode(self.services, component, mode, self))

    def _open_editor(self, dialog: ProjectDetailsDialog) -> None:
        self._details = dialog
        self.mapping_prompt.editing()
        dialog.finished.connect(self._details_finished)
        dialog.finished.connect(dialog.deleteLater)
        self._navigation()
        self.dashboard.sync()
        dialog.open()

    def _details_finished(self, _result: int) -> None:
        dialog, self._details = self._details, None
        if dialog is not None and dialog.saved:
            self._republish()
        self._navigation()
        self.dashboard.sync()
        self.mapping_prompt.edited(dialog is not None and dialog.saved)

    def _republish(self) -> None:
        """The open project's manifest was saved (Project details, Settings → Build)."""
        if (project := self.services.project) is not None:
            self.services.status.clear()
            self.dashboard.set_project(project, changed=True)

    def _open_settings(self) -> None:
        """Settings → Settings…: the Settings window at the page shown last."""
        self.settings_window.open()

    def _open_tools(self) -> None:
        """Settings → Tools: made on first use (checking starts then), checked again later."""
        self.tools_window.open()

    def _show_tools(self, tool_id: str) -> None:
        """A choice dialog's "Set up … in Tools…": that tool in the same Tools window."""
        if QApplication.activeModalWidget() is not None:  # never stack modal windows
            self.dashboard.show_launch_note(TOOLS_LATER)
            return
        self.tools_window.open(tool_id)
