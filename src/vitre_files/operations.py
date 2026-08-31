"""
Vitre Files - File Operations Service
Safe filesystem mutations: copy, cut, paste, trash/delete, rename, duplicate, and opening with system defaults.
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QObject, Signal

from src.vitre_shell.i18n import _


class FileClipboard:
    """Singleton clipboard for file copying and moving."""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.items: List[Path] = []
            cls._instance.is_cut: bool = False
        return cls._instance

    def set_copy(self, paths: List[Path]):
        self.items = [p.resolve() for p in paths]
        self.is_cut = False

    def set_cut(self, paths: List[Path]):
        self.items = [p.resolve() for p in paths]
        self.is_cut = True

    def clear(self):
        self.items = []
        self.is_cut = False

    def has_items(self) -> bool:
        return bool(self.items)


clipboard = FileClipboard()


class FileOperations(QObject):
    """
    Executes asynchronous/synchronous file system modifications.
    """
    operation_completed = Signal(str)
    operation_failed = Signal(str)

    @classmethod
    def copy_items(cls, sources: List[Path], dest_dir: Path) -> bool:
        try:
            for src in sources:
                target = dest_dir / src.name
                if target.exists():
                    target = cls._get_unique_target(dest_dir, src.name)
                if src.is_dir():
                    shutil.copytree(src, target)
                else:
                    shutil.copy2(src, target)
            return True
        except Exception as e:
            return False

    @classmethod
    def move_items(cls, sources: List[Path], dest_dir: Path) -> bool:
        try:
            for src in sources:
                target = dest_dir / src.name
                if target.exists():
                    target = cls._get_unique_target(dest_dir, src.name)
                shutil.move(str(src), str(target))
            return True
        except Exception as e:
            return False

    @classmethod
    def paste_from_clipboard(cls, dest_dir: Path) -> bool:
        if not clipboard.has_items():
            return False
        if clipboard.is_cut:
            ok = cls.move_items(clipboard.items, dest_dir)
            if ok:
                clipboard.clear()
            return ok
        else:
            return cls.copy_items(clipboard.items, dest_dir)

    @classmethod
    def trash_or_delete_items(cls, items: List[Path], permanent: bool = False) -> bool:
        try:
            trash_dir = Path(os.path.expanduser("~/.local/share/Trash/files"))
            trash_dir.mkdir(parents=True, exist_ok=True)

            for item in items:
                if permanent:
                    if item.is_dir() and not item.is_symlink():
                        shutil.rmtree(item)
                    else:
                        item.unlink()
                else:
                    # Move to Trash folder
                    target = trash_dir / item.name
                    if target.exists():
                        target = cls._get_unique_target(trash_dir, item.name)
                    shutil.move(str(item), str(target))
            return True
        except Exception as e:
            return False

    @classmethod
    def rename_item(cls, source: Path, new_name: str) -> bool:
        try:
            new_path = source.parent / new_name
            if new_path.exists():
                return False
            source.rename(new_path)
            return True
        except Exception:
            return False

    @classmethod
    def duplicate_item(cls, source: Path) -> bool:
        try:
            target = cls._get_unique_target(source.parent, source.name, suffix=" - Kopyası")
            if source.is_dir():
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)
            return True
        except Exception:
            return False

    @classmethod
    def get_unique_name(cls, parent: Path, base_name: str) -> Path:
        """
        Returns a unique Path in parent for base_name.
        If base_name exists, tries 'stem (1)ext', 'stem (2)ext', etc.
        """
        orig_p = Path(base_name)
        stem = orig_p.stem
        ext = orig_p.suffix

        cand = parent / f"{stem}{ext}"
        if not cand.exists():
            return cand

        counter = 1
        while True:
            cand = parent / f"{stem} ({counter}){ext}"
            if not cand.exists():
                return cand
            counter += 1

    @classmethod
    def create_folder(cls, parent_dir: Path, name: Optional[str] = None) -> Optional[Path]:
        """
        Creates a new folder without modal dialog.
        Auto-increments name if it already exists: 'isim (1)', 'isim (2)', etc.
        Returns the created Path on success, None on failure.
        """
        try:
            folder_name = name if name else _("New Folder")
            target = cls.get_unique_name(parent_dir, folder_name)
            target.mkdir(parents=True, exist_ok=False)
            return target
        except Exception:
            return None

    @classmethod
    def create_file(cls, parent_dir: Path, name: Optional[str] = None, initial_content: str = "") -> Optional[Path]:
        """
        Creates a new file without modal dialog.
        Auto-increments name if it already exists: 'isim (1).txt', 'isim (2).txt', etc.
        Returns the created Path on success, None on failure.
        """
        try:
            file_name = name if name else f"{_('New Document')}.txt"
            target = cls.get_unique_name(parent_dir, file_name)
            target.write_text(initial_content, encoding="utf-8")
            return target
        except Exception:
            return None

    @classmethod
    def open_item(cls, path: Path, bridge=None) -> bool:
        """Opens a file with its default system handler, desktop launcher, or file manager."""
        try:
            p_res = path.resolve()
            # 1. Desktop Entry Shortcut
            if p_res.suffix.lower() == ".desktop" and p_res.is_file():
                try:
                    content = p_res.read_text(encoding="utf-8", errors="ignore")
                    for line in content.splitlines():
                        line = line.strip()
                        if line.startswith("Exec="):
                            cmd = line.split("=", 1)[1].strip()
                            if bridge and hasattr(bridge, "launch_app"):
                                bridge.launch_app(cmd)
                            else:
                                subprocess.Popen(cmd.split(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            return True
                except Exception:
                    pass

            # 2. Directory
            if p_res.is_dir():
                if bridge and hasattr(bridge, "launch_app"):
                    bridge.launch_app(f"vitre-files '{p_res}'")
                    return True

            # 3. Regular File
            p_str = str(p_res)
            if sys.platform == "win32":
                os.startfile(p_str)
            else:
                subprocess.Popen(["xdg-open", p_str], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

    @classmethod
    def open_in_terminal(cls, path: Path, bridge=None) -> bool:
        """Launches terminal with working directory set to path."""
        try:
            p_str = str(path.resolve() if path.is_dir() else path.parent.resolve())
            if bridge and hasattr(bridge, "launch_app"):
                bridge.launch_app(f"vitre-terminal --dir '{p_str}'")
            else:
                subprocess.Popen(["vitre-terminal", "--dir", p_str], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

    @classmethod
    def _get_unique_target(cls, parent: Path, original_name: str, suffix: str = "") -> Path:
        orig_p = Path(original_name)
        stem = orig_p.stem
        ext = orig_p.suffix

        cand = parent / f"{stem}{suffix}{ext}"
        if not cand.exists():
            return cand

        counter = 1
        while True:
            cand = parent / f"{stem}{suffix} ({counter}){ext}"
            if not cand.exists():
                return cand
            counter += 1
