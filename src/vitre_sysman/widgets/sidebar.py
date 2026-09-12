# -*- coding: utf-8 -*-
"""
Vitre System Manager - Sidebar Navigation
Provides category selection (Applications, Processes, System, Services) with
active highlights, dynamic badges, and Artan Linux frosted-glass styling.
"""

from typing import Dict, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QFrame, QHBoxLayout
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QCursor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class SysmanSidebar(QWidget):
    """
    Sidebar with navigation items for Applications, Processes, System, Services, Startup.
    """
    category_selected = Signal(str)  # ("apps", "processes", "system", "services", "startup")

    ITEMS = [
        ("apps", "Applications", "app"),
        ("processes", "Processes", "cpu"),
        ("system", "System", "zap"),
        ("services", "Services", "settings"),
        ("startup", "Startup", "clock"),
    ]

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("sysmanSidebar")
        self.setFixedWidth(210)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._current_tab = "apps"
        self._interval_text = "1s"
        self._buttons: Dict[str, QPushButton] = {}
        self._badge_labels: Dict[str, QLabel] = {}
        self._text_labels: Dict[str, QLabel] = {}

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 16, 10, 16)
        layout.setSpacing(6)

        # Section Header
        self.lbl_header = QLabel(_("SYSTEM MANAGER"), self)
        self.lbl_header.setObjectName("sidebarHeader")
        layout.addWidget(self.lbl_header)
        layout.addSpacing(6)

        # Navigation Buttons
        for tab_id, label_key, icon_name in self.ITEMS:
            btn = QPushButton(self)
            btn.setObjectName("sidebarBtn")
            btn.setFixedHeight(40)
            btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))

            btn_layout = QHBoxLayout(btn)
            btn_layout.setContentsMargins(12, 0, 12, 0)
            btn_layout.setSpacing(10)

            # Icon
            ic_lbl = QLabel(btn)
            ic_lbl.setFixedSize(18, 18)
            ic_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, "#38bdf8", 16))
            ic_lbl.setAlignment(Qt.AlignCenter)
            btn_layout.addWidget(ic_lbl)

            # Title
            t_lbl = QLabel(_(label_key), btn)
            t_lbl.setObjectName("sidebarBtnLabel")
            btn_layout.addWidget(t_lbl, 1)
            self._text_labels[tab_id] = t_lbl

            # Badge pill (count or metric)
            b_lbl = QLabel("", btn)
            b_lbl.setObjectName("sidebarBadge")
            b_lbl.hide()
            btn_layout.addWidget(b_lbl)
            self._badge_labels[tab_id] = b_lbl

            # Click handler
            btn.clicked.connect(lambda _, tid=tab_id: self.select_tab(tid))

            layout.addWidget(btn)
            self._buttons[tab_id] = btn

        layout.addStretch(1)

        # Bottom System Info snippet
        self.sys_info_box = QFrame(self)
        self.sys_info_box.setObjectName("sidebarFooter")
        s_layout = QVBoxLayout(self.sys_info_box)
        s_layout.setContentsMargins(10, 10, 10, 10)
        s_layout.setSpacing(3)

        self.footer_os = QLabel("Artan Linux / Vitre", self.sys_info_box)
        self.footer_os.setStyleSheet("font-size: 11px; font-weight: 700; color: #38bdf8;")
        s_layout.addWidget(self.footer_os)

        self.footer_stat = QLabel(_("Update Interval") + ": 1s", self.sys_info_box)
        self.footer_stat.setStyleSheet("font-size: 10.5px; color: rgba(255, 255, 255, 0.55);")
        s_layout.addWidget(self.footer_stat)

        layout.addWidget(self.sys_info_box)

    def select_tab(self, tab_id: str):
        if tab_id not in self._buttons:
            return
        self._current_tab = tab_id
        self._update_button_states()
        self.category_selected.emit(tab_id)

    def set_badge(self, tab_id: str, text: str):
        """Sets badge text for a category."""
        if tab_id in self._badge_labels:
            lbl = self._badge_labels[tab_id]
            if text:
                lbl.setText(str(text))
                lbl.show()
            else:
                lbl.hide()

    def set_interval_text(self, text: str):
        self._interval_text = str(text)
        self.footer_stat.setText(f"{_('Update Interval')}: {self._interval_text}")

    def _update_button_states(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        for tab_id, btn in self._buttons.items():
            is_active = (tab_id == self._current_tab)
            if is_active:
                btn.setStyleSheet(f"""
                    QPushButton#sidebarBtn {{
                        background: {"rgba(14, 165, 233, 0.16)" if is_light else "rgba(56, 189, 248, 0.20)"};
                        border: 1px solid {"rgba(14, 165, 233, 0.40)" if is_light else "rgba(56, 189, 248, 0.45)"};
                        border-radius: 8px;
                    }}
                    QLabel#sidebarBtnLabel {{
                        color: {"#0284c7" if is_light else "#38bdf8"};
                        font-weight: 700;
                        font-size: 12.5px;
                    }}
                    QLabel#sidebarBadge {{
                        background: {"rgba(14, 165, 233, 0.25)" if is_light else "rgba(56, 189, 248, 0.35)"};
                        color: {"#0369a1" if is_light else "#e0f2fe"};
                        border-radius: 9px;
                        padding: 2px 7px;
                        font-size: 10px;
                        font-weight: 700;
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
                        background: {"rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.08)"};
                        border-color: {"rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"};
                    }}
                    QLabel#sidebarBtnLabel {{
                        color: {"#334155" if is_light else "#cbd5e1"};
                        font-weight: 500;
                        font-size: 12.5px;
                    }}
                    QLabel#sidebarBadge {{
                        background: {"rgba(0, 0, 0, 0.07)" if is_light else "rgba(255, 255, 255, 0.10)"};
                        color: {"#64748b" if is_light else "#94a3b8"};
                        border-radius: 9px;
                        padding: 2px 6px;
                        font-size: 10px;
                        font-weight: 600;
                    }}
                """)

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
        # NOT: döngü değişkeni "_" adını kullanmamalı — "_" çeviri
        # fonksiyonunu gölgeler ve dil değişiminde TypeError'a yol açar.
        for tab_id, label_key, _icon_name in self.ITEMS:
            if tab_id in self._text_labels:
                self._text_labels[tab_id].setText(_(label_key))
        try:
            self.footer_stat.setText(f"{_('Update Interval')}: {self._interval_text}")
        except Exception:
            pass
