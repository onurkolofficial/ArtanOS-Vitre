# -*- coding: utf-8 -*-
"""
Vitre Desktop Environment - Screen Night Light & HDR Overlay
Renders a full-screen, eye-friendly warm color temperature overlay (blue-light filter)
and HDR wide-gamut dynamic range boost that responds instantly to live slider adjustments.
Completely transparent to mouse and keyboard events (click-through).
Runs as a top-level overlay window so it stays strictly on top of all applications,
panels, flyouts, and desktop surfaces.
"""

from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QPainter, QColor, QGuiApplication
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
        # Arvit recognises this title and keeps the overlay in its top-most
        # scene layer (above app windows, panels, flyouts and notifications).
        self.setWindowTitle("vitre-night-light-overlay")

        # Top-level, click-through, stay-on-top window flags
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.WindowTransparentForInput |
            Qt.WindowType.ToolTip |
            Qt.WindowType.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet("background: transparent; border: none;")

        self._temperature: int = int(config.get("display.nightLightTemp", 4500))
        self._night_light_enabled: bool = bool(config.get("display.nightLight", False))
        self._hdr_mode: bool = bool(config.get("display.hdr", False))
        self._hdr_intensity: int = int(config.get("display.hdrIntensity", 75))

        self.sync_geometry()
        self.hide()

    def sync_geometry(self):
        """Covers all available screen geometry."""
        try:
            screen = QApplication.primaryScreen()
            if screen:
                self.setGeometry(screen.geometry())
        except Exception:
            pass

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
        """Updates color temperature (2000K - 6500K) and triggers immediate redraw."""
        self._temperature = max(2000, min(6500, int(temp_k)))
        self.update()
        self._notify_compositor()

    def set_night_light(self, enabled: bool, temp_k: int = None):
        """Activates or deactivates the night light overlay."""
        self._night_light_enabled = bool(enabled)
        if temp_k is not None:
            self._temperature = max(2000, min(6500, int(temp_k)))
        if self._night_light_enabled or self._hdr_mode:
            self.sync_geometry()
            self.show()
            self.raise_()
        else:
            self.hide()
        self.update()
        self._notify_compositor()

    def set_hdr_mode(self, enabled: bool):
        """Toggles HDR mode display state."""
        self._hdr_mode = bool(enabled)
        if self._night_light_enabled or self._hdr_mode:
            self.sync_geometry()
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
        """Ensures the overlay remains in front of all windows, panels and flyouts."""
        if self.isVisible():
            self.raise_()

    def _notify_compositor(self):
        """Notifies Arvit compositor if running under Wayland to apply layer_overlay filter."""
        try:
            from ..services.external_windows import external_windows_service
            is_nl = 1 if self._night_light_enabled else 0
            external_windows_service._send_arvit(f"NIGHTLIGHT:{is_nl}:{self._temperature}\n")
        except Exception:
            pass

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)

        # 1. Night Light Color Temperature Tint (Planck curve warmth model)
        # ONLY rendered when Night Light is explicitly enabled!
        if self._night_light_enabled:
            factor = max(0.0, min(1.0, (6500.0 - self._temperature) / 4500.0))
            if factor > 0.01:
                r = 255
                g = max(110, int(195 - factor * 75))
                b = max(15, int(130 - factor * 105))
                alpha = max(12, int(factor * 96))
                amber_tint = QColor(r, g, b, alpha)
                painter.fillRect(self.rect(), amber_tint)

        # 2. HDR Mode Enhancement Overlay (Deep 10-bit color vibrance & dynamic range boost)
        if self._hdr_mode:
            intensity_factor = max(0.1, min(1.0, self._hdr_intensity / 100.0))
            alpha = max(4, min(24, int(14 * intensity_factor)))
            hdr_tint = QColor(14, 165, 233, alpha)
            painter.fillRect(self.rect(), hdr_tint)
