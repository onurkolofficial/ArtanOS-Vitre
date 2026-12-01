"""
Vitre Files - File Operations Service
Safe filesystem mutations: copy, cut, paste, trash/delete, rename, duplicate, and opening with system defaults.
"""

import json
import os
import socket
import sys
import logging
import shutil
import subprocess
import threading
from pathlib import Path
from typing import List, Optional, Tuple, Set, Union

from PySide6.QtCore import QObject, Signal

logger = logging.getLogger(__name__)

from src.vitre_shell.core.i18n import _
try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None

try:
    from src.vitre_shell.services.notifications import (
        send_ipc_notification,
        send_ipc_progress_update,
        send_ipc_dismiss,
    )
except Exception:
    send_ipc_notification = None
    send_ipc_progress_update = None
    send_ipc_dismiss = None


class FileClipboard:
    """Singleton clipboard for file copying and moving."""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.items: List[Path] = []
            cls._instance.is_cut: bool = False
            cls._instance._cleared: bool = False
        return cls._instance

    def set_copy(self, paths: List[Path]):
        self.items = [p.resolve() for p in paths]
        self.is_cut = False
        self._cleared = False
        self._sync_system_clipboard()
        if bus:
            try:
                bus.emit("clipboard_changed", {"is_cut": False, "items": [str(p) for p in self.items]})
            except Exception:
                pass

    def set_cut(self, paths: List[Path]):
        self.items = [p.resolve() for p in paths]
        self.is_cut = True
        self._cleared = False
        self._sync_system_clipboard()
        if bus:
            try:
                bus.emit("clipboard_changed", {"is_cut": True, "items": [str(p) for p in self.items]})
            except Exception:
                pass

    def clear(self):
        self.items = []
        self.is_cut = False
        self._cleared = True
        try:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            if app:
                app.clipboard().clear()
        except Exception:
            pass
        if bus:
            try:
                bus.emit("clipboard_changed", {"is_cut": False, "items": []})
            except Exception:
                pass

    def has_items(self) -> bool:
        if self.items:
            return True
        if getattr(self, "_cleared", False):
            return False
        try:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            if app:
                qclip = app.clipboard()
                mime = qclip.mimeData()
                if mime and mime.hasFormat("application/x-vitre-files"):
                    return True
                if mime and mime.hasUrls():
                    return any(u.isLocalFile() and Path(u.toLocalFile()).exists() for u in mime.urls())
        except Exception:
            pass
        return False

    def _sync_system_clipboard(self):
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtCore import QMimeData, QUrl
            import json
            app = QApplication.instance()
            if app:
                qclip = app.clipboard()
                mime = QMimeData()
                path_strs = [str(p) for p in self.items]
                mime.setData("application/x-vitre-files", json.dumps(path_strs).encode("utf-8"))
                if self.is_cut:
                    mime.setData("application/x-vitre-cut", b"1")
                mime.setUrls([QUrl.fromLocalFile(p) for p in path_strs])
                mime.setText("\n".join(path_strs))
                qclip.setMimeData(mime)
        except Exception:
            pass


clipboard = FileClipboard()


import threading
import time

_op_counter = int(time.time() * 1000) % 1000000

_ops_lock = threading.Lock()
_active_ops = {}


def _get_next_op_id() -> int:
    global _op_counter
    with _ops_lock:
        _op_counter += 1
        return 9000000 + (_op_counter % 100000)


class FileOpCancelledException(Exception):
    """Raised when a file operation is cancelled by the user."""
    pass


_ops_lock = threading.Lock()
_active_ops = {}


def _register_op(op_id: int):
    ev = threading.Event()
    ev.set()
    with _ops_lock:
        _active_ops[op_id] = {
            "pause_event": ev,
            "is_cancelled": False,
            "is_paused": False,
        }


def _unregister_op(op_id: int):
    with _ops_lock:
        _active_ops.pop(op_id, None)


def _check_op_state(op_id: int):
    with _ops_lock:
        op = _active_ops.get(op_id)
    if not op:
        return
    if op.get("is_cancelled"):
        raise FileOpCancelledException(f"Operation {op_id} was cancelled.")

    pause_ev = op.get("pause_event")
    if pause_ev:
        while not pause_ev.is_set():
            time.sleep(0.1)
            with _ops_lock:
                if op.get("is_cancelled"):
                    raise FileOpCancelledException(f"Operation {op_id} was cancelled while paused.")


def _count_items(paths: List[Path]) -> int:
    """Fast recursive count of total files and directories for accurate progress reporting."""
    count = 0
    for p in paths:
        try:
            if not p.exists():
                continue
            count += 1
            if p.is_dir():
                stack = [p]
                while stack:
                    curr = stack.pop()
                    try:
                        with os.scandir(curr) as it:
                            for entry in it:
                                count += 1
                                try:
                                    if entry.is_dir(follow_symlinks=False):
                                        stack.append(Path(entry.path))
                                except Exception:
                                    pass
                    except Exception:
                        pass
        except Exception:
            pass
    return max(1, count)


def _copy_file_chunked(
    src: Path,
    dst: Path,
    op_id: int,
    title: str,
    dest_dir: Path,
    state: dict,
):
    """
    Copies a file to destination with chunked streaming and intra-file progress updates for large files.
    """
    _check_op_state(op_id)
    try:
        size = src.stat().st_size
    except Exception:
        size = 0

    if size < 1024 * 1024:  # Small file (< 1MB)
        shutil.copy2(src, dst)
        return

    # Large file chunked copy (512 KB)
    chunk_size = 512 * 1024
    copied = 0
    with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
        while True:
            _check_op_state(op_id)
            buf = fsrc.read(chunk_size)
            if not buf:
                break
            fdst.write(buf)
            copied += len(buf)
            now = time.time()
            if now - state["last_emit"] >= 0.05:
                fraction = min(1.0, copied / max(1, size))
                eff = state["processed"] + fraction
                percent = min(99, int((eff / state["total"]) * 100))
                FileOperations._emit_progress_update(op_id, title, src.name, dest_dir, percent)
                FileOperations._process_events_if_needed()
                state["last_emit"] = now

    try:
        shutil.copystat(src, dst)
    except Exception:
        pass


def _copy_item_recursive(
    src: Path,
    dst: Path,
    op_id: int,
    title: str,
    dest_dir: Path,
    state: dict,
):
    """
    Recursively copies a directory tree or file, streaming real-time progress updates.
    """
    _check_op_state(op_id)
    now = time.time()
    if now - state["last_emit"] >= 0.05 or state["processed"] == 0:
        percent = min(99, int((state["processed"] / state["total"]) * 100))
        FileOperations._emit_progress_update(op_id, title, src.name, dest_dir, percent)
        FileOperations._process_events_if_needed()
        state["last_emit"] = now

    if src.is_dir():
        dst.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copystat(src, dst)
        except Exception:
            pass
        state["processed"] += 1
        with os.scandir(src) as it:
            for entry in it:
                _check_op_state(op_id)
                entry_src = Path(entry.path)
                entry_dst = dst / entry.name
                _copy_item_recursive(entry_src, entry_dst, op_id, title, dest_dir, state)
    else:
        _copy_file_chunked(src, dst, op_id, title, dest_dir, state)
        state["processed"] += 1
        now = time.time()
        if now - state["last_emit"] >= 0.05:
            percent = min(99, int((state["processed"] / state["total"]) * 100))
            FileOperations._emit_progress_update(op_id, title, src.name, dest_dir, percent)
            FileOperations._process_events_if_needed()
            state["last_emit"] = now


def _move_item_recursive(
    src: Path,
    dst: Path,
    op_id: int,
    title: str,
    dest_dir: Path,
    state: dict,
):
    """
    Recursively moves a directory tree or file, attempting atomic rename first and falling back to stream copy + delete.
    """
    _check_op_state(op_id)
    now = time.time()
    if now - state["last_emit"] >= 0.05 or state["processed"] == 0:
        percent = min(99, int((state["processed"] / state["total"]) * 100))
        FileOperations._emit_progress_update(op_id, title, src.name, dest_dir, percent)
        FileOperations._process_events_if_needed()
        state["last_emit"] = now

    try:
        shutil.move(str(src), str(dst))
        state["processed"] += 1
        return
    except Exception:
        pass

    if src.is_dir():
        _copy_item_recursive(src, dst, op_id, title, dest_dir, state)
        _delete_item_recursive(src, op_id, title, dest_dir, state, permanent=True)
    else:
        _copy_file_chunked(src, dst, op_id, title, dest_dir, state)
        try:
            src.unlink()
        except Exception:
            pass
        state["processed"] += 1


def _delete_item_recursive(
    item: Path,
    op_id: int,
    title: str,
    dest_label: str,
    state: dict,
    permanent: bool = False,
):
    """
    Recursively deletes or trashes a directory tree or file with real-time progress updates.
    """
    _check_op_state(op_id)
    now = time.time()
    if now - state["last_emit"] >= 0.05 or state["processed"] == 0:
        percent = min(99, int((state["processed"] / state["total"]) * 100))
        FileOperations._emit_progress_update(op_id, title, item.name, dest_label, percent)
        FileOperations._process_events_if_needed()
        state["last_emit"] = now

    if permanent:
        if item.is_dir() and not item.is_symlink():
            with os.scandir(item) as it:
                for entry in it:
                    _check_op_state(op_id)
                    _delete_item_recursive(Path(entry.path), op_id, title, dest_label, state, permanent=True)
            try:
                item.rmdir()
            except Exception:
                pass
            state["processed"] += 1
        else:
            try:
                item.unlink()
            except Exception:
                pass
            state["processed"] += 1
    else:
        # Symlinks must be unlinked directly rather than following the target into trash!
        if os.path.islink(item) or item.is_symlink():
            try:
                item.unlink(missing_ok=True)
            except Exception:
                try:
                    os.remove(item)
                except Exception:
                    if sys.platform != "win32":
                        try:
                            subprocess.run(["pkexec", "rm", "-f", str(item)], check=False)
                        except Exception:
                            pass
            state["processed"] += 1
            return

        trashed = False
        try:
            trash_dir = Path(os.path.expanduser("~/.local/share/Trash/files"))
            trash_dir.mkdir(parents=True, exist_ok=True)
            target = trash_dir / item.name
            if target.exists():
                target = FileOperations._get_unique_target(trash_dir, item.name)
            shutil.move(str(item), str(target))
            trashed = True
        except Exception:
            trashed = False

        if not trashed:
            # Fallback: if moving to Trash failed (e.g. broken symlink, Trash permissions, or OS lock),
            # permanently delete the item so it doesn't linger
            if item.is_dir() and not item.is_symlink():
                try:
                    shutil.rmtree(item, ignore_errors=True)
                except Exception:
                    pass
            else:
                try:
                    item.unlink(missing_ok=True)
                except Exception:
                    try:
                        if os.path.lexists(item):
                            os.remove(item)
                    except Exception:
                        if sys.platform != "win32":
                            try:
                                subprocess.run(["pkexec", "rm", "-rf", str(item)], check=False)
                            except Exception:
                                pass
        state["processed"] += 1


class FileOperations(QObject):
    """
    Executes asynchronous/synchronous file system modifications with real-time notification progress tracking.
    """
    operation_completed = Signal(str)
    operation_failed = Signal(str)

    @classmethod
    def pause_op(cls, op_id: int):
        with _ops_lock:
            op = _active_ops.get(op_id)
            if op:
                op["is_paused"] = True
                if "pause_event" in op:
                    op["pause_event"].clear()
        if send_ipc_progress_update:
            try:
                send_ipc_progress_update(op_id, {"is_paused": True})
            except Exception:
                pass

    @classmethod
    def resume_op(cls, op_id: int):
        with _ops_lock:
            op = _active_ops.get(op_id)
            if op:
                op["is_paused"] = False
                if "pause_event" in op:
                    op["pause_event"].set()
        if send_ipc_progress_update:
            try:
                send_ipc_progress_update(op_id, {"is_paused": False})
            except Exception:
                pass

    @classmethod
    def toggle_pause_op(cls, op_id: int):
        is_paused = False
        with _ops_lock:
            op = _active_ops.get(op_id)
            if op:
                is_paused = not op.get("is_paused", False)
                op["is_paused"] = is_paused
                if "pause_event" in op:
                    if is_paused:
                        op["pause_event"].clear()
                    else:
                        op["pause_event"].set()
        if send_ipc_progress_update:
            try:
                send_ipc_progress_update(op_id, {"is_paused": is_paused})
            except Exception:
                pass

    @classmethod
    def cancel_op(cls, op_id: int):
        with _ops_lock:
            op = _active_ops.get(op_id)
            if op:
                op["is_cancelled"] = True
                if "pause_event" in op:
                    op["pause_event"].set()

    @classmethod
    def _process_events_if_needed(cls):
        try:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            if app and threading.current_thread() is threading.main_thread():
                app.processEvents()
        except Exception:
            pass

    @classmethod
    def _notify_change(cls):
        if bus:
            try:
                bus.emit("files_changed", {})
            except Exception:
                pass

    @classmethod
    def _emit_progress_start(cls, op_id: int, action: str, title: str, current_file: str, target_dir: Union[Path, str]):
        if send_ipc_notification:
            try:
                icon_map = {
                    "copy": "copy",
                    "move": "folder-symlink",
                    "delete": "trash",
                    "trash": "trash",
                }
                send_ipc_notification(
                    app_name="ArtanOS",
                    summary=title,
                    icon=icon_map.get(action, "folder"),
                    timeout_ms=0,
                    urgency=1,
                    app_id="vitre-files",
                    desktop_entry="vitre-files",
                    is_progress=True,
                    is_paused=False,
                    percent=0,
                    current_file=current_file,
                    target_path=str(target_dir) if target_dir else "",
                    id=op_id,
                )
            except Exception:
                pass

    @classmethod
    def _emit_progress_update(cls, op_id: int, title: str, current_file: str, target_dir: Union[Path, str], percent: int):
        if send_ipc_progress_update:
            try:
                send_ipc_progress_update(op_id, {
                    "summary": title,
                    "current_file": current_file,
                    "target_path": str(target_dir) if target_dir else "",
                    "percent": max(0, min(100, percent)),
                })
            except Exception:
                pass

    @classmethod
    def _emit_progress_cancelled(cls, op_id: int, action: str):
        if send_ipc_dismiss:
            try:
                send_ipc_dismiss(op_id)
            except Exception:
                pass
        if send_ipc_notification:
            try:
                send_ipc_notification(
                    app_name="ArtanOS",
                    summary=_("Operation Cancelled"),
                    body=_("File operation was cancelled by user"),
                    icon="stop",
                    timeout_ms=3500,
                    urgency=1,
                    app_id="vitre-files",
                    desktop_entry="vitre-files",
                    id=op_id + 600000,
                )
            except Exception:
                pass

    @classmethod
    def _emit_progress_finish(cls, op_id: int, action: str, success: bool, count: int, target_dir: Union[Path, str]):
        # 1. Dismiss persistent progress notification
        if send_ipc_dismiss:
            try:
                send_ipc_dismiss(op_id)
            except Exception:
                pass
        # 2. Show success popup if succeeded
        if not (success and count > 0) or not send_ipc_notification:
            return
        if action == "copy":
            summary = _("File Copying Successful!")
            body = _("{n} items copied", n=count) if count > 1 else _("1 item copied")
        elif action == "move":
            summary = _("File Moving Successful!")
            body = _("{n} items moved", n=count) if count > 1 else _("1 item moved")
        elif action == "delete":
            summary = _("File Deletion Successful!")
            body = _("{n} items deleted", n=count) if count > 1 else _("1 item deleted")
        elif action == "trash":
            summary = _("File Deletion Successful!")
            body = _("{n} items moved to trash", n=count) if count > 1 else _("1 item moved to trash")
        else:
            summary = _("Operation successful")
            body = ""

        try:
            send_ipc_notification(
                app_name="ArtanOS",
                summary=summary,
                body=body,
                icon="check",
                timeout_ms=4000,
                urgency=1,
                app_id="vitre-files",
                desktop_entry="vitre-files",
                id=op_id + 500000,
            )
        except Exception:
            pass

    @classmethod
    def _do_copy_items(cls, sources: List[Path], dest_dir: Path) -> bool:
        if not sources:
            return False
        op_id = _get_next_op_id()
        _register_op(op_id)
        title = _("Copying Files")
        total_count = _count_items(sources)
        state = {"processed": 0, "total": total_count, "last_emit": 0.0}

        cls._emit_progress_start(op_id, "copy", title, sources[0].name, dest_dir)
        cls._process_events_if_needed()
        copied_count = 0
        try:
            for src in sources:
                _check_op_state(op_id)
                target = dest_dir / src.name
                if target.exists():
                    target = cls._get_unique_target(dest_dir, src.name)
                _copy_item_recursive(src, target, op_id, title, dest_dir, state)
                copied_count += 1
            cls._emit_progress_update(op_id, title, sources[-1].name, dest_dir, 100)
            cls._process_events_if_needed()
            cls._notify_change()
            cls._emit_progress_finish(op_id, "copy", True, max(copied_count, state["processed"]), dest_dir)
            return True
        except FileOpCancelledException:
            cls._notify_change()
            cls._emit_progress_cancelled(op_id, "copy")
            return False
        except Exception as e:
            cls._emit_progress_finish(op_id, "copy", False, copied_count, dest_dir)
            return False
        finally:
            _unregister_op(op_id)

    @classmethod
    def copy_items(cls, sources: List[Path], dest_dir: Path, is_async: bool = False) -> bool:
        if not sources:
            return False
        sources = [Path(s).resolve() for s in sources]
        dest_dir = Path(dest_dir).resolve()
        if is_async:
            t = threading.Thread(target=cls._do_copy_items, args=(sources, dest_dir), daemon=True, name="VitreCopyThread")
            t.start()
            return True
        else:
            return cls._do_copy_items(sources, dest_dir)

    @classmethod
    def _do_move_items(cls, sources: List[Path], dest_dir: Path) -> bool:
        if not sources:
            return False
        op_id = _get_next_op_id()
        _register_op(op_id)
        title = _("Moving Files")
        total_count = _count_items(sources)
        state = {"processed": 0, "total": total_count, "last_emit": 0.0}

        cls._emit_progress_start(op_id, "move", title, sources[0].name, dest_dir)
        cls._process_events_if_needed()
        moved_count = 0
        try:
            for src in sources:
                _check_op_state(op_id)
                target = dest_dir / src.name
                if target.exists():
                    target = cls._get_unique_target(dest_dir, src.name)
                _move_item_recursive(src, target, op_id, title, dest_dir, state)
                moved_count += 1
            cls._emit_progress_update(op_id, title, sources[-1].name, dest_dir, 100)
            cls._process_events_if_needed()
            cls._notify_change()
            cls._emit_progress_finish(op_id, "move", True, max(moved_count, state["processed"]), dest_dir)
            return True
        except FileOpCancelledException:
            cls._notify_change()
            cls._emit_progress_cancelled(op_id, "move")
            return False
        except Exception as e:
            cls._emit_progress_finish(op_id, "move", False, moved_count, dest_dir)
            return False
        finally:
            _unregister_op(op_id)

    @classmethod
    def move_items(cls, sources: List[Path], dest_dir: Path, is_async: bool = False) -> bool:
        if not sources:
            return False
        sources = [Path(s).resolve() for s in sources]
        dest_dir = Path(dest_dir).resolve()
        if is_async:
            t = threading.Thread(target=cls._do_move_items, args=(sources, dest_dir), daemon=True, name="VitreMoveThread")
            t.start()
            return True
        else:
            return cls._do_move_items(sources, dest_dir)

    @classmethod
    def paste_from_clipboard(cls, dest_dir: Path, is_async: bool = False) -> bool:
        if not clipboard.has_items():
            return False
        dest_dir = Path(dest_dir).resolve()
        items_to_move = list(clipboard.items)
        is_cut = clipboard.is_cut
        if not items_to_move:
            try:
                from PySide6.QtWidgets import QApplication
                import json
                app = QApplication.instance()
                if app:
                    mime = app.clipboard().mimeData()
                    if mime:
                        if mime.hasFormat("application/x-vitre-files"):
                            raw = mime.data("application/x-vitre-files").data().decode("utf-8")
                            items_to_move = [Path(p) for p in json.loads(raw)]
                        elif mime.hasUrls():
                            items_to_move = [Path(u.toLocalFile()) for u in mime.urls() if u.toLocalFile()]
                        if mime.hasFormat("application/x-vitre-cut"):
                            is_cut = True
            except Exception:
                pass
        if not items_to_move:
            return False
        if is_cut:
            clipboard.clear()
            return cls.move_items(items_to_move, dest_dir, is_async=is_async)
        else:
            return cls.copy_items(items_to_move, dest_dir, is_async=is_async)

    @classmethod
    def get_protected_paths(cls) -> Set[Path]:
        """
        Returns a set of resolved paths for core system and user directories that must not be deleted.
        Includes Home, root drives, system trash, and default user folders (Desktop, Documents, etc.).
        """
        protected = set()
        try:
            home = Path.home().resolve()
            protected.add(home)

            # Filesystem root / drives
            if sys.platform == "win32":
                sys_drive = Path(os.getenv("SystemDrive", "C:") + "\\").resolve()
                protected.add(sys_drive)
                try:
                    import ctypes, string
                    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
                    for i, letter in enumerate(string.ascii_uppercase):
                        if bitmask & (1 << i):
                            protected.add(Path(f"{letter}:\\").resolve())
                except Exception:
                    pass
            else:
                protected.add(Path("/").resolve())

            # Trash
            trash_dir = Path(os.path.expanduser("~/.local/share/Trash")).resolve()
            trash_files = Path(os.path.expanduser("~/.local/share/Trash/files")).resolve()
            protected.add(trash_dir)
            protected.add(trash_files)

            # Standard user directories from ensure_default_user_folders
            user_dirs = ensure_default_user_folders(home)
            for p in user_dirs.values():
                protected.add(Path(p).resolve())

            # Canonical names in English and Turkish under Home
            standard_names = [
                "Desktop", "Masaüstü", "Masaustu",
                "Documents", "Belgeler",
                "Downloads", "İndirilenler", "Indirilenler",
                "Music", "Müzik", "Muzik",
                "Pictures", "Resimler", "Görseller",
                "Videos", "Videolar",
                "Templates", "Şablonlar", "Sablonlar",
                "Public", "Genel", "Paylaşılan"
            ]
            for name in standard_names:
                protected.add((home / name).resolve())
        except Exception:
            pass
        return protected

    @classmethod
    def is_protected_folder(cls, path: Union[Path, str]) -> bool:
        """
        Returns True if the given path is a protected core system or user folder (e.g. Desktop, Documents).
        Such folders are shielded from accidental deletion.
        """
        if not path:
            return False
        try:
            p = Path(path).resolve()

            # Check if root of drive / filesystem
            if p == p.parent:
                return True
            if sys.platform == "win32" and len(p.parts) == 1:
                return True

            home = Path.home().resolve()
            if p == home:
                return True

            # If directly under home, check if it's one of the standard core folders
            try:
                if p.parent.resolve() == home:
                    norm_name = p.name.strip().lower().replace("i\u0307", "i")
                    core_names = {
                        "desktop", "masaüstü", "masaustu",
                        "documents", "belgeler", "dokumente", "documentos",
                        "downloads", "indirilenler", "telechargements", "descargas",
                        "music", "müzik", "muzik", "musik",
                        "pictures", "resimler", "görseller", "bilder", "images",
                        "videos", "videolar", "vidéos",
                        "templates", "şablonlar", "sablonlar",
                        "public", "genel", "paylaşılan"
                    }
                    if norm_name in core_names:
                        return True
            except Exception:
                pass

            # Full check against protected paths
            for prot in cls.get_protected_paths():
                try:
                    if p == prot:
                        return True
                    if sys.platform == "win32" and str(p).lower() == str(prot).lower():
                        return True
                except Exception:
                    continue
        except Exception:
            pass
        return False

    @classmethod
    def _do_trash_or_delete_items(cls, items: List[Path], permanent: bool = False) -> bool:
        op_id = None
        action_type = "delete" if permanent else "trash"
        try:
            # Filter out protected system / core user folders (Desktop, Documents, etc.)
            filtered_items = [p for p in items if not cls.is_protected_folder(p)]
            if not filtered_items:
                return False
            items = filtered_items

            op_id = _get_next_op_id()
            _register_op(op_id)
            title = _("Deleting Files")
            dest_label = _("Trash") if not permanent else _("Permanently Delete")
            total_count = _count_items(items)
            state = {"processed": 0, "total": total_count, "last_emit": 0.0}

            cls._emit_progress_start(op_id, action_type, title, items[0].name, dest_label)
            cls._process_events_if_needed()

            deleted_count = 0
            for item in items:
                _check_op_state(op_id)
                _delete_item_recursive(item, op_id, title, dest_label, state, permanent=permanent)
                deleted_count += 1

            cls._emit_progress_update(op_id, title, items[-1].name, dest_label, 100)
            cls._process_events_if_needed()
            cls._notify_change()
            cls._emit_progress_finish(op_id, action_type, True, max(deleted_count, state["processed"]), dest_label)
            if bus:
                try:
                    item_names = [p.name for p in items]
                    bus.emit("file_event", {
                        "action": "delete" if permanent else "trash",
                        "items": [str(p) for p in items],
                        "names": item_names,
                        "count": len(items),
                        "permanent": permanent
                    })
                except Exception:
                    pass
            return True
        except FileOpCancelledException:
            cls._notify_change()
            if op_id is not None:
                cls._emit_progress_cancelled(op_id, action_type)
            return False
        except Exception as e:
            if op_id is not None:
                cls._emit_progress_finish(op_id, action_type, False, 0, "")
            return False
        finally:
            if op_id is not None:
                _unregister_op(op_id)

    @classmethod
    def trash_or_delete_items(cls, items: List[Path], permanent: bool = False, is_async: bool = False) -> bool:
        if not items:
            return False
        items = [Path(p) for p in items]
        if is_async:
            t = threading.Thread(target=cls._do_trash_or_delete_items, args=(items, permanent), daemon=True, name="VitreDeleteThread")
            t.start()
            return True
        else:
            return cls._do_trash_or_delete_items(items, permanent=permanent)

    @classmethod
    def restore_items(cls, items: List[Path]) -> int:
        """
        Restores items from Trash back to their original paths as recorded in .trashinfo,
        or fallback to Desktop / Home if original path is missing or invalid.
        Returns the count of successfully restored items.
        """
        restored = 0
        trash_info_dir = Path(os.path.expanduser("~/.local/share/Trash/info"))
        fallback_dest = Path.home() / "Desktop"
        if not fallback_dest.exists():
            fallback_dest = Path.home()

        for item in items:
            try:
                p = Path(item).resolve()
                if not p.exists():
                    continue

                target_dest = None
                info_file = trash_info_dir / f"{p.name}.trashinfo"
                if info_file.exists():
                    try:
                        content = info_file.read_text(encoding="utf-8", errors="ignore")
                        import urllib.parse
                        for line in content.splitlines():
                            if line.startswith("Path="):
                                raw_p = line.split("=", 1)[1].strip()
                                unquoted = urllib.parse.unquote(raw_p)
                                target_dest = Path(unquoted)
                                break
                    except Exception:
                        pass

                if not target_dest:
                    target_dest = fallback_dest / p.name

                target_dest.parent.mkdir(parents=True, exist_ok=True)
                if target_dest.exists():
                    target_dest = cls._get_unique_target(target_dest.parent, target_dest.name)

                shutil.move(str(p), str(target_dest))
                if info_file.exists():
                    try:
                        info_file.unlink()
                    except Exception:
                        pass
                restored += 1
            except Exception:
                pass

        if restored > 0:
            cls._notify_change()
            if send_ipc_notification:
                try:
                    send_ipc_notification(
                        app_name="ArtanOS",
                        summary=_("Restore Successful!"),
                        body=_("{n} items restored", n=restored) if restored > 1 else _("1 item restored"),
                        icon="refresh",
                        timeout_ms=3500,
                        urgency=1,
                        app_id="vitre-files",
                        desktop_entry="vitre-files",
                        id=999901,
                    )
                except Exception:
                    pass
        return restored

    @classmethod
    def rename_item(cls, source: Path, new_name: str) -> bool:
        try:
            new_path = source.parent / new_name
            if new_path.exists():
                return False
            source.rename(new_path)
            cls._notify_change()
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
            cls._notify_change()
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
            cls._notify_change()
            if bus:
                try:
                    bus.emit("file_event", {
                        "action": "create",
                        "type": "folder",
                        "path": str(target),
                        "name": target.name
                    })
                except Exception:
                    pass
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
            cls._notify_change()
            if bus:
                try:
                    bus.emit("file_event", {
                        "action": "create",
                        "type": "file",
                        "path": str(target),
                        "name": target.name
                    })
                except Exception:
                    pass
            return target
        except Exception:
            return None

    @classmethod
    def get_file_association(cls, path_or_ext: Union[Path, str]) -> Optional[str]:
        """Gets user-configured default application or command for a file extension."""
        if isinstance(path_or_ext, Path):
            ext = path_or_ext.suffix.lower().lstrip(".")
        elif isinstance(path_or_ext, str):
            ext = path_or_ext.lower().lstrip(".")
        else:
            return None
        if not ext:
            return None
        try:
            from src.vitre_shell.core.config import config
            val = config.get(f"file_associations.{ext}")
            if val:
                return str(val)
        except Exception:
            pass

        DEFAULT_VITRE_EXT_MAP = {
            "png": "vitre-photos",
            "jpg": "vitre-photos",
            "jpeg": "vitre-photos",
            "webp": "vitre-photos",
            "bmp": "vitre-photos",
            "gif": "vitre-photos",
            "svg": "vitre-photos",
            "ico": "vitre-photos",
            "tiff": "vitre-photos",
            "tif": "vitre-photos",
            "jfif": "vitre-photos",
            "txt": "vitre-notepad",
            "md": "vitre-notepad",
            "markdown": "vitre-notepad",
            "log": "vitre-notepad",
            "note": "vitre-notepad",
            "rst": "vitre-notepad",
            "deb": "vitre-debinstaller",
            "zip": "vitre-archive",
            "rar": "vitre-archive",
            "7z": "vitre-archive",
            "tar": "vitre-archive",
            "gz": "vitre-archive",
            "tgz": "vitre-archive",
            "bz2": "vitre-archive",
            "tbz": "vitre-archive",
            "tbz2": "vitre-archive",
            "xz": "vitre-archive",
            "txz": "vitre-archive",
            "iso": "vitre-archive",
        }
        if ext in DEFAULT_VITRE_EXT_MAP:
            return DEFAULT_VITRE_EXT_MAP[ext]
        return None

    @classmethod
    def set_file_association(cls, ext: str, target: str):
        """Sets user-configured default application or command for a file extension."""
        clean_ext = ext.lower().lstrip(".")
        if not clean_ext or not target:
            return
        try:
            from src.vitre_shell.core.config import config
            config.set(f"file_associations.{clean_ext}", target.strip())
            config.save()
        except Exception:
            pass
        # On Linux, if target is a .desktop file, also update mime default
        if sys.platform != "win32" and target.endswith(".desktop"):
            try:
                import mimetypes
                mime, _ = mimetypes.guess_type(f"file.{clean_ext}")
                if mime:
                    subprocess.run(
                        ["xdg-mime", "default", target, mime],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
            except Exception:
                pass

    @classmethod
    def has_associated_app(cls, path: Path) -> bool:
        """
        Determines whether there is a known or registered application to open the given file.
        Returns False for files without known association or uninstalled handlers.
        """
        try:
            p_res = path.resolve()
            if p_res.is_dir():
                return True
            ext = p_res.suffix.lower()
            if ext == ".desktop":
                return True
            if ext in (".exe", ".bat", ".cmd", ".sh"):
                return True

            # 1. Custom association configured in Vitre
            if cls.get_file_association(p_res):
                return True

            # 2. Windows registry association check
            if sys.platform == "win32":
                if not ext:
                    return False
                try:
                    import winreg
                    with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, ext) as key:
                        val, _ = winreg.QueryValue(key, "")
                        if val:
                            return True
                except Exception:
                    return False

            # 3. Linux xdg-mime / mime check
            else:
                import mimetypes
                mime, _ = mimetypes.guess_type(str(p_res))
                if not mime:
                    return False
                try:
                    res = subprocess.run(
                        ["xdg-mime", "query", "default", mime],
                        capture_output=True,
                        text=True,
                        timeout=1.0,
                        check=False,
                    )
                    handler = res.stdout.strip()
                    if handler and handler.endswith(".desktop"):
                        return True
                except Exception:
                    pass
                return False
        except Exception:
            return False

    @classmethod
    def open_with(cls, path: Path, parent=None, bridge=None, as_admin: Optional[bool] = None) -> bool:
        """
        Displays the frosted-glass Open With lightbox dialog and executes
        the selected application or custom command.
        """
        try:
            if as_admin is None:
                win = parent.window() if (parent and hasattr(parent, "window")) else parent
                if win and getattr(win, "is_admin", False):
                    as_admin = True
                elif hasattr(parent, "is_admin") and parent.is_admin:
                    as_admin = True
                else:
                    try:
                        from src.vitre_shell.services.auth_service import is_running_as_admin
                        as_admin = bool(is_running_as_admin())
                    except Exception:
                        as_admin = bool(os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1")

            from PySide6.QtWidgets import QDialog
            from src.vitre_ui import OpenWithDialog

            dlg = OpenWithDialog(path, parent=parent)
            if dlg.exec() == QDialog.Accepted:
                try:
                    from src.vitre_shell.services.cursor_service import cursor_service
                    cursor_service.start_app_launch_animation(duration_ms=4000, app_name=str(path.name))
                except Exception:
                    pass
                return dlg.launch(bridge=bridge, as_admin=as_admin)
            return False
        except Exception as e:
            logger.error(f"Failed to show OpenWithDialog for {path}: {e}")
            return False

    @classmethod
    def open_item(cls, path: Path, bridge=None, parent=None, as_admin: Optional[bool] = None) -> bool:
        """Opens a file with its default system handler, desktop launcher, or file manager."""
        try:
            p_res = path.resolve()
            if not p_res.is_dir():
                try:
                    from src.vitre_shell.services.cursor_service import cursor_service
                    cursor_service.start_app_launch_animation(duration_ms=4000, app_name=str(path.name))
                except Exception:
                    pass
            if as_admin is None:
                win = parent.window() if (parent and hasattr(parent, "window")) else parent
                if win and getattr(win, "is_admin", False):
                    as_admin = True
                elif hasattr(parent, "is_admin") and parent.is_admin:
                    as_admin = True
                else:
                    try:
                        from src.vitre_shell.services.auth_service import is_running_as_admin
                        as_admin = bool(is_running_as_admin())
                    except Exception:
                        as_admin = bool(os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1")

            file_arg = f'"{p_res}"' if sys.platform == "win32" else f"'{p_res}'"

            # 1. Desktop Entry Shortcut
            if p_res.suffix.lower() == ".desktop" and p_res.is_file():
                try:
                    content = p_res.read_text(encoding="utf-8", errors="ignore")
                    for line in content.splitlines():
                        line = line.strip()
                        if line.startswith("Exec="):
                            cmd = line.split("=", 1)[1].strip()
                            if bridge and hasattr(bridge, "launch_app"):
                                bridge.launch_app(cmd, as_admin=as_admin)
                            else:
                                from src.vitre_shell.services.apps_manager import apps_manager
                                apps_manager.launch(cmd, as_admin=as_admin)
                            return True
                except Exception:
                    pass

            # 2. Directory
            if p_res.is_dir():
                dir_cmd = f"vitre-files '{p_res}'"
                if bridge and hasattr(bridge, "launch_app"):
                    bridge.launch_app(dir_cmd, as_admin=as_admin)
                    return True
                else:
                    from src.vitre_shell.services.apps_manager import apps_manager
                    return apps_manager.launch(dir_cmd, as_admin=as_admin)

            # 3. Custom Vitre Association
            custom_target = cls.get_file_association(p_res)
            if custom_target:
                # If launching inside Vitre Desktop Shell, use launch_app
                desktop = None
                if parent and hasattr(parent, "launch_app"):
                    desktop = parent
                elif parent and hasattr(parent, "window") and hasattr(parent.window(), "launch_app"):
                    desktop = parent.window()
                if not desktop and bridge:
                    if hasattr(bridge, "launch_app"):
                        desktop = bridge
                    elif hasattr(bridge, "desktop") and hasattr(getattr(bridge, "desktop", None), "launch_app"):
                        desktop = getattr(bridge, "desktop", None)
                if not desktop:
                    try:
                        from PySide6.QtWidgets import QApplication
                        for top_w in QApplication.topLevelWidgets():
                            if hasattr(top_w, "launch_app"):
                                desktop = top_w
                                break
                    except Exception:
                        pass
                if desktop and hasattr(desktop, "launch_app") and custom_target in ("vitre-photos", "vitre-notepad", "vitre-debinstaller", "vitre-videos", "vitre-archive"):
                    file_cmd = f"{custom_target} {file_arg}"
                    if desktop.launch_app(file_cmd, as_admin=as_admin):
                        return True

                cmd = custom_target
                for ph in ("%f", "%F", "%u", "%U"):
                    if ph in cmd:
                        cmd = cmd.replace(ph, file_arg)
                if file_arg not in cmd and not custom_target.endswith(".desktop"):
                    cmd = f"{cmd} {file_arg}"
                try:
                    from src.vitre_shell.services.apps_manager import apps_manager
                    return apps_manager.launch(cmd, as_admin=as_admin)
                except Exception:
                    subprocess.Popen(cmd, shell=True, start_new_session=True)
                    return True

            # 4. Check if an application is associated with this file
            if not cls.has_associated_app(p_res):
                return cls.open_with(p_res, parent=parent, bridge=bridge, as_admin=as_admin)

            # 5. Regular File standard launch
            p_str = str(p_res)
            if as_admin:
                try:
                    from src.vitre_shell.services.apps_manager import apps_manager
                    return apps_manager.launch(f'"{p_str}"', as_admin=True)
                except Exception:
                    pass

            if sys.platform == "win32":
                try:
                    os.startfile(p_str)
                    return True
                except OSError as e:
                    # WinError 1155: No application is associated with the specified file
                    logger.warning(f"No application associated with {p_res} ({e}), opening OpenWithDialog")
                    return cls.open_with(p_res, parent=parent, bridge=bridge, as_admin=as_admin)
            else:
                proc = subprocess.Popen(["xdg-open", p_str], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    proc.wait(timeout=0.2)
                    if proc.returncode not in (0, None):
                        return cls.open_with(p_res, parent=parent, bridge=bridge, as_admin=as_admin)
                except subprocess.TimeoutExpired:
                    pass
                return True
        except Exception as e:
            logger.error(f"Error opening item {path}: {e}")
            return cls.open_with(path, parent=parent, bridge=bridge, as_admin=as_admin)

    @classmethod
    def open_in_terminal(cls, path: Path, bridge=None, as_admin: bool = False) -> bool:
        """Launches terminal with working directory set to path. If as_admin, uses pkexec/runas."""
        try:
            try:
                from src.vitre_shell.services.cursor_service import cursor_service
                cursor_service.start_app_launch_animation(duration_ms=4000, app_name="Terminal")
            except Exception:
                pass
            p = path.resolve() if path.is_dir() else path.parent.resolve()
            # Ensure directory exists; fallback to home
            if not p.exists() or not p.is_dir():
                p = Path.home()
            p_str = str(p)
            if bridge and hasattr(bridge, "launch_app"):
                if sys.platform == "win32":
                    safe = p_str.replace('"', '\\"')
                    cmd = f'vitre-terminal --working-directory \"{safe}\"'
                else:
                    import shlex

                    cmd = f"vitre-terminal --working-directory {shlex.quote(p_str)}"
                try:
                    # Try as_admin aware launch
                    bridge.launch_app(cmd, as_admin=as_admin)
                except TypeError:
                    # Fallback for old bridge without as_admin
                    if as_admin:
                        from src.vitre_shell.services.apps_manager import apps_manager

                        apps_manager.launch(cmd, as_admin=True)
                    else:
                        bridge.launch_app(cmd)
                return True
            else:
                # Direct launch without bridge
                if as_admin:
                    # Elevated launch via pkexec/runas
                    try:
                        from src.vitre_shell.services.apps_manager import apps_manager

                        # Use apps_manager elevated helper
                        cmd = f"vitre-terminal --working-directory \"{p_str}\"" if sys.platform == "win32" else f"vitre-terminal --working-directory {p_str}"
                        # Use shlex for proper quoting on Linux
                        if sys.platform != "win32":
                            import shlex

                            cmd = f"vitre-terminal --working-directory {shlex.quote(p_str)}"
                        if apps_manager.launch(cmd, as_admin=True):
                            return True
                    except Exception:
                        pass
                # Try native binary first, fallback to python script for dev environment
                try:
                    if shutil.which("vitre-terminal"):
                        subprocess.Popen(
                            ["vitre-terminal", "--working-directory", p_str],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                    else:
                        raise FileNotFoundError("vitre-terminal not in PATH")
                except (FileNotFoundError, OSError):
                    # Fallback: launch via python main.py
                    try:
                        _proj_root = Path(__file__).resolve().parent.parent.parent
                        _term_script = _proj_root / "src" / "vitre_terminal" / "main.py"
                        if _term_script.exists():
                            base = [sys.executable, str(_term_script), "--working-directory", p_str]
                            if as_admin:
                                from src.vitre_shell.services.apps_manager import apps_manager

                                if apps_manager._launch_elevated(base):
                                    return True
                            subprocess.Popen(
                                base,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                start_new_session=True,
                            )
                        else:
                            subprocess.Popen(
                                ["vitre-terminal", "--working-directory", p_str],
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                            )
                    except Exception:
                        subprocess.Popen(
                            ["vitre-terminal", "--working-directory", p_str],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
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


def ensure_default_user_folders(base_path: Optional[Path] = None) -> dict:
    """
    Ensures standard user directories exist:
    - Desktop
    - Documents
    - Downloads
    - Music
    - Pictures
    - Videos
    Uses fixed standard English physical paths (Desktop, Documents, Downloads, etc.)
    and automatically migrates any legacy localized folders (e.g. Resimler -> Pictures)
    by moving existing files and removing the redundant legacy directory.
    """
    home = (base_path or Path.home()).resolve()

    dir_specs = {
        "desktop": ("Desktop", ["Masaüstü", "Masaustu"]),
        "documents": ("Documents", ["Belgeler"]),
        "downloads": ("Downloads", ["İndirilenler", "Indirilenler"]),
        "music": ("Music", ["Müzik", "Muzik"]),
        "pictures": ("Pictures", ["Resimler", "Görseller"]),
        "videos": ("Videos", ["Videolar"]),
    }

    resolved = {}
    for key, (en_name, legacy_names) in dir_specs.items():
        std_path = home / en_name
        try:
            std_path.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        resolved[key] = std_path

        # Migrate any legacy localized folders into the standard folder
        for legacy_name in legacy_names:
            legacy_path = home / legacy_name
            if legacy_path.exists() and legacy_path.is_dir() and legacy_path != std_path:
                try:
                    for item in list(legacy_path.iterdir()):
                        dest = std_path / item.name
                        if not dest.exists():
                            shutil.move(str(item), str(dest))
                    # Remove empty legacy directory
                    if not any(legacy_path.iterdir()):
                        legacy_path.rmdir()
                except Exception as e:
                    logger.debug(f"[ensure_user_directories] Migration note for {legacy_path}: {e}")

    return resolved


ensure_user_directories = ensure_default_user_folders


def _handle_bus_pause(data: dict):
    op_id = data.get("id")
    if op_id is not None:
        FileOperations.pause_op(op_id)


def _handle_bus_resume(data: dict):
    op_id = data.get("id")
    if op_id is not None:
        FileOperations.resume_op(op_id)


def _handle_bus_toggle_pause(data: dict):
    op_id = data.get("id")
    if op_id is not None:
        FileOperations.toggle_pause_op(op_id)


def _handle_bus_cancel(data: dict):
    op_id = data.get("id")
    if op_id is not None:
        FileOperations.cancel_op(op_id)


if bus:
    try:
        bus.on("file_op_pause", _handle_bus_pause)
        bus.on("file_op_resume", _handle_bus_resume)
        bus.on("file_op_toggle_pause", _handle_bus_toggle_pause)
        bus.on("file_op_cancel", _handle_bus_cancel)
    except Exception:
        pass


_CONTROL_SERVER_STARTED = False
_CONTROL_SOCKET_PATH = os.path.join(
    os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "vitre-files-ops.sock"
)


def start_operation_control_server() -> bool:
    """Listens for pause/cancel commands from the shell's notification toast.

    File operations run in the vitre-files Wayland process while the toast is
    drawn by the shell process, so in-process bus events cannot reach them.
    """
    global _CONTROL_SERVER_STARTED
    if _CONTROL_SERVER_STARTED or os.name == "nt":
        return False

    try:
        if os.path.exists(_CONTROL_SOCKET_PATH):
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            probe.settimeout(0.2)
            try:
                probe.connect(_CONTROL_SOCKET_PATH)
                probe.close()
                return False
            except Exception:
                probe.close()
                try:
                    os.unlink(_CONTROL_SOCKET_PATH)
                except Exception:
                    pass

        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(_CONTROL_SOCKET_PATH)
        server.listen(8)
        server.settimeout(1.0)
    except Exception as exc:
        logger.debug("File operation control socket unavailable: %s", exc)
        return False

    def _loop():
        while True:
            try:
                conn, _addr = server.accept()
                raw = conn.recv(4096)
                conn.close()
                if not raw:
                    continue
                data = json.loads(raw.decode("utf-8"))
                op_id = data.get("id")
                action = str(data.get("action") or "").lower()
                if op_id is None:
                    continue
                if action == "pause":
                    FileOperations.pause_op(op_id)
                elif action == "resume":
                    FileOperations.resume_op(op_id)
                elif action == "toggle":
                    FileOperations.toggle_pause_op(op_id)
                elif action == "cancel":
                    FileOperations.cancel_op(op_id)
            except socket.timeout:
                continue
            except Exception:
                break

    threading.Thread(target=_loop, daemon=True, name="vitre-files-op-control").start()
    _CONTROL_SERVER_STARTED = True
    return True
