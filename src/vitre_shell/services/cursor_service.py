"""
Vitre Shell - Native Cursor Service & App Launch Spinner
Provides custom high-DPI vector-rendered cursors, theme support,
and 60 FPS animated busy / app launching spinner feedback.
"""

import math
from typing import Dict, List, Optional, Union
from PySide6.QtCore import QObject, QTimer, Qt, QPoint, QPointF, QRectF, Signal, QEvent
from PySide6.QtGui import (
    QCursor, QPixmap, QPainter, QPainterPath, QColor, QPen, QBrush,
    QLinearGradient, QConicalGradient, QRadialGradient, QPolygonF
)
from PySide6.QtWidgets import QApplication, QWidget

from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus


class CursorThemeType:
    VITRE_DARK = "vitre_dark"              # Vitre Koyu Aero (Varsayılan - Mavi neon kenarlıklı koyu işaretçi)
    VITRE_LIGHT = "vitre_light_aero"       # Vitre Açık Aero (Mavi kenarlıklı açık işaretçi)
    VITRE_WHITE_GLASS = "vitre_white_glass"# Vitre Beyaz Cam (İnce kenarlıklı buzlu beyaz cam işaretçi)
    VITRE_BLACK_GLASS = "vitre_black_glass"# Vitre Siyah Cam (İnce kenarlıklı buzlu siyah cam işaretçi)

    ALL = [VITRE_DARK, VITRE_LIGHT, VITRE_WHITE_GLASS, VITRE_BLACK_GLASS]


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
        self._previous_cache_keys: Dict[int, str] = {}
        self._app_name: str = ""

        # Timer for 60 FPS rotation (16ms)
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._on_anim_tick)

        # Timeout timer to auto-restore cursor if app takes too long or fails
        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.timeout.connect(self.stop_app_launch_animation)

        # Generate initial frame caches lazily (only if QApplication already exists)
        if QApplication.instance() is not None:
            self._generate_cache()

        # Connect to event bus
        bus.subscribe("theme_changed", self._on_theme_changed)
        bus.subscribe("window_opened", lambda *args: self.stop_app_launch_animation())
        bus.subscribe("app_launched", lambda *args: self.stop_app_launch_animation())

    def _load_config(self):
        self._size: int = int(config.get("cursor.size", default=28))
        loaded_theme = str(config.get("cursor.theme", default=CursorThemeType.VITRE_DARK))
        if loaded_theme not in CursorThemeType.ALL:
            loaded_theme = CursorThemeType.VITRE_DARK
            config.set("cursor.theme", loaded_theme)
            config.save()
        self._theme: str = loaded_theme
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
        if self._size != size_px or not self._cursors_cache:
            self._size = size_px
            config.set("cursor.size", size_px)
            config.save()
            self._generate_cache()
            self.refresh_all_cursors()
            self.cursor_changed.emit(self._theme)
            bus.emit("cursor_settings_changed", "size", size_px)

    def set_theme(self, theme_name: str):
        if self._theme != theme_name or not self._cursors_cache:
            self._theme = theme_name
            config.set("cursor.theme", theme_name)
            config.save()
            self._generate_cache()
            self.refresh_all_cursors()
            self.cursor_changed.emit(self._theme)
            bus.emit("cursor_settings_changed", "theme", theme_name)

    def set_app_launch_feedback(self, enabled: bool):
        self._app_launch_feedback = bool(enabled)
        config.set("cursor.app_launch_feedback", self._app_launch_feedback)
        config.save()
        bus.emit("cursor_settings_changed", "app_launch_feedback", self._app_launch_feedback)

    def _ensure_cache(self):
        """Ensures cursors cache is generated once QApplication instance exists."""
        if not self._cursors_cache and QApplication.instance() is not None:
            self._generate_cache()
            self.install_global_cursor_filter()

    # ----------------------------------------------------------------------- #
    # Vector Cursor Drawing Engine
    # ----------------------------------------------------------------------- #
    def _generate_cache(self):
        """Pre-renders vector cursor shapes and 36 animation frames for 60 FPS playback."""
        if QApplication.instance() is None:
            return

        # Record previous cache keys to map existing widget custom cursors to their names
        self._previous_cache_keys = {
            cur.pixmap().cacheKey(): name
            for name, cur in self._cursors_cache.items()
            if not cur.pixmap().isNull()
        }

        self._cursors_cache.clear()
        self._frames_cache.clear()

        # 1. Standard Cursors
        self._cursors_cache["arrow"] = self._render_arrow_cursor()
        self._cursors_cache["uparrow"] = self._render_uparrow_cursor()
        self._cursors_cache["up_arrow"] = self._cursors_cache["uparrow"]
        self._cursors_cache["pointer"] = self._render_pointer_cursor()
        self._cursors_cache["hand"] = self._cursors_cache["pointer"]
        self._cursors_cache["ibeam"] = self._render_ibeam_cursor()
        self._cursors_cache["size_hor"] = self._render_size_hor_cursor()
        self._cursors_cache["size_ver"] = self._render_size_ver_cursor()
        self._cursors_cache["size_fdiag"] = self._render_size_fdiag_cursor()
        self._cursors_cache["size_bdiag"] = self._render_size_bdiag_cursor()
        self._cursors_cache["size_all"] = self._render_size_all_cursor()
        self._cursors_cache["move"] = self._cursors_cache["size_all"]
        self._cursors_cache["busy"] = self._render_busy_frame(0)
        self._cursors_cache["wait"] = self._cursors_cache["busy"]
        self._cursors_cache["forbidden"] = self._render_forbidden_cursor()
        self._cursors_cache["not_allowed"] = self._cursors_cache["forbidden"]
        self._cursors_cache["cross"] = self._render_cross_cursor()
        self._cursors_cache["openhand"] = self._render_openhand_cursor()
        self._cursors_cache["closedhand"] = self._render_closedhand_cursor()
        # Eksik standart imleçler: tüm temalara uyarlanmış vektör karşılıklar
        self._cursors_cache["blank"] = self._render_blank_cursor()
        self._cursors_cache["split_h"] = self._render_split_h_cursor()
        self._cursors_cache["split_v"] = self._render_split_v_cursor()
        self._cursors_cache["split_hor"] = self._cursors_cache["split_h"]
        self._cursors_cache["split_ver"] = self._cursors_cache["split_v"]
        self._cursors_cache["whatsthis"] = self._render_whatsthis_cursor()
        self._cursors_cache["whats_this"] = self._cursors_cache["whatsthis"]
        self._cursors_cache["drag_copy"] = self._render_drag_copy_cursor()
        self._cursors_cache["drag_move"] = self._render_drag_move_cursor()
        self._cursors_cache["drag_link"] = self._render_drag_link_cursor()

        # 2. Pre-render 36 Launching Animation Frames
        for i in range(self.NUM_FRAMES):
            angle = (360.0 / self.NUM_FRAMES) * i
            self._frames_cache.append(self._render_launch_frame(angle))

    def _get_theme_colors(self):
        if self._theme == CursorThemeType.VITRE_LIGHT:
            # Vitre Açık Aero - Koyusundaki gibi mavi kenarlıklı açık işaretçi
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
                "core": QColor("#ffffff"),
            }
        elif self._theme == CursorThemeType.VITRE_WHITE_GLASS:
            # Vitre Beyaz Cam - İnce kenarlık (1-2px) ve pencerelerdeki gibi cam bulanıklı arkaplan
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
                "core": QColor("#ffffff"),
            }
        elif self._theme == CursorThemeType.VITRE_BLACK_GLASS:
            # Vitre Siyah Cam - İnce kenarlık (1-2px) ve pencerelerdeki gibi cam bulanıklı arkaplan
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
                "core": QColor("#1e293b"),
            }
        else:
            # Vitre Koyu Aero (Varsayılan) - Mavi neon kenarlıklı koyu işaretçi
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
                "core": QColor("#0f172a"),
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

        bw = cols.get("border_width", 1.4)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(path)

        painter.end()
        return QCursor(pix, 2, 2)

    def _render_pointer_cursor(self) -> QCursor:
        """Renders modern aerodynamic pointing hand cursor."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)

        cols = self._get_theme_colors()
        scale = s / 28.0

        path = QPainterPath()
        # Tip of pointing index finger
        path.moveTo(6 * scale, 1 * scale)
        # Right edge of index finger
        path.lineTo(8.5 * scale, 3.5 * scale)
        path.lineTo(8.5 * scale, 10 * scale)
        # Middle finger knuckle & curl
        path.lineTo(12 * scale, 10 * scale)
        path.lineTo(12 * scale, 13 * scale)
        # Ring finger knuckle & curl
        path.lineTo(15 * scale, 13 * scale)
        path.lineTo(15 * scale, 16 * scale)
        # Pinky finger knuckle & outer right edge of hand
        path.lineTo(18 * scale, 16 * scale)
        path.lineTo(18 * scale, 22.5 * scale)
        # Bottom of wrist
        path.lineTo(6 * scale, 22.5 * scale)
        # Base of thumb & left side
        path.lineTo(2.5 * scale, 17 * scale)
        path.lineTo(2.5 * scale, 13 * scale)
        path.lineTo(4.5 * scale, 12 * scale)
        # Left edge of index finger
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
        """Renders text selection I-beam cursor."""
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

        core_col = cols.get("core", cols["body_start"])
        painter.setPen(QPen(core_col, 1.5 * scale))
        painter.drawLine(int(8 * scale), int(4 * scale), int(16 * scale), int(4 * scale))
        painter.drawLine(int(12 * scale), int(4 * scale), int(12 * scale), int(24 * scale))
        painter.drawLine(int(8 * scale), int(24 * scale), int(16 * scale), int(24 * scale))

        painter.end()
        return QCursor(pix, int(12 * scale), int(14 * scale))

    def _render_size_hor_cursor(self) -> QCursor:
        """Renders horizontal resize double arrow cursor (⟷)."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        path = QPainterPath()
        path.moveTo(cx - 12 * scale, cy)
        path.lineTo(cx - 6 * scale, cy - 5 * scale)
        path.lineTo(cx - 6 * scale, cy - 2 * scale)
        path.lineTo(cx + 6 * scale, cy - 2 * scale)
        path.lineTo(cx + 6 * scale, cy - 5 * scale)
        path.lineTo(cx + 12 * scale, cy)
        path.lineTo(cx + 6 * scale, cy + 5 * scale)
        path.lineTo(cx + 6 * scale, cy + 2 * scale)
        path.lineTo(cx - 6 * scale, cy + 2 * scale)
        path.lineTo(cx - 6 * scale, cy + 5 * scale)
        path.closeSubpath()

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.0, 1.5)
        painter.fillPath(shadow_path, cols["shadow"])

        bw = cols.get("border_width", 1.3)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(cols["body_start"]))
        painter.drawPath(path)

        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_size_ver_cursor(self) -> QCursor:
        """Renders vertical resize double arrow cursor (↕)."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        path = QPainterPath()
        path.moveTo(cx, cy - 12 * scale)
        path.lineTo(cx - 5 * scale, cy - 6 * scale)
        path.lineTo(cx - 2 * scale, cy - 6 * scale)
        path.lineTo(cx - 2 * scale, cy + 6 * scale)
        path.lineTo(cx - 5 * scale, cy + 6 * scale)
        path.lineTo(cx, cy + 12 * scale)
        path.lineTo(cx + 5 * scale, cy + 6 * scale)
        path.lineTo(cx + 2 * scale, cy + 6 * scale)
        path.lineTo(cx + 2 * scale, cy - 6 * scale)
        path.lineTo(cx + 5 * scale, cy - 6 * scale)
        path.closeSubpath()

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.0, 1.5)
        painter.fillPath(shadow_path, cols["shadow"])

        bw = cols.get("border_width", 1.3)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(cols["body_start"]))
        painter.drawPath(path)

        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_size_fdiag_cursor(self) -> QCursor:
        """Renders diagonal resize cursor Top-Left to Bottom-Right (↖↘)."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(45)  # Rotates to Top-Left / Bottom-Right (↖↘)

        path = QPainterPath()
        path.moveTo(-12 * scale, 0)
        path.lineTo(-6 * scale, -5 * scale)
        path.lineTo(-6 * scale, -2 * scale)
        path.lineTo(6 * scale, -2 * scale)
        path.lineTo(6 * scale, -5 * scale)
        path.lineTo(12 * scale, 0)
        path.lineTo(6 * scale, 5 * scale)
        path.lineTo(6 * scale, 2 * scale)
        path.lineTo(-6 * scale, 2 * scale)
        path.lineTo(-6 * scale, 5 * scale)
        path.closeSubpath()

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.0, 1.5)
        painter.fillPath(shadow_path, cols["shadow"])

        bw = cols.get("border_width", 1.3)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(cols["body_start"]))
        painter.drawPath(path)

        painter.restore()
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_size_bdiag_cursor(self) -> QCursor:
        """Renders diagonal resize cursor Top-Right to Bottom-Left (↗↙)."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-45)  # Rotates to Top-Right / Bottom-Left (↗↙)

        path = QPainterPath()
        path.moveTo(-12 * scale, 0)
        path.lineTo(-6 * scale, -5 * scale)
        path.lineTo(-6 * scale, -2 * scale)
        path.lineTo(6 * scale, -2 * scale)
        path.lineTo(6 * scale, -5 * scale)
        path.lineTo(12 * scale, 0)
        path.lineTo(6 * scale, 5 * scale)
        path.lineTo(6 * scale, 2 * scale)
        path.lineTo(-6 * scale, 2 * scale)
        path.lineTo(-6 * scale, 5 * scale)
        path.closeSubpath()

        shadow_path = QPainterPath(path)
        shadow_path.translate(1.0, 1.5)
        painter.fillPath(shadow_path, cols["shadow"])

        bw = cols.get("border_width", 1.3)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(cols["body_start"]))
        painter.drawPath(path)

        painter.restore()
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_size_all_cursor(self) -> QCursor:
        """Renders 4-way move cursor (+) unified plus with arrowheads, theme-adapted."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0
        bw = cols.get("border_width", 1.3)

        # Birleşik artı (+) gövde: yatay + dikey şerit, tek path olarak
        arm_len = 12.5 * scale
        arm_w = 3.4 * scale
        head_len = 5.2 * scale
        head_w = 9.0 * scale

        plus_path = QPainterPath()
        # Dikey kol (üst ok başı hariç gövde)
        plus_path.moveTo(cx - arm_w / 2, cy - arm_len + head_len)
        plus_path.lineTo(cx - arm_w / 2, cy + arm_len - head_len)
        plus_path.lineTo(cx + arm_w / 2, cy + arm_len - head_len)
        plus_path.lineTo(cx + arm_w / 2, cy - arm_len + head_len)
        plus_path.closeSubpath()
        # Yatay kol
        h_path = QPainterPath()
        h_path.moveTo(cx - arm_len + head_len, cy - arm_w / 2)
        h_path.lineTo(cx + arm_len - head_len, cy - arm_w / 2)
        h_path.lineTo(cx + arm_len - head_len, cy + arm_w / 2)
        h_path.lineTo(cx - arm_len + head_len, cy + arm_w / 2)
        h_path.closeSubpath()
        plus_path = plus_path.united(h_path)

        # 4 yön ok başları (üst/alt/sol/sağ üçgenler)
        heads = QPainterPath()
        # Üst
        t = QPainterPath()
        t.moveTo(cx, cy - arm_len)
        t.lineTo(cx - head_w / 2, cy - arm_len + head_len)
        t.lineTo(cx + head_w / 2, cy - arm_len + head_len)
        t.closeSubpath()
        heads = heads.united(t)
        # Alt
        t = QPainterPath()
        t.moveTo(cx, cy + arm_len)
        t.lineTo(cx - head_w / 2, cy + arm_len - head_len)
        t.lineTo(cx + head_w / 2, cy + arm_len - head_len)
        t.closeSubpath()
        heads = heads.united(t)
        # Sol
        t = QPainterPath()
        t.moveTo(cx - arm_len, cy)
        t.lineTo(cx - arm_len + head_len, cy - head_w / 2)
        t.lineTo(cx - arm_len + head_len, cy + head_w / 2)
        t.closeSubpath()
        heads = heads.united(t)
        # Sağ
        t = QPainterPath()
        t.moveTo(cx + arm_len, cy)
        t.lineTo(cx + arm_len - head_len, cy - head_w / 2)
        t.lineTo(cx + arm_len - head_len, cy + head_w / 2)
        t.closeSubpath()
        heads = heads.united(t)

        full_path = plus_path.united(heads)

        shadow_path = QPainterPath(full_path)
        shadow_path.translate(1.0, 1.5)
        painter.fillPath(shadow_path, cols["shadow"])

        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(cols["body_start"]))
        painter.drawPath(full_path)

        # Merkez vurgu noktası (tema accent)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(cols["accent"]))
        painter.drawEllipse(QPoint(int(cx), int(cy)), max(2, int(2.2 * scale)), max(2, int(2.2 * scale)))

        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_forbidden_cursor(self) -> QCursor:
        """Renders forbidden / not allowed cursor (⊘)."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        r = 10 * scale
        painter.setPen(QPen(cols["shadow"], 3.0 * scale))
        painter.drawEllipse(QPoint(int(cx + 1), int(cy + 1.5)), int(r), int(r))

        painter.setPen(QPen(QColor("#ef4444"), 2.6 * scale))
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(r), int(r))
        d = r * 0.707
        painter.drawLine(int(cx - d), int(cy - d), int(cx + d), int(cy + d))

        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_cross_cursor(self) -> QCursor:
        """Renders precision crosshair cursor (✛)."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        painter.setPen(QPen(cols["border"], 3.0 * scale))
        painter.drawLine(int(cx - 10 * scale), int(cy), int(cx - 3 * scale), int(cy))
        painter.drawLine(int(cx + 3 * scale), int(cy), int(cx + 10 * scale), int(cy))
        painter.drawLine(int(cx), int(cy - 10 * scale), int(cx), int(cy - 3 * scale))
        painter.drawLine(int(cx), int(cy + 3 * scale), int(cx), int(cy + 10 * scale))

        core_col = cols.get("core", cols["body_start"])
        painter.setPen(QPen(core_col, 1.6 * scale))
        painter.drawLine(int(cx - 10 * scale), int(cy), int(cx - 3 * scale), int(cy))
        painter.drawLine(int(cx + 3 * scale), int(cy), int(cx + 10 * scale), int(cy))
        painter.drawLine(int(cx), int(cy - 10 * scale), int(cx), int(cy - 3 * scale))
        painter.drawLine(int(cx), int(cy + 3 * scale), int(cx), int(cy + 10 * scale))

        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_openhand_cursor(self) -> QCursor:
        """Renders improved open-hand (taşıma/sürükleme öncesi) cursor, theme-adapted."""
        s = self._size
        canvas_size = int(s * 1.6)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)

        cols = self._get_theme_colors()
        scale = s / 28.0
        bw = cols.get("border_width", 1.4)
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        # Avuç + 4 parmak + başparmak: canvas içine sığan dengeli el formu
        # Ölçüler canvas merkezine göre normalize edildi (taşma yok)
        w = 20 * scale
        h = 24 * scale
        x0, y0 = cx - w / 2, cy - h / 2 + 1 * scale

        base_path = QPainterPath()
        # Başparmak (sol)
        base_path.moveTo(x0 + 1 * scale, y0 + 16 * scale)
        base_path.cubicTo(x0 - 1 * scale, y0 + 13 * scale,
                          x0 - 0.5 * scale, y0 + 10 * scale,
                          x0 + 2 * scale, y0 + 9 * scale)
        base_path.lineTo(x0 + 5 * scale, y0 + 11.5 * scale)
        # İşaret parmağı
        base_path.lineTo(x0 + 5.2 * scale, y0 + 3.5 * scale)
        base_path.cubicTo(x0 + 5.2 * scale, y0 + 1.2 * scale,
                          x0 + 8.2 * scale, y0 + 1.2 * scale,
                          x0 + 8.2 * scale, y0 + 3.8 * scale)
        base_path.lineTo(x0 + 8.4 * scale, y0 + 9.5 * scale)
        # Orta parmak (en uzun)
        base_path.lineTo(x0 + 9.6 * scale, y0 + 1.0 * scale)
        base_path.cubicTo(x0 + 9.8 * scale, y0 - 1.2 * scale,
                          x0 + 12.8 * scale, y0 - 1.2 * scale,
                          x0 + 12.8 * scale, y0 + 1.2 * scale)
        base_path.lineTo(x0 + 12.6 * scale, y0 + 9.5 * scale)
        # Yüzük parmağı
        base_path.lineTo(x0 + 13.8 * scale, y0 + 2.5 * scale)
        base_path.cubicTo(x0 + 14.0 * scale, y0 + 0.5 * scale,
                          x0 + 17.0 * scale, y0 + 0.5 * scale,
                          x0 + 16.8 * scale, y0 + 3.0 * scale)
        base_path.lineTo(x0 + 16.4 * scale, y0 + 10.5 * scale)
        # Serçe parmak (kısa, sağa yatık)
        base_path.lineTo(x0 + 17.6 * scale, y0 + 6.0 * scale)
        base_path.cubicTo(x0 + 17.8 * scale, y0 + 4.2 * scale,
                          x0 + 20.4 * scale, y0 + 4.5 * scale,
                          x0 + 20.0 * scale, y0 + 6.8 * scale)
        base_path.lineTo(x0 + 18.8 * scale, y0 + 14 * scale)
        base_path.cubicTo(x0 + 18.2 * scale, y0 + 19 * scale,
                          x0 + 15.0 * scale, y0 + 22 * scale,
                          x0 + 10.0 * scale, y0 + 22 * scale)
        base_path.lineTo(x0 + 4.5 * scale, y0 + 21.5 * scale)
        base_path.cubicTo(x0 + 1.5 * scale, y0 + 20.5 * scale,
                          x0 + 0.5 * scale, y0 + 18.5 * scale,
                          x0 + 1 * scale, y0 + 16 * scale)
        base_path.closeSubpath()

        sh = QPainterPath(base_path)
        sh.translate(1.5, 2.0)
        painter.fillPath(sh, cols["shadow"])

        grad = QLinearGradient(x0, y0, x0 + w, y0 + h)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        painter.setPen(QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(QBrush(grad))
        painter.drawPath(base_path)

        # Parmak ayrım çizgileri (iç detay, tema kenarlığı ile)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(cols["border"], max(0.8, (bw - 0.3) * scale), Qt.SolidLine, Qt.RoundCap))
        for fx in (x0 + 8.4 * scale, x0 + 12.6 * scale, x0 + 16.4 * scale):
            seg = QPainterPath()
            seg.moveTo(fx, y0 + 9.5 * scale)
            seg.lineTo(fx - 0.2 * scale, y0 + 13.5 * scale)
            painter.drawPath(seg)
        # Avuç içi yön çizgisi (sürükleme hissi)
        palm = QPainterPath()
        palm.moveTo(x0 + 6 * scale, y0 + 17.5 * scale)
        palm.cubicTo(x0 + 9 * scale, y0 + 19 * scale,
                     x0 + 12 * scale, y0 + 19 * scale,
                     x0 + 15 * scale, y0 + 17.5 * scale)
        painter.drawPath(palm)

        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_closedhand_cursor(self) -> QCursor:
        """Renders improved closed grabbing hand (sol tuş basılı sürükleme), theme-adapted."""
        s = self._size
        canvas_size = int(s * 1.6)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)

        cols = self._get_theme_colors()
        scale = s / 28.0
        bw = cols.get("border_width", 1.4)
        cx, cy = canvas_size / 2.0, canvas_size / 2.0

        w = 20 * scale
        h = 21 * scale
        x0, y0 = cx - w / 2, cy - h / 2 + 2 * scale

        # Yumruk formu: üstte 4 boğum kubbesi, altta sarılı başparmak
        base_path = QPainterPath()
        base_path.moveTo(x0 + 2 * scale, y0 + 18 * scale)
        base_path.cubicTo(x0 - 0.5 * scale, y0 + 15 * scale,
                          x0 - 0.5 * scale, y0 + 11 * scale,
                          x0 + 2.5 * scale, y0 + 9.5 * scale)
        # 4 boğum (üst yaylar)
        for i, bx in enumerate([3.2, 7.0, 10.8, 14.2]):
            bx_abs = x0 + bx * scale
            bw_seg = 3.6 * scale
            base_path.cubicTo(bx_abs - 0.5 * scale, y0 + 5.5 * scale,
                              bx_abs, y0 + 4.2 * scale,
                              bx_abs + bw_seg / 2, y0 + 4.2 * scale)
            base_path.cubicTo(bx_abs + bw_seg, y0 + 4.2 * scale,
                              bx_abs + bw_seg + 0.3 * scale, y0 + 5.8 * scale,
                              bx_abs + bw_seg - 0.2 * scale, y0 + 8.0 * scale)
        base_path.lineTo(x0 + 19 * scale, y0 + 10 * scale)
        base_path.cubicTo(x0 + 20.5 * scale, y0 + 12 * scale,
                          x0 + 19.5 * scale, y0 + 16 * scale,
                          x0 + 16.5 * scale, y0 + 18.5 * scale)
        base_path.cubicTo(x0 + 13.5 * scale, y0 + 20.5 * scale,
                          x0 + 6.0 * scale, y0 + 20.5 * scale,
                          x0 + 2 * scale, y0 + 18 * scale)
        base_path.closeSubpath()

        sh = QPainterPath(base_path)
        sh.translate(1.5, 2.0)
        painter.fillPath(sh, cols["shadow"])

        grad = QLinearGradient(x0, y0, x0 + w, y0 + h)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])

        painter.setPen(QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(QBrush(grad))
        painter.drawPath(base_path)

        # Boğum ayrımları + sarılı başparmak çizgisi
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(cols["border"], max(0.8, (bw - 0.3) * scale), Qt.SolidLine, Qt.RoundCap))
        for bx in [6.6, 10.4, 14.0]:
            seg = QPainterPath()
            seg.moveTo(x0 + bx * scale, y0 + 5.2 * scale)
            seg.lineTo(x0 + (bx - 0.3) * scale, y0 + 11.5 * scale)
            painter.drawPath(seg)
        thumb = QPainterPath()
        thumb.moveTo(x0 + 2.5 * scale, y0 + 9.5 * scale)
        thumb.cubicTo(x0 + 6 * scale, y0 + 11.5 * scale,
                      x0 + 10 * scale, y0 + 12.5 * scale,
                      x0 + 14 * scale, y0 + 12.0 * scale)
        painter.drawPath(thumb)
        # Kavrama vurgusu: alt yay
        grip = QPainterPath()
        grip.moveTo(x0 + 5 * scale, y0 + 16.5 * scale)
        grip.cubicTo(x0 + 9 * scale, y0 + 18.0 * scale,
                     x0 + 12 * scale, y0 + 18.0 * scale,
                     x0 + 15.5 * scale, y0 + 16.0 * scale)
        painter.setPen(QPen(cols["accent"], max(1.0, 1.1 * scale), Qt.SolidLine, Qt.RoundCap))
        painter.drawPath(grip)

        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_uparrow_cursor(self) -> QCursor:
        """Renders UpArrow cursor (ince yukarı ok), theme-adapted."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0
        path = QPainterPath()
        path.moveTo(cx, cy - 11 * scale)
        path.lineTo(cx - 5 * scale, cy - 5 * scale)
        path.lineTo(cx - 2 * scale, cy - 5 * scale)
        path.lineTo(cx - 2 * scale, cy + 11 * scale)
        path.lineTo(cx + 2 * scale, cy + 11 * scale)
        path.lineTo(cx + 2 * scale, cy - 5 * scale)
        path.lineTo(cx + 5 * scale, cy - 5 * scale)
        path.closeSubpath()
        sh = QPainterPath(path)
        sh.translate(1.0, 1.5)
        painter.fillPath(sh, cols["shadow"])
        bw = cols.get("border_width", 1.3)
        painter.setPen(QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(QBrush(cols["body_start"]))
        painter.drawPath(path)
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_blank_cursor(self) -> QCursor:
        """Fully transparent cursor for BlankCursor."""
        pix = QPixmap(8, 8)
        pix.fill(Qt.transparent)
        return QCursor(pix, 0, 0)

    def _render_split_h_cursor(self) -> QCursor:
        """Horizontal split resize (çift ok + orta çizgi), theme-adapted."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0
        bw = cols.get("border_width", 1.3)
        # Orta ayırıcı çizgi
        painter.setPen(QPen(cols["border"], max(1.2, 1.6 * scale), Qt.DashLine, Qt.RoundCap))
        painter.drawLine(int(cx), int(cy - 12 * scale), int(cx), int(cy + 12 * scale))
        for sign in (-1, 1):
            t = QPainterPath()
            t.moveTo(cx + sign * 11 * scale, cy)
            t.lineTo(cx + sign * 5 * scale, cy - 4.5 * scale)
            t.lineTo(cx + sign * 5 * scale, cy + 4.5 * scale)
            t.closeSubpath()
            sh = QPainterPath(t)
            sh.translate(1.0, 1.0)
            painter.fillPath(sh, cols["shadow"])
            painter.setPen(QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(QBrush(cols["body_start"]))
            painter.drawPath(t)
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _render_split_v_cursor(self) -> QCursor:
        """Vertical split resize, theme-adapted."""
        s = self._size
        canvas_size = int(s * 1.5)
        pix = QPixmap(canvas_size, canvas_size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = s / 28.0
        cols = self._get_theme_colors()
        cx, cy = canvas_size / 2.0, canvas_size / 2.0
        bw = cols.get("border_width", 1.3)
        painter.setPen(QPen(cols["border"], max(1.2, 1.6 * scale), Qt.DashLine, Qt.RoundCap))
        painter.drawLine(int(cx - 12 * scale), int(cy), int(cx + 12 * scale), int(cy))
        for sign in (-1, 1):
            t = QPainterPath()
            t.moveTo(cx, cy + sign * 11 * scale)
            t.lineTo(cx - 4.5 * scale, cy + sign * 5 * scale)
            t.lineTo(cx + 4.5 * scale, cy + sign * 5 * scale)
            t.closeSubpath()
            sh = QPainterPath(t)
            sh.translate(1.0, 1.0)
            painter.fillPath(sh, cols["shadow"])
            painter.setPen(QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(QBrush(cols["body_start"]))
            painter.drawPath(t)
        painter.end()
        return QCursor(pix, int(cx), int(cy))

    def _badge_circle(self, painter, cx, cy, r, cols):
        painter.setPen(QPen(cols["border"], max(1.0, 1.2 * (self._size / 28.0))))
        grad = QLinearGradient(cx - r, cy - r, cx + r, cy + r)
        grad.setColorAt(0.0, cols["body_start"])
        grad.setColorAt(1.0, cols["body_end"])
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(r), int(r))

    def _render_whatsthis_cursor(self) -> QCursor:
        """Arrow + '?' badge (WhatsThis), theme-adapted."""
        base = self._render_arrow_cursor()
        s = self._size
        scale = s / 28.0
        cols = self._get_theme_colors()
        pm = base.pixmap().copy()
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = pm.width() - 11 * scale, pm.height() - 11 * scale
        r = 8 * scale
        self._badge_circle(painter, cx, cy, r, cols)
        painter.setPen(QPen(cols["accent"], max(1.4, 2.0 * scale), Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        painter.drawText(int(cx - r), int(cy - r), int(2 * r), int(2 * r), Qt.AlignCenter, "?")
        painter.end()
        return QCursor(pm, 2, 2)

    def _render_drag_copy_cursor(self) -> QCursor:
        """Arrow + '+' badge (DragCopy), theme-adapted."""
        base = self._render_arrow_cursor()
        scale = self._size / 28.0
        cols = self._get_theme_colors()
        pm = base.pixmap().copy()
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = pm.width() - 11 * scale, pm.height() - 11 * scale
        r = 8 * scale
        self._badge_circle(painter, cx, cy, r, cols)
        painter.setPen(QPen(cols["accent"], max(1.4, 2.0 * scale), Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(int(cx - 3.5 * scale), int(cy), int(cx + 3.5 * scale), int(cy))
        painter.drawLine(int(cx), int(cy - 3.5 * scale), int(cx), int(cy + 3.5 * scale))
        painter.end()
        return QCursor(pm, 2, 2)

    def _render_drag_move_cursor(self) -> QCursor:
        """Arrow + 4-way mini badge (DragMove), theme-adapted."""
        base = self._render_arrow_cursor()
        scale = self._size / 28.0
        cols = self._get_theme_colors()
        pm = base.pixmap().copy()
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = pm.width() - 11 * scale, pm.height() - 11 * scale
        r = 8 * scale
        self._badge_circle(painter, cx, cy, r, cols)
        painter.setPen(QPen(cols["accent"], max(1.2, 1.6 * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(int(cx - 4 * scale), int(cy), int(cx + 4 * scale), int(cy))
        painter.drawLine(int(cx), int(cy - 4 * scale), int(cx), int(cy + 4 * scale))
        for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4)):
            painter.drawPoint(int(cx + dx * scale), int(cy + dy * scale))
        painter.end()
        return QCursor(pm, 2, 2)

    def _render_drag_link_cursor(self) -> QCursor:
        """Arrow + link badge (DragLink), theme-adapted."""
        base = self._render_arrow_cursor()
        scale = self._size / 28.0
        cols = self._get_theme_colors()
        pm = base.pixmap().copy()
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = pm.width() - 11 * scale, pm.height() - 11 * scale
        r = 8 * scale
        self._badge_circle(painter, cx, cy, r, cols)
        painter.setPen(QPen(cols["accent"], max(1.2, 1.6 * scale), Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QRectF(cx - 4.5 * scale, cy - 2.5 * scale, 5 * scale, 5 * scale))
        painter.drawEllipse(QRectF(cx - 0.5 * scale, cy - 2.5 * scale, 5 * scale, 5 * scale))
        painter.end()
        return QCursor(pm, 2, 2)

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

        bw = cols.get("border_width", 1.4)
        pen = QPen(cols["border"], max(1.0, bw * scale), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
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
    # Universal Cursor Shape Access & Application
    # ----------------------------------------------------------------------- #
    def cursor(self, shape_or_name: Union[Qt.CursorShape, str] = "arrow") -> QCursor:
        """
        Returns the themed vector QCursor for any Qt.CursorShape or string name.
        Supports: arrow, uparrow, pointer/hand, ibeam, size_hor/ver/fdiag/bdiag/all,
        split_h/v, blank, whatsthis, drag_copy/move/link, busy/wait, forbidden,
        cross, openhand, closedhand.
        """
        self._ensure_cache()
        if QApplication.instance() is None:
            if isinstance(shape_or_name, Qt.CursorShape):
                return QCursor(shape_or_name)
            return QCursor(Qt.CursorShape.ArrowCursor)

        if isinstance(shape_or_name, str):
            name = shape_or_name.lower().replace("-", "_")
            aliases = {
                "drag_scroll": "closedhand",
                "drag": "drag_move",
                "grab": "openhand",
                "grabbing": "closedhand",
                "open_hand": "openhand",
                "closed_hand": "closedhand",
                "uparrow": "uparrow",
                "up_arrow": "uparrow",
                "whats_this": "whatsthis",
                "whats-this": "whatsthis",
                "split_hor": "split_h",
                "split_ver": "split_v",
                "splith": "split_h",
                "splitv": "split_v",
                "copy": "drag_copy",
                "link": "drag_link",
                "moves": "drag_move",
            }
            name = aliases.get(name, name)
            if name in self._cursors_cache:
                return self._cursors_cache[name]
        elif isinstance(shape_or_name, Qt.CursorShape):
            mapping = {
                Qt.CursorShape.ArrowCursor: "arrow",
                Qt.CursorShape.UpArrowCursor: "uparrow",
                Qt.CursorShape.PointingHandCursor: "pointer",
                Qt.CursorShape.IBeamCursor: "ibeam",
                Qt.CursorShape.WaitCursor: "busy",
                Qt.CursorShape.BusyCursor: "launch",
                Qt.CursorShape.ForbiddenCursor: "forbidden",
                Qt.CursorShape.CrossCursor: "cross",
                Qt.CursorShape.SizeHorCursor: "size_hor",
                Qt.CursorShape.SizeVerCursor: "size_ver",
                Qt.CursorShape.SizeFDiagCursor: "size_fdiag",
                Qt.CursorShape.SizeBDiagCursor: "size_bdiag",
                Qt.CursorShape.SizeAllCursor: "size_all",
                Qt.CursorShape.OpenHandCursor: "openhand",
                Qt.CursorShape.ClosedHandCursor: "closedhand",
                Qt.CursorShape.BlankCursor: "blank",
                Qt.CursorShape.SplitVCursor: "split_v",
                Qt.CursorShape.SplitHCursor: "split_h",
                Qt.CursorShape.WhatsThisCursor: "whatsthis",
                Qt.CursorShape.DragCopyCursor: "drag_copy",
                Qt.CursorShape.DragMoveCursor: "drag_move",
                Qt.CursorShape.DragLinkCursor: "drag_link",
            }
            key = mapping.get(shape_or_name, "arrow")
            if key == "launch" and self._frames_cache:
                return self._frames_cache[0]
            if key in self._cursors_cache:
                return self._cursors_cache[key]

        if QApplication.instance() is not None and not getattr(self, "_filter_installed", False):
            self.install_global_cursor_filter()

        return self._cursors_cache.get("arrow", self._render_arrow_cursor())

    def is_resize_cursor(self, cur: Optional[QCursor]) -> bool:
        """Determines whether a given QCursor represents a resize cursor."""
        if cur is None:
            return False
        shape = cur.shape()
        if shape in (
            Qt.CursorShape.SizeHorCursor, Qt.CursorShape.SizeVerCursor,
            Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeBDiagCursor,
            Qt.CursorShape.SizeAllCursor, Qt.CursorShape.SplitVCursor,
            Qt.CursorShape.SplitHCursor
        ):
            return True
        # Check against cached custom resize cursors by pixmap cacheKey
        for name in ("size_hor", "size_ver", "size_fdiag", "size_bdiag", "size_all",
                     "split_h", "split_v", "drag_move"):
            cached = self._cursors_cache.get(name)
            if cached is not None:
                if cur == cached or (not cur.pixmap().isNull() and cur.pixmap().cacheKey() == cached.pixmap().cacheKey()):
                    return True
        return False

    def refresh_all_cursors(self):
        """Immediately refreshes cursors across all windows, top-levels, containers, and the hovered widget."""
        app = QApplication.instance()
        if app is None:
            return

        arrow_cur = self.cursor("arrow")

        # 1. Update all top-level windows
        for top_win in app.topLevelWidgets():
            try:
                top_win.setProperty("_vitre_cursor_name", "arrow")
                top_win.setCursor(arrow_cur)
            except Exception:
                pass

        # 2. Update widgets across the entire application hierarchy
        from PySide6.QtWidgets import (
            QAbstractButton, QComboBox, QLineEdit, QTextEdit, QPlainTextEdit,
            QScrollBar, QSlider, QMenu
        )

        for widget in app.allWidgets():
            try:
                # Top-level window containers, settings frames & main glass views:
                # Always ensure themed arrow cursor
                if (
                    widget.isWindow()
                    or hasattr(widget, "window_state")
                    or hasattr(widget, "app_id")
                    or widget.objectName() in (
                        "windowContainer", "settingsWindow", "glassCentralWidget",
                        "settingsContentWidget", "desktop_shortcuts_layer"
                    )
                ):
                    widget.setProperty("_vitre_cursor_name", "arrow")
                    widget.setCursor(arrow_cur)

                if widget.testAttribute(Qt.WidgetAttribute.WA_SetCursor):
                    role = widget.property("_vitre_cursor_name")
                    cur = widget.cursor()
                    shape = cur.shape()

                    if not role:
                        if shape in (Qt.CursorShape.BitmapCursor, Qt.CursorShape.CustomCursor):
                            pm = cur.pixmap()
                            if not pm.isNull() and pm.cacheKey() in getattr(self, "_previous_cache_keys", {}):
                                role = self._previous_cache_keys[pm.cacheKey()]
                            elif isinstance(widget, (QAbstractButton, QComboBox)):
                                role = "pointer"
                            elif isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit)):
                                role = "ibeam"
                            else:
                                role = "arrow"
                        elif shape == Qt.CursorShape.ArrowCursor:
                            role = "arrow"
                        elif shape == Qt.CursorShape.UpArrowCursor:
                            role = "uparrow"
                        elif shape == Qt.CursorShape.BlankCursor:
                            role = "blank"
                        elif shape == Qt.CursorShape.SplitHCursor:
                            role = "split_h"
                        elif shape == Qt.CursorShape.SplitVCursor:
                            role = "split_v"
                        elif shape == Qt.CursorShape.WhatsThisCursor:
                            role = "whatsthis"
                        elif shape == Qt.CursorShape.DragCopyCursor:
                            role = "drag_copy"
                        elif shape == Qt.CursorShape.DragMoveCursor:
                            role = "drag_move"
                        elif shape == Qt.CursorShape.DragLinkCursor:
                            role = "drag_link"
                        elif shape == Qt.CursorShape.PointingHandCursor or isinstance(widget, (QAbstractButton, QComboBox)):
                            role = "pointer"
                        elif shape == Qt.CursorShape.IBeamCursor or isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit)):
                            role = "ibeam"
                        elif shape == Qt.CursorShape.OpenHandCursor:
                            role = "openhand"
                        elif shape == Qt.CursorShape.ClosedHandCursor:
                            role = "closedhand"
                        elif shape == Qt.CursorShape.SizeHorCursor:
                            role = "size_hor"
                        elif shape == Qt.CursorShape.SizeVerCursor:
                            role = "size_ver"
                        elif shape == Qt.CursorShape.SizeFDiagCursor:
                            role = "size_fdiag"
                        elif shape == Qt.CursorShape.SizeBDiagCursor:
                            role = "size_bdiag"
                        elif shape == Qt.CursorShape.SizeAllCursor:
                            role = "size_all"
                        elif shape == Qt.CursorShape.ForbiddenCursor:
                            role = "forbidden"
                        elif shape == Qt.CursorShape.CrossCursor:
                            role = "cross"
                        else:
                            role = "arrow"

                    widget.setProperty("_vitre_cursor_name", role)
                    widget.setCursor(self.cursor(role))
            except Exception:
                pass

        # 3. Immediately refresh the cursor on the widget directly under the mouse pointer
        try:
            pos = QCursor.pos()
            hovered = app.widgetAt(pos)
            if hovered is not None:
                role = hovered.property("_vitre_cursor_name")
                if not role:
                    if isinstance(hovered, (QAbstractButton, QComboBox)):
                        role = "pointer"
                    elif isinstance(hovered, (QLineEdit, QTextEdit, QPlainTextEdit)):
                        role = "ibeam"
                    else:
                        role = "arrow"
                hovered.setProperty("_vitre_cursor_name", role)
                hovered.setCursor(self.cursor(role))
        except Exception:
            pass

        # 4. Immediate hardware cursor refresh pulse
        try:
            if app.overrideCursor() is not None:
                if self._is_animating and self._frames_cache:
                    app.changeOverrideCursor(self._frames_cache[self._current_frame_idx])
                else:
                    app.changeOverrideCursor(arrow_cur)
            else:
                active_win = app.activeWindow()
                if active_win is not None:
                    active_win.setCursor(arrow_cur)
                app.setOverrideCursor(arrow_cur)
                app.restoreOverrideCursor()
        except Exception:
            pass

        # 5. Process events so OS/platform plugin immediately applies cursor buffer
        try:
            app.processEvents()
        except Exception:
            pass

    def apply_to_widget(self, widget: QWidget, shape_or_name: Union[Qt.CursorShape, str] = "arrow"):
        """Convenience helper to apply themed vector cursor to any QWidget."""
        if widget is not None:
            name = shape_or_name
            if isinstance(shape_or_name, Qt.CursorShape):
                mapping = {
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
                name = mapping.get(shape_or_name, "arrow")
            widget.setProperty("_vitre_cursor_name", name)
            widget.setCursor(self.cursor(shape_or_name))

    def get_cursor(self, name: str = "arrow") -> QCursor:
        """Alias for backward compatibility."""
        return self.cursor(name)

    def get_preview_pixmap(self, name: str = "arrow", size_px: Optional[int] = None) -> QPixmap:
        """Returns a QPixmap for visual UI cards and previews."""
        old_size = self._size
        if size_px:
            self._size = size_px
            self._generate_cache()

        cur = self.cursor(name)
        pm = cur.pixmap()

        if size_px:
            self._size = old_size
            self._generate_cache()

        return pm

    def install_global_cursor_filter(self, app: Optional[QApplication] = None):
        """Installs the universal cursor event filter on QApplication to theme all widgets."""
        app_inst = app or QApplication.instance()
        if app_inst is not None and not getattr(self, "_filter_installed", False):
            self._cursor_filter = VitreCursorFilter(self)
            app_inst.installEventFilter(self._cursor_filter)
            self._filter_installed = True


class VitreCursorFilter(QObject):
    """
    Global application event filter ensuring all widgets displaying
    standard Qt pointing hand / resize / arrow cursors dynamically use
    the Vitre themed vector cursor representations.
    """
    def __init__(self, service: CursorService):
        super().__init__()
        self.service = service

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if isinstance(watched, QWidget):
            et = event.type()
            from PySide6.QtWidgets import (
                QMenu, QAbstractButton, QComboBox, QLineEdit, QTextEdit, QPlainTextEdit
            )

            # Context menus & popup windows: always enforce Vitre themed arrow cursor
            if isinstance(watched, QMenu) or (watched.windowFlags() & Qt.WindowType.Popup):
                if et in (QEvent.Type.Show, QEvent.Type.Enter, QEvent.Type.HoverEnter, QEvent.Type.MouseMove):
                    watched.setProperty("_vitre_cursor_name", "arrow")
                    watched.setCursor(self.service.cursor("arrow"))
            elif et in (QEvent.Type.Enter, QEvent.Type.HoverEnter, QEvent.Type.Show, QEvent.Type.MouseButtonRelease):
                cur = watched.cursor()
                shape = cur.shape()
                role = watched.property("_vitre_cursor_name")

                # If it already has a recorded role, ensure pixmap is up to date
                if role:
                    expected = self.service.cursor(role)
                    if (
                        cur.pixmap().isNull()
                        or cur.pixmap().cacheKey() != expected.pixmap().cacheKey()
                    ):
                        watched.setCursor(expected)
                    return super().eventFilter(watched, event)

                # Assign role & custom themed cursor
                if shape == Qt.CursorShape.PointingHandCursor or isinstance(watched, (QAbstractButton, QComboBox)):
                    watched.setProperty("_vitre_cursor_name", "pointer")
                    watched.setCursor(self.service.cursor("pointer"))
                elif shape == Qt.CursorShape.IBeamCursor or isinstance(watched, (QLineEdit, QTextEdit, QPlainTextEdit)):
                    watched.setProperty("_vitre_cursor_name", "ibeam")
                    watched.setCursor(self.service.cursor("ibeam"))
                elif shape == Qt.CursorShape.OpenHandCursor:
                    watched.setProperty("_vitre_cursor_name", "openhand")
                    watched.setCursor(self.service.cursor("openhand"))
                elif shape == Qt.CursorShape.ClosedHandCursor:
                    watched.setProperty("_vitre_cursor_name", "closedhand")
                    watched.setCursor(self.service.cursor("closedhand"))
                elif shape == Qt.CursorShape.SizeHorCursor:
                    watched.setProperty("_vitre_cursor_name", "size_hor")
                    watched.setCursor(self.service.cursor("size_hor"))
                elif shape == Qt.CursorShape.SizeVerCursor:
                    watched.setProperty("_vitre_cursor_name", "size_ver")
                    watched.setCursor(self.service.cursor("size_ver"))
                elif shape == Qt.CursorShape.SizeFDiagCursor:
                    watched.setProperty("_vitre_cursor_name", "size_fdiag")
                    watched.setCursor(self.service.cursor("size_fdiag"))
                elif shape == Qt.CursorShape.SizeBDiagCursor:
                    watched.setProperty("_vitre_cursor_name", "size_bdiag")
                    watched.setCursor(self.service.cursor("size_bdiag"))
                elif shape == Qt.CursorShape.SizeAllCursor:
                    watched.setProperty("_vitre_cursor_name", "size_all")
                    watched.setCursor(self.service.cursor("size_all"))
                elif shape == Qt.CursorShape.UpArrowCursor:
                    watched.setProperty("_vitre_cursor_name", "uparrow")
                    watched.setCursor(self.service.cursor("uparrow"))
                elif shape == Qt.CursorShape.BlankCursor:
                    watched.setProperty("_vitre_cursor_name", "blank")
                    watched.setCursor(self.service.cursor("blank"))
                elif shape == Qt.CursorShape.SplitHCursor:
                    watched.setProperty("_vitre_cursor_name", "split_h")
                    watched.setCursor(self.service.cursor("split_h"))
                elif shape == Qt.CursorShape.SplitVCursor:
                    watched.setProperty("_vitre_cursor_name", "split_v")
                    watched.setCursor(self.service.cursor("split_v"))
                elif shape == Qt.CursorShape.WhatsThisCursor:
                    watched.setProperty("_vitre_cursor_name", "whatsthis")
                    watched.setCursor(self.service.cursor("whatsthis"))
                elif shape == Qt.CursorShape.DragCopyCursor:
                    watched.setProperty("_vitre_cursor_name", "drag_copy")
                    watched.setCursor(self.service.cursor("drag_copy"))
                elif shape == Qt.CursorShape.DragMoveCursor:
                    watched.setProperty("_vitre_cursor_name", "drag_move")
                    watched.setCursor(self.service.cursor("drag_move"))
                elif shape == Qt.CursorShape.DragLinkCursor:
                    watched.setProperty("_vitre_cursor_name", "drag_link")
                    watched.setCursor(self.service.cursor("drag_link"))
                elif shape == Qt.CursorShape.ForbiddenCursor:
                    watched.setProperty("_vitre_cursor_name", "forbidden")
                    watched.setCursor(self.service.cursor("forbidden"))
                elif shape == Qt.CursorShape.CrossCursor:
                    watched.setProperty("_vitre_cursor_name", "cross")
                    watched.setCursor(self.service.cursor("cross"))
                elif (
                    shape in (Qt.CursorShape.ArrowCursor,)
                    or watched.isWindow()
                    or hasattr(watched, "window_state")
                    or hasattr(watched, "app_id")
                    or watched.objectName() in (
                        "windowContainer", "settingsWindow", "glassCentralWidget",
                        "settingsContentWidget", "desktop_shortcuts_layer"
                    )
                ):
                    watched.setProperty("_vitre_cursor_name", "arrow")
                    watched.setCursor(self.service.cursor("arrow"))
        return super().eventFilter(watched, event)


# Global singleton instance
cursor_service = CursorService()
