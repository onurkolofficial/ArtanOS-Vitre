# -*- coding: utf-8 -*-
"""
Vitre Drivers - Main Application Window & Content View
Derived from VitreWindow for frosted glass aesthetic, lifecycle handling, and smooth layout.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget, QStackedWidget
from PySide6.QtCore import Qt, QTimer

from src.vitre_ui import (
    VitreWindow,
    VitreLayout,
    VitreCard,
    VitreText,
    VitreButton,
)
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.controllers.drivers_controller import DriversController
from src.vitre_drivers.layouts.sidebar import DriversSidebar
from src.vitre_drivers.views.overview_view import OverviewView
from src.vitre_drivers.views.driver_list_view import DriverListView
from src.vitre_drivers.views.driver_detail_view import DriverDetailView
from src.vitre_drivers.views.gpu_view import GpuView
from src.vitre_drivers.views.gpu_settings_view import GpuSettingsWindow
from src.vitre_drivers.views.updater_view import UpdaterView


class DriversContentWidget(QWidget):
    """
    Main Driver Manager content widget embeddable inside VitreWindowContainer or VitreDriversWindow.
    """

    def __init__(self, theme=None, start_gpu_settings: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.controller = DriversController(parent=self)
        self._gpu_window: Optional[GpuSettingsWindow] = None

        self._init_ui()
        self._connect_signals()

        # Start controller scanning & monitoring
        self.controller.start()

        if start_gpu_settings:
            QTimer.singleShot(250, self._open_gpu_settings)

    def _init_ui(self):
        main_layout = VitreLayout.horizontal(parent=self, spacing=0, margins=0)

        # 1. Sidebar Navigation
        self.sidebar = DriversSidebar(theme=self.theme, parent=self)
        main_layout.addWidget(self.sidebar, 0)

        # Vertical Divider Line
        divider = VitreCard(parent=self)
        divider.setFixedWidth(1)
        divider.setStyleSheet("background: rgba(255, 255, 255, 0.08); border: none;")
        main_layout.addWidget(divider, 0)

        # 2. Central Content Stack
        self.stack = QStackedWidget(self)
        self.stack.setStyleSheet("background: transparent;")

        # Page 0: Overview
        self.page_overview = OverviewView(theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.page_overview)

        # Page 1: Updater
        self.page_updater = UpdaterView(theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.page_updater)

        # Page 2: Driver List
        self.page_list = DriverListView(category="graphics", theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.page_list)

        # Page 3: Driver Details
        self.page_details = DriverDetailView(theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.page_details)

        # Page 4: GPU Live View
        self.page_gpu = GpuView(theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.page_gpu)

        main_layout.addWidget(self.stack, 1)

    def _connect_signals(self):
        # Sidebar category switching
        self.sidebar.category_selected.connect(self._on_sidebar_selected)

        # Overview actions
        self.page_overview.action_requested.connect(self._on_overview_action)

        # Driver list signals
        self.page_list.details_requested.connect(self._show_driver_details)
        self.page_list.install_requested.connect(self._on_install_requested)
        self.page_list.update_requested.connect(self._on_update_requested)

        # Driver details back button
        self.page_details.back_requested.connect(self._go_back_to_list)
        self.page_details.install_requested.connect(self._on_install_requested)
        self.page_details.update_requested.connect(self._on_update_requested)
        self.page_details.remove_requested.connect(self._on_remove_requested)

        # GPU view actions
        self.page_gpu.open_settings_requested.connect(self._open_gpu_settings)

        # Updater view requests
        self.page_updater.check_requested.connect(lambda: self.controller.run_operation("", "check"))
        self.page_updater.update_all_requested.connect(self._on_update_all)
        self.page_updater.update_one_requested.connect(self._on_update_requested)

        # Controller events
        self.controller.drivers_loaded.connect(self._on_drivers_loaded)
        self.controller.stats_updated.connect(self._on_stats_updated)
        self.controller.gpu_updated.connect(self.page_gpu.set_gpu_info)

        self.controller.operation_started.connect(lambda act, pkg: self.page_updater.set_running(True))
        self.controller.operation_progress.connect(self.page_updater.set_progress)
        self.controller.operation_log.connect(self.page_updater.append_log)
        self.controller.operation_finished.connect(self._on_operation_finished)

    def _on_sidebar_selected(self, cat: str):
        if cat == "overview":
            self.stack.setCurrentWidget(self.page_overview)
        elif cat == "updater":
            self.stack.setCurrentWidget(self.page_updater)
        elif cat == "graphics":
            self.page_list.category = "graphics"
            self.page_list.set_entries(self.controller.entries)
            self.stack.setCurrentWidget(self.page_list)
        else:
            self.page_list.category = cat
            self.page_list.set_entries(self.controller.entries)
            self.stack.setCurrentWidget(self.page_list)

    def _on_overview_action(self, action: str):
        if action == "scan":
            self.controller.refresh_drivers(force=True)
        elif action == "update_all":
            self.sidebar.select_category("updater")
            self.stack.setCurrentWidget(self.page_updater)
            self.controller.run_operation("", "update")
        elif action == "open_gpu":
            self.sidebar.select_category("graphics")
            self.stack.setCurrentWidget(self.page_gpu)

    def _show_driver_details(self, entry_id: str):
        matched = next((e for e in self.controller.entries if e.id == entry_id), None)
        if matched:
            self.page_details.set_entry(matched)
            self.stack.setCurrentWidget(self.page_details)

    def _go_back_to_list(self):
        self.stack.setCurrentWidget(self.page_list)

    def _open_gpu_settings(self):
        if not self._gpu_window:
            vendor = self.controller._current_gpu_info.vendor if self.controller._current_gpu_info else None
            name = self.controller._current_gpu_info.name if self.controller._current_gpu_info else ""
            self._gpu_window = GpuSettingsWindow(vendor=vendor, gpu_name=name, theme=self.theme)
        self._gpu_window.show()
        self._gpu_window.raise_()
        self._gpu_window.activateWindow()

    def _on_install_requested(self, package: str, eid: str):
        if package == "__refresh__":
            self.controller.refresh_drivers(force=True)
            return
        self.sidebar.select_category("updater")
        self.stack.setCurrentWidget(self.page_updater)
        self.controller.run_operation(package, "install")

    def _on_update_requested(self, package: str, eid: str):
        self.sidebar.select_category("updater")
        self.stack.setCurrentWidget(self.page_updater)
        self.controller.run_operation(package, "update")

    def _on_remove_requested(self, package: str, eid: str):
        self.sidebar.select_category("updater")
        self.stack.setCurrentWidget(self.page_updater)
        self.controller.run_operation(package, "remove")

    def _on_update_all(self):
        self.controller.run_operation("", "update")

    def _on_drivers_loaded(self, entries: list):
        self.page_list.set_entries(entries)
        self.page_updater.set_entries(entries)

    def _on_stats_updated(self, stats: dict):
        self.page_overview.set_stats(
            total=stats.get("total", 0),
            active=stats.get("active", 0),
            updates=stats.get("updates", 0),
            missing=stats.get("missing", 0),
        )
        self.sidebar.set_badge_count("updater", stats.get("updates", 0))

        cats = stats.get("categories", {})
        for cat_id, cnt in cats.items():
            self.sidebar.set_badge_count(cat_id, cnt)

    def _on_operation_finished(self, result):
        self.page_updater.set_running(False)
        self.page_updater.append_log(f"\n[Operation Completed] {'SUCCESS' if result.success else 'FAILED'}: {result.message}")

    def cleanup(self):
        self.controller.cleanup()
        if self._gpu_window:
            self._gpu_window.close()


class VitreDriversWindow(VitreWindow):
    """
    Primary Driver Manager Window adhering to Vitre UI architectural guidelines.
    """
    def __init__(self, theme=None, start_gpu_settings: bool = False, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Driver Manager"),
            icon="driver",
            width=940,
            height=620,
            min_width=800,
            min_height=520,
            resizable=True,
            parent=parent,
        )
        self.theme = theme
        self.content_widget = DriversContentWidget(theme=theme, start_gpu_settings=start_gpu_settings, parent=self)
        self.set_content_widget(self.content_widget)

    @property
    def sidebar(self):
        return self.content_widget.sidebar

    @property
    def stack(self):
        return self.content_widget.stack

    @property
    def controller(self):
        return self.content_widget.controller

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.cleanup()
        super().closeEvent(event)


def create_drivers_widget(theme=None) -> DriversContentWidget:
    """Factory creating an embedded driver manager widget for VitreWindowContainer."""
    return DriversContentWidget(theme=theme)
