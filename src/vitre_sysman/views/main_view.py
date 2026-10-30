# -*- coding: utf-8 -*-
"""
Vitre System Manager - Main Content View (SysmanMainView / SysmanContentWidget)
Orchestrates sidebar navigation, view stack (Apps, Processes, System, Services, Startup, Settings),
hardware metrics collector thread, and titlebar telemetry badges.
"""

import os
from typing import Dict, List, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QApplication
)
from PySide6.QtCore import Qt, QSize, QPoint, Signal
from PySide6.QtGui import QActionGroup, QAction

from src.vitre_shell.core.i18n import _, subscribe as i18n_subscribe, unsubscribe as i18n_unsubscribe
from src.vitre_ui import (
    VitreWindow, VitreButton, VitreBadge, VitreMenu, VitreTheme, VitrePalette
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_sysman.core.constants import (
    APP_ID, TAB_APPS, TAB_PROCESSES, TAB_SYSTEM, TAB_SERVICES, TAB_STARTUP, TAB_SETTINGS,
    DEFAULT_INTERVAL, VALID_INTERVALS
)
from src.vitre_sysman.core.collector import SystemMetricsCollector
from src.vitre_sysman.layouts.sidebar import SysmanSidebar
from src.vitre_sysman.views.apps_view import ApplicationsView
from src.vitre_sysman.views.processes_view import ProcessesView
from src.vitre_sysman.views.system_view import SystemPerformanceView
from src.vitre_sysman.views.services_view import ServicesView
from src.vitre_sysman.views.startup_view import StartupView
from src.vitre_sysman.views.settings_view import SysmanSettingsView
from src.vitre_sysman.dialogs.about_dialog import SysmanAboutDialog


class SysmanMainView(QWidget):
    """
    Primary container view for Vitre System Manager.
    Embeddable inside VitreSysmanWindow (standalone) or VitreWindowContainer (desktop shell).
    """

    TAB_INDEXES = {
        TAB_APPS: 0,
        TAB_PROCESSES: 1,
        TAB_SYSTEM: 2,
        TAB_SERVICES: 3,
        TAB_STARTUP: 4,
        TAB_SETTINGS: 5,
    }

    def __init__(self, theme=None, parent: Optional[QWidget] = None, start_collector: bool = True):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("sysmanContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._current_interval: float = DEFAULT_INTERVAL
        self._tb_cpu_pill: Optional[VitreBadge] = None
        self._tb_ram_pill: Optional[VitreBadge] = None
        self._tb_menu_btn: Optional[VitreButton] = None
        self._titlebar = None
        self._previous_tab: str = TAB_APPS

        # Background metrics collector thread
        self.collector = SystemMetricsCollector(interval_sec=self._current_interval, parent=None)
        self.collector.set_native_app_provider(self._native_apps_provider)

        self._init_ui()
        self._connect_signals()
        self.update_theme(self.theme)

        # Start collector if requested
        if start_collector:
            self.collector.start()

        # Listen for locale changes
        try:
            i18n_subscribe(self.retranslate_ui)
        except Exception:
            pass

    @property
    def current_tab(self) -> str:
        """Returns the active tab identifier ('apps', 'processes', 'system', 'services', 'startup', 'settings')."""
        return getattr(self.sidebar, "_current_tab", TAB_APPS)

    @property
    def current_interval(self) -> float:
        """Returns the current metrics sampling interval in seconds."""
        return self._current_interval

    def set_active_tab(self, tab_id: str):
        """Switches the view to the specified tab."""
        if hasattr(self, "sidebar") and tab_id in self.TAB_INDEXES:
            self.sidebar.select_tab(tab_id)

    def set_update_interval(self, seconds: float):
        """Sets the metrics collector sample interval."""
        self._current_interval = float(seconds)
        if hasattr(self, "collector") and self.collector:
            self.collector.set_interval(self._current_interval)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.root_layout = root

        # Main Body (Sidebar + View Stack)
        body = QWidget(self)
        body.setObjectName("sysmanBody")
        body.setStyleSheet("QWidget#sysmanBody { background: transparent; }")
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # 1. Left Navigation Sidebar
        self.sidebar = SysmanSidebar(theme=self.theme, parent=body)
        body_layout.addWidget(self.sidebar)

        # 2. View Stack (QStackedWidget)
        self.stack = QStackedWidget(body)
        self.stack.setObjectName("sysmanStack")
        self.stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("QStackedWidget#sysmanStack { background: transparent; }")

        self.view_apps = ApplicationsView(theme=self.theme, parent=self.stack)
        self.view_processes = ProcessesView(theme=self.theme, parent=self.stack)
        self.view_system = SystemPerformanceView(theme=self.theme, parent=self.stack)
        self.view_services = ServicesView(theme=self.theme, parent=self.stack)
        self.view_startup = StartupView(theme=self.theme, parent=self.stack)
        self.view_settings = SysmanSettingsView(parent=self.stack)

        self.stack.addWidget(self.view_apps)       # Index 0
        self.stack.addWidget(self.view_processes)  # Index 1
        self.stack.addWidget(self.view_system)     # Index 2
        self.stack.addWidget(self.view_services)   # Index 3
        self.stack.addWidget(self.view_startup)    # Index 4
        self.stack.addWidget(self.view_settings)   # Index 5

        body_layout.addWidget(self.stack, 1)
        root.addWidget(body, 1)

    def attach_to_titlebar(self, titlebar):
        """
        Integrates CPU/RAM badges and options menu button into host header bar or titlebar.
        Target layout: [App Title] ... [CPU Badge] [RAM Badge] [Menu Button] [Window Controls]
        """
        if titlebar is None:
            return False
        if self._tb_menu_btn is not None and self._titlebar is titlebar:
            return True

        self._titlebar = titlebar

        # CPU & RAM badges using native VitreBadge
        self._tb_cpu_pill = VitreBadge("CPU: 0%", variant="secondary", parent=titlebar)
        self._tb_cpu_pill.setFixedHeight(24)

        self._tb_ram_pill = VitreBadge("RAM: 0 GB", variant="secondary", parent=titlebar)
        self._tb_ram_pill.setFixedHeight(24)

        # Options menu button using native VitreButton
        self._tb_menu_btn = VitreButton(variant="ghost", size="sm", parent=titlebar)
        self._tb_menu_btn.setFixedSize(28, 28)
        self._tb_menu_btn.setIcon(SvgIconHelper.icon("menu", "#ffffff", 14))
        self._tb_menu_btn.setIconSize(QSize(14, 14))
        self._tb_menu_btn.setToolTip(_("Update Interval") + " / " + _("Menu"))
        self._tb_menu_btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self._tb_menu_btn.clicked.connect(self._show_window_menu)

        action_widgets = [self._tb_cpu_pill, self._tb_ram_pill, self._tb_menu_btn]

        # 1. Native VitreHeaderBar support (VitreWindow)
        if hasattr(titlebar, "add_action_widget"):
            for w in action_widgets:
                titlebar.add_action_widget(w)
            return True

        # 2. VitreTitleBar support (Desktop Shell VitreWindowContainer)
        main_layout = getattr(titlebar, "main_layout", None)
        btn_min = getattr(titlebar, "btn_min", None)
        if main_layout is not None and btn_min is not None:
            idx = main_layout.indexOf(btn_min)
            for i, w in enumerate(action_widgets):
                if idx >= 0:
                    main_layout.insertWidget(idx + i, w, 0, Qt.AlignVCenter)
                else:
                    main_layout.addWidget(w, 0, Qt.AlignVCenter)
            return True

        return False

    def _connect_signals(self):
        # Sidebar selection
        self.sidebar.category_selected.connect(self._on_category_selected)

        # Settings back button returns to previous tab
        self.view_settings.back_requested.connect(self._on_settings_back)
        self.view_settings.interval_changed.connect(self.set_update_interval)

        # Collector data updates
        self.collector.metrics_updated.connect(self._on_metrics_updated)
        self.collector.applications_updated.connect(self._on_applications_updated)
        self.collector.processes_updated.connect(self._on_processes_updated)
        self.collector.services_updated.connect(self._on_services_updated)
        self.collector.startup_updated.connect(self._on_startup_updated)

        # Actions
        self.view_apps.terminate_requested.connect(self.collector.kill_process)
        self.view_apps.terminate_native_requested.connect(self._on_terminate_native_app)
        self.view_processes.terminate_requested.connect(self.collector.kill_process)
        self.view_processes.terminate_native_requested.connect(self._on_terminate_native_app)
        self.view_services.service_action_requested.connect(self.collector.toggle_service)
        self.view_startup.startup_action_requested.connect(self._on_startup_action)

    def _on_category_selected(self, category_id: str):
        if category_id != TAB_SETTINGS and self.current_tab != TAB_SETTINGS:
            self._previous_tab = category_id
        idx = self.TAB_INDEXES.get(category_id, 0)
        self.stack.setCurrentIndex(idx)

    def _on_settings_back(self):
        self.set_active_tab(self._previous_tab or TAB_APPS)

    def close_settings(self):
        """Closes inline settings and returns to previous tab."""
        self._on_settings_back()

    def open_settings(self):
        """Opens inline settings view (invoked via Ctrl+, or header menu)."""
        if self.current_tab != TAB_SETTINGS:
            self._previous_tab = self.current_tab
        self.set_active_tab(TAB_SETTINGS)

    def _on_metrics_updated(self, data: dict):
        self.view_system.set_metrics(data)

        cpu_pct = data.get("cpu", {}).get("percent", 0.0)
        ram = data.get("ram", {})
        used_gb = ram.get("used_gb", 0.0)
        total_gb = ram.get("total_gb", 0.0)

        cpu_text = f"CPU: {cpu_pct:.1f}%"
        ram_text = f"RAM: {used_gb:.1f}/{total_gb:.1f} GB"

        if self._tb_cpu_pill is not None:
            self._tb_cpu_pill.setText(cpu_text)
        if self._tb_ram_pill is not None:
            self._tb_ram_pill.setText(ram_text)

    def _on_applications_updated(self, apps: list):
        self.view_apps.set_applications(apps)

    def _on_processes_updated(self, procs: list):
        self.view_processes.set_processes(procs)

    def _on_services_updated(self, services: list):
        self.view_services.set_services(services)

    def _on_startup_updated(self, entries: list):
        self.view_startup.set_entries(entries or [])

    def _get_window_manager(self):
        def _pick(obj):
            try:
                for attr in ("_window_manager", "window_manager"):
                    wm = getattr(obj, attr, None)
                    if wm is not None and hasattr(wm, "containers"):
                        return wm
            except Exception:
                pass
            return None

        try:
            wm = _pick(self.window())
            if wm is not None:
                return wm
        except Exception:
            pass

        try:
            obj = self.parent()
            while obj is not None:
                wm = _pick(obj)
                if wm is not None:
                    return wm
                obj = obj.parent() if hasattr(obj, "parent") else None
        except Exception:
            pass
        return None

    def _native_apps_provider(self) -> List[Dict]:
        try:
            wm = self._get_window_manager()
            if wm is None:
                return []
            containers = list(getattr(wm, "containers", []) or [])
        except Exception:
            return []

        friendly = {
            "vitre-files": (_("Vitre Files"), "folder"),
            "vitre-terminal": (_("Vitre Terminal"), "terminal"),
            "vitre-settings": (_("Settings"), "settings"),
            "vitre-store": (_("Vitre Store"), "store"),
            "vitre-sysman": (_("System Manager"), "sysman"),
            "vitre-calculator": (_("Calculator"), "calculator"),
            "vitre-clock": (_("Clock"), "clock"),
            "vitre-notepad": (_("Notepad"), "notepad"),
        }
        entries = []
        try:
            pid = os.getpid()
        except Exception:
            pid = 0

        for c in containers:
            try:
                app_id = str(getattr(c, "app_id", "") or "")
                if not app_id:
                    continue
                name, icon = friendly.get(
                    app_id,
                    (str(getattr(c, "title", "") or app_id),
                     str(getattr(c, "icon_name", "") or "app")),
                )
                entries.append({
                    "pid": pid,
                    "name": name,
                    "app_id": app_id,
                    "icon": icon,
                    "native": True,
                })
            except Exception:
                continue
        return entries

    def _on_terminate_native_app(self, app_id: str):
        try:
            wm = self._get_window_manager()
            if wm is not None and app_id:
                wm.close_app(app_id)
        except Exception:
            pass
        try:
            self.collector.refresh_now()
        except Exception:
            pass

    def _on_startup_action(self, entry_id: str, enabled: bool):
        try:
            ok = self.collector.set_autostart_enabled(entry_id, bool(enabled))
            if ok:
                self.collector.trigger_refresh()
        except Exception:
            pass

    def _show_window_menu(self):
        """Displays frosted glass VitreMenu with options."""
        menu = VitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        # 1. Update Interval Submenu
        interval_submenu = menu.add_submenu(_("Update Interval"), icon_name="clock")
        interval_group = QActionGroup(interval_submenu)
        interval_group.setExclusive(True)

        for sec in VALID_INTERVALS:
            label = f"{int(sec)} " + (_("second") if sec == 1.0 else _("seconds"))
            act = QAction(label, interval_submenu)
            act.setCheckable(True)
            if abs(self._current_interval - sec) < 0.1:
                act.setChecked(True)
            act.triggered.connect(lambda _, s=sec: self.set_update_interval(s))
            interval_group.addAction(act)
            interval_submenu.addAction(act)

        menu.addSeparator()

        # 2. Refresh Now (F5)
        menu.add_action(_("Refresh Now") + " (F5)", self.collector.trigger_refresh, icon_name="refresh")

        menu.addSeparator()

        # 3. Settings & About (Inline view per Section 4)
        menu.add_action(_("Settings & About") + " (Ctrl+,)", self.open_settings, icon_name="settings")

        # 4. Modal About Dialog
        def _show_about_dialog():
            SysmanAboutDialog.show_about(parent=self.window())
        menu.add_action(_("About System Manager"), _show_about_dialog, icon_name="info")

        # Position menu under menu button
        anchor = self._tb_menu_btn
        if anchor is None:
            menu.exec(QPoint(0, 0))
            return
        try:
            pos = anchor.mapToGlobal(QPoint(0, anchor.height() + 4))
        except Exception:
            return
        menu.exec(pos)

    def _action_delete(self):
        try:
            from PySide6.QtWidgets import QLineEdit as _LE
            fw = QApplication.focusWidget()
            if fw is not None and isinstance(fw, _LE) and fw.hasFocus() and not fw.isReadOnly():
                return
        except Exception:
            pass
        idx = self.stack.currentIndex()
        if idx == 0 and hasattr(self.view_apps, "_action_delete"):
            self.view_apps._action_delete()
        elif idx == 1 and hasattr(self.view_processes, "_action_delete"):
            self.view_processes._action_delete()
        elif idx == 3 and hasattr(self.view_services, "_action_delete"):
            self.view_services._action_delete()

    def keyPressEvent(self, event):
        try:
            # Handle Escape on settings view -> back to main view
            if event.key() == Qt.Key_Escape and self.current_tab == TAB_SETTINGS:
                self._on_settings_back()
                event.accept()
                return

            # Handle Ctrl+, -> toggle settings
            if (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_Comma:
                if self.current_tab == TAB_SETTINGS:
                    self._on_settings_back()
                else:
                    self.open_settings()
                event.accept()
                return

            if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace, Qt.Key.Key_Back):
                from PySide6.QtWidgets import QLineEdit as _LE
                fw = QApplication.focusWidget()
                if fw is not None and isinstance(fw, _LE) and fw.hasFocus() and not fw.isReadOnly():
                    super().keyPressEvent(event)
                    return
                self._action_delete()
                event.accept()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def update_theme(self, theme):
        self.theme = theme
        self.setStyleSheet("QWidget#sysmanContentWidget { background: transparent; }")

        self.sidebar.update_theme(theme)
        self.view_apps.update_theme(theme)
        self.view_processes.update_theme(theme)
        self.view_system.update_theme(theme)
        self.view_services.update_theme(theme)
        self.view_startup.update_theme(theme)
        if hasattr(self.view_settings, "apply_palette"):
            self.view_settings.apply_palette(VitreTheme.current())

    def retranslate_ui(self, *args):
        if self._tb_menu_btn is not None:
            self._tb_menu_btn.setToolTip(_("Update Interval") + " / " + _("Menu"))

        for view in (
            getattr(self, "sidebar", None),
            getattr(self, "view_apps", None),
            getattr(self, "view_processes", None),
            getattr(self, "view_system", None),
            getattr(self, "view_services", None),
            getattr(self, "view_startup", None),
            getattr(self, "view_settings", None),
        ):
            if view is not None and hasattr(view, "retranslate_ui"):
                try:
                    view.retranslate_ui()
                except Exception:
                    pass

        if hasattr(self, "collector") and self.collector:
            try:
                self.collector.trigger_refresh()
            except Exception:
                pass

    def cleanup(self):
        """Disconnects listeners and stops the background telemetry collector thread."""
        try:
            i18n_unsubscribe(self.retranslate_ui)
        except Exception:
            pass

        if hasattr(self, "collector") and self.collector:
            try:
                self.collector.metrics_updated.disconnect()
                self.collector.applications_updated.disconnect()
                self.collector.processes_updated.disconnect()
                self.collector.services_updated.disconnect()
                self.collector.startup_updated.disconnect()
            except Exception:
                pass
            try:
                self.collector.stop()
            except Exception:
                pass
            self.collector = None

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)


# Canonical alias
SysmanContentWidget = SysmanMainView


def create_sysman_widget(theme=None, start_collector: bool = True) -> SysmanContentWidget:
    """Factory creating an embedded System Manager content widget."""
    return SysmanMainView(theme=theme, start_collector=start_collector)


__all__ = [
    "SysmanMainView",
    "SysmanContentWidget",
    "create_sysman_widget",
]
