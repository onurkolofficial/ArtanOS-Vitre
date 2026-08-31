"""
Vitre Desktop Environment - Battery & Power Profiles Service
Interfaces with UPower / sysfs and power-profiles-daemon.
"""

import subprocess
import shutil
import logging
from pathlib import Path
from typing import Dict, Any
from ..core.event_bus import bus

logger = logging.getLogger("Artan Linux.Battery")


class BatteryService:
    def __init__(self):
        self._percentage = 88
        self._charging = False
        self._present = True
        self._health_percent = 96
        self._cycle_count = 214
        self._power_profile = "balanced"  # "power-saver", "balanced", "performance"
        self._has_upower = shutil.which("upower") is not None
        self.refresh()

    @property
    def percentage(self) -> int:
        return self._percentage

    @property
    def is_charging(self) -> bool:
        return self._charging

    @property
    def is_present(self) -> bool:
        return self._present

    @property
    def health_percent(self) -> int:
        return self._health_percent

    @property
    def cycle_count(self) -> int:
        return self._cycle_count

    @property
    def power_profile(self) -> str:
        return self._power_profile

    def refresh(self) -> None:
        # Check sysfs directly
        supply_dir = Path("/sys/class/power_supply")
        if supply_dir.exists():
            for bat in supply_dir.glob("BAT*"):
                try:
                    cap_file = bat / "capacity"
                    stat_file = bat / "status"
                    if cap_file.exists():
                        self._percentage = int(cap_file.read_text().strip())
                        self._present = True
                    if stat_file.exists():
                        self._charging = stat_file.read_text().strip().lower() in ["charging", "full"]

                    # Health calculation
                    full_f = bat / "energy_full" if (bat / "energy_full").exists() else bat / "charge_full"
                    design_f = bat / "energy_full_design" if (bat / "energy_full_design").exists() else bat / "charge_full_design"
                    if full_f.exists() and design_f.exists():
                        full = int(full_f.read_text().strip())
                        design = int(design_f.read_text().strip())
                        if design > 0:
                            self._health_percent = min(100, int((full / design) * 100))

                    # Cycle count
                    cycle_f = bat / "cycle_count"
                    if cycle_f.exists():
                        cyc = cycle_f.read_text().strip()
                        if cyc.isdigit():
                            self._cycle_count = int(cyc)

                    bus.emit("battery_changed", {
                        "percentage": self._percentage,
                        "charging": self._charging,
                        "present": self._present,
                        "health": self._health_percent,
                        "cycles": self._cycle_count,
                        "profile": self._power_profile
                    })
                    return
                except Exception as e:
                    logger.debug(f"sysfs battery read error: {e}")

        # Fallback simulation
        bus.emit("battery_changed", {
            "percentage": self._percentage,
            "charging": self._charging,
            "present": self._present,
            "health": self._health_percent,
            "cycles": self._cycle_count,
            "profile": self._power_profile
        })

    def set_profile(self, profile: str) -> None:
        if profile in ["power-saver", "balanced", "performance"]:
            self._power_profile = profile
            if shutil.which("powerprofilesctl"):
                try:
                    subprocess.run(["powerprofilesctl", "set", profile], check=False, timeout=1.5)
                except Exception as e:
                    logger.debug(f"powerprofilesctl error: {e}")
            bus.emit("battery_changed", {
                "percentage": self._percentage,
                "charging": self._charging,
                "present": self._present,
                "health": self._health_percent,
                "cycles": self._cycle_count,
                "profile": self._power_profile
            })


battery_service = BatteryService()

