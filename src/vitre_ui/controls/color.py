# -*- coding: utf-8 -*-
"""
Vitre Desktop Environment - VitreColorButton (Modern Color Swatch & Picker Button)
Features:
  - Frosted glass button displaying a rich rounded color swatch and hex code
  - Built-in integration with VitreColorDialog
  - Full theme reactivity (adapts border and contrast based on light/dark mode)
  - Signals: color_changed(str), color_changed_qcolor(QColor)
"""

from typing import Optional, Union
from PySide6.QtWidgets import QPushButton, QWidget, QHBoxLayout, QLabel, QFrame
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.dialogs.dialog import VitreColorDialog


class VitreColorButton(QPushButton, VitreElementMixin):
    """
    Modern color swatch button for settings and palette selection.
    Clicking it opens VitreColorDialog to select a new color.
    """
    color_changed = Signal(str)            # Emits hex code (e.g. "#38bdf8")
    color_changed_qcolor = Signal(QColor)  # Emits QColor instance

    def __init__(
        self,
        initial_color: Union[str, QColor] = "#38bdf8",
        parent: Optional[QWidget] = None,
        title: str = "",
        show_hex: bool = True,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.setObjectName("vitreColorButton")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFixedHeight(32)

        self._title = title or _("Select Color")
        self._show_hex = show_hex
        self._color = self._normalize_color(initial_color)

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        self.clicked.connect(self._on_clicked)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _normalize_color(self, val: Union[str, QColor]) -> QColor:
        if isinstance(val, QColor):
            return val if val.isValid() else QColor("#38bdf8")
        if isinstance(val, str) and val:
            c = QColor(val)
            return c if c.isValid() else QColor("#38bdf8")
        return QColor("#38bdf8")

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 8, 4)
        layout.setSpacing(8)

        # Color swatch rectangle
        self.swatch = QFrame(self)
        self.swatch.setFixedSize(22, 22)
        layout.addWidget(self.swatch)

        # Hex label
        self.lbl_hex = QLabel(self)
        self.lbl_hex.setFont(QFont("JetBrains Mono", 10))
        layout.addWidget(self.lbl_hex)

        self._update_swatch()

    def _update_swatch(self):
        hex_str = self._color.name().upper()
        self.lbl_hex.setText(hex_str if self._show_hex else "")
        self.lbl_hex.setVisible(self._show_hex)
        self.swatch.setStyleSheet(f"""
            QFrame {{
                background-color: {hex_str};
                border: 1px solid rgba(255, 255, 255, 0.25);
                border-radius: 4px;
            }}
        """)

    @property
    def color(self) -> str:
        return self.get_color()

    @color.setter
    def color(self, value: Union[str, QColor]):
        self.set_color(value)

    @property
    def label(self) -> QLabel:
        return self.lbl_hex

    def set_color(self, color: Union[str, QColor]):
        new_c = self._normalize_color(color)
        if new_c != self._color:
            self._color = new_c
            self._update_swatch()
            self.color_changed.emit(self._color.name())
            self.color_changed_qcolor.emit(self._color)

    def get_color(self) -> str:
        return self._color.name()

    def get_qcolor(self) -> QColor:
        return self._color

    def _on_clicked(self):
        host = self.window()
        theme = getattr(host, "theme", None) if host else None
        dlg = VitreColorDialog(
            initial_color=self._color,
            parent=host or self,
            title=self._title,
            theme=theme
        )
        if dlg.exec():
            selected = dlg.selected_color()
            if selected and selected.isValid():
                self.set_color(selected)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        is_dark = getattr(palette, "is_dark", True)
        if callable(is_dark):
            is_dark = is_dark()

        bg = palette.bg_surface
        border = palette.border
        text_pri = palette.text_primary

        self.setStyleSheet(f"""
            QPushButton#vitreColorButton {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 0 4px;
            }}
            QPushButton#vitreColorButton:hover {{
                background: {palette.bg_surface_hover};
                border: 1px solid {palette.border_bright};
            }}
            QPushButton#vitreColorButton:pressed {{
                background: {palette.bg_surface_active};
            }}
        """)
        self.lbl_hex.setStyleSheet(f"color: {text_pri}; background: transparent; border: none;")


__all__ = ["VitreColorButton"]
