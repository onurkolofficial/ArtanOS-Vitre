# -*- coding: utf-8 -*-
"""
Vitre Drivers - Core Constants & Metadata
Defines categories, device icons, vendor mappings, and status styling.
"""

from typing import Dict, List, Tuple
from src.vitre_shell.core.i18n import _

CATEGORIES: List[Tuple[str, str, str]] = [
    ("overview", "Overview", "activity"),
    ("updater", "Updater", "download"),
    ("graphics", "Graphics Cards", "gpu"),
    ("network", "Network Devices", "wifi"),
    ("audio", "Audio Devices", "volume_high"),
    ("bluetooth", "Bluetooth", "bluetooth"),
    ("processor", "Processor", "cpu"),
    ("storage", "Storage", "harddrive"),
    ("monitors", "Monitors", "display"),
    ("mouse_keyboard", "Mouse and Keyboard", "keyboard"),
    ("camera", "Camera", "camera"),
    ("power", "Power", "battery"),
    ("usb", "USB", "usb"),
    ("other", "Other Devices", "harddrive"),
]

STATUS_COLORS: Dict[str, str] = {
    "active": "#10b981",            # Green
    "update_available": "#f59e0b",  # Amber / Warning
    "missing": "#ef4444",           # Red / Danger
    "error": "#ef4444",
}

STATUS_LABELS: Dict[str, str] = {
    "active": "Active",
    "update_available": "Update Available",
    "missing": "Missing",
    "error": "Error",
}

VENDOR_COLORS: Dict[str, str] = {
    "nvidia": "#10b981",   # NVIDIA Green
    "amd": "#ef4444",      # AMD Red
    "intel": "#38bdf8",    # Intel Blue
    "realtek": "#6366f1",  # Indigo
    "broadcom": "#ec4899", # Pink
    "qualcomm": "#8b5cf6", # Purple
}

