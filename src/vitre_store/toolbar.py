"""
Vitre Store - Header Toolbar
Navigation history controls, view title, and refresh actions.
Features vector icon labels that remain cleanly visible in both enabled and disabled states.
"""

from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QFrame
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QMouseEvent

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


class StoreToolbar(QFrame):
    """
    Store top toolbar hosting navigation history, active view title, and refresh action.
    """
    back_requested = Signal()
    forward_requested = Signal()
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
        layout.setContentsMargins(12, 4, 14, 4)
        layout.setSpacing(8)

        # 1. Back / Forward Navigation
        self.nav_widget = QWidget(self)
        self.nav_widget.setAttribute(Qt.WA_TranslucentBackground, True)
        self.nav_layout = QHBoxLayout(self.nav_widget)
        self.nav_layout.setContentsMargins(0, 0, 0, 0)
        self.nav_layout.setSpacing(4)

        self.btn_back = self._create_icon_btn("chevron_left" if "chevron_left" in SvgIconHelper.SVGS else "arrow_left", _("Back"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        self.nav_layout.addWidget(self.btn_back)

        self.btn_forward = self._create_icon_btn("chevron_right" if "chevron_right" in SvgIconHelper.SVGS else "arrow_right", _("Forward"))
        self.btn_forward.clicked.connect(self.forward_requested.emit)
        self.nav_layout.addWidget(self.btn_forward)

        layout.addWidget(self.nav_widget)

        # 2. View Title
        self.title_lbl = QLabel(_("Discover"), self)
        self.title_lbl.setObjectName("storeTitleLabel")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl)

        layout.addStretch(1)

        # 3. Refresh Button
        self.btn_refresh = self._create_icon_btn("refresh", _("Refresh Catalog"))
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        layout.addWidget(self.btn_refresh)

    def _get_window_handler(self):
        curr = self.parentWidget()
        while curr:
            if hasattr(curr, "titlebar") and curr.titlebar:
                return curr.titlebar
            if hasattr(curr, "_window_handler") and curr._window_handler:
                return curr._window_handler
            if hasattr(curr, "start_window_drag"):
                return curr
            curr = curr.parentWidget()
        return None

    def mousePressEvent(self, event: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_mouse_press"):
            wh.handle_titlebar_mouse_press(event)
            event.accept()
            return
        elif hasattr(self.window(), "start_window_drag"):
            self.window().start_window_drag(event)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_mouse_move"):
            wh.handle_titlebar_mouse_move(event)
            event.accept()
            return
        elif hasattr(self.window(), "start_window_drag"):
            self.window().start_window_drag(event)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_mouse_release"):
            wh.handle_titlebar_mouse_release(event)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_double_click"):
            wh.handle_titlebar_double_click(event)
            event.accept()
            return
        top_win = self.window()
        if hasattr(top_win, "_toggle_maximize"):
            top_win._toggle_maximize()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def attach_to_titlebar(self, titlebar):
        """Attaches StoreToolbar navigation, title, and refresh buttons directly into host titlebar."""
        if hasattr(titlebar, "setup_store_header"):
            titlebar.setup_store_header(self.nav_widget, self.title_lbl, self.btn_refresh)

    def _create_icon_btn(self, icon_name: str, tooltip: str) -> QPushButton:
        btn = QPushButton(self)
        btn.setObjectName("storeToolbarBtn")
        btn.setFixedSize(28, 28)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setProperty("icon_name", icon_name)

        btn_layout = QHBoxLayout(btn)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setAlignment(Qt.AlignCenter)

        icon_lbl = QLabel(btn)
        icon_lbl.setObjectName("toolbarBtnIcon")
        icon_lbl.setFixedSize(14, 14)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        icon_lbl.setStyleSheet("background: transparent; border: none;")
        btn_layout.addWidget(icon_lbl)
        btn.icon_lbl = icon_lbl

        return btn

    def set_title(self, title: str):
        self._is_discover_title = (title == "Discover" or title == _("Discover"))
        self.title_lbl.setText(title)

    def retranslate_ui(self):
        self.btn_back.setToolTip(_("Back"))
        self.btn_forward.setToolTip(_("Forward"))
        self.btn_refresh.setToolTip(_("Refresh Catalog"))
        if getattr(self, "_is_discover_title", True):
            self.title_lbl.setText(_("Discover"))

    def set_nav_state(self, can_back: bool, can_forward: bool):
        self.btn_back.setEnabled(can_back)
        self.btn_forward.setEnabled(can_forward)
        self._update_btn_icons()

    def _update_btn_icons(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        normal_col = "#334155" if is_light else "#e2e8f0"
        disabled_col = "rgba(100, 116, 139, 0.45)" if is_light else "rgba(255, 255, 255, 0.35)"

        for btn in (self.btn_back, self.btn_forward, self.btn_refresh):
            iname = btn.property("icon_name") or "settings"
            col = normal_col if btn.isEnabled() else disabled_col
            if hasattr(btn, "icon_lbl"):
                btn.icon_lbl.setPixmap(SvgIconHelper.pixmap(iname, col, 15))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        tb_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.02)"
        tb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        btn_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
        btn_border = "rgba(0, 0, 0, 0.09)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_hover_bg = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.20)"
        btn_hover_border = "rgba(0, 0, 0, 0.20)" if is_light else "rgba(255, 255, 255, 0.35)"
        btn_disabled_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.02)"
        btn_disabled_border = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.05)"
        title_col = "#0f172a" if is_light else "#ffffff"

        btn_style = f"""
            QPushButton#storeToolbarBtn, QPushButton {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#storeToolbarBtn:hover, QPushButton:hover {{
                background: {btn_hover_bg};
                border-color: {btn_hover_border};
            }}
            QPushButton#storeToolbarBtn:pressed, QPushButton:pressed {{
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }}
            QPushButton#storeToolbarBtn:disabled, QPushButton:disabled {{
                background: {btn_disabled_bg};
                border: 1px solid {btn_disabled_border};
            }}
        """

        for btn in (self.btn_back, self.btn_forward, self.btn_refresh):
            btn.setStyleSheet(btn_style)

        self.setStyleSheet(f"""
            QFrame#storeToolbar {{
                background: {tb_bg};
                border-bottom: 1px solid {tb_border};
            }}
            QLabel#storeTitleLabel {{
                font-size: 14px;
                font-weight: 700;
                color: {title_col};
                margin-left: 6px;
            }}
        """)

        self._update_btn_icons()

