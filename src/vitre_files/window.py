"""
Vitre Files - Main Application Window & Embedded Content Widget
Hosts Places Sidebar, Toolbar, Breadcrumbs, Views, Context Menus, and Status Bar.
Supports both standalone window execution and in-process Artan Linux Window Manager embedding.
"""

import sys
from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QStackedWidget, QMenu, QApplication, QMessageBox
)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal
from PySide6.QtGui import QKeySequence, QAction, QShortcut, QCursor, QMouseEvent, QPainter, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur
from src.vitre_files.file_model import FileSystemService, FileInfo, ViewMode, SortField, SortOrder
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
        self.setObjectName("filesContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._tabs = {}
        self._tab_counter: int = 1
        self._active_tab_id: Optional[str] = None
        self.service: Optional[FileSystemService] = None

        self._init_ui()
        self._setup_shortcuts()
        self._connect_signals()

        # Initialize first tab
        init_p = initial_path or Path.home()
        self.create_tab(initial_path=init_p, switch_to=True)
        self.update_theme(self.theme)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 0. Tab Bar
        self.tab_bar = FilesTabBar(theme=self.theme, parent=self)
        root_layout.addWidget(self.tab_bar)

        # 1. Header Toolbar
        self.toolbar = FilesToolbar(theme=self.theme, parent=self)
        root_layout.addWidget(self.toolbar)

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

        self.stack = QStackedWidget(view_container)
        self.stack.setObjectName("filesViewStack")
        self.grid_view = FilesGridView(theme=self.theme, parent=self.stack)
        self.list_view = FilesListView(theme=self.theme, parent=self.stack)

        self.stack.addWidget(self.grid_view)  # Index 0: Grid
        self.stack.addWidget(self.list_view)  # Index 1: List
        view_layout.addWidget(self.stack, 1)

        # 2c. Status Bar Footer
        self.footer = QFrame(view_container)
        self.footer.setObjectName("filesFooter")
        self.footer.setFixedHeight(28)
        footer_layout = QHBoxLayout(self.footer)
        footer_layout.setContentsMargins(12, 0, 12, 0)
        
        self.status_lbl = QLabel(_("0 items"), self.footer)
        self.status_lbl.setObjectName("filesStatusText")
        footer_layout.addWidget(self.status_lbl)
        footer_layout.addStretch(1)

        view_layout.addWidget(self.footer)
        body_layout.addWidget(view_container, 1)

        root_layout.addWidget(body, 1)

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
            except Exception:
                pass

        self._active_tab_id = tab_id
        self.service = self._tabs[tab_id]

        self.service.directory_changed.connect(self._on_dir_changed)
        self.service.files_updated.connect(self._on_files_updated)
        self.service.history_changed.connect(self.toolbar.update_history_state)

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

    def _setup_shortcuts(self):
        # Tabs Shortcuts
        QShortcut(QKeySequence("Ctrl+T"), self, lambda: self.create_tab())
        QShortcut(QKeySequence("Ctrl+W"), self, lambda: self.close_tab(self._active_tab_id))
        QShortcut(QKeySequence("Ctrl+Tab"), self, self.next_tab)
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, self.prev_tab)
        QShortcut(QKeySequence("Ctrl+Page_Down"), self, self.next_tab)
        QShortcut(QKeySequence("Ctrl+Page_Up"), self, self.prev_tab)

        # Navigation Shortcuts
        QShortcut(QKeySequence("Alt+Left"), self, lambda: self.service.go_back() if self.service else None)
        QShortcut(QKeySequence("Alt+Right"), self, lambda: self.service.go_forward() if self.service else None)
        QShortcut(QKeySequence("Alt+Up"), self, lambda: self.service.go_up() if self.service else None)
        QShortcut(QKeySequence("F5"), self, lambda: self.service.refresh() if self.service else None)
        QShortcut(QKeySequence("Ctrl+H"), self, self._toggle_hidden_files)
        QShortcut(QKeySequence("Ctrl+L"), self, self.toolbar.breadcrumb.start_editing)
        QShortcut(QKeySequence("Ctrl+F"), self, self.toolbar.search_input.setFocus)
        QShortcut(QKeySequence("Ctrl+Shift+N"), self, self._action_new_folder)
        QShortcut(QKeySequence("Ctrl+A"), self, self._action_select_all)
        QShortcut(QKeySequence("Ctrl+C"), self, self._action_copy)
        QShortcut(QKeySequence("Ctrl+X"), self, self._action_cut)
        QShortcut(QKeySequence("Ctrl+V"), self, self._action_paste)
        QShortcut(QKeySequence("F2"), self, self._action_rename)
        QShortcut(QKeySequence("Delete"), self, self._action_delete)
        QShortcut(QKeySequence("Alt+Return"), self, self._action_properties)

    def _set_view_mode(self, mode: ViewMode):
        if mode == ViewMode.GRID:
            self.stack.setCurrentIndex(0)
        else:
            self.stack.setCurrentIndex(1)

    def _on_dir_changed(self, path: Path):
        folder_name = path.name or str(path)
        if self._active_tab_id:
            self.tab_bar.update_tab(self._active_tab_id, title=folder_name, path=path)
        self.toolbar.set_path(path)
        self.sidebar.set_current_path(path)
        self.path_changed.emit(path)

    def _on_files_updated(self, files: List[FileInfo]):
        self.grid_view.set_files(files)
        self.list_view.set_files(files)
        self.status_lbl.setText(f"{len(files)} {_('items')}")

    def _on_item_opened(self, file_info: FileInfo):
        if file_info.is_dir:
            self.service.set_path(file_info.path)
        else:
            FileOperations.open_item(file_info.path)

    def _on_selection_changed(self, selected_items: List[FileInfo]):
        total = len(self.service._cached_files)
        if not selected_items:
            self.status_lbl.setText(f"{total} {_('items')}")
        elif len(selected_items) == 1:
            item = selected_items[0]
            self.status_lbl.setText(f"1 {_('item selected')} ({item.size_str})")
        else:
            total_b = sum(i.size_bytes for i in selected_items)
            fmt_size = FileInfo._format_size(None, total_b)
            self.status_lbl.setText(f"{len(selected_items)} {_('items selected')} ({fmt_size})")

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

    def _action_copy(self):
        sel = self._get_current_selection()
        if sel:
            clipboard.set_copy([s.path for s in sel])

    def _action_cut(self):
        sel = self._get_current_selection()
        if sel:
            clipboard.set_cut([s.path for s in sel])

    def _action_paste(self):
        ok = FileOperations.paste_from_clipboard(self.service.current_path)
        if ok:
            self.service.refresh()

    def _action_delete(self):
        sel = self._get_current_selection()
        if sel:
            ok = FileOperations.trash_or_delete_items([s.path for s in sel])
            if ok:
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

    def _action_open_terminal(self):
        sel = self._get_current_selection()
        target_path = sel[0].path if (sel and sel[0].is_dir) else self.service.current_path
        FileOperations.open_in_terminal(target_path)

    def _action_properties(self):
        sel = self._get_current_selection()
        target = sel[0] if sel else FileInfo(self.service.current_path)
        dlg = FilePropertiesDialog(target, theme=self.theme, parent=self)
        dlg.exec()

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.show_context_menu(gp)
        event.accept()

    def create_context_menu(self) -> QMenu:
        """Builds and returns the configured QMenu for the current selection."""
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        bg_col = "rgba(255, 255, 255, 0.96)" if is_light else "rgba(15, 20, 30, 0.96)"
        text_col = "#0f172a" if is_light else "#ffffff"
        border_col = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        sep_col = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"
        icon_col = "#0284c7" if is_light else "#38bdf8"

        menu = QMenu(self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        menu.setStyleSheet(f"""
            QMenu {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 8px;
                padding: 4px;
                color: {text_col};
                font-size: 12.5px;
            }}
            QMenu::item {{
                padding: 6px 20px;
                border-radius: 5px;
            }}
            QMenu::item:selected {{
                background: rgba(56, 189, 248, 0.25);
                color: {text_col};
            }}
            QMenu::separator {{
                height: 1px;
                background: {sep_col};
                margin: 4px 6px;
            }}
        """)

        sel = self._get_current_selection()
        if sel:
            # Item context menu
            if len(sel) == 1:
                menu.addAction(SvgIconHelper.icon("play", icon_col, 14), _("Open"), lambda: self._on_item_opened(sel[0]))
                if sel[0].is_dir:
                    menu.addAction(SvgIconHelper.icon("plus", icon_col, 14), _("Open in New Tab"), lambda: self.create_tab(initial_path=sel[0].path))
                    menu.addAction(SvgIconHelper.icon("terminal", icon_col, 14), _("Open in Terminal"), self._action_open_terminal)
                menu.addSeparator()

            menu.addAction(SvgIconHelper.icon("copy", icon_col, 14), _("Copy (Ctrl+C)"), self._action_copy)
            menu.addAction(SvgIconHelper.icon("split_horizontal", icon_col, 14), _("Cut (Ctrl+X)"), self._action_cut)
            
            if len(sel) == 1:
                menu.addAction(_("Duplicate"), lambda: FileOperations.duplicate_item(sel[0].path) and self.service.refresh())
                menu.addAction(_("Rename (F2)"), self._action_rename)

            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("trash", "#ef4444", 14), _("Move to Trash (Delete)"), self._action_delete)
            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("info", icon_col, 14), _("Properties"), self._action_properties)
        else:
            # Background context menu
            menu.addAction(SvgIconHelper.icon("plus", icon_col, 14), _("New Tab (Ctrl+T)"), lambda: self.create_tab())
            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("folder_plus", icon_col, 14), _("New Folder (Ctrl+Shift+N)"), self._action_new_folder)
            menu.addAction(SvgIconHelper.icon("file_plus", icon_col, 14), _("New Document"), self._action_new_file)
            menu.addSeparator()

            act_paste = menu.addAction(SvgIconHelper.icon("paste", icon_col, 14), _("Paste (Ctrl+V)"), self._action_paste)
            act_paste.setEnabled(clipboard.has_items())

            menu.addSeparator()
            act_hidden = menu.addAction(SvgIconHelper.icon("dark_mode", icon_col, 14), _("Show Hidden Files (Ctrl+H)"))
            act_hidden.setCheckable(True)
            act_hidden.setChecked(self.service.show_hidden if self.service else False)
            act_hidden.toggled.connect(self._toggle_hidden_files)

            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("terminal", icon_col, 14), _("Open in Terminal"), self._action_open_terminal)
            menu.addAction(SvgIconHelper.icon("refresh", icon_col, 14), _("Refresh (F5)"), lambda: self.service.refresh() if self.service else None)
            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("info", icon_col, 14), _("Folder Properties"), self._action_properties)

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

        self.tab_bar.update_theme(self.theme)
        self.toolbar.update_theme(self.theme)
        self.sidebar.update_theme(self.theme)
        self.grid_view.update_theme(self.theme)
        self.list_view.update_theme(self.theme)


def create_files_widget(initial_path: Optional[Path] = None, theme=None) -> FilesContentWidget:
    """Factory function to instantiate embedded Vitre Files widget."""
    return FilesContentWidget(initial_path=initial_path, theme=theme)


class VitreFilesWindow(QMainWindow):
    """
    Standalone Application Window for Vitre Files.
    """
    def __init__(self, initial_path: Optional[Path] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Files") + " - Vitre")
        self.setMinimumSize(880, 560)
        self.resize(1020, 640)

        # Central Widget
        self.content_widget = FilesContentWidget(initial_path=initial_path, parent=self)
        self.content_widget.path_changed.connect(lambda p: self.setWindowTitle(f"{p.name or str(p)} - {_('Files')}"))
        self.setCentralWidget(self.content_widget)

    def showEvent(self, event):
        super().showEvent(event)
        enable_window_blur(self, "vitre-files")
