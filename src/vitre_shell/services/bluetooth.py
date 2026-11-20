"""
Vitre Desktop Environment - Bluetooth Service
Controls Bluetooth state, device discovery, pairing, and connections via bluetoothctl / BlueZ without mock data.
"""

import subprocess
import shutil
import logging
import threading
from typing import List, Dict, Any, Optional, Callable
from ..core.event_bus import bus
from ..core.config import config

logger = logging.getLogger("ArtanOS.Bluetooth")


class BluetoothService:
    def __init__(self):
        self._has_bt = shutil.which("bluetoothctl") is not None
        self._enabled = bool(config.get("bluetooth.enabled", False))
        self._devices: List[Dict[str, Any]] = []
        self._nearby_devices: List[Dict[str, Any]] = []
        self._scan_in_progress = False
        self._last_emitted_state = None

        if self._has_bt:
            self._check_controller()
        self.refresh()
        try:
            config.subscribe(self._on_config_changed)
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value) -> None:
        if key_path == "bluetooth.enabled":
            new_on = bool(value)
            if new_on != self._enabled:
                self._enabled = new_on
                if not self._enabled:
                    self._devices = []
                bus.emit("bluetooth_changed", {"enabled": self._enabled, "devices": self._devices if self._enabled else []})

    def _check_controller(self) -> None:
        """Verifies if an actual Bluetooth controller hardware is present."""
        try:
            out = subprocess.check_output(["bluetoothctl", "show"], text=True, timeout=1.5)
            if "No default controller available" in out:
                self._has_bt = False
                self._enabled = False
            else:
                self._enabled = ("Powered: yes" in out)
        except Exception:
            self._has_bt = False
            self._enabled = False

    @property
    def has_hardware(self) -> bool:
        return self._has_bt

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    @property
    def devices(self) -> List[Dict[str, Any]]:
        return self._devices

    @property
    def nearby_devices(self) -> List[Dict[str, Any]]:
        return self._nearby_devices

    def refresh(self) -> None:
        if self._has_bt:
            try:
                out = subprocess.check_output(["bluetoothctl", "show"], text=True, timeout=1.5)
                if "No default controller available" in out:
                    self._has_bt = False
                    self._enabled = False
                    self._devices = []
                else:
                    self._enabled = "Powered: yes" in out
                    if self._enabled:
                        paired_out = subprocess.check_output(["bluetoothctl", "paired-devices"], text=True, timeout=1.5)
                        devs = []
                        for line in paired_out.splitlines():
                            parts = line.split(" ", 2)
                            if len(parts) >= 3 and parts[0] == "Device":
                                mac, name = parts[1], parts[2]
                                dev_info = self._get_device_info(mac, name)
                                devs.append(dev_info)
                        self._devices = devs
                    else:
                        self._devices = []

                bus.emit("bluetooth_changed", {"enabled": self._enabled, "devices": self._devices})
                return
            except Exception as e:
                logger.debug(f"bluetoothctl refresh error: {e}")

        self._devices = []
        bus.emit("bluetooth_changed", {"enabled": self._enabled, "devices": []})

    def _get_device_info(self, mac: str, name: str) -> Dict[str, Any]:
        info = {
            "mac": mac,
            "name": name,
            "connected": False,
            "paired": True,
            "battery": None,
            "icon": "📱",
            "type": "generic"
        }
        try:
            detail = subprocess.check_output(["bluetoothctl", "info", mac], text=True, timeout=1.0)
            info["connected"] = "Connected: yes" in detail
            info["paired"] = "Paired: yes" in detail

            name_lower = name.lower()
            if any(w in name_lower for w in ["headphone", "headset", "buds", "earphones", "wh-1000", "airpods", "speaker"]):
                info["icon"] = "🎧"
                info["type"] = "audio"
            elif any(w in name_lower for w in ["mouse", "mx master", "trackpad"]):
                info["icon"] = "🖱️"
                info["type"] = "mouse"
            elif any(w in name_lower for w in ["keyboard", "keychron", "k2"]):
                info["icon"] = "⌨️"
                info["type"] = "keyboard"
            elif any(w in name_lower for w in ["controller", "xbox", "dualsense", "gamepad"]):
                info["icon"] = "🎮"
                info["type"] = "controller"

            for line in detail.splitlines():
                if "Battery Percentage" in line:
                    val = line.split(":")[-1].strip().replace("(", "").replace(")", "").replace("%", "").strip()
                    if val.isdigit():
                        info["battery"] = int(val)
        except Exception:
            pass
        return info

    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._enabled == enabled:
            return
        self._enabled = enabled
        try:
            config.set("bluetooth.enabled", self._enabled)
        except Exception:
            pass
        if self._has_bt:
            state = "on" if self._enabled else "off"
            try:
                subprocess.run(["bluetoothctl", "power", state], check=False, timeout=1.5)
            except Exception as e:
                logger.debug(f"Failed to set bluetooth power: {e}")

        if self._enabled:
            self.refresh()
        else:
            self._devices = []

        bus.emit("bluetooth_changed", {"enabled": self._enabled, "devices": self._devices if self._enabled else []})

    def toggle(self) -> None:
        self.set_enabled(not self._enabled)

    def scan_devices_async(self, on_done: Optional[Callable[[List[Dict[str, Any]]], None]] = None) -> None:
        """Runs scan_devices() in a background thread so UI animations never freeze."""
        if getattr(self, "_scan_in_progress", False):
            return
        self._scan_in_progress = True

        def _worker():
            res: List[Dict[str, Any]] = []
            try:
                res = self.scan_devices()
            finally:
                self._scan_in_progress = False
                if on_done is not None:
                    try:
                        on_done(res)
                    except Exception:
                        pass

        threading.Thread(target=_worker, daemon=True).start()

    def scan_devices(self) -> List[Dict[str, Any]]:
        """Scans for real nearby Bluetooth devices."""
        if self._has_bt and self._enabled:
            try:
                subprocess.run(["bluetoothctl", "--timeout", "3", "scan", "on"], capture_output=True, text=True, timeout=4.0)
                out = subprocess.check_output(["bluetoothctl", "devices"], text=True, timeout=1.5)
                nearby = []
                paired_macs = {d["mac"] for d in self._devices}
                for line in out.splitlines():
                    parts = line.split(" ", 2)
                    if len(parts) >= 3 and parts[0] == "Device":
                        mac, name = parts[1], parts[2]
                        if mac not in paired_macs and name.strip() and not name.startswith("Unknown"):
                            icon = "📱"
                            name_lower = name.lower()
                            if any(w in name_lower for w in ["headphone", "buds", "speaker"]):
                                icon = "🎧"
                            elif "mouse" in name_lower:
                                icon = "🖱️"
                            elif "gamepad" in name_lower or "controller" in name_lower:
                                icon = "🎮"
                            nearby.append({"mac": mac, "name": name, "icon": icon, "connected": False, "paired": False})
                self._nearby_devices = nearby
                return nearby
            except Exception as e:
                logger.debug(f"bluetoothctl scan error: {e}")

        self._nearby_devices = []
        return []

    def connect_device(self, mac: str) -> bool:
        if self._has_bt:
            try:
                res = subprocess.run(["bluetoothctl", "connect", mac], capture_output=True, text=True, timeout=8.0)
                self.refresh()
                return res.returncode == 0
            except Exception as e:
                logger.debug(f"connect_device error: {e}")
                return False
        return False

    def disconnect_device(self, mac: str) -> bool:
        if self._has_bt:
            try:
                res = subprocess.run(["bluetoothctl", "disconnect", mac], capture_output=True, text=True, timeout=5.0)
                self.refresh()
                return res.returncode == 0
            except Exception as e:
                logger.debug(f"disconnect_device error: {e}")
                return False
        return False

    def pair_device(self, mac: str) -> bool:
        if self._has_bt:
            try:
                subprocess.run(["bluetoothctl", "pair", mac], capture_output=True, text=True, timeout=8.0)
                subprocess.run(["bluetoothctl", "trust", mac], capture_output=True, text=True, timeout=3.0)
                subprocess.run(["bluetoothctl", "connect", mac], capture_output=True, text=True, timeout=5.0)
                self.refresh()
                return True
            except Exception as e:
                logger.debug(f"pair_device error: {e}")
                return False
        return False

    def remove_device(self, mac: str) -> bool:
        if self._has_bt:
            try:
                subprocess.run(["bluetoothctl", "remove", mac], capture_output=True, text=True, timeout=3.0)
                self.refresh()
                return True
            except Exception as e:
                logger.debug(f"remove_device error: {e}")
                return False
        return False

    def get_adapter_info(self) -> Dict[str, str]:
        info = {
            "mac": "",
            "name": "",
            "version": "",
            "subsystem": ""
        }
        if self._has_bt:
            try:
                out = subprocess.check_output(["bluetoothctl", "show"], text=True, timeout=1.0)
                for line in out.splitlines():
                    if "Controller" in line:
                        p = line.split()
                        if len(p) >= 2:
                            info["mac"] = p[1]
                    elif "Name:" in line:
                        info["name"] = line.split(":", 1)[1].strip()
                info["version"] = "BlueZ"
            except Exception:
                pass
        return info


bluetooth_service = BluetoothService()
