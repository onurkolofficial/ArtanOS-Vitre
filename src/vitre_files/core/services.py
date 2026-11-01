# -*- coding: utf-8 -*-
"""
Vitre Files - Core File System Services & Item Model
High-performance file listing, MIME mapping, sorting, filtering, and watcher.
"""

import os
import sys
import stat
import logging
import mimetypes
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any, Union, Tuple, Set

from PySide6.QtCore import QObject, Signal, QFileSystemWatcher, QTimer

from src.vitre_shell.core.i18n import _
from src.vitre_files.core.constants import (
    SortField, SortOrder, ViewMode, IconSize,
    STANDARD_FOLDER_KEYS, _EXT_INFO_MAP
)

logger = logging.getLogger("Artan Linux.Files")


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
            try:
                from src.vitre_ui.core.svgicons import get_icon_for_file
                self.icon_name = get_icon_for_file(self.path)
            except Exception:
                self.icon_name = "file"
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
        self.last_permission_denied: bool = False

        # File watcher
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self._on_dir_changed_externally)

        self._watch_current_dir()

    def _is_admin_mode(self) -> bool:
        """Determines if the service operates within an administrative/elevated session."""
        if os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1":
            return True
        p = self.parent()
        if p is not None:
            if getattr(p, "is_admin", False):
                return True
            if hasattr(p, "window"):
                try:
                    w = p.window()
                    if w is not None and getattr(w, "is_admin", False):
                        return True
                except Exception:
                    pass
        try:
            from src.vitre_shell.services.auth_service import is_running_as_admin
            if is_running_as_admin():
                return True
        except Exception:
            pass
        return False

    def _list_dir_elevated(self, path: Path) -> List[FileInfo]:
        """Fallback directory listing with elevated privileges (e.g. pkexec/sudo on Linux)."""
        results: List[FileInfo] = []
        try:
            import subprocess
            py_code = (
                "import os, sys\n"
                "p = sys.argv[1]\n"
                "with os.scandir(p) as it:\n"
                "    for e in it:\n"
                "        print(e.name)\n"
            )
            cmd = ["pkexec", sys.executable, "-c", py_code, str(path)]
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    name = line.strip()
                    if not name:
                        continue
                    if not self.show_hidden and name.startswith("."):
                        continue
                    results.append(FileInfo(path / name))
                return results
        except Exception as e:
            logger.warning(f"Elevated directory listing fallback failed: {e}")
        return results

    def _watch_current_dir(self):
        dirs = self.watcher.directories()
        if dirs:
            self.watcher.removePaths(dirs)
        if self.current_path.exists() and self.current_path.is_dir():
            try:
                self.watcher.addPath(str(self.current_path))
            except Exception as e:
                logger.warning(f"Failed to add path to watcher: {e}")

    def _on_dir_changed_externally(self, path: str):
        if Path(path).resolve() == self.current_path:
            self.refresh()

    def set_path(self, path: Path) -> bool:
        """Navigates to specified directory (alias for navigate_to)."""
        return self.navigate_to(path)

    def navigate_to(self, path: Path, add_to_history: bool = True) -> bool:
        """Navigates to specified directory and refreshes listing."""
        try:
            target = path.resolve()
            if not target.exists():
                self.error_occurred.emit(_("Directory does not exist: {path}").format(path=str(path)))
                return False

            if not target.is_dir():
                self.error_occurred.emit(_("Specified path is not a directory: {path}").format(path=str(path)))
                return False

            is_adm = self._is_admin_mode()

            # Check read permission if not in admin mode
            if not is_adm:
                has_perm = True
                try:
                    if hasattr(os, "supports_effective_ids") and os.access in os.supports_effective_ids:
                        has_perm = os.access(target, os.R_OK, effective_ids=True)
                    else:
                        has_perm = os.access(target, os.R_OK)
                except Exception:
                    has_perm = os.access(target, os.R_OK)

                if not has_perm:
                    self.last_permission_denied = True
                    self.permission_denied.emit(target)
                    return False

            self.last_permission_denied = False
            self.current_path = target
            self._watch_current_dir()

            if add_to_history:
                if self.history_index < len(self.history) - 1:
                    self.history = self.history[:self.history_index + 1]
                if not self.history or self.history[-1] != target:
                    self.history.append(target)
                    self.history_index = len(self.history) - 1
                self.history_changed.emit(self.can_go_back(), self.can_go_forward())

            self.directory_changed.emit(self.current_path)
            self.refresh()
            return True

        except PermissionError:
            self.permission_denied.emit(path)
            return False
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False

    def can_go_back(self) -> bool:
        return self.history_index > 0

    def can_go_forward(self) -> bool:
        return self.history_index < len(self.history) - 1

    def go_back(self) -> bool:
        if self.can_go_back():
            self.history_index -= 1
            path = self.history[self.history_index]
            self.history_changed.emit(self.can_go_back(), self.can_go_forward())
            return self.navigate_to(path, add_to_history=False)
        return False

    def go_forward(self) -> bool:
        if self.can_go_forward():
            self.history_index += 1
            path = self.history[self.history_index]
            self.history_changed.emit(self.can_go_back(), self.can_go_forward())
            return self.navigate_to(path, add_to_history=False)
        return False

    def go_up(self) -> bool:
        parent = self.current_path.parent
        if parent != self.current_path and parent.exists():
            return self.navigate_to(parent)
        return False

    def refresh(self):
        """Scans current directory, sorts and filters entries, and emits files_updated."""
        try:
            is_adm = self._is_admin_mode()
            if not self.current_path.exists():
                self.files_updated.emit([])
                return

            if not is_adm:
                has_perm = True
                try:
                    if hasattr(os, "supports_effective_ids") and os.access in os.supports_effective_ids:
                        has_perm = os.access(self.current_path, os.R_OK, effective_ids=True)
                    else:
                        has_perm = os.access(self.current_path, os.R_OK)
                except Exception:
                    has_perm = os.access(self.current_path, os.R_OK)

                if not has_perm:
                    self.last_permission_denied = True
                    self.permission_denied.emit(self.current_path)
                    self.files_updated.emit([])
                    return

            raw_files: List[FileInfo] = []
            try:
                with os.scandir(self.current_path) as it:
                    for entry in it:
                        if not self.show_hidden and entry.name.startswith("."):
                            continue
                        try:
                            info = FileInfo(Path(entry.path), entry=entry)
                            raw_files.append(info)
                        except Exception:
                            continue
            except PermissionError:
                if is_adm:
                    raw_files = self._list_dir_elevated(self.current_path)
                else:
                    self.last_permission_denied = True
                    self.permission_denied.emit(self.current_path)
                    self.files_updated.emit([])
                    return

            self.last_permission_denied = False
            filtered = self._filter_files(raw_files)
            sorted_files = self._sort_files(filtered)
            self.files_updated.emit(sorted_files)

        except PermissionError:
            if not self._is_admin_mode():
                self.last_permission_denied = True
                self.permission_denied.emit(self.current_path)
            self.files_updated.emit([])
        except Exception as e:
            self.error_occurred.emit(str(e))
            self.files_updated.emit([])

    def _filter_files(self, files: List[FileInfo]) -> List[FileInfo]:
        if not self.search_query:
            return files
        q = self.search_query.lower()
        return [f for f in files if q in f.name.lower() or q in f.display_name.lower()]

    def _sort_files(self, files: List[FileInfo]) -> List[FileInfo]:
        reverse = (self.sort_order == SortOrder.DESCENDING)

        def sort_key(item: FileInfo):
            if self.sort_field == SortField.NAME:
                primary = item.name.lower()
            elif self.sort_field == SortField.SIZE:
                primary = item.size_bytes
            elif self.sort_field == SortField.DATE:
                primary = item.modified_time or datetime.min
            elif self.sort_field == SortField.TYPE:
                primary = (item.file_type.lower(), item.name.lower())
            else:
                primary = item.name.lower()

            if self.folders_first:
                return (not item.is_dir, primary)
            return primary

        return sorted(files, key=sort_key, reverse=reverse)

    def set_search_query(self, query: str):
        self.search_query = query.strip()
        self.refresh()

    def set_show_hidden(self, show: bool):
        self.show_hidden = show
        self.refresh()

    def set_sort(self, field: SortField, order: Optional[SortOrder] = None):
        self.sort_field = field
        if order is not None:
            self.sort_order = order
        self.refresh()

    def set_folders_first(self, folders_first: bool):
        self.folders_first = folders_first
        self.refresh()


__all__ = [
    "FileInfo",
    "FileSystemService",
    "get_standard_folder_display_name",
]

