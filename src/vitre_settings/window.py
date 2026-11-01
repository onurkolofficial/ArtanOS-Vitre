# -*- coding: utf-8 -*-
"""
Vitre Settings - Main Application Window (SettingsWindow)
Built on standard VitreWindow, VitreHeaderBar, and modern Vitre UI architecture.
Replaces legacy monolithic window code with modular, hardware-accelerated frosted glass surfaces.
"""

from typing import Optional, List
from PySide6.QtWidgets import QWidget, QLabel
from PySide6.QtCore import Qt

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreWindow, VitreHeaderBar, VitreInput, VitreButton, VitreTheme, VitrePalette
)
from src.vitre_settings.core.constants import APP_ID, APP_VERSION, TAB_HOME
from src.vitre_settings.layouts.content_layout import SettingsContentWidget


class SettingsWindow(VitreWindow):
    """
    Standard native standalone application window for Artan Linux Control Center.
    Inherits acrylic backdrop, blur shaders, VitreHeaderBar, and responsive scaling.
    """

    def __init__(
        self,
        start_tab: str = TAB_HOME,
        app_id: Optional[str] = None,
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
        )

        self._history: List[str] = [start_tab]
        self._history_idx: int = 0

        # Central content widget
        self.content_widget = SettingsContentWidget(
            start_tab=start_tab,
            app_id=app_id,
            parent=self,
            theme=getattr(self, "theme", None) or VitreTheme.current()
        )
        self.set_content_widget(self.content_widget)

        # Setup Header Bar controls
        self._setup_header_bar()

        # Connect page changes to header bar updates
        self.content_widget.page_changed.connect(self._on_page_changed)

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
        self.btn_back = VitreButton(parent=hb, variant="ghost", size="icon")
        self.btn_back.setIcon(self._get_icon("arrow_left", 14))
        self.btn_back.setToolTip(_("Back"))
        self.btn_back.setFixedSize(28, 28)
        self.btn_back.setEnabled(False)
        self.btn_back.clicked.connect(self._on_back_clicked)
        hb.left_layout.addWidget(self.btn_back, 0, Qt.AlignVCenter)

        self.btn_forward = VitreButton(parent=hb, variant="ghost", size="icon")
        self.btn_forward.setIcon(self._get_icon("arrow_right", 14))
        self.btn_forward.setToolTip(_("Forward"))
        self.btn_forward.setFixedSize(28, 28)
        self.btn_forward.setEnabled(False)
        self.btn_forward.clicked.connect(self._on_forward_clicked)
        hb.left_layout.addWidget(self.btn_forward, 0, Qt.AlignVCenter)

        # 2. Separator Label (-)
        self.lbl_separator = QLabel("—", hb)
        self.lbl_separator.setObjectName("headerSeparator")
        self.lbl_separator.setStyleSheet("color: rgba(148, 163, 184, 0.55); font-size: 13px; font-weight: 500; background: transparent; border: none; margin: 0 2px;")
        hb.left_layout.addWidget(self.lbl_separator, 0, Qt.AlignVCenter)

        # 3. Dynamic Page Title Label
        start_title = _("Home")
        self.lbl_page_title = QLabel(start_title, hb)
        self.lbl_page_title.setObjectName("headerPageTitle")
        self.lbl_page_title.setStyleSheet("color: #ffffff; font-size: 13.5px; font-weight: 600; background: transparent; border: none;")
        hb.left_layout.addWidget(self.lbl_page_title, 0, Qt.AlignVCenter)

        # 4. Header Bar Search Input
        self.header_search = VitreInput(
            placeholder=_("Search settings..."),
            clearable=True,
            leading_icon="search",
            parent=hb
        )
        self.header_search.setFixedWidth(220)
        self.header_search.setFixedHeight(28)
        self.header_search.textChanged.connect(self._on_search_changed)
        hb.add_action_widget(self.header_search)

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        is_light = (palette.mode.value == "light")
        title_col = "#0f172a" if is_light else "#ffffff"
        sep_col = "rgba(100, 116, 139, 0.6)" if is_light else "rgba(148, 163, 184, 0.55)"
        if hasattr(self, "lbl_page_title") and self.lbl_page_title:
            self.lbl_page_title.setStyleSheet(f"color: {title_col}; font-size: 13.5px; font-weight: 600; background: transparent; border: none;")
        if hasattr(self, "lbl_separator") and self.lbl_separator:
            self.lbl_separator.setStyleSheet(f"color: {sep_col}; font-size: 13px; font-weight: 500; background: transparent; border: none; margin: 0 2px;")
        if hasattr(self, "btn_back"):
            self.btn_back.setIcon(self._get_icon("arrow_left", 14))
        if hasattr(self, "btn_forward"):
            self.btn_forward.setIcon(self._get_icon("arrow_right", 14))

    def _get_icon(self, name: str, size: int = 14):
        from src.vitre_ui.core.svgicons import SvgIconHelper
        pal = VitreTheme.current()
        accent = getattr(pal, "text_secondary", "#94a3b8")
        return SvgIconHelper.icon(name, accent, size)

    def _on_search_changed(self, text: str):
        # Sync search with sidebar
        if hasattr(self.content_widget, "sidebar"):
            self.content_widget.sidebar.filter_items(text)

    def _on_page_changed(self, tab_id: str, title: str):
        if not self._history or self._history[self._history_idx] != tab_id:
            # New navigation entry
            self._history = self._history[:self._history_idx + 1]
            self._history.append(tab_id)
            self._history_idx = len(self._history) - 1

        self._update_history_buttons()

        # Update dynamic page title in header bar
        if hasattr(self, "lbl_page_title") and self.lbl_page_title:
            self.lbl_page_title.setText(title)
        self.setWindowTitle(f"{title} - {_('Settings')}")

    def _update_history_buttons(self):
        if hasattr(self, "btn_back"):
            self.btn_back.setEnabled(self._history_idx > 0)
        if hasattr(self, "btn_forward"):
            self.btn_forward.setEnabled(self._history_idx < len(self._history) - 1)

    def _on_back_clicked(self):
        if self._history_idx > 0:
            self._history_idx -= 1
            prev_tab = self._history[self._history_idx]
            self.content_widget.select_tab(prev_tab)
            self._update_history_buttons()

    def _on_forward_clicked(self):
        if self._history_idx < len(self._history) - 1:
            self._history_idx += 1
            next_tab = self._history[self._history_idx]
            self.content_widget.select_tab(next_tab)
            self._update_history_buttons()

    # --------------------------------------------------------------------------- #
    # Public Navigation & IPC Endpoints
    # --------------------------------------------------------------------------- #
    def navigate_to(self, tab_id: str):
        """Switches to the requested tab key."""
        self.content_widget.select_tab(tab_id)

    def open_app_detail(self, app_id: str) -> bool:
        """Deep-links to application detail view."""
        return self.content_widget.open_app_detail(app_id)

    def open_app_permissions(self, app_id: str = "") -> bool:
        """Deep-links to application permissions view."""
        return self.content_widget.open_app_permissions(app_id)

    def open_app_notifications(self, app_id: str = "") -> bool:
        """Deep-links to application notifications view."""
        return self.content_widget.open_app_notifications(app_id)

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.close()
        super().closeEvent(event)


__all__ = ["SettingsWindow", "SettingsContentWidget"]
