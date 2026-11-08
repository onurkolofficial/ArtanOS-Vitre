# -*- coding: utf-8 -*-
"""
Vitre Disk Manager (vitre-diskman) - Package Exports
Adheres to Vitre UI & Artan OS Application Architecture.
"""

from src.vitre_diskman.core.models import (
    DiskDrive,
    Partition,
    format_bytes,
    IsoImageInfo,
    WindowsCustomizationOptions,
    detect_iso_info,
)
from src.vitre_diskman.core.backend import DiskManagerBackend, FlashIsoWorker
from src.vitre_diskman.controllers.diskman_controller import DiskmanController
from src.vitre_diskman.layouts import (
    DiskmanSidebar,
    DriveItemCard,
    PartitionMapWidget,
    FS_COLORS,
    DriveOverviewCard,
    PartitionDetailsCard,
    PartitionTableView,
)
from src.vitre_diskman.views import (
    VitreDiskmanWindow,
    DiskmanContentWidget,
    create_diskman_widget,
    CreatePartitionDialog,
    FormatPartitionDialog,
    ResizePartitionDialog,
    FlashIsoDialog,
)

__version__ = "1.0.0.202611"

__all__ = [
    "DiskDrive",
    "Partition",
    "format_bytes",
    "IsoImageInfo",
    "WindowsCustomizationOptions",
    "detect_iso_info",
    "DiskManagerBackend",
    "FlashIsoWorker",
    "DiskmanController",
    "DiskmanSidebar",
    "DriveItemCard",
    "PartitionMapWidget",
    "FS_COLORS",
    "DriveOverviewCard",
    "PartitionDetailsCard",
    "PartitionTableView",
    "VitreDiskmanWindow",
    "DiskmanContentWidget",
    "create_diskman_widget",
    "CreatePartitionDialog",
    "FormatPartitionDialog",
    "ResizePartitionDialog",
    "FlashIsoDialog",
]
