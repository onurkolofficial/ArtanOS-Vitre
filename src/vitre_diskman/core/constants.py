# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Core Constants
Supported file systems, color tokens for partition map visualizer, and device types.
"""

from typing import Dict, List, Tuple
from src.vitre_shell.core.i18n import _

SUPPORTED_FILESYSTEMS: List[str] = [
    "ext4",
    "btrfs",
    "ntfs",
    "vfat",
    "exfat",
    "swap",
]

FILESYSTEM_COLORS: Dict[str, str] = {
    "ext4": "#38bdf8",         # Sky Blue (Linux native)
    "btrfs": "#0ea5e9",        # Deep Blue
    "vfat": "#10b981",         # Emerald Green (EFI / FAT32)
    "fat32": "#10b981",
    "fat16": "#059669",
    "ntfs": "#6366f1",         # Indigo (Windows)
    "exfat": "#8b5cf6",        # Purple
    "swap": "#f59e0b",         # Amber
    "iso9660": "#ec4899",      # Pink
    "unallocated": "#64748b",  # Slate Gray
    "unknown": "#475569",
}

PARTITION_TABLE_TYPES: List[str] = [
    "gpt",
    "msdos",
]

