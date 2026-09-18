# -*- coding: utf-8 -*-
"""
Vitre Shell - GPU Tray Service
In-process live GPU vendor detection + polling for panel pill & tray flyout.
Reuses vitre_drivers backend but runs inside shell process for zero extra process.
"""

import sys
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, Signal

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from src.vitre_drivers.backend.gpu_info import GpuInfoProvider, GpuVendor, GpuLiveInfo
    HAS_DRIVER_BACKEND = True
except Exception:
    HAS_DRIVER_BACKEND = False
    GpuVendor = None
    GpuLiveInfo = None
    GpuInfoProvider = None


class GpuTrayService(QObject):
    """
    Singleton-like service: polls GPU live info every 2s, emits gpu_updated.
    Also publishes via event_bus for panel & flyout listeners.
    """
    gpu_updated = Signal(object)  # GpuLiveInfo

    def __init__(self, parent=None):
        super().__init__(parent)
        self.provider = None
        self.vendor = None
        self.live: object = None
        self._timer: QTimer | None = None
        self._available = False

        if HAS_DRIVER_BACKEND and GpuInfoProvider is not None:
            try:
                self.provider = GpuInfoProvider()
                self.vendor = self.provider.detect_vendor()
                self._available = True
            except Exception:
                self.provider = None
                self._available = False

    def start(self, interval_ms: int = 2000):
        if not self._available or self.provider is None:
            return False
        if self._timer is not None and self._timer.isActive():
            return True
        self._timer = QTimer(self)
        self._timer.setInterval(max(800, int(interval_ms)))
        self._timer.timeout.connect(self._poll)
        self._timer.start()
        # Immediate poll
        self._poll()
        return True

    def stop(self):
        if self._timer is not None:
            try:
                self._timer.stop()
            except Exception:
                pass
            self._timer = None

    def _poll(self):
        if self.provider is None:
            return
        try:
            info = self.provider.get_live_info()
            self.live = info
            self.vendor = info.vendor
            self.gpu_updated.emit(info)
            # Also publish via event_bus for decoupled widgets
            try:
                from src.vitre_shell.core.event_bus import bus
                bus.emit("gpu_updated", info)
            except Exception:
                pass
        except Exception:
            pass

    def get_vendor(self):
        return self.vendor

    def get_live(self):
        return self.live

    def is_available(self) -> bool:
        return bool(self._available)


# Global singleton accessor
_gpu_tray_service: GpuTrayService | None = None

def get_gpu_tray_service(parent=None) -> GpuTrayService:
    global _gpu_tray_service
    if _gpu_tray_service is None:
        _gpu_tray_service = GpuTrayService(parent=parent)
    elif parent is not None and _gpu_tray_service.parent() is None:
        try:
            _gpu_tray_service.setParent(parent)
        except Exception:
            pass
    return _gpu_tray_service

def get_drivers_icon_name() -> str:
    """
    Returns the icon name for vitre-drivers based on current GPU vendor.
    Used so the system tray / dock / launcher shows nvidia/intel/amd logo
    instead of generic 'driver' when a vendor is detected.
    """
    try:
        svc = get_gpu_tray_service()
        v = getattr(svc, "vendor", None)
        if v is None and getattr(svc, "provider", None) is not None:
            try:
                v = svc.provider.detect_vendor()
            except Exception:
                v = None
        vs = str(getattr(v, "value", v or "")).lower() if v is not None else ""
        if vs == "nvidia":
            return "gpu_nvidia"
        if vs == "intel":
            return "gpu_intel"
        if vs == "amd":
            return "gpu_amd"
    except Exception:
        pass
    return "driver"

def get_drivers_icon_color() -> str:
    name = get_drivers_icon_name()
    if name == "gpu_nvidia":
        return "#76B900"
    if name == "gpu_intel":
        return "#0071C5"
    if name == "gpu_amd":
        return "#ED1C24"
    return "#38bdf8"

# Eager singleton for imports
gpu_tray_service = get_gpu_tray_service()
