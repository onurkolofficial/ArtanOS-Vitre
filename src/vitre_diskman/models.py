# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Data Models & Storage Representations
Provides structured representations of physical disks, partition maps,
file systems, and formatting metadata.
"""

from dataclasses import dataclass, field
from typing import List, Optional


def format_bytes(num_bytes: int) -> str:
    """Formats byte counts into human-readable strings (B, KB, MB, GB, TB)."""
    if num_bytes is None or num_bytes < 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    value = float(num_bytes)
    idx = 0
    while value >= 1024.0 and idx < len(units) - 1:
        value /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(value)} B"
    elif value >= 100:
        return f"{value:.1f} {units[idx]}"
    else:
        return f"{value:.2f} {units[idx]}"


@dataclass
class Partition:
    """Represents a single partition or unallocated slice on a storage device."""
    name: str                           # e.g. "sda1", "nvme0n1p2", "unallocated-1"
    path: str                           # e.g. "/dev/sda1" or ""
    label: str = ""                     # e.g. "ArtanOS", "EFI System", "Data"
    filesystem: str = "ext4"            # "ext4", "ntfs", "vfat", "btrfs", "exfat", "swap", "unallocated"
    size_bytes: int = 0
    used_bytes: int = 0
    mount_point: Optional[str] = None   # e.g. "/", "/boot/efi", "/media/user/USB"
    uuid: str = ""
    is_boot: bool = False
    is_system: bool = False             # Is root partition "/" or critical OS part
    is_unallocated: bool = False        # Represents unpartitioned free space
    start_sector: int = 0
    end_sector: int = 0
    read_only: bool = False

    @property
    def free_bytes(self) -> int:
        if self.is_unallocated:
            return self.size_bytes
        return max(0, self.size_bytes - self.used_bytes)

    @property
    def is_mounted(self) -> bool:
        return bool(self.mount_point)

    @property
    def usage_percent(self) -> float:
        if self.size_bytes <= 0 or self.is_unallocated:
            return 0.0
        return min(100.0, max(0.0, (self.used_bytes / self.size_bytes) * 100.0))

    @property
    def display_size(self) -> str:
        return format_bytes(self.size_bytes)

    @property
    def display_used(self) -> str:
        return format_bytes(self.used_bytes)

    @property
    def display_free(self) -> str:
        return format_bytes(self.free_bytes)

    @property
    def filesystem_display(self) -> str:
        fs = (self.filesystem or "").lower()
        if self.is_unallocated:
            return "Ayrılmamış Alan"
        if fs in ("vfat", "fat32", "fat16", "fat"):
            return "FAT32"
        if fs == "ntfs":
            return "NTFS"
        if fs == "ext4":
            return "ext4"
        if fs == "ext3":
            return "ext3"
        if fs == "btrfs":
            return "Btrfs"
        if fs == "exfat":
            return "exFAT"
        if fs == "swap":
            return "Linux Swap"
        if fs == "iso9660":
            return "ISO 9660"
        return fs.upper() if fs else "Bilinmiyor"


@dataclass
class DiskDrive:
    """Represents a physical or virtual block storage device."""
    name: str                           # e.g. "sda", "nvme0n1", "sdb"
    path: str                           # e.g. "/dev/sda"
    model: str = "Storage Device"       # e.g. "Samsung SSD 980 PRO 1TB"
    vendor: str = ""
    serial: str = ""
    size_bytes: int = 0
    drive_type: str = "SSD"             # "NVMe SSD", "SATA SSD", "HDD", "USB Flash Drive", "Virtual Disk"
    partition_table: str = "GPT"        # "GPT", "MBR", "None"
    is_removable: bool = False          # USB flash drive or memory card
    is_system: bool = False             # Contains root filesystem
    is_read_only: bool = False
    smart_status: str = "İyi / Sağlıklı"
    temperature_c: Optional[int] = None
    partitions: List[Partition] = field(default_factory=list)

    @property
    def display_size(self) -> str:
        return format_bytes(self.size_bytes)

    @property
    def total_allocated_bytes(self) -> int:
        return sum(p.size_bytes for p in self.partitions if not p.is_unallocated)

    @property
    def unallocated_bytes(self) -> int:
        unallocated_parts = sum(p.size_bytes for p in self.partitions if p.is_unallocated)
        if unallocated_parts > 0:
            return unallocated_parts
        return max(0, self.size_bytes - self.total_allocated_bytes)

    @property
    def used_bytes(self) -> int:
        return sum(p.used_bytes for p in self.partitions if not p.is_unallocated)

    @property
    def usage_percent(self) -> float:
        if self.size_bytes <= 0:
            return 0.0
        return min(100.0, max(0.0, (self.used_bytes / self.size_bytes) * 100.0))

    def get_layout_slices(self) -> List[Partition]:
        """
        Returns an ordered list of slices for the visual partition map,
        inserting synthetic unallocated slices if partitions don't fill the drive.
        """
        if not self.partitions:
            if self.size_bytes > 0:
                return [Partition(
                    name=f"{self.name}-free",
                    path="",
                    label="",
                    filesystem="unallocated",
                    size_bytes=self.size_bytes,
                    is_unallocated=True
                )]
            return []

        # Check if unallocated is already modeled
        has_unallocated = any(p.is_unallocated for p in self.partitions)
        if has_unallocated:
            return list(self.partitions)

        slices = list(self.partitions)
        remaining = self.size_bytes - self.total_allocated_bytes
        # Add free space at the end if remaining is significant (> 10 MB)
        if remaining > 10 * 1024 * 1024:
            slices.append(Partition(
                name=f"{self.name}-free",
                path="",
                label="",
                filesystem="unallocated",
                size_bytes=remaining,
                is_unallocated=True
            ))
        return slices
