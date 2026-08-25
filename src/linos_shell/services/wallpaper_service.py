"""
LinOS Desktop Environment - Wallpaper Service
Manages desktop backgrounds, wallpaper transitions, slideshows, and multi-monitor setup.
"""

from pathlib import Path
from typing import List, Dict, Any
import logging
from ..core.config import config
from ..core.event_bus import bus

logger = logging.getLogger("LinOS.Wallpaper")

WALLPAPER_DIRS = [
    Path(__file__).resolve().parent.parent.parent.parent / "wallpapers",
    Path(__file__).resolve().parents[3] / "wallpapers" if len(Path(__file__).resolve().parents) > 3 else Path("/usr/share/backgrounds/linos"),
    Path("/usr/share/backgrounds/linos"),
    Path("/usr/share/linos/wallpapers"),
    Path("/usr/lib/linos/wallpapers"),
    Path.home() / "Pictures" / "Wallpapers",
    Path.home() / ".local/share/wallpapers",
]


class WallpaperService:
    def __init__(self):
        self._wallpapers: List[Dict[str, str]] = []
        self._current_wallpaper: str = ""
        self.rescan()
        self._load_from_config()

    @property
    def wallpapers(self) -> List[Dict[str, str]]:
        return self._wallpapers

    @property
    def current_wallpaper(self) -> str:
        return self._current_wallpaper

    def rescan(self) -> None:
        found = []
        for w_dir in WALLPAPER_DIRS:
            if not w_dir.exists():
                continue
            for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp"]:
                for file_path in w_dir.glob(ext):
                    found.append({
                        "name": file_path.name,
                        "path": str(file_path.resolve()),
                        "uri": file_path.resolve().as_uri()
                    })
        self._wallpapers = sorted(found, key=lambda x: x["name"])

    def _load_from_config(self) -> None:
        conf_current = config.get("wallpaper.current", "wallpaper_3.jpg")
        for w in self._wallpapers:
            if w["name"] == conf_current or w["path"] == conf_current:
                self._current_wallpaper = w["path"]
                return
        if self._wallpapers:
            self._current_wallpaper = self._wallpapers[0]["path"]
        else:
            self._current_wallpaper = ""

    def set_wallpaper(self, path_or_name: str) -> bool:
        target_path = None
        for w in self._wallpapers:
            if w["name"] == path_or_name or w["path"] == path_or_name:
                target_path = w["path"]
                break

        if not target_path and Path(path_or_name).exists():
            target_path = str(Path(path_or_name).resolve())

        if target_path:
            self._current_wallpaper = target_path
            config.set("wallpaper.current", Path(target_path).name)
            bus.emit("wallpaper_changed", {"path": self._current_wallpaper, "uri": Path(target_path).as_uri()})
            return True
        return False

    def next_wallpaper(self) -> None:
        if not self._wallpapers:
            return
        current_names = [w["path"] for w in self._wallpapers]
        if self._current_wallpaper in current_names:
            idx = current_names.index(self._current_wallpaper)
            next_idx = (idx + 1) % len(current_names)
            self.set_wallpaper(self._wallpapers[next_idx]["path"])
        else:
            self.set_wallpaper(self._wallpapers[0]["path"])


wallpaper_service = WallpaperService()
