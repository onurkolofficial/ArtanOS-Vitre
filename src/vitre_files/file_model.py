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
from typing import List, Optional, Dict, Any, Union, Tuple, Set

from PySide6.QtCore import QObject, Signal, QFileSystemWatcher, QTimer

from src.vitre_shell.core.i18n import _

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


_EXT_INFO_MAP = {
    # Images
    ".png": ("Image", "image", "image/png"),
    ".jpg": ("Image", "image", "image/jpeg"),
    ".jpeg": ("Image", "image", "image/jpeg"),
    ".webp": ("Image", "image", "image/webp"),
    ".svg": ("Image", "image", "image/svg+xml"),
    ".gif": ("Image", "image", "image/gif"),
    ".bmp": ("Image", "image", "image/bmp"),
    ".ico": ("Image", "image", "image/x-icon"),
    # Video
    ".mp4": ("Video", "video", "video/mp4"),
    ".mkv": ("Video", "video", "video/x-matroska"),
    ".webm": ("Video", "video", "video/webm"),
    ".avi": ("Video", "video", "video/x-msvideo"),
    ".mov": ("Video", "video", "video/quicktime"),
    ".flv": ("Video", "video", "video/x-flv"),
    # Audio
    ".mp3": ("Audio", "music", "audio/mpeg"),
    ".wav": ("Audio", "music", "audio/wav"),
    ".ogg": ("Audio", "music", "audio/ogg"),
    ".flac": ("Audio", "music", "audio/flac"),
    ".m4a": ("Audio", "music", "audio/mp4"),
    ".aac": ("Audio", "music", "audio/aac"),
    # Archive
    ".zip": ("Archive", "package", "application/zip"),
    ".tar": ("Archive", "package", "application/x-tar"),
    ".gz": ("Archive", "package", "application/gzip"),
    ".xz": ("Archive", "package", "application/x-xz"),
    ".bz2": ("Archive", "package", "application/x-bzip2"),
    ".7z": ("Archive", "package", "application/x-7z-compressed"),
    ".rar": ("Archive", "package", "application/vnd.rar"),
    ".deb": ("Archive", "package", "application/vnd.debian.binary-package"),
    ".rpm": ("Archive", "package", "application/x-rpm"),
    ".iso": ("Archive", "package", "application/x-iso9660-image"),
    # Documents
    ".pdf": ("PDF Document", "file_pdf", "application/pdf"),
    ".doc": ("Word Document", "file_doc", "application/msword"),
    ".docx": ("Word Document", "file_doc", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ".odt": ("Word Document", "file_doc", "application/vnd.oasis.opendocument.text"),
    ".rtf": ("Word Document", "file_doc", "application/rtf"),
    ".xls": ("Spreadsheet", "file_sheet", "application/vnd.ms-excel"),
    ".xlsx": ("Spreadsheet", "file_sheet", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ".ods": ("Spreadsheet", "file_sheet", "application/vnd.oasis.opendocument.spreadsheet"),
    ".csv": ("Spreadsheet", "file_sheet", "text/csv"),
    ".ppt": ("Presentation", "file_slide", "application/vnd.ms-powerpoint"),
    ".pptx": ("Presentation", "file_slide", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    ".odp": ("Presentation", "file_slide", "application/vnd.oasis.opendocument.presentation"),
    # Code
    ".py": ("Source Code", "file_code", "text/x-python"),
    ".sh": ("Source Code", "file_code", "text/x-shellscript"),
    ".bash": ("Source Code", "file_code", "text/x-shellscript"),
    ".zsh": ("Source Code", "file_code", "text/x-shellscript"),
    ".js": ("Source Code", "file_code", "text/javascript"),
    ".ts": ("Source Code", "file_code", "text/typescript"),
    ".html": ("Source Code", "file_code", "text/html"),
    ".htm": ("Source Code", "file_code", "text/html"),
    ".css": ("Source Code", "file_code", "text/css"),
    ".json": ("Source Code", "file_code", "application/json"),
    ".c": ("Source Code", "file_code", "text/x-c"),
    ".cpp": ("Source Code", "file_code", "text/x-c++"),
    ".h": ("Source Code", "file_code", "text/x-c"),
    ".hpp": ("Source Code", "file_code", "text/x-c++"),
    ".rs": ("Source Code", "file_code", "text/rust"),
    ".go": ("Source Code", "file_code", "text/x-go"),
    ".sql": ("Source Code", "file_code", "text/x-sql"),
    ".php": ("Source Code", "file_code", "text/x-php"),
    # Text
    ".txt": ("Text Document", "file_text", "text/plain"),
    ".md": ("Text Document", "file_text", "text/markdown"),
    ".log": ("Text Document", "file_text", "text/plain"),
    ".ini": ("Text Document", "file_text", "text/plain"),
    ".conf": ("Text Document", "file_text", "text/plain"),
    ".cfg": ("Text Document", "file_text", "text/plain"),
    ".yaml": ("Text Document", "file_text", "text/yaml"),
    ".yml": ("Text Document", "file_text", "text/yaml"),
    ".toml": ("Text Document", "file_text", "text/toml"),
    # Executable / Desktop
    ".desktop": ("Desktop Shortcut", "desktop", "application/x-desktop"),
    ".bin": ("Executable", "file_plain", "application/octet-stream"),
    ".run": ("Executable", "terminal", "application/x-executable"),
}


class FileInfo:
    """Represents a single file or directory item with rich metadata."""
    def __init__(self, path: Path, entry: Optional[os.DirEntry] = None):
        self.path = path
        self.name = entry.name if entry is not None else (path.name or str(path))
        self.is_dir = False
        self.is_symlink = False
        self.is_hidden = self.name.startswith(".")
        self.size_bytes = 0
        self.size_str = "—"
        self.modified_time: Optional[datetime] = None
        self.modified_str = "—"
        self.file_type = _("File")
        self.icon_name = "file"
        self.permissions = "—"
        self.mime_type = "application/octet-stream"

        self._load_metadata(entry)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FileInfo):
            return self.path.resolve() == other.path.resolve()
        if isinstance(other, Path):
            return self.path.resolve() == other.resolve()
        return False

    def __hash__(self) -> int:
        return hash(self.path.resolve())

    def __repr__(self) -> str:
        return f"FileInfo({self.path.resolve()})"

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

    def _load_metadata(self, entry: Optional[os.DirEntry] = None):
        try:
            if entry is not None:
                try:
                    self.is_symlink = entry.is_symlink()
                except Exception:
                    self.is_symlink = False
                try:
                    st = entry.stat(follow_symlinks=True)
                except Exception:
                    st = entry.stat(follow_symlinks=False)
                self.is_dir = stat.S_ISDIR(st.st_mode)
                self.size_bytes = st.st_size if not self.is_dir else 0
                self.modified_time = datetime.fromtimestamp(st.st_mtime)
                if not self.is_hidden and hasattr(st, "st_file_attributes") and hasattr(stat, "FILE_ATTRIBUTE_HIDDEN"):
                    if bool(st.st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN):
                        self.is_hidden = True
                self.permissions = stat.filemode(st.st_mode)
            else:
                st = self.path.lstat()
                self.is_symlink = stat.S_ISLNK(st.st_mode)
                try:
                    target_stat = self.path.stat()
                    self.is_dir = stat.S_ISDIR(target_stat.st_mode)
                    self.size_bytes = target_stat.st_size if not self.is_dir else 0
                    self.modified_time = datetime.fromtimestamp(target_stat.st_mtime)
                except Exception:
                    self.is_dir = stat.S_ISDIR(st.st_mode)
                    self.size_bytes = st.st_size if not self.is_dir else 0
                    self.modified_time = datetime.fromtimestamp(st.st_mtime)

                if not self.is_hidden and hasattr(st, "st_file_attributes") and hasattr(stat, "FILE_ATTRIBUTE_HIDDEN"):
                    if bool(st.st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN):
                        self.is_hidden = True
                self.permissions = stat.filemode(st.st_mode)

            if self.modified_time:
                self.modified_str = self.modified_time.strftime("%d.%m.%Y %H:%M")

            if self.is_dir:
                self.size_str = "—"
                self.file_type = _("Folder")
                self.icon_name = "folder"
            else:
                self.size_str = self._format_size(self.size_bytes)
                self._resolve_type_and_icon()
        except Exception:
            # Inaccessible / special file — preserve resolved icon and filename
            self.file_type = _("Special File")
            self._resolve_type_and_icon()

    def _format_size(self, b: Union[int, float]) -> str:
        b = max(0, int(b))
        if b < 1024:
            return f"{b} B"
        elif b < 1024 * 1024:
            return f"{b / 1024:.1f} KB"
        elif b < 1024 * 1024 * 1024:
            return f"{b / (1024 * 1024):.1f} MB"
        elif b < 1024 * 1024 * 1024 * 1024:
            return f"{b / (1024 * 1024 * 1024):.2f} GB"
        else:
            return f"{b / (1024 * 1024 * 1024 * 1024):.2f} TB"

    def _resolve_type_and_icon(self):
        ext = self.path.suffix.lower()
        cached = _EXT_INFO_MAP.get(ext)
        if cached:
            type_key, icon, mime = cached
            self.file_type = _(type_key)
            self.icon_name = icon
            self.mime_type = mime
        else:
            mime, _enc = mimetypes.guess_type(self.name)
            self.mime_type = mime or "application/octet-stream"
            from src.vitre_ui.core.svgicons import get_icon_for_file
            self.icon_name = get_icon_for_file(self.path)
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
                    raw_items.append(FileInfo(Path(entry.path), entry=entry))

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
