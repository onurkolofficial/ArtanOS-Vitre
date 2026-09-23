# -*- coding: utf-8 -*-
"""
Vitre Drivers - Sidebar Navigation
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QFrame, QHBoxLayout, QScrollArea
from PySide6.QtCore import Qt, Signal, QSize

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class DriversSidebar(QWidget):
    category_selected = Signal(str)

    ITEMS = [
        ("overview", "Overview", "activity"),
        ("updater", "Updater", "download"),
        ("graphics", "Graphics Cards", "gpu"),
        ("network", "Network Devices", "wifi"),
        ("audio", "Audio Devices", "volume_high"),
        ("bluetooth", "Bluetooth", "bluetooth"),
        ("processor", "Processor", "cpu"),
        ("storage", "Storage", "harddrive"),
        ("monitors", "Monitors", "display"),
        ("mouse_keyboard", "Mouse and Keyboard", "keyboard"),
        ("camera", "Camera", "camera"),
        ("power", "Power", "battery"),
        ("usb", "USB", "usb"),
        ("other", "Other Devices", "harddrive"),
    ]

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("driversSidebar")
        self.setFixedWidth(220)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._current = "overview"
        self._buttons = {}
        self._icon_labels = {}
        self._text_labels = {}
        self._count_labels = {}
        self._counts = {}
        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 16, 10, 16)
        outer.setSpacing(6)

        self.lbl_header = QLabel(_("DRIVER MANAGER"), self)
        self.lbl_header.setObjectName("sidebarHeader")
        outer.addWidget(self.lbl_header)
        outer.addSpacing(4)

        # Scroll area for nav items (too many items for fixed height)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QWidget#scrollInner { background: transparent; } QScrollBar:vertical { background: transparent; width: 6px; } QScrollBar::handle:vertical { background: rgba(100,116,139,0.35); border-radius: 3px; } QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }")
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)

        inner = QWidget(self.scroll)
        inner.setObjectName("scrollInner")
        inner.setAttribute(Qt.WA_TranslucentBackground, True)
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, 4, 0)
        inner_layout.setSpacing(6)

        for tab_id, label_key, icon_name in self.ITEMS:
            btn = QPushButton(inner)
            btn.setObjectName("sidebarBtn")
            btn.setFixedHeight(38)
            btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            bl = QHBoxLayout(btn)
            bl.setContentsMargins(12, 0, 10, 0)
            bl.setSpacing(10)
            ic = QLabel(btn)
            ic.setFixedSize(18, 18)
            ic.setPixmap(SvgIconHelper.pixmap(icon_name, "#38bdf8", 16))
            ic.setAlignment(Qt.AlignCenter)
            bl.addWidget(ic)
            self._icon_labels[tab_id] = (ic, icon_name)

            t_lbl = QLabel(_(label_key), btn)
            t_lbl.setObjectName("sidebarBtnLabel")
            bl.addWidget(t_lbl, 1)
            self._text_labels[tab_id] = t_lbl

            cnt = QLabel("", btn)
            cnt.setObjectName("sidebarCount")
            cnt.setStyleSheet("font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 8px;")
            cnt.hide()
            bl.addWidget(cnt)
            self._count_labels[tab_id] = cnt

            btn.clicked.connect(lambda _, tid=tab_id: self.select_tab(tid))
            inner_layout.addWidget(btn)
            self._buttons[tab_id] = btn

        inner_layout.addStretch(1)
        inner.setLayout(inner_layout)
        self.scroll.setWidget(inner)
        outer.addWidget(self.scroll, 1)

        # Footer
        self.footer = QFrame(self)
        self.footer.setObjectName("sidebarFooter")
        fl = QVBoxLayout(self.footer)
        fl.setContentsMargins(10, 10, 10, 10)
        fl.setSpacing(2)
        self.footer_title = QLabel("Artan Linux / Vitre", self.footer)
        self.footer_title.setStyleSheet("font-size: 11px; font-weight: 700; color: #38bdf8;")
        fl.addWidget(self.footer_title)
        self.footer_sub = QLabel(_("Drivers up to date"), self.footer)
        self.footer_sub.setStyleSheet("font-size: 10.5px; color: #94a3b8;")
        fl.addWidget(self.footer_sub)
        outer.addWidget(self.footer)

    def select_tab(self, tab_id: str):
        if tab_id not in self._buttons:
            return
        self._current = tab_id
        self._update_states()
        self.category_selected.emit(tab_id)

    def set_counts(self, counts: dict):
        # counts: {"graphics": 2, "network": 1, ...}
        self._counts = counts or {}
        for tab_id, lbl in self._count_labels.items():
            n = int(self._counts.get(tab_id, 0))
            if n > 0:
                lbl.setText(str(n))
                lbl.show()
            else:
                lbl.hide()
        # footer sub
        total_updates = int(self._counts.get("_updates", 0))
        try:
            if total_updates > 0:
                self.footer_sub.setText(_("{n} updates available").format(n=total_updates))
            else:
                self.footer_sub.setText(_("Drivers up to date"))
        except Exception:
            pass

    def _update_states(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        for tab_id, btn in self._buttons.items():
            is_active = (tab_id == self._current)
            if is_active:
                btn.setStyleSheet(f"""
                    QPushButton#sidebarBtn {{
                        background: {"rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.14)"};
                        border: 1px solid {"rgba(0, 0, 0, 0.18)" if is_light else "rgba(255, 255, 255, 0.24)"};
                        border-radius: 8px;
                    }}
                    QLabel#sidebarBtnLabel {{
                        color: {"#0f172a" if is_light else "#ffffff"};
                        font-weight: 600; font-size: 12.5px;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton#sidebarBtn {{
                        background: transparent; border: 1px solid transparent; border-radius: 8px;
                    }}
                    QPushButton#sidebarBtn:hover {{
                        background: {"rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"};
                        border-color: {"rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"};
                    }}
                    QLabel#sidebarBtnLabel {{
                        color: {"rgba(15, 23, 42, 0.75)" if is_light else "rgba(255, 255, 255, 0.75)"};
                        font-weight: 500; font-size: 12.5px;
                    }}
                """)
        # counts pill style
        for tab_id, lbl in self._count_labels.items():
            is_active = (tab_id == self._current)
            if is_light:
                bg = "#38bdf8" if is_active else "rgba(0,0,0,0.08)"
                fg = "#ffffff" if is_active else "#334155"
            else:
                bg = "#38bdf8" if is_active else "rgba(255,255,255,0.12)"
                fg = "#ffffff" if is_active else "#cbd5e1"
            lbl.setStyleSheet(f"background: {bg}; color: {fg}; font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 8px;")
        # icons
        for tab_id, (ic_lbl, icon_name) in self._icon_labels.items():
            is_active = (tab_id == self._current)
            if is_active:
                col = "#0284c7" if is_light else "#38bdf8"
            else:
                col = "#475569" if is_light else "#cbd5e1"
            try:
                ic_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, col, 16))
            except Exception:
                pass

    def update_theme(self, theme):
        self.theme = theme
        mode = getattr(theme, "mode", "dark") if theme else "dark"
        is_light = (mode == "light")
        border_col = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        bg_col = "rgba(248, 250, 252, 0.65)" if is_light else "rgba(15, 23, 42, 0.45)"
        header_col = "#64748b" if is_light else "rgba(255, 255, 255, 0.45)"
        self.setStyleSheet(f"""
            QWidget#driversSidebar {{
                background: {bg_col};
                border-right: 1px solid {border_col};
            }}
            QLabel#sidebarHeader {{
                color: {header_col}; font-size: 10px; font-weight: 700; letter-spacing: 1px; padding-left: 6px;
            }}
            QFrame#sidebarFooter {{
                background: {"rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"};
                border: 1px solid {border_col}; border-radius: 8px;
            }}
        """)
        self._update_states()

    def retranslate_ui(self):
        self.lbl_header.setText(_("DRIVER MANAGER"))
        for tab_id, label_key, _ic in self.ITEMS:
            if tab_id in self._text_labels:
                self._text_labels[tab_id].setText(_(label_key))
        # footer
        try:
            self.footer_title.setText("Artan Linux / Vitre")
        except Exception:
            pass
