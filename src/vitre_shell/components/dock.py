"""
Dock and Window Preview Popup for Vitre Desktop Environment.
"""
import json
import threading
from pathlib import Path
from typing import Optional, List, Dict, Any, Union

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QApplication, QSizePolicy, QGraphicsDropShadowEffect, QToolTip
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QRectF, QPoint, QEvent, QPointF, QMimeData,
    QObject
)
from PySide6.QtGui import (
    QPixmap, QImage, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush, QAction, QDrag
)

from src.vitre_shell.i18n import _, get_language
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.components.common import (
    paint_frosted_glass, _rgba_to_qcolor, _normalize_pin_id, create_app_drag_pixmap
)

# A window maps before its first buffer reaches the compositor, so the first
# thumbnail request legitimately comes back empty. Two retries with a growing
# delay is enough for a window that is merely still drawing its first frame,
# without hammering the compositor for a window that never will.
THUMB_RETRY_DELAYS_MS = (350, 700)


def is_widget_valid(widget: Optional[QObject]) -> bool:
    """Safely checks if a QObject/QWidget instance still exists on the C++ side."""
    if widget is None:
        return False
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


def _preview_pixmap(container):
    """Best available preview of a window: cached, live, or compositor PNG.

    Embedded windows are grabbed in-process; top-level windows cannot be
    grabbed at all under Wayland, so their ``grab()`` asks arvit for a
    thumbnail instead. Callers must not assume the result is not None.
    """
    try:
        cached = getattr(container, "_cached_preview_pixmap", None)
        if cached is not None:
            if isinstance(cached, QImage):
                cached = QPixmap.fromImage(cached)
                container._cached_preview_pixmap = cached
            if not cached.isNull() and cached.width() > 0 and cached.height() > 0:
                return cached
        grab = getattr(container, "grab", None)
        if grab is None:
            return None
        # Only a widget has a size and a visibility to check. An
        # ExternalWindowItem carries geometry as plain attributes and asks
        # the compositor for the pixels itself, so asking it for a size here
        # would reject a perfectly good window.
        if isinstance(container, QWidget):
            if not container.isVisible() or container.width() <= 0 or container.height() <= 0:
                return None
        pm = grab()
        if pm is not None:
            if isinstance(pm, QImage):
                pm = QPixmap.fromImage(pm)
            if not pm.isNull() and pm.width() > 0 and pm.height() > 0:
                return pm
    except Exception:
        return None
    return None


def _fit_thumbnail(pixmap, width: int, height: int):
    """Aspect-fill crop of `pixmap` into exactly width x height."""
    if pixmap is None:
        return None
    try:
        if isinstance(pixmap, QImage):
            if pixmap.isNull() or pixmap.width() <= 0 or pixmap.height() <= 0:
                return None
            pixmap = QPixmap.fromImage(pixmap)
        if pixmap.isNull() or pixmap.width() <= 0 or pixmap.height() <= 0:
            return None
        scaled = pixmap.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        if scaled.isNull() or scaled.width() <= 0 or scaled.height() <= 0:
            return None
        crop_w = min(width, scaled.width())
        crop_h = min(height, scaled.height())
        return scaled.copy(
            max(0, (scaled.width() - crop_w) // 2),
            max(0, (scaled.height() - crop_h) // 2),
            crop_w, crop_h,
        )
    except Exception:
        return None


def load_window_thumbnail(win_id, width: int = 168, height: int = 104):
    """Asks arvit for a window's own pixels.

    Decodes PNG as thread-safe QImage in worker threads, or QPixmap on GUI thread.
    A window maps before its first buffer reaches the compositor, so an empty
    answer is a normal state rather than a failure: the caller shows the app
    icon and asks again a moment later.
    """
    try:
        from src.vitre_shell.services.external_windows import external_windows_service
        data = external_windows_service.thumbnail(win_id, width=width, height=height)
        if not data:
            return None
        img = QImage()
        if img.loadFromData(data, "PNG") and not img.isNull():
            is_main = False
            try:
                is_main = (threading.current_thread() is threading.main_thread())
            except Exception:
                is_main = False
            if is_main and QApplication.instance():
                return QPixmap.fromImage(img)
            return img
    except Exception:
        pass
    return None


class ThumbnailLoader(QObject):
    """Fetches window previews off the GUI thread.

    One THUMB: round-trip waits for the compositor to capture the window and
    for a ~70 kB frame to arrive. Doing that inline froze the whole shell
    whenever a capture was slow — the dock preview blocked in the mouse-enter
    handler, the Alt+Tab switcher blocked once per card — so every request
    runs on its own short-lived thread and the result comes back through a
    queued signal.
    """

    loaded = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._in_flight = set()

    def request(self, win_id, width: int = 168, height: int = 104):
        """Starts a fetch unless one is already running for this window."""
        key = str(win_id or "")
        if not key:
            return
        with self._lock:
            if key in self._in_flight:
                return
            self._in_flight.add(key)

        def work():
            img = None
            try:
                img = load_window_thumbnail(key, width, height)
            except Exception:
                img = None
            with self._lock:
                self._in_flight.discard(key)
            try:
                self.loaded.emit(key, img)
            except Exception:
                pass

        threading.Thread(target=work, name="vitre-thumb", daemon=True).start()


_thumbnail_loader = None


def thumbnail_loader() -> ThumbnailLoader:
    global _thumbnail_loader
    if _thumbnail_loader is None:
        _thumbnail_loader = ThumbnailLoader()
    return _thumbnail_loader


class _PreviewCard(QFrame):
    """Clickable, hoverable card inside the window preview popup."""
    clicked = Signal(object)
    closed = Signal(object)

    def __init__(self, container, theme, parent=None):
        super().__init__(parent)
        self.container = container
        self.theme = theme
        self.setObjectName("previewCard")
        self.setFixedSize(184, 142)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMouseTracking(True)
        self._hovered = False
        self._connected_loader = False
        if str(getattr(container, "win_id", "") or ""):
            try:
                thumbnail_loader().loaded.connect(self._on_thumbnail)
                self._connected_loader = True
            except Exception:
                pass

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 8)
        lay.setSpacing(4)

        # Header: Mini Icon + Title + Close Button
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(4)

        icon_name = getattr(container, "icon_name", "") or getattr(container, "app_id", "app")
        mini_icon = QLabel(self)
        mini_icon.setFixedSize(14, 14)
        mini_icon.setPixmap(SvgIconHelper.icon(icon_name, "#38bdf8", 14).pixmap(14, 14))
        header.addWidget(mini_icon)

        card_title = getattr(container, "title", None) or container.windowTitle() or getattr(container, "app_id", "Window")
        title_lbl = QLabel(card_title, self)
        title_lbl.setObjectName("previewTitle")
        title_lbl.setStyleSheet("color: #f1f5f9; font-size: 11px; font-weight: 600;")
        fm = title_lbl.fontMetrics()
        title_lbl.setText(fm.elidedText(title_lbl.text(), Qt.ElideRight, 130))
        header.addWidget(title_lbl, 1)

        self.close_btn = QPushButton("✕", self)
        self.close_btn.setFixedSize(16, 16)
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setToolTip(_("Close Window") if "_" in globals() else "Close Window")
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #94a3b8;
                border: none;
                border-radius: 8px;
                font-size: 9px;
                font-weight: bold;
                padding: 0px;
            }
            QPushButton:hover {
                background: #ef4444;
                color: #ffffff;
            }
        """)
        self.close_btn.clicked.connect(self._on_close_clicked)
        header.addWidget(self.close_btn)

        lay.addLayout(header)

        # Thumbnail preview
        self._thumb = QLabel(self)
        self._thumb.setFixedSize(168, 104)
        self._thumb.setAlignment(Qt.AlignCenter)
        self._thumb.setStyleSheet("background: rgba(0, 0, 0, 0.25); border-radius: 6px;")

        pixmap = None
        self._thumb_retries = 0
        self._thumb_done = False
        self._win_id = str(getattr(container, "win_id", "") or "")
        if not self._win_id:
            pixmap = _preview_pixmap(container)
        cropped = _fit_thumbnail(pixmap, 168, 104)
        if cropped is not None:
            self._show_preview(cropped)
        else:
            self._show_placeholder(icon_name)
            self.refresh_thumbnail()

        lay.addWidget(self._thumb, 0, Qt.AlignCenter)

        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; }"
        )

    def _show_placeholder(self, icon_name):
        fallback_icon = SvgIconHelper.icon(icon_name, "#38bdf8", 36)
        self._thumb.setPixmap(fallback_icon.pixmap(36, 36))

    def _show_preview(self, pixmap):
        self._thumb.setPixmap(pixmap)
        self._thumb_done = True
        self._thumb_retries = len(THUMB_RETRY_DELAYS_MS)

    def cleanup(self):
        self._thumb_done = True
        if getattr(self, "_connected_loader", False):
            try:
                thumbnail_loader().loaded.disconnect(self._on_thumbnail)
            except Exception:
                pass
            self._connected_loader = False

    def _schedule_retry(self):
        if self._thumb_done:
            return
        idx = self._thumb_retries
        if idx >= len(THUMB_RETRY_DELAYS_MS):
            return
        self._thumb_retries = idx + 1
        try:
            QTimer.singleShot(THUMB_RETRY_DELAYS_MS[idx], self, self.refresh_thumbnail)
        except Exception:
            pass

    def refresh_thumbnail(self):
        """Fetches a preview, retrying while the window has no buffer yet.

        A top-level window is asked for through the compositor on a worker
        thread; an embedded one is grabbed in-process, which is cheap enough
        to do inline.
        """
        try:
            if not self or not hasattr(self, "_win_id") or self._thumb_done:
                return
            if self._win_id:
                thumbnail_loader().request(self._win_id, 168, 104)
                self._schedule_retry()
                return
            cropped = _fit_thumbnail(_preview_pixmap(self.container), 168, 104)
            if cropped is not None:
                self._show_preview(cropped)
            else:
                self._schedule_retry()
        except Exception:
            pass

    def _on_thumbnail(self, win_id, pixmap):
        try:
            if not self or not hasattr(self, "_win_id"):
                return
            if str(win_id) != self._win_id or self._thumb_done or pixmap is None:
                return
            if isinstance(pixmap, QImage):
                pixmap = QPixmap.fromImage(pixmap)
            cropped = _fit_thumbnail(pixmap, 168, 104)
            if cropped is not None:
                self._show_preview(cropped)
        except Exception:
            pass

    def _on_close_clicked(self):
        self.closed.emit(self.container)
        if hasattr(self.container, "close_window"):
            self.container.close_window()
        elif hasattr(self.container, "reject"):
            self.container.reject()
        elif hasattr(self.container, "close"):
            self.container.close()

    def enterEvent(self, event):
        self._hovered = True
        parent_popup = self.parentWidget()
        if parent_popup and hasattr(parent_popup, "_hide_timer"):
            parent_popup._hide_timer.stop()
        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.12); border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 8px; }"
        )
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; }"
        )
        parent_popup = self.parentWidget()
        if parent_popup and hasattr(parent_popup, "schedule_hide"):
            parent_popup.schedule_hide(300)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.container)
        super().mousePressEvent(event)


class WindowPreviewPopup(QFrame):
    """Floating popup that shows live window previews positioned directly above the dockbar icon."""
    window_clicked = Signal(object)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("windowPreviewPopup")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        self._cards = []
        self._anchor_widget = None
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._check_hide)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 10, 10, 10)
        self._layout.setSpacing(8)
        self.hide()

    @property
    def anchor_widget(self) -> Optional[QWidget]:
        if self._anchor_widget is not None and is_widget_valid(self._anchor_widget):
            return self._anchor_widget
        self._anchor_widget = None
        return None

    def _safe_reset_anchor(self, widget: Optional[QWidget]):
        if widget is not None and is_widget_valid(widget):
            try:
                if hasattr(widget, "_preview_visible"):
                    widget._preview_visible = False
                widget.update()
            except Exception:
                pass

    def show_previews(self, windows, anchor: Union[QWidget, QPoint]):
        self._hide_timer.stop()

        # Hide any tooltip immediately when preview is opened
        try:
            from src.vitre_shell.qvitre.tooltip import VitreToolTipManager
            VitreToolTipManager.hide_tooltip(immediate=True)
        except Exception:
            pass
        QToolTip.hideText()

        prev_anchor = self.anchor_widget
        if prev_anchor is not None and prev_anchor != anchor:
            self._safe_reset_anchor(prev_anchor)

        if isinstance(anchor, QWidget) and is_widget_valid(anchor):
            self._anchor_widget = anchor
            try:
                if hasattr(self._anchor_widget, "_preview_visible"):
                    self._anchor_widget._preview_visible = True
                self._anchor_widget.update()
            except Exception:
                pass
        else:
            self._anchor_widget = None

        for c in self._cards:
            if hasattr(c, "cleanup"):
                try:
                    c.cleanup()
                except Exception:
                    pass
            c.hide()
            c.setParent(None)
            c.deleteLater()
        self._cards.clear()
        while self._layout.count():
            child = self._layout.takeAt(0)
            w = child.widget()
            if w:
                if hasattr(w, "cleanup"):
                    try:
                        w.cleanup()
                    except Exception:
                        pass
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if not windows:
            self.hide()
            return

        for win in windows:
            card = _PreviewCard(win, self.theme, self)
            card.clicked.connect(self._on_card_clicked)
            card.closed.connect(lambda c=win: self._on_card_closed(c))
            self._cards.append(card)
            self._layout.addWidget(card)

        num_cards = len(windows)
        pop_w = 20 + num_cards * 184 + max(0, num_cards - 1) * 8
        pop_h = 162
        self.setFixedSize(pop_w, pop_h)
        self._layout.activate()

        anchor_w = self.anchor_widget
        desktop = self.parent() or (anchor_w.window() if anchor_w else None)

        if isinstance(anchor, QWidget) and is_widget_valid(anchor) and desktop:
            btn_pos = anchor.mapTo(desktop, QPoint(0, 0))
            icon_center_x = btn_pos.x() + anchor.width() // 2
            icon_top_y = btn_pos.y()

            # Center horizontally on the dock app icon
            px = icon_center_x - pop_w // 2
            margin = 8
            max_x = max(margin, desktop.width() - pop_w - margin)
            px = max(margin, min(px, max_x))

            # Position directly above the dockbar
            spacing = 8
            py = icon_top_y - pop_h - spacing
            if py < margin:
                # Dock is at top or not enough space above: position below icon
                py = icon_top_y + anchor.height() + spacing

            self.move(int(px), int(py))
        elif isinstance(anchor, QPoint):
            px = anchor.x() - pop_w // 2
            py = anchor.y() - pop_h - 8
            if desktop:
                margin = 8
                px = max(margin, min(px, desktop.width() - pop_w - margin))
                py = max(margin, min(py, desktop.height() - pop_h - margin))
            self.move(int(px), int(py))
        elif anchor_w:
            try:
                g_pos = anchor_w.mapToGlobal(QPoint(anchor_w.width() // 2, 0))
                px = g_pos.x() - pop_w // 2
                py = g_pos.y() - pop_h - 8
                self.move(int(px), int(py))
            except Exception:
                pass

        self.show()
        self.raise_()
        self.update()

    def _on_card_closed(self, container):
        anchor_w = self.anchor_widget
        desktop = self.parent() or (anchor_w.window() if anchor_w else None)
        if desktop and anchor_w:
            remaining = []
            if hasattr(desktop, "window_manager") and hasattr(desktop.window_manager, "containers"):
                remaining.extend([
                    c for c in desktop.window_manager.containers
                    if c != container and hasattr(anchor_w, "_matches_app") and anchor_w._matches_app(c.app_id or "")
                ])
            try:
                from src.vitre_shell.services.external_windows import external_windows_service
                active_ws = getattr(desktop.window_manager, "active_workspace", 0) if hasattr(desktop, "window_manager") else 0
                for w in external_windows_service.snapshot():
                    if getattr(w, "win_id", "") == getattr(container, "win_id", ""):
                        continue
                    if getattr(w, "workspace", 0) != active_ws and not getattr(w, "minimized", False):
                        continue
                    if hasattr(anchor_w, "_matches_app") and anchor_w._matches_app(getattr(w, "app_id", "") or ""):
                        remaining.append(w)
            except Exception:
                pass
            if remaining:
                self.show_previews(remaining, anchor_w)
                return
        self.hide()

    def _on_card_clicked(self, container):
        self.hide()
        self.window_clicked.emit(container)

    def enterEvent(self, event):
        self._hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.schedule_hide(300)
        super().leaveEvent(event)

    def schedule_hide(self, delay_ms: int = 300):
        self._hide_timer.start(delay_ms)

    def _check_hide(self):
        if not self.isVisible():
            return
        try:
            if self.underMouse():
                return
        except Exception:
            pass
        for c in getattr(self, "_cards", []):
            try:
                if c and is_widget_valid(c) and c.underMouse():
                    return
            except Exception:
                pass
        anchor_w = self.anchor_widget
        if anchor_w is not None:
            try:
                if anchor_w.underMouse():
                    return
            except Exception:
                pass
        self.hide()

    def hideEvent(self, event):
        anchor_w = self._anchor_widget
        self._anchor_widget = None
        self._safe_reset_anchor(anchor_w)
        for c in getattr(self, "_cards", []):
            if hasattr(c, "cleanup"):
                try:
                    c.cleanup()
                except Exception:
                    pass
        # The shell was raised to draw this popup; drop it again now that the
        # popup is gone, otherwise the applications stay hidden.
        try:
            desktop = self.parent()
            release = getattr(desktop, "release_shell_overlay", None)
            if callable(release):
                release("dock-preview")
        except Exception:
            pass
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Frosted dark acrylic glass container
        bg_color = QColor(18, 20, 28, 240)
        border_color = QColor(255, 255, 255, 30)

        painter.setPen(QPen(border_color, 1))
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        painter.end()


class DockAppButton(QPushButton):
    def __init__(self, app: dict, theme=None, parent=None, icon_size: int = 28):
        super().__init__(parent)
        self.app = app
        if theme is None:
            from src.vitre_shell.theme import Theme
            from src.vitre_shell.core.config import config as app_config
            theme = Theme(app_config)
        self.theme = theme
        self.icon_size = icon_size
        self.setObjectName("dockAppBtn")
        self.running = False
        self.instance_count = 0
        self._is_active = False
        self.setFixedSize(42, 42)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(app.get("name", ""))
        self.setMouseTracking(True)

        # True when auto-added for a running app that is NOT pinned.
        self._transient = False
        self._drag_start_pos = None
        self._preview_popup = None
        self._preview_visible = False
        self._show_timer = QTimer(self)
        self._show_timer.setSingleShot(True)
        self._show_timer.setInterval(180)
        self._show_timer.timeout.connect(self._on_show_timer)
        self.update_icon(icon_size)

    def update_icon(self, size: Optional[int] = None):
        """Refreshes dock icon honoring the active icon theme."""
        if size is not None:
            self.icon_size = size
        sz = getattr(self, "icon_size", 28)
        icon_name = self.app.get("icon", "") or self.app.get("exec", "") or self.app.get("name", "")
        icon_col = SvgIconHelper.get_theme_color(icon_name, "#38bdf8")
        self.qicon = SvgIconHelper.icon(icon_name, icon_col, sz)
        self.setIcon(self.qicon)
        self.setIconSize(QSize(sz, sz))
        self.update()

    def set_running(self, running_or_count: Union[bool, int]):
        if isinstance(running_or_count, bool):
            count = 1 if running_or_count else 0
        else:
            count = max(0, int(running_or_count))
        if self.instance_count != count or self.running != (count > 0):
            self.instance_count = count
            self.running = (count > 0)
            self.update()

    def set_active_app(self, active: bool):
        if self._is_active != active:
            self._is_active = active
            self.update()

    def event(self, event):
        if event.type() == QEvent.ToolTip:
            # If app has running windows or preview is visible, do not show native tooltip
            if getattr(self, "instance_count", 0) > 0 or getattr(self, "_preview_visible", False):
                event.accept()
                return True
            try:
                desktop = self.window()
                popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
                if popup and popup.isVisible():
                    anchor = getattr(popup, "anchor_widget", None)
                    if anchor is not None and is_widget_valid(anchor) and anchor == self:
                        event.accept()
                        return True
            except Exception:
                pass
        return super().event(event)

    def enterEvent(self, event):
        try:
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None

            if getattr(self, "instance_count", 0) > 0:
                if popup and popup.isVisible():
                    # Already browsing previews on dock: switch immediately with no delay
                    if hasattr(self, "_show_timer"):
                        self._show_timer.stop()
                    self._show_window_preview()
                else:
                    # Brief hover delay prevents flickering when moving across the dock
                    if hasattr(self, "_show_timer"):
                        self._show_timer.start(180)
            else:
                if hasattr(self, "_show_timer"):
                    self._show_timer.stop()
                if popup and popup.isVisible():
                    # Smooth grace period when moving across non-running icons
                    popup.schedule_hide(180)
        except Exception:
            pass
        super().enterEvent(event)

    def _on_show_timer(self):
        try:
            if not is_widget_valid(self):
                return
            if self.underMouse() and getattr(self, "instance_count", 0) > 0:
                self._show_window_preview()
        except Exception:
            pass

    def leaveEvent(self, event):
        if hasattr(self, "_show_timer"):
            try:
                self._show_timer.stop()
            except Exception:
                pass
        try:
            self.setDown(False)
            self.update()
        except Exception:
            pass
        self._schedule_hide_preview()
        super().leaveEvent(event)

    def _matches_app(self, check_id: str) -> bool:
        if not check_id:
            return False
        app_id = self.app.get("id", "")
        aid_clean = app_id.replace(".desktop", "").replace("org.gnome.", "").lower()
        w_clean = check_id.lower()
        return (
            aid_clean in w_clean or w_clean in aid_clean or
            ("terminal" in aid_clean and "terminal" in w_clean) or
            ("files" in aid_clean and "files" in w_clean) or
            ("nautilus" in aid_clean and "files" in w_clean) or
            ("settings" in aid_clean and "settings" in w_clean) or
            ("store" in aid_clean and "store" in w_clean)
        )

    def _show_window_preview(self):
        if not is_widget_valid(self):
            return
        # Hide any existing tooltip bubble immediately
        try:
            from src.vitre_shell.qvitre.tooltip import VitreToolTipManager
            VitreToolTipManager.hide_tooltip(immediate=True)
        except Exception:
            pass
        QToolTip.hideText()

        desktop = self.window()
        if not desktop or not hasattr(desktop, "window_manager"):
            return
        wm = desktop.window_manager
        all_containers = wm.containers if hasattr(wm, "containers") else []
        active_ws = getattr(wm, "active_workspace", 0)
        matched_containers = [
            c for c in all_containers
            if self._matches_app(c.app_id or "") and getattr(c, "workspace", 0) == active_ws
        ]

        # Apps that run as their own top-level window have no container in
        # the window manager; the compositor knows about them instead.
        matched_external = []
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            for w in external_windows_service.snapshot():
                if getattr(w, "workspace", 0) != active_ws and not getattr(w, "minimized", False):
                    continue
                if self._matches_app(getattr(w, "app_id", "") or ""):
                    matched_external.append(w)
        except Exception:
            pass

        if not matched_containers and not matched_external:
            return

        windows = []
        for c in matched_containers:
            windows.append(c)
            for dlg in getattr(c, "child_dialogs", []):
                if dlg and (dlg.isVisible() or not dlg.isHidden()) and dlg not in windows:
                    windows.append(dlg)
        windows.extend(matched_external)

        # Shared popup per desktop instance
        popup = getattr(desktop, "_dock_preview_popup", None)
        if popup is None or not is_widget_valid(popup):
            popup = WindowPreviewPopup(self.theme, desktop)
            desktop._dock_preview_popup = popup

        self._preview_popup = popup
        if not getattr(popup, "_click_connected", False):
            popup.window_clicked.connect(self._on_preview_clicked)
            popup._click_connected = True
        self._preview_popup.show_previews(windows, self)
        self._preview_visible = True

    def _schedule_hide_preview(self):
        if self._preview_popup is not None:
            self._preview_popup.schedule_hide(250)

    def _really_hide_preview(self):
        if self._preview_popup is not None:
            self._preview_popup._check_hide()

    def _on_preview_clicked(self, container):
        if not container:
            return
        # A window the compositor owns is not in the window manager, so it is
        # raised through arvit instead.
        if str(getattr(container, "win_id", "") or ""):
            try:
                if getattr(container, "minimized", False):
                    container.restore()
                else:
                    container.activate()
            except Exception:
                pass
            return
        desktop = self.window()
        if desktop and hasattr(desktop, "window_manager"):
            target_ws = getattr(container, "workspace", None)
            # Compare against the compositor's value: the local mirror
            # can lag behind an externally-initiated workspace switch.
            try:
                from src.vitre_shell.services.workspace_service import workspace_service
                current_ws = workspace_service.active()
            except Exception:
                current_ws = None
            if current_ws is None:
                current_ws = getattr(desktop.window_manager, "active_workspace", 0)
            if target_ws is not None and target_ws != current_ws:
                desktop.window_manager.set_workspace(target_ws)
            desktop.window_manager.activate_window(container)
        elif hasattr(container, "activate"):
            container.activate()
        elif hasattr(container, "activateWindow"):
            container.activateWindow()
            container.raise_()

    def _base_exec(self):
        exec_name = self.app.get("exec", "")
        return exec_name.split()[0] if exec_name else exec_name

    def mousePressEvent(self, event):
        # Dismiss any open preview popup immediately when clicking any dock button
        if hasattr(self, "_show_timer"):
            try:
                self._show_timer.stop()
            except Exception:
                pass
        try:
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup and popup.isVisible():
                popup.hide()
        except Exception:
            pass
        if hasattr(self, "_preview_visible"):
            self._preview_visible = False

        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            try:
                self.update()
            except Exception:
                pass
        elif event.button() == Qt.MiddleButton:
            try:
                desktop = self.window()
                exec_name = self.app.get("exec", "")
                if hasattr(desktop, "open_embedded_app"):
                    desktop.open_embedded_app(exec_name)
                elif hasattr(desktop, "bridge"):
                    desktop.bridge.launch_app(exec_name)
            except Exception:
                pass
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_pos", None) is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                drag = QDrag(self)
                mime = QMimeData()
                data = json.dumps({
                    "id": self.app.get("id", ""),
                    "name": self.app.get("name", ""),
                    "icon": self.app.get("icon", ""),
                    "exec": self.app.get("exec", ""),
                })
                mime.setData("application/x-vitre-shortcut", data.encode("utf-8"))
                mime.setText(self.app.get("name", ""))
                drag.setMimeData(mime)
                pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
                drag.setPixmap(pix)
                drag.setHotSpot(hotspot)
                try:
                    self.setDown(False)
                    self.update()
                except Exception:
                    pass
                drag.exec(Qt.CopyAction | Qt.MoveAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start_pos = None
        try:
            self.setDown(False)
            self.update()
        except Exception:
            pass
        super().mouseReleaseEvent(event)

    def _owning_dock(self):
        obj = self.parent()
        while obj is not None:
            if (isinstance(obj, Dock) or obj.__class__.__name__ in ("Dock", "Panel")) and hasattr(obj, "app_buttons"):
                return obj
            obj = obj.parent() if hasattr(obj, "parent") else None
        return None

    def _set_pinned(self, pin: bool):
        owner = self._owning_dock()
        if owner is not None and hasattr(owner, "set_pinned"):
            owner.set_pinned(self.app.get("id", ""), pin)

    def contextMenuEvent(self, event):
        from src.vitre_shell.qvitre.menu import QVitreMenu
        from src.vitre_shell.i18n import _
        menu = QVitreMenu(theme=getattr(self, "theme", None), parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        exec_name = self.app.get("exec", "")
        app_id = self.app.get("id", "")
        desktop = self.window()

        try:
            from src.vitre_shell.window_manager.manager import SINGLE_INSTANCE_APPS
            is_single_instance = _normalize_pin_id(app_id) in {_normalize_pin_id(s) for s in SINGLE_INSTANCE_APPS}
        except Exception:
            is_single_instance = False

        # Tek pencereli uygulamalarda (Ayarlar, Mağaza) "yeni pencere" anlamsız:
        # zaten açıksa mevcut pencereye odaklanılır, menüde gösterilmez.
        if not is_single_instance:
            menu.add_action(
                _('Open in New Window'),
                lambda: desktop.open_embedded_app(exec_name, force_new=True) if hasattr(desktop, "open_embedded_app") else desktop.bridge.launch_app(exec_name),
                icon_name="plus",
            )

        if self.instance_count > 0:
            # Top-level apps must be driven through the compositor; the
            # in-process window manager has no record of them.
            def _close():
                if desktop is not None and hasattr(desktop, "window_manager"):
                    try:
                        from src.vitre_shell.services import toplevel_apps
                        if toplevel_apps.is_toplevel_app(exec_name or app_id):
                            if toplevel_apps.close_all(
                                _normalize_pin_id(app_id) or exec_name
                            ):
                                return
                    except Exception:
                        pass
                    desktop.window_manager.close_app(
                        app_id,
                        workspace=getattr(desktop.window_manager, "active_workspace", None)
                    )

            def _minimize():
                if desktop is None:
                    return
                try:
                    from src.vitre_shell.services import toplevel_apps
                    if toplevel_apps.is_toplevel_app(exec_name or app_id):
                        toplevel_apps.minimize(
                            _normalize_pin_id(app_id) or exec_name
                        )
                        return
                except Exception:
                    pass
                if hasattr(desktop, "window_manager"):
                    desktop.window_manager.minimize_app(app_id)

            menu.add_action(_('Minimize'), _minimize, icon_name="window_minimize")
            menu.add_action(
                _('Close All') if self.instance_count > 1 else _('Close Window'),
                _close,
                icon_name="window_close",
            )

        owner = self._owning_dock()
        if owner is not None and hasattr(owner, "is_pinned"):
            if any(not a.isSeparator() for a in menu.actions()):
                menu.add_separator()
            if owner.is_pinned(app_id):
                menu.add_action(
                    _('Unpin from Dock'),
                    lambda: self._set_pinned(False),
                    icon_name="pin",
                )
            else:
                menu.add_action(
                    _('Pin to Dock'),
                    lambda: self._set_pinned(True),
                    icon_name="pin",
                )

        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        menu.exec(gp)
        event.accept()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        is_pressed = self.isDown()

        if self._is_active:
            painter.setPen(Qt.NoPen)
            accent = QColor(self.theme.accent)
            accent.setAlpha(50 if is_pressed else 40)
            painter.setBrush(QBrush(accent))
            margin_adj = 4 if is_pressed else 2
            painter.drawRoundedRect(self.rect().adjusted(margin_adj, margin_adj, -margin_adj, -margin_adj), 7 if is_pressed else 8, 7 if is_pressed else 8)
        elif is_pressed:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 25))
            painter.drawRoundedRect(self.rect().adjusted(3, 3, -3, -3), 7, 7)

        # Scale down slightly when mouse is held down for tactile click feedback
        icon_size = 23 if is_pressed else 28
        pixmap = self.qicon.pixmap(icon_size, icon_size)
        x = (self.width() - icon_size) // 2
        y = (self.height() - icon_size) // 2 - (2 if self.instance_count > 0 else 0) + (1 if is_pressed else 0)
        painter.drawPixmap(x, y, pixmap)

        if self.instance_count > 0:
            painter.setPen(Qt.NoPen)
            accent_col = QColor(self.theme.accent)
            painter.setBrush(QBrush(accent_col))

            dot_y = self.height() - (4.0 if is_pressed else 5.0)
            if self.instance_count == 1:
                dot_w = 4.0
                dot_h = 4.0
                dot_x = (self.width() - dot_w) / 2.0
                painter.drawEllipse(QRectF(dot_x, dot_y, dot_w, dot_h))
            elif self.instance_count == 2:
                dot_w = 3.5
                dot_h = 3.5
                spacing = 3.5
                total_w = 2 * dot_w + spacing
                start_x = (self.width() - total_w) / 2.0
                painter.drawEllipse(QRectF(start_x, dot_y, dot_w, dot_h))
                painter.drawEllipse(QRectF(start_x + dot_w + spacing, dot_y, dot_w, dot_h))
            else:
                dot_w = 3.2
                dot_h = 3.2
                spacing = 2.5
                num_dots = min(self.instance_count, 3)
                total_w = num_dots * dot_w + (num_dots - 1) * spacing
                start_x = (self.width() - total_w) / 2.0
                for i in range(num_dots):
                    painter.drawEllipse(QRectF(start_x + i * (dot_w + spacing), dot_y, dot_w, dot_h))

        painter.end()


class Dock(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("bottomDock")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.size_hint = theme.dock_height
        self.setFixedHeight(self.size_hint)

        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(8, 4, 8, 4)
        self.main_layout.setSpacing(0)

        self.container = QWidget(self)
        self.dock_layout = QHBoxLayout(self.container)
        self.dock_layout.setContentsMargins(0, 0, 0, 0)
        self.dock_layout.setSpacing(6)

        self.app_buttons = {}
        for app in self._all_apps():
            btn = DockAppButton(app, theme, self)
            btn.clicked.connect(lambda _=False, e=app.get("exec", ""): self._on_app_clicked(e))
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

        self.main_layout.addStretch(1)
        self.main_layout.addWidget(self.container)
        self.main_layout.addStretch(1)
        self.update_alignment()

        # Subscribe to icon theme changes for live dock update
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
        except Exception:
            pass

    def _on_icon_theme_changed(self, theme_id=None):
        """Live updates dock buttons when icon theme changes."""
        for btn in self.findChildren(DockAppButton):
            btn.update_icon()

    def update_alignment(self):
        dock_width = self.theme.config.get("panel.dockWidth", "full") if hasattr(self.theme, "config") else "full"
        app_align = self.theme.config.get("panel.appAlign", "center") if hasattr(self.theme, "config") else "center"
        if dock_width == "full":
            left_s = 1 if app_align in ("center", "right") else 0
            right_s = 1 if app_align in ("center", "left") else 0
            self.main_layout.setStretch(0, left_s)
            self.main_layout.setStretch(2, right_s)
        else:
            self.main_layout.setStretch(0, 0)
            self.main_layout.setStretch(2, 0)

    def _on_app_clicked(self, exec_name: str):
        # Dismiss any dock preview popup immediately on app launch or activation
        desktop = self.window()
        try:
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup and popup.isVisible():
                popup.hide()
        except Exception:
            pass
        for btn in list(self.app_buttons.values()):
            if is_widget_valid(btn):
                try:
                    btn._preview_visible = False
                    btn.setDown(False)
                    if hasattr(btn, "_show_timer"):
                        btn._show_timer.stop()
                    btn.update()
                except Exception:
                    pass

        base_exec = exec_name.split()[0] if exec_name else exec_name
        if desktop and hasattr(desktop, "toggle_embedded_app"):
            if desktop.toggle_embedded_app(base_exec):
                return
            if desktop.toggle_embedded_app(exec_name):
                return
        if desktop and hasattr(desktop, "bridge"):
            desktop.bridge.launch_app(exec_name)

    def update_active_app(self, app_id):
        if not app_id:
            for btn in list(self.app_buttons.values()):
                if is_widget_valid(btn):
                    try:
                        btn.set_active_app(False)
                    except Exception:
                        pass
            return
        aid = app_id.lower()
        for btn_id, btn in list(self.app_buttons.items()):
            if is_widget_valid(btn):
                try:
                    bid = btn_id.lower()
                    match = (bid in aid or aid in bid or
                             ("terminal" in bid and "terminal" in aid) or
                             ("files" in bid and "files" in aid) or
                             ("settings" in bid and "settings" in aid) or
                             ("store" in bid and "store" in aid))
                    btn.set_active_app(match)
                except Exception:
                    pass

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self.container.mapFrom(self, pos)
                self.reorder_app_button(app_id, pos_in_c.x())
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self.container.mapFrom(self, pos)
                self.reorder_app_button(app_id, pos_in_c.x())
                self._save_dock_order()
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def reorder_app_button(self, app_id: str, drop_x: int):
        dragged_btn = self.app_buttons.get(app_id)
        if not dragged_btn:
            return

        lay = self.dock_layout
        count = lay.count()
        if count <= 1:
            return

        target_idx = 0
        for i in range(count):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if w and w is not dragged_btn:
                btn_center = w.x() + w.width() // 2
                if drop_x > btn_center:
                    target_idx = i + 1
                else:
                    target_idx = i
                    break

        target_idx = max(0, min(count - 1, target_idx))
        current_idx = lay.indexOf(dragged_btn)
        if current_idx != -1 and current_idx != target_idx:
            lay.removeWidget(dragged_btn)
            lay.insertWidget(target_idx, dragged_btn)

    def _save_dock_order(self):
        lay = self.dock_layout
        new_pinned = []
        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if isinstance(w, DockAppButton) and hasattr(w, "app"):
                if getattr(w, "_transient", False):
                    continue
                app_id = w.app.get("id", "")
                if app_id:
                    new_pinned.append(app_id)
        if hasattr(self.theme, "config"):
            self.theme.config.set("dock.pinnedApps", new_pinned)

    def _pinned_ids(self):
        try:
            return list(self.theme.config.get("dock.pinnedApps", []))
        except Exception:
            return []

    def is_pinned(self, app_id: str) -> bool:
        norm = _normalize_pin_id(app_id)
        return any(_normalize_pin_id(p) == norm for p in self._pinned_ids())

    def set_pinned(self, app_id: str, pin: bool):
        """Pins/unpins an app and syncs the visible buttons."""
        try:
            cfg = self.theme.config
        except Exception:
            return
        pinned = self._pinned_ids()
        norm = _normalize_pin_id(app_id)
        if pin:
            if not any(_normalize_pin_id(p) == norm for p in pinned):
                pinned.append(app_id)
        else:
            pinned = [p for p in pinned if _normalize_pin_id(p) != norm]
        try:
            cfg.set("dock.pinnedApps", pinned)
            cfg.save()
        except Exception:
            pass
        btn = self._find_button(app_id)
        if btn is not None:
            if pin:
                btn._transient = False
            elif btn.instance_count == 0:
                self._remove_button(app_id)
            else:
                btn._transient = True

    def _find_button(self, app_id: str):
        for btn in list(self.app_buttons.values()):
            try:
                if btn._matches_app(app_id):
                    return btn
            except Exception:
                continue
        return None

    def _request_parent_relayout(self):
        """Ask Desktop to recompute dock geometry so sizeHint change is reflected."""
        try:
            self.updateGeometry()
            # Notify parent Desktop to re-run _layout_floating_widgets (dock width = sizeHint when fit)
            desktop = self.window()
            if desktop is not None and hasattr(desktop, "_layout_floating_widgets"):
                # Use singleShot to avoid re-entrancy during window_manager signal emissions
                QTimer.singleShot(0, desktop._layout_floating_widgets)
        except Exception:
            pass

    def ensure_running_button(self, app_dict: dict):
        """Adds a transient button for a running app that has none. Returns the button."""
        aid = (app_dict or {}).get("id", "")
        if not aid:
            return None
        existing = self._find_button(aid)
        if existing is not None:
            return existing
        btn = DockAppButton(dict(app_dict), self.theme, self)
        btn._transient = True
        btn.clicked.connect(lambda _=False, e=app_dict.get("exec", ""): self._on_app_clicked(e))
        self.dock_layout.addWidget(btn)
        self.app_buttons[aid] = btn
        btn.show()
        self._request_parent_relayout()
        return btn

    def _remove_button(self, app_id: str) -> bool:
        target = None
        target_key = None
        for key, btn in list(self.app_buttons.items()):
            try:
                if is_widget_valid(btn) and btn._matches_app(app_id):
                    target, target_key = btn, key
                    break
            except Exception:
                continue
        if target is None:
            return False
        try:
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup is not None:
                if getattr(popup, "_anchor_widget", None) == target:
                    popup._anchor_widget = None
                    popup.hide()
        except Exception:
            pass
        try:
            self.dock_layout.removeWidget(target)
            target.hide()
            target.deleteLater()
        except Exception:
            pass
        try:
            del self.app_buttons[target_key]
        except KeyError:
            pass
        self._request_parent_relayout()
        return True

    def prune_idle_transient_buttons(self):
        """Removes transient buttons that are neither pinned nor running."""
        removed = False
        for key, btn in list(self.app_buttons.items()):
            try:
                if not is_widget_valid(btn):
                    self.app_buttons.pop(key, None)
                    removed = True
                    continue
                if (getattr(btn, "_transient", False)
                        and btn.instance_count == 0
                        and not self.is_pinned(btn.app.get("id", ""))):
                    if self._remove_button(btn.app.get("id", "")):
                        removed = True
            except Exception:
                continue
        # _remove_button already triggers relayout, but batch case might need one more
        if removed:
            self._request_parent_relayout()

    def sizeHint(self):
        count = len(self.app_buttons)
        # 16 = main_layout left+right (8+8), 42 = button width, 6 = spacing
        w = 16 + (count * 42) + ((count - 1) * 6) if count else 120
        # Clamp to available desktop width when possible to avoid off-screen
        try:
            desktop = self.window()
            if desktop is not None and hasattr(desktop, "width") and desktop.width() > 100:
                side_m = 8 if bool(getattr(self.theme.config, "get", lambda *a, **k: True)("panel.dockFloating", True)) else 0
                max_w = max(120, desktop.width() - (2 * side_m) - 16)
                w = min(w, max_w)
        except Exception:
            pass
        return QSize(max(w, 120), self.size_hint)

    def minimumSizeHint(self):
        return self.sizeHint()

    def _all_apps(self):
        from src.vitre_shell.services.apps_manager import apps_manager
        pinned = self.theme.config.get("dock.pinnedApps", [])
        app_map = {a["id"]: a for a in apps_manager.apps}
        matched = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched.append(app_map[pid])
            elif cleaned in app_map:
                matched.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if (cleaned in aid or cleaned in aname or
                        (cleaned == "nautilus" and "files" in aid) or
                        (cleaned == "systemmonitor" and ("sysmon" in aid or "sysman" in aid)) or
                        (cleaned == "firefox" and "browser" in aid)):
                        if a not in matched:
                            matched.append(a)
                            break
        return matched or apps_manager.apps

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

