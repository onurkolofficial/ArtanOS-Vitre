# -*- coding: utf-8 -*-
"""
Vitre Drivers - Driver Detector
Parses lspci -k, lsmod, modinfo, dkms status, apt-cache policy to enumerate
system drivers. Cross-platform fallback for Windows/macOS dev preview.
"""

import os
import re
import sys
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple


@dataclass
class DriverEntry:
    """Single hardware + driver record."""
    id: str                      # unique: pci_addr or name
    name: str                    # human readable device name
    vendor: str                  # nvidia / intel / amd / realtek / broadcom ...
    category: str                # graphics / network / audio / other
    pci_addr: str = ""
    device_id: str = ""
    current_driver: str = ""     # active kernel module (e.g. nvidia, i915, amdgpu)
    available_driver: str = ""   # apt package (e.g. nvidia-driver, firmware-iwlwifi)
    version_current: str = ""
    version_available: str = ""
    status: str = "active"       # active | update_available | missing | error
    package: str = ""
    is_open_source: bool = True
    description: str = ""
    icon: str = "driver"         # svg icon name


# Known vendor normalization
_VENDOR_MAP = {
    "nvidia": "nvidia",
    "geforce": "nvidia",
    "intel": "intel",
    "amd": "amd",
    "advanced micro devices": "amd",
    "ati": "amd",
    "radeon": "amd",
    "realtek": "realtek",
    "broadcom": "broadcom",
    "qualcomm": "qualcomm",
    "mediatek": "mediatek",
    "atheros": "atheros",
}

_CATEGORY_KEYWORDS = {
    "graphics": ["vga", "3d controller", "display", "graphics", "gpu"],
    "network": ["network controller", "ethernet controller", "wireless", "wifi", "wlan", "bluetooth"],
    "audio": ["audio device", "multimedia audio", "audio controller", "sound"],
}


def _normalize_vendor(text: str) -> str:
    low = text.lower()
    for k, v in _VENDOR_MAP.items():
        if k in low:
            return v
    return "generic"


def _categorize(class_text: str) -> str:
    low = class_text.lower()
    for cat, keywords in _CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in low:
                return cat
    # Fallback by common driver names
    return "other"


def _run(cmd: List[str], timeout: int = 3) -> Tuple[int, str, str]:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return res.returncode, res.stdout, res.stderr
    except Exception as e:
        return 1, "", str(e)


class DriverDetector:
    """Enumerates drivers via system tools with caching."""

    def __init__(self):
        self._cache: Optional[List[DriverEntry]] = None
        self._cache_time: float = 0

    def detect_all(self, force: bool = False) -> List[DriverEntry]:
        if self._cache is not None and not force and (time.time() - self._cache_time < 30):
            return list(self._cache)

        entries: List[DriverEntry] = []
        if sys.platform.startswith("linux"):
            entries = self._detect_linux()
        if not entries:
            entries = self._fallback_entries()

        # Enrich with apt version info
        try:
            self._enrich_apt_versions(entries)
        except Exception:
            pass

        self._cache = entries
        self._cache_time = time.time()
        return list(entries)

    # ------------------------------------------------------------------ Linux
    def _detect_linux(self) -> List[DriverEntry]:
        entries: List[DriverEntry] = []
        # lspci -k -nn is ideal
        rc, out, _ = _run(["lspci", "-k", "-nn"], timeout=4)
        if rc != 0:
            rc, out, _ = _run(["lspci", "-k"], timeout=4)
        if rc == 0 and out.strip():
            entries = self._parse_lspci(out)
        # Fallback: lspci without -k
        if not entries:
            rc2, out2, _ = _run(["lspci", "-nn"], timeout=4)
            if rc2 == 0:
                entries = self._parse_lspci(out2)

        # Supplementary: lsmod to confirm loaded modules
        lsmod_map = self._lsmod_map()
        for e in entries:
            if e.current_driver and e.current_driver in lsmod_map:
                e.version_current = lsmod_map[e.current_driver].get("version", e.version_current)

        return entries

    def _parse_lspci(self, text: str) -> List[DriverEntry]:
        entries: List[DriverEntry] = []
        # Each device starts with "00:01.0 VGA compatible controller: ..."
        # Following indented lines: "Kernel driver in use: nvidia", "Kernel modules: nvidia, nouveau"
        current: Optional[Dict] = None

        def flush(cur):
            if cur is None:
                return
            vendor = _normalize_vendor(cur.get("vendor_text", ""))
            category = _categorize(cur.get("class_text", ""))
            driver_in_use = cur.get("driver_in_use", "")
            modules = cur.get("modules", [])
            # Choose current driver
            cur_drv = driver_in_use or (modules[0] if modules else "")
            # Package mapping heuristic
            pkg, avail_ver, is_open = self._map_package(cur_drv, vendor, category)
            status = "active" if cur_drv else "missing"
            # Detect update_available via apt later, mark missing if no driver
            icon = "gpu" if category == "graphics" else ("harddrive" if category == "other" else "driver")
            if vendor == "nvidia":
                icon = "gpu_nvidia"
            elif vendor == "intel" and category == "graphics":
                icon = "gpu_intel"
            elif vendor == "amd" and category == "graphics":
                icon = "gpu_amd"

            entries.append(DriverEntry(
                id=cur.get("pci", cur.get("name", "")) or cur.get("name", ""),
                name=cur.get("name", "Unknown Device"),
                vendor=vendor,
                category=category,
                pci_addr=cur.get("pci", ""),
                device_id=cur.get("dev_id", ""),
                current_driver=cur_drv,
                available_driver=pkg,
                version_current=cur.get("version_current", ""),
                version_available=avail_ver,
                status=status,
                package=pkg,
                is_open_source=is_open,
                description=cur.get("desc", ""),
                icon=icon,
            ))

        lines = text.splitlines()
        for raw in lines:
            line = raw.rstrip()
            if not line:
                continue
            # New device: starts with PCI address
            m = re.match(r"^([0-9a-fA-F:.]+)\s+(.+?):\s*(.+)$", line)
            # More precise: "00:02.0 VGA compatible controller [0300]: Intel ..."
            m2 = re.match(r"^([0-9a-fA-F:.]+\.[0-9])\s+(.+?)\s*\[(.+?)\]:\s*(.+)$", line)
            if m2:
                flush(current)
                pci = m2.group(1)
                class_text = m2.group(2)
                vendor_text = m2.group(4)
                name = vendor_text
                # Extract device id in brackets
                dev_id = ""
                dm = re.search(r"\[([0-9a-fA-F]{4}:[0-9a-fA-F]{4})\]", line)
                if dm:
                    dev_id = dm.group(1)
                current = {"pci": pci, "class_text": class_text, "vendor_text": vendor_text, "name": name, "dev_id": dev_id, "driver_in_use": "", "modules": [], "desc": class_text}
                continue
            if m and not line.startswith("\t") and not line.startswith(" "):
                # Generic fallback
                flush(current)
                pci = m.group(1)
                remainder = m.group(2) + ": " + m.group(3)
                # Heuristic split
                current = {"pci": pci, "class_text": remainder, "vendor_text": remainder, "name": remainder, "dev_id": "", "driver_in_use": "", "modules": [], "desc": remainder}
                continue
            if current is not None:
                low = line.strip().lower()
                if low.startswith("kernel driver in use:"):
                    drv = line.split(":", 1)[1].strip().split()[0] if ":" in line else ""
                    current["driver_in_use"] = drv
                elif low.startswith("kernel modules:"):
                    mods = line.split(":", 1)[1].strip().split(",")
                    current["modules"] = [x.strip() for x in mods if x.strip()]
                elif low.startswith("subsystem:"):
                    pass

        flush(current)
        return entries

    def _lsmod_map(self) -> Dict[str, Dict]:
        rc, out, _ = _run(["lsmod"], timeout=2)
        mp: Dict[str, Dict] = {}
        if rc != 0:
            return mp
        for line in out.splitlines()[1:]:
            parts = line.split()
            if not parts:
                continue
            mod = parts[0]
            mp[mod] = {"raw": line}
            # Try modinfo version
            rc2, out2, _ = _run(["modinfo", "-F", "version", mod], timeout=1)
            if rc2 == 0 and out2.strip():
                mp[mod]["version"] = out2.strip().splitlines()[0]
        return mp

    def _map_package(self, driver: str, vendor: str, category: str) -> Tuple[str, str, bool]:
        """Heuristic mapping kernel module -> Debian package."""
        drv = (driver or "").lower()
        vendor = vendor.lower()
        # Graphics
        if category == "graphics":
            if vendor == "nvidia" or drv in ("nvidia", "nvidia_current", "nouveau"):
                # Prefer nvidia-driver meta
                return ("nvidia-driver", "", False)
            if vendor == "amd" or drv in ("amdgpu", "radeon"):
                return ("firmware-amd-graphics", "", True)
            if vendor == "intel" or drv in ("i915", "xe", "i965"):
                return ("firmware-misc-nonfree", "", True)
        if category == "network":
            if "iwlwifi" in drv or "iwl" in drv:
                return ("firmware-iwlwifi", "", True)
            if "r8169" in drv or "r8168" in drv:
                return ("firmware-realtek", "", True)
            if "ath" in drv:
                return ("firmware-atheros", "", True)
        if category == "audio":
            if "snd" in drv:
                return ("firmware-sof-signed", "", True)
        # Generic
        if drv:
            return (f"firmware-{drv}", "", True)
        return ("", "", True)

    def _enrich_apt_versions(self, entries: List[DriverEntry]):
        """Query apt-cache policy for available version if apt present."""
        if not shutil.which("apt-cache"):
            return
        for e in entries:
            if not e.package:
                continue
            rc, out, _ = _run(["apt-cache", "policy", e.package], timeout=2)
            if rc != 0 or not out:
                continue
            # Parse: Candidate: 550.163.01-1
            cand = ""
            inst = ""
            for line in out.splitlines():
                s = line.strip()
                if s.startswith("Candidate:"):
                    cand = s.split(":", 1)[1].strip()
                elif s.startswith("Installed:"):
                    inst = s.split(":", 1)[1].strip()
            if cand and cand != "(none)":
                e.version_available = cand
                # Installed version as current if not set
                if not e.version_current and inst and inst != "(none)":
                    e.version_current = inst
                # Status logic
                if inst == "(none)" or not inst:
                    e.status = "missing"
                elif cand != inst:
                    e.status = "update_available"
                else:
                    e.status = "active"

    # ------------------------------------------------------------------ Fallback
    def _fallback_entries(self) -> List[DriverEntry]:
        """Demo / Windows fallback so UI is usable in preview."""
        demo = [
            DriverEntry(
                id="0000:01:00.0", name="NVIDIA GeForce RTX 4060", vendor="nvidia",
                category="graphics", pci_addr="01:00.0", device_id="10de:2882",
                current_driver="nvidia", available_driver="nvidia-driver",
                version_current="550.163.01", version_available="550.163.01",
                status="active", package="nvidia-driver", is_open_source=False,
                description="VGA compatible controller", icon="gpu_nvidia"
            ),
            DriverEntry(
                id="0000:00:02.0", name="Intel UHD Graphics 770", vendor="intel",
                category="graphics", pci_addr="00:02.0", device_id="8086:4680",
                current_driver="i915", available_driver="firmware-misc-nonfree",
                version_current="6.8.0", version_available="6.8.0",
                status="active", package="firmware-misc-nonfree", is_open_source=True,
                description="VGA compatible controller", icon="gpu_intel"
            ),
            DriverEntry(
                id="0000:00:14.3", name="Intel Wi-Fi 6 AX211", vendor="intel",
                category="network", pci_addr="00:14.3", device_id="8086:51f0",
                current_driver="iwlwifi", available_driver="firmware-iwlwifi",
                version_current="20240220", version_available="20241210",
                status="update_available", package="firmware-iwlwifi", is_open_source=True,
                description="Network controller", icon="driver"
            ),
            DriverEntry(
                id="0000:00:1f.3", name="Intel Alder Lake HD Audio", vendor="intel",
                category="audio", pci_addr="00:1f.3", device_id="8086:51c8",
                current_driver="snd_hda_intel", available_driver="firmware-sof-signed",
                version_current="2.2.8", version_available="2.2.8",
                status="active", package="firmware-sof-signed", is_open_source=True,
                description="Audio device", icon="driver"
            ),
            DriverEntry(
                id="0000:03:00.0", name="Realtek RTL8125 2.5GbE", vendor="realtek",
                category="network", pci_addr="03:00.0", device_id="10ec:8125",
                current_driver="r8169", available_driver="firmware-realtek",
                version_current="20240220", version_available="20240220",
                status="active", package="firmware-realtek", is_open_source=True,
                description="Ethernet controller", icon="driver"
            ),
        ]
        # Optionally add AMD demo if no nvidia present
        return demo
