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
from src.vitre_files.sidebar import PlacesSidebar
from src.vitre_files.toolbar import FilesToolbar
from src.vitre_files.views import FilesGridView, FilesListView
from src.vitre_files.operations import FileOperations, clipboard
from src.vitre_files.dialogs import FilePropertiesDialog, NewItemDialog


class FilesContentWidget(QWidget):
    """
    Complete File Manager UI component that can be hosted embedded or standalone.
    """
    path_changed = Signal(Path)

    def __init__(self, initial_path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("filesContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        # 1. Initialize File System Service
        self.service = FileSystemService(initial_path=initial_path, parent=self)

        self._init_ui()
        self._setup_shortcuts()
        self._connect_signals()

        # Load initial path
        self.service.set_path(self.service.current_path)
        self.update_theme(self.theme)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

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

    def _connect_signals(self):
        # Service signals
        self.service.directory_changed.connect(self._on_dir_changed)
        self.service.files_updated.connect(self._on_files_updated)
        self.service.history_changed.connect(self.toolbar.update_history_state)

        # Sidebar signals
        self.sidebar.location_selected.connect(self.service.set_path)

        # Toolbar signals
        self.toolbar.back_requested.connect(self.service.go_back)
        self.toolbar.forward_requested.connect(self.service.go_forward)
        self.toolbar.up_requested.connect(self.service.go_up)
        self.toolbar.refresh_requested.connect(self.service.refresh)
        self.toolbar.search_changed.connect(self.service.set_search_query)
        self.toolbar.show_hidden_toggled.connect(self.service.set_show_hidden)
        self.toolbar.sort_changed.connect(self.service.set_sorting)
        self.toolbar.view_mode_changed.connect(self._set_view_mode)
        self.toolbar.breadcrumb.path_selected.connect(self.service.set_path)
        self.toolbar.new_folder_requested.connect(self._action_new_folder)
        self.toolbar.new_file_requested.connect(self._action_new_file)
        self.toolbar.open_terminal_requested.connect(self._action_open_terminal)

        # Views signals
        self.grid_view.item_opened.connect(self._on_item_opened)
        self.list_view.item_opened.connect(self._on_item_opened)
        self.grid_view.selection_changed.connect(self._on_selection_changed)
        self.list_view.selection_changed.connect(self._on_selection_changed)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Alt+Left"), self, self.service.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, self.service.go_forward)
        QShortcut(QKeySequence("Alt+Up"), self, self.service.go_up)
        QShortcut(QKeySequence("F5"), self, self.service.refresh)
        QShortcut(QKeySequence("Ctrl+H"), self, lambda: self.toolbar.btn_hidden.toggle())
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

    def _action_rename(self):
        sel = self._get_current_selection()
        if len(sel) == 1:
            target = sel[0]
            dlg = NewItemDialog(_("Rename"), _("New name:"), target.name, theme=self.theme, parent=self)
            if dlg.exec():
                new_name = dlg.get_text()
                if new_name and new_name != target.name:
                    FileOperations.rename_item(target.path, new_name)
                    self.service.refresh()

    def _action_new_folder(self):
        dlg = NewItemDialog(_("New Folder"), _("Folder name:"), _("New Folder"), theme=self.theme, parent=self)
        if dlg.exec():
            name = dlg.get_text()
            if name:
                FileOperations.create_folder(self.service.current_path, name)
                self.service.refresh()

    def _action_new_file(self):
        dlg = NewItemDialog(_("New Document"), _("File name:"), "document.txt", theme=self.theme, parent=self)
        if dlg.exec():
            name = dlg.get_text()
            if name:
                FileOperations.create_file(self.service.current_path, name)
                self.service.refresh()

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
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: rgba(15, 20, 30, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 4px;
                color: #ffffff;
                font-size: 12.5px;
            }
            QMenu::item {
                padding: 6px 20px;
                border-radius: 5px;
            }
            QMenu::item:selected {
                background: rgba(56, 189, 248, 0.25);
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background: rgba(255, 255, 255, 0.10);
                margin: 4px 6px;
            }
        """)

        sel = self._get_current_selection()
        if sel:
            # Item context menu
            if len(sel) == 1:
                menu.addAction(SvgIconHelper.icon("play", "#38bdf8", 14), _("Open"), lambda: self._on_item_opened(sel[0]))
                if sel[0].is_dir:
                    menu.addAction(SvgIconHelper.icon("terminal", "#38bdf8", 14), _("Open in Terminal"), self._action_open_terminal)
                menu.addSeparator()

            menu.addAction(SvgIconHelper.icon("copy", "#38bdf8", 14), _("Copy (Ctrl+C)"), self._action_copy)
            menu.addAction(SvgIconHelper.icon("split_horizontal", "#38bdf8", 14), _("Cut (Ctrl+X)"), self._action_cut)
            
            if len(sel) == 1:
                menu.addAction(_("Duplicate"), lambda: FileOperations.duplicate_item(sel[0].path) and self.service.refresh())
                menu.addAction(_("Rename (F2)"), self._action_rename)

            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("trash", "#ef4444", 14), _("Move to Trash (Delete)"), self._action_delete)
            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("info", "#38bdf8", 14), _("Properties"), self._action_properties)
        else:
            # Background context menu
            menu.addAction(SvgIconHelper.icon("folder_plus", "#38bdf8", 14), _("New Folder"), self._action_new_folder)
            menu.addAction(SvgIconHelper.icon("file_plus", "#38bdf8", 14), _("New Document"), self._action_new_file)
            menu.addSeparator()

            act_paste = menu.addAction(SvgIconHelper.icon("paste", "#38bdf8", 14), _("Paste (Ctrl+V)"), self._action_paste)
            act_paste.setEnabled(clipboard.has_items())

            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("terminal", "#38bdf8", 14), _("Open in Terminal"), self._action_open_terminal)
            menu.addAction(SvgIconHelper.icon("refresh", "#38bdf8", 14), _("Refresh (F5)"), self.service.refresh)
            menu.addSeparator()
            menu.addAction(SvgIconHelper.icon("info", "#38bdf8", 14), _("Folder Properties"), self._action_properties)

        menu.exec(QCursor.pos())

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        footer_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.02)"
        footer_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        status_col = "rgba(15, 23, 42, 0.60)" if is_light else "rgba(255, 255, 255, 0.50)"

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
