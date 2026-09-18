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
    ):
        self.win_id = str(win_id)
        self.title = title or app_id or "Window"
        self.app_id = app_id or title
        self.icon_name = icon_name or _get_icon_for_app(app_id, title)
        self.workspace = workspace
        self.backend = backend
        self._cached_preview_pixmap = None

    def windowTitle(self) -> str:
        return self.title

    def isVisible(self) -> bool:
        return True

    def isHidden(self) -> bool:
        return False

    def grab(self):
        return None

    def activate(self):
        external_windows_service.focus_window(self.win_id, backend=self.backend)

    def _focus_content(self):
        self.activate()

    def close(self):
        external_windows_service.close_window(self.win_id, backend=self.backend)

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

    def get_windows(self) -> List[ExternalWindowItem]:
        """Queries active external windows from Arvit socket, falling back to X11."""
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
                    results.append(ExternalWindowItem(
                        win_id=wid,
                        title=title,
                        app_id=app_id,
                        backend="arvit"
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
