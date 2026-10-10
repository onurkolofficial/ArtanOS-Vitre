# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Widget Package Exports
"""

from .partition_map import PartitionMapWidget
from .sidebar import DiskmanSidebar
from .details_card import DriveOverviewCard, PartitionDetailsCard
from .partition_table import PartitionTableView
from .dialogs import (
    CreatePartitionDialog, FormatPartitionDialog,
    ResizePartitionDialog, FlashIsoDialog
)

__all__ = [
    "PartitionMapWidget",
    "DiskmanSidebar",
    "DriveOverviewCard",
    "PartitionDetailsCard",
    "PartitionTableView",
    "CreatePartitionDialog",
    "FormatPartitionDialog",
    "ResizePartitionDialog",
    "FlashIsoDialog"
]
