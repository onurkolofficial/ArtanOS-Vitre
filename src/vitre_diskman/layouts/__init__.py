# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Layouts Package
"""

from src.vitre_diskman.layouts.sidebar import DiskmanSidebar, DriveItemCard
from src.vitre_diskman.layouts.partition_map import PartitionMapWidget, FS_COLORS
from src.vitre_diskman.layouts.details_card import DriveOverviewCard, PartitionDetailsCard
from src.vitre_diskman.layouts.partition_table import PartitionTableView

__all__ = [
    "DiskmanSidebar",
    "DriveItemCard",
    "PartitionMapWidget",
    "FS_COLORS",
    "DriveOverviewCard",
    "PartitionDetailsCard",
    "PartitionTableView",
]

