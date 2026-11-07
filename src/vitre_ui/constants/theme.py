# -*- coding: utf-8 -*-
"""
Vitre UI - Theme Metrics, Sizing & Default Token Constants (src/vitre_ui/constants/theme.py)
Defines corner radii, layout spacing, widget metrics, and centralized theme default tokens.
"""

from typing import Dict, Any
from src.vitre_ui.constants.colors import (
    COLOR_ACCENT_LIGHT_DEFAULT,
    COLOR_ACCENT_DARK_DEFAULT,
    COLOR_SLATE_900,
    COLOR_SLATE_700,
    COLOR_SLATE_500,
    COLOR_SLATE_400,
    COLOR_SLATE_50,
    COLOR_WHITE,
    COLOR_BLACK,
    COLOR_SUCCESS_LIGHT,
    COLOR_SUCCESS_DARK,
    COLOR_WARNING_LIGHT,
    COLOR_WARNING_DARK,
    COLOR_DANGER_LIGHT,
    COLOR_DANGER_DARK,
)

# =============================================================================
# Corner Radii Metrics (Pixels)
# =============================================================================
RADIUS_NONE = 0
RADIUS_XS = 4           # Inputs, compact buttons, checkboxes
RADIUS_SM = 6           # Standard controls, list items, badges, tooltips
RADIUS_MD = 10          # Cards, flyouts, menus, dialog inner containers
RADIUS_LG = 16          # Windows, panels, large surface acrylics
RADIUS_XL = 24          # Fullscreen modals, hero cards, prominent containers
RADIUS_PILL = 9999      # Capsules, circular avatars, toggle switches

# =============================================================================
# Layout & Spacing Metrics (Pixels)
# =============================================================================
SPACING_2XS = 2
SPACING_XS = 4
SPACING_SM = 6
SPACING_MD = 8
SPACING_LG = 12
SPACING_XL = 16
SPACING_2XL = 24
SPACING_3XL = 32

# =============================================================================
# Component Geometry & Sizing
# =============================================================================
PANEL_DEFAULT_HEIGHT = 48
DOCK_DEFAULT_HEIGHT = 52
DOCK_BUTTON_SIZE = 42
DOCK_ICON_SIZE = 28

HEADERBAR_HEIGHT = 44
TABBAR_HEIGHT = 38

BUTTON_HEIGHT_SM = 28
BUTTON_HEIGHT_MD = 36
BUTTON_HEIGHT_LG = 44
BUTTON_ICON_SIZE = 34

INPUT_HEIGHT_SM = 28
INPUT_HEIGHT_MD = 36
INPUT_HEIGHT_LG = 44

SWITCH_WIDTH = 40
SWITCH_HEIGHT = 22

AVATAR_SIZE_SM = 28
AVATAR_SIZE_MD = 36
AVATAR_SIZE_LG = 48
AVATAR_SIZE_XL = 72

# =============================================================================
# Opacity Tokens
# =============================================================================
OPACITY_DISABLED = 0.38
OPACITY_MUTED = 0.60
OPACITY_SECONDARY = 0.75
OPACITY_FULL = 1.0

# =============================================================================
# Unified Theme Default Fallback Dictionaries
# Used by VitreTheme, theme_helper.py, and application views when tokens are queried.
# =============================================================================

LIGHT_THEME_DEFAULTS: Dict[str, Any] = {
    # Typography
    "text_primary": COLOR_SLATE_900,            # #0f172a
    "text_secondary": "#475569",                # Slate 600
    "text_muted": COLOR_SLATE_500,              # #64748b
    "text_bright": COLOR_BLACK,                 # #000000
    "text_inverse": COLOR_SLATE_50,             # #f8fafc

    # Cards and Containers
    "bg_card": "rgba(255, 255, 255, 0.70)",
    "bg_surface": "rgba(0, 0, 0, 0.04)",
    "bg_surface_hover": "rgba(0, 0, 0, 0.05)",
    "border": "rgba(0, 0, 0, 0.08)",
    "border_bright": "rgba(0, 0, 0, 0.16)",
    "border_focus": "#0284c7",

    # Titlebar and Sidebar
    "titlebar_bg": "rgba(0, 0, 0, 0.02)",
    "sidebar_bg": "rgba(0, 0, 0, 0.03)",
    "sidebar_btn_fg": "#475569",
    "sidebar_btn_hover": "rgba(0, 0, 0, 0.06)",
    "sidebar_btn_active_bg": "rgba(0, 0, 0, 0.08)",
    "sidebar_btn_active_border": "rgba(0, 0, 0, 0.14)",
    "sidebar_btn_active_fg": COLOR_SLATE_900,

    # Rows and List Items
    "row_bg": "transparent",
    "row_hover_bg": "rgba(0, 0, 0, 0.04)",
    "row_border": "rgba(0, 0, 0, 0.06)",

    # Buttons
    "btn_bg": "rgba(0, 0, 0, 0.04)",
    "btn_border": "rgba(0, 0, 0, 0.12)",
    "btn_text": COLOR_SLATE_900,
    "btn_hover_text": COLOR_WHITE,

    # Inputs & Controls
    "input_bg": "rgba(0, 0, 0, 0.03)",
    "input_border": "rgba(0, 0, 0, 0.12)",
    "input_text": COLOR_SLATE_900,
    "separator": "rgba(0, 0, 0, 0.07)",

    # Brand Accent & Status
    "accent": COLOR_ACCENT_LIGHT_DEFAULT,       # #2563eb
    "danger": COLOR_DANGER_LIGHT,               # #dc2626
    "danger_bg": "rgba(220, 38, 38, 0.10)",
    "danger_border": "rgba(220, 38, 38, 0.25)",
    "success": COLOR_SUCCESS_LIGHT,             # #16a34a
    "success_bg": "rgba(22, 163, 74, 0.12)",
    "success_border": "rgba(22, 163, 74, 0.28)",
    "warning": COLOR_WARNING_LIGHT,             # #d97706
    "warning_bg": "rgba(217, 119, 6, 0.12)",
    "warning_border": "rgba(217, 119, 6, 0.28)",
}

DARK_THEME_DEFAULTS: Dict[str, Any] = {
    # Typography
    "text_primary": COLOR_WHITE,                # #ffffff
    "text_secondary": COLOR_SLATE_400,          # #94a3b8
    "text_muted": COLOR_SLATE_500,              # #64748b
    "text_bright": COLOR_WHITE,                 # #ffffff
    "text_inverse": COLOR_SLATE_900,            # #0f172a

    # Cards and Containers
    "bg_card": "rgba(255, 255, 255, 0.04)",
    "bg_surface": "rgba(255, 255, 255, 0.06)",
    "bg_surface_hover": "rgba(255, 255, 255, 0.08)",
    "border": "rgba(255, 255, 255, 0.08)",
    "border_bright": "rgba(255, 255, 255, 0.18)",
    "border_focus": COLOR_ACCENT_DARK_DEFAULT,  # #38bdf8

    # Titlebar and Sidebar
    "titlebar_bg": "transparent",
    "sidebar_bg": "rgba(0, 0, 0, 0.15)",
    "sidebar_btn_fg": COLOR_SLATE_400,
    "sidebar_btn_hover": "rgba(255, 255, 255, 0.08)",
    "sidebar_btn_active_bg": "rgba(255, 255, 255, 0.10)",
    "sidebar_btn_active_fg": COLOR_WHITE,

    # Rows and List Items
    "row_bg": "transparent",
    "row_hover_bg": "rgba(255, 255, 255, 0.05)",
    "row_border": "rgba(255, 255, 255, 0.05)",

    # Banners
    "banner_bg": "rgba(255, 255, 255, 0.05)",
    "banner_text": COLOR_WHITE,
    "banner_subtext": COLOR_SLATE_400,

    # Buttons
    "btn_bg": "rgba(255, 255, 255, 0.06)",
    "btn_border": "rgba(255, 255, 255, 0.12)",
    "btn_text": COLOR_WHITE,
    "btn_hover_bg": "rgba(255, 255, 255, 0.15)",
    "btn_hover_text": COLOR_WHITE,

    # Inputs & Controls
    "input_bg": "rgba(0, 0, 0, 0.25)",
    "input_border": "rgba(255, 255, 255, 0.12)",
    "input_text": COLOR_WHITE,
    "separator": "rgba(255, 255, 255, 0.08)",

    # Brand Accent & Status
    "accent": COLOR_ACCENT_DARK_DEFAULT,        # #38bdf8
    "danger": COLOR_DANGER_DARK,                # #ef4444
    "danger_bg": "rgba(239, 68, 68, 0.15)",
    "danger_border": "rgba(239, 68, 68, 0.35)",
    "success": COLOR_SUCCESS_DARK,              # #22c55e
    "success_bg": "rgba(34, 197, 94, 0.15)",
    "success_border": "rgba(34, 197, 94, 0.35)",
    "warning": COLOR_WARNING_DARK,              # #f59e0b
    "warning_bg": "rgba(245, 158, 11, 0.15)",
    "warning_border": "rgba(245, 158, 11, 0.35)",
}

__all__ = [
    "RADIUS_NONE",
    "RADIUS_XS",
    "RADIUS_SM",
    "RADIUS_MD",
    "RADIUS_LG",
    "RADIUS_XL",
    "RADIUS_PILL",
    "SPACING_2XS",
    "SPACING_XS",
    "SPACING_SM",
    "SPACING_MD",
    "SPACING_LG",
    "SPACING_XL",
    "SPACING_2XL",
    "SPACING_3XL",
    "PANEL_DEFAULT_HEIGHT",
    "DOCK_DEFAULT_HEIGHT",
    "DOCK_BUTTON_SIZE",
    "DOCK_ICON_SIZE",
    "HEADERBAR_HEIGHT",
    "TABBAR_HEIGHT",
    "BUTTON_HEIGHT_SM",
    "BUTTON_HEIGHT_MD",
    "BUTTON_HEIGHT_LG",
    "BUTTON_ICON_SIZE",
    "INPUT_HEIGHT_SM",
    "INPUT_HEIGHT_MD",
    "INPUT_HEIGHT_LG",
    "SWITCH_WIDTH",
    "SWITCH_HEIGHT",
    "AVATAR_SIZE_SM",
    "AVATAR_SIZE_MD",
    "AVATAR_SIZE_LG",
    "AVATAR_SIZE_XL",
    "OPACITY_DISABLED",
    "OPACITY_MUTED",
    "OPACITY_SECONDARY",
    "OPACITY_FULL",
    "LIGHT_THEME_DEFAULTS",
    "DARK_THEME_DEFAULTS",
]

