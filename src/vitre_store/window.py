"""
Vitre Store - Main Application Window & Embedded Host
Integrated software center supporting both standalone and embedded in-process hosting.
"""

import sys
from typing import Optional, List, Tuple
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QApplication, QMessageBox
)
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QKeySequence, QShortcut

from src.vitre_shell.i18n import _
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_store.models import StoreCatalog, StoreCategory, AppItem
from src.vitre_store.backend import PackageManagerService
from src.vitre_store.sidebar import StoreSidebar
from src.vitre_store.toolbar import StoreToolbar
from src.vitre_store.views.discover_view import DiscoverView
from src.vitre_store.views.category_view import CategoryView
from src.vitre_store.views.installed_view import InstalledView
from src.vitre_store.views.updates_view import UpdatesView
from src.vitre_store.views.detail_view import AppDetailView


class StoreContentWidget(QWidget):
    """
    Core Artan Linux Software Store Widget.
    """
    def __init__(self, start_category: Optional[StoreCategory] = None, start_app_id: Optional[str] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("storeContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        # Models & Backend
        self.catalog = StoreCatalog()
        self.backend = PackageManagerService(self.catalog, parent=self)

        # Navigation History Stack: List[Tuple[stack_index, title, payload]]
        self._nav_history: List[Tuple[int, str, any]] = []
        self._history_index = -1

        self._init_ui()
        self._connect_signals()
        self._setup_shortcuts()

        # Initial Navigation
        if start_app_id:
            app = self.catalog.get_app(start_app_id)
            if app:
                self._navigate_to_detail(app)
            else:
                self._navigate_to_category(start_category or StoreCategory.DISCOVER)
        else:
            self._navigate_to_category(start_category or StoreCategory.DISCOVER)

        self.update_theme(self.theme)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1. Header Toolbar
        self.toolbar = StoreToolbar(theme=self.theme, parent=self)
        root.addWidget(self.toolbar)

        # 2. Main Body
        body = QWidget(self)
        body.setObjectName("storeBody")
        body.setStyleSheet("QWidget#storeBody { background: transparent; }")
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # 2a. Sidebar
        self.sidebar = StoreSidebar(self.catalog, theme=self.theme, parent=body)
        body_layout.addWidget(self.sidebar)

        # 2b. View Stack
        self.stack = QStackedWidget(body)
        self.stack.setObjectName("storeViewStack")
        self.stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("QStackedWidget#storeViewStack { background: transparent; }")

        self.view_discover = DiscoverView(self.catalog, theme=self.theme, parent=self.stack)
        self.view_category = CategoryView(theme=self.theme, parent=self.stack)
        self.view_installed = InstalledView(self.catalog, theme=self.theme, parent=self.stack)
        self.view_updates = UpdatesView(self.catalog, theme=self.theme, parent=self.stack)
        self.view_detail = AppDetailView(theme=self.theme, parent=self.stack)

        self.stack.addWidget(self.view_discover)   # Index 0
        self.stack.addWidget(self.view_category)   # Index 1
        self.stack.addWidget(self.view_installed)  # Index 2
        self.stack.addWidget(self.view_updates)    # Index 3
        self.stack.addWidget(self.view_detail)     # Index 4

        body_layout.addWidget(self.stack, 1)
        root.addWidget(body, 1)

    def _connect_signals(self):
        # Toolbar signals
        self.toolbar.back_requested.connect(self.go_back)
        self.toolbar.forward_requested.connect(self.go_forward)
        self.toolbar.refresh_requested.connect(self._on_refresh_catalog)

        # Fixed Top Search Bar Signals
        self.view_discover.search_changed.connect(self._on_discover_search)
        self.view_category.search_changed.connect(self._on_category_search)

        # Sidebar navigation
        self.sidebar.category_selected.connect(self._navigate_to_category)

        # View events -> Detail page navigation
        self.view_discover.app_selected.connect(self._navigate_to_detail)
        self.view_discover.action_requested.connect(self._on_app_action)
        self.view_category.app_selected.connect(self._navigate_to_detail)
        self.view_category.action_requested.connect(self._on_app_action)
        self.view_installed.app_selected.connect(self._navigate_to_detail)
        self.view_installed.uninstall_requested.connect(lambda app: self.backend.uninstall_app(app.id))
        self.view_updates.app_selected.connect(self._navigate_to_detail)
        self.view_updates.update_requested.connect(lambda app: self.backend.update_app(app.id))
        self.view_updates.update_all_requested.connect(self.backend.update_all)

        # Detail View Actions
        self.view_detail.install_requested.connect(lambda app: self.backend.install_app(app.id))
        self.view_detail.uninstall_requested.connect(lambda app: self.backend.uninstall_app(app.id))
        self.view_detail.launch_requested.connect(lambda app: self.backend.launch_app(app.id, getattr(self.window(), "bridge", None)))

        # Backend Progress Signals
        self.backend.operation_progress.connect(self._on_op_progress)
        self.backend.operation_finished.connect(self._on_op_finished)
        self.backend.installed_changed.connect(self._on_installed_changed)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Alt+Left"), self, self.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, self.go_forward)
        QShortcut(QKeySequence("Ctrl+F"), self, self._focus_search)
        QShortcut(QKeySequence("F5"), self, self._on_refresh_catalog)

    def _focus_search(self):
        idx = self.stack.currentIndex()
        if idx == 0:
            self.view_discover.search_header.search_input.setFocus()
            self.view_discover.search_header.search_input.selectAll()
        elif idx == 1:
            self.view_category.search_header.search_input.setFocus()
            self.view_category.search_header.search_input.selectAll()

    def _navigate_to_category(self, category: StoreCategory, add_history: bool = True):
        self.sidebar.set_active_category(category)
        self.toolbar.set_title(category.title)

        if category == StoreCategory.DISCOVER:
            self.stack.setCurrentIndex(0)
            self.view_discover.refresh_ui()
            if add_history:
                self._push_history(0, category.title, category)
        elif category == StoreCategory.INSTALLED:
            self.stack.setCurrentIndex(2)
            self.view_installed.refresh_list()
            if add_history:
                self._push_history(2, category.title, category)
        elif category == StoreCategory.UPDATES:
            self.stack.setCurrentIndex(3)
            self.view_updates.refresh_list()
            if add_history:
                self._push_history(3, category.title, category)
        else:
            self.stack.setCurrentIndex(1)
            # Reset search input in category view when switching categories
            self.view_category.search_header.search_input.blockSignals(True)
            self.view_category.search_header.clear()
            self.view_category.search_header.search_input.setPlaceholderText(
                f"{_('Search in')} {category.title}..."
            )
            self.view_category.search_header.search_input.blockSignals(False)
            apps = self.catalog.get_by_category(category)
            self.view_category.set_apps(apps)
            if add_history:
                self._push_history(1, category.title, category)

    def _navigate_to_detail(self, app: AppItem, add_history: bool = True):
        self.view_detail.set_app(app)
        self.toolbar.set_title(app.name)
        self.stack.setCurrentIndex(4)
        if add_history:
            self._push_history(4, app.name, app)

    def _push_history(self, stack_idx: int, title: str, payload: any):
        self._nav_history = self._nav_history[:self._history_index + 1]
        self._nav_history.append((stack_idx, title, payload))
        self._history_index = len(self._nav_history) - 1
        self._update_history_buttons()

    def go_back(self):
        if self._history_index > 0:
            self._history_index -= 1
            idx, title, payload = self._nav_history[self._history_index]
            self._restore_history_state(idx, title, payload)

    def go_forward(self):
        if self._history_index < len(self._nav_history) - 1:
            self._history_index += 1
            idx, title, payload = self._nav_history[self._history_index]
            self._restore_history_state(idx, title, payload)

    def _restore_history_state(self, idx: int, title: str, payload: any):
        self.toolbar.set_title(title)
        self.stack.setCurrentIndex(idx)
        if isinstance(payload, StoreCategory):
            self.sidebar.set_active_category(payload)
        elif isinstance(payload, AppItem):
            self.view_detail.set_app(payload)
        self._update_history_buttons()

    def _update_history_buttons(self):
        can_back = self._history_index > 0
        can_forward = self._history_index < len(self._nav_history) - 1
        self.toolbar.set_nav_state(can_back, can_forward)

    def _on_discover_search(self, query: str):
        q = query.strip()
        if q:
            results = self.catalog.search_apps(q)
            self.toolbar.set_title(f"{_('Search')}: '{q}'")
            self.stack.setCurrentIndex(1)
            self.view_category.search_header.search_input.blockSignals(True)
            self.view_category.search_header.setText(query)
            self.view_category.search_header.search_input.blockSignals(False)
            self.view_category.set_apps(results)

    def _on_category_search(self, query: str):
        q = query.strip()
        if q:
            # Search across current category or all
            cat = self.sidebar._current_category
            if cat in (StoreCategory.DISCOVER, StoreCategory.INSTALLED, StoreCategory.UPDATES):
                results = self.catalog.search_apps(q)
            else:
                results = self.catalog.search_apps(q, cat)
            self.toolbar.set_title(f"{_('Search')}: '{q}'")
            self.view_category.set_apps(results)
        else:
            cat = self.sidebar._current_category
            self.toolbar.set_title(cat.title)
            apps = self.catalog.get_by_category(cat)
            self.view_category.set_apps(apps)

    def _on_app_action(self, app: AppItem):
        if app.is_installed:
            self.backend.launch_app(app.id, getattr(self.window(), "bridge", None))
        else:
            self.backend.install_app(app.id)

    def _on_op_progress(self, app_id: str, percent: int, text: str):
        if self.view_detail._app and self.view_detail._app.id == app_id:
            self.view_detail.set_progress(percent, text)

    def _on_op_finished(self, app_id: str, action: str, success: bool, msg: str):
        self.sidebar.update_badges()
        self.view_discover.refresh_ui()
        self.view_category.refresh_ui()
        self.view_installed.refresh_list()
        self.view_updates.refresh_list()
        if self.view_detail._app and self.view_detail._app.id == app_id:
            self.view_detail._build_content()

    def _on_installed_changed(self):
        self.sidebar.update_badges()

    def _on_refresh_catalog(self):
        self.catalog._load_catalog()
        self.sidebar.update_badges()
        self._navigate_to_category(self.sidebar._current_category, add_history=False)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.toolbar.update_theme(self.theme)
        self.sidebar.update_theme(self.theme)
        self.view_discover.update_theme(self.theme)
        self.view_category.update_theme(self.theme)
        self.view_installed.update_theme(self.theme)
        self.view_updates.update_theme(self.theme)
        self.view_detail.update_theme(self.theme)


def create_store_widget(start_category: Optional[StoreCategory] = None, start_app_id: Optional[str] = None, theme=None) -> StoreContentWidget:
    """Factory creating Vitre Store content widget for embedded hosting."""
    return StoreContentWidget(start_category=start_category, start_app_id=start_app_id, theme=theme)


class VitreStoreWindow(QMainWindow):
    """
    Standalone Application Window for Vitre Store.
    """
    def __init__(self, start_app_id: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Vitre Store") + " - Software Center")
        self.setMinimumSize(920, 600)
        self.resize(1080, 680)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.content_widget = StoreContentWidget(start_app_id=start_app_id, parent=self)
        self.setCentralWidget(self.content_widget)

    def showEvent(self, event):
        super().showEvent(event)
        enable_window_blur(self, "vitre-store")
