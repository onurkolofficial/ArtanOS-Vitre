"""
ArtanOS Desktop Session Boot Splash Screen & Preloader
Displays an animated boot splash with the glowing ArtanOS logo and spinning cyan throbber
during system startup / session initialization before fading into desktop/greeter.
"""

import sys
import math
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QTimer, QTimeLine, Signal, QRectF, QPointF
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPixmap, QImage, QPaintEvent,
    QConicalGradient, QRadialGradient, QPen, QBrush
)

from src.vitre_ui.core.svgicons import SvgIconHelper


class BootSplashScreen(QWidget):
    """
    Fullscreen boot splash screen showing animated ArtanOS logo,
    smooth rotating cyan glow spinner, and status text with fade-out.
    """
    finished = Signal()

    def __init__(self, duration_ms: int = 2500, parent=None):
        super().__init__(parent)
        self.duration_ms = duration_ms
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setAttribute(Qt.WA_DeleteOnClose, True)

        self._angle = 0.0
        self._pulse = 1.0
        self._opacity = 1.0
        self._status_text = "ArtanOS başlatılıyor..."

        # Timer for 60 FPS smooth rotation
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._on_tick)

        # Elapsed timer
        self._elapsed_ms = 0
        self._fade_start_ms = max(500, self.duration_ms - 600)

        # Cache logo
        self._logo_pixmap = self._render_logo_pixmap()

    def _render_logo_pixmap(self) -> QPixmap:
        """Renders high resolution branding logo with glow."""
        w, h = 360, 90
        img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)

        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        # Glow
        icon_x, icon_y, icon_sz = 20, 16, 54
        glow = QRadialGradient(icon_x + icon_sz / 2, icon_y + icon_sz / 2, 40)
        glow.setColorAt(0.0, QColor(56, 189, 248, 120))
        glow.setColorAt(0.7, QColor(56, 189, 248, 30))
        glow.setColorAt(1.0, QColor(56, 189, 248, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(icon_x - 12, icon_y - 12, icon_sz + 24, icon_sz + 24)

        # Icon
        pix = SvgIconHelper.pixmap("artan", "#38bdf8", icon_sz)
        p.drawPixmap(icon_x, icon_y, pix)

        # Text
        font_main = QFont("Inter", 34, QFont.Bold)
        font_main.setStyleStrategy(QFont.PreferAntialias)
        p.setFont(font_main)
        p.setPen(QColor("#ffffff"))
        p.drawText(88, 56, "Artan")
        artan_w = p.fontMetrics().horizontalAdvance("Artan")

        font_sub = QFont("Inter", 34, QFont.Light)
        font_sub.setStyleStrategy(QFont.PreferAntialias)
        p.setFont(font_sub)
        p.setPen(QColor("#38bdf8"))
        p.drawText(88 + artan_w, 56, "OS")

        p.end()
        return QPixmap.fromImage(img)

    def start(self):
        """Shows splash fullscreen and starts animation timer."""
        self.showFullScreen()
        self._timer.start()

    def set_status(self, text: str):
        self._status_text = text
        self.update()

    def _on_tick(self):
        self._elapsed_ms += 16
        self._angle = (self._angle + 6.0) % 360.0

        # Breathing pulse on logo
        t = self._elapsed_ms / 1000.0
        self._pulse = 0.92 + (0.08 * math.sin(t * 3.5))

        # Fade out when reaching duration
        if self._elapsed_ms >= self._fade_start_ms:
            fade_progress = (self._elapsed_ms - self._fade_start_ms) / (self.duration_ms - self._fade_start_ms)
            self._opacity = max(0.0, 1.0 - fade_progress)
            self.setWindowOpacity(self._opacity)

        if self._elapsed_ms >= self.duration_ms:
            self._timer.stop()
            self.finished.emit()
            self.close()

        self.update()

    def paintEvent(self, event: QPaintEvent):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.TextAntialiasing)

        # 1. Pure Solid Black Background (#000000)
        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, QColor(0, 0, 0))

        # 2. Draw Logo Centered
        if self._logo_pixmap and not self._logo_pixmap.isNull():
            lw = int(self._logo_pixmap.width() * self._pulse)
            lh = int(self._logo_pixmap.height() * self._pulse)
            lx = (w - lw) // 2
            ly = (h - lh) // 2 - 50
            painter.drawPixmap(lx, ly, lw, lh, self._logo_pixmap)

        # 3. Draw Cyan Glow Rotating Throbber
        spin_sz = 44
        spin_cx = w / 2.0
        spin_cy = (h / 2.0) + 40
        radius = (spin_sz - 6) / 2.0

        painter.save()
        painter.translate(spin_cx, spin_cy)
        painter.rotate(self._angle)

        gradient = QConicalGradient(0, 0, 0)
        gradient.setColorAt(0.0, QColor(56, 189, 248, 255))
        gradient.setColorAt(0.25, QColor(56, 189, 248, 180))
        gradient.setColorAt(0.65, QColor(56, 189, 248, 40))
        gradient.setColorAt(0.85, QColor(56, 189, 248, 0))
        gradient.setColorAt(1.0, QColor(56, 189, 248, 0))

        pen = QPen(QBrush(gradient), 3.2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        rect = QRectF(-radius, -radius, radius * 2, radius * 2)
        painter.drawArc(rect, 0, 270 * 16)
        painter.restore()

        # 4. Draw Status Text
        if self._status_text:
            painter.setFont(QFont("Inter", 11, QFont.Normal))
            painter.setPen(QColor(148, 163, 184))
            text_rect = QRectF(0, spin_cy + 36, w, 30)
            painter.drawText(text_rect, Qt.AlignCenter, self._status_text)

        painter.end()


def show_splash_standalone(duration_ms: int = 2500):
    app = QApplication.instance() or QApplication(sys.argv)
    splash = BootSplashScreen(duration_ms=duration_ms)
    splash.start()
    if not QApplication.instance():
        sys.exit(app.exec())
    return splash


if __name__ == "__main__":
    show_splash_standalone(3000)
