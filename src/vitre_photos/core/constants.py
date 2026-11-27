# -*- coding: utf-8 -*-
"""
Vitre Photos - Design Tokens (core/constants.py)

Centralized photo-specific design tokens built on top of Vitre UI design system
(src/vitre_ui/constants/*). All colors, radii, spacing, and sizing values used
throughout the Photos application are defined here to ensure visual consistency
with the rest of ArtanOS.
"""

from src.vitre_ui.constants.colors import (
    COLOR_VITRE_CYAN,
    COLOR_VITRE_CYAN_HOVER,
    COLOR_SLATE_900,
    COLOR_SLATE_800,
    COLOR_SLATE_700,
    COLOR_SLATE_600,
    COLOR_SLATE_500,
    COLOR_SLATE_400,
    COLOR_SLATE_50,
    COLOR_WHITE,
    COLOR_TRANSPARENT,
)
from src.vitre_ui.constants.theme import (
    RADIUS_SM,
    RADIUS_MD,
    RADIUS_LG,
    RADIUS_XL,
    SPACING_SM,
    SPACING_MD,
    SPACING_LG,
    SPACING_XL,
)
from src.vitre_ui.constants.typography import (
    FONT_SIZE_TITLE,
    FONT_SIZE_SUBTITLE,
    FONT_SIZE_BODY,
    FONT_SIZE_CAPTION,
    FONT_SIZE_SMALL,
    FONT_WEIGHT_MEDIUM,
    FONT_WEIGHT_SEMIBOLD,
    FONT_FAMILY_DEFAULT,
)

# ---------------------------------------------------------------------------
# Brand Accent (Photos-specific cyan variant of Vitre flagship cyan)
# ---------------------------------------------------------------------------
PHOTO_ACCENT = COLOR_VITRE_CYAN          # #38bdf8
PHOTO_ACCENT_HOVER = COLOR_VITRE_CYAN_HOVER  # #7dd3fc
PHOTO_ACCENT_ACTIVE = "#0ea5e9"          # Sky 500

# ---------------------------------------------------------------------------
# Surface Backgrounds (semantic, theme-aware friendly defaults)
# ---------------------------------------------------------------------------
PHOTO_CANVAS_BG = COLOR_TRANSPARENT      # Transparent; acrylic handled by window
PHOTO_TOOLBAR_BG_DARK = "rgba(15, 23, 42, 0.82)"
PHOTO_TOOLBAR_BG_LIGHT = "rgba(248, 250, 252, 0.82)"
PHOTO_SIDEBAR_BG_DARK = "rgba(15, 23, 42, 0.75)"
PHOTO_SIDEBAR_BG_LIGHT = "rgba(248, 250, 252, 0.75)"
PHOTO_CARD_BG_DARK = "rgba(255, 255, 255, 0.04)"
PHOTO_CARD_BG_LIGHT = "rgba(0, 0, 0, 0.04)"
PHOTO_POPOVER_BG_DARK = "rgba(15, 23, 42, 0.90)"
PHOTO_POPOVER_BG_LIGHT = "rgba(248, 250, 252, 0.90)"

# ---------------------------------------------------------------------------
# Border Tokens
# ---------------------------------------------------------------------------
PHOTO_BORDER_DARK = "rgba(255, 255, 255, 0.08)"
PHOTO_BORDER_LIGHT = "rgba(0, 0, 0, 0.08)"
PHOTO_BORDER_FOCUS = PHOTO_ACCENT

# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------
PHOTO_FONT_FAMILY = FONT_FAMILY_DEFAULT
PHOTO_SIZE_TITLE = FONT_SIZE_TITLE       # 20
PHOTO_SIZE_SUBTITLE = FONT_SIZE_SUBTITLE  # 15
PHOTO_SIZE_BODY = FONT_SIZE_BODY         # 13
PHOTO_SIZE_CAPTION = FONT_SIZE_CAPTION   # 11
PHOTO_SIZE_SMALL = FONT_SIZE_SMALL       # 10
PHOTO_WEIGHT_MEDIUM = FONT_WEIGHT_MEDIUM  # 500
PHOTO_WEIGHT_SEMIBOLD = FONT_WEIGHT_SEMIBOLD  # 600

# ---------------------------------------------------------------------------
# Radii & Spacing
# ---------------------------------------------------------------------------
PHOTO_RADIUS_SM = RADIUS_SM      # 6
PHOTO_RADIUS_MD = RADIUS_MD      # 10
PHOTO_RADIUS_LG = RADIUS_LG      # 16
PHOTO_RADIUS_XL = RADIUS_XL      # 24
PHOTO_RADIUS_PILL = 9999

PHOTO_SPACING_SM = SPACING_SM    # 6
PHOTO_SPACING_MD = SPACING_MD    # 8
PHOTO_SPACING_LG = SPACING_LG    # 12
PHOTO_SPACING_XL = SPACING_XL    # 16

# ---------------------------------------------------------------------------
# Component Sizing
# ---------------------------------------------------------------------------
PHOTO_TOOLBAR_HEIGHT = 48
PHOTO_HEADERBAR_HEIGHT = 46
PHOTO_FILMSTRIP_HEIGHT = 100
PHOTO_THUMB_SIZE = 174
PHOTO_THUMB_CARD_SIZE = 190
PHOTO_SIDEBAR_WIDTH = 260
PHOTO_GIF_TOOLBAR_WIDTH = 460

# ---------------------------------------------------------------------------
# Opacity
# ---------------------------------------------------------------------------
PHOTO_OPACITY_HOVER = 0.10
PHOTO_OPACITY_PRESSED = 0.25
PHOTO_OPACITY_DISABLED = 0.30
PHOTO_OPACITY_MUTED = 0.60

__all__ = [
    # Accent
    "PHOTO_ACCENT",
    "PHOTO_ACCENT_HOVER",
    "PHOTO_ACCENT_ACTIVE",
    # Backgrounds
    "PHOTO_CANVAS_BG",
    "PHOTO_TOOLBAR_BG_DARK",
    "PHOTO_TOOLBAR_BG_LIGHT",
    "PHOTO_SIDEBAR_BG_DARK",
    "PHOTO_SIDEBAR_BG_LIGHT",
    "PHOTO_CARD_BG_DARK",
    "PHOTO_CARD_BG_LIGHT",
    "PHOTO_POPOVER_BG_DARK",
    "PHOTO_POPOVER_BG_LIGHT",
    # Borders
    "PHOTO_BORDER_DARK",
    "PHOTO_BORDER_LIGHT",
    "PHOTO_BORDER_FOCUS",
    # Typography
    "PHOTO_FONT_FAMILY",
    "PHOTO_SIZE_TITLE",
    "PHOTO_SIZE_SUBTITLE",
    "PHOTO_SIZE_BODY",
    "PHOTO_SIZE_CAPTION",
    "PHOTO_SIZE_SMALL",
    "PHOTO_WEIGHT_MEDIUM",
    "PHOTO_WEIGHT_SEMIBOLD",
    # Radii & Spacing
    "PHOTO_RADIUS_SM",
    "PHOTO_RADIUS_MD",
    "PHOTO_RADIUS_LG",
    "PHOTO_RADIUS_XL",
    "PHOTO_RADIUS_PILL",
    "PHOTO_SPACING_SM",
    "PHOTO_SPACING_MD",
    "PHOTO_SPACING_LG",
    "PHOTO_SPACING_XL",
    # Sizing
    "PHOTO_TOOLBAR_HEIGHT",
    "PHOTO_HEADERBAR_HEIGHT",
    "PHOTO_FILMSTRIP_HEIGHT",
    "PHOTO_THUMB_SIZE",
    "PHOTO_THUMB_CARD_SIZE",
    "PHOTO_SIDEBAR_WIDTH",
    "PHOTO_GIF_TOOLBAR_WIDTH",
    # Opacity
    "PHOTO_OPACITY_HOVER",
    "PHOTO_OPACITY_PRESSED",
    "PHOTO_OPACITY_DISABLED",
    "PHOTO_OPACITY_MUTED",
]
