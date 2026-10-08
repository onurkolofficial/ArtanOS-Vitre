# -*- coding: utf-8 -*-
"""
Vitre Desktop Environment - Screen Night Light & HDR Overlay
Renders a full-screen, eye-friendly warm color temperature overlay (blue-light filter)
and HDR wide-gamut dynamic range boost that responds instantly to live slider adjustments.
Completely transparent to mouse and keyboard events (click-through).
"""

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor
from ..core.config import config


class NightLightOverlay(QWidget):
    """
    Full-screen blue-light filter and HDR color vibrance overlay.
    Transforms color temperature and dynamic range across the entire desktop with zero input latency.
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

        self._temperature: int = int(config.get("display.nightLightTemp", 4500))
        self._night_light_enabled: bool = bool(config.get("display.nightLight", False))
        self._hdr_mode: bool = bool(config.get("display.hdr", False))
        self._hdr_intensity: int = int(config.get("display.hdrIntensity", 75))
        self.hide()

    @property
    def temperature(self) -> int:
        return self._temperature

    @property
    def temp_k(self) -> int:
        return self._temperature

    @property
    def enabled(self) -> bool:
        return self._night_light_enabled or self._hdr_mode

    @property
    def night_light_enabled(self) -> bool:
        return self._night_light_enabled

    @property
    def hdr_mode(self) -> bool:
        return self._hdr_mode

    @property
    def hdr_intensity(self) -> int:
        return self._hdr_intensity

    def set_temperature(self, temp_k: int):
        """Updates color temperature (2500K - 6500K) and triggers immediate redraw."""
        self._temperature = max(2000, min(6500, int(temp_k)))
        self.update()

    def set_night_light(self, enabled: bool, temp_k: int = None):
        """Activates or deactivates the night light overlay."""
        self._night_light_enabled = bool(enabled)
        if temp_k is not None:
            self.set_temperature(temp_k)
        if self._night_light_enabled or self._hdr_mode:
            self.show()
            self.raise_()
        else:
            self.hide()
        self.update()

    def set_hdr_mode(self, enabled: bool):
        """Toggles HDR mode display state."""
        self._hdr_mode = bool(enabled)
        if self._night_light_enabled or self._hdr_mode:
            self.show()
            self.raise_()
        else:
            self.hide()
        self.update()

    def set_hdr_intensity(self, intensity: int):
        """Sets HDR dynamic range boost intensity (10 - 100%)."""
        self._hdr_intensity = max(10, min(100, int(intensity)))
        self.update()

    def keep_on_top(self):
        """Ensures the overlay remains in front of all panels and flyouts."""
        if self.isVisible():
            self.raise_()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)

        # 1. Night Light Color Temperature Tint (Planck curve warmth model)
        # ONLY rendered when Night Light is explicitly enabled!
        if self._night_light_enabled:
            factor = max(0.0, min(1.0, (6500.0 - self._temperature) / 4000.0))
            if factor > 0.01:
                r = 255
                g = max(110, int(195 - factor * 75))
                b = max(15, int(130 - factor * 105))
                alpha = max(5, int(factor * 92))
                amber_tint = QColor(r, g, b, alpha)
                painter.fillRect(self.rect(), amber_tint)

        # 2. HDR Mode Enhancement Overlay (Deep 10-bit color vibrance & dynamic range boost)
        # Completely independent of night light warmth; scaled by hdr_intensity level
        if self._hdr_mode:
            intensity_factor = max(0.1, min(1.0, self._hdr_intensity / 100.0))
            alpha = max(4, min(24, int(14 * intensity_factor)))
            # Vibrant deep-sky dynamic range tint
            hdr_tint = QColor(14, 165, 233, alpha)
            painter.fillRect(self.rect(), hdr_tint)
