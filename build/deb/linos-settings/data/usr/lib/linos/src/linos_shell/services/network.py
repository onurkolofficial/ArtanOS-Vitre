"""
LinOS Desktop Environment - Network Service
Manages Wi-Fi, Ethernet, and connectivity via NetworkManager (nmcli / DBus) with fallback.
"""

import subprocess
import shutil
import logging
from typing import List, Dict
from ..core.event_bus import bus

logger = logging.getLogger("LinOS.Network")


class NetworkService:
    def __init__(self):
        self._connected = True
        self._connection_type = "wifi"  # "wifi", "ethernet", "disconnected"
        self._ssid = "LinOS-Secure-5G"
        self._signal_strength = 85  # 0 - 100
        self._wifi_enabled = True
        self._ip_address = "192.168.1.105"
        self._available_networks: List[Dict[str, any]] = []
        self._has_nmcli = shutil.which("nmcli") is not None
        self.refresh()

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def connection_type(self) -> str:
        return self._connection_type

    @property
    def ssid(self) -> str:
        return self._ssid

    @property
    def signal_strength(self) -> int:
        return self._signal_strength

    @property
    def wifi_enabled(self) -> bool:
        return self._wifi_enabled

    @property
    def available_networks(self) -> List[Dict[str, any]]:
        return self._available_networks

    def refresh(self) -> None:
        if self._has_nmcli:
            try:
                # Check general connectivity
                status_out = subprocess.check_output(["nmcli", "-t", "-f", "STATE,CONNECTIVITY,WIFI", "general", "status"], text=True, timeout=1.0).strip()
                parts = status_out.split(":")
                if len(parts) >= 3:
                    state, connectivity, wifi = parts[0], parts[1], parts[2]
                    self._connected = connectivity.lower() == "full" or state.lower() == "connected"
                    self._wifi_enabled = wifi.lower() == "enabled"

                # Check active connection details
                active_out = subprocess.check_output(["nmcli", "-t", "-f", "TYPE,NAME,DEVICE", "connection", "show", "--active"], text=True, timeout=1.0).strip()
                for line in active_out.splitlines():
                    c_parts = line.split(":")
                    if len(c_parts) >= 2:
                        c_type, c_name = c_parts[0], c_parts[1]
                        if "wireless" in c_type.lower() or "wifi" in c_type.lower():
                            self._connection_type = "wifi"
                            self._ssid = c_name
                            break
                        elif "ethernet" in c_type.lower():
                            self._connection_type = "ethernet"
                            self._ssid = "Kablolu Bağlantı"
                            break

                bus.emit("network_changed", {
                    "connected": self._connected,
                    "type": self._connection_type,
                    "ssid": self._ssid,
                    "signal": self._signal_strength,
                    "wifi_enabled": self._wifi_enabled
                })
                return
            except Exception as e:
                logger.debug(f"nmcli scan error: {e}")

        # Fallback simulation defaults for local preview/development
        self._available_networks = [
            {"ssid": "LinOS-Secure-5G", "signal": 92, "security": "WPA3", "connected": True},
            {"ssid": "Home-Network-2.4G", "signal": 75, "security": "WPA2", "connected": False},
            {"ssid": "Office_Guest", "signal": 58, "security": "Open", "connected": False},
            {"ssid": "FiberNet_HighSpeed", "signal": 40, "security": "WPA2", "connected": False},
        ]
        bus.emit("network_changed", {
            "connected": self._connected,
            "type": self._connection_type,
            "ssid": self._ssid,
            "signal": self._signal_strength,
            "wifi_enabled": self._wifi_enabled
        })

    def toggle_wifi(self) -> None:
        self._wifi_enabled = not self._wifi_enabled
        if self._has_nmcli:
            state = "on" if self._wifi_enabled else "off"
            try:
                subprocess.run(["nmcli", "radio", "wifi", state], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to toggle wifi via nmcli: {e}")

        bus.emit("network_changed", {
            "connected": self._connected and self._wifi_enabled,
            "type": self._connection_type,
            "ssid": self._ssid if self._wifi_enabled else "Kapalı",
            "signal": self._signal_strength if self._wifi_enabled else 0,
            "wifi_enabled": self._wifi_enabled
        })

    def scan_wifi(self) -> List[Dict[str, any]]:
        if self._has_nmcli:
            try:
                out = subprocess.check_output(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list"], text=True, timeout=3.0)
                nets = []
                for line in out.splitlines():
                    p = line.split(":")
                    if len(p) >= 4 and p[1].strip():
                        nets.append({
                            "connected": p[0] == "*",
                            "ssid": p[1],
                            "signal": int(p[2]) if p[2].isdigit() else 50,
                            "security": p[3] or "Open"
                        })
                self._available_networks = nets
                return nets
            except Exception as e:
                logger.debug(f"nmcli wifi list error: {e}")
        return self._available_networks


network_service = NetworkService()
