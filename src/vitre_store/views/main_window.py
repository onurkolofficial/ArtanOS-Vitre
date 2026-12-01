# -*- coding: utf-8 -*-
"""
Vitre Store - Main Application Window & Content View
Integrates StoreSidebar, StoreToolbar, ViewStack (Discover, Categories, Installed, Updates, Details),
and the decoupled StoreController.
Derived from VitreWindow for frosted glass aesthetic, smooth lifecycle, and unified styling.
"""

from typing import Optional, List, Tuple, Any
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QStackedWidget, QFrame
)
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreWindow,
    VitreLayout,
    VitreCard,
    VitreText,
    VitreButton,
)
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_store.core.models import StoreCatalog, StoreCategory, AppItem
from src.vitre_store.controllers.store_controller import StoreController
from src.vitre_store.layouts import StoreSidebar, StoreToolbar
from src.vitre_store.views.discover_view import DiscoverView
from src.vitre_store.views.category_view import CategoryView
from src.vitre_store.views.installed_view import InstalledView
from src.vitre_store.views.updates_view import UpdatesView
from src.vitre_store.views.detail_view import AppDetailView


class StoreContentWidget(QWidget):
    """
    Core Software Store Content Widget embeddable in VitreWindowContainer or VitreStoreWindow.
    """
    title_changed = Signal(str)

    def __init__(
        self,
        controller: Optional[StoreController] = None,
        start_category: Optional[StoreCategory] = None,
        start_app_id: Optional[str] = None,
        theme=None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("storeContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.controller = controller or StoreController(parent=self)
        self._init_ui()
        self._connect_signals()

        # Initial Navigation
        if start_app_id:
            app = self.controller.catalog.get_app(start_app_id)
            if app:
                self.controller.select_app(app)
            else:
                self.controller.select_category(start_category or StoreCategory.DISCOVER)
        else:
            self.controller.select_category(start_category or StoreCategory.DISCOVER)

        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    def cleanup(self):
        """Cleanup subscriptions on close."""
        try:
            from src.vitre_locales import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=0, margins=0)

        # 1. Header Toolbar
        self.toolbar = StoreToolbar(theme=self.theme, parent=self)
        root.addWidget(self.toolbar)

        # 2. Main Body (Horizontal: Sidebar + Divider + Stack)
        body = QWidget(self)
        body.setAttribute(Qt.WA_TranslucentBackground, True)
        body_layout = VitreLayout.horizontal(parent=body, spacing=0, margins=0)

        # 2a. Sidebar
        self.sidebar = StoreSidebar(self.controller.catalog, theme=self.theme, parent=body)
        body_layout.addWidget(self.sidebar, 0)

        # 2b. Views Stack
        self.stack = QStackedWidget(body)
        self.stack.setStyleSheet("background: transparent;")

        self.view_discover = DiscoverView(self.controller.catalog, theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.view_discover)

        self.view_category = CategoryView(theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.view_category)

        self.view_installed = InstalledView(self.controller.catalog, theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.view_installed)

        self.view_updates = UpdatesView(self.controller.catalog, theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.view_updates)

        self.view_detail = AppDetailView(theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.view_detail)

        body_layout.addWidget(self.stack, 1)
        root.addWidget(body, 1)

    def _connect_signals(self):
        # Toolbar actions
        self.toolbar.back_requested.connect(self.controller.go_back)
        self.toolbar.forward_requested.connect(self.controller.go_forward)
        self.toolbar.refresh_requested.connect(self.controller.reload_catalog)

        # Controller state
        self.controller.category_changed.connect(self._on_category_changed)
        self.controller.app_selected.connect(self._on_app_selected)
        self.controller.history_changed.connect(self.toolbar.set_history_state)
        self.controller.operation_finished.connect(self._on_operation_finished)
        self.controller.catalog_reloaded.connect(self._on_catalog_reloaded)

        # Sidebar navigation
        self.sidebar.category_selected.connect(self.controller.select_category)

        # Subviews interaction
        self.view_discover.app_selected.connect(self.controller.select_app)
        self.view_discover.action_requested.connect(self._on_quick_action)
        self.view_discover.search_changed.connect(self._on_search_query)

        self.view_category.app_selected.connect(self.controller.select_app)
        self.view_category.action_requested.connect(self._on_quick_action)
        self.view_category.search_changed.connect(self._on_search_query)

        self.view_installed.app_selected.connect(self.controller.select_app)
        self.view_installed.uninstall_requested.connect(lambda app: self.controller.uninstall_app(app.id))

        self.view_updates.app_selected.connect(self.controller.select_app)
        self.view_updates.update_requested.connect(lambda app: self.controller.update_app(app.id))
        self.view_updates.update_all_requested.connect(self.controller.update_all_apps)

        self.view_detail.install_requested.connect(lambda app: self.controller.install_app(app.id))
        self.view_detail.uninstall_requested.connect(lambda app: self.controller.uninstall_app(app.id))

    def _on_category_changed(self, category: StoreCategory):
        self.sidebar.select_category(category, emit_signal=False)
        self.toolbar.set_title(category.title)

        if category == StoreCategory.DISCOVER:
            self.stack.setCurrentWidget(self.view_discover)
            if hasattr(self.view_discover, "refresh_ui"):
                self.view_discover.refresh_ui()
        elif category == StoreCategory.INSTALLED:
            self.stack.setCurrentWidget(self.view_installed)
            if hasattr(self.view_installed, "refresh_list"):
                self.view_installed.refresh_list()
        elif category == StoreCategory.UPDATES:
            self.stack.setCurrentWidget(self.view_updates)
            self.controller.check_for_updates()
            if hasattr(self.view_updates, "refresh_list"):
                self.view_updates.refresh_list()
        else:
            apps = self.controller.get_apps_by_category(category)
            self.view_category.set_category(category, apps)
            self.stack.setCurrentWidget(self.view_category)

    def _on_app_selected(self, app: AppItem):
        self.toolbar.set_title(app.name)
        self.view_detail.set_app(app)
        self.stack.setCurrentWidget(self.view_detail)

    def _on_search_query(self, query: str):
        if not query.strip():
            self._on_category_changed(self.controller.current_category)
            return

        results = self.controller.search_apps(query)
        self.toolbar.set_title(f"{_('Search')}: {query}")
        self.view_category.set_search_results(query, results)
        self.stack.setCurrentWidget(self.view_category)

    def _on_quick_action(self, app: AppItem):
        if app.is_installed:
            # Already installed, select to view or launch
            self.controller.select_app(app)
        else:
            self.controller.install_app(app.id)

    def _on_operation_finished(self, app_id: str, action: str, success: bool, message: str):
        self.sidebar.update_badges()
        if success:
            VitreAlert.information(self, _("Operation Successful"), message)
        else:
            VitreAlert.warning(self, _("Operation Error"), message)

        # Also surface the result as a desktop notification, so background
        # installs/removals are visible without the Store window in front.
        try:
            from src.vitre_shell.services.notifications import send_ipc_notification
            action_key = str(action or "").lower()
            if success:
                if "uninstall" in action_key or "remove" in action_key:
                    summary = _("Application Removed")
                    icon = "trash"
                elif "update" in action_key or "upgrade" in action_key:
                    summary = _("Application Updated")
                    icon = "refresh"
                else:
                    summary = _("Application Installed")
                    icon = "download"
            else:
                summary = _("Store Operation Failed")
                icon = "warning"
            send_ipc_notification(
                app_name=_("Vitre Store"),
                summary=summary,
                body=message or str(app_id),
                icon=icon,
                timeout_ms=6000,
                urgency=1 if success else 2,
                app_id="vitre-store",
                desktop_entry="vitre-store",
                sound=True,
            )
        except Exception:
            pass

    def _on_catalog_reloaded(self):
        self.sidebar.update_badges()
        curr = self.stack.currentWidget()
        if hasattr(curr, "refresh_ui"):
            curr.refresh_ui()
        elif hasattr(curr, "refresh_list"):
            curr.refresh_list()

    def retranslate_ui(self, *args):
        """Retranslates all child widgets on locale change."""
        self.toolbar.retranslate_ui()
        self.sidebar.retranslate_ui()
        if hasattr(self.view_discover, "retranslate_ui"):
            self.view_discover.retranslate_ui()
        if hasattr(self.view_category, "retranslate_ui"):
            self.view_category.retranslate_ui()
        if hasattr(self.view_installed, "retranslate_ui"):
            self.view_installed.retranslate_ui()
        if hasattr(self.view_updates, "retranslate_ui"):
            self.view_updates.retranslate_ui()
        if hasattr(self.view_detail, "retranslate_ui"):
            self.view_detail.retranslate_ui()


class VitreStoreWindow(VitreWindow):
    """Standalone Application Window for Vitre Software Store."""

    def __init__(
        self,
        start_category: Optional[StoreCategory] = None,
        start_app_id: Optional[str] = None,
        theme=None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(
            title=_("Software Store"),
            icon="store",
            width=1180,
            height=720,
            min_width=920,
            min_height=580,
            resizable=True,
            parent=parent,
        )
        self.theme = theme
        self.content_widget = StoreContentWidget(
            start_category=start_category,
            start_app_id=start_app_id,
            theme=theme,
            parent=self
        )
        self.set_content_widget(self.content_widget)

    @property
    def sidebar(self):
        return self.content_widget.sidebar

    @property
    def toolbar(self):
        return self.content_widget.toolbar

    @property
    def controller(self):
        return self.content_widget.controller

    @property
    def stack(self):
        return self.content_widget.stack

    def retranslate_ui(self):
        self.set_title(_("Software Store"))
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.retranslate_ui()

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.cleanup()
        super().closeEvent(event)


def create_store_widget(theme=None, start_category=None, start_app_id=None) -> StoreContentWidget:
    """Factory creating an embedded software store widget for VitreWindowContainer."""
    return StoreContentWidget(theme=theme, start_category=start_category, start_app_id=start_app_id)
