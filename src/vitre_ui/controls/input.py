"""
Vitre Desktop Environment - VitreInput & VitreSearchInput (Modern Frosted Glass Input)
Features:
  - Frosted translucent glassmorphism background matching Windows 11 Acrylic / macOS
  - Rounded corners (8px radius) with fine glass hairline border
  - Dynamic accent glow focus ring (theme-reactive)
  - Leading & trailing vector icon slots (e.g. search magnifying glass, clear button)
  - Validation error state with red alert border and tooltip
  - 100% drop-in subclass of QLineEdit
"""

from typing import Optional, Union
from PySide6.QtWidgets import QLineEdit, QWidget, QToolButton
from PySide6.QtCore import Qt, QRectF, QSize, Signal
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QIcon, QCursor, QAction

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette, ThemeMode
from src.vitre_ui.core.element import VitreElementMixin


def _parse_rgba(val: Union[str, QColor], fallback: str = "rgba(255,255,255,0.1)") -> QColor:
    """Parses color using centralized Colors engine."""
    if not val:
        return Colors.to_qcolor(fallback)
    return Colors.to_qcolor(val)


class VitreInput(QLineEdit, VitreElementMixin):
    """
    Modern theme-reactive frosted glass text field.
    Supports unique ID registration and querying via VitreInput.getId("element_id").
    """

    def __init__(
        self,
        placeholder: str = "",
        text: str = "",
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        clear_button: bool = True,
        **kwargs,
    ):
        super().__init__(text, parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._leading_icon_name: Optional[str] = None
        self._leading_action: Optional[QAction] = None
        self._has_error: bool = False
        self._error_msg: str = ""
        self._radius: float = 8.0

        if placeholder:
            self.setPlaceholderText(placeholder)

        self.setFixedHeight(36)
        self.setClearButtonEnabled(bool(clear_button))

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_radius(self, radius: float):
        self._radius = float(radius)
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def set_error(self, has_error: bool, message: str = ""):
        """Sets or clears input validation error highlight."""
        self._has_error = bool(has_error)
        self._error_msg = message
        if message:
            self.setToolTip(message)
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def set_leading_icon(self, icon_or_name: Union[str, QIcon], size: int = 16):
        """Adds a crisp vector leading icon (e.g. 'search', 'folder', 'lock')."""
        if self._leading_action:
            self.removeAction(self._leading_action)
            self._leading_action = None

        if isinstance(icon_or_name, str):
            self._leading_icon_name = icon_or_name
            pal = getattr(self, "_palette", VitreTheme.current())
            color = pal.text_secondary
            try:
                icon = SvgIconHelper.icon(icon_or_name, color, size)
            except Exception:
                icon = None
        else:
            icon = icon_or_name

        if icon and not icon.isNull():
            self._leading_action = self.addAction(icon, QLineEdit.ActionPosition.LeadingPosition)

    def _refresh_style(self):
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def apply_palette(self, palette: VitrePalette):
        """Applies theme tokens to input field and its icons."""
        self._palette = palette
        accent = palette.accent
        bg = palette.bg_input
        border = palette.border
        text_color = palette.text_primary
        selection_bg = Colors.rgba(palette.accent, 0.35)
        hover_border = palette.border_bright
        hover_bg = palette.bg_surface_hover
        focus_bg = palette.bg_surface_active

        if self._has_error:
            focus_border = palette.danger
            normal_border = palette.danger
        else:
            focus_border = accent
            normal_border = border

        if self._leading_action and self._leading_icon_name:
            icon = SvgIconHelper.icon(self._leading_icon_name, palette.text_secondary, 16)
            if icon:
                self._leading_action.setIcon(icon)

        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {bg};
                border: 1px solid {normal_border};
                border-radius: {int(self._radius)}px;
                color: {text_color};
                padding: 4px 12px;
                font-size: 13px;
                selection-background-color: {selection_bg};
                selection-color: {text_color};
            }}
            QLineEdit:hover {{
                border: 1px solid {hover_border};
                background-color: {hover_bg};
            }}
            QLineEdit:focus {{
                border: 1.5px solid {focus_border};
                background-color: {focus_bg};
            }}
            QLineEdit:disabled {{
                background-color: {palette.translucent(palette.bg_base, 0.4)};
                border: 1px solid {palette.border};
                color: {palette.text_muted};
            }}
        """)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


class VitreSearchInput(VitreInput):
    """
    Dedicated search input with search icon, clear button, and filter styling.
    """

    def __init__(
        self,
        placeholder: str = "Search...",
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(placeholder=placeholder, parent=parent, theme=theme, id=id, **kwargs)
        self.set_radius(18.0)  # Pill search bar style
        self.set_leading_icon("search", size=15)
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        is_light = (getattr(palette, "mode", None) == ThemeMode.LIGHT)
        bg = "rgba(255, 255, 255, 0.45)" if is_light else "rgba(255, 255, 255, 0.08)"
        hover_bg = "rgba(255, 255, 255, 0.60)" if is_light else "rgba(255, 255, 255, 0.12)"
        focus_bg = "rgba(255, 255, 255, 0.75)" if is_light else "rgba(255, 255, 255, 0.15)"
        border = palette.border if is_light else "rgba(255, 255, 255, 0.10)"
        text_col = palette.text_primary

        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {int(self._radius)}px;
                color: {text_col};
                padding: 4px 14px 4px 10px;
                font-size: 13px;
                selection-background-color: {Colors.rgba(palette.accent, 0.35)};
                selection-color: {text_col};
            }}
            QLineEdit:hover {{
                border: 1px solid {palette.border_bright};
                background-color: {hover_bg};
            }}
            QLineEdit:focus {{
                border: 1.5px solid {palette.accent};
                background-color: {focus_bg};
            }}
            QLineEdit:disabled {{
                background-color: {palette.translucent(palette.bg_base, 0.4)};
                border: 1px solid {palette.border};
                color: {palette.text_muted};
            }}
        """)


__all__ = ["VitreInput", "VitreSearchInput"]
