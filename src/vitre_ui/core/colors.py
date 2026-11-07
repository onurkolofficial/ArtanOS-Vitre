# -*- coding: utf-8 -*-
"""
Vitre UI - Colors & Color Processing Engine (src/vitre_ui/colors.py)
Master design tokens, color space transformations, and opacity helpers.

Features:
- Curated Vitre & ArtanOS color tokens (Accents, Neutral Slates, Statuses)
- Dynamic opacity helper: Colors.rgba(hex_or_rgb, alpha=1.0)
- Conversion utilities: to_qcolor, to_hex, to_rgba, with_alpha
- Manipulation: lighten, darken, blend, is_dark
- Prevents components from performing ad-hoc color parsing / formatting internally
"""

from typing import Union, Tuple, Optional
from PySide6.QtGui import QColor

from src.vitre_ui.constants.colors import (
    COLOR_VITRE_CYAN,
    COLOR_VITRE_CYAN_HOVER,
    COLOR_VITRE_CYAN_ACTIVE,
    COLOR_VITRE_CYAN_DEEP,
    COLOR_VITRE_CYAN_DARK,
    COLOR_VITRE_INDIGO,
    COLOR_VITRE_INDIGO_HOVER,
    COLOR_VITRE_INDIGO_DEEP,
    COLOR_VITRE_VIOLET,
    COLOR_VITRE_VIOLET_DEEP,
    COLOR_SUCCESS,
    COLOR_SUCCESS_HOVER,
    COLOR_SUCCESS_DEEP,
    COLOR_WARNING,
    COLOR_WARNING_HOVER,
    COLOR_WARNING_DEEP,
    COLOR_DANGER,
    COLOR_DANGER_HOVER,
    COLOR_DANGER_DEEP,
    COLOR_INFO,
    COLOR_INFO_HOVER,
    COLOR_SLATE_950,
    COLOR_SLATE_900,
    COLOR_SLATE_850,
    COLOR_SLATE_800,
    COLOR_SLATE_700,
    COLOR_SLATE_600,
    COLOR_SLATE_500,
    COLOR_SLATE_400,
    COLOR_SLATE_300,
    COLOR_SLATE_200,
    COLOR_SLATE_100,
    COLOR_SLATE_50,
    COLOR_WHITE,
    COLOR_BLACK,
    COLOR_TRANSPARENT,
    SHELL_PANEL_BG_DARK,
    SHELL_PANEL_BG_LIGHT,
    SHELL_PANEL_BORDER_DARK,
    SHELL_PANEL_BORDER_LIGHT,
    SHELL_PILL_BG_DARK,
    SHELL_PILL_BG_LIGHT,
    SHELL_PILL_HOVER_DARK,
    SHELL_PILL_HOVER_LIGHT,
    SHELL_PILL_BORDER_DARK,
    SHELL_PILL_BORDER_LIGHT,
    SHELL_DOCK_BG_DARK,
    SHELL_DOCK_BG_LIGHT,
    SHELL_DOCK_APP_HOVER_DARK,
    SHELL_DOCK_APP_HOVER_LIGHT,
    SHELL_DOCK_INDICATOR,
    SHELL_BADGE_BG,
    SHELL_BADGE_TEXT,
    SHELL_FLYOUT_BG_DARK,
    SHELL_FLYOUT_BG_LIGHT,
    SHELL_TEXT_PRIMARY_DARK,
    SHELL_TEXT_PRIMARY_LIGHT,
    SHELL_TEXT_MUTED_DARK,
    SHELL_TEXT_MUTED_LIGHT,
)


class Colors:
    """
    ArtanOS & Vitre UI Master Color Palette and Processing Engine.
    Exposes raw tokens and dynamic converters for hex, rgb, and rgba.
    Delegates master tokens to src.vitre_ui.constants.colors.
    """

    # -------------------------------------------------------------------------
    # Vitre Brand Accents (Sky Blue, Indigo, Violet)
    # -------------------------------------------------------------------------
    VITRE_CYAN = COLOR_VITRE_CYAN          # Vitre Flagship Cyan (Sky 400)
    VITRE_CYAN_HOVER = COLOR_VITRE_CYAN_HOVER    # Sky 300
    VITRE_CYAN_ACTIVE = COLOR_VITRE_CYAN_ACTIVE   # Sky 500
    VITRE_CYAN_DEEP = COLOR_VITRE_CYAN_DEEP     # Sky 600
    VITRE_CYAN_DARK = COLOR_VITRE_CYAN_DARK     # Sky 700

    VITRE_INDIGO = COLOR_VITRE_INDIGO        # Indigo 500
    VITRE_INDIGO_HOVER = COLOR_VITRE_INDIGO_HOVER  # Indigo 400
    VITRE_INDIGO_DEEP = COLOR_VITRE_INDIGO_DEEP   # Indigo 600

    VITRE_VIOLET = COLOR_VITRE_VIOLET        # Violet 500
    VITRE_VIOLET_DEEP = COLOR_VITRE_VIOLET_DEEP   # Violet 600

    # -------------------------------------------------------------------------
    # Status / Functional Colors
    # -------------------------------------------------------------------------
    SUCCESS = COLOR_SUCCESS             # Emerald 500
    SUCCESS_HOVER = COLOR_SUCCESS_HOVER       # Emerald 400
    SUCCESS_DEEP = COLOR_SUCCESS_DEEP        # Emerald 600

    WARNING = COLOR_WARNING             # Amber 500
    WARNING_HOVER = COLOR_WARNING_HOVER       # Amber 400
    WARNING_DEEP = COLOR_WARNING_DEEP        # Amber 600

    DANGER = COLOR_DANGER              # Rose 500
    DANGER_HOVER = COLOR_DANGER_HOVER        # Rose 400
    DANGER_DEEP = COLOR_DANGER_DEEP         # Rose 600

    INFO = COLOR_INFO                # Sky 500
    INFO_HOVER = COLOR_INFO_HOVER          # Sky 400

    # -------------------------------------------------------------------------
    # Neutral Slate Palette (Dark to Light)
    # -------------------------------------------------------------------------
    SLATE_950 = COLOR_SLATE_950           # Deep Void
    SLATE_900 = COLOR_SLATE_900           # Obsidian Dark
    SLATE_850 = COLOR_SLATE_850           # Midnight Slate
    SLATE_800 = COLOR_SLATE_800           # Deep Surface / Card
    SLATE_700 = COLOR_SLATE_700           # Elevated Element
    SLATE_600 = COLOR_SLATE_600           # Border / Subdued
    SLATE_500 = COLOR_SLATE_500           # Muted Text / Placeholder
    SLATE_400 = COLOR_SLATE_400           # Secondary Text
    SLATE_300 = COLOR_SLATE_300           # Light Border
    SLATE_200 = COLOR_SLATE_200           # Light Surface Active
    SLATE_100 = COLOR_SLATE_100           # Light Surface
    SLATE_50 = COLOR_SLATE_50            # Pure White Tint

    # -------------------------------------------------------------------------
    # Monochromes
    # -------------------------------------------------------------------------
    WHITE = COLOR_WHITE
    BLACK = COLOR_BLACK
    TRANSPARENT = COLOR_TRANSPARENT

    # -------------------------------------------------------------------------
    # Vitre Shell Semantic Tokens
    # -------------------------------------------------------------------------
    SHELL_PANEL_BG_DARK = SHELL_PANEL_BG_DARK
    SHELL_PANEL_BG_LIGHT = SHELL_PANEL_BG_LIGHT
    SHELL_PANEL_BORDER_DARK = SHELL_PANEL_BORDER_DARK
    SHELL_PANEL_BORDER_LIGHT = SHELL_PANEL_BORDER_LIGHT

    SHELL_PILL_BG_DARK = SHELL_PILL_BG_DARK
    SHELL_PILL_BG_LIGHT = SHELL_PILL_BG_LIGHT
    SHELL_PILL_HOVER_DARK = SHELL_PILL_HOVER_DARK
    SHELL_PILL_HOVER_LIGHT = SHELL_PILL_HOVER_LIGHT
    SHELL_PILL_BORDER_DARK = SHELL_PILL_BORDER_DARK
    SHELL_PILL_BORDER_LIGHT = SHELL_PILL_BORDER_LIGHT

    SHELL_DOCK_BG_DARK = SHELL_DOCK_BG_DARK
    SHELL_DOCK_BG_LIGHT = SHELL_DOCK_BG_LIGHT
    SHELL_DOCK_APP_HOVER_DARK = SHELL_DOCK_APP_HOVER_DARK
    SHELL_DOCK_APP_HOVER_LIGHT = SHELL_DOCK_APP_HOVER_LIGHT
    SHELL_DOCK_INDICATOR = SHELL_DOCK_INDICATOR

    SHELL_BADGE_BG = SHELL_BADGE_BG
    SHELL_BADGE_TEXT = SHELL_BADGE_TEXT

    SHELL_FLYOUT_BG_DARK = SHELL_FLYOUT_BG_DARK
    SHELL_FLYOUT_BG_LIGHT = SHELL_FLYOUT_BG_LIGHT

    SHELL_TEXT_PRIMARY_DARK = SHELL_TEXT_PRIMARY_DARK
    SHELL_TEXT_PRIMARY_LIGHT = SHELL_TEXT_PRIMARY_LIGHT
    SHELL_TEXT_MUTED_DARK = SHELL_TEXT_MUTED_DARK
    SHELL_TEXT_MUTED_LIGHT = SHELL_TEXT_MUTED_LIGHT


    # =========================================================================
    # Color Conversion & Opacity Processing
    # =========================================================================

    @classmethod
    def to_qcolor(cls, color: Union[str, QColor], alpha: Optional[float] = None) -> QColor:
        """
        Safely parses any color format (hex, rgb, rgba, color name, or QColor)
        into a valid PySide6 QColor object.
        """
        if isinstance(color, QColor):
            c = QColor(color)
        elif not color or not isinstance(color, str):
            c = QColor("#ffffff")
        else:
            s = color.strip()
            if s.startswith("rgba(") and s.endswith(")"):
                parts = [p.strip() for p in s[5:-1].split(",")]
                if len(parts) == 4:
                    try:
                        r = int(float(parts[0]))
                        g = int(float(parts[1]))
                        b = int(float(parts[2]))
                        a_val = float(parts[3])
                        a = int(a_val * 255) if a_val <= 1.0 else int(a_val)
                        c = QColor(r, g, b, max(0, min(255, a)))
                    except (ValueError, TypeError):
                        c = QColor("#ffffff")
                else:
                    c = QColor("#ffffff")
            elif s.startswith("rgb(") and s.endswith(")"):
                parts = [p.strip() for p in s[4:-1].split(",")]
                if len(parts) == 3:
                    try:
                        r = int(float(parts[0]))
                        g = int(float(parts[1]))
                        b = int(float(parts[2]))
                        c = QColor(r, g, b)
                    except (ValueError, TypeError):
                        c = QColor("#ffffff")
                else:
                    c = QColor("#ffffff")
            else:
                c = QColor(s)
                if not c.isValid():
                    c = QColor("#ffffff")

        if alpha is not None:
            a_int = int(alpha * 255) if alpha <= 1.0 else int(alpha)
            c.setAlpha(max(0, min(255, a_int)))
        return c

    @classmethod
    def to_hex(cls, color: Union[str, QColor], with_alpha: bool = False) -> str:
        """Converts color to hex string (#rrggbb or #rrggbbaa)."""
        c = cls.to_qcolor(color)
        if with_alpha:
            return f"#{c.red():02x}{c.green():02x}{c.blue():02x}{c.alpha():02x}"
        return f"#{c.red():02x}{c.green():02x}{c.blue():02x}"

    @classmethod
    def to_rgba(cls, color: Union[str, QColor], alpha: Optional[float] = None) -> str:
        """
        Converts any color into an rgba(r, g, b, a) CSS string.
        If alpha is provided (0.0 to 1.0), overrides existing alpha.
        """
        c = cls.to_qcolor(color)
        if alpha is not None:
            a_float = max(0.0, min(1.0, float(alpha)))
        else:
            a_float = c.alpha() / 255.0
        return f"rgba({c.red()}, {c.green()}, {c.blue()}, {a_float:.2f})"

    @classmethod
    def rgba(cls, hex_or_r: Union[str, QColor, int], g: Optional[int] = None, b: Optional[int] = None, a: float = 1.0) -> str:
        """
        Flexible opacity & RGBA helper:
        - Colors.rgba("#38bdf8", 0.5) -> "rgba(56, 189, 248, 0.50)"
        - Colors.rgba(56, 189, 248, 0.5) -> "rgba(56, 189, 248, 0.50)"
        - Colors.rgba(qcolor, 0.8) -> "rgba(..., 0.80)"
        """
        if g is not None and b is not None:
            # Component form: r, g, b, a
            r = int(hex_or_r)
            g_val = int(g)
            b_val = int(b)
            a_val = max(0.0, min(1.0, float(a)))
            return f"rgba({r}, {g_val}, {b_val}, {a_val:.2f})"

        # Color string or QColor form with alpha as second argument (passed in 'g' or 'a')
        alpha = g if (g is not None and isinstance(g, (int, float)) and b is None) else a
        return cls.to_rgba(hex_or_r, alpha=float(alpha))

    @classmethod
    def with_alpha(cls, color: Union[str, QColor], alpha: float) -> str:
        """Alias for Colors.rgba(color, alpha). Returns 'rgba(r, g, b, a)'."""
        return cls.rgba(color, alpha)

    @classmethod
    def lighten(cls, color: Union[str, QColor], factor: float = 0.15) -> str:
        """Lightens the color towards white by factor (0.0 to 1.0)."""
        c = cls.to_qcolor(color)
        factor = max(0.0, min(1.0, factor))
        r = int(c.red() + (255 - c.red()) * factor)
        g = int(c.green() + (255 - c.green()) * factor)
        b = int(c.blue() + (255 - c.blue()) * factor)
        a = c.alpha() / 255.0
        return f"rgba({r}, {g}, {b}, {a:.2f})" if a < 1.0 else f"#{r:02x}{g:02x}{b:02x}"

    @classmethod
    def darken(cls, color: Union[str, QColor], factor: float = 0.15) -> str:
        """Darkens the color towards black by factor (0.0 to 1.0)."""
        c = cls.to_qcolor(color)
        factor = max(0.0, min(1.0, factor))
        r = int(c.red() * (1.0 - factor))
        g = int(c.green() * (1.0 - factor))
        b = int(c.blue() * (1.0 - factor))
        a = c.alpha() / 255.0
        return f"rgba({r}, {g}, {b}, {a:.2f})" if a < 1.0 else f"#{r:02x}{g:02x}{b:02x}"

    @classmethod
    def blend(cls, color1: Union[str, QColor], color2: Union[str, QColor], ratio: float = 0.5) -> str:
        """Linearly interpolates between two colors by ratio (0.0 = color1, 1.0 = color2)."""
        c1 = cls.to_qcolor(color1)
        c2 = cls.to_qcolor(color2)
        r = int(c1.red() + (c2.red() - c1.red()) * ratio)
        g = int(c1.green() + (c2.green() - c1.green()) * ratio)
        b = int(c1.blue() + (c2.blue() - c1.blue()) * ratio)
        a = (c1.alpha() + (c2.alpha() - c1.alpha()) * ratio) / 255.0
        return f"rgba({r}, {g}, {b}, {a:.2f})" if a < 1.0 else f"#{r:02x}{g:02x}{b:02x}"

    @classmethod
    def is_dark(cls, color: Union[str, QColor]) -> bool:
        """Determines if a color has low perceived luminance."""
        c = cls.to_qcolor(color)
        # Standard ITU-R BT.601 perceived luminance
        lum = (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) / 255.0
        return lum < 0.5
