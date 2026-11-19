# -*- coding: utf-8 -*-
"""
Vitre Drivers - Sidebar Navigation Layout
Provides frosted glass category navigation using Vitre UI components.
"""

from typing import Optional, Dict
from PySide6.QtWidgets import QWidget, QScrollArea, QFrame
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor

from src.vitre_ui import (
    VitreLayout,
    VitreButton,
    VitreText,
    VitreLabel,
    VitreCard,
    VitreScrollBar,
    VitreTheme,
    VitrePalette,
    apply_vitre_scrollbar_style,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.core.constants import CATEGORIES


class DriversSidebar(QFrame):
    """
    Vertical category sidebar navigation for Driver Manager.
    """
    category_selected = Signal(str)

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("driversSidebar")
        self.setFixedWidth(230)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._current_category = "overview"
        self._buttons: Dict[str, VitreButton] = {}
        self._icon_labels = {}
        self._text_labels = {}
        self._count_badges = {}

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        try:
            VitreTheme.subscribe(self.apply_palette)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
        super().closeEvent(event)

    def apply_palette(self, palette: Optional[VitrePalette] = None):
        if palette is None:
            palette = VitreTheme.current()
        is_light = (getattr(palette, "mode", "dark") == "light") or (hasattr(palette, "is_light") and palette.is_light)
        bg_sb = "rgba(248, 250, 252, 0.60)" if is_light else "rgba(15, 23, 42, 0.45)"
        border_sb = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = getattr(palette, "text_muted", "#64748b")

        self.setStyleSheet(f"""
            QFrame#driversSidebar {{
                background: {bg_sb};
                border-right: 1px solid {border_sb};
            }}
            QLabel#driversHeader {{
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 0.5px;
                color: {hdr_col};
                padding-left: 6px;
                background: transparent;
                border: none;
            }}
        """)
        self._update_active_button()

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=6, margins=(10, 14, 10, 14))

        # Header title
        self.lbl_header = VitreText(_("DRIVER MANAGER").upper(), parent=self)
        self.lbl_header.setObjectName("driversHeader")
        self.lbl_header.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 0.5px; opacity: 0.65; padding-left: 6px; background: transparent; border: none;")
        root.addWidget(self.lbl_header)
        root.addSpacing(4)

        # Scroll area for navigation buttons
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        apply_vitre_scrollbar_style(self.scroll)

        inner = QWidget(self.scroll)
        inner.setAttribute(Qt.WA_TranslucentBackground, True)
        inner.setStyleSheet("background: transparent; border: none;")
        inner_layout = VitreLayout.vertical(parent=inner, spacing=4, margins=(0, 0, 4, 0))

        for tab_id, label_key, icon_name in CATEGORIES:
            btn = VitreButton(variant="ghost", parent=inner)
            btn.setFixedHeight(38)
            btn.setCursor(Qt.PointingHandCursor)

            btn_lay = VitreLayout.horizontal(parent=btn, spacing=10, margins=(12, 0, 10, 0))

            ic = VitreLabel(parent=btn)
            ic.setFixedSize(18, 18)
            ic.setAlignment(Qt.AlignCenter)
            ic.setPixmap(SvgIconHelper.pixmap(icon_name, "#38bdf8", 16))
            btn_lay.addWidget(ic, 0, Qt.AlignVCenter)
            self._icon_labels[tab_id] = (ic, icon_name)

            t_lbl = VitreText(_(label_key), parent=btn)
            t_lbl.setStyleSheet("font-size: 12.5px; font-weight: 500; background: transparent;")
            btn_lay.addWidget(t_lbl, 1, Qt.AlignVCenter)
            self._text_labels[tab_id] = (t_lbl, label_key)

            cnt = VitreText("", parent=btn)
            cnt.setStyleSheet("""
                font-size: 10px;
                font-weight: 700;
                padding: 1px 6px;
                border-radius: 8px;
                background: rgba(56, 189, 248, 0.2);
                color: #38bdf8;
            """)
            cnt.hide()
            btn_lay.addWidget(cnt, 0, Qt.AlignVCenter)
            self._count_badges[tab_id] = cnt

            btn.clicked.connect(lambda _=False, t=tab_id: self._on_btn_clicked(t))
            inner_layout.addWidget(btn)
            self._buttons[tab_id] = btn

        inner_layout.addStretch(1)
        self.scroll.setWidget(inner)
        root.addWidget(self.scroll, 1)

        self._update_active_button()

    def _on_btn_clicked(self, tab_id: str):
        if self._current_category == tab_id:
            return
        self._current_category = tab_id
        self._update_active_button()
        self.category_selected.emit(tab_id)

    def select_category(self, tab_id: str):
        if tab_id in self._buttons:
            self._current_category = tab_id
            self._update_active_button()

    def set_badge_count(self, tab_id: str, count: int):
        if tab_id in self._count_badges:
            badge = self._count_badges[tab_id]
            if count > 0:
                badge.setText(str(count))
                badge.show()
            else:
                badge.hide()

    def _update_active_button(self):
        for tab_id, btn in self._buttons.items():
            is_active = (tab_id == self._current_category)
            ic_tuple = self._icon_labels.get(tab_id)
            lbl_tuple = self._text_labels.get(tab_id)

            color = "#38bdf8" if is_active else "#94a3b8"
            bg = "rgba(56, 189, 248, 0.16)" if is_active else "transparent"
            border = "1px solid rgba(56, 189, 248, 0.3)" if is_active else "1px solid transparent"

            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {bg};
                    border: {border};
                    border-radius: 8px;
                    text-align: left;
                }}
                QPushButton:hover {{
                    background: rgba(255, 255, 255, 0.08);
                }}
            """)
            if ic_tuple:
                ic_tuple[0].setPixmap(SvgIconHelper.pixmap(ic_tuple[1], color, 16))
            if lbl_tuple:
                font_weight = "700" if is_active else "500"
                lbl_tuple[0].setStyleSheet(f"font-size: 12.5px; font-weight: {font_weight}; color: {'#ffffff' if is_active else '#cbd5e1'}; background: transparent;")

    def retranslate_ui(self):
        self.lbl_header.setText(_("DRIVER MANAGER").upper())
        for tab_id, (lbl, key) in self._text_labels.items():
            lbl.setText(_(key))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.apply_palette(VitreTheme.current())

