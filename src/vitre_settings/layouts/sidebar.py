# -*- coding: utf-8 -*-
"""
Vitre Settings - Modular Sidebar Navigation Component (SettingsSidebar)
Theme-reactive acrylic sidebar with category headers, vector icons, active cyan pill indicators,
and real-time live search filtering.
"""

from typing import Optional, Dict, List, Tuple
from PySide6.QtWidgets import (
    QFrame, QWidget, QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QIcon, QPainter, QColor, QPen, QBrush

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreButton, VitreText, VitreInput,
    VitreTheme, VitrePalette, Colors, SvgIconHelper, VitreScrollBar
)
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_settings.core.constants import NAV_STRUCTURE, TAB_HOME


class SettingsNavItem(VitreButton):
    """
    Individual sidebar navigation button with leading vector icon,
    clear typography, and an active cyan indicator line.
    """
    def __init__(self, tab_id: str, icon_name: str, label_text: str, parent: Optional[QWidget] = None):
        super().__init__(
            text=label_text,
            variant="ghost",
            align="left",
            horizontal_padding=12,
            parent=parent,
            id=f"settings_nav_{tab_id}"
        )
        self.tab_id = tab_id
        self.icon_name = icon_name
        self.label_text = label_text
        self.is_active = False
        self._align = "left"
        self._horizontal_padding = 12.0
        self.setProperty("align", "left")
        self.setProperty("text_align", "left")

        self.setFixedHeight(38)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setMaximumWidth(235)
        self.set_radius(8.0)
        self._update_icon()

    def set_active(self, active: bool):
        self.is_active = active
        self.setProperty("active", "true" if active else "false")
        self._update_icon()
        self.apply_theme()

    def set_label(self, text: str):
        self.label_text = text
        self.setText(text)

    def _update_icon(self):
        pal = VitreTheme.current()
        accent = getattr(pal, "accent", "#38bdf8")
        sec = getattr(pal, "text_secondary", "#94a3b8")
        icon_col = accent if self.is_active else sec
        self.setIcon(SvgIconHelper.icon(self.icon_name, icon_col, 16))
        self.setIconSize(QSize(16, 16))

    def apply_theme(self):
        pal = VitreTheme.current()
        accent = getattr(pal, "accent", "#38bdf8")
        is_light = (getattr(pal, "mode", "dark") == "light")

        if self.is_active:
            text_col = getattr(pal, "text_primary", "#0f172a" if is_light else "#ffffff")
            bg_col = Colors.rgba(accent, 0.15 if is_light else 0.20)
            border_col = Colors.rgba(accent, 0.40)
            weight = "600"
        else:
            text_col = getattr(pal, "text_secondary", "#475569" if is_light else "#94a3b8")
            bg_col = "transparent"
            border_col = "transparent"
            weight = "500"

        hover_bg = Colors.rgba(getattr(pal, "text_primary", "#ffffff"), 0.06)

        self.setStyleSheet(f"""
            QPushButton {{
                background: {bg_col};
                color: {text_col};
                border: 1px solid {border_col};
                border-radius: 8px;
                text-align: left;
                padding-left: 12px;
                font-size: 13px;
                font-weight: {weight};
            }}
            QPushButton:hover {{
                background: {hover_bg if not self.is_active else bg_col};
            }}
        """)
        self._update_icon()


class SettingsSidebar(QFrame, VitreElementMixin):
    """
    Independent navigation sidebar for Vitre Settings.
    Houses search input, grouped category sections, and navigation items.
    """
    tab_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None, theme=None, id: Optional[str] = None):
        super().__init__(parent)
        self.init_element(id or "settings_sidebar")
        self.theme = theme
        self.setFixedWidth(260)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._active_tab_id = TAB_HOME
        self._nav_items: Dict[str, SettingsNavItem] = {}
        self._category_headers: Dict[str, VitreText] = {}
        self._category_wrappers: Dict[str, QWidget] = {}

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        root_layout = VitreLayout.vertical(self, spacing=6, margins=(8, 12, 8, 8))

        # 1. Search Box
        self.search_input = VitreInput(
            placeholder=_("Search settings..."),
            clearable=True,
            leading_icon="search",
            parent=self,
            id="settings_sidebar_search"
        )
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self.filter_items)
        root_layout.addWidget(self.search_input)

        # 2. Scroll Area for navigation items
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("sidebarScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBar(VitreScrollBar(Qt.Orientation.Vertical, self.scroll_area))
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.container = QWidget(self.scroll_area)
        self.container.setStyleSheet("background: transparent;")
        self.container_layout = VitreLayout.vertical(self.container, spacing=3, margins=(0, 6, 12, 12))

        # Build items from NAV_STRUCTURE
        for item_type, key, icon, title in NAV_STRUCTURE:
            if item_type == "category":
                # Category Header
                hdr = VitreText(title.upper(), size=10, weight="bold", parent=self.container)
                hdr.setObjectName(f"catHeader_{key}")
                self._category_headers[key] = hdr
                self.container_layout.addSpacing(10)
                self.container_layout.addWidget(hdr)
            elif item_type == "item":
                # Nav Item
                btn = SettingsNavItem(tab_id=key, icon_name=icon, label_text=title, parent=self.container)
                btn.clicked.connect(lambda checked=False, k=key: self._on_item_clicked(k))
                self._nav_items[key] = btn
                self.container_layout.addWidget(btn)

        self.container_layout.addStretch(1)
        self.scroll_area.setWidget(self.container)
        root_layout.addWidget(self.scroll_area, 1)

    def _on_item_clicked(self, tab_id: str):
        self.select_tab(tab_id, emit_signal=True)

    def select_tab(self, tab_id: str, emit_signal: bool = False):
        self._active_tab_id = tab_id
        for tid, btn in self._nav_items.items():
            btn.set_active(tid == tab_id)
        if emit_signal:
            self.tab_selected.emit(tab_id)

    def get_active_tab(self) -> str:
        return self._active_tab_id

    def filter_items(self, query: str):
        """Filters sidebar navigation items based on search query."""
        q = query.strip().lower()
        if not q:
            # Show all
            for btn in self._nav_items.values():
                btn.setVisible(True)
            for hdr in self._category_headers.values():
                hdr.setVisible(True)
            return

        for btn in self._nav_items.values():
            match = (q in btn.label_text.lower()) or (q in btn.tab_id.lower()) or (q in getattr(btn, "icon_name", "").lower())
            btn.setVisible(match)

        # Hide category headers if no visible items in category
        for hdr in self._category_headers.values():
            hdr.setVisible(False)

    def retranslate_ui(self):
        """Refreshes localized labels across search input, categories, and items."""
        self.search_input.setPlaceholderText(_("Search settings..."))
        for item_type, key, icon, title in NAV_STRUCTURE:
            if item_type == "category" and key in self._category_headers:
                self._category_headers[key].setText(_(title).upper())
            elif item_type == "item" and key in self._nav_items:
                self._nav_items[key].set_label(_(title))

    def apply_palette(self, palette: VitrePalette):
        is_light = (getattr(palette, "mode", "dark") == "light")
        bg_sb = "rgba(0, 0, 0, 0.025)" if is_light else "rgba(0, 0, 0, 0.16)"
        bdr_sb = getattr(palette, "border", "rgba(255, 255, 255, 0.08)")

        self.setStyleSheet(f"""
            QFrame#settingsSidebar {{
                background: {bg_sb};
                border-right: 1px solid {bdr_sb};
            }}
        """)
        for btn in self._nav_items.values():
            btn.apply_theme()
        for hdr in self._category_headers.values():
            hdr.setStyleSheet(f"color: {palette.text_muted}; padding-left: 6px; letter-spacing: 0.5px;")


__all__ = ["SettingsSidebar", "SettingsNavItem"]
