# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Views Package
"""

from src.vitre_diskman.views.main_window import (
    VitreDiskmanWindow,
    DiskmanContentWidget,
    create_diskman_widget,
)
from src.vitre_diskman.views.dialogs import (
    CreatePartitionDialog,
    FormatPartitionDialog,
    ResizePartitionDialog,
    FlashIsoDialog,
)

__all__ = [
    "VitreDiskmanWindow",
    "DiskmanContentWidget",
    "create_diskman_widget",
    "CreatePartitionDialog",
    "FormatPartitionDialog",
    "ResizePartitionDialog",
    "FlashIsoDialog",
]

