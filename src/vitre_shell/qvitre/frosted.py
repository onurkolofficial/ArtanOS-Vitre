"""
Frosted glass backdrop for standalone (top-level) application windows.

Embedded windows get their backdrop from
`VitreWindowContainer.paintEvent`. Apps that run as their own top-level
process cannot: `enable_window_blur()` only sets KWin/Wayfire/X11 window
atoms, which arvit does not implement, so those windows fell back to a flat
`rgba(15, 23, 42, 0.94)` fill and lost the QVitre look.

`SharedBlurProvider` is already process-independent — it reads a blurred
wallpaper cache the shell writes to disk and samples it using global window
coordinates — so the same painting routine works from any process.

Usage:
    class MyWindow(FrostedGlassMixin, QMainWindow):
        def __init__(self):
            ...
            self.init_frosted_glass()
"""

from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QColor, QPainter

try:
    from src.vitre_shell.core.blur import SharedBlurProvider
except Exception:  # pragma: no cover - keeps import failures non-fatal
    SharedBlurProvider = None

try:
    from src.vitre_shell.core.config import config
except Exception:
    config = None

try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None


class FrostedGlassMixin:
    """Paints the shared frosted-glass backdrop behind a top-level window.

    Mix in *before* the QWidget base class so this paintEvent wins the MRO.
    The window must keep `Qt.WA_TranslucentBackground` on and its central
    widget must not paint an opaque background of its own, otherwise the
    backdrop is covered rather than blended.
    """

    frosted_radius = 14
    frosted_maximized_radius = 8

    def init_frosted_glass(self, theme=None):
        """Call at the end of the window's __init__."""
        self._frosted_theme = theme
        self._frosted_active = True
        self._frosted_shadows = True
        try:
            if config is not None:
                self._frosted_shadows = bool(config.get("theme.shadowsEnabled", True))
        except Exception:
            pass

        if bus is not None:
            try:
                bus.subscribe("shadows_changed", self._on_frosted_shadows_changed)
            except Exception:
                pass

        # react to theme changes so the tint follows light/dark
        try:
            from src.vitre_shell.core.event_bus import bus as _bus
            _bus.subscribe("theme_mode_changed", self._on_frosted_theme_changed)
        except Exception:
            pass

    # --- subscriptions -------------------------------------------

    def _on_frosted_shadows_changed(self, enabled):
        self._frosted_shadows = bool(enabled)
        self._frosted_repaint()

    def _on_frosted_theme_changed(self, *_args):
        self._frosted_repaint()

    def _frosted_repaint(self):
        try:
            self.update()
        except Exception:
            pass

    def set_frosted_active(self, active: bool):
        """Highlight border reflects focus, matching embedded windows."""
        active = bool(active)
        if active != self._frosted_active:
            self._frosted_active = active
            self._frosted_repaint()

    # --- painting ------------------------------------------------

    def _frosted_is_maximized(self) -> bool:
        try:
            return bool(self.isMaximized())
        except Exception:
            return False

    def _frosted_palette(self):
        """Returns (tint, border_color, border_width, corner_radius)."""
        theme = getattr(self, "_frosted_theme", None)
        mode = getattr(theme, "mode", "dark") if theme else "dark"
        is_light = (mode == "light")
        is_max = self._frosted_is_maximized()
        # A maximized window touches the screen edges: drop the rounding.
        radius = self.frosted_maximized_radius if is_max else self.frosted_radius
        shadows = self._frosted_shadows
        active = self._frosted_active

        if is_light:
            tint = QColor(248, 250, 252, 170)
            if is_max:
                border = QColor(0, 0, 0, 0)
                width = 0.0
            elif active:
                accent = getattr(theme, "accent", "#3b82f6") if theme else "#3b82f6"
                border = QColor(accent)
                width = 2.0
            else:
                border = QColor(0, 0, 0, 50 if shadows else 25)
                width = 1.0
        else:
            tint = QColor(15, 20, 30, 160)
            if is_max:
                border = QColor(0, 0, 0, 0)
                width = 0.0
            elif active:
                border = QColor(56, 189, 248, 220)
                width = 2.0
            else:
                border = QColor(255, 255, 255, 60 if not shadows else 30)
                width = 1.0

        return tint, border, width, radius

    def paintEvent(self, event):
        if SharedBlurProvider is None:
            return super().paintEvent(event)

        painter = QPainter(self)
        try:
            tint, border, width, radius = self._frosted_palette()
            try:
                blur_on = bool(config.get("theme.blurEnabled", True)) if config else True
            except Exception:
                blur_on = True

            SharedBlurProvider.paint_frosted_glass(
                painter=painter,
                rect=self.rect(),
                # Top-level windows live in global coordinates directly. Qt
                # still believes the window is where it was first shown,
                # because Wayland clients never learn the compositor's
                # position, so add the offset the compositor reports after a
                # title-bar drag.
                global_pos=self._frosted_global_pos(),
                tint_color=tint,
                border_color=border,
                corner_radius=radius,
                blur_enabled=blur_on,
                border_width=width,
            )
        except Exception:
            # Never let decoration break window rendering.
            pass

    def _frosted_global_pos(self):
        """Top-left corner in real screen coordinates."""
        pos = self.mapToGlobal(QPoint(0, 0))
        try:
            from src.vitre_shell.core.window_move import position_offset
            dx, dy = position_offset()
            return QPoint(pos.x() + dx, pos.y() + dy)
        except Exception:
            return pos


__all__ = ["FrostedGlassMixin"]