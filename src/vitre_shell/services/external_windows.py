"""
External Windows Discovery and Management Service.
Interacts with Arvit Wayland Compositor control socket ($XDG_RUNTIME_DIR/arvit.sock)
and provides fallback to X11 (wmctrl) to enumerate, focus, and close external system windows.
"""

import json
import os
import shutil
import socket
import subprocess
from pathlib import Path
from typing import List, Optional


def _get_icon_for_app(app_id: str, title: str) -> str:
    """Heuristic mapping from app_id or window title to icon name."""
    cand = (app_id or title or "").lower()
    if "term" in cand or "bash" in cand:
        return "terminal"
    if "web" in cand or "browser" in cand or "firefox" in cand or "chrome" in cand or "chromium" in cand:
        return "network"
    if "file" in cand or "nautilus" in cand or "thunar" in cand or "dolphin" in cand:
        return "folder"
    if "edit" in cand or "text" in cand or "code" in cand or "gedit" in cand:
        return "file"
    if "calc" in cand:
        return "calculator"
    if "setting" in cand or "config" in cand or "control" in cand:
        return "settings"
    if "video" in cand or "player" in cand or "vlc" in cand or "mpv" in cand:
        return "video"
    if "music" in cand or "audio" in cand:
        return "music"
    if "photo" in cand or "image" in cand or "gimp" in cand:
        return "image"
    return "app"


# How many times a window is re-asked for a thumbnail before the dock gives
# up and shows the app icon. A window that has just mapped usually has no
# buffer yet, so a single miss is not worth caching permanently -- but an
# endless retry loop would re-query the compositor on every hover.
_THUMB_MAX_ATTEMPTS = 3


class ExternalWindowItem:
    """
    Adapter representing an external system window (running under Arvit Wayland or X11),
    compatible with AltTabCardWidget and AltTabSwitcherOverlay.
    """
    def __init__(
        self,
        win_id: str,
        title: str,
        app_id: str = "",
        icon_name: str = "",
        workspace: int = 0,
        backend: str = "arvit",
        minimized: bool = False,
    ):
        self.win_id = str(win_id)
        self.title = title or app_id or "Window"
        self.app_id = app_id or title
        self.icon_name = icon_name or _get_icon_for_app(app_id, title)
        self.workspace = workspace
        self.backend = backend
        self.minimized = bool(minimized)
        self._cached_preview_pixmap = None
        self._thumb_failed = False
        self._thumb_attempts = 0
        # Lets window_switcher.py treat local top-level windows through the
        # same code path as in-process VitreWindowContainer instances.
        self.instance_id = str(win_id)

    def windowTitle(self) -> str:
        return self.title

    def isVisible(self) -> bool:
        return not self.minimized

    def isHidden(self) -> bool:
        return self.minimized

    def grab(self):
        """Returns a QPixmap preview, fetching it from the compositor once.

        Out-of-process windows cannot be grabbed locally (Wayland has no
        such protocol), so this asks arvit for a PNG. The result is cached:
        the dock rebuilds preview cards on every hover, and a capture per
        hover would hammer the compositor.
        """
        if self._cached_preview_pixmap is None and not self._thumb_failed:
            try:
                from PySide6.QtGui import QPixmap
                data = external_windows_service.thumbnail(self.win_id)
                if data:
                    pixmap = QPixmap()
                    if pixmap.loadFromData(data, "PNG") and not pixmap.isNull():
                        self._cached_preview_pixmap = pixmap
                    else:
                        self._thumb_failed = True
                else:
                    # No buffer yet is the common case right after mapping;
                    # retry a few times before giving up for the session.
                    self._thumb_attempts += 1
                    if self._thumb_attempts >= _THUMB_MAX_ATTEMPTS:
                        self._thumb_failed = True
            except Exception:
                self._thumb_failed = True
        return self._cached_preview_pixmap

    def invalidate_thumbnail(self):
        """Forces the next grab() to re-fetch from the compositor."""
        self._cached_preview_pixmap = None
        self._thumb_failed = False
        self._thumb_attempts = 0

    def activate(self):
        external_windows_service.focus_window(self.win_id, backend=self.backend)

    def _focus_content(self):
        self.activate()

    def close(self):
        external_windows_service.close_window(self.win_id, backend=self.backend)

    def minimize(self) -> bool:
        """Minimizes the window (Wayland has no protocol; compositor-side)."""
        return external_windows_service.minimize_window(self.win_id, backend=self.backend)

    def restore(self) -> bool:
        return external_windows_service.restore_window(self.win_id, backend=self.backend)

    def toggle_minimize(self) -> bool:
        return external_windows_service.toggle_minimize(self.win_id, backend=self.backend)

    def close_window(self):
        self.close()

    def __repr__(self):
        return f"<ExternalWindowItem id={self.win_id} title={self.title!r} app={self.app_id!r}>"


class ExternalWindowsService:
    """Service to discover and control external application windows."""

    def __init__(self):
        self._arvit_sock_path: Optional[Path] = None

    def _get_arvit_sock(self) -> Optional[Path]:
        runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
        p = Path(runtime) / "arvit.sock"
        if p.exists():
            return p
        fallback = Path("/tmp/arvit.sock")
        if fallback.exists():
            return fallback
        return None

    def get_windows(self, workspace: Optional[int] = None) -> List[ExternalWindowItem]:
        """Queries active external windows from Arvit socket, falling back to X11.

        When `workspace` is given, only windows tagged to that workspace
        (relative to the active one) are returned. Without a workspace-aware
        compositor socket, all windows are returned unfiltered.
        """
        items = self._get_all_windows()

        if workspace is None:
            return items

        try:
            state = self.get_workspace_state()
            active = int(state.get("active", 0))
        except Exception:
            return items

        if workspace == active:
            return [w for w in items if getattr(w, "workspace", 0) == active]
        return [w for w in items if getattr(w, "workspace", 0) == workspace]

    def _get_all_windows(self) -> List[ExternalWindowItem]:
        sock_path = self._get_arvit_sock()
        if sock_path:
            items = self._query_arvit_windows(sock_path)
            if items is not None:
                return items

        # Fallback to X11 wmctrl
        return self._query_x11_windows()

    def _query_arvit_windows(self, sock_path: Path) -> Optional[List[ExternalWindowItem]]:
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(0.25)
            s.connect(str(sock_path))
            s.sendall(b"WINDOWS\n")

            buf = b""
            while True:
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
                if b"\n" in chunk:
                    break
            s.close()

            line = buf.decode("utf-8", errors="ignore").strip()
            if not line or not line.startswith("["):
                return None

            data = json.loads(line)
            results = []
            for entry in data:
                wid = entry.get("id", "")
                title = entry.get("title", "")
                app_id = entry.get("app_id", "")
                if wid:
                    try:
                        ws = int(entry.get("workspace", 0))
                    except (TypeError, ValueError):
                        ws = 0
                    results.append(ExternalWindowItem(
                        win_id=wid,
                        title=title,
                        app_id=app_id,
                        workspace=ws,
                        backend="arvit",
                        minimized=bool(entry.get("minimized", False)),
                    ))
            return results
        except Exception:
            return None

    def _query_x11_windows(self) -> List[ExternalWindowItem]:
        if not shutil.which("wmctrl"):
            return []
        try:
            res = subprocess.run(
                ["wmctrl", "-l", "-x"],
                capture_output=True,
                text=True,
                timeout=0.3
            )
            if res.returncode != 0:
                return []

            results = []
            for line in res.stdout.strip().splitlines():
                parts = line.split(None, 4)
                if len(parts) < 5:
                    continue
                win_id, ws_str, client_mach, wm_class, title = parts
                # Ignore desktop background or vitre shell internal panels/windows
                wm_class_l = wm_class.lower()
                title_l = title.lower()
                if any(skip in wm_class_l or skip in title_l for skip in ("vitre-shell", "desktop", "dock", "panel", "flyout")):
                    continue
                try:
                    ws = int(ws_str)
                    ws = max(0, ws)
                except ValueError:
                    ws = 0

                results.append(ExternalWindowItem(
                    win_id=win_id,
                    title=title,
                    app_id=wm_class,
                    workspace=ws,
                    backend="x11"
                ))
            return results
        except Exception:
            return []

    def focus_window(self, win_id: str, backend: str = "arvit"):
        """Activates and gives focus to the target external window."""
        if backend == "arvit":
            sock_path = self._get_arvit_sock()
            if sock_path:
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.settimeout(0.2)
                    s.connect(str(sock_path))
                    s.sendall(f"FOCUS:{win_id}\n".encode("utf-8"))
                    s.close()
                    return
                except Exception:
                    pass

        # Fallback to X11 wmctrl
        if shutil.which("wmctrl"):
            try:
                subprocess.run(["wmctrl", "-i", "-a", win_id], timeout=0.3)
            except Exception:
                pass

    # --- Workspace control (arvit F5) -------------------------------
    #
    # The compositor owns workspaces: it keeps per-view workspace tags and
    # hides views belonging to other workspaces. The shell only requests
    # switches and asks for the current state.

    def _send_arvit(self, command: str, timeout: float = 0.25) -> Optional[str]:
        """Sends a raw command to the arvit control socket, returns the reply."""
        sock_path = self._get_arvit_sock()
        if not sock_path:
            return None
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(timeout)
            s.connect(str(sock_path))
            s.sendall(command.encode("utf-8"))
            buf = b""
            while True:
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
                if b"\n" in chunk:
                    break
            s.close()
            return buf.decode("utf-8", errors="ignore").strip() or None
        except Exception:
            return None

    def thumbnail(self, win_id, width: int = 168, height: int = 104,
                  timeout: float = 2.0) -> Optional[bytes]:
        """Fetches a PNG preview of a compositor-side window.

        The control socket answers ``THUMB:`` with a length-prefixed frame
        rather than a newline-terminated line, so this cannot go through
        :meth:`_send_arvit` -- the payload contains newlines and would be
        truncated at the first one.

        Returns ``None`` when the compositor has no readable buffer for the
        window yet (it maps before its first commit), when the buffer format
        cannot be read back, or when the compositor is unavailable. Callers
        must treat that as "no thumbnail" and fall back to the app icon --
        it is a normal condition, not an error.
        """
        sock_path = self._get_arvit_sock()
        if not sock_path:
            return None
        s = None
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(timeout)
            s.connect(str(sock_path))
            s.sendall(f"THUMB:{win_id}:{width}x{height}\n".encode("utf-8"))

            header = b""
            while b"\n" not in header:
                chunk = s.recv(64)
                if not chunk:
                    return None
                header += chunk
                if len(header) > 256:
                    return None

            line, _, rest = header.partition(b"\n")
            if not line.startswith(b"THUMBOK:"):
                return None
            length = int(line[len(b"THUMBOK:"):])
            if length <= 0 or length > 8 * 1024 * 1024:
                return None

            payload = bytearray(rest)
            while len(payload) < length:
                chunk = s.recv(min(65536, length - len(payload)))
                if not chunk:
                    return None
                payload += chunk
            return bytes(payload)
        except Exception:
            return None
        finally:
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass

    def get_workspace_state(self) -> dict:
        """Returns {"active": int, "count": int, "windows": [int, ...]}.

        Falls back to a single-workspace state when the compositor socket
        is unavailable (e.g. under the Xvfb fallback session).
        """
        raw = self._send_arvit("WORKSPACES\n")
        if not raw:
            return {"active": 0, "count": 1, "windows": [0]}
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and "active" in data:
                return data
        except Exception:
            pass
        return {"active": 0, "count": 1, "windows": [0]}

    def set_active_workspace(self, index: int) -> bool:
        """Requests a workspace switch. Returns True when the compositor
        accepted the request."""
        if index < 0:
            return False
        return self._send_arvit(f"WORKSPACE:{int(index)}\n") == "OK"

    def move_window_to_workspace(self, win_id: str, index: int) -> bool:
        """Moves a window to another workspace (tagging it there)."""
        if not win_id or index < 0:
            return False
        return self._send_arvit(f"TAG:{win_id}:{int(index)}\n") == "OK"

    # --- minimize ------------------------------------------------
    #
    # Wayland has no minimize protocol: the client stays mapped and the
    # compositor hides it in the scene graph. Arvit's control socket exposes
    # this directly.

    def minimize_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Minimizes a window. No X11 equivalent, so no-op there."""
        if backend != "arvit":
            return False
        return self._send_arvit(f"MINIMIZE:{win_id}\n") == "OK"

    def restore_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Restores a minimized window, pulling it onto the active workspace."""
        if backend != "arvit":
            return False
        return self._send_arvit(f"RESTORE:{win_id}\n") == "OK"

    def toggle_minimize(self, win_id: str, backend: str = "arvit") -> bool:
        """Toggles a window's minimized state."""
        if backend != "arvit":
            return False
        return self._send_arvit(f"TOGGLE_MIN:{win_id}\n") == "OK"

    def close_window(self, win_id: str, backend: str = "arvit"):
        """Sends close request to the target external window."""
        if backend == "arvit":
            sock_path = self._get_arvit_sock()
            if sock_path:
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.settimeout(0.2)
                    s.connect(str(sock_path))
                    s.sendall(f"CLOSE:{win_id}\n".encode("utf-8"))
                    s.close()
                    return
                except Exception:
                    pass

        # Fallback to X11 wmctrl
        if shutil.which("wmctrl"):
            try:
                subprocess.run(["wmctrl", "-i", "-c", win_id], timeout=0.3)
            except Exception:
                pass


external_windows_service = ExternalWindowsService()
