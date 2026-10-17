"""
Vitre Files - Main Application Window & Embedded Content Widget
Hosts Places Sidebar, Toolbar, Breadcrumbs, Views, Context Menus, and Status Bar.
Supports both standalone window execution and in-process Artan Linux Window Manager embedding.
"""

import json
import os
import sys
from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QStackedWidget, QMenu, QApplication, QMessageBox, QSizePolicy, QPushButton,
    QDialog,
)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal, QMimeData
from PySide6.QtGui import QKeySequence, QAction, QShortcut, QCursor, QMouseEvent, QPainter, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.menu import QVitreMenu
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur
from src.vitre_shell.qvitre.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag
from src.vitre_shell.services.auth_service import is_running_as_admin
from src.vitre_files.file_model import FileSystemService, FileInfo, ViewMode, SortField, SortOrder, IconSize
from src.vitre_files.tab_bar import FilesTabBar
from src.vitre_files.sidebar import PlacesSidebar
from src.vitre_files.toolbar import FilesToolbar
from src.vitre_files.views import FilesGridView, FilesListView
from src.vitre_files.operations import FileOperations, clipboard
from src.vitre_files.dialogs import FilePropertiesDialog


class FilesContentWidget(QWidget):
    """
    Complete File Manager UI component that can be hosted embedded or standalone.
    Supports multi-tab directory browsing sessions.
    """
    path_changed = Signal(Path)

    def __init__(self, initial_path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        if self.theme is None:
            try:
                from src.vitre_shell.core.config import config
                from src.vitre_shell.theme import Theme
                self.theme = Theme(config)
            except Exception:
                pass
        self.setObjectName("filesContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        self._tabs = {}
        self._tab_counter: int = 1
        self._active_tab_id: Optional[str] = None
        self.service: Optional[FileSystemService] = None
        self._current_displayed_files: List[FileInfo] = []



        self._init_ui()
        self._setup_shortcuts()
        self._connect_signals()

        # Load persisted icon size
        try:
            from src.vitre_shell.core.config import config
            saved_size = config.get("files.icon_size", "medium")
            self._current_icon_size = IconSize(saved_size)
        except Exception:
            self._current_icon_size = IconSize.MEDIUM

        self.toolbar.set_icon_size(self._current_icon_size)
        self.grid_view.set_icon_size(self._current_icon_size)
        self.list_view.set_icon_size(self._current_icon_size)

        # Initialize first tab
        init_p = initial_path or Path.home()
        self.create_tab(initial_path=init_p, switch_to=True)
        self.update_theme(self.theme)
        self.retranslate_ui()

        # Subscribe to icon theme changes for live file manager updates
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
        except Exception:
            pass

        # Subscribe to language changes for dynamic retranslation
        try:
            from src.vitre_shell.i18n import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    def _on_icon_theme_changed(self, theme_id=None):
        """Refreshes active file manager view when icon theme changes."""
        if self.service:
            self.service.refresh()
        if hasattr(self, "sidebar") and hasattr(self.sidebar, "update_theme"):
            self.sidebar.update_theme(self.theme)
        if hasattr(self, "tab_bar") and hasattr(self.tab_bar, "update_theme"):
            self.tab_bar.update_theme(self.theme)

    def retranslate_ui(self, *args):
        """Retranslates all child widgets, toolbars, sidebars, tabs, views, and status labels."""
        if hasattr(self, "toolbar") and hasattr(self.toolbar, "retranslate_ui"):
            self.toolbar.retranslate_ui()
        if hasattr(self, "sidebar") and hasattr(self.sidebar, "retranslate_ui"):
            self.sidebar.retranslate_ui()
        if hasattr(self, "tab_bar") and hasattr(self.tab_bar, "retranslate_ui"):
            self.tab_bar.retranslate_ui()
        if hasattr(self, "grid_view") and hasattr(self.grid_view, "retranslate_ui"):
            self.grid_view.retranslate_ui()
        if hasattr(self, "list_view") and hasattr(self.list_view, "retranslate_ui"):
            self.list_view.retranslate_ui()
        if hasattr(self, "empty_title"):
            self.empty_title.setText(_("This folder is empty"))
        if hasattr(self, "empty_subtitle"):
            self.empty_subtitle.setText(_("No files or folders in this location"))
        if hasattr(self, "admin_title"):
            self.admin_title.setText(_("Administrator permissions required for this folder"))
        if hasattr(self, "admin_subtitle"):
            self.admin_subtitle.setText(_("Administrator privileges required to access this folder"))
        if hasattr(self, "admin_btn"):
            self.admin_btn.setText(_("Open as Administrator"))
        if hasattr(self, "trash_banner"):
            self._update_trash_banner_state()
        self._update_status_bar()
        if self.service:
            self.service.refresh()

    def _init_ui(self):
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # Admin banner if running as root
        if is_running_as_admin():
            admin_banner = QFrame(self)
            admin_banner.setObjectName("filesAdminBanner")
            admin_banner.setFixedHeight(26)
            admin_banner.setStyleSheet(
                "QFrame#filesAdminBanner { background: #dc2626; border-bottom: 1px solid #991b1b; }"
            )
            b_layout = QHBoxLayout(admin_banner)
            b_layout.setContentsMargins(12, 0, 12, 0)
            b_layout.setSpacing(8)
            sh = QLabel(admin_banner)
            sh.setPixmap(SvgIconHelper.pixmap("shield", "#ffffff", 13))
            sh.setFixedSize(13, 13)
            b_layout.addWidget(sh)
            lbl = QLabel(_("Administrator Mode â€” Running with root privileges"), admin_banner)
            lbl.setStyleSheet("color: #ffffff; font-weight: 600; font-size: 11px; background: transparent; border: none;")
            b_layout.addWidget(lbl)
            b_layout.addStretch(1)
            hint = QLabel(_("Full access to all files"), admin_banner)
            hint.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 10px; background: transparent; border: none;")
            b_layout.addWidget(hint)
            self.root_layout.addWidget(admin_banner)

        # 0. Tab Bar
        self.tab_bar = FilesTabBar(theme=self.theme, parent=self)
        self.root_layout.addWidget(self.tab_bar)

        # 1. Header Toolbar
        self.toolbar = FilesToolbar(theme=self.theme, parent=self)
        self.root_layout.addWidget(self.toolbar)

        # 2. Main Body (Sidebar + Content View Stack)
        body = QWidget(self)
        body.setObjectName("filesBody")
        body.setStyleSheet("QWidget#filesBody { background: transparent; }")
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # 2a. Sidebar
        self.sidebar = PlacesSidebar(theme=self.theme, parent=body)
        body_layout.addWidget(self.sidebar)

        # 2b. Right Views Container
        view_container = QWidget(body)
        view_container.setObjectName("viewContainer")
        view_container.setStyleSheet("QWidget#viewContainer { background: transparent; }")
        view_layout = QVBoxLayout(view_container)
        view_layout.setContentsMargins(0, 0, 0, 0)
        view_layout.setSpacing(0)

        # Trash Action Banner (visible when browsing Trash folder)
        self.trash_banner = QFrame(view_container)
        self.trash_banner.setObjectName("filesTrashBanner")
        self.trash_banner.setFixedHeight(44)
        trash_b_layout = QHBoxLayout(self.trash_banner)
        trash_b_layout.setContentsMargins(14, 4, 14, 4)
        trash_b_layout.setSpacing(10)

        self.trash_icon = QLabel(self.trash_banner)
        self.trash_icon.setFixedSize(18, 18)
        self.trash_icon.setAlignment(Qt.AlignCenter)
        trash_b_layout.addWidget(self.trash_icon)

        self.trash_info_lbl = QLabel(_("Items in Trash are permanently deleted when emptied"), self.trash_banner)
        self.trash_info_lbl.setObjectName("trashInfoLbl")
        trash_b_layout.addWidget(self.trash_info_lbl)

        trash_b_layout.addStretch(1)

        self.btn_trash_restore = QPushButton(_("Restore"), self.trash_banner)
        self.btn_trash_restore.setObjectName("trashRestoreBtn")
        self.btn_trash_restore.setCursor(Qt.PointingHandCursor)
        self.btn_trash_restore.setIcon(SvgIconHelper.icon("refresh", "#ffffff", 13))
        self.btn_trash_restore.setIconSize(QSize(13, 13))
        self.btn_trash_restore.setFixedHeight(30)
        self.btn_trash_restore.clicked.connect(self._action_restore)
        self.btn_trash_restore.hide()
        trash_b_layout.addWidget(self.btn_trash_restore)

        self.btn_trash_delete = QPushButton(_("Permanently Delete"), self.trash_banner)
        self.btn_trash_delete.setObjectName("trashDeleteBtn")
        self.btn_trash_delete.setCursor(Qt.PointingHandCursor)
        self.btn_trash_delete.setIcon(SvgIconHelper.icon("trash", "#ffffff", 13))
        self.btn_trash_delete.setIconSize(QSize(13, 13))
        self.btn_trash_delete.setFixedHeight(30)
        self.btn_trash_delete.clicked.connect(self._action_delete)
        self.btn_trash_delete.hide()
        trash_b_layout.addWidget(self.btn_trash_delete)

        self.btn_trash_empty = QPushButton(_("Empty Trash"), self.trash_banner)
        self.btn_trash_empty.setObjectName("trashEmptyBtn")
        self.btn_trash_empty.setCursor(Qt.PointingHandCursor)
        self.btn_trash_empty.setIcon(SvgIconHelper.icon("trash", "#ef4444", 13))
        self.btn_trash_empty.setIconSize(QSize(13, 13))
        self.btn_trash_empty.setFixedHeight(30)
        self.btn_trash_empty.clicked.connect(self._action_empty_trash)
        trash_b_layout.addWidget(self.btn_trash_empty)

        self.trash_banner.hide()
        view_layout.addWidget(self.trash_banner)

        # Main stack: 0 = files views, 1 = empty, 2 = admin required
        self.main_stack = QStackedWidget(view_container)
        self.main_stack.setObjectName("filesMainStack")

        # Page 0: Files views stack (grid / list)
        self.stack = QStackedWidget(view_container)
        self.stack.setObjectName("filesViewStack")
        self.grid_view = FilesGridView(theme=self.theme, parent=self.stack)
        self.list_view = FilesListView(theme=self.theme, parent=self.stack)
        self.stack.addWidget(self.grid_view)  # Index 0: Grid
        self.stack.addWidget(self.list_view)  # Index 1: List

        stack_page = QWidget(view_container)
        stack_page.setObjectName("stackPage")
        stack_page.setStyleSheet("QWidget#stackPage { background: transparent; }")
        stack_layout = QVBoxLayout(stack_page)
        stack_layout.setContentsMargins(0, 0, 0, 0)
        stack_layout.setSpacing(0)
        stack_layout.addWidget(self.stack, 1)

        # Page 1: Empty folder - centered
        self.empty_widget = QWidget(view_container)
        self.empty_widget.setObjectName("emptyStateWidget")
        self.empty_widget.setStyleSheet("QWidget#emptyStateWidget { background: transparent; }")
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setContentsMargins(24, 24, 24, 24)
        empty_layout.setSpacing(12)
        empty_layout.addStretch(1)
        self.empty_icon = QLabel(self.empty_widget)
        self.empty_icon.setAlignment(Qt.AlignCenter)
        self.empty_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        empty_layout.addWidget(self.empty_icon)
        self.empty_title = QLabel(_("This folder is empty"), self.empty_widget)
        self.empty_title.setAlignment(Qt.AlignCenter)
        self.empty_title.setWordWrap(True)
        empty_layout.addWidget(self.empty_title)
        self.empty_subtitle = QLabel(_("No files or folders in this location"), self.empty_widget)
        self.empty_subtitle.setAlignment(Qt.AlignCenter)
        self.empty_subtitle.setWordWrap(True)
        empty_layout.addWidget(self.empty_subtitle)
        empty_layout.addStretch(1)

        # Page 2: Admin required - centered with action
        self.admin_widget = QWidget(view_container)
        self.admin_widget.setObjectName("adminStateWidget")
        self.admin_widget.setStyleSheet("QWidget#adminStateWidget { background: transparent; }")
        admin_layout = QVBoxLayout(self.admin_widget)
        admin_layout.setContentsMargins(24, 24, 24, 24)
        admin_layout.setSpacing(14)
        admin_layout.addStretch(1)
        self.admin_icon = QLabel(self.admin_widget)
        self.admin_icon.setAlignment(Qt.AlignCenter)
        admin_layout.addWidget(self.admin_icon)
        self.admin_title = QLabel(_("Administrator permissions required for this folder"), self.admin_widget)
        self.admin_title.setAlignment(Qt.AlignCenter)
        self.admin_title.setWordWrap(True)
        admin_layout.addWidget(self.admin_title)
        self.admin_subtitle = QLabel(_("Administrator privileges required to access this folder"), self.admin_widget)
        self.admin_subtitle.setAlignment(Qt.AlignCenter)
        self.admin_subtitle.setWordWrap(True)
        admin_layout.addWidget(self.admin_subtitle)
        self.admin_btn = QPushButton(_("Open as Administrator"), self.admin_widget)
        self.admin_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.admin_btn.setIcon(SvgIconHelper.icon("shield", "#ffffff", 14))
        self.admin_btn.setIconSize(QSize(14, 14))
        self.admin_btn.setFixedHeight(34)
        self.admin_btn.setMinimumWidth(180)
        self.admin_btn.clicked.connect(self._open_current_as_admin)
        admin_btn_wrap = QHBoxLayout()
        admin_btn_wrap.addStretch(1)
        admin_btn_wrap.addWidget(self.admin_btn)
        admin_btn_wrap.addStretch(1)
        admin_layout.addLayout(admin_btn_wrap)
        admin_layout.addStretch(1)

        self.main_stack.addWidget(stack_page)  # 0
        self.main_stack.addWidget(self.empty_widget)  # 1
        self.main_stack.addWidget(self.admin_widget)  # 2
        self.main_stack.setCurrentIndex(0)

        view_layout.addWidget(self.main_stack, 1)

        body_layout.addWidget(view_container, 1)
        self.root_layout.addWidget(body, 1)

        # 3. Status Bar Footer (Permanently pinned to the bottom of the window)
        self.footer = QFrame(self)
        self.footer.setObjectName("filesFooter")
        self.footer.setFixedHeight(28)
        self.footer.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        footer_layout = QHBoxLayout(self.footer)
        footer_layout.setContentsMargins(14, 0, 14, 0)
        
        self.status_lbl = QLabel(_("0 items"), self.footer)
        self.status_lbl.setObjectName("filesStatusText")
        footer_layout.addWidget(self.status_lbl)
        footer_layout.addStretch(1)

        self.root_layout.addWidget(self.footer)

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("clipboard_changed", lambda data=None: self._update_cut_state(notify_bus=False))
        except Exception:
            pass

    def attach_to_titlebar(self, titlebar):
        """Attaches this file manager's tab bar to the host window container's titlebar."""
        if hasattr(self, "tab_bar") and self.tab_bar:
            self.root_layout.removeWidget(self.tab_bar)
            if hasattr(titlebar, "setup_tabbed_header"):
                titlebar.setup_tabbed_header(self.tab_bar)
            elif hasattr(titlebar, "header_actions_layout"):
                titlebar.header_actions_layout.addWidget(self.tab_bar, 1)

    def create_tab(self, initial_path: Optional[Path] = None, switch_to: bool = True) -> str:
        """Creates a new file browsing tab. Defaults to Home directory (~)."""
        tab_id = f"tab_{self._tab_counter}"
        self._tab_counter += 1

        p = initial_path if initial_path is not None else Path.home()

        service = FileSystemService(initial_path=p, parent=self)
        self._tabs[tab_id] = service

        folder_name = _("Home") if p.resolve() == Path.home().resolve() else (p.name or str(p))
        self.tab_bar.add_tab(tab_id=tab_id, title=folder_name, path=p)

        if switch_to:
            self.switch_to_tab(tab_id)
        return tab_id

    def close_tab(self, tab_id: Optional[str] = None):
        """Closes the specified tab or the active tab."""
        target_id = tab_id or self._active_tab_id
        if not target_id or target_id not in self._tabs:
            return

        all_ids = [t.tab_id for t in self.tab_bar.get_tabs()]
        if len(all_ids) > 1:
            curr_idx = all_ids.index(target_id)
            svc = self._tabs.pop(target_id, None)
            if svc:
                svc.deleteLater()
            self.tab_bar.remove_tab(target_id)

            if target_id == self._active_tab_id:
                remaining_ids = [t.tab_id for t in self.tab_bar.get_tabs()]
                new_idx = min(curr_idx, len(remaining_ids) - 1)
                self.switch_to_tab(remaining_ids[new_idx])
        else:
            if self.service:
                self.service.set_path(Path.home())

    def duplicate_tab(self, tab_id: Optional[str] = None):
        """Duplicates the current or specified tab."""
        target_id = tab_id or self._active_tab_id
        if target_id and target_id in self._tabs:
            p = self._tabs[target_id].current_path
            self.create_tab(initial_path=p, switch_to=True)

    def close_other_tabs(self, tab_id: str):
        """Closes all tabs except the specified one."""
        for t_id in list(self._tabs.keys()):
            if t_id != tab_id:
                self.close_tab(t_id)

    def switch_to_tab(self, tab_id: str):
        """Switches to the specified tab and updates view bindings."""
        if tab_id not in self._tabs:
            return

        if self.service:
            try:
                self.service.directory_changed.disconnect(self._on_dir_changed)
                self.service.files_updated.disconnect(self._on_files_updated)
                self.service.history_changed.disconnect(self.toolbar.update_history_state)
                self.service.permission_denied.disconnect(self._on_permission_denied)
            except Exception:
                pass

        self._active_tab_id = tab_id
        self.service = self._tabs[tab_id]

        self.service.directory_changed.connect(self._on_dir_changed)
        self.service.files_updated.connect(self._on_files_updated)
        self.service.history_changed.connect(self.toolbar.update_history_state)
        self.service.permission_denied.connect(self._on_permission_denied)

        self.tab_bar.select_tab(tab_id, emit_signal=False)
        self.toolbar.set_path(self.service.current_path)
        self.toolbar.set_show_hidden(self.service.show_hidden)
        self.toolbar.update_history_state(self.service.can_go_back(), self.service.can_go_forward())
        self.sidebar.set_current_path(self.service.current_path)
        self.service.refresh()

    def next_tab(self):
        """Switches to the next tab."""
        tabs = self.tab_bar.get_tabs()
        if len(tabs) > 1 and self._active_tab_id:
            ids = [t.tab_id for t in tabs]
            if self._active_tab_id in ids:
                idx = (ids.index(self._active_tab_id) + 1) % len(ids)
                self.switch_to_tab(ids[idx])

    def prev_tab(self):
        """Switches to the previous tab."""
        tabs = self.tab_bar.get_tabs()
        if len(tabs) > 1 and self._active_tab_id:
            ids = [t.tab_id for t in tabs]
            if self._active_tab_id in ids:
                idx = (ids.index(self._active_tab_id) - 1) % len(ids)
                self.switch_to_tab(ids[idx])

    def _toggle_hidden_files(self):
        """Toggles visibility of hidden files for current tab."""
        if self.service:
            new_val = not self.service.show_hidden
            self.service.set_show_hidden(new_val)
            self.toolbar.set_show_hidden(new_val)

    def _connect_signals(self):
        # Tab bar signals
        self.tab_bar.new_tab_requested.connect(lambda: self.create_tab())
        self.tab_bar.tab_selected.connect(self.switch_to_tab)
        self.tab_bar.close_tab_requested.connect(self.close_tab)
        self.tab_bar.duplicate_tab_requested.connect(self.duplicate_tab)
        self.tab_bar.close_other_tabs_requested.connect(self.close_other_tabs)

        # Sidebar signals
        self.sidebar.location_selected.connect(lambda p: self.service.set_path(p) if self.service else None)
        self.sidebar.location_dropped.connect(lambda srcs, dest: self._on_items_moved(srcs, dest))

        # Toolbar signals
        self.toolbar.back_requested.connect(lambda: self.service.go_back() if self.service else None)
        self.toolbar.forward_requested.connect(lambda: self.service.go_forward() if self.service else None)
        self.toolbar.up_requested.connect(lambda: self.service.go_up() if self.service else None)
        self.toolbar.refresh_requested.connect(lambda: self.service.refresh() if self.service else None)
        self.toolbar.search_changed.connect(lambda q: self.service.set_search_query(q) if self.service else None)
        self.toolbar.show_hidden_toggled.connect(lambda h: self.service.set_show_hidden(h) if self.service else None)
        self.toolbar.sort_changed.connect(lambda f, o: self.service.set_sorting(f, o) if self.service else None)
        self.toolbar.view_mode_changed.connect(self._set_view_mode)
        self.toolbar.icon_size_changed.connect(self._set_icon_size)
        self.toolbar.breadcrumb.path_selected.connect(lambda p: self.service.set_path(p) if self.service else None)
        self.toolbar.new_folder_requested.connect(self._action_new_folder)
        self.toolbar.new_file_requested.connect(self._action_new_file)
        self.toolbar.open_terminal_requested.connect(self._action_open_terminal)

        # Views signals
        self.grid_view.item_opened.connect(self._on_item_opened)
        self.list_view.item_opened.connect(self._on_item_opened)
        self.grid_view.selection_changed.connect(self._on_selection_changed)
        self.list_view.selection_changed.connect(self._on_selection_changed)
        self.grid_view.context_menu_requested.connect(self.show_context_menu)
        self.list_view.context_menu_requested.connect(self.show_context_menu)
        self.grid_view.items_moved.connect(self._on_items_moved)
        self.list_view.items_moved.connect(self._on_items_moved)
        self.grid_view.request_refresh.connect(lambda: self.service.refresh() if self.service else None)
        self.list_view.request_refresh.connect(lambda: self.service.refresh() if self.service else None)
        self.list_view.sort_requested.connect(lambda f, o: self.service.set_sorting(f, o) if self.service else None)
        self.grid_view.delete_requested.connect(self._action_delete)
        self.list_view.delete_requested.connect(self._action_delete)

    def _setup_shortcuts(self):
        # Tabs Shortcuts
        QShortcut(QKeySequence("Ctrl+T"), self, lambda: self.create_tab())
        QShortcut(QKeySequence("Ctrl+W"), self, lambda: self.close_tab(self._active_tab_id))
        QShortcut(QKeySequence("Ctrl+Page_Down"), self, self.next_tab)
        QShortcut(QKeySequence("Ctrl+Page_Up"), self, self.prev_tab)

        # Navigation Shortcuts
        QShortcut(QKeySequence("Alt+Left"), self, lambda: self.service.go_back() if self.service else None)
        QShortcut(QKeySequence("Alt+Right"), self, lambda: self.service.go_forward() if self.service else None)
        QShortcut(QKeySequence("Alt+Up"), self, lambda: self.service.go_up() if self.service else None)
        self.shortcut_f5 = QShortcut(QKeySequence(Qt.Key.Key_F5), self)
        self.shortcut_f5.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_f5.activated.connect(self._action_refresh)
        QShortcut(QKeySequence("Ctrl+H"), self, self._toggle_hidden_files)
        QShortcut(QKeySequence("Ctrl+L"), self, self.toolbar.breadcrumb.start_editing)
        QShortcut(QKeySequence("Ctrl+F"), self, self.toolbar.search_input.setFocus)
        QShortcut(QKeySequence("Ctrl+Shift+N"), self, self._action_new_folder)
        QShortcut(QKeySequence("Ctrl+A"), self, self._action_select_all)
        QShortcut(QKeySequence("Ctrl+C"), self, self._action_copy)
        QShortcut(QKeySequence("Ctrl+X"), self, self._action_cut)
        QShortcut(QKeySequence("Ctrl+V"), self, self._action_paste)
        QShortcut(QKeySequence("F2"), self, self._action_rename)
        self.del_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        self.del_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.del_shortcut.activated.connect(self._action_delete)
        QShortcut(QKeySequence("Alt+Return"), self, self._action_properties)

    def _set_view_mode(self, mode: ViewMode):
        if mode == ViewMode.GRID:
            self.stack.setCurrentIndex(0)
        else:
            self.stack.setCurrentIndex(1)

    def _set_icon_size(self, size: IconSize):
        self._current_icon_size = size
        self.grid_view.set_icon_size(size)
        self.list_view.set_icon_size(size)
        try:
            from src.vitre_shell.core.config import config
            config.set("files.icon_size", size.value)
        except Exception:
            pass

    def _on_dir_changed(self, path: Path):
        folder_name = path.name or str(path)
        if self._active_tab_id:
            self.tab_bar.update_tab(self._active_tab_id, title=folder_name, path=path)
        self.toolbar.set_path(path)
        self.sidebar.set_current_path(path)
        self._update_trash_banner_state()
        self.path_changed.emit(path)
        # Reset view while loading new directory
        try:
            if hasattr(self, "main_stack"):
                self.main_stack.setCurrentIndex(0)
        except Exception:
            pass

    def _on_permission_denied(self, path: Path):
        try:
            if not is_running_as_admin():
                self.main_stack.setCurrentWidget(self.admin_widget)
                self.status_lbl.setText(_("Administrator permissions required"))
        except Exception:
            pass

    def _get_status_file_count(self) -> int:
        """Returns the item count reflecting the show_hidden mode.
        If hidden files mode is ON: counts all files.
        If hidden files mode is OFF: counts only visible files.
        """
        if getattr(self, "_current_displayed_files", None) is not None:
            return len(self._current_displayed_files)
        if self.service:
            return self.service.get_file_count()
        return 0

    def _on_files_updated(self, files: List[FileInfo]):
        self._current_displayed_files = files
        cur_p = self.service.current_path if self.service else None
        self.grid_view.set_files(files, current_path=cur_p)
        self.list_view.set_files(files, current_path=cur_p)
        self._update_cut_state()
        if self.service:
            self.list_view.set_sorting(self.service.sort_field, self.service.sort_order)
            if hasattr(self, "toolbar") and hasattr(self.toolbar, "set_sorting"):
                self.toolbar.set_sorting(self.service.sort_field)

        # Handle centered empty / admin states via main_stack
        try:
            # Check permission denied first (not admin)
            if self.service and getattr(self.service, "last_permission_denied", False) and not is_running_as_admin():
                self.main_stack.setCurrentWidget(self.admin_widget)
                # Update admin widget details for current path
                try:
                    cur_name = self.service.current_path.name or str(self.service.current_path)
                    self.admin_title.setText(_("Administrator permissions required for this folder"))
                    self.admin_subtitle.setText(f"'{cur_name}' " + _("Access denied for"))
                except Exception:
                    pass
                self.status_lbl.setText(_("Administrator permissions required"))
                return
            if not files:
                # Truly empty folder (or empty after filtering hidden files)
                self.main_stack.setCurrentWidget(self.empty_widget)
                self.status_lbl.setText(_("0 items"))
                return
            # Normal files
            # Ensure the stack page is visible and inner stack shows correct view mode
            if hasattr(self, "main_stack"):
                # Find the stack_page (index 0)
                self.main_stack.setCurrentIndex(0)
        except Exception:
            pass
        self._update_status_bar()
        self._update_trash_banner_state()

    def _update_status_bar(self, selected_items: Optional[List[FileInfo]] = None):
        if selected_items is None:
            selected_items = self._get_current_selection()
        if not selected_items:
            count = self._get_status_file_count()
            if count == 0:
                self.status_lbl.setText(_("0 items"))
            elif count == 1:
                self.status_lbl.setText(_("1 item"))
            else:
                self.status_lbl.setText(_("{n} items", n=count))
        elif len(selected_items) == 1:
            item = selected_items[0]
            self.status_lbl.setText(f"{_('1 item selected')} ({item.size_str})")
        else:
            total_b = sum(i.size_bytes for i in selected_items)
            fmt_size = FileInfo._format_size(None, total_b)
            self.status_lbl.setText(f"{_('{n} items selected', n=len(selected_items))} ({fmt_size})")

    def _on_item_opened(self, file_info: FileInfo):
        if file_info.is_dir:
            self.service.set_path(file_info.path)
        else:
            FileOperations.open_item(file_info.path, parent=self.window() or self)

    def _is_in_trash(self, path: Optional[Path] = None) -> bool:
        """Checks if current browsing location is inside user Trash."""
        try:
            p = path or (self.service.current_path if self.service else None)
            if not p:
                return False
            p_resolved = Path(p).resolve()
            trash_files = Path(os.path.expanduser("~/.local/share/Trash/files")).resolve()
            trash_root = Path(os.path.expanduser("~/.local/share/Trash")).resolve()
            return (p_resolved == trash_files or p_resolved == trash_root or trash_files in p_resolved.parents)
        except Exception:
            return False

    def _update_trash_banner_state(self):
        """Updates visibility and action buttons of the trash banner."""
        if not hasattr(self, "trash_banner") or not self.trash_banner:
            return
        if not self._is_in_trash():
            self.trash_banner.hide()
            return

        self.trash_banner.show()
        sel = self._get_current_selection()
        total_count = self._get_status_file_count()

        if sel:
            count = len(sel)
            if count == 1:
                self.trash_info_lbl.setText(_("1 item selected in Trash"))
                self.btn_trash_restore.setText(_("Restore"))
                self.btn_trash_delete.setText(_("Permanently Delete"))
            else:
                self.trash_info_lbl.setText(_("{n} items selected in Trash").format(n=count))
                self.btn_trash_restore.setText(_("Restore Selected"))
                self.btn_trash_delete.setText(_("Permanently Delete"))
            self.btn_trash_restore.show()
            self.btn_trash_restore.setEnabled(True)
            self.btn_trash_delete.show()
            self.btn_trash_delete.setEnabled(True)
        else:
            self.trash_info_lbl.setText(_("Items in Trash are permanently deleted when emptied"))
            self.btn_trash_restore.hide()
            self.btn_trash_delete.hide()

        self.btn_trash_empty.setText(_("Empty Trash"))
        self.btn_trash_empty.setEnabled(total_count > 0)

    def _action_restore(self):
        """Restores selected items in Trash back to original filesystem locations."""
        sel = self._get_current_selection()
        if not sel:
            return
        items = [s.path for s in sel]
        restored = FileOperations.restore_items(items)
        if restored > 0 and self.service:
            self.service.refresh()

    def _action_empty_trash(self):
        """Permanently deletes all items in Trash with confirmation lightbox."""
        trash_dir = Path(os.path.expanduser("~/.local/share/Trash/files")).resolve()
        if not trash_dir.exists():
            return
        try:
            all_items = [p for p in trash_dir.iterdir()]
        except Exception:
            all_items = []
        if not all_items:
            return

        from src.vitre_files.dialogs import DeleteConfirmDialog
        dlg = DeleteConfirmDialog(all_items, theme=self.theme, parent=self.window() or self, permanent=True)
        if dlg.exec() == QDialog.Accepted:
            ok = FileOperations.trash_or_delete_items(all_items, permanent=True, is_async=True)
            info_dir = Path(os.path.expanduser("~/.local/share/Trash/info")).resolve()
            if info_dir.exists():
                try:
                    for inf in info_dir.iterdir():
                        try:
                            inf.unlink()
                        except Exception:
                            pass
                except Exception:
                    pass
            if self.service:
                self.service.refresh()

    def _on_selection_changed(self, selected_items: List[FileInfo]):
        self._update_status_bar(selected_items)
        self._update_trash_banner_state()

    def _get_current_selection(self) -> List[FileInfo]:
        if self.stack.currentIndex() == 0:
            return self.grid_view._selected_items
        else:
            rows = set(item.row() for item in self.list_view.selectedItems())
            selected = []
            for r in rows:
                item = self.list_view.item(r, 0)
                if item:
                    fi = item.data(Qt.UserRole)
                    if fi:
                        selected.append(fi)
            return selected

    def _action_select_all(self):
        if self.stack.currentIndex() == 0:
            self.grid_view.select_all()
        else:
            self.list_view.selectAll()

    def _update_cut_state(self, notify_bus: bool = True):
        """Synchronizes visual cut state (darkening + dimming) across Grid and List views."""
        cut_paths = clipboard.items if (clipboard.is_cut and clipboard.has_items()) else []
        if hasattr(self, "grid_view") and hasattr(self.grid_view, "update_cut_items"):
            self.grid_view.update_cut_items(cut_paths)
        if hasattr(self, "list_view") and hasattr(self.list_view, "update_cut_items"):
            self.list_view.update_cut_items(cut_paths)
        if notify_bus:
            try:
                from src.vitre_shell.core.event_bus import bus
                bus.emit("clipboard_changed", {"is_cut": clipboard.is_cut, "items": cut_paths})
            except Exception:
                pass

    def _action_copy(self):
        sel = self._get_current_selection()
        if sel:
            clipboard.set_copy([s.path for s in sel])
            self._update_cut_state()

    def _action_cut(self):
        sel = self._get_current_selection()
        if sel:
            clipboard.set_cut([s.path for s in sel])
            self._update_cut_state()

    def _action_paste(self):
        ok = FileOperations.paste_from_clipboard(self.service.current_path, is_async=True)
        self._update_cut_state()
        if ok:
            self.service.refresh()

    def _action_refresh(self):
        if self.service:
            self.service.refresh()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F5:
            self._action_refresh()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape:
            if clipboard.is_cut:
                clipboard.clear()
                self._update_cut_state()
                event.accept()
                return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key_Delete, Qt.Key.Key_Back, Qt.Key_Back):
            fw = QApplication.focusWidget()
            if fw is not None and isinstance(fw, QLineEdit) and fw.hasFocus() and not fw.isReadOnly():
                if getattr(fw, "objectName", lambda: "")() in ("cardNameEdit", "desktopShortcutEdit"):
                    super().keyPressEvent(event)
                    return
                # Toolbar search or breadcrumb typing
                if fw.parent() and fw.parent().__class__.__name__ in ("ToolbarWidget", "BreadcrumbBar"):
                    super().keyPressEvent(event)
                    return
            sel = self._get_current_selection()
            if sel:
                self._action_delete()
                event.accept()
                return
        super().keyPressEvent(event)

    def _extract_drag_paths(self, mime: QMimeData) -> List[Path]:
        paths = []
        if mime.hasFormat("application/x-vitre-files"):
            try:
                raw = mime.data("application/x-vitre-files").data().decode("utf-8")
                paths = [Path(p) for p in json.loads(raw)]
            except Exception:
                pass
        elif mime.hasUrls():
            paths = [Path(u.toLocalFile()) for u in mime.urls() if u.toLocalFile()]
        elif mime.hasText():
            try:
                paths = [Path(p) for p in json.loads(mime.text())]
            except Exception:
                lines = [line.strip() for line in mime.text().splitlines() if line.strip()]
                paths = [Path(line) for line in lines]
        return [p for p in paths if p.exists()]

    def dragEnterEvent(self, event):
        sources = self._extract_drag_paths(event.mimeData())
        if sources:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        sources = self._extract_drag_paths(event.mimeData())
        if sources:
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        sources = self._extract_drag_paths(event.mimeData())
        if sources:
            # Safety net: absorb any drop inside the window so it never leaks to desktop
            if self.service and self.service.current_path:
                dest_res = self.service.current_path.resolve()
                all_internal = all(s.resolve().parent == dest_res for s in sources)
                if not all_internal:
                    valid_sources = [
                        s for s in sources
                        if s.resolve() != dest_res
                        and not dest_res.is_relative_to(s.resolve())
                        and s.resolve().parent != dest_res
                    ]
                    if valid_sources:
                        FileOperations.move_items(valid_sources, self.service.current_path, is_async=True)
                        self.service.refresh()
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def _action_delete(self):
        # Don't delete while inline rename is active (DEL should edit text, not delete file)
        try:
            if any(getattr(c, "_is_renaming", False) for c in getattr(self.grid_view, "_cards", [])):
                return
            if getattr(self.list_view, "_is_editing", False):
                return
            fw = QApplication.focusWidget()
            if fw is not None and isinstance(fw, QLineEdit) and fw.hasFocus() and not fw.isReadOnly():
                if getattr(fw, "objectName", lambda: "")() in ("cardNameEdit", "desktopShortcutEdit"):
                    return
                if fw.parent() and fw.parent().__class__.__name__ in ("FileGridCard", "FilesListView", "InlineRenameEdit"):
                    return
        except Exception:
            pass
        sel = self._get_current_selection()
        if sel:
            # Check for protected core folders (Desktop, Documents, etc.)
            protected_items = [s for s in sel if FileOperations.is_protected_folder(s.path)]
            if len(protected_items) == len(sel):
                self.status_lbl.setText(_("Core system folders (Desktop, Documents, etc.) cannot be deleted."))
                try:
                    from src.vitre_files.dialogs import ProtectedFolderDialog
                    dlg = ProtectedFolderDialog(protected_items, theme=self.theme, parent=self.window() or self)
                    dlg.exec()
                except Exception:
                    pass
                return

            if protected_items:
                names = ", ".join(f"'{s.display_name}'" for s in protected_items)
                self.status_lbl.setText(_("{names} could not be deleted because they are protected folders.", names=names))
                sel = [s for s in sel if not FileOperations.is_protected_folder(s.path)]
                if not sel:
                    return

            is_in_trash = self._is_in_trash()
            try:
                from src.vitre_files.dialogs import DeleteConfirmDialog
                is_desktop = False
                try:
                    cur = self.service.current_path.resolve() if self.service else None
                    desk = (Path.home() / "Desktop").resolve()
                    desk_tr = (Path.home() / "MasaÃ¼stÃ¼").resolve()
                    if cur and cur in (desk, desk_tr):
                        is_desktop = True
                except Exception:
                    is_desktop = False
                dlg = DeleteConfirmDialog(sel, theme=self.theme, parent=self.window() or self, is_desktop=is_desktop, permanent=is_in_trash)
                if dlg.exec() != QDialog.Accepted:
                    return
            except Exception as e:
                # Fallback: if dialog fails, use simple confirm
                try:
                    from PySide6.QtWidgets import QMessageBox
                    prompt_title = _("Permanently Delete") if is_in_trash else _("Delete")
                    prompt_msg = _("Are you sure you want to permanently delete this item? This action cannot be undone.") if is_in_trash else _("Do you want to delete the selected items?")
                    if QMessageBox.question(self, prompt_title, prompt_msg, QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                        return
                except Exception:
                    pass
            ok = FileOperations.trash_or_delete_items([s.path for s in sel], permanent=is_in_trash, is_async=True)
            if is_in_trash:
                # Clean up corresponding .trashinfo files
                trash_info_dir = Path(os.path.expanduser("~/.local/share/Trash/info")).resolve()
                for s in sel:
                    try:
                        inf = trash_info_dir / f"{s.path.name}.trashinfo"
                        if inf.exists():
                            inf.unlink()
                    except Exception:
                        pass
            if ok and self.service:
                self.service.refresh()

    def _on_items_moved(self, sources: List[Path], dest: Path):
        count = len(sources)
        dest_name = dest.name or str(dest)
        msg = f"{count} {_('item(s) moved to')} {dest_name}"
        self.status_lbl.setText(msg)
        if self.service:
            self.service.refresh()

    def _action_rename(self):
        """Triggers inline rename directly on the selected file item."""
        if self.stack.currentIndex() == 0:
            self.grid_view.start_rename_selected()
        else:
            self.list_view.start_rename_selected()

    def _action_new_folder(self):
        """Creates a new folder without modal dialog and triggers inline rename."""
        if not self.service:
            return
        target = FileOperations.create_folder(self.service.current_path)
        if target:
            self.service.refresh()
            self._select_and_rename_item(target)

    def _action_new_file(self):
        """Creates a new document without modal dialog and triggers inline rename."""
        if not self.service:
            return
        target = FileOperations.create_file(self.service.current_path)
        if target:
            self.service.refresh()
            self._select_and_rename_item(target)

    def _select_and_rename_item(self, target_path: Path):
        """Selects the newly created item and starts inline editing immediately."""
        from PySide6.QtCore import QTimer
        def _do_rename():
            if self.stack.currentIndex() == 0:
                if self.grid_view.select_file_path(target_path):
                    self.grid_view.start_rename_selected()
            else:
                if self.list_view.select_file_path(target_path):
                    self.list_view.start_rename_selected()
        QTimer.singleShot(60, _do_rename)

    def _request_admin_auth(self, action_text: str = "") -> bool:
        """Shows the frosted AdminAuthDialog. Returns True if PAM verification succeeded."""
        if is_running_as_admin():
            return True
        try:
            from src.vitre_files.dialogs import AdminAuthDialog
            dlg = AdminAuthDialog(theme=self.theme, parent=self.window() or self, action_text=action_text)
            return dlg.exec() == QDialog.Accepted and dlg.is_authenticated()
        except Exception:
            return True  # fallback: allow without prompt if dialog fails

    def _action_open_terminal(self, as_admin: bool = False):
        sel = self._get_current_selection()
        target_path = sel[0].path if (sel and sel[0].is_dir) else self.service.current_path
        # If already running as admin, normal launch is already elevated
        if is_running_as_admin():
            as_admin = False
        if as_admin:
            if not self._request_admin_auth(_("Administrator privileges required for terminal")):
                return
        FileOperations.open_in_terminal(target_path, as_admin=as_admin)

    def _open_current_as_admin(self):
        """Relaunch file manager at current path with elevated privileges (with auth dialog)."""
        if not self._request_admin_auth(_("Enter administrator password to access this folder")):
            return
        try:
            cur = self.service.current_path if self.service else Path.home()
            p_str = str(cur.resolve())
            from src.vitre_shell.services.apps_manager import apps_manager

            if sys.platform == "win32":
                safe = p_str.replace('"', '\\"')
                cmd = f'vitre-files "{safe}"'
            else:
                import shlex

                cmd = f"vitre-files {shlex.quote(p_str)}"
            apps_manager.launch(cmd, as_admin=True)
        except Exception:
            pass

    def _action_properties(self):
        sel = self._get_current_selection()
        if len(sel) > 1:
            target = sel
        elif sel:
            target = sel[0]
        else:
            target = FileInfo(self.service.current_path)
        dlg = FilePropertiesDialog(target, theme=self.theme, parent=self)
        dlg.exec()

    def _action_open_with(self, file_info: Optional[FileInfo] = None):
        if not file_info:
            sel = self._get_current_selection()
            if sel:
                file_info = sel[0]
        if not file_info or not file_info.path:
            return
        FileOperations.open_with(file_info.path, parent=self.window() or self)

    # ------------------------------------------------------------------
    # Vitre Archive Manager integration (context menu quick actions)
    # ------------------------------------------------------------------
    def _archive_selection(self):
        sel = self._get_current_selection()
        return [s.path for s in sel if s and s.path] if sel else []

    def _action_open_archive(self):
        paths = self._archive_selection()
        if not paths:
            return
        try:
            from src.vitre_archive.integration import open_archive
            open_archive(paths[0])
        except Exception:
            pass

    def _action_extract_here(self, password: Optional[str] = None):
        paths = self._archive_selection()
        if not paths:
            return
        try:
            from src.vitre_archive.integration import quick_extract_here, is_archive_password_protected
            from src.vitre_archive.dialogs import QVitreArchiveMessageBox, ArchiveProgressDialog, QVitrePasswordDialog
            from src.vitre_archive.engine import is_password_error

            if password is None and is_archive_password_protected(paths[0]):
                pwd, ok = QVitrePasswordDialog.getPassword(self.window() or self, _("Password Required"),
                                                           _("Archive password:"))
                if not ok or not pwd:
                    return
                password = pwd

            def task(prog):
                return quick_extract_here(paths[0], password=password, progress=prog)

            def on_done(dest):
                if self.service:
                    self.service.refresh()
                if dest is not None:
                    QVitreArchiveMessageBox.information(
                        self.window() or self, _("Archive Manager"),
                        _("Extracted to: {p}").format(p=dest)
                    )

            def on_fail(err_msg: str):
                if is_password_error(err_msg):
                    pwd, ok = QVitrePasswordDialog.getPassword(self.window() or self, _("Password Required"),
                                                               _("Archive password:"))
                    if ok and pwd:
                        self._action_extract_here(password=pwd)
                        return
                QVitreArchiveMessageBox.warning(self.window() or self, _("Archive Manager"), err_msg)

            ArchiveProgressDialog.run_task(
                parent=self.window() or self,
                title=_("Extracting..."),
                action_text=_("Extracting archive..."),
                icon_name="archive",
                task_fn=task,
                on_done=on_done,
                on_fail=on_fail,
            )
        except Exception as e:
            from src.vitre_archive.dialogs import QVitreArchiveMessageBox
            QVitreArchiveMessageBox.warning(self.window() or self, _("Archive Manager"), f"{e}")

    def _action_extract_to_folder(self, password: Optional[str] = None):
        paths = self._archive_selection()
        if not paths:
            return
        try:
            from src.vitre_archive.integration import quick_extract_to_folder, is_archive_password_protected
            from src.vitre_archive.dialogs import QVitreArchiveMessageBox, ArchiveProgressDialog, QVitrePasswordDialog
            from src.vitre_archive.engine import is_password_error

            if password is None and is_archive_password_protected(paths[0]):
                pwd, ok = QVitrePasswordDialog.getPassword(self.window() or self, _("Password Required"),
                                                           _("Archive password:"))
                if not ok or not pwd:
                    return
                password = pwd

            def task(prog):
                return quick_extract_to_folder(paths[0], password=password, progress=prog)

            def on_done(dest):
                if self.service:
                    self.service.refresh()
                if dest is not None:
                    QVitreArchiveMessageBox.information(
                        self.window() or self, _("Archive Manager"),
                        _("Extracted to: {p}").format(p=dest)
                    )

            def on_fail(err_msg: str):
                if is_password_error(err_msg):
                    pwd, ok = QVitrePasswordDialog.getPassword(self.window() or self, _("Password Required"),
                                                               _("Archive password:"))
                    if ok and pwd:
                        self._action_extract_to_folder(password=pwd)
                        return
                QVitreArchiveMessageBox.warning(self.window() or self, _("Archive Manager"), err_msg)

            ArchiveProgressDialog.run_task(
                parent=self.window() or self,
                title=_("Extracting..."),
                action_text=_("Extracting archive..."),
                icon_name="archive",
                task_fn=task,
                on_done=on_done,
                on_fail=on_fail,
            )
        except Exception as e:
            from src.vitre_archive.dialogs import QVitreArchiveMessageBox
            QVitreArchiveMessageBox.warning(self.window() or self, _("Archive Manager"), f"{e}")

    def _action_compress(self, fmt: str):
        from src.vitre_archive.integration import is_archive_file, quick_compress
        from src.vitre_archive.dialogs import QVitreArchiveMessageBox, ArchiveProgressDialog
        paths = [p for p in self._archive_selection() if not is_archive_file(p)]
        if not paths:
            return
        try:
            def task(prog):
                return quick_compress(paths, fmt=fmt, progress=prog)

            def on_done(dest):
                if self.service:
                    self.service.refresh()
                if dest is not None:
                    QVitreArchiveMessageBox.information(
                        self.window() or self, _("Archive Manager"),
                        _("Archive created: {p}").format(p=dest)
                    )

            ArchiveProgressDialog.run_task(
                parent=self.window() or self,
                title=_("Creating archive..."),
                action_text=_("Compressing files..."),
                icon_name="package",
                task_fn=task,
                on_done=on_done,
            )
        except Exception as e:
            from src.vitre_archive.dialogs import QVitreArchiveMessageBox
            QVitreArchiveMessageBox.warning(self.window() or self, _("Archive Manager"), f"{e}")

    def _action_compress_zip(self):
        self._action_compress("zip")

    def _action_compress_targz(self):
        self._action_compress("tar.gz")

    def _action_compress_rar(self):
        self._action_compress("rar")

    def _action_compress_custom(self):
        try:
            from src.vitre_archive.integration import is_archive_file, launch_manager
            paths = [Path(p) for p in self._archive_selection() if not is_archive_file(p)]
            if not paths:
                launch_manager()
                return
            from src.vitre_archive.dialogs import NewArchiveDialog, QVitreArchiveMessageBox, ArchiveProgressDialog
            from src.vitre_archive.engine import create_archive
            from PySide6.QtWidgets import QDialog
            dlg = NewArchiveDialog(paths, self.window() or self)
            if dlg.exec() != QDialog.Accepted:
                return
            name, fmt, level, pwd = dlg.values()
            if not name:
                return
            parent_dir = paths[0].parent
            dest = parent_dir / name

            def task(prog):
                return create_archive(dest, paths, fmt=fmt, password=pwd, level=level, progress=prog)

            def on_done(res):
                if self.service:
                    self.service.refresh()
                QVitreArchiveMessageBox.information(
                    self.window() or self, _("Archive Manager"),
                    _("Archive created: {p}").format(p=dest)
                )

            ArchiveProgressDialog.run_task(
                parent=self.window() or self,
                title=_("Creating archive..."),
                action_text=_("Compressing files..."),
                icon_name="package",
                task_fn=task,
                on_done=on_done,
            )
        except Exception as e:
            from src.vitre_archive.dialogs import QVitreArchiveMessageBox
            QVitreArchiveMessageBox.warning(self.window() or self, _("Archive Manager"), f"{e}")

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.show_context_menu(gp)
        event.accept()

    def create_context_menu(self) -> QVitreMenu:
        """Builds and returns the configured QVitreMenu for the current selection."""
        menu = QVitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        is_in_trash = self._is_in_trash()
        sel = self._get_current_selection()

        if is_in_trash:
            if sel:
                # Trash Item context menu: Restore, Cut, Permanently Delete, Properties
                menu.add_action(_("Restore"), self._action_restore, icon_name="refresh")
                menu.add_action(_("Cut (Ctrl+X)"), self._action_cut, icon_name="split_horizontal")
                menu.addSeparator()
                menu.add_action(_("Permanently Delete"), self._action_delete, icon_name="trash")
                menu.addSeparator()
                menu.add_action(_("Properties"), self._action_properties, icon_name="info")
            else:
                # Trash Background context menu: Empty Trash, Show Hidden Files, Refresh, Folder Properties
                act_empty = menu.add_action(_("Empty Trash"), self._action_empty_trash, icon_name="trash")
                count = self._get_status_file_count()
                act_empty.setEnabled(count > 0)
                menu.addSeparator()
                act_hidden = menu.add_action(_("Show Hidden Files (Ctrl+H)"), icon_name="dark_mode")
                act_hidden.setCheckable(True)
                act_hidden.setChecked(self.service.show_hidden if self.service else False)
                act_hidden.toggled.connect(self._toggle_hidden_files)
                menu.addSeparator()
                menu.add_action(_("Refresh (F5)"), lambda: self.service.refresh() if self.service else None, icon_name="refresh")
                menu.addSeparator()
                menu.add_action(_("Folder Properties"), self._action_properties, icon_name="info")
            return menu

        if sel:
            # Item context menu
            if len(sel) == 1:
                menu.add_action(_("Open"), lambda: self._on_item_opened(sel[0]), icon_name="play")
                if not sel[0].is_dir:
                    menu.add_action(_("Open With..."), lambda: self._action_open_with(sel[0]), icon_name="grid")
                if sel[0].is_dir:
                    menu.add_action(_("Open in New Tab"), lambda: self.create_tab(initial_path=sel[0].path), icon_name="plus")
                    menu.add_action(_("Open in Terminal"), self._action_open_terminal, icon_name="terminal")
                    menu.add_action(
                        _("Open as Administrator"),
                        lambda: self._action_open_terminal(as_admin=True),
                        icon_name="shield",
                    )
                # Archive Manager: supported archives open / extract directly
                try:
                    from src.vitre_archive.integration import is_archive_file
                    if len(sel) == 1 and not sel[0].is_dir and is_archive_file(sel[0].path):
                        menu.add_action(_("Open with Archive Manager"), self._action_open_archive, icon_name="package")
                        menu.add_action(_("Extract Here"), self._action_extract_here, icon_name="paste")
                        menu.add_action(_("Extract to Folder..."), self._action_extract_to_folder, icon_name="copy")
                except Exception:
                    pass
                menu.addSeparator()

            # Compress submenu (ZIP / TAR.GZ quick actions + full manager)
            try:
                from src.vitre_archive.integration import is_archive_file as _is_arch
                _compress_targets = [s for s in sel if not _is_arch(s.path)]
                if _compress_targets:
                    sub = menu.addMenu(_("Compress"))
                    try:
                        sub.add_action(_("Compress to ZIP"), self._action_compress_zip, icon_name="package")
                        sub.add_action(_("Compress to TAR.GZ"), self._action_compress_targz, icon_name="package")
                        sub.add_action(_("Compress to RAR"), self._action_compress_rar, icon_name="package")
                        sub.addSeparator()
                        sub.add_action(_("Compress..."), self._action_compress_custom, icon_name="plus")
                    except Exception:
                        menu.add_action(_("Compress to ZIP"), self._action_compress_zip, icon_name="package")
                        menu.add_action(_("Compress to TAR.GZ"), self._action_compress_targz, icon_name="package")
                        menu.add_action(_("Compress to RAR"), self._action_compress_rar, icon_name="package")
                        menu.add_action(_("Compress..."), self._action_compress_custom, icon_name="plus")
            except Exception:
                pass

            menu.add_action(_("Copy (Ctrl+C)"), self._action_copy, icon_name="copy")
            menu.add_action(_("Cut (Ctrl+X)"), self._action_cut, icon_name="split_horizontal")
            
            if len(sel) == 1:
                menu.add_action(_("Duplicate"), lambda: FileOperations.duplicate_item(sel[0].path) and self.service.refresh(), icon_name="copy")
                menu.add_action(_("Rename (F2)"), self._action_rename, icon_name="edit")

            menu.addSeparator()
            act_del = menu.add_action(_("Move to Trash (Delete)"), self._action_delete, icon_name="trash")
            menu.addSeparator()
            menu.add_action(_("Properties"), self._action_properties, icon_name="info")
        else:
            # Background context menu
            menu.add_action(_("New Folder (Ctrl+Shift+N)"), self._action_new_folder, icon_name="folder_plus")
            menu.add_action(_("New Document"), self._action_new_file, icon_name="file_plus")
            menu.addSeparator()

            act_paste = menu.add_action(_("Paste (Ctrl+V)"), self._action_paste, icon_name="paste")
            act_paste.setEnabled(clipboard.has_items())

            menu.addSeparator()
            act_hidden = menu.add_action(_("Show Hidden Files (Ctrl+H)"), icon_name="dark_mode")
            act_hidden.setCheckable(True)
            act_hidden.setChecked(self.service.show_hidden if self.service else False)
            act_hidden.toggled.connect(self._toggle_hidden_files)

            menu.addSeparator()
            menu.add_action(_("Open in Terminal"), self._action_open_terminal, icon_name="terminal")
            menu.add_action(
                _("Open as Administrator"),
                lambda: self._action_open_terminal(as_admin=True),
                icon_name="shield",
            )
            menu.add_action(_("Refresh (F5)"), lambda: self.service.refresh() if self.service else None, icon_name="refresh")
            menu.addSeparator()
            menu.add_action(_("Folder Properties"), self._action_properties, icon_name="info")

        return menu

    def show_context_menu(self, global_pos: Optional[QPoint] = None):
        """Displays the context menu at the specified global position."""
        if hasattr(self, "_current_context_menu") and self._current_context_menu:
            try:
                self._current_context_menu.close()
                self._current_context_menu.deleteLater()
            except Exception:
                pass
            self._current_context_menu = None

        menu = self.create_context_menu()
        self._current_context_menu = menu
        pos = global_pos if global_pos is not None else QCursor.pos()
        menu.exec(pos)
        self._current_context_menu = None

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        footer_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.02)"
        footer_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        status_col = "rgba(15, 23, 42, 0.60)" if is_light else "rgba(255, 255, 255, 0.50)"
        text_muted = "#64748b" if is_light else "#94a3b8"
        view_bg = "rgba(255, 255, 255, 0.35)" if is_light else "rgba(10, 16, 26, 0.28)"
        view_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.06)"

        self.setStyleSheet(f"""
            QWidget#filesContentWidget {{
                background: transparent;
            }}
            QWidget#viewContainer {{
                background: {view_bg};
                border-left: 1px solid {view_border};
            }}
            QStackedWidget#filesViewStack {{
                background: transparent;
            }}
            QStackedWidget#filesMainStack {{
                background: transparent;
            }}
        """)

        self.footer.setStyleSheet(f"""
            QFrame#filesFooter {{
                background: {footer_bg};
                border-top: 1px solid {footer_border};
            }}
            QLabel#filesStatusText {{
                color: {status_col};
                font-size: 11.5px;
                font-weight: 500;
                background: transparent;
            }}
        """)

        # Trash banner theme styles
        if hasattr(self, "trash_banner"):
            trash_bg = "rgba(239, 68, 68, 0.08)" if is_light else "rgba(239, 68, 68, 0.12)"
            trash_border = "rgba(239, 68, 68, 0.20)" if is_light else "rgba(239, 68, 68, 0.25)"
            self.trash_icon.setPixmap(SvgIconHelper.pixmap("trash", "#ef4444", 16))
            self.trash_banner.setStyleSheet(f"""
                QFrame#filesTrashBanner {{
                    background: {trash_bg};
                    border-bottom: 1px solid {trash_border};
                }}
                QLabel#trashInfoLbl {{
                    color: {status_col};
                    font-size: 12px;
                    font-weight: 500;
                    background: transparent;
                    border: none;
                }}
                QPushButton#trashRestoreBtn {{
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.16);
                    border-radius: 6px;
                    color: #f8fafc;
                    font-size: 11.5px;
                    font-weight: 600;
                    padding: 4px 12px;
                }}
                QPushButton#trashRestoreBtn:hover {{
                    background: rgba(255, 255, 255, 0.14);
                    border-color: rgba(255, 255, 255, 0.24);
                }}
                QPushButton#trashRestoreBtn:pressed {{
                    background: rgba(255, 255, 255, 0.20);
                }}
                QPushButton#trashDeleteBtn {{
                    background: #dc2626;
                    border: 1px solid #b91c1c;
                    border-radius: 6px;
                    color: #ffffff;
                    font-size: 11.5px;
                    font-weight: 600;
                    padding: 4px 12px;
                }}
                QPushButton#trashDeleteBtn:hover {{
                    background: #b91c1c;
                    border-color: #7f1d1d;
                }}
                QPushButton#trashDeleteBtn:pressed {{
                    background: #991b1b;
                }}
                QPushButton#trashEmptyBtn {{
                    background: rgba(239, 68, 68, 0.12);
                    border: 1px solid rgba(239, 68, 68, 0.28);
                    border-radius: 6px;
                    color: #ef4444;
                    font-size: 11.5px;
                    font-weight: 600;
                    padding: 4px 12px;
                }}
                QPushButton#trashEmptyBtn:hover {{
                    background: rgba(239, 68, 68, 0.22);
                    border-color: rgba(239, 68, 68, 0.45);
                }}
                QPushButton#trashEmptyBtn:pressed {{
                    background: rgba(239, 68, 68, 0.35);
                }}
                QPushButton#trashEmptyBtn:disabled {{
                    opacity: 0.4;
                    color: {text_muted};
                    border-color: transparent;
                    background: transparent;
                }}
            """)

        # Empty state
        try:
            empty_icon_col = "#64748b" if is_light else "#94a3b8"
            self.empty_icon.setPixmap(SvgIconHelper.pixmap("folder", empty_icon_col, 52))
            self.empty_title.setStyleSheet(f"color: {status_col}; font-size: 15px; font-weight: 700; background: transparent; border: none;")
            self.empty_subtitle.setStyleSheet(f"color: {text_muted}; font-size: 12px; background: transparent; border: none;")
        except Exception:
            pass

        # Admin required state
        try:
            self.admin_icon.setPixmap(SvgIconHelper.pixmap("shield", "#ef4444", 48))
            self.admin_title.setStyleSheet("color: #ef4444; font-size: 15px; font-weight: 700; background: transparent; border: none;")
            self.admin_subtitle.setStyleSheet(f"color: {status_col}; font-size: 12px; background: transparent; border: none;")
            self.admin_btn.setStyleSheet("""
                QPushButton {
                    background: #dc2626;
                    border: 1px solid #b91c1c;
                    border-radius: 7px;
                    color: #ffffff;
                    font-weight: 600;
                    font-size: 12.5px;
                    padding: 6px 18px;
                }
                QPushButton:hover {
                    background: #b91c1c;
                    border-color: #7f1d1d;
                }
                QPushButton:pressed {
                    background: #991b1b;
                }
            """)
        except Exception:
            pass

        self.tab_bar.update_theme(self.theme)
        self.toolbar.update_theme(self.theme)
        self.sidebar.update_theme(self.theme)
        self.grid_view.update_theme(self.theme)
        self.list_view.update_theme(self.theme)


def create_files_widget(initial_path: Optional[Path] = None, theme=None) -> FilesContentWidget:
    """Factory function to instantiate embedded Vitre Files widget."""
    return FilesContentWidget(initial_path=initial_path, theme=theme)


class FilesTitleBar(QFrame):
    """
    Drag-enabled TitleBar for standalone Vitre Files window with tab integration.
    """
    def __init__(self, window: 'VitreFilesWindow', parent=None):
        super().__init__(parent)
        self.window = window
        self._is_dragging = False
        self._drag_start_pos: Optional[QPoint] = None
        self._window_start_pos: Optional[QPoint] = None
        self.setFixedHeight(38)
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

    def handle_titlebar_mouse_press(self, event: QMouseEvent):
        self.mousePressEvent(event)

    def handle_titlebar_mouse_move(self, event: QMouseEvent):
        self.mouseMoveEvent(event)

    def handle_titlebar_mouse_release(self, event: QMouseEvent):
        self.mouseReleaseEvent(event)

    def handle_titlebar_double_click(self, event: QMouseEvent):
        self.mouseDoubleClickEvent(event)


class VitreFilesWindow(FrostedGlassMixin, QMainWindow):
    """
    Standalone Application Window for Vitre Files with acrylic glass backdrop and unified header.
    """
    def __init__(self, initial_path: Optional[Path] = None, parent=None):
        super().__init__(parent)
        self._current_path = initial_path or Path.home()
        self._is_admin = is_running_as_admin()
        self._is_maximized = False
        self._normal_geometry = QRect()
        self.setMinimumSize(880, 560)
        self.resize(1020, 640)

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        # Central Widget & Root Layout
        self.central_container = QWidget(self)
        self.central_container.setObjectName("filesCentralContainer")
        self.central_container.setStyleSheet("QWidget#filesCentralContainer { background: transparent; }")
        self.setCentralWidget(self.central_container)
        # Shared QVitre frosted backdrop (paintEvent comes from the mixin).
        self.init_frosted_glass()

        self.root_layout = QVBoxLayout(self.central_container)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # 1. Custom Frameless Titlebar with Tabs
        self.titlebar = FilesTitleBar(self, self.central_container)
        # Title-bar drag is handed to the compositor (see window_move.py):
        # QWidget.move() is a no-op on Wayland.
        install_titlebar_drag(self.titlebar)
        titlebar_layout = QHBoxLayout(self.titlebar)
        titlebar_layout.setContentsMargins(8, 0, 8, 0)
        titlebar_layout.setSpacing(6)

        # App Logo (Vector folder icon)
        self.app_icon_lbl = QLabel(self.titlebar)
        self.app_icon_lbl.setPixmap(SvgIconHelper.pixmap("folder", "#ffffff", 16))
        self.app_icon_lbl.setFixedSize(18, 18)
        self.app_icon_lbl.setScaledContents(True)
        titlebar_layout.addWidget(self.app_icon_lbl)

        # Files Content Widget
        self.content_widget = FilesContentWidget(initial_path=initial_path, parent=self)
        self.content_widget.path_changed.connect(self._on_path_changed)

        # Attach tab_bar directly into titlebar
        self.content_widget.root_layout.removeWidget(self.content_widget.tab_bar)
        self.content_widget.tab_bar.set_window_handler(self.titlebar)
        titlebar_layout.addWidget(self.content_widget.tab_bar, 1)

        # Window Controls (â€”, â–¡, âœ•)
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
        self.min_btn = QPushButton(self.titlebar)
        self.min_btn.setFixedSize(26, 26)
        self.min_btn.setIcon(SvgIconHelper.icon("window_minimize", "#e2e8f0", 12))
        self.min_btn.setIconSize(QSize(12, 12))
        self.min_btn.setToolTip(_("Minimize"))
        self.min_btn.setStyleSheet(btn_style)
        self.min_btn.clicked.connect(self.showMinimized)
        titlebar_layout.addWidget(self.min_btn)

        self.max_btn = QPushButton(self.titlebar)
        self.max_btn.setFixedSize(26, 26)
        self.max_btn.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
        self.max_btn.setIconSize(QSize(12, 12))
        self.max_btn.setToolTip(_("Maximize"))
        self.max_btn.setStyleSheet(btn_style)
        self.max_btn.clicked.connect(self._toggle_maximize)
        titlebar_layout.addWidget(self.max_btn)

        self.close_btn = QPushButton(self.titlebar)
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#e2e8f0", 11))
        self.close_btn.setIconSize(QSize(11, 11))
        self.close_btn.setToolTip(f"{_('Close')} (Alt+F4)")
        self.close_btn.setStyleSheet("""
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
        self.close_btn.clicked.connect(self.close)
        titlebar_layout.addWidget(self.close_btn)

        self.root_layout.addWidget(self.titlebar)
        self.root_layout.addWidget(self.content_widget, 1)

        self.shortcut_f5 = QShortcut(QKeySequence(Qt.Key.Key_F5), self)
        self.shortcut_f5.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_f5.activated.connect(self._action_refresh)

        self._update_window_title(self._current_path)
        self.retranslate_ui()

        try:
            from src.vitre_shell.i18n import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    @property
    def service(self):
        """Returns the active tab's file system service."""
        return self.content_widget.service if hasattr(self, "content_widget") else None

    def _action_refresh(self):
        """Refreshes the active tab's file system view."""
        if hasattr(self, "content_widget") and self.content_widget and self.content_widget.service:
            self.content_widget.service.refresh()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F5:
            self._action_refresh()
            event.accept()
            return
        super().keyPressEvent(event)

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

    def _on_path_changed(self, p: Path):
        self._current_path = p
        self._update_window_title(p)

    def _update_window_title(self, p: Path):
        from src.vitre_files.file_model import get_standard_folder_display_name
        disp_name = get_standard_folder_display_name(p)
        if self._is_admin:
            self.setWindowTitle(f"{disp_name} - {_('Files')}  [{_('Administrator')}]")
        else:
            self.setWindowTitle(f"{disp_name} - {_('Files')}")

    def retranslate_ui(self, *args):
        self._update_window_title(self._current_path)
        is_max = self._is_maximized
        self.min_btn.setToolTip(_("Minimize"))
        self.max_btn.setToolTip(_("Restore") if is_max else _("Maximize"))
        self.close_btn.setToolTip(f"{_('Close')} (Alt+F4)")
        if hasattr(self, "content_widget") and hasattr(self.content_widget, "retranslate_ui"):
            self.content_widget.retranslate_ui(*args)

    def showEvent(self, event):
        super().showEvent(event)
        enable_window_blur(self, "vitre-files")

    def _frosted_is_maximized(self) -> bool:
        # The app tracks maximize itself so it can animate the restore, and so
        # a maximized window can drop its rounded corners.
        return bool(getattr(self, "_is_maximized", False))

    def _frosted_palette(self):
        # Files keeps its own header styling, but the backdrop matches the
        # embedded QVitre window so both look like the same desktop.
        return super()._frosted_palette()

    def _frosted_global_pos(self):
        """Top-left corner in real screen coordinates.

        Qt keeps reporting the position the window was first shown at,
        because Wayland clients never learn where the compositor put them.
        """
        pos = self.mapToGlobal(QPoint(0, 0))
        try:
            from src.vitre_shell.core.window_move import position_offset
            dx, dy = position_offset()
            return QPoint(pos.x() + dx, pos.y() + dy)
        except Exception:
            return pos
