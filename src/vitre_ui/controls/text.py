# -*- coding: utf-8 -*-
"""
Vitre UI - VitreText / VitreText Component (src/vitre_ui/text.py)
Universal typography component for desktop native applications.

Features:
- Semantic color variants: primary, secondary, muted, accent, danger, warning, success, info, inverse
- Modern typography scale: display (28px), title (20px), subtitle (15px), body (13px), caption (11px), small (10px), code (12px)
- Font weights: normal (400), medium (500), semibold (600), bold (700)
- Theme synchronization via dynamic 'theme.<NAME>' access and VitreTheme listeners
- Automatic DPI-aware sizing, font metric integration, and word-wrap support
"""

from typing import Optional, Union, Dict
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import QLabel, QWidget, QSizePolicy

from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.element import VitreElementMixin


# Typography Scale Presets (Pixel Sizes)
TYPOGRAPHY_SIZES: Dict[str, int] = {
    "display": 28,     # Hero / Window prominent metrics
    "title": 20,       # Window / Section main headers
    "subtitle": 15,    # Subheadings & card titles
    "body": 13,        # Standard interface body text
    "caption": 11,     # Secondary descriptions & captions
    "small": 10,       # Microcopy, badges, timestamps
    "code": 12,        # Monospace numeric & code fragments
}

# Standard Font Weights
FONT_WEIGHTS: Dict[str, QFont.Weight] = {
    "normal": QFont.Weight.Normal,
    "regular": QFont.Weight.Normal,
    "medium": QFont.Weight.Medium,
    "semibold": QFont.Weight.DemiBold,
    "bold": QFont.Weight.Bold,
}

FONT_WEIGHT_NUMBERS: Dict[str, int] = {
    "normal": 400,
    "regular": 400,
    "medium": 500,
    "semibold": 600,
    "bold": 700,
}


class VitreText(QLabel, VitreElementMixin):
    """
    Vitre UI Standard Typography Label Component.
    Renders text with semantic variants, typography scales, and live theme synchronization.
    Supports unique ID registration and querying via VitreText.getId("element_id").
    """

    def __init__(
        self,
        text: str = "",
        parent: Optional[QWidget] = None,
        variant: str = "primary",
        size: Union[str, int] = "body",
        weight: Union[str, int] = "normal",
        align: Optional[Union[Qt.AlignmentFlag, str]] = None,
        wrap: bool = False,
        color: Optional[Union[str, QColor]] = None,
        is_dark: Optional[bool] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(text, parent)
        self.init_element(id or kwargs.pop("id", None))
        if not self._id:
            import builtins
            self.setObjectName(f"vitreText_{builtins.id(self)}")
        self.setTextFormat(Qt.PlainText)

        self._variant = variant.lower() if isinstance(variant, str) else "primary"
        self._size_prop = size
        self._weight_prop = weight
        self._custom_color = color
        self._wrap = bool(wrap)
        self._is_dark = is_dark

        if wrap:
            self.setWordWrap(True)
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

        if align is not None:
            self.set_align(align)
        else:
            self.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        # Apply initial theme & palette tokens
        if is_dark is not None:
            self.apply_palette(VitreTheme.palette(is_dark=is_dark))
        else:
            self.apply_palette(VitreTheme.current())

        # Register live theme subscription
        VitreTheme.subscribe(self.apply_palette)
        self.destroyed.connect(self._on_destroyed)

    def _on_destroyed(self):
        """Removes subscription when the Qt widget is deleted."""
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    # -------------------------------------------------------------------------
    # Getters & Setters
    # -------------------------------------------------------------------------
    @property
    def variant(self) -> str:
        return self._variant

    def set_variant(self, variant: str):
        """Sets semantic variant: primary, secondary, muted, accent, danger, warning, success, info, inverse."""
        self._variant = str(variant).lower()
        self._update_appearance()

    @property
    def size_prop(self) -> Union[str, int]:
        return self._size_prop

    def set_size(self, size: Union[str, int]):
        """Sets typography scale: display, title, subtitle, body, caption, small, code, or exact pixel int."""
        self._size_prop = size
        self._update_appearance()

    @property
    def weight_prop(self) -> Union[str, int]:
        return self._weight_prop

    def set_weight(self, weight: Union[str, int]):
        """Sets font weight: normal, medium, semibold, bold, or integer (400, 500, 600, 700)."""
        self._weight_prop = weight
        self._update_appearance()

    def set_custom_color(self, color: Optional[Union[str, QColor]]):
        """Overrides semantic variant color with an explicit color (hex, rgba, or QColor)."""
        self._custom_color = color
        self._update_appearance()

    def set_color(self, color: Optional[Union[str, QColor]]):
        """Alias for set_custom_color."""
        self.set_custom_color(color)

    def set_wrap(self, wrap: bool):
        """Toggles word wrap and updates size policy."""
        self._wrap = bool(wrap)
        self.setWordWrap(self._wrap)
        if self._wrap:
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.updateGeometry()

    def set_align(self, align: Union[Qt.AlignmentFlag, str]):
        """Sets label alignment via Qt flag or shorthand string (left, center, right, justify)."""
        if isinstance(align, str):
            align_str = align.lower().strip()
            if align_str == "center":
                self.setAlignment(Qt.AlignCenter)
            elif align_str in ("right", "end"):
                self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            elif align_str == "justify":
                self.setAlignment(Qt.AlignJustify | Qt.AlignVCenter)
            elif align_str == "top":
                self.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            elif align_str == "bottom":
                self.setAlignment(Qt.AlignBottom | Qt.AlignLeft)
            else:
                self.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        else:
            self.setAlignment(align)

    # -------------------------------------------------------------------------
    # Theme & Palette Synchronization
    # -------------------------------------------------------------------------
    def apply_palette(self, palette: VitrePalette):
        """Applies active theme palette to this text component."""
        self._palette = palette
        self._is_dark = palette.is_dark
        self._update_appearance()

    def apply_theme(self, is_dark: bool):
        """Manual theme switch helper."""
        self.apply_palette(VitreTheme.palette(is_dark=is_dark))

    def set_theme(self, is_dark: bool):
        """Alias for apply_theme."""
        self.apply_theme(is_dark)

    def _resolve_color(self) -> str:
        """
        Resolves text color using theme.<NAME> semantic tokens or custom color.
        """
        if self._custom_color:
            return Colors.to_rgba(self._custom_color)

        # Uses direct theme.<NAME> property access
        var = self._variant
        if var == "secondary":
            return theme.text_secondary
        elif var == "muted":
            return theme.text_muted
        elif var in ("accent", "brand"):
            return theme.text_accent
        elif var == "danger":
            return theme.text_danger
        elif var == "warning":
            return theme.text_warning
        elif var == "success":
            return theme.text_success
        elif var == "info":
            return theme.text_info
        elif var == "inverse":
            return theme.text_inverse
        else:
            return theme.text_primary

    def _update_appearance(self):
        """Updates QFont, font metrics, and CSS styling."""
        color_str = self._resolve_color()

        # 1. Determine font pixel size
        if isinstance(self._size_prop, int):
            pixel_size = max(6, self._size_prop)
            is_code = False
        else:
            sz_str = str(self._size_prop).lower()
            pixel_size = TYPOGRAPHY_SIZES.get(sz_str, 13)
            is_code = (sz_str == "code")

        # 2. Determine font weight
        if isinstance(self._weight_prop, int):
            weight_num = self._weight_prop
            qweight = QFont.Weight(min(900, max(100, self._weight_prop)))
        else:
            wt_str = str(self._weight_prop).lower()
            qweight = FONT_WEIGHTS.get(wt_str, QFont.Weight.Normal)
            weight_num = FONT_WEIGHT_NUMBERS.get(wt_str, 400)

        # 3. Synchronize native QFont for exact layout metrics and sizeHint
        f = self.font()
        f.setPixelSize(pixel_size)
        f.setWeight(qweight)
        if is_code:
            f.setFamily("Cascadia Code")
        self.setFont(f)

        font_family = "'Cascadia Code', 'Consolas', 'Fira Code', monospace" if is_code else "'Segoe UI', 'Inter', -apple-system, sans-serif"

        # 4. Apply clean stylesheet
        self.setStyleSheet(f"""
            QLabel#{self.objectName()} {{
                color: {color_str};
                font-size: {pixel_size}px;
                font-weight: {weight_num};
                font-family: {font_family};
                background: transparent;
                border: none;
            }}
        """)
        self.updateGeometry()


# Aliases
VitreText = VitreText
VitreLabel = VitreText
VitreLabel = VitreText

__all__ = [
    "VitreText",
    "VitreText",
    "VitreLabel",
    "VitreLabel",
    "TYPOGRAPHY_SIZES",
    "FONT_WEIGHTS",
    "FONT_WEIGHT_NUMBERS",
]
