"""The Project menu: windows about the open project (P6-T02c2: Blender collections)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenuBar, QWidget

from ctstudio.gui.services import AppServices
from ctstudio.gui.views.mapping_dialog import MappingDialog
from ctstudio.gui.views.project_details import ProjectDetailsDialog

MakeMapping = Callable[[AppServices, QWidget], ProjectDetailsDialog]


def mapping_dialog(services: AppServices, parent: QWidget) -> ProjectDetailsDialog:
    return MappingDialog(services, parent=parent)


def project_menu(
    bar: QMenuBar, owner: QWidget, can_open: Callable[[], bool], open_mapping: Callable[[], None]
) -> QAction:
    """Add the menu; its Blender collections… action is on when ``can_open()`` says so."""
    menu = bar.addMenu("&Project")
    action = QAction("&Blender collections…", owner)
    action.setObjectName("mappingAction")
    action.setToolTip("Choose which Blender collection is each part of the track.")
    action.triggered.connect(open_mapping)
    menu.addAction(action)
    menu.aboutToShow.connect(lambda: action.setEnabled(can_open()))
    return action
