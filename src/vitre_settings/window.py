# -*- coding: utf-8 -*-
"""
Vitre Settings - Main Application Window (SettingsWindow)
Built on standard VitreWindow, VitreHeaderBar, SettingsController, and modern Vitre UI architecture.
Replaces legacy monolithic window code with modular, hardware-accelerated frosted glass surfaces.
"""

from typing import Optional, List
from PySide6.QtWidgets import QWidget, QLabel
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreWindow, VitreHeaderBar, VitreInput, VitreButton, VitreTheme, VitrePalette, Colors
)
from src.vitre_settings.core.constants import APP_ID, APP_VERSION, TAB_HOME
from src.vitre_settings.controllers import SettingsController
from src.vitre_settings.layouts.content_layout import SettingsContentWidget


class SettingsWindow(VitreWindow):
    """
    Standard native standalone application window for Artan Linux Control Center.
    Hosts SettingsController and SettingsContentWidget.
    Inherits acrylic backdrop, blur shaders, VitreHeaderBar, and responsive scaling.
    """

    def __init__(
        self,
        start_tab: str = TAB_HOME,
        app_id: Optional[str] = None,
        controller: Optional[SettingsController] = None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(
            title=_("Settings"),
            app_id=APP_ID,
            icon="settings",
            width=1080,
            height=700,
            min_width=880,
            min_height=560,
            parent=parent,
            id="settings_window"
        )

        # 1. Central Application Controller
        self.controller = controller or SettingsController(start_tab=start_tab, parent=self)

        # 2. Central content widget
        self.content_widget = SettingsContentWidget(
            controller=self.controller,
            start_tab=start_tab,
            app_id=app_id,
            parent=self,
            theme=getattr(self, "theme", None) or VitreTheme.current(),
            id="settings_content_widget"
        )
        self.set_content_widget(self.content_widget)

        # 3. Setup Header Bar controls
        self._setup_header_bar()

        # 4. Connect controller signals to header bar
        self.controller.tab_changed.connect(self._on_tab_changed)
        self.controller.history_changed.connect(self._on_history_changed)
        self.controller.search_query_changed.connect(self._on_search_query_changed)

        # 5. Setup keyboard shortcuts
        self._setup_shortcuts()

        # Initial history state
        self._on_history_changed(self.controller.can_go_back, self.controller.can_go_forward)

    def _setup_header_bar(self):
        """Sets up ([Back][Forward] - [Title]) layout and search box in VitreHeaderBar."""
        hb = self.header_bar
        if not hb:
            return

        # Hide application title, icon, and subtitle (replace with [Geri][İleri] - [Başlık])
        if hasattr(hb, "icon_lbl") and hb.icon_lbl:
            hb.icon_lbl.hide()
        if hasattr(hb, "title_lbl") and hb.title_lbl:
            hb.title_lbl.hide()
        if hasattr(hb, "subtitle_lbl") and hb.subtitle_lbl:
            hb.subtitle_lbl.hide()

        for w in (getattr(hb, "icon_lbl", None), getattr(hb, "title_lbl", None), getattr(hb, "subtitle_lbl", None)):
            if w and hb.left_layout.indexOf(w) != -1:
                hb.left_layout.removeWidget(w)

        # 1. Back & Forward History Buttons
        self.btn_back = VitreButton(parent=hb, variant="ghost", size="icon", id="settings_btn_back")
        self.btn_back.setIcon(self._get_icon("arrow_left", 14))
        self.btn_back.setToolTip(_("Back"))
        self.btn_back.setFixedSize(28, 28)
        self.btn_back.setEnabled(False)
        self.btn_back.clicked.connect(self.controller.go_back)
        hb.left_layout.addWidget(self.btn_back, 0, Qt.AlignVCenter)

        self.btn_forward = VitreButton(parent=hb, variant="ghost", size="icon", id="settings_btn_forward")
        self.btn_forward.setIcon(self._get_icon("arrow_right", 14))
        self.btn_forward.setToolTip(_("Forward"))
        self.btn_forward.setFixedSize(28, 28)
        self.btn_forward.setEnabled(False)
        self.btn_forward.clicked.connect(self.controller.go_forward)
        hb.left_layout.addWidget(self.btn_forward, 0, Qt.AlignVCenter)

        # 2. Separator Label (-)
        self.lbl_separator = QLabel("—", hb)
        self.lbl_separator.setObjectName("headerSeparator")
        self.lbl_separator.setStyleSheet("color: rgba(148, 163, 184, 0.55); font-size: 13px; font-weight: 500; background: transparent; border: none; margin: 0 2px;")
        hb.left_layout.addWidget(self.lbl_separator, 0, Qt.AlignVCenter)

        # 3. Dynamic Page Title Label
        start_title = self.controller.get_tab_title(self.controller.current_tab)
        self.lbl_page_title = QLabel(start_title, hb)
        self.lbl_page_title.setObjectName("headerPageTitle")
        self.lbl_page_title.setStyleSheet("color: #ffffff; font-size: 13.5px; font-weight: 600; background: transparent; border: none;")
        hb.left_layout.addWidget(self.lbl_page_title, 0, Qt.AlignVCenter)

        # 4. Header Bar Search Input
        self.header_search = VitreInput(
            placeholder=_("Search settings..."),
            clearable=True,
            leading_icon="search",
            parent=hb,
            id="settings_header_search"
        )
        self.header_search.setFixedWidth(220)
        self.header_search.setFixedHeight(28)
        self.header_search.textChanged.connect(self.controller.set_search_query)
        hb.add_action_widget(self.header_search)

    def _setup_shortcuts(self):
        """Configures standard desktop keyboard shortcuts for navigation and search."""
        QShortcut(QKeySequence("Ctrl+F"), self, self.focus_search)
        QShortcut(QKeySequence("Alt+Left"), self, self.controller.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, self.controller.go_forward)

    def focus_search(self):
        """Focuses and selects all text in header search."""
        if hasattr(self, "header_search") and self.header_search:
            self.header_search.setFocus()
            self.header_search.selectAll()

    def apply_palette(self, palette: VitrePalette):
        """Applies theme colors to header bar, navigation controls, and content widgets."""
        super().apply_palette(palette)
        is_light = (palette.mode.value == "light")
        title_col = palette.text_primary if hasattr(palette, "text_primary") else ("#0f172a" if is_light else "#ffffff")
        sep_col = "rgba(100, 116, 139, 0.6)" if is_light else "rgba(148, 163, 184, 0.55)"

        if hasattr(self, "lbl_page_title") and self.lbl_page_title:
            self.lbl_page_title.setStyleSheet(f"color: {title_col}; font-size: 13.5px; font-weight: 600; background: transparent; border: none;")
        if hasattr(self, "lbl_separator") and self.lbl_separator:
            self.lbl_separator.setStyleSheet(f"color: {sep_col}; font-size: 13px; font-weight: 500; background: transparent; border: none; margin: 0 2px;")
        if hasattr(self, "btn_back"):
            self.btn_back.setIcon(self._get_icon("arrow_left", 14))
        if hasattr(self, "btn_forward"):
            self.btn_forward.setIcon(self._get_icon("arrow_right", 14))

        # Forward palette directly to the content hierarchy
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.apply_palette(palette)

    def retranslate_ui(self, *args):
        """Retranslates header bar labels, placeholders, tooltips, and views."""
        super().retranslate_ui(*args)
        if hasattr(self, "btn_back"):
            self.btn_back.setToolTip(_("Back"))
        if hasattr(self, "btn_forward"):
            self.btn_forward.setToolTip(_("Forward"))
        if hasattr(self, "header_search"):
            self.header_search.setPlaceholderText(_("Search settings..."))

        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.retranslate_ui()
            current_title = self.controller.get_tab_title(self.controller.current_tab)
            if hasattr(self, "lbl_page_title") and self.lbl_page_title:
                self.lbl_page_title.setText(current_title)
            self.setWindowTitle(f"{current_title} - {_('Settings')}")

    def _get_icon(self, name: str, size: int = 14):
        from src.vitre_ui.core.svgicons import SvgIconHelper
        pal = VitreTheme.current()
        accent = getattr(pal, "text_secondary", "#94a3b8")
        return SvgIconHelper.icon(name, accent, size)

    def _on_tab_changed(self, tab_id: str, title: str):
        if hasattr(self, "lbl_page_title") and self.lbl_page_title:
            self.lbl_page_title.setText(title)
        self.setWindowTitle(f"{title} - {_('Settings')}")

    def _on_history_changed(self, can_go_back: bool, can_go_forward: bool):
        if hasattr(self, "btn_back"):
            self.btn_back.setEnabled(can_go_back)
        if hasattr(self, "btn_forward"):
            self.btn_forward.setEnabled(can_go_forward)

    def _on_search_query_changed(self, text: str):
        if hasattr(self, "header_search") and self.header_search.text() != text:
            self.header_search.setText(text)

    # --------------------------------------------------------------------------- #
    # Public Navigation & IPC Endpoints (Delegating to Controller)
    # --------------------------------------------------------------------------- #
    def navigate_to(self, tab_id: str):
        """Switches to the requested tab key."""
        return self.controller.navigate_to(tab_id)

    def open_app_detail(self, app_id: str) -> bool:
        """Deep-links to application detail view."""
        return self.controller.open_app_detail(app_id)

    def open_app_permissions(self, app_id: str = "") -> bool:
        """Deep-links to application permissions view."""
        return self.controller.open_app_permissions(app_id)

    def open_app_notifications(self, app_id: str = "") -> bool:
        """Deep-links to application notifications view."""
        return self.controller.open_app_notifications(app_id)

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.close()
        super().closeEvent(event)


__all__ = ["SettingsWindow", "SettingsContentWidget"]
