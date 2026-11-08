# -*- coding: utf-8 -*-
"""
Vitre Settings - Modular Main Content Area Layout (SettingsContentWidget)
Integrates SettingsSidebar, responsive QStackedWidget with on-demand view loading,
and centralized SettingsController orchestration.
"""

from typing import Optional, Dict
from PySide6.QtWidgets import (
    QWidget, QStackedWidget, QScrollArea, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _, subscribe as i18n_subscribe, unsubscribe as i18n_unsubscribe
from src.vitre_shell.core.event_bus import bus
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreTheme, VitrePalette, enable_drag_scroll, VitreScrollBar
)
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_settings.core.constants import (
    TAB_INDEX_MAP, TAB_HOME, TAB_APPS, TAB_APP_NOTIFICATIONS, TAB_APP_PERMISSIONS
)
from src.vitre_settings.controllers.settings_controller import SettingsController
from src.vitre_settings.layouts.sidebar import SettingsSidebar


class SettingsContentWidget(QWidget, VitreElementMixin):
    """
    Vitre Settings Main Content Container (Sidebar + Lazy Stacked Views).
    Governed by SettingsController.
    Supports element registry querying via SettingsContentWidget.getId("element_id").
    """
    page_changed = Signal(str, str)  # (tab_id, title) - backward compatibility bridge

    def __init__(
        self,
        controller: Optional[SettingsController] = None,
        start_tab: str = TAB_HOME,
        app_id: Optional[str] = None,
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs
    ):
        super().__init__(parent)
        self.init_element(id or "settings_content_widget")
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._initial_app_id = app_id
        initial_tab = TAB_APPS if app_id else (start_tab if start_tab in TAB_INDEX_MAP else TAB_HOME)
        self.controller = controller or SettingsController(start_tab=initial_tab, parent=self)
        self.current_tab = self.controller.current_tab

        self._loaded_views: Dict[str, QWidget] = {}
        self._scroll_containers: Dict[str, QScrollArea] = {}

        self._init_ui()

        # Connect controller signals
        self.sidebar.tab_selected.connect(self.controller.navigate_to)
        self.controller.tab_changed.connect(self._on_controller_tab_changed)
        self.controller.search_query_changed.connect(self.sidebar.filter_items)
        self.controller.app_detail_requested.connect(self._handle_open_app_detail)
        self.controller.app_permissions_requested.connect(self._handle_open_app_permissions)
        self.controller.app_notifications_requested.connect(self._handle_open_app_notifications)

        # Trigger initial tab display
        if self._initial_app_id:
            self.controller.open_app_detail(self._initial_app_id)
        else:
            self._on_controller_tab_changed(self.current_tab, self.controller.get_tab_title(self.current_tab))

        # VitreTheme & Event bus subscriptions
        VitreTheme.subscribe(self.apply_palette)
        bus.subscribe("theme_changed", self.update_theme)
        bus.subscribe("open_settings_app", self.open_app_detail)
        bus.subscribe("open_settings_permissions", self.open_app_permissions)
        bus.subscribe("open_settings_notifications", self.open_app_notifications)
        i18n_subscribe(self.retranslate_ui)

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
            i18n_unsubscribe(self.retranslate_ui)
            bus.unsubscribe("open_settings_app", self.open_app_detail)
            bus.unsubscribe("open_settings_permissions", self.open_app_permissions)
            bus.unsubscribe("open_settings_notifications", self.open_app_notifications)
            bus.unsubscribe("theme_changed", self.update_theme)
        except Exception:
            pass
        super().closeEvent(event)

    def _init_ui(self):
        main_layout = VitreLayout.horizontal(self, spacing=0, margins=0)

        # 1. Left Sidebar
        self.sidebar = SettingsSidebar(parent=self, theme=self.theme, id="settings_sidebar")
        main_layout.addWidget(self.sidebar, 0)

        # 2. Right View Stack
        self.view_stack = QStackedWidget(self)
        self.view_stack.setObjectName("settingsViewStack")
        self.view_stack.setStyleSheet("background: transparent;")

        # Pre-populate empty scroll areas in index order for all tabs
        for tab_id, idx in sorted(TAB_INDEX_MAP.items(), key=lambda x: x[1]):
            scroll = QScrollArea(self.view_stack)
            scroll.setObjectName(f"scroll_{tab_id}")
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            scroll.setVerticalScrollBar(VitreScrollBar(Qt.Orientation.Vertical, scroll))
            scroll.setStyleSheet("""
                QScrollArea {
                    background: transparent;
                    border: none;
                }
            """)
            self._scroll_containers[tab_id] = scroll
            self.view_stack.addWidget(scroll)

        main_layout.addWidget(self.view_stack, 1)

    def select_tab(self, tab_id: str):
        """Switches active tab via controller."""
        self.controller.navigate_to(tab_id)

    def _on_controller_tab_changed(self, tab_id: str, title: str):
        if tab_id not in TAB_INDEX_MAP:
            return

        self.current_tab = tab_id
        self.sidebar.select_tab(tab_id, emit_signal=False)

        # Instantiate view on demand
        self._get_or_create_view(tab_id)

        idx = TAB_INDEX_MAP[tab_id]
        self.view_stack.setCurrentIndex(idx)
        self.page_changed.emit(tab_id, title)

    def _get_tab_title(self, tab_id: str) -> str:
        return self.controller.get_tab_title(tab_id)

    def _get_or_create_view(self, tab_id: str) -> QWidget:
        if tab_id in self._loaded_views:
            return self._loaded_views[tab_id]

        view = None
        from src.vitre_settings import views

        if tab_id == "home":
            view = views.HomeView(theme=self.theme)
            view.navigate_to_tab.connect(self.select_tab)
        elif tab_id == "network":
            view = views.NetworkView(theme=self.theme)
        elif tab_id == "bluetooth":
            view = views.BluetoothView(theme=self.theme)
        elif tab_id == "appearance":
            view = views.AppearanceView(theme=self.theme)
            view.theme_changed.connect(self.update_theme)
        elif tab_id == "apps":
            view = views.AppsView(theme=self.theme)
            view.navigate_to_notifications.connect(self.open_app_notifications)
            view.navigate_to_permissions.connect(self.open_app_permissions)
        elif tab_id == "app_notifications":
            view = views.AppNotificationsView(theme=self.theme)
        elif tab_id == "app_permissions":
            view = views.AppPermissionsView(theme=self.theme)
        elif tab_id == "icons":
            view = views.IconsView(theme=self.theme)
        elif tab_id == "desktop":
            view = views.DesktopView(theme=self.theme)
        elif tab_id == "panels":
            view = views.PanelsView(theme=self.theme)
        elif tab_id == "display":
            view = views.DisplayView(theme=self.theme)
        elif tab_id == "mouse":
            view = views.MouseView(theme=self.theme)
        elif tab_id == "shortcuts":
            view = views.ShortcutsView(theme=self.theme)
        elif tab_id == "power":
            view = views.PowerView(theme=self.theme)
        elif tab_id == "storage":
            view = views.StorageView(theme=self.theme)
            view.navigate_to_apps.connect(lambda: self.select_tab("apps"))
            view.navigate_to_app.connect(self.open_app_detail)
        elif tab_id == "sound":
            view = views.SoundView(theme=self.theme)
        elif tab_id == "language":
            view = views.LanguageView(theme=self.theme)
            view.language_changed.connect(self._on_language_changed)
        elif tab_id == "datetime":
            view = views.DatetimeView(theme=self.theme)
        elif tab_id == "users":
            view = views.UsersView(theme=self.theme)
        elif tab_id == "about":
            view = views.AboutView(theme=self.theme)

        if view is not None:
            self._loaded_views[tab_id] = view
            if tab_id in self._scroll_containers:
                page_container = QWidget()
                page_container.setObjectName(f"pageWrap_{tab_id}")
                page_container.setStyleSheet("background: transparent;")
                page_layout = VitreLayout.vertical(page_container, spacing=0, margins=(20, 16, 20, 20))
                page_layout.addWidget(view)
                self._scroll_containers[tab_id].setWidget(page_container)
                enable_drag_scroll(self._scroll_containers[tab_id])

        return view

    # --------------------------------------------------------------------------- #
    # IPC & Deep Linking Endpoints
    # --------------------------------------------------------------------------- #
    def open_app_detail(self, target_id: str) -> bool:
        return self.controller.open_app_detail(target_id)

    def open_app_notifications(self, target_id: str = "") -> bool:
        return self.controller.open_app_notifications(target_id)

    def open_app_permissions(self, target_id: str = "") -> bool:
        return self.controller.open_app_permissions(target_id)

    def _handle_open_app_detail(self, target_id: str) -> bool:
        apps_view = self._get_or_create_view("apps")
        if hasattr(apps_view, "open_app_by_id"):
            return apps_view.open_app_by_id(target_id)
        return False

    def _handle_open_app_notifications(self, target_id: str = "") -> bool:
        notif_view = self._get_or_create_view("app_notifications")
        if target_id and hasattr(notif_view, "highlight_or_filter_app"):
            notif_view.highlight_or_filter_app(target_id)
        return True

    def _handle_open_app_permissions(self, target_id: str = "") -> bool:
        perm_view = self._get_or_create_view("app_permissions")
        if target_id and hasattr(perm_view, "open_app_by_id"):
            return perm_view.open_app_by_id(target_id)
        return True

    def apply_palette(self, palette: VitrePalette):
        """Applies theme palette to sidebar and all active views."""
        self.theme = palette
        if hasattr(self, "sidebar") and self.sidebar:
            self.sidebar.apply_palette(palette)
        for view in self._loaded_views.values():
            if hasattr(view, "apply_palette") and callable(view.apply_palette):
                try:
                    view.apply_palette(palette)
                except Exception:
                    pass
            elif hasattr(view, "update_theme") and callable(view.update_theme):
                try:
                    view.update_theme(palette)
                except Exception:
                    pass

    def update_theme(self, theme=None):
        """Theme update trigger with fallback for string, Theme, or VitrePalette objects."""
        if isinstance(theme, VitrePalette):
            pal = theme
        else:
            pal = VitreTheme.current()
        self.apply_palette(pal)

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui()

    def retranslate_ui(self):
        self.sidebar.retranslate_ui()
        for view in self._loaded_views.values():
            if hasattr(view, "retranslate_ui") and callable(view.retranslate_ui):
                try:
                    view.retranslate_ui()
                except Exception:
                    pass
        self.page_changed.emit(self.current_tab, self.controller.get_tab_title(self.current_tab))


__all__ = ["SettingsContentWidget"]
