"""
Vitre Desktop Environment - Wallpaper Service
Manages desktop backgrounds, wallpaper transitions, slideshows, and multi-monitor setup.
"""

from pathlib import Path
from typing import List, Dict, Any
import logging
from ..core.config import config, USER_CONFIG_DIR
from ..core.event_bus import bus

logger = logging.getLogger("ArtanOS.Wallpaper")

WALLPAPER_DIRS = [
    Path(__file__).resolve().parent.parent.parent.parent / "wallpapers",
    Path(__file__).resolve().parents[2] / "wallpapers" if len(Path(__file__).resolve().parents) > 2 else Path("/usr/share/backgrounds/artan"),
    Path("/usr/share/backgrounds/artan"),
    Path("/usr/share/artan/wallpapers"),
    Path("/usr/lib/artan/wallpapers"),
    Path("/usr/lib/vitre/wallpapers"),
    Path.home() / "Pictures" / "Wallpapers",
    Path.home() / ".local/share/wallpapers",
]


class WallpaperService:
    def __init__(self):
        self._wallpapers: List[Dict[str, str]] = []
        self._current_wallpaper: str = ""
        self.rescan()
        self._load_from_config()
        try:
            config.subscribe(self._on_config_changed)
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, _value: Any) -> None:
        if key_path == "wallpaper.current":
            self.reload_from_config()

    @property
    def wallpapers(self) -> List[Dict[str, str]]:
        return self._wallpapers

    @property
    def current_wallpaper(self) -> str:
        return self._current_wallpaper

    def rescan(self) -> None:
        found = []
        seen_paths = set()
        seen_names = set()
        seen_dirs = set()
        for w_dir in WALLPAPER_DIRS:
            if not w_dir.exists():
                continue
            try:
                dir_key = str(w_dir.resolve()).lower()
            except Exception:
                dir_key = str(w_dir).lower()
            if dir_key in seen_dirs:
                continue
            seen_dirs.add(dir_key)
            for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp"]:
                for file_path in w_dir.glob(ext):
                    try:
                        real_path = file_path.resolve()
                        path_key = str(real_path).lower()
                    except Exception:
                        path_key = str(file_path).lower()
                    name_key = file_path.name.lower()
                    if path_key in seen_paths or name_key in seen_names:
                        continue
                    seen_paths.add(path_key)
                    seen_names.add(name_key)
                    found.append({
                        "name": file_path.name,
                        "path": str(file_path.resolve()),
                        "uri": file_path.resolve().as_uri()
                    })
        self._wallpapers = sorted(found, key=lambda x: x["name"])

    def _sync_to_file(self) -> None:
        if not self._current_wallpaper:
            return
        try:
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            (USER_CONFIG_DIR / "current_wallpaper").write_text(self._current_wallpaper, encoding="utf-8")
        except Exception:
            pass

    def _resolve_wallpaper_value(self, conf_current: str) -> str:
        """Resolves a wallpaper filename or path against known wallpaper directories."""
        if not conf_current:
            return ""
        candidate = Path(conf_current)
        if not candidate.is_absolute():
            for d in WALLPAPER_DIRS:
                if (d / conf_current).exists():
                    candidate = d / conf_current
                    break
        if candidate.exists() and candidate.is_file():
            try:
                return str(candidate.resolve())
            except Exception:
                return str(candidate)
        for w in self._wallpapers:
            if w["name"] == conf_current or w["path"] == conf_current:
                return w["path"]
        return ""

    def _load_from_config(self) -> None:
        conf_current = config.get("wallpaper.current", "wallpaper_3.jpg")
        resolved = self._resolve_wallpaper_value(conf_current)
        if resolved:
            self._current_wallpaper = resolved
            self._sync_to_file()
            return
        if self._wallpapers:
            self._current_wallpaper = self._wallpapers[0]["path"]
        else:
            self._current_wallpaper = ""
        self._sync_to_file()

    def reload_from_config(self) -> bool:
        """Re-reads `wallpaper.current` and returns True when it changed.

        Apps that set the wallpaper run as their own process since they moved
        to top-level windows, so their `bus` event never reaches the shell.
        The config file is the only thing they share, and this is what turns
        that file write into a wallpaper change on the desktop.
        """
        previous = self._current_wallpaper
        conf_current = config.get("wallpaper.current", "")
        resolved = self._resolve_wallpaper_value(conf_current)
        if not resolved:
            return False
        self._current_wallpaper = resolved
        if resolved != previous:
            self._sync_to_file()
            return True
        return False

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
            is_standard = False
            for d in WALLPAPER_DIRS:
                if d.exists():
                    try:
                        if Path(target_path).parent.resolve() == d.resolve():
                            is_standard = True
                            break
                    except Exception:
                        pass
            stored_val = Path(target_path).name if is_standard else target_path
            config.set("wallpaper.current", stored_val)
            self._sync_to_file()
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
