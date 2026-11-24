# -*- coding: utf-8 -*-
"""
Vitre System Manager - Sidebar Navigation
Provides category navigation (Applications, Processes, System, Services, Startup, Settings)
with active highlights and ArtanOS frosted-glass styling.
"""

from typing import Dict, Optional

from PySide6.QtWidgets import (
    QWidget, QFrame, QPushButton
)
from src.vitre_ui import VitreLayout, VitreLabel, VitreText, VitreButton
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import VitreTheme, VitrePalette
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_sysman.core.constants import (
    TAB_APPS, TAB_PROCESSES, TAB_SYSTEM, TAB_SERVICES, TAB_STARTUP, TAB_SETTINGS
)


class SysmanSidebar(QWidget):
    """
    Sidebar with navigation items for Applications, Processes, System, Services, Startup, and Settings.
    """
    category_selected = Signal(str)

    ITEMS = [
        (TAB_APPS, "Applications", "app"),
        (TAB_PROCESSES, "Processes", "cpu"),
        (TAB_SYSTEM, "System", "zap"),
        (TAB_SERVICES, "Services", "layers"),
        (TAB_STARTUP, "Startup", "clock"),
    ]

    SETTINGS_ITEM = (TAB_SETTINGS, "Settings", "settings")

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("sysmanSidebar")
        self.setFixedWidth(210)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._current_tab = TAB_APPS
        self._buttons: Dict[str, QPushButton] = {}
        self._icon_labels: Dict[str, tuple] = {}
        self._text_labels: Dict[str, VitreText] = {}

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = VitreLayout.vertical(parent=self, spacing=6, margins=(10, 16, 10, 16))

        # Section Header
        self.lbl_header = VitreText(_("SYSTEM MANAGER"), size=10, weight="bold", parent=self)
        self.lbl_header.setObjectName("sidebarHeader")
        layout.addWidget(self.lbl_header)
        layout.addSpacing(6)

        # Navigation Buttons
        for tab_id, label_key, icon_name in self.ITEMS:
            btn = self._create_nav_button(tab_id, label_key, icon_name)
            layout.addWidget(btn)
            self._buttons[tab_id] = btn

        layout.addStretch(1)

        # Settings inline navigation button
        btn_settings = self._create_nav_button(
            self.SETTINGS_ITEM[0],
            self.SETTINGS_ITEM[1],
            self.SETTINGS_ITEM[2],
        )
        layout.addWidget(btn_settings)
        self._buttons[self.SETTINGS_ITEM[0]] = btn_settings

        # Bottom System Info snippet
        self.sys_info_box = QFrame(self)
        self.sys_info_box.setObjectName("sidebarFooter")
        s_layout = VitreLayout.vertical(parent=self.sys_info_box, spacing=3, margins=10)

        self.footer_os = VitreText("ArtanOS / Vitre", size=11, weight="bold", color="#38bdf8", parent=self.sys_info_box)
        self.footer_os.setStyleSheet("font-size: 11px; font-weight: 700; color: #38bdf8;")
        s_layout.addWidget(self.footer_os)

        layout.addWidget(self.sys_info_box)

    def _create_nav_button(self, tab_id: str, label_key: str, icon_name: str) -> QPushButton:
        btn = VitreButton(parent=self, variant="ghost")
        btn.setObjectName("sidebarBtn")
        btn.setFixedHeight(40)
        btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))

        btn_layout = VitreLayout.horizontal(parent=btn, spacing=10, margins=(12, 0, 12, 0))

        # Icon
        ic_lbl = VitreLabel(parent=btn)
        ic_lbl.setFixedSize(18, 18)
        ic_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, "#38bdf8", 16))
        ic_lbl.setAlignment(Qt.AlignCenter)
        btn_layout.addWidget(ic_lbl)
        self._icon_labels[tab_id] = (ic_lbl, icon_name)

        # Title
        t_lbl = VitreText(_(label_key), size=12, weight="medium", parent=btn)
        t_lbl.setObjectName("sidebarBtnLabel")
        btn_layout.addWidget(t_lbl, 1)
        self._text_labels[tab_id] = t_lbl

        btn.clicked.connect(lambda _, tid=tab_id: self.select_tab(tid))
        return btn

    def select_tab(self, tab_id: str):
        if tab_id not in self._buttons:
            return
        self._current_tab = tab_id
        self._update_button_states()
        self.category_selected.emit(tab_id)

    def _update_icon_colors(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        for tab_id, (ic_lbl, icon_name) in self._icon_labels.items():
            is_active = (tab_id == self._current_tab)
            if is_active:
                col = "#0284c7" if is_light else "#38bdf8"
            else:
                col = "#475569" if is_light else "#cbd5e1"
            try:
                ic_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, col, 16))
            except Exception:
                pass

    def _update_button_states(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        for tab_id, btn in self._buttons.items():
            is_active = (tab_id == self._current_tab)
            if is_active:
                btn.setStyleSheet(f"""
                    QPushButton#sidebarBtn {{
                        background: {"rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.14)"};
                        border: 1px solid {"rgba(0, 0, 0, 0.18)" if is_light else "rgba(255, 255, 255, 0.24)"};
                        border-radius: 8px;
                    }}
                    QLabel#sidebarBtnLabel {{
                        color: {"#0f172a" if is_light else "#ffffff"};
                        font-weight: 600;
                        font-size: 12.5px;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton#sidebarBtn {{
                        background: transparent;
                        border: 1px solid transparent;
                        border-radius: 8px;
                    }}
                    QPushButton#sidebarBtn:hover {{
                        background: {"rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"};
                        border-color: {"rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"};
                    }}
                    QLabel#sidebarBtnLabel {{
                        color: {"rgba(15, 23, 42, 0.75)" if is_light else "rgba(255, 255, 255, 0.75)"};
                        font-weight: 500;
                        font-size: 12.5px;
                    }}
                """)
        self._update_icon_colors()

    def update_theme(self, theme):
        self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        border_col = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        bg_col = "rgba(248, 250, 252, 0.65)" if is_light else "rgba(15, 23, 42, 0.45)"
        header_col = "#64748b" if is_light else "rgba(255, 255, 255, 0.45)"

        self.setStyleSheet(f"""
            QWidget#sysmanSidebar {{
                background: {bg_col};
                border-right: 1px solid {border_col};
            }}
            QLabel#sidebarHeader {{
                color: {header_col};
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
                padding-left: 6px;
            }}
            QFrame#sidebarFooter {{
                background: {"rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"};
                border: 1px solid {border_col};
                border-radius: 8px;
            }}
        """)
        self._update_button_states()

    def retranslate_ui(self):
        self.lbl_header.setText(_("SYSTEM MANAGER"))
        all_items = list(self.ITEMS) + [self.SETTINGS_ITEM]
        for tab_id, label_key, _icon_name in all_items:
            if tab_id in self._text_labels:
                self._text_labels[tab_id].setText(_(label_key))


__all__ = ["SysmanSidebar"]

