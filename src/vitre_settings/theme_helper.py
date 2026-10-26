"""
Vitre Settings - Theme Helper & Style Tokens
Provides centralized, theme-reactive styling tokens for both Light and Dark modes.
"""

from typing import Any, Dict


def get_theme_mode(theme=None) -> str:
    """Returns 'light' or 'dark' from the theme object, theme string, or global config."""
    if theme:
        if isinstance(theme, str):
            return "light" if "light" in theme.lower() else "dark"
        if hasattr(theme, "mode"):
            val = getattr(theme.mode, "value", str(theme.mode))
            return "light" if "light" in str(val).lower() else "dark"
    try:
        from src.vitre_shell.core.config import config
        return "light" if "light" in str(config.get("theme.mode", "dark")).lower() else "dark"
    except Exception:
        return "dark"


def get_theme_tokens(theme=None) -> Dict[str, Any]:
    """
    Returns a unified dictionary of styling tokens for the active theme.
    """
    mode = get_theme_mode(theme)
    is_light = (mode == "light")

    if is_light:
        return {
            "mode": "light",
            "is_light": True,
            # Typography
            "text_main": "#0f172a",
            "text_secondary": "#475569",
            "text_muted": "#64748b",
            "text_bright": "#000000",
            # Cards and Containers
            "card_bg": "rgba(0, 0, 0, 0.025)",
            "card_border": "rgba(0, 0, 0, 0.08)",
            "card_hover_bg": "rgba(0, 0, 0, 0.05)",
            "card_hover_border": "rgba(0, 0, 0, 0.16)",
            # Titlebar and Sidebar
            "titlebar_bg": "rgba(0, 0, 0, 0.02)",
            "sidebar_bg": "rgba(0, 0, 0, 0.04)",
            "sidebar_btn_fg": "#475569",
            "sidebar_btn_hover": "rgba(0, 0, 0, 0.06)",
            "sidebar_btn_active_bg": "rgba(0, 0, 0, 0.10)",
            "sidebar_btn_active_border": "rgba(0, 0, 0, 0.18)",
            "sidebar_btn_active_fg": "#0f172a",
            # Rows and List Items
            "row_bg": "transparent",
            "row_hover_bg": "rgba(0, 0, 0, 0.04)",
            "row_active_bg": "rgba(59, 130, 246, 0.08)",
            "row_border": "rgba(0, 0, 0, 0.06)",
            # Banners
            "banner_bg": "rgba(37, 99, 235, 0.10)",
            "banner_border": "rgba(59, 130, 246, 0.26)",
            "banner_text": "#1d4ed8",
            "banner_subtext": "#475569",
            "banner_icon_bg": "rgba(37, 99, 235, 0.12)",
            "banner_icon_fg": "#2563eb",
            # Buttons
            "btn_bg": "rgba(0, 0, 0, 0.04)",
            "btn_border": "rgba(0, 0, 0, 0.12)",
            "btn_text": "#0f172a",
            "btn_hover_bg": "#3b82f6",
            "btn_hover_border": "#2563eb",
            "btn_hover_text": "#ffffff",
            # Inputs & Controls
            "input_bg": "rgba(0, 0, 0, 0.03)",
            "input_border": "rgba(0, 0, 0, 0.12)",
            "input_text": "#0f172a",
            "separator": "rgba(0, 0, 0, 0.07)",
            # Connected / Highlight items
            "highlight_bg": "rgba(59, 130, 246, 0.08)",
            "highlight_border": "rgba(59, 130, 246, 0.22)",
            # Accent
            "accent": "#2563eb",
            "accent_light": "#3b82f6",
            "danger": "#dc2626",
            "danger_bg": "rgba(220, 38, 38, 0.10)",
            "danger_border": "rgba(220, 38, 38, 0.25)",
            "success": "#16a34a",
            "success_bg": "rgba(22, 163, 74, 0.12)",
            "success_border": "rgba(22, 163, 74, 0.28)",
            "warning": "#d97706",
            "warning_bg": "rgba(217, 119, 6, 0.12)",
            "warning_border": "rgba(217, 119, 6, 0.28)",
        }
    else:
        return {
            "mode": "dark",
            "is_light": False,
            # Typography
            "text_main": "#ffffff",
            "text_secondary": "#94a3b8",
            "text_muted": "#64748b",
            "text_bright": "#ffffff",
            # Cards and Containers
            "card_bg": "rgba(255, 255, 255, 0.035)",
            "card_border": "rgba(255, 255, 255, 0.10)",
            "card_hover_bg": "rgba(255, 255, 255, 0.07)",
            "card_hover_border": "rgba(255, 255, 255, 0.24)",
            # Titlebar and Sidebar
            "titlebar_bg": "rgba(255, 255, 255, 0.02)",
            "sidebar_bg": "rgba(0, 0, 0, 0.22)",
            "sidebar_btn_fg": "#94a3b8",
            "sidebar_btn_hover": "rgba(255, 255, 255, 0.08)",
            "sidebar_btn_active_bg": "rgba(255, 255, 255, 0.14)",
            "sidebar_btn_active_border": "rgba(255, 255, 255, 0.24)",
            "sidebar_btn_active_fg": "#ffffff",
            # Rows and List Items
            "row_bg": "transparent",
            "row_hover_bg": "rgba(255, 255, 255, 0.04)",
            "row_active_bg": "rgba(59, 130, 246, 0.12)",
            "row_border": "rgba(255, 255, 255, 0.08)",
            # Banners
            "banner_bg": "rgba(37, 99, 235, 0.20)",
            "banner_border": "rgba(59, 130, 246, 0.32)",
            "banner_text": "#ffffff",
            "banner_subtext": "#cbd5e1",
            "banner_icon_bg": "rgba(255, 255, 255, 0.10)",
            "banner_icon_fg": "#ffffff",
            # Buttons
            "btn_bg": "rgba(255, 255, 255, 0.06)",
            "btn_border": "rgba(255, 255, 255, 0.12)",
            "btn_text": "#ffffff",
            "btn_hover_bg": "#3b82f6",
            "btn_hover_border": "#3b82f6",
            "btn_hover_text": "#ffffff",
            # Inputs & Controls
            "input_bg": "rgba(255, 255, 255, 0.04)",
            "input_border": "rgba(255, 255, 255, 0.12)",
            "input_text": "#ffffff",
            "separator": "rgba(255, 255, 255, 0.08)",
            # Connected / Highlight items
            "highlight_bg": "rgba(59, 130, 246, 0.12)",
            "highlight_border": "rgba(59, 130, 246, 0.35)",
            # Accent
            "accent": "#3b82f6",
            "accent_light": "#60a5fa",
            "danger": "#f87171",
            "danger_bg": "rgba(239, 68, 68, 0.15)",
            "danger_border": "rgba(239, 68, 68, 0.35)",
            "success": "#34d399",
            "success_bg": "rgba(16, 185, 129, 0.18)",
            "success_border": "rgba(16, 185, 129, 0.35)",
            "warning": "#fbbf24",
            "warning_bg": "rgba(245, 158, 11, 0.18)",
            "warning_border": "rgba(245, 158, 11, 0.35)",
        }


def format_btn_text(text: str) -> str:
    """Escapes '&' so Qt QPushButton displays literal '&' without creating shortcut underlines."""
    if not text:
        return ""
    if "&&" in text:
        return text
    return text.replace("&", "&&")
