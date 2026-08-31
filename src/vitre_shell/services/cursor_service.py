"""
Vitre Shell - Native Cursor Service & App Launch Spinner
Provides custom high-DPI vector-rendered cursors, theme support,
and 60 FPS animated busy / app launching spinner feedback.
"""

import math
from typing import Dict, List, Optional
from PySide6.QtCore import QObject, QTimer, Qt, QPoint, QRectF, Signal
from PySide6.QtGui import (
    QCursor, QPixmap, QPainter, QPainterPath, QColor, QPen, QBrush,
    QLinearGradient, QConicalGradient, QRadialGradient, QPolygonF
)
from PySide6.QtWidgets import QApplication

from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus


class CursorThemeType:
    VITRE_CYAN = "vitre_cyan"      # Pure white arrow + luminous cyan/indigo spinner
    VITRE_DARK = "vitre_dark"      # Sleek obsidian/slate arrow + blue neon spinner
    VITRE_GLASS = "vitre_glass"    # Frosted glass arrow + radiant white spinner
    CLASSIC_WHITE = "classic_white"# Classic high-contrast white arrow


class CursorService(QObject):
    """
    Singleton service managing desktop cursors, vector rendering,
    and animated app-launching feedback.
    """
    cursor_changed = Signal(str)
    launch_animation_started = Signal(str)
    launch_animation_stopped = Signal()

    NUM_FRAMES = 36  # 36 frames for 360 degrees = 10 deg / frame

    def __init__(self):
        super().__init__()
        self._load_config()

        # Animation state
        self._is_animating: bool = False
        self._current_frame_idx: int = 0
        self._frames_cache: List[QCursor] = []
        self._cursors_cache: Dict[str, QCursor] = {}
        self._app_name: str = ""

        # Timer for 60 FPS rotation (16ms)
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._on_anim_tick)

        # Timeout timer to auto-restore cursor if app takes too long or fails
        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.timeout.connect(self.stop_app_launch_animation)

        # Generate initial frame caches
        self._generate_cache()

        # Connect to event bus
        bus.subscribe("theme_changed", self._on_theme_changed)
        bus.subscribe("window_opened", lambda *args: self.stop_app_launch_animation())
        bus.subscribe("app_launched", lambda *args: self.stop_app_launch_animation())

    def _load_config(self):
        self._size: int = int(config.get("cursor.size", default=28))
        self._theme: str = str(config.get("cursor.theme", default=CursorThemeType.VITRE_CYAN))
        self._app_launch_feedback: bool = bool(config.get("cursor.app_launch_feedback", default=True))
        self._spinner_color: str = str(config.get("cursor.spinner_color", default="#38bdf8"))

    # ----------------------------------------------------------------------- #
    # Properties
    # ----------------------------------------------------------------------- #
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
            self._generate_cache()
            bus.emit("cursor_settings_changed", "size", size_px)

    def set_theme(self, theme_name: str):
        if self._theme != theme_name:
            self._theme = theme_name
            config.set("cursor.theme", theme_name)
            config.save()
            self._generate_cache()
            bus.emit("cursor_settings_changed", "theme", theme_name)

    def set_app_launch_feedback(self, enabled: bool):
        self._app_launch_feedback = bool(enabled)
        config.set("cursor.app_launch_feedback", self._app_launch_feedback)
        config.save()
        bus.emit("cursor_settings_changed", "app_launch_feedback", self._app_launch_feedback)

    # ----------------------------------------------------------------------- #
    # Vector Cursor Drawing Engine
    # ----------------------------------------------------------------------- #
    def _generate_cache(self):
        """Pre-renders vector cursor shapes and 36 animation frames for 60 FPS playback."""
        self._cursors_cache.clear()
        self._frames_cache.clear()

        # 1. Standard Cursors
        self._cursors_cache["arrow"] = self._render_arrow_cursor()
        self._cursors_cache["pointer"] = self._render_pointer_cursor()
        self._cursors_cache["ibeam"] = self._render_ibeam_cursor()
        self._cursors_cache["busy"] = self._render_busy_frame(0)

        # 2. Pre-render 36 Launching Animation Frames
        for i in range(self.NUM_FRAMES):
            angle = (360.0 / self.NUM_FRAMES) * i
            self._frames_cache.append(self._render_launch_frame(angle))

    def _get_theme_colors(self):
        if self._theme == CursorThemeType.VITRE_DARK:
            return {
                "body_start": QColor("#0f172a"),
                "body_end": QColor("#1e293b"),
                "border": QColor("#38bdf8"),
                "shadow": QColor(0, 0, 0, 140),
                "spinner_accent": QColor("#38bdf8"),
                "spinner_tail": QColor("#6366f1"),
                "spinner_track": QColor(56, 189, 248, 45),
            }
        elif self._theme == CursorThemeType.VITRE_GLASS:
            return {
                "body_start": QColor(255, 255, 255, 240),
                "body_end": QColor(226, 232, 240, 230),
                "border": QColor(15, 23, 42, 200),
                "shadow": QColor(0, 0, 0, 100),
                "spinner_accent": QColor("#ffffff"),
                "spinner_tail": QColor(56, 189, 248, 200),
                "spinner_track": QColor(255, 255, 255, 50),
            }
        elif self._theme == CursorThemeType.CLASSIC_WHITE:
            return {
                "body_start": QColor("#ffffff"),
                "body_end": QColor("#ffffff"),
                "border": QColor("#000000"),
                "shadow": QColor(0, 0, 0, 120),
                "spinner_accent": QColor("#2563eb"),
                "spinner_tail": QColor("#3b82f6"),
                "spinner_track": QColor(37, 99, 235, 40),
            }
        else:  # VITRE_CYAN (Default)
            return {
                "body_start": QColor("#ffffff"),
                "body_end": QColor("#f8fafc"),
                "border": QColor("#090d16"),
                "shadow": QColor(0, 0, 0, 130),
                "spinner_accent": QColor("#38bdf8"),
                "spinner_tail": QColor("#818cf8"),
                "spinner_track": QColor(56, 189, 248, 50),
            }

    def _render_arrow_cursor(self) -> QCursor:
        """Renders modern aerodynamic cursor arrow."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        cols = self._get_theme_colors()
        scale = s / 28.0

        # Draw smooth drop shadow
        path = QPainterPath()
        path.moveTo(2 * scale, 2 * scale)
        path.lineTo(2 * scale, 24 * scale)
        path.lineTo(7 * scale, 19 * scale)
        path.lineTo(12 * scale, 27 * scale)
        path.lineTo(15 * scale, 25 * scale)
        path.lineTo(10.5 * scale, 17.5 * scale)
        path.lineTo(18 * scale, 17.5 * scale)
        path.closeSubpath()

        # Shadow offset
        shadow_path = QPainterPath(path)
        shadow_path.translate(1.5, 2.0)
        painter.fillPath(shadow_path, cols["shadow"])

        # Body Gradient
        grad = QLinearGradient(0, 0, 18 * scale, 24 * scale)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        pen = QPen(cols["border"], max(1.2, 1.4 * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(path)

        painter.end()
        return QCursor(pix, 2, 2)

    def _render_pointer_cursor(self) -> QCursor:
        """Renders modern pointing hand cursor."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)

        cols = self._get_theme_colors()
        scale = s / 28.0

        path = QPainterPath()
        path.moveTo(6 * scale, 2 * scale)
        path.lineTo(9 * scale, 2 * scale)
        path.lineTo(9 * scale, 12 * scale)
        path.lineTo(12 * scale, 12 * scale)
        path.lineTo(15 * scale, 14 * scale)
        path.lineTo(17 * scale, 17 * scale)
        path.lineTo(17 * scale, 23 * scale)
        path.lineTo(5 * scale, 23 * scale)
        path.lineTo(2 * scale, 16 * scale)
        path.lineTo(4 * scale, 14 * scale)
        path.lineTo(6 * scale, 16 * scale)
        path.closeSubpath()

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.5, 2.0)
        painter.fillPath(shadow_path, cols["shadow"])

        grad = QLinearGradient(0, 0, 17 * scale, 23 * scale)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        pen = QPen(cols["border"], max(1.2, 1.4 * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(path)

        painter.end()
        return QCursor(pix, int(7 * scale), int(2 * scale))

    def _render_ibeam_cursor(self) -> QCursor:
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()

        painter.setPen(QPen(cols["border"], 3 * scale))
        painter.drawLine(int(8 * scale), int(4 * scale), int(16 * scale), int(4 * scale))
        painter.drawLine(int(12 * scale), int(4 * scale), int(12 * scale), int(24 * scale))
        painter.drawLine(int(8 * scale), int(24 * scale), int(16 * scale), int(24 * scale))

        painter.setPen(QPen(cols["body_start"], 1.5 * scale))
        painter.drawLine(int(8 * scale), int(4 * scale), int(16 * scale), int(4 * scale))
        painter.drawLine(int(12 * scale), int(4 * scale), int(12 * scale), int(24 * scale))
        painter.drawLine(int(8 * scale), int(24 * scale), int(16 * scale), int(24 * scale))

        painter.end()
        return QCursor(pix, int(12 * scale), int(14 * scale))

    def _render_launch_frame(self, rotation_deg: float) -> QCursor:
        """
        Renders an animation frame containing the arrow cursor PLUS
        a smooth spinning glowing neon ring next to the pointer.
        """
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

        # 1. Draw Arrow Pointer
        arrow_path = QPainterPath()
        arrow_path.moveTo(2 * scale, 2 * scale)
        arrow_path.lineTo(2 * scale, 22 * scale)
        arrow_path.lineTo(6.5 * scale, 17.5 * scale)
        arrow_path.lineTo(10.5 * scale, 25 * scale)
        arrow_path.lineTo(13.5 * scale, 23.5 * scale)
        arrow_path.lineTo(9.5 * scale, 16.5 * scale)
        arrow_path.lineTo(16 * scale, 16.5 * scale)
        arrow_path.closeSubpath()

        # Arrow drop shadow
        shadow_path = QPainterPath(arrow_path)
        shadow_path.translate(1.5, 1.5)
        painter.fillPath(shadow_path, cols["shadow"])

        # Arrow Fill & Border
        grad = QLinearGradient(0, 0, 16 * scale, 22 * scale)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        pen = QPen(cols["border"], max(1.2, 1.4 * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(arrow_path)

        # 2. Draw Orbiting Spinning Circle / Ring (Dönen Yuvarlak)
        cx = 24.0 * scale
        cy = 22.0 * scale
        ring_radius = 6.5 * scale
        ring_thickness = max(2.0, 2.4 * scale)

        # Faint Track Circle
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(cols["spinner_track"], ring_thickness, Qt.SolidLine, Qt.RoundCap))
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(ring_radius), int(ring_radius))

        # Spinning Arc with Radiant Gradient
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(rotation_deg)

        # Conical gradient for sweeping glowing spinner head to tail
        spin_grad = QConicalGradient(0, 0, 0)
        spin_grad.setColorAt(0.0, cols["spinner_accent"])
        spin_grad.setColorAt(0.4, cols["spinner_tail"])
        spin_grad.setColorAt(0.75, QColor(0, 0, 0, 0))
        spin_grad.setColorAt(1.0, QColor(0, 0, 0, 0))

        arc_pen = QPen(QBrush(spin_grad), ring_thickness, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(arc_pen)
        rect = QRectF(-ring_radius, -ring_radius, ring_radius * 2, ring_radius * 2)
        # 240-degree sweeping arc (in 1/16th of a degree)
        painter.drawArc(rect, 0, int(240 * 16))

        # Glowing Head Dot
        head_rad = math.radians(0)
        hx = ring_radius * math.cos(head_rad)
        hy = -ring_radius * math.sin(head_rad)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawEllipse(QPoint(int(hx), int(hy)), int(ring_thickness * 0.7), int(ring_thickness * 0.7))

        painter.restore()
        painter.end()

        return QCursor(pix, 2, 2)

    def _render_busy_frame(self, rotation_deg: float) -> QCursor:
        """Renders full standalone spinning concentric glass busy cursor."""
        s = self._size
        canvas_size = int(s * 1.4)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cols = self._get_theme_colors()

        cx = canvas_size / 2.0
        cy = canvas_size / 2.0
        radius = (s * 0.45)
        thickness = max(2.2, s * 0.09)

        # Faint Track
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(cols["spinner_track"], thickness))
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(radius), int(radius))

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(rotation_deg)

        spin_grad = QConicalGradient(0, 0, 0)
        spin_grad.setColorAt(0.0, cols["spinner_accent"])
        spin_grad.setColorAt(0.5, cols["spinner_tail"])
        spin_grad.setColorAt(0.8, QColor(0, 0, 0, 0))
        spin_grad.setColorAt(1.0, QColor(0, 0, 0, 0))

        painter.setPen(QPen(QBrush(spin_grad), thickness, Qt.SolidLine, Qt.RoundCap))
        rect = QRectF(-radius, -radius, radius * 2, radius * 2)
        painter.drawArc(rect, 0, int(260 * 16))

        painter.restore()
        painter.end()

        return QCursor(pix, int(cx), int(cy))

    # ----------------------------------------------------------------------- #
    # Animated App Launching Controller (Dönen İşaretçi)
    # ----------------------------------------------------------------------- #
    def start_app_launch_animation(self, duration_ms: int = 2800, app_name: str = ""):
        """
        Starts the 60 FPS spinning cursor feedback when launching an app.
        Automatically restores normal cursor after duration_ms or when window opens.
        """
        if not self._app_launch_feedback:
            return

        self._app_name = app_name or "Application"
        self._current_frame_idx = 0

        if not self._is_animating:
            self._is_animating = True
            if self._frames_cache:
                QApplication.setOverrideCursor(self._frames_cache[0])
            self._anim_timer.start()

        # Set or extend the auto-restore timeout
        self._timeout_timer.start(duration_ms)
        self.launch_animation_started.emit(self._app_name)

    def stop_app_launch_animation(self):
        """Stops the launch spinner animation and restores standard cursor."""
        if not self._is_animating:
            return

        self._is_animating = False
        self._anim_timer.stop()
        self._timeout_timer.stop()

        # Restore override cursor safely
        try:
            while QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()
        except Exception:
            pass

        self.launch_animation_stopped.emit()

    def _on_anim_tick(self):
        """Advances to next spinning ring frame at 60 FPS."""
        if not self._is_animating or not self._frames_cache:
            return

        self._current_frame_idx = (self._current_frame_idx + 1) % len(self._frames_cache)
        frame_cursor = self._frames_cache[self._current_frame_idx]

        try:
            QApplication.changeOverrideCursor(frame_cursor)
        except Exception:
            pass

    def _on_theme_changed(self, *args):
        self._generate_cache()

    # ----------------------------------------------------------------------- #
    # Direct Cursor Access
    # ----------------------------------------------------------------------- #
    def get_cursor(self, name: str = "arrow") -> QCursor:
        return self._cursors_cache.get(name, self._render_arrow_cursor())

    def get_preview_pixmap(self, name: str = "arrow", size_px: Optional[int] = None) -> QPixmap:
        """Returns a QPixmap for visual UI cards and previews."""
        old_size = self._size
        if size_px:
            self._size = size_px
            self._generate_cache()

        cur = self.get_cursor(name)
        pm = cur.pixmap()

        if size_px:
            self._size = old_size
            self._generate_cache()

        return pm


# Global singleton instance
cursor_service = CursorService()
