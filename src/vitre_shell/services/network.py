"""
Vitre Desktop Environment - Network Service
Manages Wi-Fi, Ethernet, Hotspot, Airplane Mode, and connectivity via NetworkManager (nmcli / DBus) with fallback.
"""

import subprocess
import shutil
import logging
import os
import re
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from ..core.event_bus import bus

logger = logging.getLogger("ArtanOS.Network")


class NetworkService:
    def __init__(self):
        from ..core.config import config
        self._has_nmcli = shutil.which("nmcli") is not None
        self._has_rfkill = shutil.which("rfkill") is not None
        self._has_wifi_hw = False
        self._has_ethernet_hw = False

        self._ethernet_device = ""
        self._ethernet_speed = ""
        self._ethernet_ip = ""
        self._wifi_device = ""
        self._detect_hardware()

        # User explicit Wi-Fi toggle preference (stored in config so periodic refresh doesn't override it)
        self._user_disabled_wifi = bool(config.get("network.user_disabled_wifi", False))
        self._wifi_enabled = not self._user_disabled_wifi

        # User explicit Ethernet toggle preference
        self._user_disabled_ethernet = bool(config.get("network.user_disabled_ethernet", False))
        self._ethernet_enabled = not self._user_disabled_ethernet
        self._ethernet_connected = False

        self._connected = False
        self._connection_type = "disconnected"  # "wifi", "ethernet", "disconnected"
        self._ssid = ""
        self._wifi_connected = False
        self._wifi_ssid = ""
        self._signal_strength = 0  # 0 - 100
        self._airplane_mode = bool(config.get("network.airplane_mode", False))
        self._hotspot_enabled = bool(config.get("network.hotspot_enabled", False))
        self._hotspot_ssid = str(config.get("network.hotspot_ssid", "ArtanOS-Hotspot"))
        self._hotspot_password = str(config.get("network.hotspot_password", "12345678"))
        self._available_networks: List[Dict[str, Any]] = []
        self._wifi_scan_in_progress = False
        self._wifi_connect_in_progress = False
        self._last_connect_error = ""

        self.refresh()
        try:
            config.subscribe(self._on_config_changed)
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value) -> None:
        if key_path == "network.user_disabled_wifi":
            disabled = bool(value)
            if disabled != self._user_disabled_wifi:
                self._user_disabled_wifi = disabled
                self._wifi_enabled = not disabled
                if disabled:
                    self._connected = False
                    self._ssid = "Kapalı"
                self._emit_network_changed()
        elif key_path == "network.user_disabled_ethernet":
            disabled = bool(value)
            if disabled != self._user_disabled_ethernet:
                self._user_disabled_ethernet = disabled
                self._ethernet_enabled = not disabled
                if disabled:
                    self._ethernet_connected = False
                    self._ethernet_ip = ""
                self._emit_network_changed()
        elif key_path == "network.airplane_mode":
            ap = bool(value)
            if ap != self._airplane_mode:
                self._airplane_mode = ap
                if ap:
                    self._wifi_enabled = False
                    self._connected = False
                    self._ssid = "Uçak Modu"
                else:
                    self._wifi_enabled = not self._user_disabled_wifi
                self._emit_network_changed()
        elif key_path == "network.hotspot_enabled":
            hs = bool(value)
            if hs != self._hotspot_enabled:
                self._hotspot_enabled = hs
                self._emit_network_changed()
        elif key_path == "network.hotspot_ssid":
            ssid = str(value).strip() or "ArtanOS-Hotspot"
            if ssid != self._hotspot_ssid:
                self._hotspot_ssid = ssid
                self._emit_network_changed()
        elif key_path == "network.hotspot_password":
            pwd = str(value)
            if pwd != self._hotspot_password:
                self._hotspot_password = pwd
                self._emit_network_changed()

    def _detect_hardware(self) -> None:
        """Inspects /sys/class/net and nmcli to verify presence of physical adapters."""
        net_dir = Path("/sys/class/net")
        if net_dir.exists():
            for iface in net_dir.iterdir():
                if iface.name == "lo":
                    continue
                # Wi-Fi check
                if (iface / "wireless").exists() or (iface / "phy80211").exists():
                    self._has_wifi_hw = True
                    if not self._wifi_device:
                        self._wifi_device = iface.name
                else:
                    self._has_ethernet_hw = True
                    if not self._ethernet_device:
                        self._ethernet_device = iface.name
                    # Read link speed
                    speed_f = iface / "speed"
                    if speed_f.exists():
                        try:
                            s_val = speed_f.read_text().strip()
                            if s_val.isdigit():
                                s_num = int(s_val)
                                if s_num >= 1000:
                                    self._ethernet_speed = f"{s_num // 1000} Gbps"
                                elif s_num > 0:
                                    self._ethernet_speed = f"{s_num} Mbps"
                        except Exception:
                            pass

        if self._has_nmcli:
            try:
                out = subprocess.check_output(
                    ["nmcli", "-t", "-f", "WIFI-HW", "general", "status"],
                    text=True, timeout=1.5
                ).strip()
                if "missing" in out.lower():
                    self._has_wifi_hw = False
                elif "enabled" in out.lower() or "disabled" in out.lower() or "available" in out.lower():
                    self._has_wifi_hw = True
            except Exception:
                pass

    def _get_ip_for_iface(self, iface_name: str) -> str:
        """Retrieves IPv4 address for a network interface."""
        if not iface_name or not shutil.which("ip"):
            return ""
        try:
            out = subprocess.check_output(["ip", "-4", "-o", "addr", "show", "dev", iface_name], text=True, timeout=1.0)
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 4:
                    ip_mask = parts[3]
                    return ip_mask.split("/")[0] if "/" in ip_mask else ip_mask
        except Exception:
            pass
        return ""

    @property
    def has_wifi_hw(self) -> bool:
        return self._has_wifi_hw

    @property
    def has_ethernet_hw(self) -> bool:
        return self._has_ethernet_hw

    @property
    def ethernet_enabled(self) -> bool:
        return self._ethernet_enabled

    @property
    def ethernet_connected(self) -> bool:
        return self._ethernet_connected

    @property
    def ethernet_device(self) -> str:
        return self._ethernet_device

    @property
    def ethernet_ip(self) -> str:
        return self._ethernet_ip

    @property
    def ethernet_speed(self) -> str:
        return self._ethernet_speed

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
    def wifi_connected(self) -> bool:
        return self._wifi_connected

    @property
    def wifi_ssid(self) -> str:
        return self._wifi_ssid

    @property
    def wifi_connect_in_progress(self) -> bool:
        return self._wifi_connect_in_progress

    @property
    def last_connect_error(self) -> str:
        return self._last_connect_error

    @property
    def signal_strength(self) -> int:
        return self._signal_strength

    @property
    def wifi_enabled(self) -> bool:
        return self._wifi_enabled

    @property
    def airplane_mode(self) -> bool:
        return self._airplane_mode

    @property
    def hotspot_enabled(self) -> bool:
        return self._hotspot_enabled

    @property
    def hotspot_ssid(self) -> str:
        return self._hotspot_ssid

    @property
    def hotspot_password(self) -> str:
        return self._hotspot_password

    @property
    def available_networks(self) -> List[Dict[str, Any]]:
        return self._available_networks

    def refresh(self) -> None:
        """Queries network interfaces and active connections without injecting mock data."""
        self._detect_hardware()

        # Only disable Wi-Fi if user explicitly turned it off in settings or airplane mode is active
        if self._user_disabled_wifi or getattr(self, "_airplane_mode", False):
            self._wifi_enabled = False
        else:
            self._wifi_enabled = True

        # Check and update Ethernet status
        if self._user_disabled_ethernet:
            self._ethernet_enabled = False
            self._ethernet_connected = False
            self._ethernet_ip = ""
        else:
            self._ethernet_enabled = True
            eth_up = False
            if self._ethernet_device:
                dev_path = Path("/sys/class/net") / self._ethernet_device
                if dev_path.exists():
                    oper = (dev_path / "operstate").read_text().strip().lower() if (dev_path / "operstate").exists() else "down"
                    carrier = (dev_path / "carrier").read_text().strip() if (dev_path / "carrier").exists() else "0"
                    eth_up = (oper == "up" or carrier == "1")
            self._ethernet_connected = eth_up
            if self._ethernet_connected:
                self._ethernet_ip = self._get_ip_for_iface(self._ethernet_device)
            else:
                self._ethernet_ip = ""

        active_type: Optional[str] = None
        active_name: Optional[str] = None
        is_conn = False
        wifi_active = False
        wifi_name = ""

        if self._has_nmcli:
            try:
                status_out = subprocess.check_output(
                    ["nmcli", "-t", "-f", "STATE,CONNECTIVITY,WIFI", "general", "status"],
                    text=True, timeout=1.5
                ).strip()
                parts = status_out.split(":")
                if len(parts) >= 3:
                    state, connectivity, wifi_status = parts[0].lower(), parts[1].lower(), parts[2].lower()
                    is_conn = (connectivity == "full" or connectivity == "limited" or "connected" in state)

                    # Only update wifi_enabled from nmcli if user hasn't explicitly disabled it
                    if not self._user_disabled_wifi and self._has_wifi_hw:
                        if wifi_status in ("enabled", "disabled"):
                            self._wifi_enabled = (wifi_status == "enabled")

                # Check active connection details
                active_out = subprocess.check_output(
                    ["nmcli", "-t", "-f", "TYPE,NAME,DEVICE", "connection", "show", "--active"],
                    text=True, timeout=1.5
                ).strip()

                for line in active_out.splitlines():
                    c_parts = line.split(":")
                    if len(c_parts) >= 2:
                        c_type, c_name = c_parts[0].lower(), c_parts[1]
                        if ("ethernet" in c_type or "802-3-ethernet" in c_type) and c_name != "lo" and self._ethernet_enabled:
                            if active_type is None:
                                active_type = "ethernet"
                                active_name = "Ethernet"
                            is_conn = True
                            self._ethernet_connected = True
                        elif ("wireless" in c_type or "wifi" in c_type or "802-11-wireless" in c_type) and self._wifi_enabled:
                            wifi_active = True
                            wifi_name = c_name
                            if active_type is None:
                                active_type = "wifi"
                                active_name = c_name
                            is_conn = True
            except Exception as e:
                logger.debug(f"nmcli status error: {e}")

        # Check /sys/class/net direct fallback
        if not active_type:
            if self._ethernet_enabled and self._ethernet_connected:
                active_type = "ethernet"
                active_name = "Ethernet"
                is_conn = True

        self._wifi_connected = bool(wifi_active and self._wifi_enabled)
        self._wifi_ssid = wifi_name if self._wifi_connected else ""

        if active_type == "ethernet" and self._ethernet_enabled and self._ethernet_connected:
            self._connected = True
            self._connection_type = "ethernet"
            self._ssid = active_name or "Ethernet"
        elif active_type == "wifi" and self._wifi_enabled:
            self._connected = is_conn
            self._connection_type = "wifi"
            self._ssid = active_name or "Wi-Fi"
        else:
            self._connected = False
            self._connection_type = "disconnected"
            self._ssid = "Kapalı" if not self._wifi_enabled else "Bağlantı Yok"

        self._emit_network_changed()

    def toggle_ethernet(self, enabled: Optional[bool] = None) -> bool:
        """Toggles wired ethernet connection and remembers the user's manual preference."""
        from ..core.config import config

        if enabled is not None:
            self._ethernet_enabled = bool(enabled)
        else:
            self._ethernet_enabled = not self._ethernet_enabled

        self._user_disabled_ethernet = not self._ethernet_enabled
        config.set("network.user_disabled_ethernet", self._user_disabled_ethernet)

        if not self._ethernet_enabled:
            self._ethernet_connected = False
            self._ethernet_ip = ""
            if self._has_nmcli and self._ethernet_device:
                try:
                    subprocess.run(["nmcli", "device", "disconnect", self._ethernet_device], capture_output=True, timeout=2.0)
                except Exception:
                    pass
        else:
            if self._has_nmcli and self._ethernet_device:
                try:
                    subprocess.run(["nmcli", "device", "connect", self._ethernet_device], capture_output=True, timeout=3.0)
                except Exception:
                    pass

        self.refresh()
        self._emit_network_changed()
        return self._ethernet_enabled

    def toggle_wifi(self, enabled: Optional[bool] = None) -> None:
        """Toggles Wi-Fi state and remembers the user's manual preference."""
        from ..core.config import config

        if enabled is not None:
            self._wifi_enabled = enabled
        else:
            self._wifi_enabled = not self._wifi_enabled

        self._user_disabled_wifi = not self._wifi_enabled
        config.set("network.user_disabled_wifi", self._user_disabled_wifi)

        if self._has_nmcli:
            state = "on" if self._wifi_enabled else "off"
            try:
                subprocess.run(["nmcli", "radio", "wifi", state], check=False, timeout=1.5)
            except Exception as e:
                logger.debug(f"Failed to toggle wifi via nmcli: {e}")

        if not self._wifi_enabled:
            self._wifi_connected = False
            self._wifi_ssid = ""
            if self._connection_type == "wifi":
                self._ssid = "Kapalı"
                self._connected = False
                self._connection_type = "disconnected"
            self._available_networks = []
            # Recheck if ethernet is active
            self.refresh()
        else:
            if self._airplane_mode:
                self._airplane_mode = False
            self.refresh()
            self.scan_wifi()

        self._emit_network_changed()

    def toggle_airplane_mode(self, enabled: Optional[bool] = None) -> None:
        if enabled is None:
            self._airplane_mode = not self._airplane_mode
        else:
            self._airplane_mode = bool(enabled)

        try:
            from ..core.config import config
            config.set("network.airplane_mode", self._airplane_mode)
        except Exception:
            pass

        if self._has_nmcli:
            state = "off" if self._airplane_mode else "on"
            try:
                subprocess.run(["nmcli", "radio", "all", state], check=False, timeout=1.5)
            except Exception as e:
                logger.debug(f"nmcli radio all error: {e}")

        if self._has_rfkill:
            rf_cmd = "block" if self._airplane_mode else "unblock"
            try:
                subprocess.run(["rfkill", rf_cmd, "all"], check=False, timeout=1.5)
            except Exception as e:
                logger.debug(f"rfkill all error: {e}")

        if self._airplane_mode:
            self._prev_wifi_state = self._wifi_enabled
            self._wifi_enabled = False
            self._connected = False
            self._ssid = "Uçak Modu"
            try:
                from .bluetooth import bluetooth_service
                self._prev_bt_state = bluetooth_service.is_enabled
                bluetooth_service.set_enabled(False)
            except Exception as e:
                logger.debug(f"Failed to turn off bluetooth for airplane mode: {e}")
        else:
            prev_wifi = getattr(self, "_prev_wifi_state", not self._user_disabled_wifi)
            self._wifi_enabled = prev_wifi
            try:
                from .bluetooth import bluetooth_service
                prev_bt = getattr(self, "_prev_bt_state", True)
                if prev_bt:
                    bluetooth_service.set_enabled(True)
            except Exception as e:
                logger.debug(f"Failed to restore bluetooth for airplane mode: {e}")
            self.refresh()

        self._emit_network_changed()

    def _emit_network_changed(self) -> None:
        bus.emit("network_changed", {
            "connected": self._connected,
            "type": self._connection_type,
            "ssid": self._ssid,
            "wifi_connected": self._wifi_connected,
            "wifi_ssid": self._wifi_ssid,
            "signal": self._signal_strength if self._wifi_enabled else 0,
            "wifi_enabled": self._wifi_enabled,
            "has_wifi_hw": self._has_wifi_hw,
            "has_ethernet_hw": self._has_ethernet_hw,
            "ethernet_enabled": self._ethernet_enabled,
            "ethernet_connected": self._ethernet_connected,
            "ethernet_device": self._ethernet_device,
            "ethernet_ip": self._ethernet_ip,
            "ethernet_speed": self._ethernet_speed,
            "airplane_mode": self._airplane_mode,
            "hotspot_enabled": self._hotspot_enabled,
            "hotspot_ssid": self._hotspot_ssid,
            "hotspot_password": self._hotspot_password,
        })

    def set_hotspot_config(self, ssid: str, password: str) -> bool:
        """Sets hotspot SSID and password, saving to persistent configuration."""
        if not ssid or not ssid.strip():
            ssid = "ArtanOS-Hotspot"
        ssid = ssid.strip()

        if not password or len(password) < 8:
            return False

        from ..core.config import config
        self._hotspot_ssid = ssid
        self._hotspot_password = password
        config.set("network.hotspot_ssid", ssid)
        config.set("network.hotspot_password", password)

        if self._hotspot_enabled:
            self.toggle_hotspot(False)
            self.toggle_hotspot(True)
        else:
            self._emit_network_changed()

        return True

    def toggle_hotspot(self, enabled: Optional[bool] = None, ssid: Optional[str] = None, password: Optional[str] = None) -> bool:
        from ..core.config import config
        if ssid:
            self._hotspot_ssid = ssid.strip()
            config.set("network.hotspot_ssid", self._hotspot_ssid)
        if password and len(password) >= 8:
            self._hotspot_password = password
            config.set("network.hotspot_password", self._hotspot_password)

        if enabled is None:
            self._hotspot_enabled = not self._hotspot_enabled
        else:
            self._hotspot_enabled = bool(enabled)

        config.set("network.hotspot_enabled", self._hotspot_enabled)

        if self._hotspot_enabled and self._airplane_mode:
            self._airplane_mode = False
            config.set("network.airplane_mode", False)

        if self._has_nmcli:
            try:
                if self._hotspot_enabled:
                    cmd = ["nmcli", "device", "wifi", "hotspot", "ssid", self._hotspot_ssid, "password", self._hotspot_password]
                    subprocess.run(cmd, capture_output=True, text=True, timeout=5.0)
                else:
                    subprocess.run(["nmcli", "connection", "down", "Hotspot"], capture_output=True, timeout=3.0)
            except Exception as e:
                logger.debug(f"Hotspot toggle error: {e}")

        self._emit_network_changed()
        return True

    def _get_saved_wifi_ssids(self) -> set:
        """Returns a set of saved Wi-Fi connection profile names from nmcli."""
        saved = set()
        if not self._has_nmcli:
            return saved
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"],
                text=True, timeout=1.5
            )
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) >= 2 and ("wireless" in parts[1].lower() or "wifi" in parts[1].lower()):
                    name = parts[0].strip()
                    if name:
                        saved.add(name)
        except Exception:
            pass
        return saved

    def scan_wifi(self) -> List[Dict[str, Any]]:
        """Scans real Wi-Fi networks via nmcli without injecting fake demo SSIDs."""
        if not self._wifi_enabled or not self._has_wifi_hw:
            self._available_networks = []
            return []

        if self._has_nmcli:
            try:
                saved_ssids = self._get_saved_wifi_ssids()
                out = subprocess.check_output(
                    ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY,CHAN", "device", "wifi", "list", "--rescan", "auto"],
                    text=True, timeout=4.0
                )
                nets_dict = {}
                for line in out.splitlines():
                    p = line.split(":")
                    if len(p) >= 4 and p[1].strip():
                        ssid = p[1].strip()
                        in_use = (p[0] == "*")
                        signal = int(p[2]) if p[2].isdigit() else 50
                        sec = p[3].strip() if p[3].strip() else "Açık"
                        chan = p[4].strip() if len(p) > 4 else ""
                        band = "5 GHz" if (chan.isdigit() and int(chan) > 14) else "2.4 GHz"

                        if ssid not in nets_dict or signal > nets_dict[ssid]["signal"] or in_use:
                            nets_dict[ssid] = {
                                "ssid": ssid,
                                "signal": signal,
                                "security": sec,
                                "connected": in_use,
                                "band": band,
                                "saved": ssid in saved_ssids,
                            }
                            if in_use:
                                self._wifi_connected = True
                                self._wifi_ssid = ssid
                                self._signal_strength = signal
                                self._connected = True
                                if not self._ethernet_connected:
                                    self._ssid = ssid
                                    self._connection_type = "wifi"

                nets = list(nets_dict.values())
                nets.sort(key=lambda x: (not x["connected"], -x["signal"]))
                self._available_networks = nets
                return nets
            except Exception as e:
                logger.debug(f"nmcli wifi list error: {e}")

        self._available_networks = []
        return []

    def scan_wifi_async(self, on_done: Optional[Callable[[List[Dict[str, Any]]], None]] = None) -> None:
        """Runs scan_wifi() in a background thread so UI animations never freeze."""
        if getattr(self, "_wifi_scan_in_progress", False):
            return
        self._wifi_scan_in_progress = True

        def _worker():
            res: List[Dict[str, Any]] = []
            try:
                res = self.scan_wifi()
            finally:
                self._wifi_scan_in_progress = False
                if on_done is not None:
                    try:
                        on_done(res)
                    except Exception:
                        pass

        threading.Thread(target=_worker, daemon=True).start()

    @staticmethod
    def _format_connect_error(raw_err: str) -> str:
        from ..core.i18n import _
        low = (raw_err or "").lower()
        if any(tok in low for tok in ("secrets were required", "802-11-wireless-security", "psk", "password", "auth")):
            return _("Incorrect password. Please try again.")
        clean = (raw_err or "").strip()
        if clean.lower().startswith("error:"):
            clean = clean[6:].strip()
        return clean or _("Connection failed")

    def connect_wifi(self, ssid: str, password: str = "") -> bool:
        from ..core.i18n import _
        self._last_connect_error = ""
        if self._has_nmcli:
            try:
                cmd = ["nmcli", "device", "wifi", "connect", ssid]
                if password:
                    cmd.extend(["password", password])
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=15.0)
                if res.returncode == 0:
                    self._wifi_connected = True
                    self._wifi_ssid = ssid
                    self._connected = True
                    if not self._ethernet_connected:
                        self._connection_type = "wifi"
                        self._ssid = ssid
                    self.refresh()
                    self.scan_wifi()
                    return True
                else:
                    err_raw = res.stderr or res.stdout or ""
                    self._last_connect_error = self._format_connect_error(err_raw)
                    logger.warning(f"Failed to connect to {ssid}: {err_raw}")
                    return False
            except Exception as e:
                self._last_connect_error = _("Connection failed")
                logger.debug(f"connect_wifi error: {e}")
                return False

        self._last_connect_error = _("Connection failed")
        return False

    def connect_wifi_async(
        self,
        ssid: str,
        password: str = "",
        on_done: Optional[Callable[[bool, str], None]] = None,
    ) -> None:
        """Runs connect_wifi() in a background thread so UI spinner animations stay smooth."""
        if getattr(self, "_wifi_connect_in_progress", False):
            return
        self._wifi_connect_in_progress = True

        def _worker():
            ok = False
            err = ""
            try:
                ok = bool(self.connect_wifi(ssid, password))
                err = "" if ok else self._last_connect_error
            finally:
                self._wifi_connect_in_progress = False
                if on_done is not None:
                    try:
                        on_done(ok, err)
                    except Exception:
                        pass

        threading.Thread(target=_worker, daemon=True).start()

    def disconnect_wifi(self) -> bool:
        wifi_dev = getattr(self, "_wifi_device", "") or "wlan0"
        target_ssid = self._wifi_ssid or self._ssid
        if self._has_nmcli:
            try:
                res = subprocess.run(["nmcli", "device", "disconnect", wifi_dev], capture_output=True, text=True, timeout=3.0)
                if res.returncode != 0 and target_ssid:
                    subprocess.run(["nmcli", "connection", "down", target_ssid], capture_output=True, timeout=3.0)
                self._wifi_connected = False
                self._wifi_ssid = ""
                self.refresh()
                return True
            except Exception as e:
                logger.debug(f"disconnect error: {e}")
        self._wifi_connected = False
        self._wifi_ssid = ""
        self._connected = False
        self._ssid = "Bağlı Değil"
        self.refresh()
        return True

    def get_detailed_info(self) -> Dict[str, str]:
        """Returns real hardware adapter, driver, IP, Gateway, DNS info."""
        info = {
            "ipv4": "",
            "subnet": "255.255.255.0",
            "gateway": "",
            "dns": "",
            "adapter": "",
            "driver": "",
            "mac": "",
            "ethernet_status": "Bağlı Değil"
        }

        # Read IP and interfaces on Linux
        if shutil.which("ip"):
            try:
                out = subprocess.check_output(["ip", "-4", "-o", "addr", "show", "up"], text=True, timeout=1.0)
                for line in out.splitlines():
                    parts = line.split()
                    if len(parts) >= 4 and not parts[1].startswith("lo"):
                        ip_mask = parts[3]
                        if "/" in ip_mask:
                            info["ipv4"] = ip_mask.split("/")[0]
                        else:
                            info["ipv4"] = ip_mask
                        break
            except Exception:
                pass

            try:
                route_out = subprocess.check_output(["ip", "route", "show", "default"], text=True, timeout=1.0)
                for line in route_out.splitlines():
                    if "default via" in line:
                        p = line.split()
                        if len(p) >= 3:
                            info["gateway"] = p[2]
            except Exception:
                pass

        # Read DNS from /etc/resolv.conf
        if Path("/etc/resolv.conf").exists():
            try:
                dns_servers = []
                for line in Path("/etc/resolv.conf").read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.strip().startswith("nameserver"):
                        dns_servers.append(line.split()[1])
                if dns_servers:
                    info["dns"] = ", ".join(dns_servers[:2])
            except Exception:
                pass

        # Read sysfs network interface names and MAC
        net_dir = Path("/sys/class/net")
        if net_dir.exists():
            for iface in net_dir.iterdir():
                if iface.name == "lo":
                    continue
                try:
                    mac_f = iface / "address"
                    if mac_f.exists():
                        mac = mac_f.read_text().strip()
                        if mac and mac != "00:00:00:00:00:00":
                            info["mac"] = mac

                    driver_link = iface / "device" / "driver"
                    if driver_link.exists():
                        info["driver"] = driver_link.resolve().name

                    operstate = (iface / "operstate").read_text().strip() if (iface / "operstate").exists() else "down"
                    if not (iface / "wireless").exists():
                        info["ethernet_status"] = f"{iface.name} ({operstate.upper()})"
                        if not info["adapter"]:
                            info["adapter"] = f"Ethernet ({iface.name})"
                except Exception:
                    pass

        # Check PCI device name
        if shutil.which("lspci"):
            try:
                lspci_out = subprocess.check_output(["lspci"], text=True, timeout=1.0)
                for line in lspci_out.splitlines():
                    if any(w in line.lower() for w in ["network controller", "wireless", "ethernet controller"]):
                        parts = line.split(":", 2)
                        if len(parts) >= 3:
                            info["adapter"] = parts[2].strip()
                            break
            except Exception:
                pass

        return info


network_service = NetworkService()
