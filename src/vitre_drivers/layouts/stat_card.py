# -*- coding: utf-8 -*-
"""
Vitre Drivers - Stat Card Component
Modern acrylic frosted glass metric card based on VitreCard and VitreLayout.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget, QLabel
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor

from src.vitre_ui import VitreCard, VitreLayout, VitreText, VitreLabel
from src.vitre_ui.core.svgicons import SvgIconHelper


class DriverStatCard(VitreCard):
    """
    Standard metrics summary card displaying icon, big value, title, and subtitle.
    """
    def __init__(
        self,
        icon_name: str,
        value: str,
        title: str,
        subtitle: str,
        accent: str = "#38bdf8",
        parent: Optional[QWidget] = None,
        theme=None,
    ):
        super().__init__(parent=parent)
        self.theme = theme
        self.icon_name = icon_name
        self.accent = accent
        self.setFixedHeight(96)

        layout = VitreLayout.horizontal(parent=self, spacing=14, margins=(16, 12, 16, 12))

        # Icon box
        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(38, 38)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self._refresh_icon()
        layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        # Text stack
        v_box = VitreLayout.vertical(spacing=2)
        self.lbl_val = VitreText(value, parent=self)
        self.lbl_val.setStyleSheet("font-size: 20px; font-weight: 800; background: transparent;")
        v_box.addWidget(self.lbl_val)

        self.lbl_title = VitreText(title, parent=self)
        self.lbl_title.setStyleSheet("font-size: 12px; font-weight: 600; background: transparent;")
        v_box.addWidget(self.lbl_title)

        self.lbl_sub = VitreText(subtitle, parent=self)
        self.lbl_sub.setStyleSheet("font-size: 11px; opacity: 0.75; background: transparent;")
        v_box.addWidget(self.lbl_sub)

        layout.addLayout(v_box, 1)

    def _refresh_icon(self):
        try:
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.icon_name, self.accent, 22))
        except Exception:
            pass

    def set_value(self, val: str):
        self.lbl_val.setText(str(val))

    def retranslate(self, title: str, subtitle: str):
        self.lbl_title.setText(title)
        self.lbl_sub.setText(subtitle)

