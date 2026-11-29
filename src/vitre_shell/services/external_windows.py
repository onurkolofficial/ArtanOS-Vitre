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
import time
from pathlib import Path
from typing import List, Optional


# Shell overlay modes, mirrored by arvit's OVERLAY control command. See
# ExternalWindowsService.set_shell_overlay.
OVERLAY_OFF = 0    # the shell's desktop surface is pinned to the bottom again
OVERLAY_MENU = 1   # modal shell surface: the application windows are hidden
OVERLAY_PEEK = 2   # dock preview: the applications stay, the shell draws over

# Windows belonging to the shell itself. The panels, menus and dialogs are
# separate Wayland surfaces created by the same Qt process as the desktop
# surface, and arvit cannot tell them apart from an application's windows
# (it only knows one desktop view). Without this filter every open menu would
# get a dock entry of its own.
SHELL_APP_IDS = (
    "vitre-shell",
    "vitre-session",
    "vitre-desktop",
    "vitre-overlay",
)


def is_shell_window(item) -> bool:
    """True for a window that belongs to the Vitre shell, not to an app."""
    cand = ((getattr(item, "app_id", "") or "") + " " +
            (getattr(item, "title", "") or "")).lower()
    if not cand.strip():
        return False
    return any(marker in cand for marker in SHELL_APP_IDS)


def _get_icon_for_app(app_id: str, title: str) -> str:
    """Heuristic mapping from app_id or window title to icon name."""
    cand = (app_id or title or "").lower()
    if "term" in cand or "bash" in cand or "foot" in cand or "kitty" in cand or "alacritty" in cand or "konsole" in cand or "console" in cand:
        return "terminal"
    if "web" in cand or "browser" in cand or "firefox" in cand or "chrome" in cand or "chromium" in cand:
        return "network"
    if "file" in cand or "nautilus" in cand or "thunar" in cand or "dolphin" in cand:
        return "folder"
    if "edit" in cand or "text" in cand or "code" in cand or "gedit" in cand or "note" in cand or "feather" in cand:
        return "notepad"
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
        focused: bool = False,
        maximized: bool = False,
        fullscreen: bool = False,
        exclusive_fullscreen: bool = False,
        x: int = 0,
        y: int = 0,
        width: int = 0,
        height: int = 0,
    ):
        self.win_id = str(win_id)
        self.title = title or app_id or "Window"
        self.app_id = app_id or title
        self.icon_name = icon_name or _get_icon_for_app(app_id, title)
        self.workspace = workspace
        self.backend = backend
        self.minimized = bool(minimized)
        # The compositor owns focus and geometry: Wayland clients never learn
        # either, so the shell has to read them from here.
        self.focused = bool(focused)
        self.maximized = bool(maximized)
        # Fullscreen is a separate state from maximized: a fullscreen window
        # covers the panels, a maximized one only the work area. The shell
        # hides its chrome for the former, so the flag comes from arvit.
        self.fullscreen = bool(fullscreen)
        # Exclusive fullscreen (games): the client owns the whole output with
        # no compositor chrome and no work-area restriction. The shell hides
        # its chrome for this state as well.
        self.exclusive_fullscreen = bool(exclusive_fullscreen)
        self.x = int(x or 0)
        self.y = int(y or 0)
        self.width = int(width or 0)
        self.height = int(height or 0)
        self._cached_preview_pixmap = None
        self._thumb_failed = False
        self._thumb_attempts = 0
        # Lets window_switcher.py treat local top-level windows through the
        # same code path as in-process VitreWindowContainer instances.
        self.instance_id = str(win_id)
        try:
            self.order_id = external_windows_service.get_window_order(self.win_id)
        except Exception:
            self.order_id = 999999

    def isFocused(self) -> bool:
        return self.focused

    def isActiveWindow(self) -> bool:
        return self.focused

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
                from src.vitre_shell.components.dock import load_window_thumbnail
                pixmap = load_window_thumbnail(self.win_id, 168, 104)
                if pixmap is not None:
                    try:
                        from PySide6.QtGui import QImage, QPixmap
                        if isinstance(pixmap, QImage):
                            pixmap = QPixmap.fromImage(pixmap)
                    except Exception:
                        pass
                    self._cached_preview_pixmap = pixmap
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
        self.minimized = False
        self.focused = True
        external_windows_service.focus_window(self.win_id, backend=self.backend)

    def _focus_content(self):
        self.activate()

    def close(self):
        external_windows_service.close_window(self.win_id, backend=self.backend)

    def minimize(self) -> bool:
        """Minimizes the window (Wayland has no protocol; compositor-side)."""
        self.minimized = True
        self.focused = False
        return external_windows_service.minimize_window(self.win_id, backend=self.backend)

    def restore(self) -> bool:
        self.minimized = False
        self.focused = True
        return external_windows_service.restore_window(self.win_id, backend=self.backend)

    def toggle_minimize(self) -> bool:
        return external_windows_service.toggle_minimize(self.win_id, backend=self.backend)

    def isMaximized(self) -> bool:
        return bool(self.maximized)

    def maximize(self) -> bool:
        """Maximizes the window to the current workspace bounds."""
        self.maximized = True
        return external_windows_service.maximize_window(self.win_id, backend=self.backend)

    def restore_size(self) -> bool:
        """Restores window from maximized to normal windowed geometry."""
        self.maximized = False
        return external_windows_service.restore_size_window(self.win_id, backend=self.backend)

    def toggle_maximize(self) -> bool:
        """Toggles between maximized and restored window geometry."""
        self.maximized = not self.maximized
        return external_windows_service.toggle_maximize(self.win_id, backend=self.backend)

    def isFullScreen(self) -> bool:
        return bool(self.fullscreen)

    def set_fullscreen(self, fullscreen: bool = True) -> bool:
        """Asks the compositor to enter/leave fullscreen."""
        ok = external_windows_service.set_fullscreen(
            self.win_id, bool(fullscreen), backend=self.backend)
        if ok:
            self.fullscreen = bool(fullscreen)
        return ok

    def toggle_fullscreen(self) -> bool:
        """Toggles fullscreen; arvit keeps the authoritative restore point."""
        ok = external_windows_service.toggle_fullscreen(
            self.win_id, backend=self.backend)
        if ok:
            self.fullscreen = not self.fullscreen
        return ok

    def isExclusiveFullScreen(self) -> bool:
        return bool(self.exclusive_fullscreen)

    def set_exclusive_fullscreen(self, exclusive: bool = True) -> bool:
        """Asks the compositor to enter/leave exclusive fullscreen (games)."""
        ok = external_windows_service.set_exclusive_fullscreen(
            self.win_id, bool(exclusive), backend=self.backend)
        if ok:
            self.exclusive_fullscreen = bool(exclusive)
        return ok

    def toggle_exclusive_fullscreen(self) -> bool:
        """Toggles exclusive fullscreen; arvit keeps the restore point."""
        ok = external_windows_service.toggle_exclusive_fullscreen(
            self.win_id, backend=self.backend)
        if ok:
            self.exclusive_fullscreen = not self.exclusive_fullscreen
        return ok

    def close_window(self):
        self.close()

    def __repr__(self):
        return f"<ExternalWindowItem id={self.win_id} title={self.title!r} app={self.app_id!r}>"


class ExternalWindowsService:
    """Service to discover and control external application windows."""

    # A single socket round-trip is cheap but not free, and one shell tick
    # asks for the window list from the dock, the Alt+Tab switcher and the
    # preview popup at once. Results are shared for this long.
    SNAPSHOT_TTL = 0.2

    def __init__(self):
        self._arvit_sock_path: Optional[Path] = None
        self._snapshot: Optional[List[ExternalWindowItem]] = None
        self._snapshot_time: float = 0.0
        self._overlay_mode: Optional[int] = None
        self._window_birth_order: dict = {}
        self._next_birth_order: int = 1

    def get_window_order(self, win_id: str) -> int:
        """Returns a stable monotonic sequence number for a window by id."""
        if not win_id:
            return 999999
        sid = str(win_id)
        if sid not in self._window_birth_order:
            self._window_birth_order[sid] = self._next_birth_order
            self._next_birth_order += 1
        return self._window_birth_order[sid]

    def _get_arvit_sock(self) -> Optional[Path]:
        runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
        p = Path(runtime) / "arvit.sock"
        if p.exists():
            return p
        fallback = Path("/tmp/arvit.sock")
        if fallback.exists():
            return fallback
        return None

    def snapshot(self, max_age: Optional[float] = None) -> List[ExternalWindowItem]:
        """Window list shared between the consumers of one shell tick.

        Callers that only need to know what is open (dock indicators,
        window previews) take the cached answer; pass ``max_age=0`` to force
        a fresh query when the result decides something user-visible, such as
        which window has focus.
        """
        ttl = self.SNAPSHOT_TTL if max_age is None else float(max_age)
        now = time.monotonic()
        if self._snapshot is not None and (now - self._snapshot_time) < ttl:
            return self._snapshot
        self._snapshot = self.get_windows()
        self._snapshot_time = now
        return self._snapshot

    def invalidate_snapshot(self):
        """Drops the shared window list (after a state change of our own)."""
        self._snapshot = None
        self._snapshot_time = 0.0

    def focused_window(self, max_age: float = 0.0):
        """The window the compositor considers focused, or None."""
        for w in self.snapshot(max_age=max_age):
            if getattr(w, "focused", False):
                return w
        return None

    def focused_fullscreen_window(self, max_age: Optional[float] = None):
        """The focused window when it is fullscreen, otherwise None.

        Uses the shared snapshot by default: the shell polls this alongside
        the dock indicators, and a second socket round-trip per tick is not
        worth it for a value that changes once per user action.
        """
        for w in self.snapshot(max_age=max_age):
            if getattr(w, "focused", False):
                fs = (getattr(w, "fullscreen", False)
                      or getattr(w, "exclusive_fullscreen", False))
                return w if fs and not w.minimized else None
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
                return [w for w in items if not is_shell_window(w)]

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
                        focused=bool(entry.get("focused", False)),
                        maximized=bool(entry.get("maximized", False)),
                        fullscreen=bool(entry.get("fullscreen", False)),
                        exclusive_fullscreen=bool(
                            entry.get("exclusive_fullscreen", False)),
                        x=int(entry.get("x", 0) or 0),
                        y=int(entry.get("y", 0) or 0),
                        width=int(entry.get("width", 0) or 0),
                        height=int(entry.get("height", 0) or 0),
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

    def focus_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Activates and gives focus to the target external window."""
        if backend == "arvit":
            ok = self._send_arvit(f"FOCUS:{win_id}\n") == "OK"
            self.invalidate_snapshot()
            if ok:
                return True

        # Fallback to X11 wmctrl
        if shutil.which("wmctrl"):
            try:
                subprocess.run(["wmctrl", "-i", "-a", win_id], timeout=0.3)
                return True
            except Exception:
                pass
        return False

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

    # --- Shell overlay ------------------------------------------------
    #
    # The shell's UI (panels, dock, flyouts, Alt+Tab) lives inside its own
    # desktop surface, which arvit keeps at the bottom of the view stack.
    # OVERLAY lifts that surface above the application windows: OVERLAY_MENU
    # hides the applications, OVERLAY_PEEK keeps them and only draws the
    # shell's own surfaces over them.

    OVERLAY_OFF = OVERLAY_OFF
    OVERLAY_MENU = OVERLAY_MENU
    OVERLAY_PEEK = OVERLAY_PEEK

    def set_shell_overlay(self, mode: int) -> bool:
        """Enters the given shell overlay mode, or 0 to leave it."""
        try:
            mode = int(mode)
        except (TypeError, ValueError):
            return False
        mode = max(self.OVERLAY_OFF, min(self.OVERLAY_PEEK, mode))
        ok = self._send_arvit(f"OVERLAY:{mode}\n") == "OK"
        if ok:
            self._overlay_mode = mode
        # Either way the visible window set or the stacking order changed.
        self.invalidate_snapshot()
        return ok

    def shell_overlay_mode(self) -> int:
        """The mode the compositor currently has the shell in."""
        if self._overlay_mode is not None:
            return self._overlay_mode
        raw = self._send_arvit("OVERLAY:?\n")
        if raw is None:
            return self.OVERLAY_OFF
        try:
            self._overlay_mode = int(raw.strip())
        except (TypeError, ValueError):
            self._overlay_mode = self.OVERLAY_OFF
        return self._overlay_mode

    def set_blur(self, enable: bool = True, radius: float = 5.0, passes: int = 3) -> bool:
        """Dynamically adjusts Arvit GPU blur parameters via arvit.sock."""
        cmd = f"BLUR:{1 if enable else 0}:{radius:.1f}:{passes}\n"
        return self._send_arvit(cmd) == "OK"

    def get_blur(self) -> Optional[dict]:
        """Queries Arvit GPU blur settings."""
        raw = self._send_arvit("BLUR:?\n")
        if not raw:
            return None
        try:
            parts = raw.strip().split(":")
            return {
                "enabled": parts[0] == "1",
                "radius": float(parts[1]),
                "passes": int(parts[2]),
            }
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
        ok = self._send_arvit(f"WORKSPACE:{int(index)}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def move_window_to_workspace(self, win_id: str, index: int) -> bool:
        """Moves a window to another workspace (tagging it there)."""
        if not win_id or index < 0:
            return False
        ok = self._send_arvit(f"TAG:{win_id}:{int(index)}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    # --- minimize ------------------------------------------------
    #
    # Wayland has no minimize protocol: the client stays mapped and the
    # compositor hides it in the scene graph. Arvit's control socket exposes
    # this directly.

    def minimize_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Minimizes a window. No X11 equivalent, so no-op there."""
        if backend != "arvit":
            return False
        ok = self._send_arvit(f"MINIMIZE:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def restore_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Restores a minimized window, pulling it onto the active workspace."""
        if backend != "arvit":
            return False
        ok = self._send_arvit(f"RESTORE:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def toggle_minimize(self, win_id: str, backend: str = "arvit") -> bool:
        """Toggles a window's minimized state."""
        if backend != "arvit":
            return False
        ok = self._send_arvit(f"TOGGLE_MIN:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    # --- maximize / restore size ----------------------------------
    def maximize_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Maximizes a window via compositor socket."""
        if backend != "arvit":
            return False
        ok = self._send_arvit(f"MAXIMIZE:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def restore_size_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Restores a window from maximized size via compositor socket."""
        if backend != "arvit":
            return False
        ok = self._send_arvit(f"RESTORE_SIZE:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def toggle_maximize(self, win_id: str, backend: str = "arvit") -> bool:
        """Toggles a window's maximized state via compositor socket."""
        if backend != "arvit":
            return False
        ok = self._send_arvit(f"TOGGLE_MAX:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    # --- exclusive fullscreen -------------------------------------
    #
    # Exclusive (system) fullscreen is for games: the client owns the whole
    # output with no compositor chrome and no work-area restriction. arvit
    # applies the same sizing and restore rule as fullscreen.

    def set_exclusive_fullscreen(self, win_id: str, exclusive: bool = True,
                                 backend: str = "arvit") -> bool:
        """Enters (or leaves) exclusive fullscreen via the compositor socket."""
        if backend != "arvit" or not win_id:
            return False
        command = "EXCLUSIVE_FULLSCREEN" if exclusive else "UNEXCLUSIVE_FULLSCREEN"
        ok = self._send_arvit(f"{command}:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def toggle_exclusive_fullscreen(self, win_id: str,
                                    backend: str = "arvit") -> bool:
        """Toggles exclusive fullscreen via the compositor socket."""
        if backend != "arvit" or not win_id:
            return False
        ok = self._send_arvit(f"TOGGLE_EXCLUSIVE_FS:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    # --- fullscreen -----------------------------------------------
    #
    # Fullscreen is normally requested by the application (F11, a video
    # player, a slideshow). The shell can request it too; arvit applies the
    # same sizing and restore rule to both, so the window always lands back
    # on its previous geometry.

    def set_fullscreen(self, win_id: str, fullscreen: bool = True,
                       backend: str = "arvit") -> bool:
        """Enters (or leaves) fullscreen via the compositor socket."""
        if backend != "arvit" or not win_id:
            return False
        command = "FULLSCREEN" if fullscreen else "UNFULLSCREEN"
        ok = self._send_arvit(f"{command}:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def toggle_fullscreen(self, win_id: str, backend: str = "arvit") -> bool:
        """Toggles fullscreen via the compositor socket."""
        if backend != "arvit" or not win_id:
            return False
        ok = self._send_arvit(f"TOGGLE_FS:{win_id}\n") == "OK"
        self.invalidate_snapshot()
        return ok

    def close_window(self, win_id: str, backend: str = "arvit") -> bool:
        """Sends close request to the target external window."""
        if backend == "arvit":
            ok = self._send_arvit(f"CLOSE:{win_id}\n") == "OK"
            self.invalidate_snapshot()
            return ok

        # Fallback to X11 wmctrl
        if shutil.which("wmctrl"):
            try:
                subprocess.run(["wmctrl", "-i", "-c", win_id], timeout=0.3)
                return True
            except Exception:
                pass
        return False


external_windows_service = ExternalWindowsService()
