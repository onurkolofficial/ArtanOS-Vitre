"""
LinOS Desktop Environment - Applications Manager
Scans and parses .desktop files, resolves categories and icons, provides fuzzy searching.
"""

import os
import re
import subprocess
import configparser
from pathlib import Path
from typing import List, Dict, Any
import logging

logger = logging.getLogger("LinOS.Apps")

# Language-neutral sentinel for "show every category" (displayed translated).
ALL = "all"

APP_DIRS = [
    Path("/usr/share/applications"),
    Path("/usr/local/share/applications"),
    Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "applications",
]

CATEGORY_MAP = {
    "Development": "Geliştirme",
    "Office": "Ofis & Belgeler",
    "Graphics": "Grafik & Tasarım",
    "Multimedia": "Medya & Ses",
    "AudioVideo": "Medya & Ses",
    "Network": "İnternet & Ağ",
    "System": "Sistem Araçları",
    "Utility": "Yardımcı Programlar",
    "Settings": "Ayarlar & Yapılandırma",
    "Game": "Oyunlar"
}


class AppsManager:
    ALL = "all"

    def __init__(self):
        self._apps: List[Dict[str, Any]] = []
        self._categories: List[str] = [ALL]
        self.rescan()

    @property
    def apps(self) -> List[Dict[str, Any]]:
        return self._apps

    @property
    def categories(self) -> List[str]:
        return self._categories

    def rescan(self) -> None:
        apps_dict = {}
        for app_dir in APP_DIRS:
            if not app_dir.exists():
                continue
            for file_path in app_dir.glob("*.desktop"):
                try:
                    app_info = self._parse_desktop_file(file_path)
                    if app_info and not app_info.get("nodisplay", False):
                        apps_dict[app_info["id"]] = app_info
                except Exception as e:
                    logger.debug(f"Error parsing {file_path}: {e}")

        # If no system apps found (e.g. running on non-Linux or fresh rootfs), provide standard default suite
        if not apps_dict:
            self._apps = self._get_fallback_apps()
        else:
            self._apps = sorted(list(apps_dict.values()), key=lambda x: x["name"].lower())

        cats = set()
        for app in self._apps:
            cats.add(app.get("category_display", "Yardımcı Programlar"))
        self._categories = [ALL] + sorted(list(cats))

    def _parse_desktop_file(self, path: Path) -> Dict[str, Any]:
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        cp.read(path, encoding="utf-8", errors="ignore")
        if not cp.has_section("Desktop Entry"):
            return None

        entry = cp["Desktop Entry"]
        if entry.get("Type", "Application") != "Application":
            return None

        name = entry.get("Name", path.stem)
        exec_cmd = entry.get("Exec", "")
        # Remove %u, %f, %U etc.
        exec_clean = re.sub(r"%[a-zA-Z]", "", exec_cmd).strip()
        icon = entry.get("Icon", "application-x-executable")
        comment = entry.get("Comment", "")
        nodisplay = entry.getboolean("NoDisplay", fallback=False)
        categories_raw = entry.get("Categories", "").split(";")

        cat_display = "Yardımcı Programlar"
        for c in categories_raw:
            c = c.strip()
            if c in CATEGORY_MAP:
                cat_display = CATEGORY_MAP[c]
                break

        return {
            "id": path.stem,
            "name": name,
            "exec": exec_clean,
            "icon": icon,
            "comment": comment,
            "nodisplay": nodisplay,
            "category_display": cat_display,
            "path": str(path)
        }

    def search(self, query: str, category: str = ALL) -> List[Dict[str, Any]]:
        q = query.strip().lower()
        results = []
        for app in self._apps:
            if category != ALL and app.get("category_display") != category:
                continue
            if not q:
                results.append(app)
                continue
            name_score = app["name"].lower().find(q)
            comm_score = app["comment"].lower().find(q)
            if name_score != -1 or comm_score != -1:
                results.append(app)
        return results

    def launch(self, app_id_or_exec: str) -> bool:
        # Search by id first
        target_exec = app_id_or_exec
        for app in self._apps:
            if app["id"] == app_id_or_exec:
                target_exec = app["exec"]
                break

        if not target_exec:
            return False

        try:
            subprocess.Popen(target_exec, shell=True, start_new_session=True)
            return True
        except Exception as e:
            logger.error(f"Failed to launch '{target_exec}': {e}")
            return False

    def _get_fallback_apps(self) -> List[Dict[str, Any]]:
        return [
            {"id": "linos-settings", "name": "LinOS Ayarlar", "exec": "linos-settings", "icon": "preferences-system", "comment": "Sistem ve masaüstü tercihleri", "category_display": "Ayarlar & Yapılandırma"},
            {"id": "linos-terminal", "name": "LinOS Terminal", "exec": "x-terminal-emulator", "icon": "utilities-terminal", "comment": "Gelişmiş komut satırı arayüzü", "category_display": "Sistem Araçları"},
            {"id": "linos-files", "name": "Dosya Yöneticisi", "exec": "linos-files", "icon": "system-file-manager", "comment": "Dosya ve klasörleri görüntüle", "category_display": "Sistem Araçları"},
            {"id": "calc", "name": "Hesap Makinesi", "exec": "linos-calculator", "icon": "accessories-calculator", "comment": "Hızlı ve gelişmiş matematiksel hesaplamalar", "category_display": "Yardımcı Programlar"},
            {"id": "editor", "name": "Metin Düzenleyici", "exec": "linos-text-editor", "icon": "accessories-text-editor", "comment": "Kod ve metin düzenleme", "category_display": "Ofis & Belgeler"},
            {"id": "web-browser", "name": "Web Tarayıcısı", "exec": "linos-web-browser", "icon": "text-html", "comment": "Sekmeli web tarayıcısı, yer işaretleri ve indirme yöneticisi", "category_display": "İnternet & Ağ"},
            {"id": "driver-manager", "name": "Sürücü Yöneticisi", "exec": "linos-driver-manager", "icon": "jockey", "comment": "NVIDIA, AMD ve entegre grafik sürücü yönetimi", "category_display": "Sistem Araçları"},
            {"id": "vlc", "name": "Medya Oynatıcı", "exec": "vlc", "icon": "vlc", "comment": "Video ve ses dosyalarını oynat", "category_display": "Medya & Ses"},
            {"id": "code", "name": "Kod Editörü", "exec": "code", "icon": "code", "comment": "Kaynak kod ve proje geliştirme", "category_display": "Geliştirme"},
        ]


apps_manager = AppsManager()
