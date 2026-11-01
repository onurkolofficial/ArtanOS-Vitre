"""
Vitre Desktop Environment - VitreDialog & VitreFileDialog
Modern, theme-reactive, frosted-glass acrylic dialogs for embedded apps and windows.

Features:
  - Live Gaussian-blurred acrylic frosted glass background (SharedBlurProvider)
  - 14px rounded corners with active specular highlight glass border
  - Sizable and movable with sleek drag-enabled titlebar (icon, title, close ✕ button)
  - Automatic registration with parent VitreWindowContainer for z-order and focus management
  - Full modal hierarchy: parent window focus automatically brings dialog to the front
  - Complete drop-in file picker (VitreFileDialog) with places, file listing, search, and filters
"""

import os
import sys
from pathlib import Path
from typing import Optional, List, Tuple, Union

from PySide6.QtWidgets import (
    QDialog, QWidget, QLabel, QPushButton,
    QFrame, QLineEdit, QListWidget, QListWidgetItem, QSplitter,
    QGraphicsDropShadowEffect, QApplication, QFileDialog, QComboBox,
    QSlider, QSpinBox, QAbstractItemView
)
from PySide6.QtCore import Qt, QPoint, QRect, QSize, Signal, QEvent, QTimer, QObject
from PySide6.QtGui import (
    QPainter, QColor, QPainterPath, QPen, QBrush, QMouseEvent,
    QCursor, QPixmap, QIcon, QFont, QFontDatabase, QLinearGradient,
    QRadialGradient
)

try:
    from src.vitre_shell.core.blur import SharedBlurProvider, _get_tiled_noise_pixmap
except Exception:
    SharedBlurProvider = None
    _get_tiled_noise_pixmap = None
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.selectbox import VitreSelectBox
from src.vitre_ui.controls.button import VitreButton
from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid
)


class VitreDialogTitleBar(QFrame, VitreElementMixin):
    """Sleek drag-enabled titlebar for frosted glass acrylic dialogs."""
    def __init__(self, dialog: 'VitreDialog', title: str = "", icon_name: str = "app", parent=None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.dialog = dialog
        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._window_start_pos = QPoint()

        if not self._id:
            self.setObjectName("vitreDialogTitleBar")
        self.setFixedHeight(40)
        self.setMouseTracking(True)

        layout = VitreRow(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        # Icon
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)
        self.set_icon(icon_name)

        # Title
        self.title_lbl = QLabel(title)
        self.title_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; background: transparent; border: none;")
        layout.addWidget(self.title_lbl, 1)

        # Close button (✕)
        self.btn_close = QPushButton()
        self.btn_close.setObjectName("vitreDialogCloseBtn")
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(_("Close"))
        self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self.dialog.reject)
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        # Forward mouse events from icon and title labels directly to titlebar
        self.icon_lbl.mousePressEvent = self.mousePressEvent
        self.icon_lbl.mouseMoveEvent = self.mouseMoveEvent
        self.icon_lbl.mouseReleaseEvent = self.mouseReleaseEvent

        self.title_lbl.mousePressEvent = self.mousePressEvent
        self.title_lbl.mouseMoveEvent = self.mouseMoveEvent
        self.title_lbl.mouseReleaseEvent = self.mouseReleaseEvent

        self.update_theme()

    def set_icon(self, icon_name: str):
        theme = self.dialog.theme
        mode = getattr(theme, "mode", "dark") if theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        col = "#0284c7" if mode == "light" else "#38bdf8"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, col, 16))

    def set_title(self, title: str):
        self.title_lbl.setText(title)

    def set_active(self, active: bool):
        self._is_active = bool(active)
        self.update_theme()

    def update_theme(self):
        theme = self.dialog.theme
        mode = getattr(theme, "mode", "dark") if theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")
        is_active = getattr(self.dialog, "_is_active", True)

        if is_light:
            icon_col = "#0f172a" if is_active else "#64748b"
            text_col = "#0f172a" if is_active else "#64748b"
            lead_icon_col = "#0284c7" if is_active else "#64748b"
        else:
            icon_col = "#ffffff" if is_active else "#94a3b8"
            text_col = "#f8fafc" if is_active else "#94a3b8"
            lead_icon_col = "#38bdf8" if is_active else "#94a3b8"

        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.dialog.icon_name, lead_icon_col, 16))
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {text_col}; background: transparent; border: none;")
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", icon_col, 12))
        self.btn_close.setStyleSheet("""
            QPushButton#vitreDialogCloseBtn {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton#vitreDialogCloseBtn:hover {
                background: rgba(239, 68, 68, 0.88);
            }
            QPushButton#vitreDialogCloseBtn:pressed {
                background: #dc2626;
            }
        """)

        bg_col = "rgba(255, 255, 255, 0.18)" if is_light else "rgba(255, 255, 255, 0.03)"
        border_b = "1px solid rgba(0, 0, 0, 0.08)" if is_light else "1px solid rgba(255, 255, 255, 0.08)"
        self.setStyleSheet(f"""
            QFrame#vitreDialogTitleBar {{
                background: {bg_col};
                border-bottom: {border_b};
                border-top-left-radius: 14px;
                border-top-right-radius: 14px;
            }}
        """)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            wh = self.dialog.windowHandle()
            if not wh and self.dialog.isWindow():
                try:
                    self.dialog.winId()
                    wh = self.dialog.windowHandle()
                except Exception:
                    wh = None

            # Ensure token is bound to arvit compositor before initiating move
            token = getattr(self.dialog, "_arvit_token", None)
            if not token and hasattr(self.dialog, "_ensure_compositor_binding"):
                token = self.dialog._ensure_compositor_binding()

            setattr(self.dialog, "_compositor_centered", True)
            if hasattr(self.dialog, "_raise_on_compositor"):
                self.dialog._raise_on_compositor()

            # On Wayland / native compositors, use arvit BEGINMOVE or Qt startSystemMove
            moved_by_sys = False
            if token:
                try:
                    from src.vitre_shell.core.window_move import _send
                    if _send(f"BEGINMOVE:{token}\n", timeout=0.08) == "OK":
                        moved_by_sys = True
                except Exception:
                    pass

            if not moved_by_sys and self.dialog.isWindow() and wh and hasattr(wh, "startSystemMove"):
                try:
                    moved_by_sys = bool(wh.startSystemMove())
                except Exception:
                    moved_by_sys = False

            if moved_by_sys:
                self._start_sys_move_poll()
                event.accept()
                return

            # Fallback to manual Qt dragging for subwindows or when startSystemMove is not available
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.dialog.pos()
            self.dialog.raise_()
            if hasattr(self.dialog, "activateWindow"):
                self.dialog.activateWindow()
            event.accept()
        else:
            super().mousePressEvent(event)

    def _start_sys_move_poll(self):
        self._sys_move_active = True
        self._idle_poll_count = 0
        self._last_polled_pos = None
        if not hasattr(self, "_sys_move_timer") or self._sys_move_timer is None:
            self._sys_move_timer = QTimer(self)
            self._sys_move_timer.setInterval(33)  # ~30 Hz dynamic blur tracking
            self._sys_move_timer.timeout.connect(self._on_sys_move_poll)
        self._sys_move_timer.start()
        self._sync_compositor_pos()

    def _stop_sys_move_poll(self):
        self._sys_move_active = False
        if hasattr(self, "_sys_move_timer") and self._sys_move_timer and self._sys_move_timer.isActive():
            self._sync_compositor_pos()
            self._sys_move_timer.stop()

    def _on_sys_move_poll(self):
        if not getattr(self, "_sys_move_active", False):
            if hasattr(self, "_sys_move_timer") and self._sys_move_timer:
                self._sys_move_timer.stop()
            return

        new_pos = self._sync_compositor_pos()
        if new_pos is not None:
            if self._last_polled_pos is not None and new_pos == self._last_polled_pos:
                self._idle_poll_count = getattr(self, "_idle_poll_count", 0) + 1
            else:
                self._idle_poll_count = 0
                self._last_polled_pos = new_pos
                self.dialog._frosted_set_backdrop_pos(new_pos)
        else:
            self._idle_poll_count = getattr(self, "_idle_poll_count", 0) + 1

        # Check whether LeftButton is still held
        try:
            buttons = QApplication.mouseButtons()
            left_down = bool(buttons & Qt.MouseButton.LeftButton)
        except Exception:
            left_down = True

        # Stop if LeftButton is released and position settled for ~0.5s (15 frames),
        # or after 150 frames (~5s) of continuous zero movement as a failsafe
        if (not left_down and self._idle_poll_count >= 15) or self._idle_poll_count >= 150:
            self._stop_sys_move_poll()

    def _sync_compositor_pos(self) -> Optional[QPoint]:
        # 1. Fast path: If token is already bound to arvit, query POS:<token> directly (0.01ms)
        token = getattr(self.dialog, "_arvit_token", None)
        if token:
            try:
                from src.vitre_shell.core.window_move import _send
                raw = _send(f"POS:{token}\n", timeout=0.08)
                if raw and "," in raw:
                    x_str, y_str = raw.strip().split(",")
                    pos = QPoint(int(x_str), int(y_str))
                    self.dialog._frosted_set_backdrop_pos(pos)
                    return pos
            except Exception:
                pass

        # 2. Delegate to dialog's robust compositor token resolver
        if hasattr(self.dialog, "_ensure_compositor_binding"):
            token = self.dialog._ensure_compositor_binding()
            if token:
                try:
                    from src.vitre_shell.core.window_move import _send
                    raw = _send(f"POS:{token}\n", timeout=0.08)
                    if raw and "," in raw:
                        x_str, y_str = raw.strip().split(",")
                        pos = QPoint(int(x_str), int(y_str))
                        self.dialog._frosted_set_backdrop_pos(pos)
                        return pos
                except Exception:
                    pass

        # 3. Fallback: mapToGlobal for non-Wayland compositors
        try:
            gp = self.dialog.mapToGlobal(QPoint(0, 0))
            if gp is not None and (gp.x() > 0 or gp.y() > 0):
                self.dialog._frosted_set_backdrop_pos(gp)
                return gp
        except Exception:
            pass

        return None

    def mouseMoveEvent(self, event: QMouseEvent):
        if getattr(self, "_is_dragging", False) and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            if not hasattr(self, "_drag_start_pos"):
                self._drag_start_pos = curr
                self._window_start_pos = self.dialog.pos()

            delta = curr - self._drag_start_pos
            new_pos = self._window_start_pos + delta

            is_subwindow = not self.dialog.isWindow()
            if is_subwindow and self.dialog.parentWidget():
                p = self.dialog.parentWidget()
                new_x = max(0, min(new_pos.x(), max(0, p.width() - 100)))
                new_y = max(32, min(new_pos.y(), max(32, p.height() - 50)))
                target_pos = QPoint(new_x, new_y)
            else:
                target_pos = new_pos

            self.dialog.move(target_pos)
            # Instantly update backdrop position in real time as the dialog is moved
            self.dialog._frosted_set_backdrop_pos(self.dialog._get_global_pos(ignore_cache=True))
            event.accept()
        else:
            self._is_dragging = False
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._stop_sys_move_poll()
        if getattr(self, "_is_dragging", False):
            self._is_dragging = False
            self.dialog._frosted_set_backdrop_pos(self.dialog._get_global_pos(ignore_cache=True))
            event.accept()
        else:
            super().mouseReleaseEvent(event)



def _is_valid_widget(widget) -> bool:
    if widget is None:
        return False
    try:
        from src.vitre_ui.core import is_widget_valid
        return is_widget_valid(widget)
    except Exception:
        pass
    try:
        import shiboken6
        if not shiboken6.isValid(widget):
            return False
    except Exception:
        pass
    try:
        _ = widget.parent()
        return True
    except RuntimeError:
        return False
    except Exception:
        return False


class _VitreModalGuardFilter(QObject):
    """
    Modal interaction guard installed on the parent window while a modal VitreDialog is open.
    Enforces:
    1. Blocks any user interactions (clicks, keyboard focus) on the parent window until dialog closes.
    2. Keeps the application window and dialog raised together, with the dialog strictly in front.
    3. Triggers the 'renk titremesi' (attention flash and micro-shake) effect on the dialog when parent is clicked.
    4. Synchronizes activation changes between parent window and dialog.
    """
    def __init__(self, dialog: 'VitreDialog', parent_window: QWidget):
        super().__init__(parent_window)
        self.dialog = dialog
        self.parent_window = parent_window
        self._installed_widgets = set()

    def install(self):
        if not self.parent_window or not _is_valid_widget(self.parent_window):
            return
        try:
            self.parent_window.installEventFilter(self)
            self._installed_widgets.add(self.parent_window)
            for child in self.parent_window.findChildren(QWidget):
                if child.isWindow() or (self.dialog and (child is self.dialog or self.dialog.isAncestorOf(child))):
                    continue
                child.installEventFilter(self)
                self._installed_widgets.add(child)
        except Exception:
            pass

    def uninstall(self):
        for w in list(self._installed_widgets):
            try:
                if _is_valid_widget(w):
                    w.removeEventFilter(self)
            except Exception:
                pass
        self._installed_widgets.clear()

    def eventFilter(self, watched, event):
        if not self.dialog or not _is_valid_widget(self.dialog) or not self.dialog.isVisible():
            return False

        et = event.type()
        if et in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            # Bring parent window and dialog to front together, with dialog strictly in front
            try:
                if hasattr(self.dialog, "_raise_on_compositor"):
                    self.dialog._raise_on_compositor()
                else:
                    if self.parent_window and _is_valid_widget(self.parent_window):
                        self.parent_window.raise_()
                    self.dialog.raise_()
                    if hasattr(self.dialog, "activateWindow"):
                        self.dialog.activateWindow()
                if hasattr(self.dialog, "setFocus"):
                    self.dialog.setFocus()
                if hasattr(self.dialog, "set_active"):
                    self.dialog.set_active(True)
                if hasattr(self.dialog, "trigger_attention_effect"):
                    self.dialog.trigger_attention_effect()
            except Exception:
                pass
            return True  # Block interaction on parent window!

        elif et in (QEvent.Type.WindowActivate, QEvent.Type.ActivationChange):
            try:
                # Ensure dialog stays raised above parent window upon activation
                QTimer.singleShot(0, self._sync_on_activate)
            except Exception:
                pass

        return False

    def _sync_on_activate(self):
        try:
            if self.dialog and _is_valid_widget(self.dialog) and self.dialog.isVisible():
                if hasattr(self.dialog, "_raise_on_compositor"):
                    self.dialog._raise_on_compositor()
                else:
                    self.dialog.raise_()
                if hasattr(self.dialog, "update_parent_focus_sync"):
                    self.dialog.update_parent_focus_sync()
        except Exception:
            pass


class VitreDialog(QDialog, VitreElementMixin):
    """
    Frosted-glass acrylic dialog with live Gaussian blur, 14px rounded corners,
    titlebar, theme responsiveness, and container z-order/focus registration.
    Supports unique ID registration and querying via VitreDialog.getId("element_id").
    """
    def __init__(
        self,
        title: str = "",
        icon_name: str = "app",
        theme=None,
        parent: Optional[QWidget] = None,
        modal: bool = True,
        id: Optional[str] = None,
        **kwargs,
    ):
        # Resolve desktop and container
        desktop = None
        parent_container = None
        curr = parent
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    parent_container = curr
                    desktop = curr.parentWidget()
                    break
                if hasattr(curr, "window_manager") or hasattr(curr, "bridge"):
                    desktop = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        # Verify if desktop is a real desktop workspace surface
        is_embedded_shell = False
        if parent_container is not None and desktop is not None:
            if hasattr(desktop, "window_manager") or hasattr(desktop, "containers") or "desktop" in desktop.__class__.__name__.lower():
                is_embedded_shell = True

        if is_embedded_shell:
            super().__init__(desktop)
            self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        else:
            # Standalone application window: treat as a top-level frameless dialog
            # Ensures it floats freely above its parent window, is never clipped by small parent bounds,
            # and can be freely dragged outside the application window boundaries.
            parent_window = parent.window() if parent else None
            super().__init__(parent_window)
            self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
            self.setWindowModality(Qt.WindowModal if modal else Qt.NonModal)

        self.init_element(id or kwargs.pop("id", None))
        self._parent_container = parent_container

        # Resolve theme & ensure live responsiveness
        if theme is None:
            try:
                from src.vitre_ui.core.theme import VitreTheme
                theme = VitreTheme.current()
            except Exception:
                theme = getattr(parent, "theme", None) or (getattr(desktop, "theme", None) if desktop else None)
        self.theme = theme
        self.icon_name = icon_name
        self._is_modal = modal
        self._is_active = True
        self._flash_intensity = 0.0
        self._flash_animating = False
        self._flash_anim_timer = None
        self._flash_orig_pos = None
        self._modal_guard: Optional[_VitreModalGuardFilter] = None
        self._cached_preview_pixmap: Optional[QPixmap] = None
        self._initial_positioned = False
        self._backdrop_pos: Optional[QPoint] = None

        self.setWindowTitle(title)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(modal)

        # Drop shadow: enhanced elevation reflecting elevated glass card above window
        try:
            from src.vitre_shell.core.config import config as _cfg
            self._shadows_enabled: bool = bool(_cfg.get("theme.shadowsEnabled", True))
        except Exception:
            self._shadows_enabled: bool = True

        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setOffset(0, 10)
        self.shadow.setBlurRadius(36)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")
        accent_hex = getattr(self.theme, "accent", "#0284c7" if is_light else "#38bdf8") or ("#0284c7" if is_light else "#38bdf8")
        acc_c = QColor(accent_hex)
        if is_light:
            self.shadow.setColor(QColor(0, 0, 0, 60))
        else:
            self.shadow.setColor(QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 75))
        self.shadow.setEnabled(self._shadows_enabled)
        self.setGraphicsEffect(self.shadow)

        # Subscribe to theme changes & shadows changes
        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_theme_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("theme_mode_changed", self._on_theme_changed)
            bus.subscribe("shadows_changed", self.set_shadow_enabled)
        except Exception:
            pass

        # Global focus synchronization
        app = QApplication.instance()
        if app:
            try:
                app.focusWindowChanged.connect(self._on_global_focus_changed)
            except Exception:
                pass

        # Layout
        self._root_layout = VitreColumn(self)
        self._root_layout.setContentsMargins(1, 1, 1, 1)
        self._root_layout.setSpacing(0)

        # Titlebar
        self.titlebar = VitreDialogTitleBar(self, title, icon_name, self)
        self._root_layout.addWidget(self.titlebar)

        # Content area
        self.content_widget = QWidget(self)
        self.content_widget.setObjectName("vitreDialogContent")
        self.content_layout = VitreColumn(self.content_widget)
        self.content_layout.setContentsMargins(16, 16, 16, 16)
        self.content_layout.setSpacing(12)
        self._root_layout.addWidget(self.content_widget, 1)

        # Auto register with parent container or host window
        parent_host = self._parent_container or self._find_parent_container()
        if parent_host and hasattr(parent_host, "register_child_dialog"):
            parent_host.register_child_dialog(self, is_modal=modal)

    def _find_parent_container(self):
        """Finds the VitreWindowContainer or VitreWindow hosting this dialog's parent widget."""
        curr = self.parentWidget()
        while curr:
            from src.vitre_shell.window_manager.container import VitreWindowContainer
            if isinstance(curr, VitreWindowContainer) or hasattr(curr, "register_child_dialog"):
                return curr
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        p_win = self.parentWidget().window() if self.parentWidget() else None
        if p_win and hasattr(p_win, "register_child_dialog"):
            return p_win
        return None

    @property
    def is_active(self) -> bool:
        """Returns True if the dialog's application has active focus."""
        return getattr(self, "_is_active", True)

    def set_active(self, active: bool):
        """
        Synchronizes dialog focus state with the application.
        When focused: paints active accent (blue) border.
        When focus leaves application: paints normal subtle border.
        """
        active = bool(active)
        if active == getattr(self, "_is_active", None):
            return
        self._is_active = active

        # Update shadow elevation according to focus
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")
        accent_hex = getattr(self.theme, "accent", "#0284c7" if is_light else "#38bdf8") or ("#0284c7" if is_light else "#38bdf8")
        acc_c = QColor(accent_hex)

        if hasattr(self, "shadow") and self.shadow:
            if is_light:
                self.shadow.setColor(QColor(0, 0, 0, 60 if active else 28))
                self.shadow.setBlurRadius(36 if active else 20)
                self.shadow.setOffset(0, 10 if active else 5)
            else:
                self.shadow.setColor(QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 75) if active else QColor(0, 0, 0, 120))
                self.shadow.setBlurRadius(40 if active else 24)
                self.shadow.setOffset(0, 10 if active else 5)
            self.shadow.setEnabled(self._shadows_enabled)

        if hasattr(self, "titlebar") and self.titlebar:
            if hasattr(self.titlebar, "set_active"):
                self.titlebar.set_active(active)
            else:
                self.titlebar.update()

        self.update()

    def _resolve_active_state(self) -> bool:
        """Determines if this dialog or its application owns active focus."""
        if self._parent_container and hasattr(self._parent_container, "is_active"):
            return bool(self._parent_container.is_active)
        if self.isActiveWindow():
            return True
        parent = self.parentWidget()
        p_win = parent.window() if parent else None
        if p_win:
            if hasattr(p_win, "is_active"):
                return bool(p_win.is_active)
            if hasattr(p_win, "_frosted_active"):
                return bool(p_win._frosted_active)
            if p_win.isActiveWindow():
                return True
            active_w = QApplication.activeWindow()
            if active_w is self or active_w is p_win:
                return True
            if hasattr(p_win, "_child_dialogs") and active_w in p_win._child_dialogs:
                return True
        return False

    def update_parent_focus_sync(self):
        """Synchronizes dialog active border state with parent/application focus."""
        is_active = self._resolve_active_state()
        self.set_active(is_active)

    def _raise_on_compositor(self):
        """Raises this dialog above parent windows on the Wayland compositor."""
        token = getattr(self, "_arvit_token", None)
        if not token and hasattr(self, "_ensure_compositor_binding"):
            token = self._ensure_compositor_binding()
        if token:
            try:
                from src.vitre_shell.core.window_move import _send
                _send(f"FOCUS:{token}\n", timeout=0.08)
            except Exception:
                pass
        self.raise_()
        if hasattr(self, "activateWindow"):
            self.activateWindow()
        if hasattr(self, "setFocus"):
            self.setFocus()

    def center_on_screen(self):
        """Positions the dialog in the center of its screen and updates the compositor and frosted glass backdrop."""
        screen = self.screen() or QApplication.primaryScreen()
        sg = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        cx = max(sg.left() + 10, min(sg.x() + (sg.width() - self.width()) // 2, sg.right() - self.width() - 10))
        cy = max(sg.top() + 30, min(sg.y() + (sg.height() - self.height()) // 2, sg.bottom() - self.height() - 10))
        self.move(cx, cy)
        self._frosted_set_backdrop_pos(QPoint(cx, cy))
        tok = getattr(self, "_arvit_token", None)
        if tok:
            try:
                from src.vitre_shell.core.window_move import _send
                _send(f"SETPOS:{tok}:{cx}:{cy}\n", timeout=0.08)
                _send(f"FOCUS:{tok}\n", timeout=0.08)
            except Exception:
                pass

    def trigger_attention_effect(self):
        """
        Triggers the 'renk titremesi' (attention neon flash pulse and micro-shake)
        effect when the user attempts to interact with the blocked parent window.
        """
        try:
            self._raise_on_compositor()
            self.set_active(True)
        except Exception:
            pass

        if not hasattr(self, "_flash_anim_timer") or self._flash_anim_timer is None:
            self._flash_anim_timer = QTimer(self)
            self._flash_anim_timer.setInterval(16)  # ~60 FPS
            self._flash_anim_timer.timeout.connect(self._step_attention_animation)

        # Record clean original position for shake oscillation
        if not getattr(self, "_flash_animating", False):
            self._flash_orig_pos = self.pos()

        self._flash_animating = True
        self._flash_step = 0
        self._flash_total_steps = 22  # ~350ms duration
        self._flash_intensity = 1.0
        self._flash_anim_timer.start()
        self.update()

    def _step_attention_animation(self):
        self._flash_step += 1
        if self._flash_step > self._flash_total_steps:
            if hasattr(self, "_flash_anim_timer") and self._flash_anim_timer:
                self._flash_anim_timer.stop()
            self._flash_animating = False
            self._flash_intensity = 0.0
            if hasattr(self, "_flash_orig_pos") and self._flash_orig_pos is not None:
                self.move(self._flash_orig_pos)
            self.update()
            return

        t = self._flash_step / float(self._flash_total_steps)
        import math
        # 2 distinct bright neon pulses damped over time
        pulse = abs(math.sin(t * math.pi * 3.0)) * (1.0 - t * 0.75)
        self._flash_intensity = max(0.0, min(1.0, pulse))

        # Smooth horizontal micro-shake: ±3.5px damped oscillation
        shake_offset = int(round(math.sin(t * math.pi * 6.0) * (3.5 * (1.0 - t))))
        if hasattr(self, "_flash_orig_pos") and self._flash_orig_pos is not None:
            self.move(self._flash_orig_pos.x() + shake_offset, self._flash_orig_pos.y())

        self.update()

    def set_title(self, title: str):
        self.setWindowTitle(title)
        self.titlebar.set_title(title)

    def set_icon(self, icon_name: str):
        self.icon_name = icon_name
        self.titlebar.set_icon(icon_name)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if pos.y() <= 44:
                if hasattr(self, "titlebar") and self.titlebar:
                    self.titlebar.mousePressEvent(event)
                    if event.isAccepted():
                        return
        self.raise_()
        if hasattr(self, "activateWindow"):
            self.activateWindow()
        self.set_active(True)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if hasattr(self, "titlebar") and getattr(self.titlebar, "_is_dragging", False):
            self.titlebar.mouseMoveEvent(event)
            if event.isAccepted():
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "_stop_sys_move_poll"):
            self.titlebar._stop_sys_move_poll()
        if hasattr(self, "titlebar") and getattr(self.titlebar, "_is_dragging", False):
            self.titlebar.mouseReleaseEvent(event)
            if event.isAccepted():
                return
        super().mouseReleaseEvent(event)

    def _get_global_pos(self, ignore_cache: bool = False) -> QPoint:
        """Computes the accurate global desktop screen position for blurred wallpaper sampling.
        Uses the dialog's own screen coordinates, never sampling from the parent app's position."""
        if not ignore_cache and getattr(self, "_backdrop_pos", None) is not None:
            return self._backdrop_pos

        # Subwindow inside a VitreWindowContainer on the desktop surface
        if not self.isWindow() and self._parent_container:
            try:
                cg = self._parent_container.geometry()
                return QPoint(cg.x() + self.x(), cg.y() + self.y())
            except Exception:
                pass

        # Subwindow inside parent widget
        if not self.isWindow() and self.parentWidget():
            try:
                gp = self.mapToGlobal(QPoint(0, 0))
                if gp is not None and (gp.x() > 0 or gp.y() > 0):
                    return gp
            except Exception:
                pass

        # For top-level dialogs, mapToGlobal returns screen coordinates
        try:
            gp = self.mapToGlobal(QPoint(0, 0))
            if gp is not None and (gp.x() > 0 or gp.y() > 0):
                return gp
        except Exception:
            pass

        pos = self.pos()
        if pos is not None and (pos.x() > 0 or pos.y() > 0):
            return pos

        # If dialog position is (0, 0) and not yet shown, estimate center on screen
        screen = self.screen() or QApplication.primaryScreen()
        sg = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        cx = sg.x() + (sg.width() - self.width()) // 2
        cy = sg.y() + (sg.height() - self.height()) // 2
        return QPoint(max(10, cx), max(30, cy))

    def _frosted_set_backdrop_pos(self, pos):
        """Updates the cached backdrop position and triggers a clean frosted glass repaint."""
        if pos is None:
            return
        try:
            qp = QPoint(int(pos[0]), int(pos[1])) if not isinstance(pos, QPoint) else pos
        except Exception:
            return
        if getattr(self, "_backdrop_pos", None) == qp:
            return
        self._backdrop_pos = qp
        try:
            self.repaint()
        except Exception:
            self.update()

    def update_backdrop_position(self, pos: Optional[QPoint] = None):
        """Forces an immediate refresh of the backdrop position and frosted glass slice."""
        if pos is not None:
            self._backdrop_pos = pos if isinstance(pos, QPoint) else QPoint(int(pos[0]), int(pos[1]))
        else:
            self._backdrop_pos = self._get_global_pos(ignore_cache=True)
        try:
            self.repaint()
        except Exception:
            self.update()

    def moveEvent(self, event):
        super().moveEvent(event)
        if not getattr(self, "_flash_animating", False):
            self._flash_orig_pos = self.pos()
        self._frosted_set_backdrop_pos(self._get_global_pos(ignore_cache=True))

    def showEvent(self, event):
        if not getattr(self, "_initial_positioned", False):
            self._initial_positioned = True
            if self.height() <= 40:
                self.adjustSize()
            p = self.parentWidget()
            is_subwindow = not self.isWindow()
            if self._parent_container:
                cg = self._parent_container.geometry()
                cx = cg.x() + (cg.width() - self.width()) // 2
                cy = cg.y() + (cg.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
                self._backdrop_pos = QPoint(max(10, cx), max(40, cy))
            elif is_subwindow and p:
                cx = (p.width() - self.width()) // 2
                cy = (p.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
                try:
                    self._backdrop_pos = p.mapToGlobal(QPoint(max(10, cx), max(40, cy)))
                except Exception:
                    self._backdrop_pos = QPoint(max(10, cx), max(40, cy))
            else:
                # Top-level dialog: center on screen as requested
                pw = p.window() if p else None
                screen = self.screen() or (pw.screen() if pw and hasattr(pw, "screen") else None) or QApplication.primaryScreen()
                sg = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
                cx = sg.x() + (sg.width() - self.width()) // 2
                cy = sg.y() + (sg.height() - self.height()) // 2
                # Clamp within visible screen boundaries
                cx = max(sg.left() + 10, min(cx, sg.right() - self.width() - 10))
                cy = max(sg.top() + 30, min(cy, sg.bottom() - self.height() - 10))
                self.move(cx, cy)
                self._backdrop_pos = QPoint(cx, cy)

        super().showEvent(event)
        try:
            from src.vitre_shell.core.blur import enable_window_blur
            enable_window_blur(self, "vitre-dialog")
        except Exception:
            pass

        self.raise_()
        if hasattr(self, "activateWindow"):
            self.activateWindow()

        # Install modal interaction guard on parent window
        if self._is_modal:
            p_win = self.parentWidget().window() if self.parentWidget() else None
            if p_win and p_win is not self:
                if not hasattr(self, "_modal_guard") or self._modal_guard is None:
                    self._modal_guard = _VitreModalGuardFilter(self, p_win)
                self._modal_guard.install()

        # Auto register with parent container or host window
        parent_host = self._parent_container or self._find_parent_container()
        if parent_host and hasattr(parent_host, "register_child_dialog"):
            parent_host.register_child_dialog(self, is_modal=self._is_modal)

        self._frosted_set_backdrop_pos(self._backdrop_pos or self._get_global_pos(ignore_cache=True))
        self.update_parent_focus_sync()
        self.update()
        QTimer.singleShot(30, self._ensure_compositor_binding)
        QTimer.singleShot(100, self._ensure_compositor_binding)
        QTimer.singleShot(250, self._ensure_compositor_binding)
        QTimer.singleShot(60, self._sync_initial_compositor_pos)
        QTimer.singleShot(120, self._update_cached_pixmap)

    def _ensure_compositor_binding(self) -> Optional[str]:
        """Pre-binds this dialog window to an arvit compositor token so POS queries during drag are instant (0.01ms)."""
        if getattr(self, "_arvit_token", None):
            return self._arvit_token
        try:
            from src.vitre_shell.core.window_move import _send
            raw = _send("WINDOWS\n", timeout=0.15)
            if not raw or not raw.startswith("["):
                return None

            import json
            items = json.loads(raw)
            if not items:
                return None

            dw = self.width()
            dh = self.height()
            title = (self.windowTitle() or "").strip()

            # Identify parent window dimensions to avoid false matches
            p = self.parentWidget()
            pw = p.window() if p else None
            pw_w = pw.width() if pw and pw is not self else -1
            pw_h = pw.height() if pw and pw is not self else -1

            best_item = None
            best_score = -1

            for it in items:
                it_w = int(it.get("width", 0))
                it_h = int(it.get("height", 0))
                it_title = (it.get("title") or "").strip()
                it_focused = bool(it.get("focused", False))

                # Do not match the parent application window
                if pw_w > 0 and pw_h > 0 and abs(it_w - pw_w) <= 2 and abs(it_h - pw_h) <= 2:
                    if abs(dw - pw_w) > 10 or abs(dh - pw_h) > 10:
                        continue

                score = 0

                # 1. Size match: dialog geometry is unique
                if abs(it_w - dw) <= 4 and abs(it_h - dh) <= 4:
                    score += 60
                elif abs(it_w - dw) <= 16 and abs(it_h - dh) <= 16:
                    score += 30

                # 2. Title match: exact or substring match
                if title and it_title == title:
                    score += 50
                elif title and (title in it_title or it_title in title):
                    score += 25

                # 3. Focus match: currently focused surface
                if it_focused:
                    score += 20

                if score > best_score:
                    best_score = score
                    best_item = it

            if best_item and best_score >= 40:
                win_id = best_item.get("id")
                if win_id:
                    import uuid
                    new_tok = f"dlg_{uuid.uuid4().hex[:10]}"
                    if _send(f"BIND:{new_tok}:{win_id}\n", timeout=0.08) == "OK":
                        self._arvit_token = new_tok
                        item_x = int(best_item.get("x", 0))
                        item_y = int(best_item.get("y", 0))
                        # Position in the screen center on compositor if window is at (0, 0)
                        if not getattr(self, "_compositor_centered", False) and (item_x <= 0 and item_y <= 0):
                            screen = self.screen() or QApplication.primaryScreen()
                            sg = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
                            cx = max(sg.left() + 10, min(sg.x() + (sg.width() - self.width()) // 2, sg.right() - self.width() - 10))
                            cy = max(sg.top() + 30, min(sg.y() + (sg.height() - self.height()) // 2, sg.bottom() - self.height() - 10))
                            _send(f"SETPOS:{new_tok}:{cx}:{cy}\n", timeout=0.08)
                            _send(f"FOCUS:{new_tok}\n", timeout=0.08)
                            self._compositor_centered = True
                            self.move(cx, cy)
                            self._frosted_set_backdrop_pos(QPoint(cx, cy))
                        else:
                            cpos = QPoint(item_x, item_y)
                            self._frosted_set_backdrop_pos(cpos)
                        return new_tok
        except Exception:
            pass
        return None

    def _sync_initial_compositor_pos(self):
        try:
            if hasattr(self, "titlebar") and hasattr(self.titlebar, "_sync_compositor_pos"):
                cpos = self.titlebar._sync_compositor_pos()
                if cpos and (cpos.x() > 0 or cpos.y() > 0):
                    self._frosted_set_backdrop_pos(cpos)
        except Exception:
            pass

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "_sys_move_timer") and self.titlebar._sys_move_timer:
            self.titlebar._sys_move_timer.stop()
        if hasattr(self, "_arvit_token") and self._arvit_token:
            try:
                from src.vitre_shell.core.window_move import _send
                _send(f"UNBIND:{self._arvit_token}\n", timeout=0.05)
            except Exception:
                pass
            self._arvit_token = None
        self._compositor_centered = False
        self._initial_positioned = False
        if hasattr(self, "_flash_anim_timer") and self._flash_anim_timer:
            self._flash_anim_timer.stop()
            self._flash_animating = False
        if hasattr(self, "_modal_guard") and self._modal_guard:
            self._modal_guard.uninstall()
        parent_host = self._parent_container or self._find_parent_container()
        if parent_host and hasattr(parent_host, "unregister_child_dialog"):
            parent_host.unregister_child_dialog(self)

    def set_shadow_enabled(self, enabled: bool):
        """Toggles dialog drop shadow on or off in response to system settings."""
        self._shadows_enabled = bool(enabled)
        if hasattr(self, "shadow") and self.shadow:
            self.shadow.setEnabled(self._shadows_enabled)
        self.update()

    def _on_theme_changed(self, pal=None):
        try:
            from src.vitre_ui.core.theme import VitreTheme
            self.theme = pal or VitreTheme.current()
        except Exception:
            pass
        self.update_theme()

    def update_theme(self):
        if hasattr(self, "titlebar") and self.titlebar:
            self.titlebar.update_theme()
        if hasattr(self, "_apply_theme_styling") and callable(self._apply_theme_styling):
            try:
                self._apply_theme_styling()
            except Exception:
                pass
        self.update()

    def closeEvent(self, event):
        if hasattr(self, "_flash_anim_timer") and self._flash_anim_timer:
            self._flash_anim_timer.stop()
            self._flash_animating = False
        if hasattr(self, "_modal_guard") and self._modal_guard:
            self._modal_guard.uninstall()
        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.unsubscribe(self._on_theme_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("theme_mode_changed", self._on_theme_changed)
            bus.unsubscribe("shadows_changed", self.set_shadow_enabled)
        except Exception:
            pass
        try:
            app = QApplication.instance()
            if app:
                app.focusWindowChanged.disconnect(self._on_global_focus_changed)
        except Exception:
            pass
        parent_host = self._parent_container or self._find_parent_container()
        if parent_host and hasattr(parent_host, "unregister_child_dialog"):
            parent_host.unregister_child_dialog(self)
        super().closeEvent(event)

    def _update_cached_pixmap(self):
        try:
            if self.isVisible() and self.width() > 0 and self.height() > 0:
                self._cached_preview_pixmap = self.grab()
        except Exception:
            pass

    def changeEvent(self, event):
        if event.type() == QEvent.Type.ActivationChange:
            self.update_parent_focus_sync()
        elif event.type() == QEvent.Type.WindowDeactivate:
            if hasattr(self, "titlebar") and hasattr(self.titlebar, "_stop_sys_move_poll"):
                self.titlebar._stop_sys_move_poll()
        super().changeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        theme = self.theme
        if theme is None:
            try:
                from src.vitre_ui.core.theme import VitreTheme
                theme = VitreTheme.current()
            except Exception:
                pass

        mode = getattr(theme, "mode", "dark") if theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        accent_hex = getattr(theme, "accent", "#0284c7" if is_light else "#38bdf8") or ("#0284c7" if is_light else "#38bdf8")
        acc_c = QColor(accent_hex)

        rect = self.rect()
        adj_rect = rect.adjusted(0, 0, -1, -1)
        r = 14.0

        is_active = getattr(self, "_is_active", True)
        flash_int = getattr(self, "_flash_intensity", 0.0)

        # Resolve active vs inactive border color and width
        if is_active:
            bw = 2.0 + (1.5 * flash_int)
            if flash_int > 0.0:
                # Interpolate border color towards luminous specular cyan/white
                flash_r = int(acc_c.red() + (255 - acc_c.red()) * 0.5 * flash_int)
                flash_g = int(acc_c.green() + (255 - acc_c.green()) * 0.5 * flash_int)
                flash_b = int(acc_c.blue() + (255 - acc_c.blue()) * 0.5 * flash_int)
                border_color = QColor(min(255, flash_r), min(255, flash_g), min(255, flash_b))
            else:
                border_color = acc_c
        else:
            bw = 1.0
            border_color = QColor(0, 0, 0, 24) if is_light else QColor(255, 255, 255, 36)

        # In dark mode: elevated acrylic tint (185 alpha) over real Gaussian blurred wallpaper
        # In light mode: elevated acrylic tint (155 alpha) over real Gaussian blurred wallpaper
        if is_light:
            dialog_tint = QColor(255, 255, 255, 155 if blur_on else 252)
        else:
            dialog_tint = QColor(15, 23, 42, 185 if blur_on else 248)

        desktop_pos = self._get_global_pos()

        # Paint outer attention glow ring when flashing
        if flash_int > 0.0:
            glow_pen = QPen(QColor(acc_c.red(), acc_c.green(), acc_c.blue(), int(160 * flash_int)), bw + 3.0)
            painter.setPen(glow_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(1, 1, -2, -2), r, r)

        # 1. Authentic Vitre Frosted Glass & Blur Painting (SharedBlurProvider)
        painted_blur = False
        if SharedBlurProvider is not None and blur_on:
            try:
                compositor_active = getattr(self, "_compositor_blur_active", False)
                SharedBlurProvider.paint_frosted_glass(
                    painter=painter,
                    rect=rect,
                    global_pos=desktop_pos,
                    tint_color=dialog_tint,
                    border_color=border_color,
                    corner_radius=r,
                    blur_enabled=blur_on,
                    border_width=bw,
                    compositor_blur=compositor_active,
                )
                painted_blur = True
            except Exception:
                painted_blur = False

        if not painted_blur:
            # Fallback when blur cache is not available
            path = QPainterPath()
            path.addRoundedRect(adj_rect, r, r)
            painter.setClipPath(path)

            grad = QLinearGradient(0, 0, 0, rect.height())
            if is_light:
                grad.setColorAt(0.0, QColor(255, 255, 255, 246))
                grad.setColorAt(0.35, QColor(248, 250, 254, 238))
                grad.setColorAt(1.0, QColor(238, 243, 250, 246))
            else:
                grad.setColorAt(0.0, QColor(26, 36, 58, 240))
                grad.setColorAt(0.35, QColor(18, 26, 44, 234))
                grad.setColorAt(1.0, QColor(12, 17, 30, 245))
            painter.fillRect(rect, grad)

            if _get_tiled_noise_pixmap is not None:
                try:
                    noise_pm = _get_tiled_noise_pixmap(rect.width(), rect.height())
                    if noise_pm and not noise_pm.isNull():
                        old_op = painter.compositionMode()
                        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
                        painter.drawPixmap(rect, noise_pm)
                        painter.setCompositionMode(old_op)
                except Exception:
                    pass

            painter.setClipping(False)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(border_color, bw))
            border_rect = rect.adjusted(int(bw / 2), int(bw / 2), -int(bw / 2) - 1, -int(bw / 2) - 1) if bw > 1.0 else adj_rect
            painter.drawRoundedRect(border_rect, r, r)

        # 2. Enhanced Inner Window Emphasis: Ambient Light Gradient (Smoothly covers full dialog)
        ambient = QRadialGradient(rect.width() * 0.45, -20, max(rect.width(), rect.height()) * 0.85)
        if is_light:
            ambient.setColorAt(0.0, QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 20 if is_active else 8))
            ambient.setColorAt(0.35, QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 6 if is_active else 2))
            ambient.setColorAt(1.0, QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 0))
        else:
            ambient.setColorAt(0.0, QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 24 if is_active else 10))
            ambient.setColorAt(0.35, QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 8 if is_active else 3))
            ambient.setColorAt(1.0, QColor(acc_c.red(), acc_c.green(), acc_c.blue(), 0))
        painter.fillRect(rect, ambient)

        # 3. Specular Top Edge Light Reflection (Physical Beveled Glass Edge)
        specular_rect = QRect(rect.x() + int(r), rect.y(), rect.width() - int(r * 2), 2)
        specular_grad = QLinearGradient(specular_rect.left(), 0, specular_rect.right(), 0)
        if is_light:
            specular_grad.setColorAt(0.0, QColor(255, 255, 255, 0))
            specular_grad.setColorAt(0.2, QColor(255, 255, 255, 170))
            specular_grad.setColorAt(0.8, QColor(255, 255, 255, 170))
            specular_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        else:
            specular_grad.setColorAt(0.0, QColor(255, 255, 255, 0))
            specular_grad.setColorAt(0.2, QColor(255, 255, 255, 75))
            specular_grad.setColorAt(0.8, QColor(255, 255, 255, 75))
            specular_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(specular_rect, specular_grad)

        # 4. Subtle Inner Contrast Hairline
        inner_path = QPainterPath()
        inner_path.addRoundedRect(rect.adjusted(1, 1, -2, -2), r - 1.0, r - 1.0)
        inner_pen = QPen(QColor(255, 255, 255, 80 if is_light else 18), 1.0)
        painter.setPen(inner_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(inner_path)


class VitreFileDialog(VitreDialog):
    """
    Modern Frosted-Glass Acrylic File/Folder Picker Dialog matching Vitre aesthetics.
    """
    file_selected = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = "",
        save_mode: bool = False,
        select_folder: bool = False,
        multiple_files: bool = False,
        theme=None
    ):
        if title:
            dlg_title = _(title)
        else:
            dlg_title = _("Save File") if save_mode else (_("Select Folder") if select_folder else _("Select File"))
        super().__init__(title=dlg_title, icon_name="folder", theme=theme, parent=parent, modal=True)
        self.resize(760, 520)
        self.setMinimumSize(620, 420)
        self.save_mode = save_mode
        self.select_folder = select_folder
        self.multiple_files = multiple_files
        self.selected_path: Optional[str] = None
        self.selected_paths: List[str] = []

        # Parse directory and optional pre-selected filename
        self._init_filename = ""
        if directory and os.path.exists(directory):
            p_dir = Path(directory).resolve()
            if p_dir.is_file():
                self._init_filename = p_dir.name
                self.current_dir = p_dir.parent
            else:
                self.current_dir = p_dir
        else:
            self.current_dir = Path.home().resolve()

        # Parse filters
        self.filter_str = filter_str
        self._parsed_exts = self._parse_filter_extensions(filter_str)

        self._build_ui()
        self._refresh_file_list()

    def _parse_filter_extensions(self, filter_str: str) -> List[str]:
        exts = []
        if not filter_str:
            return exts
        import re
        matches = re.findall(r"\*\.([a-zA-Z0-9]+)", filter_str)
        return [f".{m.lower()}" for m in matches]

    def _build_ui(self):
        splitter = QSplitter(Qt.Horizontal, self.content_widget)
        splitter.setHandleWidth(2)

        # 1. Left Sidebar: Places
        left_pane = QWidget(splitter)
        left_layout = VitreColumn(left_pane)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(4)

        self.lbl_places = QLabel(_("Places"))
        self.lbl_places.setObjectName("filePlacesLabel")
        left_layout.addWidget(self.lbl_places)

        self.places_list = QListWidget(left_pane)
        self.places_list.setFixedWidth(160)
        self.places_list.setObjectName("filePlacesList")
        self._populate_places()
        self.places_list.itemClicked.connect(self._on_place_clicked)
        left_layout.addWidget(self.places_list, 1)

        splitter.addWidget(left_pane)

        # 2. Right Pane: Navigation, File List, and Action Buttons
        right_pane = QWidget(splitter)
        right_layout = VitreColumn(right_pane)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(8)

        # Top Nav Bar
        nav_bar = VitreRow()
        nav_bar.setSpacing(6)

        self.btn_up = QPushButton()
        self.btn_up.setObjectName("fileDialogUpBtn")
        self.btn_up.setFixedSize(46, 34)
        self.btn_up.setIconSize(QSize(16, 16))
        self.btn_up.setToolTip(_("Up One Level"))
        self.btn_up.setIcon(SvgIconHelper.icon("arrow_up", "#38bdf8", 16))
        self.btn_up.clicked.connect(self._go_up)
        nav_bar.addWidget(self.btn_up)

        self.path_edit = QLineEdit(str(self.current_dir))
        self.path_edit.setFixedHeight(34)
        self.path_edit.setPlaceholderText(_("Search or enter path..."))
        self.path_edit.returnPressed.connect(self._on_path_edit_entered)
        nav_bar.addWidget(self.path_edit, 1)

        right_layout.addLayout(nav_bar)

        # File List
        self.file_list = QListWidget(right_pane)
        self.file_list.setObjectName("fileItemsList")
        if self.multiple_files:
            self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.file_list.itemDoubleClicked.connect(self._on_file_double_clicked)
        self.file_list.itemSelectionChanged.connect(self._on_selection_changed)
        right_layout.addWidget(self.file_list, 1)

        # Bottom Filename & Actions Container (Clean two-row layout)
        bottom_container = VitreColumn()
        bottom_container.setSpacing(10)
        bottom_container.setContentsMargins(0, 4, 0, 0)

        # Row 1: File Name row (Expands across full width)
        fn_row = VitreRow()
        fn_row.setSpacing(10)

        self.lbl_fn = QLabel(_("File Name:"))
        self.lbl_fn.setObjectName("fileDialogFnLabel")
        fn_row.addWidget(self.lbl_fn)

        self.fn_edit = QLineEdit(self._init_filename)
        self.fn_edit.setFixedHeight(34)
        self.fn_edit.setPlaceholderText(_("File name..."))
        self.fn_edit.returnPressed.connect(self._confirm_selection)
        fn_row.addWidget(self.fn_edit, 1)

        bottom_container.addLayout(fn_row)

        # Row 2: Filter Combo (Left) + Actions (Right)
        actions_row = VitreRow()
        actions_row.setSpacing(10)

        # Filter combo (VitreSelectBox with theme reactivity and acrylic popup)
        raw_filters = [f.strip() for f in self.filter_str.split(";;") if f.strip()]
        if not raw_filters:
            raw_filters = [f"{_('All Files')} (*.*)"]
        self.combo_filter = VitreSelectBox(theme=self.theme, parent=right_pane)
        self.combo_filter.setFixedHeight(34)
        self.combo_filter.setMinimumWidth(220)
        for f in raw_filters:
            self.combo_filter.addItem(f)
        self._parsed_exts = self._parse_filter_extensions(raw_filters[0])
        self.combo_filter.currentIndexChanged.connect(self._on_filter_changed)
        actions_row.addWidget(self.combo_filter)

        actions_row.addStretch(1)

        self.btn_cancel = VitreButton(
            text=_("Cancel"),
            variant="secondary",
            size="medium",
            parent=right_pane
        )
        self.btn_cancel.setMinimumWidth(85)
        self.btn_cancel.clicked.connect(self.reject)
        actions_row.addWidget(self.btn_cancel)

        ok_text = _("Save") if self.save_mode else (_("Select") if self.select_folder else _("Open"))
        self.btn_ok = VitreButton(
            text=ok_text,
            variant="primary",
            size="medium",
            parent=right_pane
        )
        self.btn_ok.setMinimumWidth(95)
        self.btn_ok.clicked.connect(self._confirm_selection)
        actions_row.addWidget(self.btn_ok)

        bottom_container.addLayout(actions_row)
        right_layout.addLayout(bottom_container)
        splitter.addWidget(right_pane)

        self.content_layout.addWidget(splitter, 1)

        self._apply_theme_styling()

    def _on_filter_changed(self, index: int):
        f_text = self.combo_filter.itemText(index)
        self._parsed_exts = self._parse_filter_extensions(f_text)
        self._refresh_file_list()

    def _populate_places(self):
        self.places_list.clear()
        home = Path.home()

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")
        icon_color = "#0284c7" if is_light else "#38bdf8"

        def _get_user_dir(names: List[str]) -> Optional[Path]:
            for n in names:
                p = home / n
                if p.exists() and p.is_dir():
                    return p
            return None

        places = [
            (_("Home"), home, "home"),
            (_("Desktop"), _get_user_dir(["Desktop", "Masaüstü"]) or (home / "Desktop"), "monitor"),
            (_("Documents"), _get_user_dir(["Documents", "Belgeler"]) or (home / "Documents"), "file_text"),
            (_("Downloads"), _get_user_dir(["Downloads", "İndirilenler"]) or (home / "Downloads"), "download"),
            (_("Pictures"), _get_user_dir(["Pictures", "Resimler"]) or (home / "Pictures"), "image"),
            (_("Music"), _get_user_dir(["Music", "Müzik"]) or (home / "Music"), "audio"),
            (_("Videos"), _get_user_dir(["Videos", "Videolar"]) or (home / "Videos"), "video"),
        ]
        for name, p, icon_name in places:
            if p and p.exists():
                item = QListWidgetItem(SvgIconHelper.icon(icon_name, icon_color, 16), name)
                item.setData(Qt.UserRole, str(p))
                self.places_list.addItem(item)

    def _on_place_clicked(self, item: QListWidgetItem):
        path_str = item.data(Qt.UserRole)
        if path_str and os.path.isdir(path_str):
            self.current_dir = Path(path_str)
            self.path_edit.setText(str(self.current_dir))
            self._refresh_file_list()

    def _go_up(self):
        parent = self.current_dir.parent
        if parent and parent != self.current_dir and parent.exists():
            self.current_dir = parent
            self.path_edit.setText(str(self.current_dir))
            self._refresh_file_list()

    def _on_path_edit_entered(self):
        cand = Path(self.path_edit.text().strip())
        if cand.exists() and cand.is_dir():
            self.current_dir = cand
            self._refresh_file_list()
        else:
            self.path_edit.setText(str(self.current_dir))

    def _refresh_file_list(self):
        self.file_list.clear()
        try:
            entries = sorted(list(self.current_dir.iterdir()), key=lambda e: (not e.is_dir(), e.name.lower()))
        except Exception:
            return

        for entry in entries:
            try:
                name = entry.name
                if name.startswith(".") and not name.startswith(".."):
                    continue  # skip hidden
                if entry.is_dir():
                    item = QListWidgetItem(SvgIconHelper.icon("folder", "#f59e0b", 16), name)
                    item.setData(Qt.UserRole, str(entry))
                    self.file_list.addItem(item)
                elif not self.select_folder:
                    ext = entry.suffix.lower()
                    if self._parsed_exts and ext not in self._parsed_exts:
                        continue
                    item = QListWidgetItem(SvgIconHelper.icon("file", "#38bdf8", 16), name)
                    item.setData(Qt.UserRole, str(entry))
                    self.file_list.addItem(item)
            except Exception:
                continue

        if self.file_list.count() == 0:
            empty_item = QListWidgetItem(SvgIconHelper.icon("folder", "#94a3b8", 16), _("This folder is empty"))
            empty_item.setFlags(Qt.NoItemFlags)
            self.file_list.addItem(empty_item)

    def _on_selection_changed(self):
        items = self.file_list.selectedItems()
        if not items:
            return
        if self.multiple_files and len(items) > 1:
            valid_names = []
            for item in items:
                path_str = item.data(Qt.UserRole)
                if path_str:
                    p = Path(path_str)
                    if not p.is_dir():
                        valid_names.append(f'"{p.name}"')
            if valid_names:
                self.fn_edit.setText(" ".join(valid_names))
        else:
            item = items[0]
            path_str = item.data(Qt.UserRole)
            if path_str:
                p = Path(path_str)
                if not p.is_dir() or self.select_folder:
                    self.fn_edit.setText(p.name)

    def _on_file_double_clicked(self, item: QListWidgetItem):
        path_str = item.data(Qt.UserRole)
        if not path_str:
            return
        p = Path(path_str)
        if p.is_dir():
            if self.select_folder and self.fn_edit.text() == p.name:
                self.selected_path = str(p)
                self.file_selected.emit(self.selected_path)
                self.accept()
            else:
                self.current_dir = p
                self.path_edit.setText(str(self.current_dir))
                self._refresh_file_list()
        else:
            self.selected_path = str(p)
            self.file_selected.emit(self.selected_path)
            self.accept()

    def _confirm_selection(self):
        if self.select_folder:
            selected_items = self.file_list.selectedItems()
            if selected_items:
                path_str = selected_items[0].data(Qt.UserRole)
                if path_str and Path(path_str).is_dir():
                    self.selected_path = path_str
                    self.file_selected.emit(self.selected_path)
                    self.accept()
                    return
            self.selected_path = str(self.current_dir)
            self.file_selected.emit(self.selected_path)
            self.accept()
            return

        if self.multiple_files:
            selected_items = self.file_list.selectedItems()
            valid_paths = [
                str(item.data(Qt.UserRole))
                for item in selected_items
                if item.data(Qt.UserRole) and not Path(item.data(Qt.UserRole)).is_dir()
            ]
            if valid_paths:
                self.selected_paths = valid_paths
                self.selected_path = valid_paths[0]
                self.file_selected.emit(self.selected_path)
                self.accept()
                return

        fn = self.fn_edit.text().strip()
        if not fn:
            return

        if self.multiple_files:
            import shlex
            try:
                tokens = shlex.split(fn)
            except Exception:
                tokens = [fn]
            found = []
            for tok in tokens:
                target = self.current_dir / tok
                if target.exists() and not target.is_dir():
                    found.append(str(target))
            if found:
                self.selected_paths = found
                self.selected_path = found[0]
                self.file_selected.emit(self.selected_path)
                self.accept()
                return

        target = self.current_dir / fn
        if self.save_mode:
            if not target.suffix and self._parsed_exts:
                target = target.with_suffix(self._parsed_exts[0])
            self.selected_path = str(target)
            self.selected_paths = [self.selected_path]
            self.file_selected.emit(self.selected_path)
            self.accept()
            return
        elif target.exists():
            self.selected_path = str(target)
            self.selected_paths = [self.selected_path]
            self.file_selected.emit(self.selected_path)
            self.accept()

    def update_theme(self):
        super().update_theme()
        self._apply_theme_styling()

    def _apply_theme_styling(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")
        bg_card = "rgba(255, 255, 255, 0.65)" if is_light else "rgba(10, 16, 28, 0.55)"
        bg_sidebar = "rgba(245, 247, 250, 0.55)" if is_light else "rgba(10, 16, 28, 0.35)"
        border_col = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        text_main = "#0f172a" if is_light else "#f8fafc"
        text_muted = "#64748b" if is_light else "#94a3b8"
        accent_color = getattr(self.theme, "accent", "#0284c7" if is_light else "#38bdf8") or ("#0284c7" if is_light else "#38bdf8")

        style = f"""
            QListWidget#filePlacesList {{
                background: {bg_sidebar};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_main};
                padding: 4px;
            }}
            QListWidget#fileItemsList {{
                background: {bg_card};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_main};
                padding: 4px;
            }}
            QListWidget::item {{
                height: 28px;
                border-radius: 4px;
                padding-left: 6px;
            }}
            QListWidget::item:hover {{
                background: rgba(56, 189, 248, 0.15);
            }}
            QListWidget::item:selected {{
                background: rgba(2, 132, 199, 0.35);
                color: #ffffff;
            }}
            QLineEdit {{
                background: {bg_card};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_main};
                padding: 0px 10px;
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border: 1.5px solid {accent_color};
            }}
            QPushButton#fileDialogUpBtn {{
                background: {bg_sidebar};
                border: 1px solid {border_col};
                border-radius: 8px;
                padding: 0px;
            }}
            QPushButton#fileDialogUpBtn:hover {{
                background: rgba(56, 189, 248, 0.20);
                border-color: {accent_color};
            }}
            QLabel#fileDialogFnLabel {{
                color: {text_main};
                font-size: 13px;
                font-weight: 500;
                min-width: 65px;
                background: transparent;
            }}
            QLabel#filePlacesLabel {{
                color: {text_muted};
                font-size: 11px;
                font-weight: 700;
                padding: 2px 6px;
                background: transparent;
            }}
            QScrollBar:vertical {{
                border: none;
                background: transparent;
                width: 6px;
                margin: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(148, 163, 184, 0.35);
                min-height: 24px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: rgba(56, 189, 248, 0.65);
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                background: transparent;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
            QScrollBar:horizontal {{
                border: none;
                background: transparent;
                height: 6px;
                margin: 0px;
            }}
            QScrollBar::handle:horizontal {{
                background: rgba(148, 163, 184, 0.35);
                min-width: 24px;
                border-radius: 3px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: rgba(56, 189, 248, 0.65);
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
                background: transparent;
            }}
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
                background: transparent;
            }}
        """
        self.setStyleSheet(style)
        if hasattr(self, "btn_up") and self.btn_up:
            up_col = "#0284c7" if is_light else "#38bdf8"
            self.btn_up.setIcon(SvgIconHelper.icon("arrow_up", up_col, 16))
        if hasattr(self, "combo_filter") and self.combo_filter:
            self.combo_filter.update_theme(self.theme)
        if hasattr(self, "btn_cancel") and hasattr(self.btn_cancel, "apply_palette"):
            self.btn_cancel.apply_palette(self.theme)
        if hasattr(self, "btn_ok") and hasattr(self.btn_ok, "apply_palette"):
            self.btn_ok.apply_palette(self.theme)
        if hasattr(self, "places_list") and self.places_list:
            self._populate_places()

    @classmethod
    def getOpenFileName(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = ""
    ) -> Tuple[str, str]:
        """Convenience method matching QFileDialog.getOpenFileName signature."""
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)
        dlg = cls(parent=parent, title=title or _("Select File"), directory=directory, filter_str=filter_str, save_mode=False, theme=theme)
        if dlg.exec() == QDialog.Accepted and dlg.selected_path:
            return (dlg.selected_path, filter_str)
        return ("", "")

    @classmethod
    def getOpenFileNames(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = ""
    ) -> Tuple[List[str], str]:
        """Convenience method matching QFileDialog.getOpenFileNames signature."""
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)
        dlg = cls(
            parent=parent,
            title=title or _("Select Files"),
            directory=directory,
            filter_str=filter_str,
            save_mode=False,
            multiple_files=True,
            theme=theme,
        )
        if dlg.exec() == QDialog.Accepted:
            if getattr(dlg, "selected_paths", None):
                return (dlg.selected_paths, filter_str)
            elif dlg.selected_path:
                return ([dlg.selected_path], filter_str)
        return ([], "")

    @classmethod
    def getSaveFileName(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = ""
    ) -> Tuple[str, str]:
        """Convenience method matching QFileDialog.getSaveFileName signature."""
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)
        dlg = cls(parent=parent, title=title or _("Save File"), directory=directory, filter_str=filter_str, save_mode=True, theme=theme)
        if dlg.exec() == QDialog.Accepted and dlg.selected_path:
            return (dlg.selected_path, filter_str)
        return ("", "")

    @classmethod
    def getExistingDirectory(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = ""
    ) -> str:
        """Convenience method matching QFileDialog.getExistingDirectory signature."""
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)
        dlg = cls(parent=parent, title=title or _("Select Folder"), directory=directory, filter_str="", save_mode=False, select_folder=True, theme=theme)
        if dlg.exec() == QDialog.Accepted and dlg.selected_path:
            return dlg.selected_path
        return ""


class VitreColorDialog(VitreDialog):
    """
    Modern acrylic frosted glass color picker matching Vitre OS aesthetic.
    Features:
      - 24 curated preset color swatches (Tailwind/Vitre color harmony)
      - Live dual-color preview (Previous vs. New color)
      - Interactive R, G, B sliders with numeric inputs and dynamic gradient bars
      - Direct Hex code input (#RRGGBB)
      - Drop-in static method: VitreColorDialog.getColor(initial_color, parent, title) -> QColor
    """
    PRESET_COLORS = [
        "#000000", "#1e293b", "#475569", "#94a3b8", "#cbd5e1", "#ffffff",
        "#ef4444", "#f97316", "#f59e0b", "#eab308", "#84cc16", "#10b981",
        "#14b8a6", "#06b6d4", "#0284c7", "#3b82f6", "#6366f1", "#8b5cf6",
        "#a855f7", "#d946ef", "#ec4899", "#f43f5e", "#78350f", "#0f172a",
    ]

    def __init__(
        self,
        initial_color: Union[QColor, str] = Qt.black,
        parent: Optional[QWidget] = None,
        title: str = "",
        theme=None
    ):
        if isinstance(initial_color, str):
            init_c = QColor(initial_color)
            if not init_c.isValid():
                init_c = QColor(0, 0, 0)
        elif isinstance(initial_color, (QColor, Qt.GlobalColor)):
            init_c = QColor(initial_color)
        else:
            init_c = QColor(0, 0, 0)

        super().__init__(
            title=title or _("Select Color"),
            icon_name="palette",
            theme=theme,
            parent=parent,
            modal=True
        )

        self._initial_color = init_c
        self._current_color = QColor(init_c)
        self._updating_inputs = False

        self.setFixedSize(380, 480)
        self._init_ui()
        self._sync_inputs(self._current_color)
        self.update_theme()

    def _init_ui(self):
        # 1. Preview Card & Hex input
        preview_card = QFrame(self.content_widget)
        preview_card.setObjectName("colorPreviewCard")
        prev_layout = VitreRow(preview_card)
        prev_layout.setContentsMargins(10, 10, 10, 10)
        prev_layout.setSpacing(12)

        # Dual color box: Old vs New
        self.color_box = QFrame(preview_card)
        self.color_box.setFixedSize(88, 48)
        self.color_box.setObjectName("dualColorBox")
        prev_layout.addWidget(self.color_box)

        # Hex Input
        hex_container = VitreColumn()
        hex_container.setSpacing(3)
        hex_lbl = QLabel(_("HEX Color"), preview_card)
        hex_lbl.setStyleSheet("font-size: 11px; font-weight: 500; color: #94a3b8; background: transparent;")
        self.hex_input = QLineEdit(preview_card)
        self.hex_input.setFixedHeight(28)
        self.hex_input.setMaxLength(9)
        self.hex_input.setPlaceholderText("#000000")
        self.hex_input.textChanged.connect(self._on_hex_changed)
        hex_container.addWidget(hex_lbl)
        hex_container.addWidget(self.hex_input)
        prev_layout.addLayout(hex_container, 1)

        self.content_layout.addWidget(preview_card)

        # 2. Preset Swatches (Grid)
        swatch_lbl = QLabel(_("Preset Swatches"), self.content_widget)
        swatch_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #94a3b8; background: transparent;")
        self.content_layout.addWidget(swatch_lbl)

        self.swatch_grid_widget = QWidget(self.content_widget)
        self.swatch_grid_widget.setStyleSheet("background: transparent;")
        swatch_grid = VitreGrid(self.swatch_grid_widget)
        swatch_grid.setContentsMargins(0, 0, 0, 0)
        swatch_grid.setSpacing(6)

        self.swatch_buttons: List[QPushButton] = []
        for i, hex_code in enumerate(self.PRESET_COLORS):
            btn = QPushButton(self.swatch_grid_widget)
            btn.setFixedSize(36, 26)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setToolTip(hex_code)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {hex_code};
                    border: 1px solid rgba(255, 255, 255, 0.2);
                    border-radius: 5px;
                }}
                QPushButton:hover {{
                    border: 2px solid #38bdf8;
                }}
            """)
            btn.clicked.connect(lambda checked=False, c=hex_code: self._set_color_from_hex(c))
            row = i // 6
            col = i % 6
            swatch_grid.addWidget(btn, row, col)
            self.swatch_buttons.append(btn)

        self.content_layout.addWidget(self.swatch_grid_widget)

        # 3. RGB Sliders
        rgb_group = QFrame(self.content_widget)
        rgb_group.setObjectName("rgbGroup")
        rgb_layout = VitreColumn(rgb_group)
        rgb_layout.setContentsMargins(10, 8, 10, 8)
        rgb_layout.setSpacing(8)

        self.slider_r, self.spin_r = self._create_channel_row("R", "#ef4444", rgb_layout)
        self.slider_g, self.spin_g = self._create_channel_row("G", "#22c55e", rgb_layout)
        self.slider_b, self.spin_b = self._create_channel_row("B", "#3b82f6", rgb_layout)

        self.content_layout.addWidget(rgb_group)
        self.content_layout.addStretch(1)

        # 4. Action Buttons (Cancel / Select)
        btn_layout = VitreRow()
        btn_layout.setSpacing(10)
        btn_layout.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self.content_widget)
        self.btn_cancel.setFixedSize(84, 32)
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_ok = QPushButton(_("Select"), self.content_widget)
        self.btn_ok.setFixedSize(88, 32)
        self.btn_ok.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_ok.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_ok)

        self.content_layout.addLayout(btn_layout)

    def _create_channel_row(self, label_text: str, accent_color: str, parent_layout: VitreColumn):
        row = VitreRow()
        row.setSpacing(8)

        lbl = QLabel(label_text)
        lbl.setFixedWidth(16)
        lbl.setStyleSheet(f"font-weight: 700; color: {accent_color}; font-size: 12px; background: transparent;")
        row.addWidget(lbl)

        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 255)
        slider.setFixedHeight(20)
        slider.setCursor(QCursor(Qt.PointingHandCursor))
        slider.valueChanged.connect(self._on_rgb_slider_changed)
        row.addWidget(slider, 1)

        spin = QSpinBox()
        spin.setRange(0, 255)
        spin.setFixedSize(56, 26)
        spin.setButtonSymbols(QSpinBox.NoButtons)
        spin.setAlignment(Qt.AlignCenter)
        spin.valueChanged.connect(self._on_rgb_spin_changed)
        row.addWidget(spin)

        parent_layout.addLayout(row)
        return slider, spin

    def _on_rgb_slider_changed(self):
        if self._updating_inputs:
            return
        r = self.slider_r.value()
        g = self.slider_g.value()
        b = self.slider_b.value()
        self._current_color = QColor(r, g, b)
        self._sync_inputs(self._current_color, source="slider")

    def _on_rgb_spin_changed(self):
        if self._updating_inputs:
            return
        r = self.spin_r.value()
        g = self.spin_g.value()
        b = self.spin_b.value()
        self._current_color = QColor(r, g, b)
        self._sync_inputs(self._current_color, source="spin")

    def _on_hex_changed(self, text: str):
        if self._updating_inputs:
            return
        t = text.strip()
        if not t.startswith("#"):
            t = "#" + t
        c = QColor(t)
        if c.isValid():
            self._current_color = c
            self._sync_inputs(self._current_color, source="hex")

    def _set_color_from_hex(self, hex_code: str):
        c = QColor(hex_code)
        if c.isValid():
            self._current_color = c
            self._sync_inputs(self._current_color)

    def _sync_inputs(self, color: QColor, source: str = ""):
        self._updating_inputs = True
        r, g, b = color.red(), color.green(), color.blue()
        hex_str = color.name(QColor.HexRgb).upper()

        if source != "slider":
            self.slider_r.setValue(r)
            self.slider_g.setValue(g)
            self.slider_b.setValue(b)

        if source != "spin":
            self.spin_r.setValue(r)
            self.spin_g.setValue(g)
            self.spin_b.setValue(b)

        if source != "hex":
            self.hex_input.setText(hex_str)

        # Update preview box (Old color on left, New color on right)
        old_hex = self._initial_color.name(QColor.HexRgb)
        new_hex = hex_str
        self.color_box.setStyleSheet(f"""
            QFrame#dualColorBox {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {old_hex}, stop:0.499 {old_hex},
                    stop:0.5 {new_hex}, stop:1 {new_hex});
                border: 1px solid rgba(255, 255, 255, 0.25);
                border-radius: 8px;
            }}
        """)

        self._updating_inputs = False

    def update_theme(self):
        if hasattr(self, "titlebar") and self.titlebar:
            self.titlebar.update_theme()
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        card_bg = "rgba(255, 255, 255, 0.45)" if is_light else "rgba(255, 255, 255, 0.05)"
        card_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"
        input_bg = "rgba(255, 255, 255, 0.7)" if is_light else "rgba(255, 255, 255, 0.08)"
        text_color = "#0f172a" if is_light else "#f8fafc"

        self.hex_input.setStyleSheet(f"""
            QLineEdit {{
                background: {input_bg};
                color: {text_color};
                border: 1px solid {card_border};
                border-radius: 6px;
                padding: 2px 8px;
                font-family: monospace;
                font-size: 13px;
                font-weight: 600;
            }}
            QLineEdit:focus {{
                border: 1.5px solid #38bdf8;
            }}
        """)

        slider_qss = f"""
            QSlider::groove:horizontal {{
                height: 6px;
                background: {"rgba(0,0,0,0.12)" if is_light else "rgba(255,255,255,0.14)"};
                border-radius: 3px;
            }}
            QSlider::handle:horizontal {{
                background: #38bdf8;
                border: 2px solid #ffffff;
                width: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }}
            QSpinBox {{
                background: {input_bg};
                color: {text_color};
                border: 1px solid {card_border};
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }}
        """

        self.setStyleSheet(f"""
            QFrame#colorPreviewCard, QFrame#rgbGroup {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 10px;
            }}
            {slider_qss}
            QPushButton {{
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
            }}
        """)

        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {"rgba(0,0,0,0.06)" if is_light else "rgba(255,255,255,0.08)"};
                color: {text_color};
                border: 1px solid {card_border};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background: {"rgba(0,0,0,0.12)" if is_light else "rgba(255,255,255,0.14)"};
            }}
        """)

        self.btn_ok.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284c7, stop:1 #2563eb);
                color: #ffffff;
                border: none;
                border-radius: 6px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0369a1, stop:1 #1d4ed8);
            }
        """)

    def selected_color(self) -> QColor:
        return self._current_color

    @classmethod
    def getColor(
        cls,
        initial: Union[QColor, str] = Qt.black,
        parent: Optional[QWidget] = None,
        title: str = ""
    ) -> QColor:
        """
        Convenience static method providing drop-in compatibility with QColorDialog.getColor.
        Returns the chosen QColor if accepted, or an invalid QColor() if canceled.
        """
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)

        dlg = cls(initial_color=initial, parent=parent, title=title or _("Select Color"), theme=theme)
        if dlg.exec() == QDialog.Accepted:
            return dlg.selected_color()
        return QColor()


class VitreFontDialog(VitreDialog):
    """
    Modern acrylic frosted glass typography & font picker matching Vitre OS aesthetic.
    Features:
      - Searchable font families list with system font icons
      - Font size spinbox + quick preset list (8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72)
      - Weight and style toggles (Bold, Italic)
      - Live multi-language typography preview card
      - Drop-in static method: VitreFontDialog.getFont(initial, parent, title) -> Tuple[QFont, bool]
    """
    COMMON_SIZES = [8, 9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]

    def __init__(
        self,
        initial_font: Optional[QFont] = None,
        parent: Optional[QWidget] = None,
        title: str = "",
        theme=None
    ):
        init_f = QFont(initial_font) if initial_font else QFont("Inter", 12)
        super().__init__(
            title=title or _("Font & Typography"),
            icon_name="font",
            theme=theme,
            parent=parent,
            modal=True
        )

        self._current_font = QFont(init_f)
        self.setFixedSize(540, 520)
        system_fams = [f for f in QFontDatabase.families() if f and not f.startswith("@")]
        if not system_fams:
            system_fams = [
                "Inter", "Roboto", "DejaVu Sans", "Segoe UI", "Ubuntu",
                "Arial", "Consolas", "Courier New", "Fira Code", "Liberation Sans",
                "Monospace", "Noto Sans", "Sans-Serif", "Tahoma", "Times New Roman", "Verdana"
            ]
        self._all_families: List[str] = sorted(list(set(system_fams)), key=lambda s: s.lower())
        self._init_ui()
        self._sync_inputs(self._current_font)
        self.update_theme()

    def _init_ui(self):
        # 1. Search Bar for Font Families
        search_card = QFrame(self.content_widget)
        search_card.setObjectName("fontSearchCard")
        search_row = VitreRow(search_card)
        search_row.setContentsMargins(10, 6, 10, 6)
        search_row.setSpacing(8)

        search_lbl = QLabel()
        search_lbl.setPixmap(SvgIconHelper.pixmap("search", "#38bdf8", 14))
        search_lbl.setFixedSize(16, 16)
        search_row.addWidget(search_lbl)

        self.search_input = QLineEdit(search_card)
        self.search_input.setFixedHeight(28)
        self.search_input.setPlaceholderText(_("Search font family..."))
        self.search_input.textChanged.connect(self._filter_families)
        search_row.addWidget(self.search_input, 1)

        self.content_layout.addWidget(search_card)

        # 2. Dual Columns: Families List on Left, Sizes & Styles on Right
        cols_widget = QWidget(self.content_widget)
        cols_widget.setStyleSheet("background: transparent;")
        cols_layout = VitreRow(cols_widget)
        cols_layout.setContentsMargins(0, 0, 0, 0)
        cols_layout.setSpacing(12)

        # Left Column: Font Families
        left_col = VitreColumn()
        left_col.setSpacing(4)
        lbl_fam = QLabel(_("Font Family"), cols_widget)
        lbl_fam.setStyleSheet("font-size: 11px; font-weight: 600; color: #94a3b8; background: transparent;")
        left_col.addWidget(lbl_fam)

        self.family_list = QListWidget(cols_widget)
        self.family_list.setFixedHeight(180)
        self.family_list.setSelectionMode(QListWidget.SingleSelection)
        self.family_list.itemSelectionChanged.connect(self._on_family_selected)
        left_col.addWidget(self.family_list, 1)
        cols_layout.addLayout(left_col, 3)

        # Right Column: Size & Style
        right_col = VitreColumn()
        right_col.setSpacing(4)

        size_hdr = VitreRow()
        lbl_sz = QLabel(_("Size"), cols_widget)
        lbl_sz.setStyleSheet("font-size: 11px; font-weight: 600; color: #94a3b8; background: transparent;")
        size_hdr.addWidget(lbl_sz)

        self.size_spin = QSpinBox(cols_widget)
        self.size_spin.setRange(6, 144)
        self.size_spin.setValue(self._current_font.pointSize() or 12)
        self.size_spin.setFixedHeight(26)
        self.size_spin.setFixedWidth(64)
        self.size_spin.valueChanged.connect(self._on_size_spin_changed)
        size_hdr.addWidget(self.size_spin, 0, Qt.AlignRight)
        right_col.addLayout(size_hdr)

        self.size_list = QListWidget(cols_widget)
        self.size_list.setFixedHeight(110)
        for s in self.COMMON_SIZES:
            item = QListWidgetItem(str(s))
            item.setTextAlignment(Qt.AlignCenter)
            self.size_list.addItem(item)
        self.size_list.itemClicked.connect(self._on_size_preset_clicked)
        right_col.addWidget(self.size_list, 1)

        # Style toggles
        lbl_style = QLabel(_("Style"), cols_widget)
        lbl_style.setStyleSheet("font-size: 11px; font-weight: 600; color: #94a3b8; background: transparent; margin-top: 2px;")
        right_col.addWidget(lbl_style)

        style_row = VitreRow()
        style_row.setSpacing(6)
        self.btn_bold = QPushButton(_("Bold"), cols_widget)
        self.btn_bold.setCheckable(True)
        self.btn_bold.setFixedHeight(28)
        self.btn_bold.toggled.connect(self._on_style_toggled)
        style_row.addWidget(self.btn_bold, 1)

        self.btn_italic = QPushButton(_("Italic"), cols_widget)
        self.btn_italic.setCheckable(True)
        self.btn_italic.setFixedHeight(28)
        self.btn_italic.toggled.connect(self._on_style_toggled)
        style_row.addWidget(self.btn_italic, 1)
        right_col.addLayout(style_row)

        cols_layout.addLayout(right_col, 2)
        self.content_layout.addWidget(cols_widget)

        # 3. Live Preview Card
        self.preview_card = QFrame(self.content_widget)
        self.preview_card.setObjectName("fontPreviewCard")
        prev_lay = VitreColumn(self.preview_card)
        prev_lay.setContentsMargins(12, 10, 12, 10)
        prev_lay.setSpacing(4)

        prev_hdr = QLabel(_("Preview"), self.preview_card)
        prev_hdr.setStyleSheet("font-size: 11px; font-weight: 600; color: #94a3b8; background: transparent;")
        prev_lay.addWidget(prev_hdr)

        self.preview_lbl = QLabel(
            "Artan Linux — Vitre Notepad\n"
            "The quick brown fox jumps over the lazy dog. 1234567890\n"
            "Türkçe: Şş İı Ğğ Üü Öö Çç",
            self.preview_card
        )
        self.preview_lbl.setObjectName("fontPreviewLabel")
        self.preview_lbl.setWordWrap(True)
        self.preview_lbl.setAlignment(Qt.AlignCenter)
        self.preview_lbl.setMinimumHeight(60)
        prev_lay.addWidget(self.preview_lbl, 1)

        self.content_layout.addWidget(self.preview_card)
        self.content_layout.addStretch(1)

        # 4. Action Buttons (Cancel / Apply)
        btn_layout = VitreRow()
        btn_layout.setSpacing(10)
        btn_layout.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self.content_widget)
        self.btn_cancel.setFixedSize(84, 32)
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_ok = QPushButton(_("Apply"), self.content_widget)
        self.btn_ok.setObjectName("fontApplyBtn")
        self.btn_ok.setFixedSize(96, 32)
        self.btn_ok.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_ok.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_ok)

        self.content_layout.addLayout(btn_layout)

    def _sync_inputs(self, font: QFont):
        self._filter_families()
        fam = font.family()
        items = self.family_list.findItems(fam, Qt.MatchExactly)
        if items:
            self.family_list.setCurrentItem(items[0])
            self.family_list.scrollToItem(items[0])
        elif self.family_list.count() > 0:
            self.family_list.setCurrentRow(0)

        sz = font.pointSize() or 12
        self.size_spin.setValue(sz)
        self._sync_size_list(sz)

        self.btn_bold.setChecked(font.bold())
        self.btn_italic.setChecked(font.italic())
        self._update_preview()

    def _filter_families(self, text: str = ""):
        filter_text = (self.search_input.text() if hasattr(self, "search_input") else text).strip().lower()
        curr_selected = self.family_list.currentItem().text() if self.family_list.currentItem() else self._current_font.family()

        self.family_list.blockSignals(True)
        self.family_list.clear()
        selected_item = None
        for fam in self._all_families:
            if not filter_text or filter_text in fam.lower():
                it = QListWidgetItem(fam)
                self.family_list.addItem(it)
                if fam == curr_selected:
                    selected_item = it

        if selected_item:
            self.family_list.setCurrentItem(selected_item)
            self.family_list.scrollToItem(selected_item)
        elif self.family_list.count() > 0:
            self.family_list.setCurrentRow(0)
        self.family_list.blockSignals(False)

    def _on_family_selected(self):
        it = self.family_list.currentItem()
        if it:
            self._current_font.setFamily(it.text())
            self._update_preview()

    def _sync_size_list(self, val: int):
        self.size_list.blockSignals(True)
        items = self.size_list.findItems(str(val), Qt.MatchExactly)
        if items:
            self.size_list.setCurrentItem(items[0])
            self.size_list.scrollToItem(items[0])
        else:
            self.size_list.clearSelection()
        self.size_list.blockSignals(False)

    def _on_size_spin_changed(self, val: int):
        self._current_font.setPointSize(val)
        self._sync_size_list(val)
        self._update_preview()

    def _on_size_preset_clicked(self, item: QListWidgetItem):
        try:
            val = int(item.text())
            self.size_spin.setValue(val)
        except ValueError:
            pass

    def _on_style_toggled(self):
        self._current_font.setBold(self.btn_bold.isChecked())
        self._current_font.setItalic(self.btn_italic.isChecked())
        self._update_preview()

    def _update_preview(self):
        prev_f = QFont(self._current_font)
        display_pt = max(9, min(24, prev_f.pointSize()))
        prev_f.setPointSize(display_pt)
        self.preview_lbl.setFont(prev_f)

    def selected_font(self) -> QFont:
        return QFont(self._current_font)

    def update_theme(self):
        if hasattr(self, "titlebar") and self.titlebar:
            self.titlebar.update_theme()
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        card_bg = "rgba(255, 255, 255, 0.45)" if is_light else "rgba(255, 255, 255, 0.05)"
        card_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"
        input_bg = "rgba(255, 255, 255, 0.70)" if is_light else "rgba(255, 255, 255, 0.08)"
        list_bg = "rgba(255, 255, 255, 0.60)" if is_light else "rgba(255, 255, 255, 0.04)"
        text_color = "#0f172a" if is_light else "#f8fafc"
        accent_color = "#0284c7" if is_light else "#38bdf8"
        btn_hover = "rgba(0,0,0,0.06)" if is_light else "rgba(255,255,255,0.08)"

        self.setStyleSheet(f"""
            QFrame#fontSearchCard, QFrame#fontPreviewCard {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 10px;
            }}
            QLineEdit, QSpinBox {{
                background: {input_bg};
                color: {text_color};
                border: 1px solid {card_border};
                border-radius: 6px;
                padding: 2px 8px;
                font-size: 12px;
            }}
            QLineEdit:focus, QSpinBox:focus {{
                border: 1.5px solid {accent_color};
            }}
            QListWidget {{
                background: {list_bg};
                border: 1px solid {card_border};
                border-radius: 8px;
                color: {text_color};
                padding: 4px;
                font-size: 12px;
            }}
            QListWidget::item {{
                border-radius: 4px;
                padding: 3px 6px;
            }}
            QListWidget::item:hover {{
                background: rgba(56, 189, 248, 0.15);
            }}
            QListWidget::item:selected {{
                background: rgba(56, 189, 248, 0.30);
                color: {text_color};
                border: 1px solid {accent_color};
            }}
            QPushButton {{
                background: {input_bg};
                color: {text_color};
                border: 1px solid {card_border};
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {btn_hover};
                border-color: {accent_color};
            }}
            QPushButton:checked {{
                background: rgba(56, 189, 248, 0.30);
                border: 1.5px solid {accent_color};
                color: {text_color};
            }}
            QPushButton#fontApplyBtn {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                color: #ffffff;
                font-weight: 600;
                border: none;
            }}
            QPushButton#fontApplyBtn:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
            }}
            QLabel#fontPreviewLabel {{
                color: {text_color};
                background: transparent;
            }}
        """)

    @classmethod
    def getFont(
        cls,
        initial: Optional[QFont] = None,
        parent: Optional[QWidget] = None,
        title: str = ""
    ) -> Tuple[QFont, bool]:
        """
        Drop-in modal font picker returning (selected_font, accepted_bool).
        """
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)

        dlg = cls(initial_font=initial, parent=parent, title=title or _("Font & Typography"), theme=theme)
        if dlg.exec() == QDialog.Accepted:
            return dlg.selected_font(), True
        return initial or QFont(), False


__all__ = [
    "VitreDialog",
    "VitreFileDialog",
    "VitreColorDialog",
    "VitreFontDialog",
    "VitreDialogTitleBar",
]



