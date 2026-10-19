# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Data Models & Storage Representations
Provides structured representations of physical disks, partition maps,
file systems, and formatting metadata.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from src.vitre_shell.core.i18n import _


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
            return _("Unallocated Space")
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
        return fs.upper() if fs else _("Unknown")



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


@dataclass
class IsoImageInfo:
    """Detailed inspection metadata about a bootable ISO/IMG image."""
    path: str
    file_name: str
    file_size_bytes: int
    os_type: str                  # "windows", "linux", "unknown"
    display_name: str             # e.g. "Windows 11 (64-bit)" or "Ubuntu 24.04 LTS (Hibrit)"
    arch: str = "x64"             # "x64", "x86", "arm64"
    volume_id: str = ""
    is_windows: bool = False
    is_linux: bool = False
    build_version: str = ""
    partition_scheme_recommended: str = "GPT"

    @property
    def display_size(self) -> str:
        return format_bytes(self.file_size_bytes)

    @property
    def size_bytes(self) -> int:
        return self.file_size_bytes

    @property
    def recommended_scheme(self) -> str:
        return self.partition_scheme_recommended


@dataclass
class WindowsCustomizationOptions:
    """Rufus-like Windows installation customization and bypass tweaks."""
    partition_scheme: str = "GPT"         # "GPT" (UEFI) or "MBR" (BIOS / UEFI)
    target_system: str = "UEFI"           # "UEFI (non CSM)" or "BIOS / UEFI"
    file_system: str = "NTFS"             # "NTFS"
    volume_label: str = "WIN_INSTALL"
    bypass_tpm_secureboot: bool = True    # Bypass Windows 11 TPM 2.0 & Secure Boot
    bypass_online_account: bool = True    # Bypass Microsoft Account (MSA) requirement
    bypass_ram_cpu: bool = True           # Bypass 4GB RAM and unsupported CPU checks
    disable_telemetry: bool = True        # Disable data collection and privacy questions
    create_local_account: bool = True     # Preconfigure local username
    local_username: str = "ArtanUser"     # Default local user


def detect_iso_info(iso_path: str) -> IsoImageInfo:
    """
    Inspects an ISO file, analyzing filename, ISO 9660 volume descriptors,
    and bootloader signatures to distinguish between Windows and Linux images.
    """
    import os
    from pathlib import Path

    p = Path(iso_path)
    file_name = p.name
    size_bytes = 0
    if p.is_file():
        try:
            size_bytes = p.stat().st_size
        except Exception:
            pass

    name_lower = file_name.lower()
    volume_id = ""
    raw_sample = b""

    # Try reading the first 256 KB and sector 16 (0x8000 = 32768)
    if p.is_file() and size_bytes > 32768:
        try:
            with open(iso_path, "rb") as f:
                f.seek(32768)
                pvd = f.read(2048)
                if pvd.startswith(b"\x01CD001"):
                    vol = pvd[40:72].decode("latin1", errors="ignore").strip()
                    volume_id = vol
                f.seek(0)
                raw_sample = f.read(262144)
        except Exception:
            pass

    combined_text = (name_lower + " " + volume_id.lower()).strip()

    # Heuristics for Windows
    is_win = False
    win_version = "Windows"
    arch = "x64"

    win_keywords = [
        "win11", "win10", "win8", "win7", "windows", "winpe", "win_11", "win_10",
        "cccoma", "x64fre", "x86fre", "cpra", "ces_x64", "ir5_ccsa", "sss_x64"
    ]
    if any(k in combined_text for k in win_keywords) or b"sources/boot.wim" in raw_sample or b"sources\\boot.wim" in raw_sample or b"bootmgr.efi" in raw_sample:
        is_win = True
        if "11" in combined_text or (size_bytes > 4800 * 1024 * 1024 and "10" not in combined_text):
            win_version = "Windows 11"
        elif "10" in combined_text:
            win_version = "Windows 10"
        elif "7" in combined_text:
            win_version = "Windows 7"
        elif "8" in combined_text:
            win_version = "Windows 8.1"
        else:
            win_version = "Windows Setup"

        if "arm64" in combined_text:
            arch = "ARM64"
        elif "x86" in combined_text or "32bit" in combined_text or "i386" in combined_text:
            arch = "32-bit"
        else:
            arch = "64-bit"

    # Heuristics for Linux
    is_linux = False
    linux_name = "Linux Dağıtımı"
    linux_distros = {
        "artan": "Artan Linux",
        "ubuntu": "Ubuntu Linux",
        "debian": "Debian GNU/Linux",
        "arch": "Arch Linux",
        "fedora": "Fedora Linux",
        "mint": "Linux Mint",
        "manjaro": "Manjaro Linux",
        "kali": "Kali Linux",
        "pop-os": "Pop!_OS",
        "pop_os": "Pop!_OS",
        "opensuse": "openSUSE",
        "centos": "CentOS Linux",
        "alma": "AlmaLinux",
        "rocky": "Rocky Linux",
        "gentoo": "Gentoo Linux",
        "alpine": "Alpine Linux",
        "void": "Void Linux",
        "clonezilla": "Clonezilla Live"
    }

    if not is_win:
        for dist_key, dist_label in linux_distros.items():
            if dist_key in combined_text:
                is_linux = True
                linux_name = dist_label
                break
        if not is_linux and (b"isolinux" in raw_sample or b"casper" in raw_sample or b"grub" in raw_sample):
            is_linux = True
            linux_name = _("Linux Hybrid Setup Image")

    if is_win:
        os_type = "windows"
        display_name = f"{win_version} ({arch})"
        rec_scheme = "GPT"

    elif is_linux:
        os_type = "linux"
        display_name = f"{linux_name} ({_('Hybrid ISO')})"
        rec_scheme = "MBR"
    else:
        os_type = "unknown"
        display_name = f"{_('Disk Image')} ({file_name})"
        rec_scheme = "GPT"


    return IsoImageInfo(
        path=iso_path,
        file_name=file_name,
        file_size_bytes=size_bytes,
        os_type=os_type,
        display_name=display_name,
        arch=arch,
        volume_id=volume_id,
        is_windows=is_win,
        is_linux=is_linux,
        partition_scheme_recommended=rec_scheme
    )

