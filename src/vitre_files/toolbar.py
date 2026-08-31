"""
Vitre Files - Toolbar & Controls
Navigation buttons, breadcrumbs container, search filtering, view switcher, and sort actions.
"""

from pathlib import Path
from typing import Optional, List, Dict, Any, Union, Tuple

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLineEdit, QFrame, QMenu
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QCursor, QActionGroup, QAction

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_files.breadcrumb import BreadcrumbBar
from src.vitre_files.file_model import ViewMode, SortField, SortOrder


class FilesToolbar(QFrame):
    """
    Header toolbar hosting navigation history, breadcrumbs, search, and view controls.
    """
    back_requested = Signal()
    forward_requested = Signal()
    up_requested = Signal()
    refresh_requested = Signal()
    search_changed = Signal(str)
    view_mode_changed = Signal(ViewMode)
    show_hidden_toggled = Signal(bool)
    sort_changed = Signal(SortField, SortOrder)
    new_folder_requested = Signal()
    new_file_requested = Signal()
    open_terminal_requested = Signal()

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("filesToolbar")
        self.setFixedHeight(46)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(10, 4, 10, 4)
        self.layout.setSpacing(6)

        # 1. Navigation History Buttons
        self.btn_back = self._create_icon_btn("chevron_left", _("Back (Alt+Left)"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        self.layout.addWidget(self.btn_back)

        self.btn_forward = self._create_icon_btn("chevron_right", _("Forward (Alt+Right)"))
        self.btn_forward.clicked.connect(self.forward_requested.emit)
        self.layout.addWidget(self.btn_forward)

        self.btn_up = self._create_icon_btn("chevron_up", _("Up (Alt+Up)"))
        self.btn_up.clicked.connect(self.up_requested.emit)
        self.layout.addWidget(self.btn_up)

        self.btn_refresh = self._create_icon_btn("refresh", _("Refresh (F5)"))
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        self.layout.addWidget(self.btn_refresh)

        # 2. Center: Breadcrumb Bar
        self.breadcrumb = BreadcrumbBar(theme=self.theme, parent=self)
        self.layout.addWidget(self.breadcrumb, 1)

        # 3. Search Box
        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("filesSearchInput")
        self.search_input.setPlaceholderText(_("Search files..."))
        self.search_input.setFixedWidth(160)
        self.search_input.setFixedHeight(32)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.search_changed.emit)
        self.search_input.addAction(SvgIconHelper.icon("search", "#94a3b8", 13), QLineEdit.LeadingPosition)
        self.layout.addWidget(self.search_input)

        # 4. View Mode Toggle (Grid / List)
        self.btn_view_mode = self._create_icon_btn("layout", _("Toggle Grid / List View"))
        self.btn_view_mode.clicked.connect(self._toggle_view_mode)
        self.layout.addWidget(self.btn_view_mode)

        # 5. More Actions Menu
        self.btn_more = self._create_icon_btn("sliders", _("Options & Actions"))
        self.btn_more.clicked.connect(self._show_more_menu)
        self.layout.addWidget(self.btn_more)

        self._current_view_mode = ViewMode.GRID
        self._show_hidden = False

    def _create_icon_btn(self, icon_name: str, tooltip: str) -> QPushButton:
        btn = QPushButton(self)
        btn.setObjectName("toolbarBtn")
        btn.setFixedSize(32, 32)
        btn.setIconSize(QSize(15, 15))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setProperty("icon_name", icon_name)
        return btn

    def _toggle_view_mode(self):
        if self._current_view_mode == ViewMode.GRID:
            self._current_view_mode = ViewMode.LIST
        else:
            self._current_view_mode = ViewMode.GRID
        self.view_mode_changed.emit(self._current_view_mode)

    def _toggle_hidden(self, checked: bool):
        self._show_hidden = checked
        self.show_hidden_toggled.emit(checked)

    def set_show_hidden(self, show: bool):
        self._show_hidden = show

    def _show_more_menu(self):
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

        # New Folder
        act_new_folder = menu.addAction(SvgIconHelper.icon("folder_plus", icon_col, 14), _("New Folder (Ctrl+Shift+N)"))
        act_new_folder.triggered.connect(self.new_folder_requested.emit)

        # New File
        act_new_file = menu.addAction(SvgIconHelper.icon("file_plus", icon_col, 14), _("New Document"))
        act_new_file.triggered.connect(self.new_file_requested.emit)

        menu.addSeparator()

        # Show Hidden Files Toggle
        act_hidden = menu.addAction(SvgIconHelper.icon("dark_mode", icon_col, 14), _("Show Hidden Files (Ctrl+H)"))
        act_hidden.setCheckable(True)
        act_hidden.setChecked(self._show_hidden)
        act_hidden.toggled.connect(self._toggle_hidden)

        menu.addSeparator()

        # Terminal here
        act_term = menu.addAction(SvgIconHelper.icon("terminal", icon_col, 14), _("Open in Terminal"))
        act_term.triggered.connect(self.open_terminal_requested.emit)

        menu.addSeparator()

        # Sort Submenu
        sort_menu = menu.addMenu(_("Sort By"))
        sort_group = QActionGroup(self)

        sort_opts = [
            (_("Name"), SortField.NAME),
            (_("Size"), SortField.SIZE),
            (_("Modified Date"), SortField.DATE),
            (_("Type"), SortField.TYPE),
        ]
        for label, field in sort_opts:
            a = sort_menu.addAction(label)
            a.setCheckable(True)
            sort_group.addAction(a)
            if field == SortField.NAME:
                a.setChecked(True)
            a.triggered.connect(lambda checked=False, f=field: self.sort_changed.emit(f, SortOrder.ASCENDING))

        menu.exec(self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft()))

    def update_history_state(self, can_back: bool, can_forward: bool):
        self.btn_back.setEnabled(can_back)
        self.btn_forward.setEnabled(can_forward)

    @property
    def current_path(self) -> Optional[Path]:
        return self.breadcrumb.current_path if hasattr(self, "breadcrumb") else None

    def set_path(self, path: Path):
        self.breadcrumb.set_path(path)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        tb_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.02)"
        tb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        btn_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
        btn_border = "rgba(0, 0, 0, 0.09)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_hover_bg = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.18)"
        btn_hover_border = "rgba(0, 0, 0, 0.18)" if is_light else "rgba(255, 255, 255, 0.30)"
        btn_icon_col = "#334155" if is_light else "#e2e8f0"
        search_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        search_col = "#0f172a" if is_light else "#ffffff"

        self.setStyleSheet(f"""
            QFrame#filesToolbar {{
                background: {tb_bg};
                border-bottom: 1px solid {tb_border};
            }}
            QPushButton#toolbarBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#toolbarBtn:hover {{
                background: {btn_hover_bg};
                border-color: {btn_hover_border};
            }}
            QPushButton#toolbarBtn:pressed {{
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }}
            QPushButton#toolbarBtn:checked {{
                background: rgba(56, 189, 248, 0.25);
                border-color: #38bdf8;
            }}
            QPushButton#toolbarBtn:disabled {{
                opacity: 0.35;
                background: transparent;
                border-color: transparent;
            }}
            QLineEdit#filesSearchInput {{
                background: {search_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 2px 8px 2px 26px;
                color: {search_col};
                font-size: 12px;
            }}
            QLineEdit#filesSearchInput:focus {{
                border: 1px solid #38bdf8;
                background: rgba(56, 189, 248, 0.06);
            }}
        """)

        # Refresh icons
        for btn in (self.btn_back, self.btn_forward, self.btn_up, self.btn_refresh,
                    self.btn_view_mode, self.btn_more):
            iname = btn.property("icon_name") or "settings"
            btn.setIcon(SvgIconHelper.icon(iname, btn_icon_col, 14))

        self.breadcrumb.update_theme(self.theme)
