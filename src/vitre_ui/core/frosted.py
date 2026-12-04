"""
Frosted glass backdrop for standalone (top-level) application windows.

Embedded windows get their backdrop from
`VitreWindowContainer.paintEvent`. Apps that run as their own top-level
process cannot: `enable_window_blur()` only sets KWin/Wayfire/X11 window
atoms, which arvit does not implement, so those windows fell back to a flat
`rgba(15, 23, 42, 0.94)` fill and lost the Vitre look.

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

from typing import Optional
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
        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_frosted_theme_changed)
        except Exception:
            pass

        self._compositor_blur_active = False
        self._frosted_cache_mtime = None

        self._normal_geometry = QRect()
        self._is_maximized = self._frosted_is_maximized()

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

        self._frosted_init_resize_filter()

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

    @property
    def is_active(self) -> bool:
        return getattr(self, "_frosted_active", False)

    def set_frosted_active(self, active: bool):
        """Highlight border reflects focus, matching embedded windows."""
        active = bool(active)
        changed = (active != getattr(self, "_frosted_active", None))
        self._frosted_active = active
        if changed:
            self._frosted_repaint(full=True)
        for dlg in getattr(self, "_child_dialogs", []):
            if hasattr(dlg, "set_active"):
                dlg.set_active(active)

    # --- geometry / position / maximize ---------------------------

    def _frosted_is_maximized(self) -> bool:
        try:
            ws = self.windowState()
            if bool(ws & Qt.WindowState.WindowMaximized):
                return True
            # Fullscreen also occupies every screen edge; the shadow frame and
            # the accent border must vanish so nothing shows around the window.
            if bool(ws & Qt.WindowState.WindowFullScreen):
                return True
            if bool(self.isMaximized()):
                return True
            return bool(getattr(self, "_is_maximized", False))
        except Exception:
            return False

    def toggle_maximize(self):
        self._toggle_maximize()

    def _sync_titlebar_state(self, is_max: bool):
        for host in (getattr(self, "titlebar", None), getattr(self, "title_bar", None), self):
            if not host:
                continue
            btn = getattr(host, "max_btn", None) or getattr(host, "btn_max", None)
            if btn and hasattr(btn, "setIcon"):
                try:
                    from src.vitre_ui.core.svgicons import SvgIconHelper
                    from src.vitre_shell.core.i18n import _
                    icon_name = "window_restore" if is_max else "window_maximize"
                    btn.setIcon(SvgIconHelper.icon(icon_name, "#e2e8f0", 12))
                    btn.setToolTip(_("Restore (Alt+F10)") if is_max else _("Maximize (Alt+F10)"))
                except Exception:
                    pass
            if hasattr(host, "set_maximized"):
                try:
                    host.set_maximized(is_max)
                except Exception:
                    pass
            if hasattr(host, "_update_titlebar_corners"):
                try:
                    host._update_titlebar_corners(is_max)
                except Exception:
                    pass

    def _toggle_maximize(self):
        """Unified native maximize/restore for top-level windows."""
        if hasattr(self, "is_maximizable") and not self.is_maximizable():
            return
        if not getattr(self, "_maximizable", True):
            return

        if self._frosted_is_maximized():
            self._is_maximized = False
            self.showNormal()
            self._frosted_apply_margin()
            self._sync_titlebar_state(False)
        else:
            self._is_maximized = True
            self.showMaximized()
            self._frosted_apply_margin()
            self._sync_titlebar_state(True)

    def _sync_titlebar_max_button(self, is_max: bool):
        self._sync_titlebar_state(is_max)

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
            cw = self.centralWidget()
            if cw and hasattr(cw, "setContentsMargins"):
                inner_m = m if (m > 0 and not self._frosted_is_maximized()) else 0
                cw.setContentsMargins(inner_m, inner_m, inner_m, inner_m)
            self.updateGeometry()
            if cw and hasattr(cw, "updateGeometry"):
                cw.updateGeometry()
            self._frosted_repaint(full=True)
        except Exception:
            pass

    # --- window context menu --------------------------------------

    def show_window_context_menu(self, global_pos: QPoint):
        """Right-click context menu for top-level windows with window & workspace controls."""
        if not getattr(self, "_movable", True):
            return
        try:
            import time
            now = time.monotonic()
            if getattr(self, "_frosted_context_menu_active", False):
                return
            if now - getattr(self, "_frosted_context_menu_closed_at", 0.0) < 0.35:
                return

            self._frosted_context_menu_active = True
            try:
                from src.vitre_ui.controls.menu import VitreMenu
                from src.vitre_shell.core.i18n import _
                theme = getattr(self, "_frosted_theme", None)
                menu = VitreMenu(theme=theme, parent=self)
                self._frosted_active_menu = menu
                menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

                is_max = self._frosted_is_maximized()
                can_max = getattr(self, "is_maximizable", lambda: getattr(self, "_maximizable", True))()
                if can_max:
                    if is_max:
                        menu.add_action(_("Restore"), self._toggle_maximize, icon_name="window_restore")
                    else:
                        menu.add_action(_("Maximize"), self._toggle_maximize, icon_name="window_maximize")

                menu.add_action(_("Minimize"), self.showMinimized, icon_name="window_minimize")

                try:
                    from src.vitre_shell.core.config import config as _cfg
                    hide_ws = bool(_cfg.get("panel.hideWorkspaces", not _cfg.get("panel.showWorkspaces", True)))
                except Exception:
                    hide_ws = False

                if not hide_ws:
                    menu.add_separator()
                    ws_submenu = menu.add_submenu(_("Move to Workspace"), icon_name="layers")
                    for i in range(4):
                        ws_name = f"{_('Workspace')} {i + 1}"
                        ws_submenu.add_action(ws_name, lambda _=False, idx=i: self._move_to_workspace(idx))

                menu.add_separator()
                menu.add_action(f"{_('Close')} (Alt+F4)", self.close, icon_name="window_close")
                menu.exec(global_pos)
            finally:
                self._frosted_active_menu = None
                self._frosted_context_menu_active = False
                self._frosted_context_menu_closed_at = time.monotonic()
        except Exception:
            pass

    def _move_to_workspace(self, ws_idx: int):
        """Moves this top-level window to the target workspace via arvit control socket."""
        try:
            from src.vitre_shell.core.window_move import token, _send
            tok = token()
            if tok:
                _send(f"TAG:{tok}:{ws_idx}\n")
        except Exception:
            pass

    # --- window edge resize handling ------------------------------

    def _frosted_init_resize_filter(self):
        self._frosted_resizing = False
        self._frosted_resize_edge = 0
        self._frosted_drag_pos = None
        self._frosted_edge_cursor_widget = None
        self._frosted_edge_cursor_widgets = set()
        try:
            self.installEventFilter(self)
            self.setMouseTracking(True)
            cw = self.centralWidget()
            if cw:
                self._frosted_install_filter_recursive(cw)
        except Exception:
            pass

    def setCentralWidget(self, widget: Optional[QWidget]):
        try:
            super().setCentralWidget(widget)
        except Exception:
            pass
        if widget:
            self._frosted_install_filter_recursive(widget)
            self._frosted_apply_margin()

    def _frosted_install_filter_recursive(self, widget: Optional[QWidget]):
        if not widget:
            return
        # Never filter separate popup windows, dialogs, menus, or dropdown containers
        if widget.isWindow() and widget is not self:
            return
        flags = widget.windowFlags()
        if bool(flags & (Qt.WindowType.Popup | Qt.WindowType.Dialog | Qt.WindowType.ToolTip)):
            return
        wtype = type(widget).__name__.lower()
        if "menu" in wtype or "dropdown" in wtype or "comboboxprivatecontainer" in wtype:
            return
        try:
            widget.installEventFilter(self)
            widget.setMouseTracking(True)
            for child in widget.findChildren(QWidget):
                if child.isWindow() and child is not self:
                    continue
                c_flags = child.windowFlags()
                if bool(c_flags & (Qt.WindowType.Popup | Qt.WindowType.Dialog | Qt.WindowType.ToolTip)):
                    continue
                ctype = type(child).__name__.lower()
                if "menu" in ctype or "dropdown" in ctype or "comboboxprivatecontainer" in ctype:
                    continue
                child.installEventFilter(self)
                child.setMouseTracking(True)
        except Exception:
            pass

    def childEvent(self, event):
        super().childEvent(event)
        try:
            if event.type() == QEvent.Type.ChildAdded and event.child().isWidgetType():
                self._frosted_install_filter_recursive(event.child())
        except Exception:
            pass

    def _get_resize_edge(self, pos: QPoint) -> int:
        if not getattr(self, "_resizable", True) or self._frosted_is_maximized():
            return 0
        edge = 0
        w, h = self.width(), self.height()
        m = self._frosted_margin()
        grip = max(8, m + 4)
        if pos.x() <= grip:
            edge |= 4  # Left (Qt.Edge.LeftEdge)
        elif pos.x() >= w - grip:
            edge |= 8  # Right (Qt.Edge.RightEdge)
        if pos.y() <= grip:
            edge |= 1  # Top (Qt.Edge.TopEdge)
        elif pos.y() >= h - grip:
            edge |= 2  # Bottom (Qt.Edge.BottomEdge)
        return edge

    def _reset_resize_cursor(self):
        """Restores default cursor on window and any tracked edge widget."""
        self._frosted_resize_edge = 0
        for w in (self, getattr(self, "_frosted_edge_cursor_widget", None)):
            if w is not None:
                try:
                    w.setProperty("_vitre_cursor_name", None)
                    w.unsetCursor()
                except Exception:
                    pass
        self._frosted_edge_cursor_widget = None

        tracked = getattr(self, "_frosted_edge_cursor_widgets", None)
        if tracked:
            for w in list(tracked):
                if w is not None:
                    try:
                        w.setProperty("_vitre_cursor_name", None)
                        w.unsetCursor()
                    except Exception:
                        pass
            tracked.clear()

        # Sweep any child widgets that may still hold a resize cursor
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            for child in self.findChildren(QWidget):
                if child.testAttribute(Qt.WidgetAttribute.WA_SetCursor):
                    cur = child.cursor()
                    if cursor_service.is_resize_cursor(cur):
                        child.setProperty("_vitre_cursor_name", None)
                        child.unsetCursor()
        except Exception:
            pass

    def _update_resize_cursor(self, edge: int, target_widget: Optional[QWidget] = None):
        if edge == 0:
            if getattr(self, "_frosted_resize_edge", 0) != 0 or getattr(self, "_frosted_edge_cursor_widgets", None):
                self._reset_resize_cursor()
            return

        self._frosted_resize_edge = edge

        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            is_serv = True
        except Exception:
            is_serv = False

        if edge in (4, 8):
            cur = cursor_service.cursor(Qt.CursorShape.SizeHorCursor) if is_serv else Qt.CursorShape.SizeHorCursor
        elif edge in (1, 2):
            cur = cursor_service.cursor(Qt.CursorShape.SizeVerCursor) if is_serv else Qt.CursorShape.SizeVerCursor
        elif edge in (1 | 4, 2 | 8):
            cur = cursor_service.cursor(Qt.CursorShape.SizeBDiagCursor) if is_serv else Qt.CursorShape.SizeBDiagCursor
        elif edge in (1 | 8, 2 | 4):
            cur = cursor_service.cursor(Qt.CursorShape.SizeFDiagCursor) if is_serv else Qt.CursorShape.SizeFDiagCursor
        else:
            cur = cursor_service.cursor(Qt.CursorShape.ArrowCursor) if is_serv else Qt.CursorShape.ArrowCursor

        try:
            self.setProperty("_vitre_cursor_name", None)
            self.setCursor(cur)
        except Exception:
            pass

        if target_widget and target_widget is not self:
            try:
                target_widget.setProperty("_vitre_cursor_name", None)
                target_widget.setCursor(cur)
            except Exception:
                pass
            self._frosted_edge_cursor_widget = target_widget
            if not hasattr(self, "_frosted_edge_cursor_widgets") or self._frosted_edge_cursor_widgets is None:
                self._frosted_edge_cursor_widgets = set()
            self._frosted_edge_cursor_widgets.add(target_widget)

    @staticmethod
    def _to_qt_edges(edge: int) -> Qt.Edges:
        q = Qt.Edge(0)
        if edge & 1:  # Top
            q |= Qt.Edge.TopEdge
        if edge & 2:  # Bottom
            q |= Qt.Edge.BottomEdge
        if edge & 4:  # Left
            q |= Qt.Edge.LeftEdge
        if edge & 8:  # Right
            q |= Qt.Edge.RightEdge
        return Qt.Edges(q)

    def _frosted_perform_local_resize(self, gp: QPoint):
        if not self._frosted_drag_pos:
            return
        dx = gp.x() - self._frosted_drag_pos.x()
        dy = gp.y() - self._frosted_drag_pos.y()
        self._frosted_drag_pos = gp
        geo = self.geometry()
        min_w = self.minimumWidth() if self.minimumWidth() > 0 else 320
        min_h = self.minimumHeight() if self.minimumHeight() > 0 else 240
        max_w = self.maximumWidth() if self.maximumWidth() < 16777215 else None
        max_h = self.maximumHeight() if self.maximumHeight() < 16777215 else None
        edge = self._frosted_resize_edge

        if edge & 4:  # Left
            new_w = max(min_w, geo.width() - dx)
            if max_w is not None:
                new_w = min(max_w, new_w)
            geo.setLeft(geo.right() - new_w)
        elif edge & 8:  # Right
            new_w = max(min_w, geo.width() + dx)
            if max_w is not None:
                new_w = min(max_w, new_w)
            geo.setWidth(new_w)

        if edge & 1:  # Top
            new_h = max(min_h, geo.height() - dy)
            if max_h is not None:
                new_h = min(max_h, new_h)
            geo.setTop(geo.bottom() - new_h)
        elif edge & 2:  # Bottom
            new_h = max(min_h, geo.height() + dy)
            if max_h is not None:
                new_h = min(max_h, new_h)
            geo.setHeight(new_h)

        self.setGeometry(geo)

    def resizeEvent(self, event):
        try:
            super().resizeEvent(event)
        except Exception:
            pass
        # Ensure resize cursor is never stuck once a resize event finishes
        try:
            from PySide6.QtWidgets import QApplication
            if not (QApplication.mouseButtons() & Qt.MouseButton.LeftButton):
                if getattr(self, "_frosted_resize_edge", 0) != 0 or getattr(self, "_frosted_edge_cursor_widgets", None):
                    self._reset_resize_cursor()
        except Exception:
            pass

    def eventFilter(self, watched, event):
        et = event.type()

        # Modal dialog protection: block user interaction and flash dialog
        if et in (QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn):
            if hasattr(self, "get_modal_dialogs"):
                modal_dlgs = self.get_modal_dialogs()
                if modal_dlgs:
                    top_dlg = modal_dlgs[-1]
                    try:
                        self.raise_()
                        top_dlg.raise_()
                        if hasattr(top_dlg, "activateWindow"):
                            top_dlg.activateWindow()
                        if hasattr(top_dlg, "setFocus"):
                            top_dlg.setFocus()
                        if hasattr(top_dlg, "set_active"):
                            top_dlg.set_active(True)
                        if et == QEvent.Type.MouseButtonPress and hasattr(top_dlg, "trigger_attention_effect"):
                            top_dlg.trigger_attention_effect()
                    except Exception:
                        pass
                    return True

        # 1. Active resize dragging
        if getattr(self, "_frosted_resizing", False):
            if et == QEvent.Type.MouseMove:
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                self._frosted_perform_local_resize(gp)
                return True
            elif et == QEvent.Type.MouseButtonRelease:
                self._frosted_resizing = False
                self._frosted_drag_pos = None
                self._reset_resize_cursor()
                return True

        # Always reset resize cursor whenever mouse button is released anywhere
        if et == QEvent.Type.MouseButtonRelease:
            if (getattr(self, "_frosted_resizing", False) or
                    getattr(self, "_frosted_resize_edge", 0) != 0 or
                    getattr(self, "_frosted_edge_cursor_widget", None) is not None or
                    getattr(self, "_frosted_edge_cursor_widgets", None)):
                self._frosted_resizing = False
                self._frosted_drag_pos = None
                self._reset_resize_cursor()

        # 2. Border edge hover & press detection across window and children
        if not self._frosted_is_maximized() and isinstance(watched, QWidget):
            # If the widget belongs to another window (e.g. popup, dropdown, menu, tooltip) or is a popup, ignore
            win_method = getattr(watched, "window", None)
            w_win = win_method() if callable(win_method) else win_method
            if w_win is not None and w_win is not self:
                return super().eventFilter(watched, event)
            flags = watched.windowFlags()
            if bool(flags & (Qt.WindowType.Popup | Qt.WindowType.Dialog | Qt.WindowType.ToolTip)):
                return super().eventFilter(watched, event)
            wtype = type(watched).__name__.lower()
            if "menu" in wtype or "dropdown" in wtype or "comboboxprivatecontainer" in wtype:
                return super().eventFilter(watched, event)

            local_pos = None
            if et in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress):
                if hasattr(event, "position"):
                    pt = event.position().toPoint()
                elif hasattr(event, "pos"):
                    pt = event.pos()
                else:
                    pt = None
                if pt is not None:
                    local_pos = pt if watched is self else watched.mapTo(self, pt)

            if local_pos is not None:
                edge = self._get_resize_edge(local_pos)

                # Check if cursor is over titlebar buttons or header content
                tb = getattr(self, "titlebar", None) or getattr(self, "title_bar", None) or getattr(self, "header_bar", None)
                if tb and (edge & 1) and (watched is tb or tb.isAncestorOf(watched)):
                    # Inside titlebar: top 4 pixels are resize, lower is titlebar drag
                    if local_pos.y() > self._frosted_margin() + 4:
                        edge &= ~1

                if edge != 0:
                    if et == QEvent.Type.MouseMove:
                        if not (event.buttons() & Qt.MouseButton.LeftButton):
                            self._update_resize_cursor(edge, watched)
                            return True
                    elif et == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                        # Initiate resize
                        try:
                            self.activateWindow()
                        except Exception:
                            pass
                        self._frosted_resizing = True
                        self._frosted_resize_edge = edge
                        gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                        self._frosted_drag_pos = gp
                        self._update_resize_cursor(edge, watched)

                        started = False
                        wh = self.windowHandle()
                        if wh and hasattr(wh, "startSystemResize"):
                            try:
                                started = wh.startSystemResize(self._to_qt_edges(edge))
                            except Exception:
                                started = False

                        if not started:
                            try:
                                from src.vitre_shell.core.window_move import begin_resize
                                started = begin_resize(edge)
                            except Exception:
                                started = False

                        if started:
                            self._frosted_resizing = False
                            self._reset_resize_cursor()
                        return True
                else:
                    if et == QEvent.Type.MouseMove and not getattr(self, "_frosted_resizing", False):
                        if getattr(self, "_frosted_resize_edge", 0) != 0 or getattr(self, "_frosted_edge_cursor_widgets", None):
                            self._reset_resize_cursor()

            if et in (QEvent.Type.Leave, QEvent.Type.FocusOut, QEvent.Type.WindowDeactivate) and not getattr(self, "_frosted_resizing", False):
                if getattr(self, "_frosted_resize_edge", 0) != 0 or getattr(self, "_frosted_edge_cursor_widgets", None):
                    self._reset_resize_cursor()

        return super().eventFilter(watched, event)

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
        if getattr(self, "_centered_on_screen", False) or getattr(self, "app_id", "") == "vitre-installer":
            try:
                from PySide6.QtWidgets import QApplication
                scr = self.screen() or QApplication.primaryScreen()
                if scr:
                    sgeo = scr.geometry()
                    cx = max(0, (sgeo.width() - self.width()) // 2)
                    cy = max(0, (sgeo.height() - self.height()) // 2)
                    return QPoint(cx, cy)
            except Exception:
                pass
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
        # A republish of the shared cache can keep the same wallpaper +
        # intensity (e.g. a design change), so the tuple above may not change.
        # Track the cache file too, otherwise a window keeps sampling the old
        # or half-written backdrop until some unrelated repaint happens.
        cache_changed = False
        try:
            from src.vitre_shell.core.blur import SharedBlurProvider
            cache_file = SharedBlurProvider.get_cache_file()
            mtime = cache_file.stat().st_mtime if cache_file.exists() else 0.0
            previous = getattr(self, "_frosted_cache_mtime", None)
            self._frosted_cache_mtime = mtime
            cache_changed = previous is not None and mtime != previous
        except Exception:
            cache_changed = False
        state_changed = state != self._frosted_last_blur_state
        if state_changed or cache_changed:
            self._frosted_last_blur_state = state
            blur_on = state[0] if state else True
            if state_changed and getattr(self, "_compositor_blur_active", False):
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
                SharedBlurProvider.notify_cache_updated()
            except Exception:
                pass
            self._frosted_repaint(full=True)

    # --- painting ------------------------------------------------

    def _frosted_palette(self):
        """Returns (tint, border_color, border_width, corner_radius)."""
        theme = getattr(self, "_frosted_theme", None)
        accent = "#38bdf8"
        if theme is None:
            try:
                from src.vitre_ui.core.theme import VitreTheme
                pal = VitreTheme.current()
                is_light = (pal.mode.value == "light")
                accent = pal.accent
            except Exception:
                is_light = False
        else:
            is_light = (getattr(theme, "mode", "dark") == "light")
            accent = getattr(theme, "accent", "#38bdf8")

        is_max = self._frosted_is_maximized()
        # A maximized window touches the screen edges: drop the rounding.
        radius = self.frosted_maximized_radius if is_max else self.frosted_radius
        shadows = self._frosted_shadows
        active = self._frosted_active

        if is_light:
            tint = QColor(248, 250, 252, 175)
            if is_max:
                border = QColor(0, 0, 0, 0)
                width = 0.0
            elif active:
                border = QColor(accent)
                width = 2.0
            else:
                border = QColor(0, 0, 0, 50 if shadows else 25)
                width = 1.0
        else:
            tint = QColor(11, 15, 25, 170)
            if is_max:
                border = QColor(0, 0, 0, 0)
                width = 0.0
            elif active:
                border = QColor(accent)
                width = 2.0
            else:
                border = QColor(255, 255, 255, 60 if not shadows else 65)
                width = 1.0

        return tint, border, width, radius

    def _frosted_shadow_params(self):
        """Returns (shadow_color, blur, offset_y) for the current state."""
        if self._frosted_is_maximized() or not self._frosted_shadows:
            return QColor(0, 0, 0, 0), 0.0, 0.0
        theme = getattr(self, "_frosted_theme", None)
        if theme is None:
            try:
                from src.vitre_ui.core.theme import VitreTheme
                is_light = VitreTheme.is_light()
                accent = VitreTheme.current().accent
            except Exception:
                is_light = False
                accent = "#38bdf8"
        else:
            is_light = (getattr(theme, "mode", "dark") == "light")
            accent = getattr(theme, "accent", "#38bdf8")

        active = self._frosted_active
        if is_light:
            color = QColor(0, 0, 0, 60 if active else 34)
        else:
            acc_c = QColor(accent)
            color = QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 80) if active else QColor(0, 0, 0, 110)
        blur = 14.0 if active else 9.0
        return color, blur, 4.0 if active else 2.0

    def changeEvent(self, event):
        try:
            if event.type() == QEvent.Type.ActivationChange:
                try:
                    from PySide6.QtWidgets import QApplication
                    active_w = QApplication.activeWindow()
                except Exception:
                    active_w = None
                child_dlgs = getattr(self, "_child_dialogs", [])
                is_active = self.isActiveWindow() or (active_w is not None and active_w in child_dlgs)
                self.set_frosted_active(is_active)
                if is_active and hasattr(self, "_raise_child_dialogs"):
                    try:
                        from PySide6.QtCore import QTimer
                        QTimer.singleShot(0, self._raise_child_dialogs)
                    except Exception:
                        pass
            elif event.type() == QEvent.Type.WindowStateChange:
                is_max = bool(self.windowState() & Qt.WindowState.WindowMaximized) or bool(self.isMaximized())
                self._is_maximized = is_max
                self._sync_titlebar_state(is_max)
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
                # Gölgenin offset_y ile pencere kenarlarının dışına (özellikle
                # alt kenarda) taşmasını engelle; marj içindeki gölgeyi koru.
                painter.setClipRect(self.rect())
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
            cw = self.centralWidget()
            if cw:
                self._frosted_install_filter_recursive(cw)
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