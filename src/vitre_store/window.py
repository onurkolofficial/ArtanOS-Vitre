"""
Vitre Store - Main Application Window & Embedded Host
Integrated software center supporting both standalone and embedded in-process hosting.
"""

import sys
from typing import Optional, List, Tuple
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QApplication, QMessageBox, QFrame, QPushButton, QLabel
)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal
from PySide6.QtGui import QKeySequence, QShortcut, QMouseEvent, QPainter, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur
from src.vitre_store.models import StoreCatalog, StoreCategory, AppItem
from src.vitre_store.backend import PackageManagerService
from src.vitre_store.sidebar import StoreSidebar
from src.vitre_store.toolbar import StoreToolbar
from src.vitre_store.views.discover_view import DiscoverView
from src.vitre_store.views.category_view import CategoryView
from src.vitre_store.views.installed_view import InstalledView
from src.vitre_store.views.updates_view import UpdatesView
from src.vitre_store.views.detail_view import AppDetailView
from src.vitre_shell.qvitre.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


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

        from src.vitre_locales import subscribe, unsubscribe
        subscribe(self.retranslate_ui)
        self.destroyed.connect(lambda: unsubscribe(self.retranslate_ui))


    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.root_layout = root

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

    def attach_to_titlebar(self, titlebar):
        """Attaches StoreToolbar navigation, title, and refresh buttons into host window titlebar."""
        if hasattr(self, "toolbar") and self.toolbar:
            self.root_layout.removeWidget(self.toolbar)
            self.toolbar.hide()
            self.toolbar.attach_to_titlebar(titlebar)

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

    def retranslate_ui(self, *args):
        """Retranslates all child widgets and views when system language changes."""
        if hasattr(self, "toolbar") and hasattr(self.toolbar, "retranslate_ui"):
            self.toolbar.retranslate_ui()
        if hasattr(self, "sidebar") and hasattr(self.sidebar, "retranslate_ui"):
            self.sidebar.retranslate_ui()
        if hasattr(self, "view_discover") and hasattr(self.view_discover, "retranslate_ui"):
            self.view_discover.retranslate_ui()
        if hasattr(self, "view_category") and hasattr(self.view_category, "retranslate_ui"):
            cat = getattr(self.sidebar, "_current_category", None)
            self.view_category.retranslate_ui(cat)
        if hasattr(self, "view_installed") and hasattr(self.view_installed, "refresh_list"):
            self.view_installed.refresh_list()
        if hasattr(self, "view_updates") and hasattr(self.view_updates, "refresh_list"):
            self.view_updates.refresh_list()
        # Update current view title
        curr_cat = getattr(self.sidebar, "_current_category", None)
        if curr_cat == StoreCategory.DISCOVER:
            self.toolbar.set_title(_("Discover"))
        elif curr_cat:
            self.toolbar.set_title(curr_cat.title)


def create_store_widget(start_category: Optional[StoreCategory] = None, start_app_id: Optional[str] = None, theme=None) -> StoreContentWidget:
    """Factory creating Vitre Store content widget for embedded hosting."""
    return StoreContentWidget(start_category=start_category, start_app_id=start_app_id, theme=theme)


class StoreTitleBar(QFrame):
    """
    Drag-enabled TitleBar for standalone Vitre Store window.
    """
    def __init__(self, window: 'VitreStoreWindow', parent=None):
        super().__init__(parent)
        self.window = window
        self._is_dragging = False
        self._drag_start_pos: Optional[QPoint] = None
        self._window_start_pos: Optional[QPoint] = None
        self.setFixedHeight(40)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border-bottom: 1px solid rgba(255, 255, 255, 0.08);")

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.window.pos()
            event.accept()
        elif event.button() == Qt.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.handle_titlebar_context_menu(gp)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        if not self._is_dragging and (event.buttons() & Qt.LeftButton):
            self._is_dragging = True
            self._drag_start_pos = curr_pos
            self._window_start_pos = self.window.pos()

        if self._is_dragging and (event.buttons() & Qt.LeftButton):
            curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            if getattr(self.window, "_is_maximized", False):
                max_w = max(1, self.window.width())
                ratio_x = max(0.1, min(0.9, (curr_pos.x() - self.window.x()) / max_w))
                self.window._toggle_maximize()
                restored_w = self.window.width()
                new_x = int(curr_pos.x() - (restored_w * ratio_x))
                new_y = max(0, curr_pos.y() - 15)
                self.window.move(new_x, new_y)
                self._window_start_pos = QPoint(new_x, new_y)
                self._drag_start_pos = curr_pos

            delta = curr_pos - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            self.window.move(new_pos)
            wh = self.window.windowHandle()
            if wh:
                wh.setPosition(new_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._is_dragging = False
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.window._toggle_maximize()
            event.accept()

    def setup_store_header(self, nav_widget: QWidget, title_widget: QWidget, refresh_btn: QPushButton):
        nav_widget.setParent(self)
        title_widget.setParent(self)
        self.header_actions_layout.addWidget(nav_widget, 0, Qt.AlignVCenter)
        self.header_actions_layout.addWidget(title_widget, 0, Qt.AlignVCenter)
        self.header_actions_layout.addStretch(1)

        refresh_btn.setParent(self)
        idx = self.main_layout.indexOf(self.min_btn)
        if idx >= 0:
            self.main_layout.insertWidget(idx, refresh_btn, 0, Qt.AlignVCenter)
        else:
            self.main_layout.addWidget(refresh_btn, 0, Qt.AlignVCenter)

        btn_style = """
            QPushButton#storeToolbarBtn, QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton#storeToolbarBtn:hover, QPushButton:hover {
                background: rgba(255, 255, 255, 0.18);
                border-color: rgba(255, 255, 255, 0.30);
            }
            QPushButton#storeToolbarBtn:pressed, QPushButton:pressed {
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }
            QPushButton#storeToolbarBtn:disabled, QPushButton:disabled {
                background: rgba(255, 255, 255, 0.02);
                border: 1px solid rgba(255, 255, 255, 0.05);
            }
        """
        refresh_btn.setStyleSheet(btn_style)
        for btn in nav_widget.findChildren(QPushButton):
            btn.setStyleSheet(btn_style)



class VitreStoreWindow(FrostedGlassMixin, QMainWindow):
    """
    Standalone Application Window for Vitre Store with acrylic glass backdrop and unified header.
    """
    def __init__(self, start_app_id: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Vitre Store") + " - Software Center")
        self._is_maximized = False
        self._normal_geometry = QRect()
        self.setMinimumSize(920, 600)
        self.resize(1080, 680)

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.central_container = QWidget(self)
        self.central_container.setObjectName("storeCentralContainer")
        self.central_container.setStyleSheet("QWidget#storeCentralContainer { background: transparent; }")
        self.setCentralWidget(self.central_container)

        self.root_layout = QVBoxLayout(self.central_container)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # 1. Custom Frameless Titlebar
        self.titlebar = StoreTitleBar(self, self.central_container)
        self.titlebar.main_layout = QHBoxLayout(self.titlebar)
        self.titlebar.main_layout.setContentsMargins(10, 0, 8, 0)
        self.titlebar.main_layout.setSpacing(8)

        # App Icon
        self.app_icon_lbl = QLabel(self.titlebar)
        self.app_icon_lbl.setPixmap(SvgIconHelper.pixmap("store", "#38bdf8", 16))
        self.app_icon_lbl.setFixedSize(18, 18)
        self.app_icon_lbl.setScaledContents(True)
        self.titlebar.main_layout.addWidget(self.app_icon_lbl)

        # Header actions layout (Nav + Title + Stretch)
        self.titlebar.header_actions_layout = QHBoxLayout()
        self.titlebar.header_actions_layout.setContentsMargins(0, 0, 0, 0)
        self.titlebar.header_actions_layout.setSpacing(6)
        self.titlebar.main_layout.addLayout(self.titlebar.header_actions_layout, 1)

        # Window Controls (—, □, ✕)
        btn_style = """
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.18);
                border-color: rgba(255, 255, 255, 0.30);
            }
        """
        self.titlebar.min_btn = QPushButton(self.titlebar)
        self.titlebar.min_btn.setFixedSize(26, 26)
        self.titlebar.min_btn.setIcon(SvgIconHelper.icon("window_minimize", "#e2e8f0", 12))
        self.titlebar.min_btn.setIconSize(QSize(12, 12))
        self.titlebar.min_btn.setToolTip(_("Minimize"))
        self.titlebar.min_btn.setStyleSheet(btn_style)
        self.titlebar.min_btn.clicked.connect(self.showMinimized)
        self.titlebar.main_layout.addWidget(self.titlebar.min_btn)

        self.titlebar.max_btn = QPushButton(self.titlebar)
        self.titlebar.max_btn.setFixedSize(26, 26)
        self.titlebar.max_btn.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
        self.titlebar.max_btn.setIconSize(QSize(12, 12))
        self.titlebar.max_btn.setToolTip(_("Maximize"))
        self.titlebar.max_btn.setStyleSheet(btn_style)
        self.titlebar.max_btn.clicked.connect(self._toggle_maximize)
        self.titlebar.main_layout.addWidget(self.titlebar.max_btn)

        self.titlebar.close_btn = QPushButton(self.titlebar)
        self.titlebar.close_btn.setFixedSize(26, 26)
        self.titlebar.close_btn.setIcon(SvgIconHelper.icon("window_close", "#e2e8f0", 11))
        self.titlebar.close_btn.setIconSize(QSize(11, 11))
        self.titlebar.close_btn.setToolTip(f"{_('Close')} (Alt+F4)")
        self.titlebar.close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.88);
                border-color: #ef4444;
            }
        """)
        self.titlebar.close_btn.clicked.connect(self.close)
        self.titlebar.main_layout.addWidget(self.titlebar.close_btn)

        # Content Widget
        self.content_widget = StoreContentWidget(start_app_id=start_app_id, parent=self)
        self.content_widget.attach_to_titlebar(self.titlebar)

        self.root_layout.addWidget(self.titlebar)
        self.root_layout.addWidget(self.content_widget, 1)
        # Shared QVitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    def start_window_drag(self, event: QMouseEvent):
        """Called by children to initiate window movement."""
        if hasattr(self, "titlebar") and self.titlebar:
            self.titlebar._is_dragging = True
            self.titlebar._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.titlebar._window_start_pos = self.pos()

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "set_maximized"):
            self.titlebar.set_maximized(self._frosted_is_maximized())


    def showEvent(self, event):
        super().showEvent(event)
        enable_window_blur(self, "vitre-store")
