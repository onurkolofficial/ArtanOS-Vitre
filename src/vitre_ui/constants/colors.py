# -*- coding: utf-8 -*-
"""
Vitre UI - Master Color Design Tokens (src/vitre_ui/constants/colors.py)
Defines all raw brand tokens, neutral slates, status colors, and shell color constants.
"""

# =============================================================================
# Vitre Brand Accents (Sky Blue, Indigo, Violet)
# =============================================================================
COLOR_VITRE_CYAN = "#38bdf8"          # Vitre Flagship Cyan (Sky 400)
COLOR_VITRE_CYAN_HOVER = "#7dd3fc"    # Sky 300
COLOR_VITRE_CYAN_ACTIVE = "#0ea5e9"   # Sky 500
COLOR_VITRE_CYAN_DEEP = "#0284c7"     # Sky 600
COLOR_VITRE_CYAN_DARK = "#0369a1"     # Sky 700

COLOR_VITRE_INDIGO = "#6366f1"        # Indigo 500
COLOR_VITRE_INDIGO_HOVER = "#818cf8"  # Indigo 400
COLOR_VITRE_INDIGO_DEEP = "#4f46e5"   # Indigo 600

COLOR_VITRE_VIOLET = "#8b5cf6"        # Violet 500
COLOR_VITRE_VIOLET_DEEP = "#7c3aed"   # Violet 600

# Default Accents for Theme Modes
COLOR_ACCENT_LIGHT_DEFAULT = "#2563eb"  # Blue 600
COLOR_ACCENT_DARK_DEFAULT = "#38bdf8"   # Sky 400

# =============================================================================
# Status / Functional Colors
# =============================================================================
COLOR_SUCCESS = "#10b981"             # Emerald 500
COLOR_SUCCESS_HOVER = "#34d399"       # Emerald 400
COLOR_SUCCESS_DEEP = "#059669"        # Emerald 600
COLOR_SUCCESS_LIGHT = "#16a34a"       # Green 600 (used in light theme)
COLOR_SUCCESS_DARK = "#22c55e"        # Green 500 (used in dark theme)

COLOR_WARNING = "#f59e0b"             # Amber 500
COLOR_WARNING_HOVER = "#fbbf24"       # Amber 400
COLOR_WARNING_DEEP = "#d97706"        # Amber 600
COLOR_WARNING_LIGHT = "#d97706"       # Amber 600 (used in light theme)
COLOR_WARNING_DARK = "#f59e0b"        # Amber 500 (used in dark theme)

COLOR_DANGER = "#ef4444"              # Rose 500
COLOR_DANGER_HOVER = "#f87171"        # Rose 400
COLOR_DANGER_DEEP = "#dc2626"         # Rose 600
COLOR_DANGER_LIGHT = "#dc2626"        # Red 600 (used in light theme)
COLOR_DANGER_DARK = "#ef4444"         # Red 500 (used in dark theme)

COLOR_INFO = "#0ea5e9"                # Sky 500
COLOR_INFO_HOVER = "#38bdf8"          # Sky 400

# =============================================================================
# Neutral Slate Palette (Dark to Light)
# =============================================================================
COLOR_SLATE_950 = "#020617"           # Deep Void
COLOR_SLATE_900 = "#0f172a"           # Obsidian Dark
COLOR_SLATE_850 = "#131c31"           # Midnight Slate
COLOR_SLATE_800 = "#1e293b"           # Deep Surface / Card
COLOR_SLATE_700 = "#334155"           # Elevated Element
COLOR_SLATE_600 = "#475569"           # Border / Subdued
COLOR_SLATE_500 = "#64748b"           # Muted Text / Placeholder
COLOR_SLATE_400 = "#94a3b8"           # Secondary Text
COLOR_SLATE_300 = "#cbd5e1"           # Light Border
COLOR_SLATE_200 = "#e2e8f0"           # Light Surface Active
COLOR_SLATE_100 = "#f1f5f9"           # Light Surface
COLOR_SLATE_50 = "#f8fafc"            # Pure White Tint

# Monochromes
COLOR_WHITE = "#ffffff"
COLOR_BLACK = "#000000"
COLOR_TRANSPARENT = "transparent"

# =============================================================================
# Vitre Shell Semantic Color Defaults
# =============================================================================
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

__all__ = [
    "COLOR_VITRE_CYAN",
    "COLOR_VITRE_CYAN_HOVER",
    "COLOR_VITRE_CYAN_ACTIVE",
    "COLOR_VITRE_CYAN_DEEP",
    "COLOR_VITRE_CYAN_DARK",
    "COLOR_VITRE_INDIGO",
    "COLOR_VITRE_INDIGO_HOVER",
    "COLOR_VITRE_INDIGO_DEEP",
    "COLOR_VITRE_VIOLET",
    "COLOR_VITRE_VIOLET_DEEP",
    "COLOR_ACCENT_LIGHT_DEFAULT",
    "COLOR_ACCENT_DARK_DEFAULT",
    "COLOR_SUCCESS",
    "COLOR_SUCCESS_HOVER",
    "COLOR_SUCCESS_DEEP",
    "COLOR_SUCCESS_LIGHT",
    "COLOR_SUCCESS_DARK",
    "COLOR_WARNING",
    "COLOR_WARNING_HOVER",
    "COLOR_WARNING_DEEP",
    "COLOR_WARNING_LIGHT",
    "COLOR_WARNING_DARK",
    "COLOR_DANGER",
    "COLOR_DANGER_HOVER",
    "COLOR_DANGER_DEEP",
    "COLOR_DANGER_LIGHT",
    "COLOR_DANGER_DARK",
    "COLOR_INFO",
    "COLOR_INFO_HOVER",
    "COLOR_SLATE_950",
    "COLOR_SLATE_900",
    "COLOR_SLATE_850",
    "COLOR_SLATE_800",
    "COLOR_SLATE_700",
    "COLOR_SLATE_600",
    "COLOR_SLATE_500",
    "COLOR_SLATE_400",
    "COLOR_SLATE_300",
    "COLOR_SLATE_200",
    "COLOR_SLATE_100",
    "COLOR_SLATE_50",
    "COLOR_WHITE",
    "COLOR_BLACK",
    "COLOR_TRANSPARENT",
    "SHELL_PANEL_BG_DARK",
    "SHELL_PANEL_BG_LIGHT",
    "SHELL_PANEL_BORDER_DARK",
    "SHELL_PANEL_BORDER_LIGHT",
    "SHELL_PILL_BG_DARK",
    "SHELL_PILL_BG_LIGHT",
    "SHELL_PILL_HOVER_DARK",
    "SHELL_PILL_HOVER_LIGHT",
    "SHELL_PILL_BORDER_DARK",
    "SHELL_PILL_BORDER_LIGHT",
    "SHELL_DOCK_BG_DARK",
    "SHELL_DOCK_BG_LIGHT",
    "SHELL_DOCK_APP_HOVER_DARK",
    "SHELL_DOCK_APP_HOVER_LIGHT",
    "SHELL_DOCK_INDICATOR",
    "SHELL_BADGE_BG",
    "SHELL_BADGE_TEXT",
    "SHELL_FLYOUT_BG_DARK",
    "SHELL_FLYOUT_BG_LIGHT",
    "SHELL_TEXT_PRIMARY_DARK",
    "SHELL_TEXT_PRIMARY_LIGHT",
    "SHELL_TEXT_MUTED_DARK",
    "SHELL_TEXT_MUTED_LIGHT",
]

