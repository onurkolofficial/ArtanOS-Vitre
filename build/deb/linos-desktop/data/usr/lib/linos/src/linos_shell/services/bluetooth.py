"""
LinOS Desktop Environment - Bluetooth Service
Controls Bluetooth state and devices via bluetoothctl / BlueZ.
"""

import subprocess
import shutil
import logging
from typing import List, Dict
from ..core.event_bus import bus

logger = logging.getLogger("LinOS.Bluetooth")


class BluetoothService:
    def __init__(self):
        self._enabled = True
        self._devices: List[Dict[str, any]] = []
        self._has_bt = shutil.which("bluetoothctl") is not None
        self.refresh()

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    @property
    def devices(self) -> List[Dict[str, any]]:
        return self._devices

    def refresh(self) -> None:
        if self._has_bt:
            try:
                out = subprocess.check_output(["bluetoothctl", "show"], text=True, timeout=1.0)
                self._enabled = "Powered: yes" in out
                dev_out = subprocess.check_output(["bluetoothctl", "devices", "Connected"], text=True, timeout=1.0)
                devs = []
                for line in dev_out.splitlines():
                    parts = line.split(" ", 2)
                    if len(parts) >= 3:
                        devs.append({"mac": parts[1], "name": parts[2], "connected": True})
                self._devices = devs
                bus.emit("bluetooth_changed", {"enabled": self._enabled, "devices": self._devices})
                return
            except Exception as e:
                logger.debug(f"bluetoothctl error: {e}")

        # Fallback simulation
        self._devices = [
            {"mac": "AA:BB:CC:11:22:33", "name": "LinOS Wireless Headset", "connected": True, "battery": 80},
            {"mac": "AA:BB:CC:44:55:66", "name": "Logitech MX Master 3", "connected": True, "battery": 95}
        ]
        bus.emit("bluetooth_changed", {"enabled": self._enabled, "devices": self._devices})

    def toggle(self) -> None:
        self._enabled = not self._enabled
        if self._has_bt:
            cmd = "power on" if self._enabled else "power off"
            try:
                subprocess.run(["bluetoothctl", cmd.split()[0], cmd.split()[1]], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to toggle bluetooth: {e}")

        bus.emit("bluetooth_changed", {"enabled": self._enabled, "devices": self._devices if self._enabled else []})


bluetooth_service = BluetoothService()
