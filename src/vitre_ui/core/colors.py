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


class Colors:
    """
    ArtanOS & Vitre UI Master Color Palette and Processing Engine.
    Exposes raw tokens and dynamic converters for hex, rgb, and rgba.
    """

    # -------------------------------------------------------------------------
    # Vitre Brand Accents (Sky Blue, Indigo, Violet)
    # -------------------------------------------------------------------------
    VITRE_CYAN = "#38bdf8"          # Vitre Flagship Cyan (Sky 400)
    VITRE_CYAN_HOVER = "#7dd3fc"    # Sky 300
    VITRE_CYAN_ACTIVE = "#0ea5e9"   # Sky 500
    VITRE_CYAN_DEEP = "#0284c7"     # Sky 600
    VITRE_CYAN_DARK = "#0369a1"     # Sky 700

    VITRE_INDIGO = "#6366f1"        # Indigo 500
    VITRE_INDIGO_HOVER = "#818cf8"  # Indigo 400
    VITRE_INDIGO_DEEP = "#4f46e5"   # Indigo 600

    VITRE_VIOLET = "#8b5cf6"        # Violet 500
    VITRE_VIOLET_DEEP = "#7c3aed"   # Violet 600

    # -------------------------------------------------------------------------
    # Status / Functional Colors
    # -------------------------------------------------------------------------
    SUCCESS = "#10b981"             # Emerald 500
    SUCCESS_HOVER = "#34d399"       # Emerald 400
    SUCCESS_DEEP = "#059669"        # Emerald 600

    WARNING = "#f59e0b"             # Amber 500
    WARNING_HOVER = "#fbbf24"       # Amber 400
    WARNING_DEEP = "#d97706"        # Amber 600

    DANGER = "#ef4444"              # Rose 500
    DANGER_HOVER = "#f87171"        # Rose 400
    DANGER_DEEP = "#dc2626"         # Rose 600

    INFO = "#0ea5e9"                # Sky 500
    INFO_HOVER = "#38bdf8"          # Sky 400

    # -------------------------------------------------------------------------
    # Neutral Slate Palette (Dark to Light)
    # -------------------------------------------------------------------------
    SLATE_950 = "#020617"           # Deep Void
    SLATE_900 = "#0f172a"           # Obsidian Dark
    SLATE_850 = "#131c31"           # Midnight Slate
    SLATE_800 = "#1e293b"           # Deep Surface / Card
    SLATE_700 = "#334155"           # Elevated Element
    SLATE_600 = "#475569"           # Border / Subdued
    SLATE_500 = "#64748b"           # Muted Text / Placeholder
    SLATE_400 = "#94a3b8"           # Secondary Text
    SLATE_300 = "#cbd5e1"           # Light Border
    SLATE_200 = "#e2e8f0"           # Light Surface Active
    SLATE_100 = "#f1f5f9"           # Light Surface
    SLATE_50 = "#f8fafc"            # Pure White Tint

    # -------------------------------------------------------------------------
    # Monochromes
    # -------------------------------------------------------------------------
    WHITE = "#ffffff"
    BLACK = "#000000"
    TRANSPARENT = "transparent"

    # -------------------------------------------------------------------------
    # Vitre Shell Semantic Tokens
    # -------------------------------------------------------------------------
    SHELL_PANEL_BG_DARK = "rgba(15, 23, 42, 0.70)"
    SHELL_PANEL_BG_LIGHT = "rgba(248, 250, 252, 0.75)"
    SHELL_PANEL_BORDER_DARK = "rgba(255, 255, 255, 0.08)"
    SHELL_PANEL_BORDER_LIGHT = "rgba(0, 0, 0, 0.08)"

    SHELL_PILL_BG_DARK = "rgba(255, 255, 255, 0.06)"
    SHELL_PILL_BG_LIGHT = "rgba(0, 0, 0, 0.05)"
    SHELL_PILL_HOVER_DARK = "rgba(255, 255, 255, 0.12)"
    SHELL_PILL_HOVER_LIGHT = "rgba(0, 0, 0, 0.10)"
    SHELL_PILL_BORDER_DARK = "rgba(255, 255, 255, 0.10)"
    SHELL_PILL_BORDER_LIGHT = "rgba(0, 0, 0, 0.08)"

    SHELL_DOCK_BG_DARK = "rgba(15, 23, 42, 0.65)"
    SHELL_DOCK_BG_LIGHT = "rgba(255, 255, 255, 0.70)"
    SHELL_DOCK_APP_HOVER_DARK = "rgba(255, 255, 255, 0.12)"
    SHELL_DOCK_APP_HOVER_LIGHT = "rgba(0, 0, 0, 0.08)"
    SHELL_DOCK_INDICATOR = "#38bdf8"

    SHELL_BADGE_BG = "#ef4444"
    SHELL_BADGE_TEXT = "#ffffff"

    SHELL_FLYOUT_BG_DARK = "rgba(15, 23, 42, 0.85)"
    SHELL_FLYOUT_BG_LIGHT = "rgba(248, 250, 252, 0.90)"

    SHELL_TEXT_PRIMARY_DARK = "#f8fafc"
    SHELL_TEXT_PRIMARY_LIGHT = "#0f172a"
    SHELL_TEXT_MUTED_DARK = "#94a3b8"
    SHELL_TEXT_MUTED_LIGHT = "#64748b"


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
