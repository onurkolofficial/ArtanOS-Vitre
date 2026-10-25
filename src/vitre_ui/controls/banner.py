# -*- coding: utf-8 -*-
"""
Vitre UI - VitreBanner (Modern Frosted Glass In-App Alert / Status Banner)
Features:
  - Frosted translucent glassmorphism background with vibrant gradient accents
  - Standard severity variants: 'info', 'success', 'warning', 'danger'
  - Leading vector icon or emoji display
  - Title and subtitle / body text with word wrap
  - Trailing action buttons row and optional close / dismiss button
  - Full theme reactivity via VitreTheme subscription and apply_palette
  - 100% drop-in subclass of QFrame with VitreElementMixin
"""

from typing import Optional, Union, Callable
from PySide6.QtWidgets import QFrame, QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout, QSizePolicy
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QFont, QCursor

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.button import VitreButton


class VitreBanner(QFrame, VitreElementMixin):
    """
    Modern in-app alert banner for status messages, alarms, active tasks, or warnings.
    Supports unique ID registration and querying via VitreBanner.getId("element_id").
    """

    dismissed = Signal()

    def __init__(
        self,
        title: str = "",
        message: str = "",
        variant: str = "info",
        icon: Optional[str] = None,
        closable: bool = True,
        parent: Optional[QWidget] = None,
        theme=None,
        radius: float = 10.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._title = title
        self._message = message
        self._variant = variant.lower()
        self._icon_str = icon
        self._closable = closable
        self._radius = float(radius)

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _init_ui(self):
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(12, 10, 12, 10)
        self.main_layout.setSpacing(10)

        # 1. Leading Icon
        self.lbl_icon = QLabel(self)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setStyleSheet("background: transparent; font-size: 20px;")
        self.main_layout.addWidget(self.lbl_icon, 0, Qt.AlignVCenter)

        # 2. Text Box
        self.text_box = QVBoxLayout()
        self.text_box.setSpacing(2)

        self.lbl_title = QLabel(self._title, self)
        self.lbl_title.setStyleSheet("font-size: 13.5px; font-weight: 800; background: transparent;")
        self.text_box.addWidget(self.lbl_title)

        self.lbl_message = QLabel(self._message, self)
        self.lbl_message.setWordWrap(True)
        self.lbl_message.setStyleSheet("font-size: 11.5px; background: transparent;")
        self.text_box.addWidget(self.lbl_message)

        self.main_layout.addLayout(self.text_box, 1)

        # 3. Actions Row
        self.actions_layout = QHBoxLayout()
        self.actions_layout.setSpacing(8)
        self.main_layout.addLayout(self.actions_layout, 0)

        # 4. Optional Dismiss Button
        self.btn_close = None
        if self._closable:
            self.btn_close = QPushButton(self)
            self.btn_close.setFixedSize(24, 24)
            self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 11))
            self.btn_close.setIconSize(QSize(11, 11))
            self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
            self.btn_close.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    border: none;
                    border-radius: 12px;
                }
                QPushButton:hover {
                    background: rgba(255, 255, 255, 0.20);
                }
            """)
            self.btn_close.clicked.connect(self._on_dismiss)
            self.main_layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self._refresh_content()

    def set_title(self, title: str):
        self._title = title
        self.lbl_title.setText(title)
        self.lbl_title.setVisible(bool(title))

    def set_message(self, message: str):
        self._message = message
        self.lbl_message.setText(message)
        self.lbl_message.setVisible(bool(message))

    def set_icon(self, icon_or_emoji: Optional[str]):
        self._icon_str = icon_or_emoji
        self._refresh_icon()

    def set_variant(self, variant: str):
        self._variant = variant.lower()
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def add_action_button(self, text: str, callback: Callable[[], None], variant: str = "secondary") -> VitreButton:
        """Adds an actionable button to the trailing side of the banner."""
        btn = VitreButton(text, parent=self, variant=variant, size="sm")
        btn.clicked.connect(callback)
        self.actions_layout.addWidget(btn)
        return btn

    def _on_dismiss(self):
        self.hide()
        self.dismissed.emit()

    def _refresh_icon(self):
        if not self._icon_str:
            # Default icon based on variant
            defaults = {
                "danger": "🚨",
                "success": "✅",
                "warning": "⚠️",
                "info": "ℹ️"
            }
            self.lbl_icon.setText(defaults.get(self._variant, "ℹ️"))
            self.lbl_icon.setPixmap(SvgIconHelper.pixmap("", "#ffffff", 0))
            return

        if len(self._icon_str) <= 3:  # Emoji string
            self.lbl_icon.setText(self._icon_str)
            self.lbl_icon.setPixmap(SvgIconHelper.pixmap("", "#ffffff", 0))
        else:
            # SVG Icon name
            pm = SvgIconHelper.pixmap(self._icon_str, "#ffffff", 20)
            if not pm.isNull():
                self.lbl_icon.setPixmap(pm)
                self.lbl_icon.setText("")
            else:
                self.lbl_icon.setText(self._icon_str)

    def _refresh_content(self):
        self.lbl_title.setText(self._title)
        self.lbl_title.setVisible(bool(self._title))
        self.lbl_message.setText(self._message)
        self.lbl_message.setVisible(bool(self._message))
        self._refresh_icon()

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        var = self._variant

        if var == "danger":
            bg_css = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b91c1c, stop:1 #dc2626)"
            border_css = "#ef4444"
            title_col = "#ffffff"
            msg_col = "#fecaca"
        elif var == "success":
            bg_css = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10b981)"
            border_css = "#34d399"
            title_col = "#ffffff"
            msg_col = "#d1fae5"
        elif var == "warning":
            bg_css = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #d97706, stop:1 #f59e0b)"
            border_css = "#fbbf24"
            title_col = "#0f172a"
            msg_col = "#451a03"
        else:  # 'info' default
            bg_css = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9)"
            border_css = "#38bdf8"
            title_col = "#ffffff"
            msg_col = "#e0f2fe"

        self.setStyleSheet(f"""
            QFrame {{
                background: {bg_css};
                border: 1px solid {border_css};
                border-radius: {int(self._radius)}px;
            }}
        """)
        self.lbl_title.setStyleSheet(f"font-size: 13.5px; font-weight: 800; color: {title_col}; background: transparent;")
        self.lbl_message.setStyleSheet(f"font-size: 11.5px; color: {msg_col}; background: transparent;")
        self._refresh_icon()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreBanner"]
