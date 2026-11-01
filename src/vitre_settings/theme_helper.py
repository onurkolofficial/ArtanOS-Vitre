# -*- coding: utf-8 -*-
"""
Vitre Settings - Theme Helper & Style Tokens
Synchronizes with Vitre UI theme engine (VitreTheme, VitrePalette, Colors).
"""

from typing import Any, Dict
from src.vitre_ui import VitreTheme, VitrePalette, Colors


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
    """
    mode = get_theme_mode(theme)
    is_light = (mode == "light")
    pal = VitreTheme.current()
    accent = getattr(pal, "accent", "#2563eb" if is_light else "#38bdf8")

    if is_light:
        return {
            "mode": "light",
            "is_light": True,
            # Typography
            "text_main": getattr(pal, "text_primary", "#0f172a"),
            "text_secondary": getattr(pal, "text_secondary", "#475569"),
            "text_muted": getattr(pal, "text_muted", "#64748b"),
            "text_bright": "#000000",
            # Cards and Containers
            "card_bg": getattr(pal, "bg_card", "rgba(255, 255, 255, 0.70)"),
            "card_border": getattr(pal, "border", "rgba(0, 0, 0, 0.08)"),
            "card_hover_bg": getattr(pal, "bg_surface_hover", "rgba(0, 0, 0, 0.05)"),
            "card_hover_border": getattr(pal, "border_bright", "rgba(0, 0, 0, 0.16)"),
            # Titlebar and Sidebar
            "titlebar_bg": "rgba(0, 0, 0, 0.02)",
            "sidebar_bg": "rgba(0, 0, 0, 0.03)",
            "sidebar_btn_fg": getattr(pal, "text_secondary", "#475569"),
            "sidebar_btn_hover": "rgba(0, 0, 0, 0.06)",
            "sidebar_btn_active_bg": "rgba(0, 0, 0, 0.08)",
            "sidebar_btn_active_border": "rgba(0, 0, 0, 0.14)",
            "sidebar_btn_active_fg": getattr(pal, "text_primary", "#0f172a"),
            # Rows and List Items
            "row_bg": "transparent",
            "row_hover_bg": getattr(pal, "bg_surface_hover", "rgba(0, 0, 0, 0.04)"),
            "row_active_bg": Colors.rgba(accent, 0.08),
            "row_border": getattr(pal, "border", "rgba(0, 0, 0, 0.06)"),
            # Banners
            "banner_bg": Colors.rgba(accent, 0.10),
            "banner_border": Colors.rgba(accent, 0.26),
            "banner_text": Colors.darken(accent, 15) if hasattr(Colors, "darken") else accent,
            "banner_subtext": getattr(pal, "text_secondary", "#475569"),
            "banner_icon_bg": Colors.rgba(accent, 0.12),
            "banner_icon_fg": accent,
            # Buttons
            "btn_bg": getattr(pal, "bg_surface", "rgba(0, 0, 0, 0.04)"),
            "btn_border": getattr(pal, "border", "rgba(0, 0, 0, 0.12)"),
            "btn_text": getattr(pal, "text_primary", "#0f172a"),
            "btn_hover_bg": accent,
            "btn_hover_border": accent,
            "btn_hover_text": "#ffffff",
            # Inputs & Controls
            "input_bg": getattr(pal, "input_bg", "rgba(0, 0, 0, 0.03)"),
            "input_border": getattr(pal, "input_border", "rgba(0, 0, 0, 0.12)"),
            "input_text": getattr(pal, "text_primary", "#0f172a"),
            "separator": getattr(pal, "border", "rgba(0, 0, 0, 0.07)"),
            # Connected / Highlight items
            "highlight_bg": Colors.rgba(accent, 0.08),
            "highlight_border": Colors.rgba(accent, 0.22),
            # Accent
            "accent": accent,
            "accent_light": Colors.lighten(accent, 15) if hasattr(Colors, "lighten") else accent,
            "danger": getattr(pal, "danger", "#dc2626"),
            "danger_bg": "rgba(220, 38, 38, 0.10)",
            "danger_border": "rgba(220, 38, 38, 0.25)",
            "success": getattr(pal, "success", "#16a34a"),
            "success_bg": "rgba(22, 163, 74, 0.12)",
            "success_border": "rgba(22, 163, 74, 0.28)",
            "warning": getattr(pal, "warning", "#d97706"),
            "warning_bg": "rgba(217, 119, 6, 0.12)",
            "warning_border": "rgba(217, 119, 6, 0.28)",
        }
    else:
        return {
            "mode": "dark",
            "is_light": False,
            # Typography
            "text_main": getattr(pal, "text_primary", "#ffffff"),
            "text_secondary": getattr(pal, "text_secondary", "#94a3b8"),
            "text_muted": getattr(pal, "text_muted", "#64748b"),
            "text_bright": "#ffffff",
            # Cards and Containers
            "card_bg": getattr(pal, "bg_card", "rgba(255, 255, 255, 0.04)"),
            "card_border": getattr(pal, "border", "rgba(255, 255, 255, 0.08)"),
            "card_hover_bg": getattr(pal, "bg_surface_hover", "rgba(255, 255, 255, 0.08)"),
            "card_hover_border": getattr(pal, "border_bright", "rgba(255, 255, 255, 0.18)"),
            # Titlebar and Sidebar
            "titlebar_bg": "transparent",
            "sidebar_bg": "rgba(0, 0, 0, 0.15)",
            "sidebar_btn_fg": getattr(pal, "text_secondary", "#94a3b8"),
            "sidebar_btn_hover": "rgba(255, 255, 255, 0.08)",
            "sidebar_btn_active_bg": "rgba(255, 255, 255, 0.10)",
            "sidebar_btn_active_border": Colors.rgba(accent, 0.40),
            "sidebar_btn_active_fg": "#ffffff",
            # Rows and List Items
            "row_bg": "transparent",
            "row_hover_bg": getattr(pal, "bg_surface_hover", "rgba(255, 255, 255, 0.05)"),
            "row_active_bg": Colors.rgba(accent, 0.12),
            "row_border": getattr(pal, "border", "rgba(255, 255, 255, 0.05)"),
            # Banners
            "banner_bg": "rgba(255, 255, 255, 0.05)",
            "banner_border": Colors.rgba(accent, 0.35),
            "banner_text": "#ffffff",
            "banner_subtext": getattr(pal, "text_secondary", "#94a3b8"),
            "banner_icon_bg": Colors.rgba(accent, 0.18),
            "banner_icon_fg": accent,
            # Buttons
            "btn_bg": getattr(pal, "bg_surface", "rgba(255, 255, 255, 0.06)"),
            "btn_border": getattr(pal, "border", "rgba(255, 255, 255, 0.12)"),
            "btn_text": "#ffffff",
            "btn_hover_bg": "rgba(255, 255, 255, 0.15)",
            "btn_hover_border": Colors.rgba(accent, 0.45),
            "btn_hover_text": "#ffffff",
            # Inputs & Controls
            "input_bg": getattr(pal, "input_bg", "rgba(0, 0, 0, 0.25)"),
            "input_border": getattr(pal, "input_border", "rgba(255, 255, 255, 0.12)"),
            "input_text": "#ffffff",
            "separator": getattr(pal, "border", "rgba(255, 255, 255, 0.08)"),
            # Connected / Highlight items
            "highlight_bg": Colors.rgba(accent, 0.14),
            "highlight_border": Colors.rgba(accent, 0.45),
            # Accent
            "accent": accent,
            "accent_light": Colors.lighten(accent, 15) if hasattr(Colors, "lighten") else accent,
            "danger": getattr(pal, "danger", "#ef4444"),
            "danger_bg": "rgba(239, 68, 68, 0.15)",
            "danger_border": "rgba(239, 68, 68, 0.35)",
            "success": getattr(pal, "success", "#22c55e"),
            "success_bg": "rgba(34, 197, 94, 0.15)",
            "success_border": "rgba(34, 197, 94, 0.35)",
            "warning": getattr(pal, "warning", "#f59e0b"),
            "warning_bg": "rgba(245, 158, 11, 0.15)",
            "warning_border": "rgba(245, 158, 11, 0.35)",
        }


def format_btn_text(text: str) -> str:
    """Helper to clean button label text."""
    if not text:
        return ""
    return str(text).strip()
