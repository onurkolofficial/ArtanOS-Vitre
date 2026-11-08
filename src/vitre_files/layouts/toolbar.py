"""
Vitre Files - Toolbar & Controls
Navigation buttons, breadcrumbs container, search filtering, view switcher, and sort actions.
"""

from pathlib import Path
from typing import Optional, List, Dict, Any, Union, Tuple

from PySide6.QtWidgets import (
    QWidget, QLineEdit, QMenu
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QCursor, QActionGroup, QAction

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_ui import VitreBreadcrumbBar, VitreCard, VitreButton, VitreLayout
from src.vitre_files.core import ViewMode, SortField, SortOrder, IconSize
from src.vitre_settings.core.theme_helper import get_theme_tokens


class FilesToolbar(VitreCard):
    """
    Header toolbar hosting navigation history, breadcrumbs, search, and view controls.
    """
    back_requested = Signal()
    forward_requested = Signal()
    up_requested = Signal()
    refresh_requested = Signal()
    search_changed = Signal(str)
    view_mode_changed = Signal(ViewMode)
    icon_size_changed = Signal(object)
    sort_changed = Signal(SortField, SortOrder)
    show_hidden_toggled = Signal(bool)
    new_folder_requested = Signal()
    new_file_requested = Signal()
    open_terminal_requested = Signal()
    settings_requested = Signal()

    def __init__(self, theme=None, parent=None):
        super().__init__(parent=parent, radius=0.0)
        self.theme = theme
        if self.theme is None and parent and hasattr(parent, "theme") and parent.theme:
            self.theme = parent.theme
        elif self.theme is None:
            try:
                from src.vitre_ui.core.theme import VitreTheme
                self.theme = VitreTheme.current()
            except Exception:
                pass
        self.setObjectName("filesToolbar")
        self.setFixedHeight(44)

        self._show_hidden: bool = False
        self._current_view_mode: ViewMode = ViewMode.GRID
        self._current_icon_size: IconSize = IconSize.MEDIUM

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = VitreLayout.horizontal(self, spacing=6, margins=(10, 0, 10, 0))

        # 1. Navigation History (Back, Forward, Up)
        self.btn_back = self._create_icon_button("chevron_left", _("Back (Alt+Left)"), self.back_requested.emit)
        self.btn_forward = self._create_icon_button("chevron_right", _("Forward (Alt+Right)"), self.forward_requested.emit)
        self.btn_up = self._create_icon_button("chevron_up", _("Up (Alt+Up)"), self.up_requested.emit)

        layout.addWidget(self.btn_back)
        layout.addWidget(self.btn_forward)
        layout.addWidget(self.btn_up)

        # 2. Refresh Button (immediately to the left of the file path / breadcrumbs)
        self.btn_refresh = self._create_icon_button("refresh", _("Refresh (F5)"), self.refresh_requested.emit)
        layout.addWidget(self.btn_refresh)

        layout.addSpacing(4)

        # 3. Breadcrumbs Bar (Interactive path segments)
        self.breadcrumb = VitreBreadcrumbBar(parent=self)
        layout.addWidget(self.breadcrumb, 1)

        layout.addSpacing(6)

        # 4. Search Bar
        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("filesSearchInput")
        self.search_input.setPlaceholderText(_("Search files... (Ctrl+F)"))
        self.search_input.setFixedWidth(180)
        self.search_input.setFixedHeight(30)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.search_changed.emit)
        self.search_action = self.search_input.addAction(SvgIconHelper.fixed_icon("search", "#94a3b8", 13), QLineEdit.LeadingPosition)
        layout.addWidget(self.search_input)

        layout.addSpacing(4)

        # 5. View Mode Switcher (Grid / List)
        self.btn_view_mode = self._create_icon_button("list", _("Toggle Grid / List View"), self._toggle_view_mode)
        layout.addWidget(self.btn_view_mode)

        # 6. Icon Size Switcher (Küçük | Orta | Büyük)
        self.btn_icon_size = self._create_icon_button("icon_size", self._get_icon_size_tooltip(), self._toggle_icon_size)
        layout.addWidget(self.btn_icon_size)

        # 7. More Options Button
        self.btn_more = self._create_icon_button("sliders", _("Options & Actions"), self._show_more_menu)
        layout.addWidget(self.btn_more)



    def _create_icon_button(self, icon_name: str, tooltip: str, callback=None) -> VitreButton:
        btn = VitreButton(parent=self, variant="ghost", size="icon")
        btn.setObjectName("toolbarBtn")
        btn.setFixedSize(30, 30)
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.setToolTip(tooltip)
        btn.setProperty("icon_name", icon_name)
        if callback:
            btn.clicked.connect(callback)
        return btn

    def _get_icon_size_label(self, size: Optional[IconSize] = None) -> str:
        s = size or self._current_icon_size
        if s == IconSize.SMALL:
            return _("Small")
        elif s == IconSize.LARGE:
            return _("Large")
        return _("Medium")

    def _get_icon_size_tooltip(self) -> str:
        return f"{_('Icon Size')}: {self._get_icon_size_label()} ({_('Small')} | {_('Medium')} | {_('Large')})"

    def _toggle_icon_size(self):
        if self._current_icon_size == IconSize.SMALL:
            self._current_icon_size = IconSize.MEDIUM
        elif self._current_icon_size == IconSize.MEDIUM:
            self._current_icon_size = IconSize.LARGE
        else:
            self._current_icon_size = IconSize.SMALL
        self.btn_icon_size.setToolTip(self._get_icon_size_tooltip())
        self.icon_size_changed.emit(self._current_icon_size)

    def set_icon_size(self, size: IconSize):
        self._current_icon_size = size
        if hasattr(self, "btn_icon_size") and self.btn_icon_size:
            self.btn_icon_size.setToolTip(self._get_icon_size_tooltip())

    def _set_icon_size_from_menu(self, size: IconSize):
        self._current_icon_size = size
        if hasattr(self, "btn_icon_size") and self.btn_icon_size:
            self.btn_icon_size.setToolTip(self._get_icon_size_tooltip())
        self.icon_size_changed.emit(self._current_icon_size)

    def _get_btn_icon_color(self) -> str:
        is_light = getattr(self.theme, 'mode', 'dark') == 'light'
        return '#334155' if is_light else '#e2e8f0'

    def set_view_mode(self, mode: ViewMode):
        self._current_view_mode = mode
        if hasattr(self, "btn_view_mode") and self.btn_view_mode:
            icon_name = "layout" if mode == ViewMode.LIST else "list"
            self.btn_view_mode.setProperty("icon_name", icon_name)
            btn_icon_col = self._get_btn_icon_color()
            self.btn_view_mode.setIcon(SvgIconHelper.icon(icon_name, btn_icon_col, 14))

    def _toggle_view_mode(self):
        if self._current_view_mode == ViewMode.GRID:
            self._current_view_mode = ViewMode.LIST
            self.btn_view_mode.setProperty("icon_name", "layout")
        else:
            self._current_view_mode = ViewMode.GRID
            self.btn_view_mode.setProperty("icon_name", "list")
        self.view_mode_changed.emit(self._current_view_mode)
        btn_icon_col = "#334155" if (getattr(self.theme, "mode", "dark") == "light") else "#e2e8f0"
        self.btn_view_mode.setIcon(SvgIconHelper.icon(self.btn_view_mode.property("icon_name"), btn_icon_col, 14))

    def _toggle_hidden(self, checked: bool):
        self._show_hidden = checked
        self.show_hidden_toggled.emit(checked)

    def set_show_hidden(self, show: bool):
        self._show_hidden = show

    def _show_more_menu(self):
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QPoint
        theme_obj = self.theme
        if theme_obj is None or not hasattr(theme_obj, "mode"):
            try:
                from src.vitre_ui.core.theme import VitreTheme
                theme_obj = VitreTheme.current()
            except Exception:
                pass
        menu = VitreMenu(theme=theme_obj, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        # New Folder
        menu.add_action(_("New Folder (Ctrl+Shift+N)"), self.new_folder_requested.emit, icon_name="folder_plus")

        # New File
        menu.add_action(_("New Document"), self.new_file_requested.emit, icon_name="file_plus")

        menu.addSeparator()

        # Show Hidden Files Toggle
        act_hidden = menu.add_action(_("Show Hidden Files (Ctrl+H)"), icon_name="dark_mode")
        act_hidden.setCheckable(True)
        act_hidden.setChecked(self._show_hidden)
        act_hidden.toggled.connect(self._toggle_hidden)

        menu.addSeparator()

        # Terminal here
        menu.add_action(_("Open in Terminal"), self.open_terminal_requested.emit, icon_name="terminal")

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
        current_f = getattr(self, "_current_sort_field", SortField.NAME)
        for label, field in sort_opts:
            icon_key = "check" if (field == current_f) else ""
            def _make_handler(f):
                return lambda checked=False: self._on_sort_selected(f)
            act = sort_menu.add_action(label, _make_handler(field), icon_name=icon_key)
            act.setCheckable(True)
            if field == current_f:
                act.setChecked(True)
            sort_group.addAction(act)

        menu.addSeparator()

        # Settings
        menu.add_action(_("Settings (Ctrl+,)"), self.settings_requested.emit, icon_name="settings")

        # Position right-aligned under btn_more and clamped within available screen bounds
        btn_br = self.btn_more.mapToGlobal(self.btn_more.rect().bottomRight())
        menu_w = menu.sizeHint().width()
        menu_h = menu.sizeHint().height()
        target_x = btn_br.x() - menu_w
        target_y = btn_br.y() + 4

        screen = self.screen() or QApplication.screenAt(btn_br) or QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            target_x = max(avail.left() + 4, min(target_x, avail.right() - menu_w - 4))
            target_y = max(avail.top() + 4, min(target_y, avail.bottom() - menu_h - 4))

        menu.exec(QPoint(int(target_x), int(target_y)))

    def _on_sort_selected(self, field: SortField):
        self._current_sort_field = field
        self.sort_changed.emit(field, SortOrder.ASCENDING)

    def set_sorting(self, field: SortField):
        self._current_sort_field = field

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
        tokens = get_theme_tokens(self.theme)
        is_light = tokens.get("is_light", False)

        btn_bg = tokens.get("btn_bg", "rgba(255, 255, 255, 0.08)")
        btn_border = tokens.get("btn_border", "rgba(255, 255, 255, 0.12)")
        btn_hover = tokens.get("hover_bg", "rgba(255, 255, 255, 0.15)")
        btn_active = tokens.get("active_bg", "rgba(255, 255, 255, 0.22)")
        btn_icon_col = tokens.get("icon_color", "#e2e8f0")
        dis_icon_col = "rgba(148, 163, 184, 0.35)"

        search_bg = tokens.get("input_bg", "rgba(0, 0, 0, 0.30)")
        search_border = tokens.get("input_border", "rgba(255, 255, 255, 0.12)")
        search_text_col = tokens.get("text_main", "#ffffff")
        search_placeholder_col = tokens.get("text_muted", "#94a3b8")
        search_icon_col = tokens.get("text_muted", "#94a3b8")

        self.setStyleSheet(f"""
            QFrame#filesToolbar {{
                background: transparent;
                border-bottom: 1px solid {tokens.get('divider', 'rgba(255, 255, 255, 0.08)')};
            }}
            QPushButton#toolbarBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                color: {btn_icon_col};
            }}
            QPushButton#toolbarBtn:hover {{
                background: {btn_hover};
                border-color: {"rgba(0, 0, 0, 0.16)" if is_light else "rgba(255, 255, 255, 0.20)"};
            }}
            QPushButton#toolbarBtn:pressed {{
                background: {btn_active};
            }}
            QPushButton#toolbarBtn:disabled {{
                background: transparent;
                border-color: transparent;
            }}
            QLineEdit#filesSearchInput {{
                background: {search_bg};
                border: 1px solid {search_border};
                border-radius: 6px;
                padding: 4px 8px 4px 6px;
                font-size: 12px;
                color: {search_text_col};
                placeholder-text-color: {search_placeholder_col};
            }}
            QLineEdit#filesSearchInput:focus {{
                border: 1px solid {"rgba(0, 0, 0, 0.25)" if is_light else "rgba(255, 255, 255, 0.24)"};
                background: {"rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.07)"};
            }}
        """)

        # Refresh icons
        for btn in (self.btn_back, self.btn_forward, self.btn_up, self.btn_refresh,
                    self.btn_view_mode, self.btn_icon_size, self.btn_more):
            iname = btn.property("icon_name") or "settings"
            btn.setIcon(SvgIconHelper.fixed_icon(iname, btn_icon_col, 14, disabled_color=dis_icon_col))

        if hasattr(self, "search_action") and self.search_action:
            self.search_action.setIcon(SvgIconHelper.fixed_icon("search", search_icon_col, 13))

        self.breadcrumb.update_theme(self.theme)

    def retranslate_ui(self):
        """Retranslates all toolbar buttons, tooltips, and search placeholder."""
        if hasattr(self, "btn_back") and self.btn_back:
            self.btn_back.setToolTip(_("Back (Alt+Left)"))
        if hasattr(self, "btn_forward") and self.btn_forward:
            self.btn_forward.setToolTip(_("Forward (Alt+Right)"))
        if hasattr(self, "btn_up") and self.btn_up:
            self.btn_up.setToolTip(_("Up (Alt+Up)"))
        if hasattr(self, "btn_refresh") and self.btn_refresh:
            self.btn_refresh.setToolTip(_("Refresh (F5)"))
        if hasattr(self, "search_input") and self.search_input:
            self.search_input.setPlaceholderText(_("Search files... (Ctrl+F)"))
        if hasattr(self, "btn_view_mode") and self.btn_view_mode:
            self.btn_view_mode.setToolTip(_("Toggle Grid / List View"))
        if hasattr(self, "btn_icon_size") and self.btn_icon_size:
            self.btn_icon_size.setToolTip(self._get_icon_size_tooltip())
        if hasattr(self, "btn_more") and self.btn_more:
            self.btn_more.setToolTip(_("Options & Actions"))
        if hasattr(self, "breadcrumb") and hasattr(self.breadcrumb, "retranslate_ui"):
            self.breadcrumb.retranslate_ui()
