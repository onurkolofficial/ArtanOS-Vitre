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
    # Öncelik sırası önemli: spesifik kategoriler önce eşleşmeli
    "bluetooth": ["bluetooth"],
    "processor": ["processor", "host bridge", "cpu", "central processor"],
    "storage": ["sata controller", "sata", "nvme", "non-volatile memory", "mass storage", "raid bus controller", "raid", "storage controller", "ide interface"],
    "monitors": ["monitor", "display controller", "panel"],
    "mouse_keyboard": ["input device", "mouse", "keyboard", "hid", "pointing device"],
    "camera": ["camera", "imaging device", "webcam", "multimedia controller", "video capture"],
    "power": ["battery", "power", "smbus", "signal processing controller", "power management"],
    "usb": ["usb controller", "usb host", "xhci", "ehci", "ohci", "uhci", "usb"],
    "graphics": ["vga", "3d controller", "display", "graphics", "gpu"],
    "network": ["network controller", "ethernet controller", "wireless", "wifi", "wlan"],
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


def _categorize_combined(class_text: str, vendor_text: str = "", name: str = "", driver: str = "") -> str:
    """Birleşik metin üzerinden kategori tespiti (lspci name + class + driver)."""
    combined = f"{class_text} {vendor_text} {name} {driver}".lower()
    for cat, keywords in _CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in combined:
                return cat
    # Driver ismine göre ek heuristik
    drv = (driver or "").lower()
    if drv in ("btusb", "bluetooth", "btrtl", "btintel", "btbcm"):
        return "bluetooth"
    if drv in ("uvcvideo",):
        return "camera"
    if drv in ("usbhid", "hid_generic", "psmouse", "atkbd"):
        return "mouse_keyboard"
    if drv in ("xhci_hcd", "ehci_pci", "ohci_pci", "uhci_hcd"):
        return "usb"
    if drv in ("nvme", "ahci", "sd_mod", "sr_mod"):
        return "storage"
    if drv in ("processor",):
        return "processor"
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
        # Demo veriler kaldırıldı — yalnızca gerçek sistemden algılananlar gösterilir
        # if not entries:
        #     entries = self._fallback_entries()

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

        # Supplementary: lsusb for USB / Bluetooth / Camera / Mouse-Keyboard
        try:
            usb_entries = self._detect_lsusb()
            # Avoid duplicates by pci_addr/id
            existing_ids = {e.id for e in entries}
            for ue in usb_entries:
                if ue.id not in existing_ids:
                    entries.append(ue)
        except Exception:
            pass

        # Supplementary: lscpu / /proc/cpuinfo for processor
        try:
            cpu_entries = self._detect_cpu()
            existing_ids = {e.id for e in entries}
            for ce in cpu_entries:
                if ce.id not in existing_ids:
                    entries.append(ce)
        except Exception:
            pass

        # Supplementary: lsblk / storage
        try:
            stor_entries = self._detect_storage()
            existing_ids = {e.id for e in entries}
            for se in stor_entries:
                if se.id not in existing_ids:
                    entries.append(se)
        except Exception:
            pass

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
            driver_in_use = cur.get("driver_in_use", "")
            modules = cur.get("modules", [])
            # Birleşik kategori tespiti (class + vendor + name + driver)
            category = _categorize_combined(
                cur.get("class_text", ""),
                cur.get("vendor_text", ""),
                cur.get("name", ""),
                driver_in_use or (modules[0] if modules else "")
            )
            # Choose current driver
            cur_drv = driver_in_use or (modules[0] if modules else "")
            # Package mapping heuristic
            pkg, avail_ver, is_open = self._map_package(cur_drv, vendor, category)
            status = "active" if cur_drv else "missing"
            # Detect update_available via apt later, mark missing if no driver
            # Kategori-ikon haritası
            _ICON_MAP = {
                "bluetooth": "bluetooth",
                "processor": "cpu",
                "storage": "harddrive",
                "monitors": "display",
                "mouse_keyboard": "keyboard",
                "camera": "camera",
                "power": "battery",
                "usb": "usb",
                "graphics": "gpu",
                "network": "wifi",
                "audio": "volume_high",
                "other": "driver",
            }
            icon = _ICON_MAP.get(category, "driver")
            if vendor == "nvidia" and category == "graphics":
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
        # Yeni kategoriler
        if category == "bluetooth":
            if "btusb" in drv or "bluetooth" in drv or not drv:
                return ("firmware-iwlwifi" if "intel" in vendor else "firmware-realtek" if "realtek" in vendor else "bluez-firmware", "", True)
            return ("bluez", "", True)
        if category == "processor":
            if "intel" in vendor or "intel" in drv:
                return ("intel-microcode", "", False if "intel" in vendor else True)
            if "amd" in vendor:
                return ("amd64-microcode", "", True)
            return ("firmware-misc-nonfree", "", True)
        if category == "storage":
            if "nvme" in drv:
                return ("firmware-misc-nonfree", "", True)
            if "ahci" in drv or "sata" in drv:
                return ("firmware-misc-nonfree", "", True)
            return ("firmware-misc-nonfree", "", True)
        if category == "monitors":
            return ("firmware-misc-nonfree", "", True)
        if category == "mouse_keyboard":
            return ("xserver-xorg-input-all", "", True)
        if category == "camera":
            return ("firmware-misc-nonfree", "", True)
        if category == "power":
            return ("firmware-misc-nonfree", "", True)
        if category == "usb":
            return ("usbutils", "", True)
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

    # ------------------------------------------------------------------ lsusb / cpu / storage helpers
    def _detect_lsusb(self) -> List[DriverEntry]:
        entries: List[DriverEntry] = []
        rc, out, _ = _run(["lsusb"], timeout=3)
        if rc != 0 or not out.strip():
            return entries
        for line in out.splitlines():
            # Bus 001 Device 002: ID 8087:0024 Intel Corp. Integrated Rate Matching Hub
            m = re.match(r"Bus\s+(\d+)\s+Device\s+(\d+):\s+ID\s+([0-9a-fA-F]{4}:[0-9a-fA-F]{4})\s+(.+)", line)
            if not m:
                continue
            bus, dev, dev_id, name = m.groups()
            low = name.lower()
            vendor = _normalize_vendor(name)
            # Kategorize lsusb name
            if "bluetooth" in low:
                cat = "bluetooth"
                drv = "btusb"
                icon = "bluetooth"
                pkg = "bluez"
            elif "camera" in low or "webcam" in low or "imaging" in low:
                cat = "camera"
                drv = "uvcvideo"
                icon = "camera"
                pkg = "firmware-misc-nonfree"
            elif "mouse" in low or "keyboard" in low or "logitech" in low and ("receiver" in low or "unifying" in low):
                cat = "mouse_keyboard"
                drv = "usbhid"
                icon = "keyboard"
                pkg = "xserver-xorg-input-all"
            elif "wireless" in low or "wifi" in low:
                cat = "network"
                drv = "usbhid"
                icon = "wifi"
                pkg = "firmware-iwlwifi"
            else:
                # Generic USB device
                if "hub" in low:
                    continue  # skip hubs
                # Heuristic: if not matched, count as usb
                cat = "usb"
                drv = "usbhid"
                icon = "usb"
                pkg = "usbutils"
                # More precise for HID
                if "hid" in low or "receiver" in low:
                    cat = "mouse_keyboard"
                    icon = "keyboard"
                    pkg = "xserver-xorg-input-all"

            entries.append(DriverEntry(
                id=f"usb:{bus}:{dev}:{dev_id}",
                name=name.strip(),
                vendor=vendor,
                category=cat,
                pci_addr=f"{bus}:{dev}",
                device_id=dev_id,
                current_driver=drv,
                available_driver=pkg,
                version_current="",
                version_available="",
                status="active",
                package=pkg,
                is_open_source=True,
                description="USB Device",
                icon=icon,
            ))
        return entries

    def _detect_cpu(self) -> List[DriverEntry]:
        entries: List[DriverEntry] = []
        # /proc/cpuinfo
        try:
            if os.path.exists("/proc/cpuinfo"):
                with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
                    txt = f.read()
                m = re.search(r"model name\s+:\s*(.+)", txt)
                if m:
                    model = m.group(1).strip()
                    vendor = "intel" if "intel" in model.lower() else "amd" if "amd" in model.lower() else "generic"
                    icon = "cpu"
                    pkg = "intel-microcode" if vendor == "intel" else "amd64-microcode" if vendor == "amd" else "firmware-misc-nonfree"
                    entries.append(DriverEntry(
                        id="cpu:0",
                        name=model,
                        vendor=vendor,
                        category="processor",
                        pci_addr="",
                        device_id="",
                        current_driver="processor",
                        available_driver=pkg,
                        version_current="",
                        version_available="",
                        status="active",
                        package=pkg,
                        is_open_source=True,
                        description="Processor",
                        icon=icon,
                    ))
                    return entries
        except Exception:
            pass
        # lscpu fallback
        rc, out, _ = _run(["lscpu"], timeout=2)
        if rc == 0 and out.strip():
            model = ""
            for line in out.splitlines():
                if "Model name" in line:
                    model = line.split(":", 1)[1].strip() if ":" in line else line
                    break
            if model:
                vendor = "intel" if "intel" in model.lower() else "amd" if "amd" in model.lower() else "generic"
                pkg = "intel-microcode" if vendor == "intel" else "amd64-microcode" if vendor == "amd" else ""
                entries.append(DriverEntry(
                    id="cpu:0", name=model, vendor=vendor, category="processor",
                    pci_addr="", device_id="", current_driver="processor",
                    available_driver=pkg, status="active", package=pkg,
                    is_open_source=True, description="Processor", icon="cpu"
                ))
        return entries

    def _detect_storage(self) -> List[DriverEntry]:
        entries: List[DriverEntry] = []
        rc, out, _ = _run(["lsblk", "-d", "-o", "NAME,MODEL,SIZE,TRAN,ROTA"], timeout=2)
        if rc != 0 or not out.strip():
            return entries
        lines = out.splitlines()
        if len(lines) < 2:
            return entries
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if not parts:
                continue
            name = parts[0]
            # naive parse: NAME MODEL...
            # lsblk output variable; use regex for robustness is complex, keep simple
            model = " ".join(parts[1:-2]) if len(parts) > 3 else " ".join(parts[1:])
            tran = parts[-2] if len(parts) >= 2 else ""
            # ROTA last
            vendor = _normalize_vendor(model)
            desc = f"Storage ({tran})" if tran else "Storage"
            pkg = "firmware-misc-nonfree"
            icon = "harddrive"
            cat = "storage"
            # Monitör değil, depolama
            entries.append(DriverEntry(
                id=f"storage:{name}",
                name=model.strip() or f"/dev/{name}",
                vendor=vendor,
                category=cat,
                pci_addr="",
                device_id="",
                current_driver="sd_mod" if tran == "sata" else "nvme" if tran == "nvme" else "ahci",
                available_driver=pkg,
                version_current="",
                version_available="",
                status="active",
                package=pkg,
                is_open_source=True,
                description=desc,
                icon=icon,
            ))
        return entries

    # ------------------------------------------------------------------ Fallback (demo kaldırıldı)
    def _fallback_entries(self) -> List[DriverEntry]:
        """Demo veriler kaldırıldı — yalnızca gerçek sistemden algılama yapılır."""
        return []

