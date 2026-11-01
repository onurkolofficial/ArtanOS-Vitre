"""
Window moving for frameless Wayland application windows.

Qt cannot move its own window on Wayland: `QWidget.move()` is a silent no-op
and xdg-shell offers no "move me" request. The compositor owns position, so
a title-bar drag has to be handed to it.

The shell gives each launched app a token in `VITRE_WINDOW_TOKEN` and binds
that token to the window the app opened. The app then:

  * calls `begin_move()` when the title bar is pressed — the compositor takes
    over the drag with its own pointer grab, so the window follows the
    pointer natively while the client keeps rendering its full window;
  * calls `position()` afterwards to learn where it ended up, which keeps
    the frosted-glass backdrop sampling the right part of the wallpaper.
"""

import os
import socket
from typing import Optional, Tuple

from PySide6.QtCore import Qt, QObject, QEvent, QPoint

TOKEN_ENV_VAR = "VITRE_WINDOW_TOKEN"

# While dragging, the backdrop must follow the window. The compositor keeps
# the pointer grab to itself during an interactive move and deliberately does
# NOT forward motion to the client (correct WM behaviour), so the app cannot
# learn its new position from Qt events — it has to ask.
#
# The backdrop is expensive to repaint (~8 ms with software rendering), so
# this trades latency for headroom: the frosted glass is heavily blurred, and
# a 30 Hz backdrop during a drag is not perceptible, while 120 Hz would cost
# a large slice of a core on a VM.
DRAG_POLL_INTERVAL_MS = 33

_sock_path: Optional[str] = None
_last_position: Optional[Tuple[int, int]] = None


def _runtime_dir() -> str:
    return os.environ.get("XDG_RUNTIME_DIR", "/tmp")


def socket_path() -> str:
    """Path to the compositor control socket, or "" when unavailable."""
    return os.path.join(_runtime_dir(), "arvit.sock")


def _send(command: str, timeout: float = 0.25) -> Optional[str]:
    path = socket_path()
    if not os.path.exists(path):
        return None
    s = None
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(path)
        s.sendall(command.encode("utf-8"))
        buf = b""
        while b"\n" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
        return buf.decode("utf-8", errors="ignore").strip()
    except Exception:
        return None
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass


def token() -> str:
    return os.environ.get(TOKEN_ENV_VAR, "")


def available() -> bool:
    """True when this process can hand drags to the compositor."""
    return bool(token()) and os.path.exists(socket_path())


def begin_move() -> bool:
    """Asks the compositor to start dragging this window.

    Returns False when the token is missing (app started outside the shell),
    the compositor is unreachable, or the pointer is not over the window —
    in which case the caller should simply not try to move.
    """
    tok = token()
    if not tok:
        return False
    return _send(f"BEGINMOVE:{tok}\n") == "OK"


def begin_resize(edges: int) -> bool:
    """Asks the compositor to start an interactive resize on this window.
    edges: bitmask (1=top, 2=bottom, 4=left, 8=right).
    """
    tok = token()
    if not tok or not edges:
        return False
    return _send(f"BEGINRESIZE:{tok}:{int(edges)}\n") == "OK"


def set_position(x: int, y: int) -> bool:
    """Explicitly moves/positions this window on the compositor at (x, y)."""
    global _last_position
    tok = token()
    if not tok:
        return False
    ok = _send(f"SETPOS:{tok}:{int(x)}:{int(y)}\n") == "OK"
    if ok:
        _last_position = (int(x), int(y))
    return ok


def position() -> Optional[Tuple[int, int]]:
    """Current compositor-side position of this window."""
    global _last_position
    tok = token()
    if not tok:
        return None
    raw = _send(f"POS:{tok}\n")
    if not raw:
        return None
    try:
        x, y = raw.split(",")
        _last_position = (int(x), int(y))
        return _last_position
    except Exception:
        return None


def position_offset() -> Tuple[int, int]:
    """Position to add to a window's global origin.

    Qt believes its frameless window sits at the position it was first shown
    at, because clients never learn where the compositor actually puts them.
    The frosted backdrop samples the wallpaper by global coordinates, so
    after a drag it would sample the wrong region without this offset.
    """
    global _last_position
    if _last_position is None:
        _last_position = position()
    return _last_position or (0, 0)


def set_compositor_blur(enabled: bool = True, token_or_id: Optional[str] = None) -> bool:
    """Asks the compositor to enable or disable GPU hardware background blur for this window."""
    tok = token_or_id or token()
    if not tok:
        return False
    val = "1" if enabled else "0"
    return _send(f"BLUR:{tok}:{val}\n") == "OK"


def set_global_blur(enabled: bool = True) -> bool:
    """Asks the compositor to enable or disable GPU blur for all application windows."""
    val = "1" if enabled else "0"
    return _send(f"BLUR_ALL:{val}\n") == "OK"


def is_compositor_blur_supported() -> bool:
    """Checks whether the compositor socket is reachable."""
    path = socket_path()
    if not os.path.exists(path):
        return False
    return _send("PING\n") == "PONG"


# --- title bar integration -------------------------------------

class _DragController:
    """Owns the drag state shared by both title-bar hooks.

    Both entry points (Qt's event dispatch and the terminal's direct
    ``titlebar.mousePressEvent()`` call) funnel into here so a drag started
    either way is tracked identically.
    """

    def __init__(self, widget):
        self.widget = widget
        self.dragging = False
        self._timer = None
        self._last_seen = None

    # -- lifecycle ------------------------------------------------

    def start(self):
        self.dragging = True
        self._last_seen = position()
        self._start_timer()

    def stop(self):
        if not self.dragging:
            return
        self.dragging = False
        self._stop_timer()
        refresh_position()
        _adopt_position(self.widget, _last_position)

    # -- tracking -------------------------------------------------

    def _start_timer(self):
        from PySide6.QtCore import QTimer
        try:
            if self._timer is None:
                self._timer = QTimer(self.widget)
                self._timer.timeout.connect(self._poll)
            self._timer.start(DRAG_POLL_INTERVAL_MS)
        except Exception:
            self._timer = None

    def _stop_timer(self):
        try:
            if self._timer is not None:
                self._timer.stop()
        except Exception:
            pass

    def _poll(self):
        """Re-reads the position; repaints only when it actually moved."""
        global _last_position
        new_pos = position()
        if new_pos is None:
            return
        if new_pos == self._last_seen:
            return
        self._last_seen = new_pos
        _last_position = new_pos
        _adopt_position(self.widget, new_pos)

    # -- event hooks ----------------------------------------------

    def handle_press(self, event) -> bool:
        """Returns True when the event was consumed by the compositor."""
        if event.button() != Qt.LeftButton:
            return False
        if not begin_move():
            return False
        self.start()
        return True

    def handle_release(self, event) -> bool:
        if not self.dragging:
            return False
        self.stop()
        return True


def _find_window(widget):
    if widget is None:
        return None
    try:
        from PySide6.QtWidgets import QWidget
        w = QWidget.window(widget)
        if w is not None:
            return w
    except Exception:
        pass
    attr = getattr(widget, "window", None)
    if callable(attr):
        try:
            return attr()
        except Exception:
            return None
    return attr


def install_titlebar_drag(widget):
    """Makes `widget` drag its window by asking the compositor.

    Two hooks are needed, because the two apps reach the title bar
    differently:

      * an event filter, which sees presses Qt dispatches to the widget
        itself (e.g. the empty area beside the buttons);
      * an instance-level wrapper around mousePressEvent/mouseReleaseEvent,
        because the terminal's tab strip forwards presses by calling
        `titlebar.mousePressEvent()` directly. That path bypasses Qt's event
        dispatch entirely, so an event filter would never see it.

    ``widget`` may be None (an app whose header is built lazily); the call is
    then a no-op.

    Safe to call when the app was started outside the shell (no token): the
    hooks then never activate and the app behaves exactly as before.
    """
    if widget is None:
        return None
    controller = _DragController(widget)

    def _trigger_context_menu(gp: QPoint):
        import time
        now = time.monotonic()
        if now - getattr(_trigger_context_menu, "_last_call", 0.0) < 0.35:
            return
        _trigger_context_menu._last_call = now
        win = _find_window(widget)
        if win and hasattr(win, "show_window_context_menu"):
            win.show_window_context_menu(gp)

    widget.handle_titlebar_context_menu = _trigger_context_menu

    class _Filter(QObject):
        def eventFilter(self, obj, event):
            etype = event.type()
            if etype == QEvent.Type.MouseButtonPress:
                if obj == widget:
                    if event.button() == Qt.MouseButton.RightButton:
                        # Consume right press so window dragging does not start,
                        # but defer context menu display to QEvent.Type.ContextMenu
                        # to avoid duplicate triggers and event conflicts.
                        return True
                    if controller.handle_press(event):
                        return True
            elif etype == QEvent.Type.MouseButtonDblClick:
                if obj == widget and event.button() == Qt.MouseButton.LeftButton:
                    win = _find_window(widget)
                    if win and hasattr(win, "_toggle_maximize"):
                        win._toggle_maximize()
                        return True
                    elif win and hasattr(win, "toggle_maximize"):
                        win.toggle_maximize()
                        return True
            elif etype == QEvent.Type.ContextMenu:
                if obj == widget:
                    gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
                    _trigger_context_menu(gp)
                    return True
            elif etype == QEvent.Type.MouseButtonRelease:
                if controller.dragging:
                    controller.stop()
                    if obj == widget:
                        return True
            elif etype in (QEvent.Type.WindowDeactivate, QEvent.Type.FocusOut, QEvent.Type.Leave):
                if controller.dragging:
                    controller.stop()
            elif etype == QEvent.Type.MouseMove and controller.dragging:
                if obj == widget:
                    return True
            return False

    filt = _Filter(widget)
    widget.installEventFilter(filt)
    win = _find_window(widget)
    if win is not None and win is not widget:
        try:
            win.installEventFilter(filt)
        except Exception:
            pass

    original_press = widget.mousePressEvent
    original_release = widget.mouseReleaseEvent
    original_dbl = getattr(widget, "mouseDoubleClickEvent", None)

    def press(event, _original=original_press):
        if event.button() == Qt.MouseButton.RightButton:
            try:
                event.accept()
            except Exception:
                pass
            return
        if controller.handle_press(event):
            try:
                event.accept()
            except Exception:
                pass
            return
        _original(event)

    def release(event, _original=original_release):
        if controller.handle_release(event):
            try:
                event.accept()
            except Exception:
                pass
            return
        _original(event)

    def dbl(event, _original=original_dbl):
        if event.button() == Qt.MouseButton.LeftButton:
            w = _find_window(widget)
            if w and hasattr(w, "_toggle_maximize"):
                w._toggle_maximize()
                try:
                    event.accept()
                except Exception:
                    pass
                return
            elif w and hasattr(w, "toggle_maximize"):
                w.toggle_maximize()
                try:
                    event.accept()
                except Exception:
                    pass
                return
        if _original:
            _original(event)

    try:
        widget.mousePressEvent = press
        widget.mouseReleaseEvent = release
        widget.mouseDoubleClickEvent = dbl
    except Exception:
        # Some Qt bindings refuse method shadowing; the event filter still
        # covers direct presses.
        pass

    try:
        widget._vitre_drag_filter = filt
        widget._vitre_drag_state = controller
    except Exception:
        pass
    return controller


def refresh_position() -> Optional[Tuple[int, int]]:
    """Re-reads the compositor position and caches it as the blur offset."""
    global _last_position
    _last_position = position()
    return _last_position


def _adopt_position(widget, pos) -> None:
    """Hands a new window position to the window's frosted backdrop.

    The frosted mixin samples the wallpaper by screen coordinates, so when
    the window moves, every pixel of it has to be repainted: a partial
    repaint would leave freshly drawn areas at the new position next to
    stale ones drawn at the old one, which reads as the blur smearing.
    """
    win = _find_window(widget)
    if win is None:
        return
    hook = getattr(win, "_frosted_set_backdrop_pos", None)
    if callable(hook):
        hook(pos)
        return
    try:
        win.update()
    except Exception:
        pass