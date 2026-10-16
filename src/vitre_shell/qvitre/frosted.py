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

Three things a top-level window has to get right that an embedded one does
not, all of them owned by the compositor rather than by Qt:

  * where it really is. A Wayland client is never told its own position, so
    the backdrop has to be sampled from the position arvit reports, and it
    has to be re-sampled for *every* region: a partial repaint that used the
    new position next to pixels painted with the old one is what used to
    make the blur appear to smear while a window was dragged.
  * whether it has focus. There is no window manager to broadcast it, so the
    accent border follows Qt's own activation events.
  * how it is framed. The window surface has no room outside its edges, so a
    drop shadow needs a transparent margin inside the window; without it the
    rounded corners simply fade into whatever is behind them.

Usage:
    class MyWindow(FrostedGlassMixin, QMainWindow):
        def __init__(self):
            ...
            self.init_frosted_glass()
"""

from PySide6.QtCore import Qt, QPoint, QRect, QEvent, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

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


def _paint_shadow(painter: QPainter, rect: QRect, radius: float,
                  color: QColor, blur: float, offset_y: float = 0.0):
    """Cheap soft shadow: concentric rounded rects instead of a real blur.

    A composited shadow would need the GPU pipeline the compositor does not
    have; six stacked translucent outlines are visually equivalent at the
    sizes used here and cost nothing to repaint.
    """
    if blur <= 0 or color.alpha() <= 0:
        return
    steps = 6
    painter.setPen(QPen(Qt.PenStyle.NoPen))
    for i in range(steps, 0, -1):
        grow = blur * (i / float(steps))
        t = 1.0 - (i / float(steps))
        alpha = int(color.alpha() * (t ** 1.5) / steps * 2.2)
        if alpha <= 0:
            continue
        painter.setBrush(QColor(color.red(), color.green(), color.blue(), alpha))
        painter.drawRoundedRect(
            rect.adjusted(-int(round(grow)), -int(round(grow)) + int(round(offset_y)),
                          int(round(grow)), int(round(grow)) + int(round(offset_y))),
            radius + grow, radius + grow,
        )


class FrostedGlassMixin:
    """Paints the shared frosted-glass backdrop behind a top-level window.

    Mix in *before* the QWidget base class so this paintEvent wins the MRO.
    The window must keep `Qt.WA_TranslucentBackground` on and its central
    widget must not paint an opaque background of its own, otherwise the
    backdrop is covered rather than blended.
    """

    frosted_radius = 14
    frosted_maximized_radius = 8
    # Transparent frame reserved around the content for the drop shadow.
    frosted_margin = 8
    # How often the window asks the compositor where it is. Cheap (one small
    # socket round-trip) and only runs while the window is on screen.
    frosted_poll_ms = 400

    def init_frosted_glass(self, theme=None):
        """Call at the end of the window's __init__."""
        self._frosted_theme = theme
        self._frosted_active = True
        self._frosted_shadows = True
        self._frosted_position = None
        self._frosted_pos_cache = None
        self._frosted_last_blur_state = None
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

        self._compositor_blur_active = False

        self._frosted_apply_margin()
        try:
            self._frosted_timer = QTimer(self)
            self._frosted_timer.setInterval(self.frosted_poll_ms)
            self._frosted_timer.timeout.connect(self._frosted_poll)
            self._frosted_timer.start()
        except Exception:
            self._frosted_timer = None
        self._frosted_last_blur_state = self._frosted_appearance()
        self._frosted_sync_position(force=True)

    # --- subscriptions -------------------------------------------

    def _on_frosted_shadows_changed(self, enabled):
        self.set_shadows(enabled)

    def set_shadows(self, enabled: bool):
        """Turns the drop shadow (and the frame it needs) on or off."""
        enabled = bool(enabled)
        if enabled == self._frosted_shadows:
            return
        self._frosted_shadows = enabled
        self._frosted_apply_margin()

    def _on_frosted_theme_changed(self, *_args):
        self._frosted_repaint(full=True)

    def _frosted_repaint(self, full: bool = False):
        """Repaints the window, optionally its whole subtree.

        A plain update() only repaints what Qt considers dirty. After the
        window moved, that would leave freshly painted regions sampling the
        wallpaper at the new position next to stale pixels sampled at the old
        one — the backdrop would appear torn in half. Asking every child to
        repaint too makes the whole window use one position.
        """
        try:
            self.update()
        except Exception:
            return
        if not full:
            return
        if getattr(self, "_compositor_blur_active", False):
            return
        try:
            for child in self.findChildren(QWidget):
                child.update()
        except Exception:
            pass

    def set_frosted_active(self, active: bool):
        """Highlight border reflects focus, matching embedded windows."""
        active = bool(active)
        if active != self._frosted_active:
            self._frosted_active = active
            self._frosted_repaint(full=True)

    # --- geometry / position --------------------------------------

    def _frosted_is_maximized(self) -> bool:
        try:
            if bool(self.windowState() & Qt.WindowState.WindowMaximized):
                return True
            return bool(self.isMaximized())
        except Exception:
            return False

    def _frosted_margin(self) -> int:
        """Transparent frame width; zero when maximized or shadows are off."""
        if self._frosted_is_maximized() or not self._frosted_shadows:
            return 0
        return max(0, int(self.frosted_margin))

    def _frosted_apply_margin(self):
        """Reserves the shadow frame by insetting the window's layout."""
        try:
            m = self._frosted_margin()
            self.setContentsMargins(m, m, m, m)
            self._frosted_repaint(full=True)
        except Exception:
            pass
    def _frosted_global_pos(self) -> QPoint:
        """Top-left corner in real screen coordinates.

        The compositor owns the position on Wayland: Qt keeps reporting the
        place the window was first shown and has no way to learn about a
        drag. arvit does answer, through the launch token the shell handed
        the app at launch, so that is the primary source. The Qt position is
        only a fallback for an app started outside the shell.
        """
        try:
            from src.vitre_shell.core.window_move import position
            pos = position()
        except Exception:
            pos = None
        if pos is not None:
            return QPoint(int(pos[0]), int(pos[1]))
        try:
            from src.vitre_shell.core.window_move import position_offset
            base = self.mapToGlobal(QPoint(0, 0))
            dx, dy = position_offset()
            return QPoint(base.x() + dx, base.y() + dy)
        except Exception:
            try:
                return self.mapToGlobal(QPoint(0, 0))
            except Exception:
                return QPoint(0, 0)

    def _frosted_backdrop_origin(self) -> QPoint:
        """Cached window origin used by paintEvent.

        paintEvent must not ask the compositor: it runs for every partial
        repaint, and a socket round-trip in that path would make dragging
        stutter. The cache is kept fresh by _frosted_sync_position() and by
        the title-bar drag controller, which is the only other thing that
        moves the window.
        """
        return getattr(self, "_frosted_pos_cache", None) or self._frosted_global_pos()

    def _frosted_set_backdrop_pos(self, pos):
        """Adopts a new window origin and repaints everything that uses it."""
        try:
            if pos is None:
                return
            key = (int(pos[0]), int(pos[1]))
        except Exception:
            return
        if key == getattr(self, "_frosted_position", None):
            return
        self._frosted_position = key
        self._frosted_pos_cache = QPoint(key[0], key[1])
        self._frosted_repaint(full=True)

    def _frosted_sync_position(self, force: bool = False) -> bool:
        """Repaints everything when the compositor reports a new position."""
        pos = self._frosted_global_pos()
        if force:
            key = (int(pos.x()), int(pos.y()))
            self._frosted_position = key
            self._frosted_pos_cache = QPoint(key[0], key[1])
            self._frosted_repaint(full=True)
            return True
        self._frosted_set_backdrop_pos(pos)
        return False

    def _frosted_appearance(self):
        """Everything about the backdrop that is not the window's position.

        The wallpaper is part of this on purpose: it is chosen in the Settings
        app, which runs as its own process, so an app learns about a new
        wallpaper the same way it learns about a new blur intensity — from the
        config file on the next poll. Without it the window keeps showing the
        old wallpaper until something else happens to repaint it.
        """
        if config is None:
            return (True, "high", "")
        try:
            config.check_for_external_changes()
            return (bool(config.get("theme.blurEnabled", True)),
                    str(config.get("wallpaper.blurIntensity", "high")),
                    self._frosted_wallpaper_path())
        except Exception:
            return (True, "high", "")

    @staticmethod
    def _frosted_wallpaper_path() -> str:
        try:
            from src.vitre_shell.core.blur import SharedBlurProvider
            path = SharedBlurProvider.get_current_wallpaper_path()
        except Exception:
            return ""
        return str(path) if path else ""

    def _frosted_poll(self):
        """Follows compositor-side moves and live appearance settings."""
        if not getattr(self, "_compositor_blur_active", False):
            self._frosted_sync_position()
        state = self._frosted_appearance()
        if state != self._frosted_last_blur_state:
            self._frosted_last_blur_state = state
            blur_on = state[0] if state else True
            if getattr(self, "_compositor_blur_active", False):
                try:
                    from src.vitre_shell.core.window_move import set_compositor_blur
                    set_compositor_blur(blur_on)
                except Exception:
                    pass
            # The shared blur cache is republished by whichever process
            # changed the wallpaper, so drop the slices sampled from the old
            # one before anything asks for a repaint.
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                SharedBlurProvider.invalidate_slices()
            except Exception:
                pass
            self._frosted_repaint(full=True)

    # --- painting ------------------------------------------------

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

    def _frosted_shadow_params(self):
        """Returns (shadow_color, blur, offset_y) for the current state."""
        if self._frosted_is_maximized() or not self._frosted_shadows:
            return QColor(0, 0, 0, 0), 0.0, 0.0
        theme = getattr(self, "_frosted_theme", None)
        is_light = (getattr(theme, "mode", "dark") if theme else "dark") == "light"
        active = self._frosted_active
        if is_light:
            color = QColor(0, 0, 0, 60 if active else 34)
        else:
            color = QColor(56, 189, 248, 80) if active else QColor(0, 0, 0, 110)
        blur = 14.0 if active else 9.0
        return color, blur, 4.0 if active else 2.0

    def changeEvent(self, event):
        try:
            if event.type() == QEvent.Type.ActivationChange:
                # Wayland clients are told about focus through the toplevel's
                # activate event, which Qt surfaces as an activation change;
                # nothing else in the process knows which app is in front.
                self.set_frosted_active(self.isActiveWindow())
            elif event.type() == QEvent.Type.WindowStateChange:
                self._frosted_apply_margin()
                if not self.isMinimized():
                    if SharedBlurProvider is not None:
                        try:
                            SharedBlurProvider.invalidate_slices()
                        except Exception:
                            pass
                    self._frosted_sync_position(force=True)
                    self._frosted_repaint(full=True)
        except Exception:
            pass
        super().changeEvent(event)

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

            margin = self._frosted_margin()
            glass_rect = self.rect().adjusted(margin, margin, -margin, -margin)
            origin = self._frosted_backdrop_origin()

            shadow_color, shadow_blur, shadow_offset = self._frosted_shadow_params()
            if shadow_blur > 0:
                painter.save()
                _paint_shadow(painter, glass_rect, float(radius),
                              shadow_color, shadow_blur, shadow_offset)
                painter.restore()

            compositor_active = getattr(self, "_compositor_blur_active", False)

            SharedBlurProvider.paint_frosted_glass(
                painter=painter,
                rect=glass_rect,
                # The glass starts `margin` pixels inside the window, which is
                # exactly as far into the wallpaper as it is on screen.
                global_pos=QPoint(origin.x() + margin, origin.y() + margin),
                tint_color=tint,
                border_color=border,
                corner_radius=radius,
                blur_enabled=blur_on,
                border_width=width,
                compositor_blur=compositor_active,
            )
        except Exception:
            # Never let decoration break window rendering.
            pass

    # --- lifecycle -----------------------------------------------

    def showEvent(self, event):
        try:
            self._frosted_apply_margin()
            if SharedBlurProvider is not None:
                try:
                    SharedBlurProvider.invalidate_slices()
                except Exception:
                    pass
            self._frosted_sync_position(force=True)
            self._frosted_repaint(full=True)
        except Exception:
            pass
        super().showEvent(event)


__all__ = ["FrostedGlassMixin"]