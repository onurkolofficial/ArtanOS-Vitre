# -*- coding: utf-8 -*-
"""
Vitre UI - Typography Design Tokens (src/vitre_ui/constants/typography.py)
Defines standardized font families, sizes, weights, and typography hierarchy constants.
"""

from typing import Dict, List

# =============================================================================
# Font Families
# =============================================================================
FONT_FAMILY_DEFAULT = "Inter"

UNIVERSAL_UNICODE_FONT_FAMILIES: List[str] = [
    "Inter",
    "Segoe UI",
    "Malgun Gothic",
    "NanumGothic",
    "Noto Sans CJK KR",
    "Nirmala UI",
    "Noto Sans Devanagari",
    "Lohit Devanagari",
    "Leelawadee UI",
    "Leelawadee",
    "Noto Sans Thai",
    "Garuda",
    "Microsoft YaHei",
    "Meiryo",
    "Yu Gothic",
    "Noto Sans CJK JP",
    "Noto Sans CJK SC",
    "Tahoma",
    "Arial",
    "sans-serif",
]

FONT_FAMILY_FALLBACK = ", ".join([f"'{f}'" if " " in f else f for f in UNIVERSAL_UNICODE_FONT_FAMILIES])

FONT_FAMILY_MONO = "JetBrains Mono"
FONT_FAMILY_MONO_FALLBACK = "'JetBrains Mono', 'Fira Code', Consolas, monospace"

# =============================================================================
# Font Sizes (Pixel Values)
# =============================================================================
FONT_SIZE_DISPLAY = 28     # Hero metrics, splash banners, prominent numbers
FONT_SIZE_TITLE = 20       # Window headers, main view headers
FONT_SIZE_SUBTITLE = 15    # Section subheadings, card titles
FONT_SIZE_BODY = 13        # Standard application text, list labels, inputs
FONT_SIZE_CODE = 12        # Monospace fragments, calculations, technical data
FONT_SIZE_CAPTION = 11     # Secondary descriptions, timestamps, metadata
FONT_SIZE_SMALL = 10       # Badges, microcopy, tags, footnotes

# Semantic Scale Mapping
TYPOGRAPHY_SIZES: Dict[str, int] = {
    "display": FONT_SIZE_DISPLAY,
    "title": FONT_SIZE_TITLE,
    "subtitle": FONT_SIZE_SUBTITLE,
    "body": FONT_SIZE_BODY,
    "caption": FONT_SIZE_CAPTION,
    "small": FONT_SIZE_SMALL,
    "code": FONT_SIZE_CODE,
}

# =============================================================================
# Font Weights
# =============================================================================
FONT_WEIGHT_THIN = 100
FONT_WEIGHT_LIGHT = 300
FONT_WEIGHT_NORMAL = 400
FONT_WEIGHT_REGULAR = 400
FONT_WEIGHT_MEDIUM = 500
FONT_WEIGHT_SEMIBOLD = 600
FONT_WEIGHT_BOLD = 700
FONT_WEIGHT_BLACK = 900

FONT_WEIGHT_NUMBERS: Dict[str, int] = {
    "thin": FONT_WEIGHT_THIN,
    "light": FONT_WEIGHT_LIGHT,
    "normal": FONT_WEIGHT_NORMAL,
    "regular": FONT_WEIGHT_REGULAR,
    "medium": FONT_WEIGHT_MEDIUM,
    "semibold": FONT_WEIGHT_SEMIBOLD,
    "demibold": FONT_WEIGHT_SEMIBOLD,
    "bold": FONT_WEIGHT_BOLD,
    "black": FONT_WEIGHT_BLACK,
}

# =============================================================================
# Line Heights & Letter Spacing
# =============================================================================
LINE_HEIGHT_TIGHT = 1.2
LINE_HEIGHT_NORMAL = 1.4
LINE_HEIGHT_RELAXED = 1.6

LETTER_SPACING_TIGHT = -0.02
LETTER_SPACING_NORMAL = 0.0
LETTER_SPACING_WIDE = 0.04

__all__ = [
    "FONT_FAMILY_DEFAULT",
    "FONT_FAMILY_FALLBACK",
    "UNIVERSAL_UNICODE_FONT_FAMILIES",
    "FONT_FAMILY_MONO",
    "FONT_FAMILY_MONO_FALLBACK",
    "FONT_SIZE_DISPLAY",
    "FONT_SIZE_TITLE",
    "FONT_SIZE_SUBTITLE",
    "FONT_SIZE_BODY",
    "FONT_SIZE_CODE",
    "FONT_SIZE_CAPTION",
    "FONT_SIZE_SMALL",
    "TYPOGRAPHY_SIZES",
    "FONT_WEIGHT_THIN",
    "FONT_WEIGHT_LIGHT",
    "FONT_WEIGHT_NORMAL",
    "FONT_WEIGHT_REGULAR",
    "FONT_WEIGHT_MEDIUM",
    "FONT_WEIGHT_SEMIBOLD",
    "FONT_WEIGHT_BOLD",
    "FONT_WEIGHT_BLACK",
    "FONT_WEIGHT_NUMBERS",
    "LINE_HEIGHT_TIGHT",
    "LINE_HEIGHT_NORMAL",
    "LINE_HEIGHT_RELAXED",
    "LETTER_SPACING_TIGHT",
    "LETTER_SPACING_NORMAL",
    "LETTER_SPACING_WIDE",
]

