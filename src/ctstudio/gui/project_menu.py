"""The Project menu: windows about the open project (P6-T02c2: Blender collections;
P7-T03c: course textures; P7-T04d3: course materials), and the View menu."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenuBar, QWidget

from ctstudio.gui.services import AppServices
from ctstudio.gui.views.mapping_dialog import MappingDialog
from ctstudio.gui.views.materials_dialog import MaterialsDialog
from ctstudio.gui.views.project_details import ProjectDetailsDialog
from ctstudio.gui.views.textures_dialog import TexturesDialog

MakeEditor = Callable[[AppServices, QWidget], ProjectDetailsDialog]


def details_dialog(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
    return ProjectDetailsDialog(services, parent=parent)


def mapping_dialog(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
    return MappingDialog(services, parent=parent)


def textures_dialog(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
    return TexturesDialog(services, parent=parent)


def materials_dialog(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
    return MaterialsDialog(services, parent=parent)


def project_menu(
    bar: QMenuBar,
    owner: QWidget,
    can_open: Callable[[], bool],
    open_mapping: Callable[[], None],
    open_textures: Callable[[], None],
    open_materials: Callable[[], None],
) -> tuple[QAction, QAction, QAction]:
    """Add the menu; its actions are on when ``can_open()`` says so."""
    menu = bar.addMenu("&Project")
    mapping = _action(owner, "&Blender collections…", "mappingAction", open_mapping)
    mapping.setToolTip("Choose which Blender collection is each part of the track.")
    textures = _action(owner, "Course &textures…", "texturesAction", open_textures)
    textures.setToolTip("Choose the format and mipmap count of each course texture.")
    materials = _action(owner, "Course &materials…", "materialsAction", open_materials)
    materials.setToolTip(
        "Choose how each course material is drawn: see-through, sides, and picture edges."
    )
    actions = (mapping, textures, materials)
    for action in actions:
        menu.addAction(action)
    menu.aboutToShow.connect(lambda: [a.setEnabled(can_open()) for a in actions])
    return actions


def view_menu(
    bar: QMenuBar, owner: QWidget, go_home: Callable[[], None], show_project: Callable[[], None]
) -> tuple[QAction, QAction]:
    """View → Recent projects and Project dashboard."""
    menu = bar.addMenu("&View")
    home = _action(owner, "Recent projects", "homeAction", go_home)
    home.setShortcut("Ctrl+H")
    dashboard = _action(owner, "Project dashboard", "dashboardAction", show_project)
    dashboard.setShortcut("Ctrl+D")
    for action in (home, dashboard):
        menu.addAction(action)
    return home, dashboard


def _action(owner: QWidget, text: str, name: str, triggered: Callable[[], None]) -> QAction:
    action = QAction(text, owner)
    action.setObjectName(name)
    action.triggered.connect(triggered)
    return action
