# -*- coding: utf-8 -*-
"""
Vitre Terminal - Core Constants & Configuration Defaults
Defines application identities, metrics, enums, default configuration and shortcuts.
"""

from enum import Enum
from typing import Dict, Any, List
from src.vitre_shell.core.i18n import _

APP_ID = "vitre-terminal"
APP_TITLE = _("Terminal")
APP_VERSION = "1.0.0.202611"

# Layout Metrics
DEFAULT_WIDTH = 840
DEFAULT_HEIGHT = 520
MIN_WIDTH = 480
MIN_HEIGHT = 320
RESIZE_MARGIN = 8


class CursorShape(str, Enum):
    BLOCK = "block"
    BEAM = "beam"
    UNDERLINE = "underline"


class BellMode(str, Enum):
    NONE = "none"
    VISUAL = "visual"
    SOUND = "sound"


class WorkingDirMode(str, Enum):
    HOME = "home"
    LAST = "last"
    CUSTOM = "custom"


DEFAULT_CONFIG: Dict[str, Any] = {
    # Typography
    "font_family": "JetBrains Mono, Fira Code, DejaVu Sans Mono, Cascadia Code, Consolas, monospace",
    "font_size": 13,
    "line_height": 1.2,

    # Theme & Visuals
    "theme": "vitre-dark",
    "opacity": 0.63,
    "blur_enabled": True,
    "cursor_shape": "beam",  # "block", "beam", "underline"
    "cursor_blink": True,

    # Shell & Environment
    "shell": "",  # Empty means auto-detect (/bin/bash, powershell, etc.)
    "working_dir_mode": "home",  # "home", "last", "custom"
    "custom_working_dir": "",
    "scrollback_lines": 10000,

    # Interaction & Audio
    "bell_mode": "visual",  # "none", "visual", "sound"
    "copy_on_select": False,
    "paste_on_right_click": False,
    "close_tab_on_exit": True,
    "confirm_close_multiple_tabs": True,

    # Custom Theme Overrides (if theme == "custom")
    "custom_theme": {
        "name": "Custom",
        "background": "#0f172a",
        "foreground": "#e2e8f0",
        "cursor": "#38bdf8",
        "selection": "#1e3a8a",
        "black": "#0f172a",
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
    }
}

DEFAULT_QUICK_COMMANDS: List[Dict[str, str]] = [
    {
        "id": "sys_resources",
        "title": _("System Resources (top / htop)"),
        "command_linux": "htop\n",
        "command_win": "Get-Process\n",
        "icon": "sliders"
    },
    {
        "id": "disk_usage",
        "title": _("Disk Usage (df -h)"),
        "command_linux": "df -h\n",
        "command_win": "Get-PSDrive\n",
        "icon": "folder"
    },
    {
        "id": "memory_status",
        "title": _("Memory Status (free -m)"),
        "command_linux": "free -m\n",
        "command_win": "Get-CimInstance Win32_OperatingSystem\n",
        "icon": "battery"
    },
    {
        "id": "network_info",
        "title": _("Network Info (ip addr)"),
        "command_linux": "ip addr\n",
        "command_win": "ipconfig\n",
        "icon": "network"
    },
    {
        "id": "system_info",
        "title": _("System Information (uname -a / neofetch)"),
        "command_linux": "uname -a\n",
        "command_win": "systeminfo\n",
        "icon": "info"
    },
    {
        "id": "clear_screen",
        "title": _("Clear Screen (clear)"),
        "command_linux": "clear\n",
        "command_win": "cls\n",
        "icon": "refresh"
    },
]

SHORTCUTS_MAP = [
    ("Open New Tab", "Ctrl + Shift + T"),
    ("Close Active Tab", "Ctrl + Shift + W"),
    ("Switch to Next Tab", "Ctrl + Tab"),
    ("Switch to Previous Tab", "Ctrl + Shift + Tab"),
    ("Switch to Specific Tab", "Alt + 1 ... 9"),
    ("Paste Clipboard to Terminal", "Ctrl + Shift + V"),
    ("Copy Selected Text", "Ctrl + Shift + C"),
    ("Select All Output", "Ctrl + Shift + A"),
    ("Find / Search Text in Terminal", "Ctrl + Shift + F"),
    ("Zoom In / Increase Font Size", "Ctrl + +"),
    ("Zoom Out / Decrease Font Size", "Ctrl + -"),
    ("Reset Font Size (13pt)", "Ctrl + 0"),
    ("Open Horizontal Split", "Ctrl + Shift + O"),
    ("Open Vertical Split", "Ctrl + Shift + E"),
    ("Clear Screen", "Ctrl + L"),
    ("Interrupt Running Process (SIGINT)", "Ctrl + C"),
    ("Close Session (EOF)", "Ctrl + D"),
]
