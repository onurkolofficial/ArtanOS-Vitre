"""
Vitre Shell - Cursor Service & App Launch Spinner
Provides themed vector cursor rendering, configuration persistence,
and 60 FPS animated busy / app launching spinner feedback.

Non-Qt applications (XWayland, GTK, etc.) receive themed cursors from
the Arvit compositor via XCURSOR_THEME / XCURSOR_SIZE env vars.
Qt applications receive themed cursors via this service's vector renderer.
"""

import math
import os
import socket
import threading
from typing import Dict, List, Optional, Union
from PySide6.QtCore import QObject, QTimer, Qt, QPoint, QPointF, QRectF, Signal, QEvent
from PySide6.QtGui import (
    QCursor, QPixmap, QPainter, QPainterPath, QColor, QPen, QBrush,
    QLinearGradient, QConicalGradient, QRadialGradient, QPolygonF
)
from PySide6.QtWidgets import (QApplication, QWidget, QMenu,
    QAbstractButton, QComboBox, QToolButton, QLineEdit, QTextEdit, QPlainTextEdit)

from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus


class CursorThemeType:
    VITRE_DARK = "vitre_dark"
    VITRE_LIGHT = "vitre_light_aero"
    VITRE_WHITE_GLASS = "vitre_white_glass"
    VITRE_BLACK_GLASS = "vitre_black_glass"

    ALL = [VITRE_DARK, VITRE_LIGHT, VITRE_WHITE_GLASS, VITRE_BLACK_GLASS]


_NAME_TO_SHAPE: Dict[str, Qt.CursorShape] = {
    "arrow": Qt.CursorShape.ArrowCursor,
    "uparrow": Qt.CursorShape.UpArrowCursor,
    "up_arrow": Qt.CursorShape.UpArrowCursor,
    "pointer": Qt.CursorShape.PointingHandCursor,
    "hand": Qt.CursorShape.PointingHandCursor,
    "ibeam": Qt.CursorShape.IBeamCursor,
    "text": Qt.CursorShape.IBeamCursor,
    "size_hor": Qt.CursorShape.SizeHorCursor,
    "size_ver": Qt.CursorShape.SizeVerCursor,
    "size_fdiag": Qt.CursorShape.SizeFDiagCursor,
    "size_bdiag": Qt.CursorShape.SizeBDiagCursor,
    "size_all": Qt.CursorShape.SizeAllCursor,
    "move": Qt.CursorShape.SizeAllCursor,
    "busy": Qt.CursorShape.BusyCursor,
    "app_starting": Qt.CursorShape.BusyCursor,
    "wait": Qt.CursorShape.WaitCursor,
    "forbidden": Qt.CursorShape.ForbiddenCursor,
    "not_allowed": Qt.CursorShape.ForbiddenCursor,
    "cross": Qt.CursorShape.CrossCursor,
    "crosshair": Qt.CursorShape.CrossCursor,
    "openhand": Qt.CursorShape.OpenHandCursor,
    "grab": Qt.CursorShape.OpenHandCursor,
    "closedhand": Qt.CursorShape.ClosedHandCursor,
    "grabbing": Qt.CursorShape.ClosedHandCursor,
    "blank": Qt.CursorShape.BlankCursor,
    "split_h": Qt.CursorShape.SplitHCursor,
    "split_v": Qt.CursorShape.SplitVCursor,
    "whatsthis": Qt.CursorShape.WhatsThisCursor,
    "whats_this": Qt.CursorShape.WhatsThisCursor,
    "drag_copy": Qt.CursorShape.DragCopyCursor,
    "drag_move": Qt.CursorShape.DragMoveCursor,
    "drag_link": Qt.CursorShape.DragLinkCursor,
    "drag_scroll": Qt.CursorShape.ClosedHandCursor,
    "drag": Qt.CursorShape.DragMoveCursor,
}


class CursorService(QObject):
    """
    Singleton service managing themed vector cursors,
    configuration persistence, and 60 FPS animated app-launch spinner.
    """
    cursor_changed = Signal(str)
    launch_animation_started = Signal(str)
    launch_animation_stopped = Signal()
    _req_start_anim = Signal(int, str)
    _req_stop_anim = Signal()

    NUM_FRAMES = 36

    def __init__(self):
        super().__init__()
        self._load_config()

        self._is_animating: bool = False
        self._current_frame_idx: int = 0
        self._frames_cache: List[QCursor] = []
        self._cursors_cache: Dict[str, QCursor] = {}
        self._app_name: str = ""
        self._listener_thread: Optional[threading.Thread] = None
        self._listener_socket: Optional[socket.socket] = None

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._on_anim_tick)

        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.timeout.connect(self.stop_app_launch_animation)

        self._req_start_anim.connect(self._do_start_animation)
        self._req_stop_anim.connect(self._do_stop_animation)

        if QApplication.instance() is not None:
            self._generate_cursors()

        bus.subscribe("theme_changed", self._on_theme_changed)
        bus.subscribe("window_opened", lambda *args: self.stop_app_launch_animation())
        bus.subscribe("app_launched", lambda *args: self.stop_app_launch_animation())
        bus.subscribe("toplevel_window_mapped", lambda *args: self.stop_app_launch_animation())
        bus.subscribe("app_launch_failed", lambda *args: self.stop_app_launch_animation())
        bus.subscribe("app_launch_timeout", lambda *args: self.stop_app_launch_animation())

        self._start_socket_listener()

    def _load_config(self):
        self._size: int = int(config.get("cursor.size", default=24))
        loaded_theme = str(config.get("cursor.theme", default=CursorThemeType.VITRE_WHITE_GLASS))
        if loaded_theme not in CursorThemeType.ALL:
            loaded_theme = CursorThemeType.VITRE_WHITE_GLASS
            config.set("cursor.theme", loaded_theme)
            config.save()
        self._theme: str = loaded_theme
        self._app_launch_feedback: bool = bool(config.get("cursor.app_launch_feedback", default=True))

    @property
    def size(self) -> int:
        return self._size

    @property
    def theme(self) -> str:
        return self._theme

    @property
    def app_launch_feedback(self) -> bool:
        return self._app_launch_feedback

    @property
    def is_animating(self) -> bool:
        return self._is_animating

    def set_size(self, size_px: int):
        size_px = max(20, min(64, int(size_px)))
        if self._size != size_px:
            self._size = size_px
            config.set("cursor.size", size_px)
            config.save()
            self._generate_cursors()
            self.refresh_all_cursors()
            self.cursor_changed.emit(self._theme)
            bus.emit("cursor_settings_changed", "size", size_px)
            self._notify_arvit()

    def set_theme(self, theme_name: str):
        if self._theme != theme_name:
            self._theme = theme_name
            config.set("cursor.theme", theme_name)
            config.save()
            self._generate_cursors()
            self.refresh_all_cursors()
            self.cursor_changed.emit(self._theme)
            bus.emit("cursor_settings_changed", "theme", theme_name)
            self._notify_arvit()

    def set_app_launch_feedback(self, enabled: bool):
        self._app_launch_feedback = bool(enabled)
        config.set("cursor.app_launch_feedback", self._app_launch_feedback)
        config.save()
        bus.emit("cursor_settings_changed", "app_launch_feedback", self._app_launch_feedback)

    # ------------------------------------------------------------------ #
    # Cursor generation & caching                                          #
    # ------------------------------------------------------------------ #
    def _generate_cursors(self):
        if QApplication.instance() is None:
            return
        self._cursors_cache.clear()
        self._frames_cache.clear()

        self._cursors_cache["arrow"] = self._render_arrow_cursor()
        self._cursors_cache["pointer"] = self._render_pointer_cursor()
        self._cursors_cache["hand"] = self._cursors_cache["pointer"]
        self._cursors_cache["ibeam"] = self._render_ibeam_cursor()
        self._cursors_cache["size_hor"] = self._render_size_hor_cursor()
        self._cursors_cache["size_ver"] = self._render_size_ver_cursor()
        self._cursors_cache["size_fdiag"] = self._render_size_fdiag_cursor()
        self._cursors_cache["size_bdiag"] = self._render_size_bdiag_cursor()
        self._cursors_cache["size_all"] = self._render_size_all_cursor()
        self._cursors_cache["forbidden"] = self._render_forbidden_cursor()
        self._cursors_cache["cross"] = self._render_cross_cursor()
        self._cursors_cache["openhand"] = self._render_openhand_cursor()
        self._cursors_cache["closedhand"] = self._render_closedhand_cursor()
        self._cursors_cache["uparrow"] = self._render_uparrow_cursor()
        self._cursors_cache["split_h"] = self._render_split_h_cursor()
        self._cursors_cache["split_v"] = self._render_split_v_cursor()

        for i in range(self.NUM_FRAMES):
            angle = (360.0 / self.NUM_FRAMES) * i
            self._frames_cache.append(self._render_launch_frame(angle))

        if self._frames_cache:
            self._cursors_cache["busy"] = self._frames_cache[0]
            self._cursors_cache["app_starting"] = self._frames_cache[0]

    def _notify_arvit(self):
        """Send cursor theme/size change to Arvit compositor + other Vitre processes and external clients."""
        # Resolve xcursor theme folder name (e.g. vitre_white_glass_24)
        xcursor_theme = self._theme
        if not ("_24" in xcursor_theme or "_48" in xcursor_theme):
            target_size = 48 if self._size >= 36 else 24
            xcursor_theme = f"{self._theme}_{target_size}"

        os.environ["XCURSOR_THEME"] = xcursor_theme
        os.environ["XCURSOR_SIZE"] = str(self._size)

        # 1. Update ~/.icons/default/index.theme for legacy & external clients (FeatherNotes, Foot, etc.)
        try:
            home = os.path.expanduser("~")
            dot_icons_default = os.path.join(home, ".icons", "default")
            os.makedirs(dot_icons_default, exist_ok=True)
            with open(os.path.join(dot_icons_default, "index.theme"), "w", encoding="utf-8") as f:
                f.write(f"[Icon Theme]\nName=Default\nComment=Default Cursor Theme\nInherits={xcursor_theme}\n")
        except Exception:
            pass

        # 2. Update GTK settings.ini
        try:
            cfg_home = os.environ.get("XDG_CONFIG_HOME", os.path.join(os.path.expanduser("~"), ".config"))
            gtk3_dir = os.path.join(cfg_home, "gtk-3.0")
            os.makedirs(gtk3_dir, exist_ok=True)
            settings_file = os.path.join(gtk3_dir, "settings.ini")
            lines = []
            if os.path.exists(settings_file):
                with open(settings_file, "r", encoding="utf-8") as f:
                    lines = f.readlines()
            theme_set = False
            size_set = False
            new_lines = []
            for line in lines:
                if line.startswith("gtk-cursor-theme-name="):
                    new_lines.append(f"gtk-cursor-theme-name={xcursor_theme}\n")
                    theme_set = True
                elif line.startswith("gtk-cursor-theme-size="):
                    new_lines.append(f"gtk-cursor-theme-size={self._size}\n")
                    size_set = True
                else:
                    new_lines.append(line)
            if not lines:
                new_lines = [
                    "[Settings]\n",
                    f"gtk-cursor-theme-name={xcursor_theme}\n",
                    f"gtk-cursor-theme-size={self._size}\n"
                ]
            else:
                if not theme_set:
                    new_lines.append(f"gtk-cursor-theme-name={xcursor_theme}\n")
                if not size_set:
                    new_lines.append(f"gtk-cursor-theme-size={self._size}\n")
            with open(settings_file, "w", encoding="utf-8") as f:
                f.writelines(new_lines)
        except Exception:
            pass

        # 3. Notify Arvit compositor socket
        try:
            runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
            sock_path = os.path.join(runtime, "arvit.sock")
            if os.path.exists(sock_path):
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(1.0)
                sock.connect(sock_path)
                msg = f"CURSOR:{xcursor_theme}:{self._size}\n"
                sock.sendall(msg.encode("utf-8"))
                sock.close()
        except Exception:
            pass

        # 4. Notify Vitre cursor listener socket
        try:
            runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
            sock_path = os.path.join(runtime, "vitre-cursor.sock")
            if os.path.exists(sock_path):
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(1.0)
                sock.connect(sock_path)
                msg = f"CURSOR:{self._theme}:{self._size}\n"
                sock.sendall(msg.encode("utf-8"))
                sock.close()
        except Exception:
            pass

    def _start_socket_listener(self):
        """Start a Unix socket listener for cross-process cursor change notifications."""
        try:
            runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
            sock_path = os.path.join(runtime, "vitre-cursor.sock")
            if os.path.exists(sock_path):
                os.unlink(sock_path)
            self._listener_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._listener_socket.bind(sock_path)
            self._listener_socket.listen(5)
            self._listener_socket.settimeout(1.0)
            self._listener_thread = threading.Thread(
                target=self._socket_listener_loop, daemon=True
            )
            self._listener_thread.start()
        except Exception:
            pass

    def _socket_listener_loop(self):
        """Background thread that listens for cursor change messages from other Vitre processes."""
        while self._listener_socket:
            try:
                conn, _ = self._listener_socket.accept()
                data = conn.recv(1024).decode("utf-8").strip()
                conn.close()
                if data.startswith("CURSOR:"):
                    parts = data.split(":")
                    if len(parts) == 3:
                        new_theme = parts[1]
                        new_size = int(parts[2])
                        QTimer.singleShot(0, lambda t=new_theme, s=new_size: self._apply_external_change(t, s))
                elif data.startswith("ANIM_START:"):
                    parts = data.split(":", 2)
                    dur = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 6000
                    name = parts[2] if len(parts) > 2 else ""
                    QTimer.singleShot(0, lambda d=dur, n=name: self.start_app_launch_animation(d, n, broadcast=False))
                elif data.startswith("ANIM_STOP"):
                    QTimer.singleShot(0, lambda: self.stop_app_launch_animation(broadcast=False))
            except (socket.timeout, OSError):
                continue
            except Exception:
                break

    def _apply_external_change(self, theme: str, size: int):
        """Apply cursor change received from another Vitre process."""
        if self._theme != theme or self._size != size:
            self._theme = theme
            self._size = size
            config.set("cursor.theme", theme)
            config.set("cursor.size", size)
            config.save()
            self._generate_cursors()
            self.refresh_all_cursors()
            self.cursor_changed.emit(self._theme)

    def refresh_all_cursors(self):
        """Re-apply themed cursors to all open widgets."""
        app = QApplication.instance()
        if app is None:
            return

        arrow_cur = self.cursor("arrow")

        for widget in app.allWidgets():
            try:
                name = widget.property("_vitre_cursor_name")
                if name:
                    widget.setCursor(self.cursor(name))
                elif widget.isWindow():
                    widget.setCursor(arrow_cur)
            except Exception:
                pass

        try:
            active_win = app.activeWindow()
            if active_win:
                active_win.setCursor(arrow_cur)
            app.setOverrideCursor(arrow_cur)
            app.restoreOverrideCursor()
            app.processEvents()
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # Theme colors                                                         #
    # ------------------------------------------------------------------ #
    def _get_theme_colors(self):
        if self._theme == CursorThemeType.VITRE_LIGHT:
            return {
                "body_start": QColor("#ffffff"),
                "body_end": QColor("#f0f7ff"),
                "border": QColor("#0284c7"),
                "border_width": 1.4,
                "shadow": QColor(0, 0, 0, 110),
                "spinner_accent": QColor("#0284c7"),
                "spinner_tail": QColor("#38bdf8"),
                "spinner_track": QColor(2, 132, 199, 45),
                "accent": QColor("#0284c7"),
            }
        elif self._theme == CursorThemeType.VITRE_WHITE_GLASS:
            return {
                "body_start": QColor(255, 255, 255, 215),
                "body_end": QColor(226, 232, 240, 145),
                "border": QColor(51, 65, 85, 175),
                "border_width": 1.2,
                "shadow": QColor(0, 0, 0, 100),
                "spinner_accent": QColor("#ffffff"),
                "spinner_tail": QColor(148, 163, 184, 200),
                "spinner_track": QColor(255, 255, 255, 60),
                "accent": QColor("#64748b"),
            }
        elif self._theme == CursorThemeType.VITRE_BLACK_GLASS:
            return {
                "body_start": QColor(15, 23, 42, 215),
                "body_end": QColor(30, 41, 59, 150),
                "border": QColor(255, 255, 255, 160),
                "border_width": 1.2,
                "shadow": QColor(0, 0, 0, 140),
                "spinner_accent": QColor("#ffffff"),
                "spinner_tail": QColor(100, 116, 139, 180),
                "spinner_track": QColor(255, 255, 255, 45),
                "accent": QColor("#94a3b8"),
            }
        else:
            return {
                "body_start": QColor("#0f172a"),
                "body_end": QColor("#1e293b"),
                "border": QColor("#38bdf8"),
                "border_width": 1.4,
                "shadow": QColor(0, 0, 0, 140),
                "spinner_accent": QColor("#38bdf8"),
                "spinner_tail": QColor("#6366f1"),
                "spinner_track": QColor(56, 189, 248, 45),
                "accent": QColor("#38bdf8"),
            }

    # ------------------------------------------------------------------ #
    # Vector cursor rendering engine                                       #
    # ------------------------------------------------------------------ #
    def _render_arrow_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cols = self._get_theme_colors()
        scale = s / 28.0

        path = QPainterPath()
        path.moveTo(2 * scale, 2 * scale)
        path.lineTo(2 * scale, 24 * scale)
        path.lineTo(7 * scale, 19 * scale)
        path.lineTo(12 * scale, 27 * scale)
        path.lineTo(15 * scale, 25 * scale)
        path.lineTo(10.5 * scale, 17.5 * scale)
        path.lineTo(18 * scale, 17.5 * scale)
        path.closeSubpath()

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.5, 2.0)
        painter.fillPath(shadow_path, cols["shadow"])

        grad = QLinearGradient(0, 0, 18 * scale, 24 * scale)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        bw = cols.get("border_width", 1.4)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(path)
        painter.end()
        return QCursor(pix, 2, 2)

    def _render_pointer_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cols = self._get_theme_colors()
        scale = s / 28.0

        path = QPainterPath()
        path.moveTo(6 * scale, 1 * scale)
        path.lineTo(8.5 * scale, 3.5 * scale)
        path.lineTo(8.5 * scale, 10 * scale)
        path.lineTo(12 * scale, 10 * scale)
        path.lineTo(12 * scale, 13 * scale)
        path.lineTo(15 * scale, 13 * scale)
        path.lineTo(15 * scale, 16 * scale)
        path.lineTo(18 * scale, 16 * scale)
        path.lineTo(18 * scale, 22.5 * scale)
        path.lineTo(6 * scale, 22.5 * scale)
        path.lineTo(2.5 * scale, 17 * scale)
        path.lineTo(2.5 * scale, 13 * scale)
        path.lineTo(4.5 * scale, 12 * scale)
        path.lineTo(4.5 * scale, 3.5 * scale)
        path.closeSubpath()

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.5, 2.0)
        painter.fillPath(shadow_path, cols["shadow"])

        grad = QLinearGradient(0, 0, 18 * scale, 23 * scale)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        bw = cols.get("border_width", 1.4)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(path)
        painter.end()
        return QCursor(pix, int(6 * scale), int(1 * scale))

    def _render_ibeam_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        painter.setPen(QPen(cols["shadow"], 5 * scale))
        painter.drawLine(int(8 * scale), int(3 * scale), int(16 * scale), int(3 * scale))
        painter.drawLine(int(12 * scale), int(3 * scale), int(12 * scale), int(25 * scale))
        painter.drawLine(int(8 * scale), int(25 * scale), int(16 * scale), int(25 * scale))

        painter.setPen(QPen(cols["border"], 3 * scale))
        painter.drawLine(int(8 * scale), int(3 * scale), int(16 * scale), int(3 * scale))
        painter.drawLine(int(12 * scale), int(3 * scale), int(12 * scale), int(25 * scale))
        painter.drawLine(int(8 * scale), int(25 * scale), int(16 * scale), int(25 * scale))

        core_col = cols.get("body_start", QColor("#ffffff"))
        painter.setPen(QPen(core_col, 1.5 * scale))
        painter.drawLine(int(8 * scale), int(3 * scale), int(16 * scale), int(3 * scale))
        painter.drawLine(int(12 * scale), int(3 * scale), int(12 * scale), int(25 * scale))
        painter.drawLine(int(8 * scale), int(25 * scale), int(16 * scale), int(25 * scale))
        painter.end()
        return QCursor(pix, int(12 * scale), int(12 * scale))

    def _render_size_hor_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 2.0)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        cy = canvas_size / 2.0
        bw = cols.get("border_width", 1.4)

        def _arrow_head(px, py, dx):
            pa = QPainterPath()
            pa.moveTo(px + dx * 14 * scale, py)
            pa.lineTo(px + dx * 7 * scale, py - 6 * scale)
            pa.lineTo(px + dx * 7 * scale, py - 2.5 * scale)
            pa.lineTo(px - dx * 7 * scale, py - 2.5 * scale)
            pa.lineTo(px - dx * 7 * scale, py + 2.5 * scale)
            pa.lineTo(px + dx * 7 * scale, py + 2.5 * scale)
            pa.lineTo(px + dx * 7 * scale, py + 6 * scale)
            pa.closeSubpath()
            return pa

        for dx in [-1, 1]:
            pa = _arrow_head(canvas_size / 2.0, cy, dx)
            sp = QPainterPath(pa); sp.translate(1.2, 1.5)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(cols["shadow"]))
            painter.drawPath(sp)
            grad = QLinearGradient(0, cy - 7 * scale, 0, cy + 7 * scale)
            grad.setColorAt(0.0, cols["body_start"])
            grad.setColorAt(1.0, cols["body_end"])
            painter.setPen(QPen(cols["border"], max(1.0, bw * scale),
                                Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(QBrush(grad))
            painter.drawPath(pa)
        painter.end()
        return QCursor(pix, int(canvas_size / 2.0), int(cy))

    def _render_size_ver_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 2.0)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        cx = canvas_size / 2.0
        bw = cols.get("border_width", 1.4)

        def _arrow_head(px, py, dy):
            pa = QPainterPath()
            pa.moveTo(px, py + dy * 14 * scale)
            pa.lineTo(px - 6 * scale, py + dy * 7 * scale)
            pa.lineTo(px - 2.5 * scale, py + dy * 7 * scale)
            pa.lineTo(px - 2.5 * scale, py - dy * 7 * scale)
            pa.lineTo(px + 2.5 * scale, py - dy * 7 * scale)
            pa.lineTo(px + 2.5 * scale, py + dy * 7 * scale)
            pa.lineTo(px + 6 * scale, py + dy * 7 * scale)
            pa.closeSubpath()
            return pa

        for dy in [-1, 1]:
            pa = _arrow_head(cx, canvas_size / 2.0, dy)
            sp = QPainterPath(pa); sp.translate(1.2, 1.5)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(cols["shadow"]))
            painter.drawPath(sp)
            grad = QLinearGradient(cx - 7 * scale, 0, cx + 7 * scale, 0)
            grad.setColorAt(0.0, cols["body_start"])
            grad.setColorAt(1.0, cols["body_end"])
            painter.setPen(QPen(cols["border"], max(1.0, bw * scale),
                                Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(QBrush(grad))
            painter.drawPath(pa)
        painter.end()
        return QCursor(pix, int(cx), int(canvas_size / 2.0))

    def _render_size_fdiag_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 2.0)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        bw = cols.get("border_width", 1.4)

        cx, cy = canvas_size / 2.0, canvas_size / 2.0
        for angle in [-45, 135]:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(angle)
            pa = QPainterPath()
            pa.moveTo(14 * scale, 0)
            pa.lineTo(7 * scale, -6 * scale)
            pa.lineTo(7 * scale, -2.5 * scale)
            pa.lineTo(-7 * scale, -2.5 * scale)
            pa.lineTo(-7 * scale, 2.5 * scale)
            pa.lineTo(7 * scale, 2.5 * scale)
            pa.lineTo(7 * scale, 6 * scale)
            pa.closeSubpath()
            sp = QPainterPath(pa); sp.translate(1.0, 1.5)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(cols["shadow"]))
            painter.drawPath(sp)
            grad = QLinearGradient(-14 * scale, 0, 14 * scale, 0)
            grad.setColorAt(0.0, cols["body_start"])
            grad.setColorAt(1.0, cols["body_end"])
            painter.setPen(QPen(cols["border"], max(1.0, bw * scale),
                                Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(QBrush(grad))
            painter.drawPath(pa)
            painter.restore()
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_size_bdiag_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 2.0)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        bw = cols.get("border_width", 1.4)

        cx, cy = canvas_size / 2.0, canvas_size / 2.0
        for angle in [45, -135]:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(angle)
            pa = QPainterPath()
            pa.moveTo(14 * scale, 0)
            pa.lineTo(7 * scale, -6 * scale)
            pa.lineTo(7 * scale, -2.5 * scale)
            pa.lineTo(-7 * scale, -2.5 * scale)
            pa.lineTo(-7 * scale, 2.5 * scale)
            pa.lineTo(7 * scale, 2.5 * scale)
            pa.lineTo(7 * scale, 6 * scale)
            pa.closeSubpath()
            sp = QPainterPath(pa); sp.translate(1.0, 1.5)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(cols["shadow"]))
            painter.drawPath(sp)
            grad = QLinearGradient(-14 * scale, 0, 14 * scale, 0)
            grad.setColorAt(0.0, cols["body_start"])
            grad.setColorAt(1.0, cols["body_end"])
            painter.setPen(QPen(cols["border"], max(1.0, bw * scale),
                                Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(QBrush(grad))
            painter.drawPath(pa)
            painter.restore()
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_size_all_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 2.0)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        bw = cols.get("border_width", 1.4)

        cx, cy = canvas_size / 2.0, canvas_size / 2.0
        for angle in [0, 90, 180, 270]:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(angle)
            pa = QPainterPath()
            pa.moveTo(0, -10 * scale)
            pa.lineTo(4 * scale, -4 * scale)
            pa.lineTo(1.8 * scale, -4 * scale)
            pa.lineTo(1.8 * scale, -2 * scale)
            pa.lineTo(-1.8 * scale, -2 * scale)
            pa.lineTo(-1.8 * scale, -4 * scale)
            pa.lineTo(-4 * scale, -4 * scale)
            pa.closeSubpath()
            sp = QPainterPath(pa); sp.translate(1.0, 1.5)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(cols["shadow"]))
            painter.drawPath(sp)
            grad = QLinearGradient(0, -10 * scale, 0, 0)
            grad.setColorAt(0.0, cols["body_start"])
            grad.setColorAt(1.0, cols["body_end"])
            painter.setPen(QPen(cols["border"], max(1.0, bw * scale),
                                Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(QBrush(grad))
            painter.drawPath(pa)
            painter.restore()
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_split_h_cursor(self) -> QCursor:
        """
        Horizontal splitter / column resize cursor: <|>
        A vertical divider line flanked by left and right arrowheads.
        """
        s = self._size
        canvas_size = int(s * 2.0)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        cx = canvas_size / 2.0
        cy = canvas_size / 2.0
        bw = cols.get("border_width", 1.4)

        # 1. Center vertical divider bar
        bar_w = 2.4 * scale
        bar_h = 20.0 * scale
        bar_path = QPainterPath()
        bar_path.addRoundedRect(QRectF(cx - bar_w / 2.0, cy - bar_h / 2.0, bar_w, bar_h), 1.0 * scale, 1.0 * scale)

        # 2. Left and right arrows
        def _arrow_h(dx: int) -> QPainterPath:
            pa = QPainterPath()
            pa.moveTo(cx + dx * 13.5 * scale, cy)
            pa.lineTo(cx + dx * 7.0 * scale, cy - 5.5 * scale)
            pa.lineTo(cx + dx * 7.0 * scale, cy - 2.2 * scale)
            pa.lineTo(cx + dx * 3.2 * scale, cy - 2.2 * scale)
            pa.lineTo(cx + dx * 3.2 * scale, cy + 2.2 * scale)
            pa.lineTo(cx + dx * 7.0 * scale, cy + 2.2 * scale)
            pa.lineTo(cx + dx * 7.0 * scale, cy + 5.5 * scale)
            pa.closeSubpath()
            return pa

        full_path = QPainterPath(bar_path)
        full_path.addPath(_arrow_h(-1))
        full_path.addPath(_arrow_h(1))

        # Shadow
        shadow_path = QPainterPath(full_path)
        shadow_path.translate(1.2, 1.5)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(cols["shadow"]))
        painter.drawPath(shadow_path)

        # Body Gradient
        grad = QLinearGradient(0, cy - 10 * scale, 0, cy + 10 * scale)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        # Border & Fill
        painter.setPen(QPen(cols["border"], max(1.0, bw * scale),
                            Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(QBrush(grad))
        painter.drawPath(full_path)
        painter.end()

        return QCursor(pix, int(cx), int(cy))

    def _render_split_v_cursor(self) -> QCursor:
        """
        Vertical splitter / row resize cursor:
        A horizontal divider line flanked by top and bottom arrowheads.
        """
        s = self._size
        canvas_size = int(s * 2.0)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        cx = canvas_size / 2.0
        cy = canvas_size / 2.0
        bw = cols.get("border_width", 1.4)

        # 1. Center horizontal divider bar
        bar_w = 20.0 * scale
        bar_h = 2.4 * scale
        bar_path = QPainterPath()
        bar_path.addRoundedRect(QRectF(cx - bar_w / 2.0, cy - bar_h / 2.0, bar_w, bar_h), 1.0 * scale, 1.0 * scale)

        # 2. Top and bottom arrows
        def _arrow_v(dy: int) -> QPainterPath:
            pa = QPainterPath()
            pa.moveTo(cx, cy + dy * 13.5 * scale)
            pa.lineTo(cx - 5.5 * scale, cy + dy * 7.0 * scale)
            pa.lineTo(cx - 2.2 * scale, cy + dy * 7.0 * scale)
            pa.lineTo(cx - 2.2 * scale, cy + dy * 3.2 * scale)
            pa.lineTo(cx + 2.2 * scale, cy + dy * 3.2 * scale)
            pa.lineTo(cx + 2.2 * scale, cy + dy * 7.0 * scale)
            pa.lineTo(cx + 5.5 * scale, cy + dy * 7.0 * scale)
            pa.closeSubpath()
            return pa

        full_path = QPainterPath(bar_path)
        full_path.addPath(_arrow_v(-1))
        full_path.addPath(_arrow_v(1))

        # Shadow
        shadow_path = QPainterPath(full_path)
        shadow_path.translate(1.2, 1.5)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(cols["shadow"]))
        painter.drawPath(shadow_path)

        # Body Gradient
        grad = QLinearGradient(cx - 10 * scale, 0, cx + 10 * scale, 0)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        # Border & Fill
        painter.setPen(QPen(cols["border"], max(1.0, bw * scale),
                            Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(QBrush(grad))
        painter.drawPath(full_path)
        painter.end()

        return QCursor(pix, int(cx), int(cy))

    def _render_forbidden_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        cx, cy = 12 * scale, 12 * scale
        r = 8 * scale
        painter.setPen(QPen(cols["shadow"], max(2.5, 2.8 * scale)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPoint(int(cx + 1), int(cy + 1.5)), int(r), int(r))
        painter.setPen(QPen(QColor("#ef4444"), max(2.2, 2.5 * scale)))
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(r), int(r))
        d = r * 0.707
        painter.drawLine(int(cx - d), int(cy - d), int(cx + d), int(cy + d))
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_cross_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        cx, cy = 12 * scale, 12 * scale
        half = 9 * scale
        painter.setPen(QPen(cols["shadow"], 3 * scale))
        painter.drawLine(int(cx + 0.5), int(cy - half + 0.5), int(cx + 0.5), int(cy + half + 0.5))
        painter.drawLine(int(cx - half + 0.5), int(cy + 0.5), int(cx + half + 0.5), int(cy + 0.5))
        painter.setPen(QPen(cols["border"], 2 * scale))
        painter.drawLine(int(cx), int(cy - half), int(cx), int(cy + half))
        painter.drawLine(int(cx - half), int(cy), int(cx + half), int(cy))
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_openhand_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        painter.setPen(QPen(cols["border"], max(1.5, 1.8 * scale)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPoint(int(12 * scale), int(12 * scale)),
                            int(7 * scale), int(7 * scale))
        painter.end()
        return QCursor(pix, int(12 * scale), int(12 * scale))

    def _render_closedhand_cursor(self) -> QCursor:
        return self._render_openhand_cursor()

    def _render_uparrow_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        path = QPainterPath()
        path.moveTo(12 * scale, 2 * scale)
        path.lineTo(12 * scale, 22 * scale)
        path.moveTo(8 * scale, 6 * scale)
        path.lineTo(12 * scale, 2 * scale)
        path.lineTo(16 * scale, 6 * scale)

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.0, 1.0)
        painter.setPen(QPen(cols["shadow"], max(2.0, 2.5 * scale),
                            Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPath(shadow_path)

        painter.setPen(QPen(cols["border"], max(2.0, 2.5 * scale),
                            Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPath(path)
        painter.end()
        return QCursor(pix, int(12 * scale), int(2 * scale))

    # ------------------------------------------------------------------ #
    # Launch animation frames                                              #
    # ------------------------------------------------------------------ #
    def _render_launch_frame(self, rotation_deg: float) -> QCursor:
        s = self._size
        canvas_w = int(s * 1.8)
        canvas_h = int(s * 1.8)
        pix = QPixmap(canvas_w, canvas_h)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        cols = self._get_theme_colors()
        scale = s / 28.0

        arrow_path = QPainterPath()
        arrow_path.moveTo(2 * scale, 2 * scale)
        arrow_path.lineTo(2 * scale, 22 * scale)
        arrow_path.lineTo(6.5 * scale, 17.5 * scale)
        arrow_path.lineTo(10.5 * scale, 25 * scale)
        arrow_path.lineTo(13.5 * scale, 23.5 * scale)
        arrow_path.lineTo(9.5 * scale, 16.5 * scale)
        arrow_path.lineTo(16 * scale, 16.5 * scale)
        arrow_path.closeSubpath()

        shadow_path = QPainterPath(arrow_path)
        shadow_path.translate(1.5, 1.5)
        painter.fillPath(shadow_path, cols["shadow"])

        grad = QLinearGradient(0, 0, 16 * scale, 22 * scale)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        bw = cols.get("border_width", 1.4)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(arrow_path)

        cx = 24.0 * scale
        cy = 22.0 * scale
        ring_radius = 6.5 * scale
        ring_thickness = max(2.0, 2.4 * scale)

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(cols["spinner_track"], ring_thickness, Qt.SolidLine, Qt.RoundCap))
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(ring_radius), int(ring_radius))

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(rotation_deg)

        spin_grad = QConicalGradient(0, 0, 0)
        spin_grad.setColorAt(0.0, cols["spinner_accent"])
        spin_grad.setColorAt(0.4, cols["spinner_tail"])
        spin_grad.setColorAt(0.75, QColor(0, 0, 0, 0))
        spin_grad.setColorAt(1.0, QColor(0, 0, 0, 0))

        arc_pen = QPen(QBrush(spin_grad), ring_thickness, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(arc_pen)
        rect = QRectF(-ring_radius, -ring_radius, ring_radius * 2, ring_radius * 2)
        painter.drawArc(rect, 0, int(240 * 16))

        head_rad = math.radians(0)
        hx = ring_radius * math.cos(head_rad)
        hy = -ring_radius * math.sin(head_rad)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawEllipse(QPoint(int(hx), int(hy)), int(ring_thickness * 0.7), int(ring_thickness * 0.7))

        painter.restore()
        painter.end()
        return QCursor(pix, int(2 * scale), int(2 * scale))

    # ------------------------------------------------------------------ #
    # Animated App Launching Controller                                    #
    # ------------------------------------------------------------------ #
    def start_app_launch_animation(self, duration_ms: int = 6000, app_name: str = "", broadcast: bool = True):
        try:
            from PySide6.QtCore import QThread
            app = QApplication.instance()
            if app is not None and QThread.currentThread() == app.thread():
                self._do_start_animation(duration_ms, app_name)
            else:
                self._req_start_anim.emit(duration_ms, app_name)
        except (RuntimeError, Exception):
            pass

        if broadcast and getattr(self, "_listener_socket", None) is None:
            self._broadcast_anim_cmd(f"ANIM_START:{duration_ms}:{app_name}")

    def stop_app_launch_animation(self, broadcast: bool = True):
        try:
            from PySide6.QtCore import QThread
            app = QApplication.instance()
            if app is not None and QThread.currentThread() == app.thread():
                self._do_stop_animation()
            else:
                self._req_stop_anim.emit()
        except (RuntimeError, Exception):
            pass

        if broadcast and getattr(self, "_listener_socket", None) is None:
            self._broadcast_anim_cmd("ANIM_STOP")

    def _broadcast_anim_cmd(self, cmd: str):
        try:
            runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
            sock_path = os.path.join(runtime, "vitre-cursor.sock")
            if os.path.exists(sock_path):
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(0.2)
                sock.connect(sock_path)
                sock.sendall((cmd + "\n").encode("utf-8"))
                sock.close()
        except Exception:
            pass

    def _do_start_animation(self, duration_ms: int = 6000, app_name: str = ""):
        if not self._app_launch_feedback:
            return

        self._app_name = app_name or "Application"
        self._current_frame_idx = 0

        if not self._frames_cache:
            self._generate_cursors()

        if self._frames_cache and QApplication.instance() is not None:
            if not self._is_animating:
                self._is_animating = True
                QApplication.setOverrideCursor(self._frames_cache[0])
                self._anim_timer.start(30)
            else:
                QApplication.changeOverrideCursor(self._frames_cache[0])
        else:
            self._is_animating = True

        self._timeout_timer.start(duration_ms)
        self.launch_animation_started.emit(self._app_name)

    def _do_stop_animation(self):
        was_animating = self._is_animating
        self._is_animating = False
        self._anim_timer.stop()
        self._timeout_timer.stop()

        if QApplication.instance() is not None:
            try:
                while QApplication.overrideCursor() is not None:
                    QApplication.restoreOverrideCursor()
            except Exception:
                pass

            # Force Windows/Qt to refresh the cursor immediately under mouse position
            try:
                active_w = QApplication.activeWindow() or QApplication.widgetAt(QCursor.pos())
                if active_w:
                    active_w.setCursor(active_w.cursor())
                else:
                    QApplication.setOverrideCursor(self.cursor("arrow"))
                    QApplication.restoreOverrideCursor()
            except Exception:
                pass

        if was_animating:
            self.launch_animation_stopped.emit()

    def _on_anim_tick(self):
        if not self._is_animating or not self._frames_cache:
            return

        self._current_frame_idx = (self._current_frame_idx + 1) % len(self._frames_cache)
        frame_cursor = self._frames_cache[self._current_frame_idx]

        try:
            if QApplication.overrideCursor() is None:
                QApplication.setOverrideCursor(frame_cursor)
            else:
                QApplication.changeOverrideCursor(frame_cursor)
        except Exception:
            pass

    def _on_theme_changed(self, *args):
        self._generate_cursors()

    # ------------------------------------------------------------------ #
    # Universal Cursor Access                                              #
    # ------------------------------------------------------------------ #
    def cursor(self, shape_or_name: Union[Qt.CursorShape, str] = "arrow") -> QCursor:
        """Returns the themed vector QCursor for any Qt.CursorShape or string name."""
        if QApplication.instance() is not None and not self._cursors_cache:
            self._generate_cursors()

        if isinstance(shape_or_name, str):
            name = shape_or_name.lower().replace("-", "_")
            aliases = {
                "drag_scroll": "closedhand",
                "drag": "drag_move",
                "grab": "openhand",
                "grabbing": "closedhand",
                "col_resize": "split_h",
                "row_resize": "split_v",
            }
            name = aliases.get(name, name)
            if name in self._cursors_cache:
                return self._cursors_cache[name]

        if isinstance(shape_or_name, Qt.CursorShape):
            mapping = {
                Qt.CursorShape.ArrowCursor: "arrow",
                Qt.CursorShape.UpArrowCursor: "uparrow",
                Qt.CursorShape.PointingHandCursor: "pointer",
                Qt.CursorShape.BusyCursor: "busy",
                Qt.CursorShape.IBeamCursor: "ibeam",
                Qt.CursorShape.SizeHorCursor: "size_hor",
                Qt.CursorShape.SizeVerCursor: "size_ver",
                Qt.CursorShape.SizeFDiagCursor: "size_fdiag",
                Qt.CursorShape.SizeBDiagCursor: "size_bdiag",
                Qt.CursorShape.SizeAllCursor: "size_all",
                Qt.CursorShape.OpenHandCursor: "openhand",
                Qt.CursorShape.ClosedHandCursor: "closedhand",
                Qt.CursorShape.ForbiddenCursor: "forbidden",
                Qt.CursorShape.CrossCursor: "cross",
                Qt.CursorShape.SplitHCursor: "split_h",
                Qt.CursorShape.SplitVCursor: "split_v",
            }
            key = mapping.get(shape_or_name)
            if key and key in self._cursors_cache:
                return self._cursors_cache[key]

        return self._cursors_cache.get("arrow", QCursor(Qt.CursorShape.ArrowCursor))

    def is_resize_cursor(self, cur: Optional[QCursor]) -> bool:
        if cur is None:
            return False
        if cur.shape() in (
            Qt.CursorShape.SizeHorCursor, Qt.CursorShape.SizeVerCursor,
            Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeBDiagCursor,
            Qt.CursorShape.SizeAllCursor, Qt.CursorShape.SplitVCursor,
            Qt.CursorShape.SplitHCursor,
        ):
            return True
        pix = cur.pixmap()
        if not pix.isNull():
            key = pix.cacheKey()
            for rname in ("size_hor", "size_ver", "size_fdiag", "size_bdiag", "size_all", "split_h", "split_v"):
                rc = self._cursors_cache.get(rname)
                if rc is not None and not rc.pixmap().isNull() and rc.pixmap().cacheKey() == key:
                    return True
        return False


cursor_service = CursorService()


_SHAPE_TO_NAME = {
    Qt.CursorShape.ArrowCursor: "arrow",
    Qt.CursorShape.UpArrowCursor: "uparrow",
    Qt.CursorShape.PointingHandCursor: "pointer",
    Qt.CursorShape.IBeamCursor: "ibeam",
    Qt.CursorShape.SizeHorCursor: "size_hor",
    Qt.CursorShape.SizeVerCursor: "size_ver",
    Qt.CursorShape.SizeFDiagCursor: "size_fdiag",
    Qt.CursorShape.SizeBDiagCursor: "size_bdiag",
    Qt.CursorShape.SizeAllCursor: "size_all",
    Qt.CursorShape.OpenHandCursor: "openhand",
    Qt.CursorShape.ClosedHandCursor: "closedhand",
    Qt.CursorShape.ForbiddenCursor: "forbidden",
    Qt.CursorShape.CrossCursor: "cross",
    Qt.CursorShape.BlankCursor: "blank",
    Qt.CursorShape.SplitHCursor: "split_h",
    Qt.CursorShape.SplitVCursor: "split_v",
    Qt.CursorShape.WhatsThisCursor: "whatsthis",
    Qt.CursorShape.DragCopyCursor: "drag_copy",
    Qt.CursorShape.DragMoveCursor: "drag_move",
    Qt.CursorShape.DragLinkCursor: "drag_link",
}


_RESIZE_CURSOR_NAMES = {
    "size_hor", "size_ver", "size_fdiag", "size_bdiag", "size_all", "split_h", "split_v"
}


class VitreCursorFilter(QObject):
    """
    Global event filter that replaces standard Qt cursors with
    themed vector cursors for all widgets.
    """
    def __init__(self, service: CursorService):
        super().__init__()
        self._service = service
        self._fixing = set()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if not isinstance(watched, QWidget):
            return super().eventFilter(watched, event)

        # If an override cursor is currently active (e.g. app launching animation),
        # do NOT intercept CursorChange or clobber widget cursors.
        # Calling widget.setCursor during an active override cursor corrupts Windows HCURSOR
        # and leaves the mouse cursor invisible.
        if QApplication.overrideCursor() is not None:
            return super().eventFilter(watched, event)

        wid = id(watched)
        et = event.type()

        if isinstance(watched, QMenu) or (watched.windowType() == Qt.WindowType.Popup):
            if et in (QEvent.Type.Show, QEvent.Type.Enter, QEvent.Type.HoverEnter,
                      QEvent.Type.CursorChange, QEvent.Type.Paint):
                if wid not in self._fixing:
                    self._fix(watched, "arrow", wid)
            return super().eventFilter(watched, event)

        if et == QEvent.Type.CursorChange:
            if wid not in self._fixing:
                self._fix_cursor(watched, wid)
            return super().eventFilter(watched, event)

        if et in (QEvent.Type.Enter, QEvent.Type.HoverEnter, QEvent.Type.Show):
            role = watched.property("_vitre_cursor_name")
            if role in _RESIZE_CURSOR_NAMES:
                watched.setProperty("_vitre_cursor_name", None)
                role = None

            if role:
                self._fix(watched, role, wid)
                return super().eventFilter(watched, event)

            cur = watched.cursor()
            if self._service.is_resize_cursor(cur):
                # An active resize cursor is present on edge or corner hover; preserve it!
                return super().eventFilter(watched, event)

            shape = cur.shape()
            name = _SHAPE_TO_NAME.get(shape)
            if name and name not in _RESIZE_CURSOR_NAMES and name != "arrow":
                watched.setProperty("_vitre_cursor_name", name)
                self._fix(watched, name, wid)
                return super().eventFilter(watched, event)

            wtype = type(watched).__name__.lower()
            if isinstance(watched, (QAbstractButton, QComboBox, QToolButton)):
                watched.setProperty("_vitre_cursor_name", "pointer")
                self._fix(watched, "pointer", wid)
            elif isinstance(watched, (QLineEdit, QTextEdit, QPlainTextEdit)) or wtype == "terminalwidget":
                watched.setProperty("_vitre_cursor_name", "ibeam")
                self._fix(watched, "ibeam", wid)
            else:
                watched.setProperty("_vitre_cursor_name", "arrow")
                self._fix(watched, "arrow", wid)

        return super().eventFilter(watched, event)

    def _fix(self, widget, name, wid):
        target = self._service.cursor(name)
        cur = widget.cursor()
        if (not cur.pixmap().isNull() and not target.pixmap().isNull() and
                cur.pixmap().cacheKey() == target.pixmap().cacheKey()):
            return
        self._fixing.add(wid)
        try:
            widget.setCursor(target)
        except Exception:
            pass
        finally:
            self._fixing.discard(wid)

    def _fix_cursor(self, widget, wid):
        cur = widget.cursor()
        shape = cur.shape()
        shape_name = _SHAPE_TO_NAME.get(shape)
        if shape_name in _RESIZE_CURSOR_NAMES or self._service.is_resize_cursor(cur):
            # Temporary resize feedback, never permanently stored in property
            if shape_name in _RESIZE_CURSOR_NAMES:
                self._fix(widget, shape_name, wid)
            return

        name = widget.property("_vitre_cursor_name")
        if name in _RESIZE_CURSOR_NAMES:
            widget.setProperty("_vitre_cursor_name", None)
            name = None
        if name:
            self._fix(widget, name, wid)
            return

        wtype = type(widget).__name__.lower()
        if isinstance(widget, (QAbstractButton, QComboBox, QToolButton)):
            widget.setProperty("_vitre_cursor_name", "pointer")
            self._fix(widget, "pointer", wid)
        elif isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit)) or wtype == "terminalwidget":
            widget.setProperty("_vitre_cursor_name", "ibeam")
            self._fix(widget, "ibeam", wid)
        else:
            widget.setProperty("_vitre_cursor_name", "arrow")
            self._fix(widget, "arrow", wid)


def install_global_cursor_filter(app: Optional[QApplication] = None):
    """Install VitreCursorFilter + timer on QApplication."""
    app_inst = app or QApplication.instance()
    if app_inst is None:
        return

    if not getattr(install_global_cursor_filter, "_installed", False):
        app_inst.installEventFilter(VitreCursorFilter(cursor_service))

        _vitre_cursor_timer = QTimer()
        _vitre_cursor_timer.timeout.connect(lambda: _periodic_cursor_reapply(app_inst))
        _vitre_cursor_timer.start(100)
        _vitre_cursor_timer.setParent(app_inst)

        install_global_cursor_filter._installed = True


def _periodic_cursor_reapply(app):
    """Safety-net: periodically scan and fix any reverted cursors."""
    if QApplication.overrideCursor() is not None:
        return
    try:
        for widget in app.topLevelWidgets():
            if not widget.isVisible():
                continue
            _scan_widget_tree(widget)
    except Exception:
        pass


def _scan_widget_tree(widget):
    if not widget.isVisible():
        return

    name = widget.property("_vitre_cursor_name")
    if name in _RESIZE_CURSOR_NAMES:
        widget.setProperty("_vitre_cursor_name", None)
        name = None

    current = widget.cursor()
    # Do NOT overwrite an active resize cursor (e.g. edge or corner hover)!
    if cursor_service.is_resize_cursor(current):
        for child in widget.children():
            if isinstance(child, QWidget):
                _scan_widget_tree(child)
        return

    if not name:
        wtype = type(widget).__name__.lower()
        if isinstance(widget, (QAbstractButton, QComboBox, QToolButton)):
            name = "pointer"
            widget.setProperty("_vitre_cursor_name", name)
        elif isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit)) or wtype == "terminalwidget":
            name = "ibeam"
            widget.setProperty("_vitre_cursor_name", name)
        else:
            name = "arrow"
            widget.setProperty("_vitre_cursor_name", name)

    if current.pixmap().isNull():
        try:
            widget.setCursor(cursor_service.cursor(name))
        except Exception:
            pass

    for child in widget.children():
        if isinstance(child, QWidget):
            _scan_widget_tree(child)
