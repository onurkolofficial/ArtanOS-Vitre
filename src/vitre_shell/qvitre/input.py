"""
Vitre Desktop Environment - QVitreInput & QVitreSearchInput (Modern Frosted Glass Input)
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

from .svgicons import SvgIconHelper


def _parse_rgba(val: Union[str, QColor], fallback: str = "rgba(255,255,255,0.1)") -> QColor:
    if isinstance(val, QColor):
        return val
    if not val:
        return QColor(fallback)
    s = str(val).strip()
    if s.startswith("rgba"):
        try:
            parts = s.replace("rgba(", "").replace(")", "").split(",")
            r = int(float(parts[0].strip()))
            g = int(float(parts[1].strip()))
            b = int(float(parts[2].strip()))
            a_raw = float(parts[3].strip())
            a = int(a_raw * 255 if a_raw <= 1.0 else a_raw)
            return QColor(r, g, b, max(0, min(255, a)))
        except Exception:
            return QColor(fallback)
    if s.startswith("rgb"):
        try:
            parts = s.replace("rgb(", "").replace(")", "").split(",")
            return QColor(int(float(parts[0].strip())), int(float(parts[1].strip())), int(float(parts[2].strip())))
        except Exception:
            return QColor(fallback)
    c = QColor(s)
    return c if c.isValid() else QColor(fallback)


class QVitreInput(QLineEdit):
    """
    Modern theme-reactive frosted glass text field.
    """

    def __init__(self, placeholder: str = "", text: str = "", parent: Optional[QWidget] = None, theme=None):
        super().__init__(text, parent)
        self.theme = theme
        self._leading_icon_name: Optional[str] = None
        self._leading_action: Optional[QAction] = None
        self._has_error: bool = False
        self._error_msg: str = ""
        self._radius: float = 8.0

        if placeholder:
            self.setPlaceholderText(placeholder)

        self.setFixedHeight(36)
        self.setClearButtonEnabled(True)

        self._refresh_style()

    def set_radius(self, radius: float):
        self._radius = float(radius)
        self._refresh_style()

    def set_error(self, has_error: bool, message: str = ""):
        """Sets or clears input validation error highlight."""
        self._has_error = bool(has_error)
        self._error_msg = message
        if message:
            self.setToolTip(message)
        self._refresh_style()

    def set_leading_icon(self, icon_or_name: Union[str, QIcon], size: int = 16):
        """Adds a crisp vector leading icon (e.g. 'search', 'folder', 'lock')."""
        if self._leading_action:
            self.removeAction(self._leading_action)
            self._leading_action = None

        if isinstance(icon_or_name, str):
            self._leading_icon_name = icon_or_name
            color = "#a1a1aa" if self._is_dark() else "#71717a"
            try:
                icon = SvgIconHelper.icon(icon_or_name, color, size)
            except Exception:
                icon = None
        else:
            icon = icon_or_name

        if icon and not icon.isNull():
            self._leading_action = self.addAction(icon, QLineEdit.ActionPosition.LeadingPosition)

    def _get_theme(self):
        if self.theme:
            return self.theme
        win = self.window()
        if win and hasattr(win, "theme") and win.theme:
            return win.theme
        try:
            from src.vitre_shell.core.config import config
            from src.vitre_shell.theme import Theme
            return Theme(config)
        except Exception:
            return None

    def _is_dark(self) -> bool:
        t = self._get_theme()
        if t and hasattr(t, "is_dark"):
            return bool(t.is_dark)
        if t and hasattr(t, "mode"):
            return t.mode == "dark"
        return True

    def _get_accent(self) -> str:
        t = self._get_theme()
        if t and hasattr(t, "accent"):
            return str(t.accent)
        return "#3b82f6"

    def _refresh_style(self):
        is_dark = self._is_dark()
        accent = self._get_accent()

        if is_dark:
            bg = "rgba(255, 255, 255, 0.07)"
            border = "rgba(255, 255, 255, 0.12)"
            text_color = "#ffffff"
            placeholder_color = "rgba(255, 255, 255, 0.45)"
            selection_bg = "rgba(59, 130, 246, 0.40)"
        else:
            bg = "rgba(0, 0, 0, 0.04)"
            border = "rgba(0, 0, 0, 0.10)"
            text_color = "#18181b"
            placeholder_color = "rgba(0, 0, 0, 0.45)"
            selection_bg = "rgba(59, 130, 246, 0.30)"

        if self._has_error:
            focus_border = "#ef4444"
            focus_glow = "rgba(239, 68, 68, 0.25)"
            normal_border = "#ef4444"
        else:
            focus_border = accent
            focus_glow = "rgba(59, 130, 246, 0.25)"
            normal_border = border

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
                border: 1px solid rgba(255, 255, 255, 0.24) if {str(is_dark).lower()} else rgba(0, 0, 0, 0.20);
                background-color: rgba(255, 255, 255, 0.09) if {str(is_dark).lower()} else rgba(0, 0, 0, 0.06);
            }}
            QLineEdit:focus {{
                border: 1.5px solid {focus_border};
                background-color: rgba(255, 255, 255, 0.10) if {str(is_dark).lower()} else rgba(0, 0, 0, 0.07);
            }}
            QLineEdit:disabled {{
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.06);
                color: rgba(255, 255, 255, 0.35);
            }}
        """)


class QVitreSearchInput(QVitreInput):
    """
    Dedicated search input with search icon, clear button, and filter styling.
    """

    def __init__(self, placeholder: str = "Search...", parent: Optional[QWidget] = None, theme=None):
        super().__init__(placeholder=placeholder, parent=parent, theme=theme)
        self.set_leading_icon("search", size=15)
        self.set_radius(18.0)  # Pill search bar style


# Aliases
VitreInput = QVitreInput
VitreSearchInput = QVitreSearchInput
