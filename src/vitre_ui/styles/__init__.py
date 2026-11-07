# -*- coding: utf-8 -*-
"""
Vitre UI - Core Stylesheet & Theme CSS Assets
Provides access to standard Vitre stylesheet rules and design token substitutions for:
- Vitre native Qt applications (style.css)
- External GTK 3 & GTK 4 applications (gtk.css)
- External Qt5 & Qt6 applications via qt6ct (qt.qss & Qt color schemes)
"""
from pathlib import Path
from typing import Optional, Dict

from src.vitre_ui.constants.colors import (
    COLOR_VITRE_CYAN,
    COLOR_VITRE_CYAN_DEEP,
    COLOR_SLATE_50,
    COLOR_SLATE_400,
    COLOR_SLATE_500,
    COLOR_SLATE_900,
    COLOR_SLATE_300,
)
from src.vitre_ui.constants.typography import (
    FONT_FAMILY_DEFAULT,
    FONT_SIZE_SMALL,
)

STYLES_DIR = Path(__file__).resolve().parent
STYLESHEET_PATH = STYLES_DIR / "style.css"
GTK_STYLESHEET_PATH = STYLES_DIR / "gtk.css"
QT_STYLESHEET_PATH = STYLES_DIR / "qt.qss"

DARK_GTK_TOKENS = {
    "@BG_WINDOW@": "#0f121d",
    "@BORDER_WINDOW@": "rgba(255, 255, 255, 0.08)",
    "@SHADOW_WINDOW@": "0 14px 38px rgba(0, 0, 0, 0.55), 0 4px 12px rgba(0, 0, 0, 0.35)",
    "@BORDER_FOCUS@": "rgba(59, 130, 246, 0.65)",
    "@SHADOW_FOCUS@": "0 0 16px rgba(59, 130, 246, 0.30), 0 18px 42px rgba(0, 0, 0, 0.65), 0 4px 14px rgba(0, 0, 0, 0.40)",
    "@BORDER_BACKDROP@": "rgba(255, 255, 255, 0.04)",
    "@SHADOW_BACKDROP@": "0 8px 24px rgba(0, 0, 0, 0.40)",
    "@BG_HEADER@": "rgba(15, 18, 29, 0.88)",
    "@BG_HEADER_BACKDROP@": "rgba(11, 14, 23, 0.80)",
    "@BORDER_HEADER@": "rgba(255, 255, 255, 0.08)",
    "@TEXT_TITLE@": COLOR_SLATE_50,
    "@TEXT_SUBTITLE@": COLOR_SLATE_400,
    "@CTRL_BTN_COLOR@": COLOR_SLATE_300,
    "@CTRL_BTN_HOVER_BG@": "rgba(255, 255, 255, 0.12)",
    "@CTRL_BTN_ACTIVE_BG@": "rgba(255, 255, 255, 0.20)",
    "@ENTRY_BG@": "rgba(20, 24, 36, 0.85)",
    "@ENTRY_BORDER@": "rgba(255, 255, 255, 0.10)",
    "@ENTRY_TEXT@": COLOR_SLATE_50,
    "@ENTRY_CARET@": COLOR_VITRE_CYAN,
    "@SCROLLBAR_SLIDER@": "rgba(148, 163, 184, 0.35)",
    "@SCROLLBAR_SLIDER_HOVER@": "rgba(148, 163, 184, 0.60)",
}

LIGHT_GTK_TOKENS = {
    "@BG_WINDOW@": COLOR_SLATE_50,
    "@BORDER_WINDOW@": "rgba(0, 0, 0, 0.10)",
    "@SHADOW_WINDOW@": "0 14px 38px rgba(0, 0, 0, 0.12), 0 4px 12px rgba(0, 0, 0, 0.06)",
    "@BORDER_FOCUS@": "rgba(2, 132, 199, 0.75)",
    "@SHADOW_FOCUS@": "0 0 16px rgba(2, 132, 199, 0.25), 0 18px 42px rgba(0, 0, 0, 0.16), 0 4px 14px rgba(0, 0, 0, 0.08)",
    "@BORDER_BACKDROP@": "rgba(0, 0, 0, 0.05)",
    "@SHADOW_BACKDROP@": "0 8px 24px rgba(0, 0, 0, 0.08)",
    "@BG_HEADER@": "rgba(241, 245, 249, 0.92)",
    "@BG_HEADER_BACKDROP@": "rgba(226, 232, 240, 0.85)",
    "@BORDER_HEADER@": "rgba(0, 0, 0, 0.08)",
    "@TEXT_TITLE@": COLOR_SLATE_900,
    "@TEXT_SUBTITLE@": COLOR_SLATE_500,
    "@CTRL_BTN_COLOR@": "#475569",
    "@CTRL_BTN_HOVER_BG@": "rgba(0, 0, 0, 0.06)",
    "@CTRL_BTN_ACTIVE_BG@": "rgba(0, 0, 0, 0.12)",
    "@ENTRY_BG@": "rgba(255, 255, 255, 0.95)",
    "@ENTRY_BORDER@": "rgba(0, 0, 0, 0.12)",
    "@ENTRY_TEXT@": COLOR_SLATE_900,
    "@ENTRY_CARET@": COLOR_VITRE_CYAN_DEEP,
    "@SCROLLBAR_SLIDER@": "rgba(100, 116, 139, 0.30)",
    "@SCROLLBAR_SLIDER_HOVER@": "rgba(100, 116, 139, 0.55)",
}


def get_vitre_stylesheet() -> str:
    """Returns the raw CSS contents of the standard Vitre UI stylesheet."""
    try:
        return STYLESHEET_PATH.read_text(encoding="utf-8")
    except Exception:
        return ""


def render_vitre_stylesheet(replacements: Optional[Dict[str, str]] = None) -> str:
    """Returns the stylesheet with optional design token replacements applied."""
    css = get_vitre_stylesheet()
    if replacements:
        for k, v in replacements.items():
            css = css.replace(k, str(v))
    return css


def get_gtk_stylesheet(mode: str = "dark") -> str:
    """Returns the GTK 3/4 stylesheet adapted for the given theme mode ('dark' or 'light')."""
    is_dark = (str(mode or "dark").lower() == "dark")
    tokens = DARK_GTK_TOKENS if is_dark else LIGHT_GTK_TOKENS
    try:
        template = GTK_STYLESHEET_PATH.read_text(encoding="utf-8")
        for token, val in tokens.items():
            template = template.replace(token, val)
        return template
    except Exception:
        return ""


def get_qt_stylesheet() -> str:
    """Returns the global Qt6ct stylesheet."""
    try:
        return QT_STYLESHEET_PATH.read_text(encoding="utf-8")
    except Exception:
        return ""


def get_qt6ct_palette_conf(mode: str = "dark") -> str:
    """Generates the qt6ct ColorScheme .conf content for dark or light theme."""
    is_dark = (str(mode or "dark").lower() == "dark")
    if is_dark:
        return (
            "[ColorScheme]\n"
            "active_colors=#ffe2e8f0, #ff1b2234, #ff334155, #ff28334d, #ff090c14, #ff1f273b, #fff8fafc, #ff38bdf8, #ffe2e8f0, #ff141824, #ff0f121d, #ff05070a, #ff2563eb, #ffffffff, #ff38bdf8, #ffa78bfa, #ff1a2030, #ff1e2538, #fff8fafc, #ff64748b, #ff2563eb\n"
            "disabled_colors=#ff64748b, #ff151b29, #ff242d3d, #ff1b2234, #ff090c14, #ff161d2b, #ff64748b, #ff38bdf8, #ff64748b, #ff0f121d, #ff0f121d, #ff05070a, #ff1d4ed8, #ff94a3b8, #ff38bdf8, #ffa78bfa, #ff141824, #ff1e2538, #ff94a3b8, #ff475569, #ff1d4ed8\n"
            "inactive_colors=#ffe2e8f0, #ff1b2234, #ff334155, #ff28334d, #ff090c14, #ff1f273b, #fff8fafc, #ff38bdf8, #ffe2e8f0, #ff141824, #ff0f121d, #ff05070a, #ff2563eb, #ffffffff, #ff38bdf8, #ffa78bfa, #ff1a2030, #ff1e2538, #fff8fafc, #ff64748b, #ff2563eb\n"
        )
    else:
        return (
            "[ColorScheme]\n"
            "active_colors=#ff0f172a, #fff1f5f9, #ffffffff, #fff8fafc, #ffcbd5e1, #ffe2e8f0, #ff0f172a, #ff0284c7, #ff0f172a, #ffffffff, #fff8fafc, #ff94a3b8, #ff0284c7, #ffffffff, #ff0284c7, #ff7c3aed, #fff1f5f9, #fff8fafc, #ffffffff, #ff0f172a, #ff0284c7\n"
            "disabled_colors=#ff94a3b8, #fff1f5f9, #ffffffff, #fff8fafc, #ffcbd5e1, #ffe2e8f0, #ff94a3b8, #ff0284c7, #ff94a3b8, #fff8fafc, #fff8fafc, #ffcbd5e1, #ff94a3b8, #ffffffff, #ff94a3b8, #ffa78bfa, #fff8fafc, #fff8fafc, #ffffffff, #ff94a3b8, #ff94a3b8\n"
            "inactive_colors=#ff0f172a, #fff1f5f9, #ffffffff, #fff8fafc, #ffcbd5e1, #ffe2e8f0, #ff0f172a, #ff0284c7, #ff0f172a, #ffffffff, #fff8fafc, #ff94a3b8, #ff0284c7, #ffffffff, #ff0284c7, #ff7c3aed, #fff1f5f9, #fff8fafc, #ffffffff, #ff0f172a, #ff0284c7\n"
        )


def get_gtk_settings_ini(mode: str = "dark", cursor_theme: str = "vitre_dark_24", cursor_size: int = 24) -> str:
    """Generates settings.ini for GTK 3 & 4."""
    is_dark = (str(mode or "dark").lower() == "dark")
    gtk_theme = "Adwaita-dark" if is_dark else "Adwaita"
    icon_theme = "papirus-dark" if is_dark else "Papirus"
    prefer_dark = "1" if is_dark else "0"
    return (
        "[Settings]\n"
        f"gtk-theme-name={gtk_theme}\n"
        f"gtk-icon-theme-name={icon_theme}\n"
        f"gtk-font-name={FONT_FAMILY_DEFAULT} {FONT_SIZE_SMALL}\n"
        f"gtk-cursor-theme-name={cursor_theme}\n"
        f"gtk-cursor-theme-size={cursor_size}\n"
        f"gtk-application-prefer-dark-theme={prefer_dark}\n"
    )


def get_qt6ct_conf(colors_path: str, qss_path: str, icon_theme: str = "papirus-dark") -> str:
    """Generates qt6ct.conf linking to the provided colors and stylesheet paths."""
    return (
        "[Appearance]\n"
        f"color_scheme_path={colors_path}\n"
        "custom_palette=true\n"
        f"icon_theme={icon_theme}\n"
        "standard_dialogs=default\n"
        "style=Fusion\n"
        f"stylesheets={qss_path}\n"
        "\n"
        "[Fonts]\n"
        'fixed="JetBrains Mono,10,-1,5,50,0,0,0,0,0"\n'
        'general="Inter,10,-1,5,50,0,0,0,0,0"\n'
        "\n"
        "[Interface]\n"
        "activate_item_on_single_click=1\n"
        "buttonbox_layout=0\n"
        "cursor_flash_time=1000\n"
        "dialog_buttons_have_icons=1\n"
        "double_click_interval=400\n"
        "gui_effects=@Invalid()\n"
        "keyboard_scheme=2\n"
        "menus_have_icons=true\n"
        "show_shortcuts_in_context_menus=true\n"
        "toolbutton_style=4\n"
        "underline_shortcut=1\n"
        "wheel_scroll_lines=3\n"
    )


def export_system_themes(target_root: Optional[Path] = None, mode: str = "dark", is_system: bool = False):
    """
    Exports and synchronizes Vitre UI themes directly into user ($HOME/.config) or system (/etc/xdg) paths:
    - gtk-3.0/gtk.css & settings.ini
    - gtk-4.0/gtk.css & settings.ini
    - qt6ct/qss/vitre.qss
    - qt6ct/colors/VitreDark.conf & VitreLight.conf
    - qt6ct/qt6ct.conf
    """
    if target_root is None:
        target_root = Path.home() / ".config"
    target_root = Path(target_root).resolve()

    mode = str(mode or "dark").lower()
    is_dark = (mode == "dark")
    icon_theme = "papirus-dark" if is_dark else "Papirus"
    cursor_theme = "vitre_dark_24" if is_dark else "vitre_light_24"
    qt_conf_name = "VitreDark.conf" if is_dark else "VitreLight.conf"

    # 1. GTK 3 & GTK 4
    gtk_css = get_gtk_stylesheet(mode=mode)
    gtk_ini = get_gtk_settings_ini(mode=mode, cursor_theme=cursor_theme)

    for gtk_ver in ("gtk-3.0", "gtk-4.0"):
        ver_dir = target_root / gtk_ver
        try:
            ver_dir.mkdir(parents=True, exist_ok=True)
            (ver_dir / "gtk.css").write_text(gtk_css, encoding="utf-8")
            (ver_dir / "settings.ini").write_text(gtk_ini, encoding="utf-8")
        except Exception:
            pass

    # 2. Qt6ct Stylesheets & Color Schemes
    qt6ct_dir = target_root / "qt6ct"
    qss_dir = qt6ct_dir / "qss"
    colors_dir = qt6ct_dir / "colors"
    try:
        qss_dir.mkdir(parents=True, exist_ok=True)
        colors_dir.mkdir(parents=True, exist_ok=True)

        qss_file = qss_dir / "vitre.qss"
        qss_file.write_text(get_qt_stylesheet(), encoding="utf-8")

        dark_conf = colors_dir / "VitreDark.conf"
        dark_conf.write_text(get_qt6ct_palette_conf("dark"), encoding="utf-8")

        light_conf = colors_dir / "VitreLight.conf"
        light_conf.write_text(get_qt6ct_palette_conf("light"), encoding="utf-8")

        active_colors = str(colors_dir / qt_conf_name)
        active_qss = str(qss_file)
        (qt6ct_dir / "qt6ct.conf").write_text(
            get_qt6ct_conf(active_colors, active_qss, icon_theme=icon_theme),
            encoding="utf-8"
        )
    except Exception:
        pass


__all__ = [
    "STYLES_DIR",
    "STYLESHEET_PATH",
    "GTK_STYLESHEET_PATH",
    "QT_STYLESHEET_PATH",
    "DARK_GTK_TOKENS",
    "LIGHT_GTK_TOKENS",
    "get_vitre_stylesheet",
    "render_vitre_stylesheet",
    "get_gtk_stylesheet",
    "get_qt_stylesheet",
    "get_qt6ct_palette_conf",
    "get_gtk_settings_ini",
    "get_qt6ct_conf",
    "export_system_themes",
]
