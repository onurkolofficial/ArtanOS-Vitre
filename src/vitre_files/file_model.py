"""
Vitre Files - File System Model & Services
High-performance file listing, MIME mapping, sorting, filtering, and watcher.
"""

import os
import sys
import stat
import logging
import mimetypes
from pathlib import Path
from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any

from PySide6.QtCore import QObject, Signal, QFileSystemWatcher, QTimer

from src.vitre_shell.i18n import _

logger = logging.getLogger("Artan Linux.Files")

try:
    from src.vitre_shell.services.auth_service import is_running_as_admin
except Exception:
    def is_running_as_admin() -> bool:
        try:
            if sys.platform.startswith("win"):
                import ctypes
                return ctypes.windll.shell32.IsUserAnAdmin() != 0
            return os.geteuid() == 0
        except Exception:
            return False


class SortField(Enum):
    NAME = "name"
    SIZE = "size"
    DATE = "date"
    TYPE = "type"


class SortOrder(Enum):
    ASCENDING = "asc"
    DESCENDING = "desc"


class ViewMode(Enum):
    GRID = "grid"
    LIST = "list"


class IconSize(Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


STANDARD_FOLDER_KEYS = {
    # Desktop
    "desktop": "Desktop",
    "masaüstü": "Desktop",
    "masaustu": "Desktop",
    "schreibtisch": "Desktop",
    "bureau": "Desktop",
    "escritorio": "Desktop",
    "рабочий стол": "Desktop",
    # Documents
    "documents": "Documents",
    "belgeler": "Documents",
    "dokumente": "Documents",
    "documentos": "Documents",
    "документы": "Documents",
    # Downloads
    "downloads": "Downloads",
    "indirilenler": "Downloads",
    "i\u0307ndirilenler": "Downloads",
    "téléchargements": "Downloads",
    "descargas": "Downloads",
    "загрузки": "Downloads",
    # Music
    "music": "Music",
    "müzik": "Music",
    "muzik": "Music",
    "musik": "Music",
    "musique": "Music",
    "música": "Music",
    "музыка": "Music",
    # Pictures
    "pictures": "Pictures",
    "resimler": "Pictures",
    "görseller": "Pictures",
    "bilder": "Pictures",
    "images": "Pictures",
    "imágenes": "Pictures",
    "изображения": "Pictures",
    # Videos
    "videos": "Videos",
    "videolar": "Videos",
    "vidéos": "Videos",
    "vídeos": "Videos",
    "видео": "Videos",
    # Templates
    "templates": "Templates",
    "şablonlar": "Templates",
    "sablonlar": "Templates",
    "vorlagen": "Templates",
    "modèles": "Templates",
    "plantillas": "Templates",
    "шаблоны": "Templates",
    # Public
    "public": "Public",
    "genel": "Public",
    "paylaşılan": "Public",
    "öffentlich": "Public",
    "público": "Public",
    "общедоступные": "Public",
}


def get_standard_folder_display_name(path: Path, raw_name: Optional[str] = None) -> str:
    """
    Returns localized folder name if the path represents a standard user directory,
    otherwise returns the raw folder name.
    """
    try:
        r_path = path.resolve()
        home = Path.home().resolve()
        name = raw_name or path.name or str(path)

        if r_path == home:
            return _("Home")

        # Check if trash
        trash_files = Path(os.path.expanduser("~/.local/share/Trash/files")).resolve()
        trash_dir = Path(os.path.expanduser("~/.local/share/Trash")).resolve()
        if r_path in (trash_files, trash_dir) or name.lower() in ("trash", "çöp kutusu", "cop kutusu"):
            return _("Trash")

        # Check standard user folders directly under Home or matching standard names
        is_under_home = False
        try:
            is_under_home = (r_path.parent.resolve() == home)
        except Exception:
            pass

        norm = name.strip().lower().replace("i\u0307", "i")
        if (is_under_home or norm in STANDARD_FOLDER_KEYS) and norm in STANDARD_FOLDER_KEYS:
            canonical = STANDARD_FOLDER_KEYS[norm]
            return _(canonical)

        return name
    except Exception:
        return raw_name or (path.name if hasattr(path, "name") else str(path))


class FileInfo:
    """Represents a single file or directory item with rich metadata."""
    def __init__(self, path: Path):
        self.path = path
        self.name = path.name or str(path)
        self.is_dir = False
        self.is_symlink = False
        self.is_hidden = self.name.startswith(".")
        self.size_bytes = 0
        self.size_str = "—"
        self.modified_time: Optional[datetime] = None
        self.modified_str = "—"
        self.file_type = _("File")
        from src.vitre_shell.qvitre.svgicons import get_icon_for_file
        self.icon_name = get_icon_for_file(self.path)
        self.permissions = "—"
        self.mime_type = "application/octet-stream"

        self._load_metadata()

    @property
    def display_name(self) -> str:
        """Returns localized display name for standard user folders, otherwise physical name."""
        if self.is_dir:
            return get_standard_folder_display_name(self.path, self.name)
        return self.name

    def get_tooltip_text(self) -> str:
        """Constructs rich localized tooltip for file manager items."""
        title = self.display_name
        if self.is_dir and title != self.name:
            title = f"{self.display_name} ({self.name})"
        return f"{title}\n{_('Type')}: {self.file_type}\n{_('Size')}: {self.size_str}\n{_('Modified Date')}: {self.modified_str}"

    def _load_metadata(self):
        try:
            st = self.path.lstat()
            self.is_symlink = stat.S_ISLNK(st.st_mode)
            
            # Resolve target if symlink to check is_dir
            try:
                target_stat = self.path.stat()
                self.is_dir = stat.S_ISDIR(target_stat.st_mode)
                self.size_bytes = target_stat.st_size if not self.is_dir else 0
                self.modified_time = datetime.fromtimestamp(target_stat.st_mtime)
            except Exception:
                self.is_dir = stat.S_ISDIR(st.st_mode)
                self.size_bytes = st.st_size if not self.is_dir else 0
                self.modified_time = datetime.fromtimestamp(st.st_mtime)

            if self.modified_time:
                self.modified_str = self.modified_time.strftime("%d.%m.%Y %H:%M")

            if self.is_dir:
                self.size_str = "—"
                self.file_type = _("Folder")
                self.icon_name = "folder"
            else:
                self.size_str = self._format_size(self.size_bytes)
                self._resolve_type_and_icon()

            # Check Windows hidden file attribute if present
            if not self.is_hidden and hasattr(st, "st_file_attributes") and hasattr(stat, "FILE_ATTRIBUTE_HIDDEN"):
                if bool(st.st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN):
                    self.is_hidden = True

            # Permissions string
            self.permissions = stat.filemode(st.st_mode)
        except Exception:
            # Inaccessible / special file — preserve resolved icon and filename
            self.file_type = _("Special File")
            self._resolve_type_and_icon()

    def _format_size(self, b: int) -> str:
        if b < 1024:
            return f"{b} B"
        elif b < 1024 * 1024:
            return f"{b / 1024:.1f} KB"
        elif b < 1024 * 1024 * 1024:
            return f"{b / (1024 * 1024):.1f} MB"
        else:
            return f"{b / (1024 * 1024 * 1024):.2f} GB"

    def _resolve_type_and_icon(self):
        ext = self.path.suffix.lower()
        mime, _enc = mimetypes.guess_type(str(self.path))
        self.mime_type = mime or "application/octet-stream"

        from src.vitre_shell.qvitre.svgicons import get_icon_for_file
        self.icon_name = get_icon_for_file(self.path)

        if ext in (".png", ".jpg", ".jpeg", ".webp", ".svg", ".bmp", ".gif", ".ico"):
            self.file_type = _("Image")
        elif ext in (".mp4", ".mkv", ".webm", ".avi", ".mov", ".flv"):
            self.file_type = _("Video")
        elif ext in (".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac"):
            self.file_type = _("Audio")
        elif ext in (".zip", ".tar", ".gz", ".xz", ".bz2", ".7z", ".rar", ".deb", ".rpm", ".iso"):
            self.file_type = _("Archive")
        elif ext == ".pdf":
            self.file_type = _("PDF Document")
        elif ext in (".doc", ".docx", ".odt", ".rtf"):
            self.file_type = _("Word Document")
        elif ext in (".xls", ".xlsx", ".ods", ".csv"):
            self.file_type = _("Spreadsheet")
        elif ext in (".ppt", ".pptx", ".odp"):
            self.file_type = _("Presentation")
        elif ext in (".py", ".sh", ".bash", ".zsh", ".js", ".ts", ".html", ".htm", ".css", ".json", ".c", ".cpp", ".h", ".hpp", ".rs", ".go", ".sql", ".php"):
            self.file_type = _("Source Code")
        elif ext in (".txt", ".md", ".log", ".ini", ".conf", ".cfg", ".yaml", ".yml", ".toml"):
            self.file_type = _("Text Document")
        elif ext == ".desktop":
            self.file_type = _("Desktop Shortcut")
        elif ext in (".bin", ".run") or (self.permissions and "x" in self.permissions):
            self.file_type = _("Executable")
        else:
            self.file_type = _("File")

    def retranslate(self):
        """Refreshes localized attributes upon language switch."""
        if self.is_dir:
            self.file_type = _("Folder")
        else:
            self._resolve_type_and_icon()


class FileSystemService(QObject):
    """
    Core filesystem navigation, indexing, and watcher service.
    """
    directory_changed = Signal(Path)
    files_updated = Signal(list)  # List[FileInfo]
    history_changed = Signal(bool, bool)  # (can_back, can_forward)
    error_occurred = Signal(str)
    permission_denied = Signal(Path)

    def __init__(self, initial_path: Optional[Path] = None, parent=None):
        super().__init__(parent)
        self.current_path = (initial_path or Path.home()).resolve()
        self.history: List[Path] = [self.current_path]
        self.history_index: int = 0
        
        self.show_hidden: bool = False
        self.search_query: str = ""
        self.sort_field: SortField = SortField.NAME
        self.sort_order: SortOrder = SortOrder.ASCENDING
        self.folders_first: bool = True
        self.view_mode: ViewMode = ViewMode.GRID

        # File watcher
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self._on_dir_changed_externally)

        try:
            from src.vitre_shell.core.event_bus import bus
            if bus:
                bus.on("files_changed", lambda data: self.refresh())
        except Exception:
            pass

        try:
            from src.vitre_files.operations import ensure_default_user_folders
            ensure_default_user_folders()
        except Exception:
            pass

        self._cached_files: List[FileInfo] = []
        self.last_error: Optional[Exception] = None
        self.last_permission_denied: bool = False

    def set_path(self, path: Path, add_to_history: bool = True) -> bool:
        """Navigates to a specific directory path."""
        try:
            target = path.resolve()
            if not target.exists() or not target.is_dir():
                self.error_occurred.emit(_("Directory does not exist or is inaccessible."))
                return False

            self.current_path = target

            if add_to_history:
                # Truncate forward history
                self.history = self.history[:self.history_index + 1]
                self.history.append(target)
                self.history_index = len(self.history) - 1

            self._update_watcher()
            self._update_history_state()
            self.directory_changed.emit(self.current_path)
            self.refresh()
            return True
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False

    def go_back(self) -> bool:
        if self.can_go_back():
            self.history_index -= 1
            target = self.history[self.history_index]
            return self.set_path(target, add_to_history=False)
        return False

    def go_forward(self) -> bool:
        if self.can_go_forward():
            self.history_index += 1
            target = self.history[self.history_index]
            return self.set_path(target, add_to_history=False)
        return False

    def go_up(self) -> bool:
        parent = self.current_path.parent
        if parent != self.current_path:
            return self.set_path(parent)
        return False

    def can_go_back(self) -> bool:
        return self.history_index > 0

    def can_go_forward(self) -> bool:
        return self.history_index < len(self.history) - 1

    def _update_history_state(self):
        self.history_changed.emit(self.can_go_back(), self.can_go_forward())

    def _update_watcher(self):
        # Remove old directories and watch current — robust against PermissionError / invalid pointer
        try:
            watched = []
            try:
                watched = list(self.watcher.directories())
            except Exception:
                watched = []
            if watched:
                try:
                    self.watcher.removePaths(watched)
                except Exception as e:
                    logger.debug(f"Watcher removePaths failed: {e}")
            # Guard against sensitive / unreadable paths (e.g. /root when not admin)
            try:
                p_str = str(self.current_path)
                if not self.current_path.exists():
                    return
                # Skip root-sensitive paths for non-admin users
                if p_str in ("/", "/root") and not is_running_as_admin():
                    logger.debug(f"Watcher skip privileged path {p_str} (not admin)")
                    return
                if not os.access(p_str, os.R_OK | os.X_OK):
                    logger.debug(f"Watcher skip unreadable path {p_str}")
                    return
                if p_str in watched:
                    return
                # QFileSystemWatcher.addPath returns bool; handle permission denied gracefully
                ok = False
                try:
                    ok = self.watcher.addPath(p_str)
                except Exception as e:
                    # Qt may print inotify_add_watch error to stderr; swallow
                    logger.debug(f"Watcher addPath exception for {p_str}: {e}")
                    ok = False
                if not ok:
                    logger.debug(f"Watcher addPath returned False for {p_str} (permission denied or limit)")
            except Exception as e:
                logger.debug(f"Watcher update error for {self.current_path}: {e}")
        except Exception as e:
            logger.debug(f"Watcher outer error: {e}")

    def _on_dir_changed_externally(self, path: str):
        if Path(path) == self.current_path:
            self.refresh()

    def refresh(self):
        """Scans current directory, applies filters and sorts."""
        try:
            raw_items: List[FileInfo] = []
            with os.scandir(self.current_path) as it:
                for entry in it:
                    p = Path(entry.path)
                    raw_items.append(FileInfo(p))

            self._cached_files = raw_items
            self.last_error = None
            self.last_permission_denied = False
            filtered = self._apply_filters_and_sort(raw_items)
            self.files_updated.emit(filtered)
        except Exception as e:
            self.last_error = e
            is_perm = isinstance(e, PermissionError) or getattr(e, "errno", None) == 13 or "Permission denied" in str(e) or "Access is denied" in str(e)
            self.last_permission_denied = bool(is_perm and not is_running_as_admin())
            if self.last_permission_denied:
                try:
                    self.permission_denied.emit(self.current_path)
                except Exception:
                    pass
            self.error_occurred.emit(f"{_('Error reading directory')}: {e}")
            self.files_updated.emit([])

    def set_search_query(self, query: str):
        self.search_query = query.strip().lower()
        filtered = self._apply_filters_and_sort(self._cached_files)
        self.files_updated.emit(filtered)

    def set_show_hidden(self, show: bool):
        if self.show_hidden != show:
            self.show_hidden = show
            filtered = self._apply_filters_and_sort(self._cached_files)
            self.files_updated.emit(filtered)

    def set_sorting(self, field: SortField, order: SortOrder):
        self.sort_field = field
        self.sort_order = order
        filtered = self._apply_filters_and_sort(self._cached_files)
        self.files_updated.emit(filtered)

    def set_view_mode(self, mode: ViewMode):
        self.view_mode = mode

    def get_displayed_files(self) -> List[FileInfo]:
        """Returns files currently displayed matching show_hidden and search filters."""
        return self._apply_filters_and_sort(self._cached_files)

    def get_file_count(self) -> int:
        """Returns the item count according to show_hidden and search_query filters.
        If show_hidden is True: counts all files (or matching search files).
        If show_hidden is False: counts only visible non-hidden files.
        """
        if self.search_query:
            return len(self._apply_filters_and_sort(self._cached_files))
        if self.show_hidden:
            return len(self._cached_files)
        return sum(1 for f in self._cached_files if not f.is_hidden)

    def _apply_filters_and_sort(self, items: List[FileInfo]) -> List[FileInfo]:
        res = []
        for item in items:
            # Hidden filter
            if not self.show_hidden and item.is_hidden:
                continue
            # Search query filter
            if self.search_query and self.search_query not in item.name.lower():
                continue
            res.append(item)

        # Sort key helper
        def sort_key(item: FileInfo):
            if self.sort_field == SortField.NAME:
                val = item.name.lower()
            elif self.sort_field == SortField.SIZE:
                val = item.size_bytes
            elif self.sort_field == SortField.DATE:
                val = item.modified_time.timestamp() if item.modified_time else 0
            elif self.sort_field == SortField.TYPE:
                val = (item.file_type.lower(), item.name.lower())
            else:
                val = item.name.lower()
            return val

        reverse = (self.sort_order == SortOrder.DESCENDING)

        if self.folders_first:
            folders = [i for i in res if i.is_dir]
            files = [i for i in res if not i.is_dir]
            folders.sort(key=sort_key, reverse=reverse)
            files.sort(key=sort_key, reverse=reverse)
            return folders + files
        else:
            res.sort(key=sort_key, reverse=reverse)
            return res
