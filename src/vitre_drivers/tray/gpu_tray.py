# -*- coding: utf-8 -*-
"""
Vitre Drivers - GPU System Tray Icon
Shows vendor logo (nvidia/intel/amd) in system tray, live tooltip, and menu
with actions to open GPU settings / driver manager. Uses QSystemTrayIcon
so it works in Vitre shell tray area and generic desktops.
"""

import sys
from typing import Optional

from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PySide6.QtCore import QTimer, Signal, QObject, Slot
from PySide6.QtGui import QIcon

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.core.gpu_info import GpuInfoProvider, GpuVendor


def _vendor_icon_name(vendor: GpuVendor) -> str:
    if vendor == GpuVendor.NVIDIA:
        return "gpu_nvidia"
    if vendor == GpuVendor.INTEL:
        return "gpu_intel"
    if vendor == GpuVendor.AMD:
        return "gpu_amd"
    return "gpu"


def _vendor_color(vendor: GpuVendor) -> str:
    if vendor == GpuVendor.NVIDIA:
        return "#76B900"
    if vendor == GpuVendor.INTEL:
        return "#0071C5"
    if vendor == GpuVendor.AMD:
        return "#ED1C24"
    return "#38bdf8"


class GpuTrayIcon(QSystemTrayIcon):
    open_manager_requested = Signal()
    open_gpu_settings_requested = Signal()

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.provider = GpuInfoProvider()
        self._vendor = self.provider.detect_vendor()
        self._live = None

        # Icon
        self._update_icon()

        # Menu
        self.menu = QMenu()
        self._build_menu()
        self.setContextMenu(self.menu)

        self.activated.connect(self._on_activated)

        # Poll timer: 2s for live metrics
        self.timer = QTimer(self)
        self.timer.setInterval(2000)
        self.timer.timeout.connect(self._poll)
        self.timer.start()
        self._poll()

        # Show if system tray available
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.show()

    def _update_icon(self):
        name = _vendor_icon_name(self._vendor)
        color = _vendor_color(self._vendor)
        try:
            icon = SvgIconHelper.icon(name, color, 22)
            self.setIcon(icon)
        except Exception:
            pass
        # Tooltip vendor name
        try:
            vendor_label = {
                GpuVendor.NVIDIA: "NVIDIA",
                GpuVendor.INTEL: "Intel",
                GpuVendor.AMD: "AMD",
                GpuVendor.UNKNOWN: "GPU"
            }.get(self._vendor, "GPU")
            self.setToolTip(f"{vendor_label} — " + _("Vitre Driver Manager"))
        except Exception:
            pass

    def _build_menu(self):
        self.menu.clear()
        # Header disabled action showing live line
        self.act_live = self.menu.addAction(_("Loading..."))
        self.act_live.setEnabled(False)
        self.menu.addSeparator()
        act_gpu = self.menu.addAction(SvgIconHelper.icon("gpu", "#38bdf8", 14), _("Open Graphics Settings"))
        act_gpu.triggered.connect(lambda: self.open_gpu_settings_requested.emit())
        act_mgr = self.menu.addAction(SvgIconHelper.icon("driver", "#38bdf8", 14), _("Open Driver Manager"))
        act_mgr.triggered.connect(lambda: self.open_manager_requested.emit())
        self.menu.addSeparator()
        act_quit = self.menu.addAction(SvgIconHelper.icon("window_close", "#94a3b8", 12), _("Close"))
        act_quit.triggered.connect(lambda: self.hide())

    def _poll(self):
        try:
            info = self.provider.get_live_info()
            self._live = info
            # Update tooltip with live numbers
            tip = f"{info.name}\n{info.utilization:.0f}% • {info.temperature:.0f}°C • {info.vram_used_mb}/{info.vram_total_mb} MB • {info.clock_mhz} MHz"
            self.setToolTip(tip)
            try:
                self.act_live.setText(f"{info.name} — %{info.utilization:.0f}  {info.temperature:.0f}°C")
            except Exception:
                pass
            # Re-detect vendor if unknown initially
            new_vendor = info.vendor
            if new_vendor != self._vendor:
                self._vendor = new_vendor
                self._update_icon()
        except Exception:
            pass

    def _on_activated(self, reason):
        # Left click opens GPU settings, middle opens manager
        if reason == QSystemTrayIcon.Trigger:
            self.open_gpu_settings_requested.emit()
        elif reason == QSystemTrayIcon.MiddleClick:
            self.open_manager_requested.emit()
        elif reason == QSystemTrayIcon.Context:
            pass

    def set_vendor(self, vendor: GpuVendor):
        self._vendor = vendor
        self._update_icon()

    def stop(self):
        try:
            self.timer.stop()
        except Exception:
            pass
        try:
            self.hide()
        except Exception:
            pass


def create_tray_icon(theme=None, parent=None) -> Optional[GpuTrayIcon]:
    """Factory; returns None if tray unavailable (headless tests)."""
    try:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            # Still create but not show — useful for testing
            pass
        tray = GpuTrayIcon(theme=theme, parent=parent)
        # Wire default handlers: open manager / gpu settings via subprocess
        def open_manager():
            try:
                import subprocess, pathlib, sys as _sys
                # Try launching vitre-drivers standalone
                subprocess.Popen([_sys.executable, "src/vitre_drivers/main.py"], start_new_session=True)
            except Exception:
                pass
        def open_gpu():
            try:
                import subprocess, sys as _sys
                subprocess.Popen([_sys.executable, "src/vitre_drivers/main.py", "--gpu-settings"], start_new_session=True)
            except Exception:
                pass
        tray.open_manager_requested.connect(open_manager)
        tray.open_gpu_settings_requested.connect(open_gpu)
        return tray
    except Exception:
        return None
