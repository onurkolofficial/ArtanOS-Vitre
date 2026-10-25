# -*- coding: utf-8 -*-
"""
Vitre UI - VitreSpinBox & VitreDoubleSpinBox (Modern Frosted Glass Stepper Controls)
Features:
  - Frosted translucent glassmorphism background matching VitreInput & VitreCard
  - Theme-aware accent glow on focus ring
  - Configurable leading zeros (e.g. 2 digits for '07', '00' in time/clock pickers)
  - Configurable button stepper visibility (show_buttons=True/False)
  - Full theme reactivity via VitreTheme subscription and apply_palette
  - 100% drop-in subclass of QSpinBox / QDoubleSpinBox with VitreElementMixin
"""

from typing import Optional, Union
from PySide6.QtWidgets import QSpinBox, QDoubleSpinBox, QWidget
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QCursor

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin


class VitreSpinBox(QSpinBox, VitreElementMixin):
    """
    Modern frosted glass integer stepper control for Artan Linux native apps.
    Supports unique ID registration and querying via VitreSpinBox.getId("element_id").
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        min_val: int = 0,
        max_val: int = 100,
        value: Optional[int] = None,
        step: int = 1,
        leading_zeros: int = 0,
        show_buttons: bool = True,
        theme=None,
        radius: float = 8.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._leading_zeros = int(leading_zeros)
        self._show_buttons = bool(show_buttons)
        self._radius = float(radius)

        self.setRange(min_val, max_val)
        self.setSingleStep(step)
        if value is not None:
            self.setValue(value)

        if not self._show_buttons:
            self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)

        self.setFixedHeight(36)
        self.setCursor(QCursor(Qt.PointingHandCursor if self._show_buttons else Qt.IBeamCursor))

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_leading_zeros(self, count: int):
        """Sets the minimum digits count with zero padding (e.g. 2 for 07)."""
        self._leading_zeros = max(0, int(count))
        self.setValue(self.value())
        self.update()

    def textFromValue(self, val: int) -> str:
        if self._leading_zeros > 0:
            return f"{val:0{self._leading_zeros}d}"
        return super().textFromValue(val)

    def valueFromText(self, text: str) -> int:
        clean = text.strip()
        if self.prefix() and clean.startswith(self.prefix()):
            clean = clean[len(self.prefix()):]
        if self.suffix() and clean.endswith(self.suffix()):
            clean = clean[:-len(self.suffix())]
        try:
            return int(clean)
        except Exception:
            return super().valueFromText(text)

    def set_show_buttons(self, show: bool):
        """Shows or hides the up/down stepper arrows."""
        self._show_buttons = bool(show)
        if self._show_buttons:
            self.setButtonSymbols(QSpinBox.ButtonSymbols.UpDownArrows)
        else:
            self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        accent = palette.accent
        bg = palette.bg_input
        border = palette.border
        text_color = palette.text_primary
        hover_border = palette.border_bright
        hover_bg = palette.bg_surface_hover
        focus_bg = palette.bg_surface_active
        btn_bg = palette.bg_surface_hover if self._show_buttons else "transparent"
        btn_hover = palette.bg_surface_active if self._show_buttons else "transparent"

        button_css = ""
        if not self._show_buttons:
            button_css = """
                QSpinBox::up-button, QSpinBox::down-button {
                    width: 0px;
                    height: 0px;
                    border: none;
                }
            """
        else:
            button_css = f"""
                QSpinBox::up-button {{
                    subcontrol-origin: border;
                    subcontrol-position: top right;
                    width: 22px;
                    border-top-right-radius: {int(self._radius)}px;
                    border-left: 1px solid {border};
                    background: {btn_bg};
                }}
                QSpinBox::up-button:hover {{
                    background: {btn_hover};
                }}
                QSpinBox::down-button {{
                    subcontrol-origin: border;
                    subcontrol-position: bottom right;
                    width: 22px;
                    border-bottom-right-radius: {int(self._radius)}px;
                    border-left: 1px solid {border};
                    background: {btn_bg};
                }}
                QSpinBox::down-button:hover {{
                    background: {btn_hover};
                }}
                QSpinBox::up-arrow, QSpinBox::down-arrow {{
                    width: 8px;
                    height: 8px;
                }}
            """

        self.setStyleSheet(f"""
            QSpinBox {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {int(self._radius)}px;
                color: {text_color};
                padding: 4px 8px;
                font-size: 13px;
                selection-background-color: {Colors.rgba(accent, 0.35)};
                selection-color: {text_color};
            }}
            QSpinBox:hover {{
                border: 1px solid {hover_border};
                background-color: {hover_bg};
            }}
            QSpinBox:focus {{
                border: 1.5px solid {accent};
                background-color: {focus_bg};
            }}
            QSpinBox:disabled {{
                background-color: {palette.translucent(palette.bg_base, 0.4)};
                border: 1px solid {palette.border};
                color: {palette.text_muted};
            }}
            {button_css}
        """)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


class VitreDoubleSpinBox(QDoubleSpinBox, VitreElementMixin):
    """
    Modern frosted glass floating-point stepper control for Artan Linux native apps.
    Supports unique ID registration and querying via VitreDoubleSpinBox.getId("element_id").
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        min_val: float = 0.0,
        max_val: float = 100.0,
        value: Optional[float] = None,
        step: float = 1.0,
        decimals: int = 2,
        show_buttons: bool = True,
        theme=None,
        radius: float = 8.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._show_buttons = bool(show_buttons)
        self._radius = float(radius)

        self.setRange(min_val, max_val)
        self.setSingleStep(step)
        self.setDecimals(decimals)
        if value is not None:
            self.setValue(value)

        if not self._show_buttons:
            self.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)

        self.setFixedHeight(36)
        self.setCursor(QCursor(Qt.PointingHandCursor if self._show_buttons else Qt.IBeamCursor))

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        accent = palette.accent
        bg = palette.bg_input
        border = palette.border
        text_color = palette.text_primary
        hover_border = palette.border_bright
        hover_bg = palette.bg_surface_hover
        focus_bg = palette.bg_surface_active
        btn_bg = palette.bg_surface_hover if self._show_buttons else "transparent"
        btn_hover = palette.bg_surface_active if self._show_buttons else "transparent"

        button_css = ""
        if not self._show_buttons:
            button_css = """
                QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
                    width: 0px;
                    height: 0px;
                    border: none;
                }}
            """
        else:
            button_css = f"""
                QDoubleSpinBox::up-button {{
                    subcontrol-origin: border;
                    subcontrol-position: top right;
                    width: 22px;
                    border-top-right-radius: {int(self._radius)}px;
                    border-left: 1px solid {border};
                    background: {btn_bg};
                }}
                QDoubleSpinBox::up-button:hover {{
                    background: {btn_hover};
                }}
                QDoubleSpinBox::down-button {{
                    subcontrol-origin: border;
                    subcontrol-position: bottom right;
                    width: 22px;
                    border-bottom-right-radius: {int(self._radius)}px;
                    border-left: 1px solid {border};
                    background: {btn_bg};
                }}
                QDoubleSpinBox::down-button:hover {{
                    background: {btn_hover};
                }}
            """

        self.setStyleSheet(f"""
            QDoubleSpinBox {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {int(self._radius)}px;
                color: {text_color};
                padding: 4px 8px;
                font-size: 13px;
                selection-background-color: {Colors.rgba(accent, 0.35)};
                selection-color: {text_color};
            }}
            QDoubleSpinBox:hover {{
                border: 1px solid {hover_border};
                background-color: {hover_bg};
            }}
            QDoubleSpinBox:focus {{
                border: 1.5px solid {accent};
                background-color: {focus_bg};
            }}
            QDoubleSpinBox:disabled {{
                background-color: {palette.translucent(palette.bg_base, 0.4)};
                border: 1px solid {palette.border};
                color: {palette.text_muted};
            }}
            {button_css}
        """)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreSpinBox", "VitreDoubleSpinBox"]
