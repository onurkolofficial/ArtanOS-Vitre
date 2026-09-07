"""
Vitre Store - Header Toolbar
Search filter, title, and navigation history controls.
"""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLineEdit, QLabel, QFrame
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QCursor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


class StoreToolbar(QFrame):
    """
    Store top toolbar hosting navigation history, category title, and search filter.
    """
    back_requested = Signal()
    forward_requested = Signal()
    search_changed = Signal(str)
    refresh_requested = Signal()

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("storeToolbar")
        self.setFixedHeight(46)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 12, 4)
        layout.setSpacing(8)

        # 1. Back / Forward Navigation
        self.btn_back = self._create_icon_btn("chevron_left" if "chevron_left" in SvgIconHelper.SVGS else "chevron_up", _("Back"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        layout.addWidget(self.btn_back)

        self.btn_forward = self._create_icon_btn("chevron_right" if "chevron_right" in SvgIconHelper.SVGS else "chevron_down", _("Forward"))
        self.btn_forward.clicked.connect(self.forward_requested.emit)
        layout.addWidget(self.btn_forward)

        # 2. View Title
        self.title_lbl = QLabel(_("Discover"), self)
        self.title_lbl.setObjectName("storeTitleLabel")
        layout.addWidget(self.title_lbl)

        layout.addStretch(1)

        # 3. Search Box
        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("storeSearchInput")
        self.search_input.setPlaceholderText(_("Search apps, games, tools..."))
        self.search_input.setFixedWidth(240)
        self.search_input.setFixedHeight(32)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.search_changed.emit)
        self.search_input.addAction(SvgIconHelper.fixed_icon("search", "#94a3b8", 13), QLineEdit.LeadingPosition)
        layout.addWidget(self.search_input)

        # 4. Refresh Button
        self.btn_refresh = self._create_icon_btn("refresh", _("Refresh Catalog"))
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        layout.addWidget(self.btn_refresh)

    def _create_icon_btn(self, icon_name: str, tooltip: str) -> QPushButton:
        btn = QPushButton(self)
        btn.setObjectName("storeToolbarBtn")
        btn.setFixedSize(32, 32)
        btn.setIconSize(QSize(15, 15))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setProperty("icon_name", icon_name)
        return btn

    def set_title(self, title: str):
        self.title_lbl.setText(title)

    def set_nav_state(self, can_back: bool, can_forward: bool):
        self.btn_back.setEnabled(can_back)
        self.btn_forward.setEnabled(can_forward)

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
        title_col = "#0f172a" if is_light else "#ffffff"
        search_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        search_col = "#0f172a" if is_light else "#ffffff"

        self.setStyleSheet(f"""
            QFrame#storeToolbar {{
                background: {tb_bg};
                border-bottom: 1px solid {tb_border};
            }}
            QPushButton#storeToolbarBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
            }}
            QPushButton#storeToolbarBtn:hover {{
                background: {btn_hover_bg};
                border-color: {btn_hover_border};
            }}
            QPushButton#storeToolbarBtn:disabled {{
                opacity: 0.35;
                background: transparent;
                border-color: transparent;
            }}
            QLabel#storeTitleLabel {{
                font-size: 14px;
                font-weight: 700;
                color: {title_col};
                margin-left: 6px;
            }}
            QLineEdit#storeSearchInput {{
                background: {search_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 2px 8px 2px 4px;
                color: {search_col};
                font-size: 12px;
            }}
            QLineEdit#storeSearchInput:focus {{
                border: 1px solid #38bdf8;
                background: rgba(56, 189, 248, 0.06);
            }}
        """)

        for btn in (self.btn_back, self.btn_forward, self.btn_refresh):
            iname = btn.property("icon_name") or "settings"
            btn.setIcon(SvgIconHelper.icon(iname, btn_icon_col, 14))
