# -*- coding: utf-8 -*-
"""
Vitre Settings - Theme Helper & Style Tokens
Synchronizes with Vitre UI theme engine (VitreTheme, VitrePalette, Colors).
"""

from typing import Any, Dict
from src.vitre_ui import VitreTheme, VitrePalette, Colors
from src.vitre_ui.constants import LIGHT_THEME_DEFAULTS, DARK_THEME_DEFAULTS


def get_theme_mode(theme=None) -> str:
    """Returns 'light' or 'dark' from the theme object, theme string, or VitreTheme."""
    if theme:
        if isinstance(theme, str):
            return "light" if "light" in theme.lower() else "dark"
        if hasattr(theme, "mode"):
            val = getattr(theme.mode, "value", str(theme.mode))
            return "light" if "light" in str(val).lower() else "dark"
    palette = VitreTheme.current()
    if hasattr(palette, "mode"):
        return "light" if palette.mode == "light" else "dark"
    try:
        from src.vitre_shell.core.config import config
        return "light" if "light" in str(config.get("theme.mode", "dark")).lower() else "dark"
    except Exception:
        return "dark"


def get_theme_tokens(theme=None) -> Dict[str, Any]:
    """
    Returns a unified dictionary of styling tokens for the active theme,
    bridging VitrePalette to traditional Settings tokens.
    Uses centralized defaults from src.vitre_ui.constants.
    """
    mode = get_theme_mode(theme)
    is_light = (mode == "light")
    pal = VitreTheme.current()
    defaults = LIGHT_THEME_DEFAULTS if is_light else DARK_THEME_DEFAULTS
    accent = getattr(pal, "accent", defaults["accent"])

    if is_light:
        return {
            "mode": "light",
            "is_light": True,
            # Typography
            "text_main": getattr(pal, "text_primary", defaults["text_primary"]),
            "text_secondary": getattr(pal, "text_secondary", defaults["text_secondary"]),
            "text_muted": getattr(pal, "text_muted", defaults["text_muted"]),
            "text_bright": defaults["text_bright"],
            # Cards and Containers
            "card_bg": getattr(pal, "bg_card", defaults["bg_card"]),
            "card_border": getattr(pal, "border", defaults["border"]),
            "card_hover_bg": getattr(pal, "bg_surface_hover", defaults["bg_surface_hover"]),
            "card_hover_border": getattr(pal, "border_bright", defaults["border_bright"]),
            # Titlebar and Sidebar
            "titlebar_bg": defaults["titlebar_bg"],
            "sidebar_bg": defaults["sidebar_bg"],
            "sidebar_btn_fg": getattr(pal, "text_secondary", defaults["sidebar_btn_fg"]),
            "sidebar_btn_hover": defaults["sidebar_btn_hover"],
            "sidebar_btn_active_bg": defaults["sidebar_btn_active_bg"],
            "sidebar_btn_active_border": defaults["sidebar_btn_active_border"],
            "sidebar_btn_active_fg": getattr(pal, "text_primary", defaults["sidebar_btn_active_fg"]),
            # Rows and List Items
            "row_bg": defaults["row_bg"],
            "row_hover_bg": getattr(pal, "bg_surface_hover", defaults["row_hover_bg"]),
            "row_active_bg": Colors.rgba(accent, 0.08),
            "row_border": getattr(pal, "border", defaults["row_border"]),
            # Banners
            "banner_bg": Colors.rgba(accent, 0.10),
            "banner_border": Colors.rgba(accent, 0.26),
            "banner_text": Colors.darken(accent, 15) if hasattr(Colors, "darken") else accent,
            "banner_subtext": getattr(pal, "text_secondary", defaults["text_secondary"]),
            "banner_icon_bg": Colors.rgba(accent, 0.12),
            "banner_icon_fg": accent,
            # Buttons
            "btn_bg": getattr(pal, "bg_surface", defaults["btn_bg"]),
            "btn_border": getattr(pal, "border", defaults["btn_border"]),
            "btn_text": getattr(pal, "text_primary", defaults["btn_text"]),
            "btn_hover_bg": accent,
            "btn_hover_border": accent,
            "btn_hover_text": defaults["btn_hover_text"],
            # Inputs & Controls
            "input_bg": getattr(pal, "input_bg", defaults["input_bg"]),
            "input_border": getattr(pal, "input_border", defaults["input_border"]),
            "input_text": getattr(pal, "text_primary", defaults["input_text"]),
            "separator": getattr(pal, "border", defaults["separator"]),
            # Connected / Highlight items
            "highlight_bg": Colors.rgba(accent, 0.08),
            "highlight_border": Colors.rgba(accent, 0.22),
            # Accent
            "accent": accent,
            "accent_light": Colors.lighten(accent, 15) if hasattr(Colors, "lighten") else accent,
            "danger": getattr(pal, "danger", defaults["danger"]),
            "danger_bg": defaults["danger_bg"],
            "danger_border": defaults["danger_border"],
            "success": getattr(pal, "success", defaults["success"]),
            "success_bg": defaults["success_bg"],
            "success_border": defaults["success_border"],
            "warning": getattr(pal, "warning", defaults["warning"]),
            "warning_bg": defaults["warning_bg"],
            "warning_border": defaults["warning_border"],
        }
    else:
        return {
            "mode": "dark",
            "is_light": False,
            # Typography
            "text_main": getattr(pal, "text_primary", defaults["text_primary"]),
            "text_secondary": getattr(pal, "text_secondary", defaults["text_secondary"]),
            "text_muted": getattr(pal, "text_muted", defaults["text_muted"]),
            "text_bright": defaults["text_bright"],
            # Cards and Containers
            "card_bg": getattr(pal, "bg_card", defaults["bg_card"]),
            "card_border": getattr(pal, "border", defaults["border"]),
            "card_hover_bg": getattr(pal, "bg_surface_hover", defaults["bg_surface_hover"]),
            "card_hover_border": getattr(pal, "border_bright", defaults["border_bright"]),
            # Titlebar and Sidebar
            "titlebar_bg": defaults["titlebar_bg"],
            "sidebar_bg": defaults["sidebar_bg"],
            "sidebar_btn_fg": getattr(pal, "text_secondary", defaults["sidebar_btn_fg"]),
            "sidebar_btn_hover": defaults["sidebar_btn_hover"],
            "sidebar_btn_active_bg": defaults["sidebar_btn_active_bg"],
            "sidebar_btn_active_border": Colors.rgba(accent, 0.40),
            "sidebar_btn_active_fg": defaults["sidebar_btn_active_fg"],
            # Rows and List Items
            "row_bg": defaults["row_bg"],
            "row_hover_bg": getattr(pal, "bg_surface_hover", defaults["row_hover_bg"]),
            "row_active_bg": Colors.rgba(accent, 0.12),
            "row_border": getattr(pal, "border", defaults["row_border"]),
            # Banners
            "banner_bg": defaults["banner_bg"],
            "banner_border": Colors.rgba(accent, 0.35),
            "banner_text": defaults["banner_text"],
            "banner_subtext": getattr(pal, "text_secondary", defaults["banner_subtext"]),
            "banner_icon_bg": Colors.rgba(accent, 0.18),
            "banner_icon_fg": accent,
            # Buttons
            "btn_bg": getattr(pal, "bg_surface", defaults["btn_bg"]),
            "btn_border": getattr(pal, "border", defaults["btn_border"]),
            "btn_text": defaults["btn_text"],
            "btn_hover_bg": defaults["btn_hover_bg"],
            "btn_hover_border": Colors.rgba(accent, 0.45),
            "btn_hover_text": defaults["btn_hover_text"],
            # Inputs & Controls
            "input_bg": getattr(pal, "input_bg", defaults["input_bg"]),
            "input_border": getattr(pal, "input_border", defaults["input_border"]),
            "input_text": defaults["input_text"],
            "separator": getattr(pal, "border", defaults["separator"]),
            # Connected / Highlight items
            "highlight_bg": Colors.rgba(accent, 0.14),
            "highlight_border": Colors.rgba(accent, 0.45),
            # Accent
            "accent": accent,
            "accent_light": Colors.lighten(accent, 15) if hasattr(Colors, "lighten") else accent,
            "danger": getattr(pal, "danger", defaults["danger"]),
            "danger_bg": defaults["danger_bg"],
            "danger_border": defaults["danger_border"],
            "success": getattr(pal, "success", defaults["success"]),
            "success_bg": defaults["success_bg"],
            "success_border": defaults["success_border"],
            "warning": getattr(pal, "warning", defaults["warning"]),
            "warning_bg": defaults["warning_bg"],
            "warning_border": defaults["warning_border"],
        }


def format_btn_text(text: str) -> str:
    """Helper to clean button label text."""
    if not text:
        return ""
    return str(text).strip()


__all__ = [
    "get_theme_mode",
    "get_theme_tokens",
    "format_btn_text",
]

