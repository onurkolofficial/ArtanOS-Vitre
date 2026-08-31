"""
Vitre Terminal - Color Themes & Palette Definitions
Provides a curated collection of modern, accessible, and high-contrast terminal palettes.
"""

from typing import Dict, Any, List
from PySide6.QtGui import QColor


BUILTIN_THEMES: Dict[str, Dict[str, Any]] = {
    "vitre-dark": {
        "id": "vitre-dark",
        "name": "Vitre Dark (Varsayılan)",
        "background": "#0b0f19",
        "foreground": "#e2e8f0",
        "cursor": "#38bdf8",
        "selection": "#1e3a8a",
        "black": "#0b0f19",
        "red": "#f87171",
        "green": "#4ade80",
        "yellow": "#facc15",
        "blue": "#38bdf8",
        "magenta": "#c084fc",
        "cyan": "#2dd4bf",
        "white": "#f8fafc",
        "bright_black": "#475569",
        "bright_red": "#ef4444",
        "bright_green": "#22c55e",
        "bright_yellow": "#eab308",
        "bright_blue": "#0ea5e9",
        "bright_magenta": "#a855f7",
        "bright_cyan": "#14b8a6",
        "bright_white": "#ffffff"
    },
    "vitre-cyberpunk": {
        "id": "vitre-cyberpunk",
        "name": "Vitre Cyberpunk Neon",
        "background": "#080417",
        "foreground": "#00f0ff",
        "cursor": "#ff007f",
        "selection": "#3b0764",
        "black": "#080417",
        "red": "#ff0055",
        "green": "#00ff9f",
        "yellow": "#fcee0a",
        "blue": "#00f0ff",
        "magenta": "#ff007f",
        "cyan": "#05d9e8",
        "white": "#d1f7ff",
        "bright_black": "#3b1e54",
        "bright_red": "#ff2a85",
        "bright_green": "#70ff00",
        "bright_yellow": "#ffff00",
        "bright_blue": "#38bdf8",
        "bright_magenta": "#f43f5e",
        "bright_cyan": "#00f0ff",
        "bright_white": "#ffffff"
    },
    "dracula": {
        "id": "dracula",
        "name": "Dracula",
        "background": "#282a36",
        "foreground": "#f8f8f2",
        "cursor": "#f8f8f2",
        "selection": "#44475a",
        "black": "#21222c",
        "red": "#ff5555",
        "green": "#50fa7b",
        "yellow": "#f1fa8c",
        "blue": "#bd93f9",
        "magenta": "#ff79c6",
        "cyan": "#8be9fd",
        "white": "#f8f8f2",
        "bright_black": "#6272a4",
        "bright_red": "#ff6e6e",
        "bright_green": "#69ff94",
        "bright_yellow": "#ffffa5",
        "bright_blue": "#d6acff",
        "bright_magenta": "#ff92df",
        "bright_cyan": "#a4ffff",
        "bright_white": "#ffffff"
    },
    "nord": {
        "id": "nord",
        "name": "Nord Arctic",
        "background": "#2e3440",
        "foreground": "#eceff4",
        "cursor": "#d8dee9",
        "selection": "#434c5e",
        "black": "#3b4252",
        "red": "#bf616a",
        "green": "#a3be8c",
        "yellow": "#ebcb8b",
        "blue": "#81a1c1",
        "magenta": "#b48ead",
        "cyan": "#88c0d0",
        "white": "#e5e9f0",
        "bright_black": "#4c566a",
        "bright_red": "#d08770",
        "bright_green": "#a3be8c",
        "bright_yellow": "#ebcb8b",
        "bright_blue": "#88c0d0",
        "bright_magenta": "#b48ead",
        "bright_cyan": "#8fbcbb",
        "bright_white": "#eceff4"
    },
    "monokai": {
        "id": "monokai",
        "name": "Monokai Pro",
        "background": "#272822",
        "foreground": "#f8f8f2",
        "cursor": "#f8f8f0",
        "selection": "#49483e",
        "black": "#272822",
        "red": "#f92672",
        "green": "#a6e22e",
        "yellow": "#f4bf75",
        "blue": "#66d9ef",
        "magenta": "#ae81ff",
        "cyan": "#a1efe4",
        "white": "#f8f8f2",
        "bright_black": "#75715e",
        "bright_red": "#f92672",
        "bright_green": "#a6e22e",
        "bright_yellow": "#f4bf75",
        "bright_blue": "#66d9ef",
        "bright_magenta": "#ae81ff",
        "bright_cyan": "#a1efe4",
        "bright_white": "#f9f8f5"
    },
    "solarized-dark": {
        "id": "solarized-dark",
        "name": "Solarized Dark",
        "background": "#002b36",
        "foreground": "#839496",
        "cursor": "#93a1a1",
        "selection": "#073642",
        "black": "#073642",
        "red": "#dc322f",
        "green": "#859900",
        "yellow": "#b58900",
        "blue": "#268bd2",
        "magenta": "#d33682",
        "cyan": "#2aa198",
        "white": "#eee8d5",
        "bright_black": "#586e75",
        "bright_red": "#cb4b16",
        "bright_green": "#586e75",
        "bright_yellow": "#657b83",
        "bright_blue": "#839496",
        "bright_magenta": "#6c71c4",
        "bright_cyan": "#93a1a1",
        "bright_white": "#fdf6e3"
    },
    "one-dark": {
        "id": "one-dark",
        "name": "One Dark",
        "background": "#1e1e2e",
        "foreground": "#abb2bf",
        "cursor": "#528bff",
        "selection": "#3e4451",
        "black": "#1e1e2e",
        "red": "#e06c75",
        "green": "#98c379",
        "yellow": "#e5c07b",
        "blue": "#61afef",
        "magenta": "#c678dd",
        "cyan": "#56b6c2",
        "white": "#abb2bf",
        "bright_black": "#5c6370",
        "bright_red": "#be5046",
        "bright_green": "#98c379",
        "bright_yellow": "#e5c07b",
        "bright_blue": "#61afef",
        "bright_magenta": "#c678dd",
        "bright_cyan": "#56b6c2",
        "bright_white": "#ffffff"
    },
    "matrix-green": {
        "id": "matrix-green",
        "name": "Matrix Hacker Green",
        "background": "#050d05",
        "foreground": "#00ff66",
        "cursor": "#00ff66",
        "selection": "#003b14",
        "black": "#050d05",
        "red": "#ff4d4d",
        "green": "#00dd55",
        "yellow": "#bbee44",
        "blue": "#00ccaa",
        "magenta": "#cc44ff",
        "cyan": "#00ffbb",
        "white": "#d4ffdf",
        "bright_black": "#005522",
        "bright_red": "#ff6666",
        "bright_green": "#00ff66",
        "bright_yellow": "#ddff55",
        "bright_blue": "#33ffcc",
        "bright_magenta": "#dd77ff",
        "bright_cyan": "#55ffdd",
        "bright_white": "#ffffff"
    },
    "gruvbox-dark": {
        "id": "gruvbox-dark",
        "name": "Gruvbox Dark",
        "background": "#282828",
        "foreground": "#ebdbb2",
        "cursor": "#ebdbb2",
        "selection": "#3c3836",
        "black": "#282828",
        "red": "#cc241d",
        "green": "#98971a",
        "yellow": "#d79921",
        "blue": "#458588",
        "magenta": "#b16286",
        "cyan": "#689d6a",
        "white": "#a89984",
        "bright_black": "#928374",
        "bright_red": "#fb4934",
        "bright_green": "#b8bb26",
        "bright_yellow": "#fabd2f",
        "bright_blue": "#83a598",
        "bright_magenta": "#d3869b",
        "bright_cyan": "#8ec07c",
        "bright_white": "#ebdbb2"
    },
    "vitre-light": {
        "id": "vitre-light",
        "name": "Vitre Light",
        "background": "#f8fafc",
        "foreground": "#0f172a",
        "cursor": "#0284c7",
        "selection": "#bae6fd",
        "black": "#0f172a",
        "red": "#dc2626",
        "green": "#16a34a",
        "yellow": "#d97706",
        "blue": "#0284c7",
        "magenta": "#9333ea",
        "cyan": "#0d9488",
        "white": "#64748b",
        "bright_black": "#94a3b8",
        "bright_red": "#ef4444",
        "bright_green": "#22c55e",
        "bright_yellow": "#eab308",
        "bright_blue": "#38bdf8",
        "bright_magenta": "#c084fc",
        "bright_cyan": "#14b8a6",
        "bright_white": "#f1f5f9"
    }
}

# Compatibility aliases
BUILTIN_THEMES["linos-dark"] = BUILTIN_THEMES["vitre-dark"]
BUILTIN_THEMES["linos-cyberpunk"] = BUILTIN_THEMES["vitre-cyberpunk"]
BUILTIN_THEMES["linos-light"] = BUILTIN_THEMES["vitre-light"]


class ThemeResolver:
    """Resolves and builds full ANSI color arrays and QColor maps for themes."""
    
    @staticmethod
    def get_theme(theme_id: str, custom_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Returns theme definition dictionary."""
        if theme_id == "custom" and custom_data:
            base = dict(BUILTIN_THEMES["vitre-dark"])
            base.update(custom_data)
            base["id"] = "custom"
            base["name"] = custom_data.get("name", "Özel Tema")
            return base
        return BUILTIN_THEMES.get(theme_id, BUILTIN_THEMES.get("vitre-dark", BUILTIN_THEMES.get("linos-dark")))

    @staticmethod
    def get_ansi_colors(theme: Dict[str, Any]) -> List[QColor]:
        """Returns 16-element list of QColor representing standard ANSI 0-15."""
        color_keys = [
            "black", "red", "green", "yellow", "blue", "magenta", "cyan", "white",
            "bright_black", "bright_red", "bright_green", "bright_yellow",
            "bright_blue", "bright_magenta", "bright_cyan", "bright_white"
        ]
        return [QColor(theme.get(k, "#ffffff")) for k in color_keys]

    @staticmethod
    def get_palette_qcolors(theme: Dict[str, Any]) -> Dict[str, QColor]:
        """Returns key colors as QColor objects."""
        return {
            "background": QColor(theme.get("background", "#0b0f19")),
            "foreground": QColor(theme.get("foreground", "#e2e8f0")),
            "cursor": QColor(theme.get("cursor", "#38bdf8")),
            "selection": QColor(theme.get("selection", "#1e3a8a")),
        }
