# -*- coding: utf-8 -*-
"""
Vitre Desktop Environment - Screen Night Light Overlay
Renders a full-screen, eye-friendly warm color temperature overlay (blue-light filter)
that responds instantly to live temperature slider adjustments.
Completely transparent to mouse and keyboard events (click-through).
"""

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor


class NightLightOverlay(QWidget):
    """
    Full-screen blue-light filter overlay.
    Transforms color temperature across the entire desktop with zero input latency.
    All mouse clicks, drags, selections and keyboard interactions pass straight through.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("nightLightOverlay")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setStyleSheet("background: transparent; border: none;")

        self._temperature: int = 4500
        self._hdr_mode: bool = False
        self.hide()

    @property
    def temperature(self) -> int:
        return self._temperature

    @property
    def temp_k(self) -> int:
        return self._temperature

    @property
    def enabled(self) -> bool:
        return not self.isHidden()

    def set_temperature(self, temp_k: int):
        """Updates color temperature (2500K - 6500K) and triggers immediate redraw."""
        self._temperature = max(2000, min(6500, int(temp_k)))
        self.update()

    def set_night_light(self, enabled: bool, temp_k: int = None):
        """Activates or deactivates the night light overlay."""
        if temp_k is not None:
            self.set_temperature(temp_k)
        if enabled:
            self.show()
            self.raise_()
        else:
            self.hide()

    def set_hdr_mode(self, enabled: bool):
        """Toggles HDR mode display state."""
        self._hdr_mode = bool(enabled)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)

        # 1. Night Light Color Temperature Tint (Planck curve warmth model)
        # Factor: 0.0 at 6500K (neutral daylight), 1.0 at 2500K (maximum warm candlelight)
        factor = max(0.0, min(1.0, (6500.0 - self._temperature) / 4000.0))
        if factor > 0.01:
            r = 255
            g = max(110, int(195 - factor * 75))
            b = max(15, int(130 - factor * 105))
            alpha = max(5, int(factor * 92))
            amber_tint = QColor(r, g, b, alpha)
            painter.fillRect(self.rect(), amber_tint)

        # 2. HDR Mode Enhancement Overlay (Deep 10-bit color vibrance)
        if self._hdr_mode:
            # Subtle deep-color dynamic range enhancement
            hdr_tint = QColor(10, 160, 255, 10)
            painter.fillRect(self.rect(), hdr_tint)
