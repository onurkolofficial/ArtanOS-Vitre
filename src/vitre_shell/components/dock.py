"""
Dock and Window Preview Popup for Vitre Desktop Environment.
"""
import json
import threading
from pathlib import Path
from typing import Optional, List, Dict, Any, Union

from PySide6.QtWidgets import (
    QWidget, QApplication, QSizePolicy, QGraphicsDropShadowEffect, QToolTip
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QRectF, QPoint, QEvent, QPointF, QMimeData,
    QObject, QPropertyAnimation, QParallelAnimationGroup, QEasingCurve, QThread
)
from PySide6.QtGui import (
    QPixmap, QImage, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush, QAction, QDrag
)

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import (
    VitreLayout, VitreCard, VitreLabel, VitreText, VitreButton
)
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


class _PreviewCard(VitreCard):
    """Clickable, hoverable card inside the window preview popup."""
    clicked = Signal(object)
    closed = Signal(object)

    def __init__(self, container, theme, parent=None):
        super().__init__(parent=parent)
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

        lay = VitreLayout.vertical(parent=self, spacing=4, margins=(8, 6, 8, 8))

        # Header: Mini Icon + Title + Close Button
        header = VitreLayout.horizontal(spacing=4, margins=(0, 0, 0, 0))

        icon_name = getattr(container, "icon_name", "") or getattr(container, "app_id", "app")
        mini_icon = VitreLabel(parent=self)
        mini_icon.setFixedSize(14, 14)
        mini_icon.setPixmap(SvgIconHelper.icon(icon_name, "#38bdf8", 14).pixmap(14, 14))
        header.addWidget(mini_icon)

        card_title = getattr(container, "title", None) or container.windowTitle() or getattr(container, "app_id", "Window")
        title_lbl = VitreText(card_title, parent=self)
        title_lbl.setObjectName("previewTitle")
        title_lbl.setStyleSheet("color: #f1f5f9; font-size: 11px; font-weight: 600;")
        fm = title_lbl.fontMetrics()
        title_lbl.setText(fm.elidedText(title_lbl.text(), Qt.ElideRight, 130))
        header.addWidget(title_lbl, 1)

        self.max_btn = VitreButton("□", parent=self, variant="ghost")
        self.max_btn.setFixedSize(18, 18)
        self.max_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.max_btn.setToolTip(_("Maximize / Restore") if "_" in globals() else "Maximize / Restore")
        self.max_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #94a3b8;
                border: none;
                border-radius: 9px;
                font-size: 11px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.35);
                color: #ffffff;
            }
        """)
        self.max_btn.clicked.connect(self._on_maximize_clicked)
        header.addWidget(self.max_btn)

        self.close_btn = VitreButton("✕", parent=self, variant="ghost")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setToolTip(_("Close Window") if "_" in globals() else "Close Window")
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #94a3b8;
                border: none;
                border-radius: 9px;
                font-size: 10px;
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
        self._thumb = VitreLabel(parent=self)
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

        for w in (mini_icon, title_lbl, self._thumb):
            w.installEventFilter(self)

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
        container = self.container
        if hasattr(container, "close_window"):
            try:
                container.close_window()
            except Exception:
                pass
        elif hasattr(container, "reject"):
            try:
                container.reject()
            except Exception:
                pass
        elif hasattr(container, "close"):
            try:
                container.close()
            except Exception:
                pass
        parent_popup = self.parentWidget()
        if parent_popup and hasattr(parent_popup, "_revert_peek"):
            if getattr(parent_popup, "_peek_target", None) == container:
                parent_popup._revert_peek()
        self.closed.emit(container)

    def _on_maximize_clicked(self):
        container = self.container
        if not container:
            return
        try:
            if hasattr(container, "toggle_maximize"):
                container.toggle_maximize()
            elif hasattr(container, "isMaximized") and hasattr(container, "showNormal") and hasattr(container, "showMaximized"):
                if container.isMaximized():
                    container.showNormal()
                else:
                    container.showMaximized()
            elif hasattr(container, "maximize"):
                container.maximize()
        except Exception:
            pass

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Enter, QEvent.MouseMove):
            parent_popup = self.parentWidget()
            if parent_popup:
                parent_popup._hovered = True
                if hasattr(parent_popup, "_hide_timer"):
                    parent_popup._hide_timer.stop()
                if hasattr(parent_popup, "_revert_peek_timer"):
                    parent_popup._revert_peek_timer.stop()
                if event.type() == QEvent.Enter and hasattr(parent_popup, "start_peek"):
                    parent_popup.start_peek(self.container)
        elif event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            if watched != self.close_btn:
                self._pressed = True
                return True
        elif event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            if watched != self.close_btn:
                was_pressed = getattr(self, "_pressed", False)
                self._pressed = False
                if was_pressed:
                    self.clicked.emit(self.container)
                    return True
        return super().eventFilter(watched, event)

    def enterEvent(self, event):
        self._hovered = True
        parent_popup = self.parentWidget()
        if parent_popup:
            parent_popup._hovered = True
            if hasattr(parent_popup, "_hide_timer"):
                parent_popup._hide_timer.stop()
            if hasattr(parent_popup, "_revert_peek_timer"):
                parent_popup._revert_peek_timer.stop()
            if hasattr(parent_popup, "start_peek"):
                parent_popup.start_peek(self.container)
        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.12); border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 8px; }"
        )
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; }"
        )
        parent_popup = self.parentWidget()
        if parent_popup and hasattr(parent_popup, "end_peek"):
            parent_popup.end_peek(self.container)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            was_pressed = getattr(self, "_pressed", False)
            self._pressed = False
            if was_pressed:
                if hasattr(self, "close_btn") and is_widget_valid(self.close_btn):
                    if self.close_btn.geometry().contains(event.pos()):
                        event.accept()
                        return
                self.clicked.emit(self.container)
                event.accept()
                return
        super().mouseReleaseEvent(event)


class WindowPreviewPopup(VitreCard):
    """Floating popup that shows live window previews positioned directly above the dockbar icon."""
    window_clicked = Signal(object)

    def __init__(self, theme, parent=None):
        super().__init__(parent=parent)
        self.theme = theme
        self.setObjectName("dock-preview")
        self.setWindowTitle("dock-preview")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowFlags(
            Qt.WindowType.ToolTip |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.NoDropShadowWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self._cards = []
        self._anchor_widget = None
        self._hovered = False
        self._peek_target = None
        self._peek_original_active = None
        self._peek_was_minimized = False
        self._peek_committed = False
        self._anim_group = None
        self._is_closing = False
        self._revert_peek_timer = QTimer(self)
        self._revert_peek_timer.setSingleShot(True)
        self._revert_peek_timer.timeout.connect(self._revert_peek)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._check_hide)

        self._layout = VitreLayout.horizontal(parent=self, spacing=8, margins=(10, 10, 10, 10))
        self.hide()

    def _should_animate(self) -> bool:
        try:
            from src.vitre_shell.core.config import config as _cfg
            if not bool(_cfg.get("theme.animationsEnabled", True)):
                return False
        except Exception:
            pass
        try:
            from src.vitre_ui.core.animation import low_end_mode
            if low_end_mode():
                return False
        except Exception:
            pass
        try:
            if QThread.currentThread().loopLevel() == 0:
                return False
        except Exception:
            pass
        return True

    def stop_animations(self):
        if getattr(self, "_anim_group", None) is not None:
            try:
                self._anim_group.stop()
            except Exception:
                pass
            self._anim_group = None
        self._is_closing = False

    def hide_immediate(self):
        self.stop_animations()
        try:
            self.setWindowOpacity(1.0)
        except Exception:
            pass
        super().hide()

    def hide(self):
        self.hide_immediate()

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
            from src.vitre_ui.dialogs.tooltip import VitreToolTipManager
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

        def _get_sort_key(win):
            if hasattr(win, "order_id"):
                return getattr(win, "order_id", 0)
            try:
                from src.vitre_shell.services.external_windows import external_windows_service
                wid = str(getattr(win, "win_id", "") or getattr(win, "instance_id", "") or id(win))
                return external_windows_service.get_window_order(wid)
            except Exception:
                return id(win)

        windows = sorted(windows, key=_get_sort_key)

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

        if isinstance(anchor, QWidget) and is_widget_valid(anchor):
            if desktop:
                d_pos = anchor.mapTo(desktop, QPoint(anchor.width() // 2, 0))
                icon_center_x = d_pos.x()
                icon_top_y = d_pos.y()
            else:
                icon_center_x = anchor.x() + anchor.width() // 2
                icon_top_y = anchor.y()

            # Center horizontally on the dock app icon
            px = icon_center_x - pop_w // 2
            margin = 8
            max_w = (desktop.width() if desktop else 1920)
            max_x = max(margin, max_w - pop_w - margin)
            px = max(margin, min(px, max_x))

            # Position directly above the dockbar
            spacing = 4
            py = icon_top_y - pop_h - spacing
            if py < margin:
                # Dock is at top or not enough space above: position below icon
                py = icon_top_y + anchor.height() + spacing

            target_pos = QPoint(int(px), int(py))
        elif isinstance(anchor, QPoint):
            px = anchor.x() - pop_w // 2
            py = anchor.y() - pop_h - 4
            if desktop:
                margin = 8
                px = max(margin, min(px, desktop.width() - pop_w - margin))
                py = max(margin, min(py, desktop.height() - pop_h - margin))
            target_pos = QPoint(int(px), int(py))
        elif anchor_w:
            try:
                d_pos = anchor_w.mapTo(desktop, QPoint(anchor_w.width() // 2, 0)) if desktop else QPoint(anchor_w.x(), anchor_w.y())
                px = d_pos.x() - pop_w // 2
                py = d_pos.y() - pop_h - 4
                target_pos = QPoint(int(px), int(py))
            except Exception:
                target_pos = self.pos()
        else:
            target_pos = self.pos()

        should_anim = self._should_animate()

        if not should_anim:
            self.stop_animations()
            try:
                self.setWindowOpacity(1.0)
            except Exception:
                pass
            self.move(target_pos)
            # Night light overlay must stay above the dock preview
            try:
                _dsk = self.parent()
                while _dsk is not None and not hasattr(_dsk, "night_light_overlay"):
                    _dsk = _dsk.parent()
                if _dsk is not None and hasattr(_dsk, "night_light_overlay") and _dsk.night_light_overlay and _dsk.night_light_overlay.isVisible():
                    _dsk.night_light_overlay.raise_()
            except Exception:
                pass
            self.show()
            self.raise_()
            self.update()
            return

        was_visible = self.isVisible() and (self.windowOpacity() > 0.05) and not self._is_closing

        if was_visible:
            # Smooth glide across icons
            self.stop_animations()
            curr_pos = self.pos()
            try:
                self.setWindowOpacity(1.0)
            except Exception:
                pass
            # Night light overlay must stay above the dock preview
            try:
                _dsk = self.parent()
                while _dsk is not None and not hasattr(_dsk, "night_light_overlay"):
                    _dsk = _dsk.parent()
                if _dsk is not None and hasattr(_dsk, "night_light_overlay") and _dsk.night_light_overlay and _dsk.night_light_overlay.isVisible():
                    _dsk.night_light_overlay.raise_()
            except Exception:
                pass
            self.show()
            self.raise_()
            if curr_pos != target_pos:
                self._anim_group = QParallelAnimationGroup(self)
                pos_anim = QPropertyAnimation(self, b"pos", self._anim_group)
                pos_anim.setDuration(130)
                pos_anim.setStartValue(curr_pos)
                pos_anim.setEndValue(target_pos)
                pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                self._anim_group.addAnimation(pos_anim)

                def _on_glide_done():
                    self._anim_group = None
                    self.move(target_pos)
                    self.update()

                self._anim_group.finished.connect(_on_glide_done)
                self._anim_group.start()
            else:
                self.move(target_pos)
                self.update()
        else:
            # Reveal smoothly: float up from dockbar + fade in
            self.stop_animations()
            start_pos = QPoint(target_pos.x(), target_pos.y() + 10)
            self.move(start_pos)
            try:
                self.setWindowOpacity(0.0)
            except Exception:
                pass
            # Night light overlay must stay above the dock preview
            try:
                _dsk = self.parent()
                while _dsk is not None and not hasattr(_dsk, "night_light_overlay"):
                    _dsk = _dsk.parent()
                if _dsk is not None and hasattr(_dsk, "night_light_overlay") and _dsk.night_light_overlay and _dsk.night_light_overlay.isVisible():
                    _dsk.night_light_overlay.raise_()
            except Exception:
                pass
            self.show()
            self.raise_()

            self._anim_group = QParallelAnimationGroup(self)

            pos_anim = QPropertyAnimation(self, b"pos", self._anim_group)
            pos_anim.setDuration(160)
            pos_anim.setStartValue(start_pos)
            pos_anim.setEndValue(target_pos)
            pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim_group.addAnimation(pos_anim)

            op_anim = QPropertyAnimation(self, b"windowOpacity", self._anim_group)
            op_anim.setDuration(160)
            op_anim.setStartValue(0.0)
            op_anim.setEndValue(1.0)
            op_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim_group.addAnimation(op_anim)

            def _on_show_done():
                self._anim_group = None
                try:
                    self.setWindowOpacity(1.0)
                except Exception:
                    pass
                self.move(target_pos)
                self.update()

            self._anim_group.finished.connect(_on_show_done)
            self._anim_group.start()

    def _on_card_closed(self, container):
        if getattr(self, "_peek_target", None) == container:
            self._revert_peek()

        card_to_remove = None
        for card in list(self._cards):
            c_win = getattr(card, "container", None)
            if c_win == container:
                card_to_remove = card
                break
            if c_win is not None and getattr(c_win, "win_id", None) and getattr(c_win, "win_id", None) == getattr(container, "win_id", None):
                card_to_remove = card
                break

        if card_to_remove:
            if card_to_remove in self._cards:
                self._cards.remove(card_to_remove)
            self._layout.removeWidget(card_to_remove)
            try:
                card_to_remove.cleanup()
            except Exception:
                pass
            card_to_remove.hide()
            card_to_remove.setParent(None)
            card_to_remove.deleteLater()

        if not self._cards:
            self.hide()
            return

        num_cards = len(self._cards)
        pop_w = 20 + num_cards * 184 + max(0, num_cards - 1) * 8
        pop_h = 162
        self.setFixedSize(pop_w, pop_h)
        self._layout.activate()

        anchor_w = self.anchor_widget
        desktop = self.parent() or (anchor_w.window() if anchor_w else None)
        if anchor_w and is_widget_valid(anchor_w):
            if desktop:
                d_pos = anchor_w.mapTo(desktop, QPoint(anchor_w.width() // 2, 0))
                px = d_pos.x() - pop_w // 2
                py = d_pos.y() - pop_h - 4
                margin = 8
                max_w = (desktop.width() if desktop else 1920)
                max_x = max(margin, max_w - pop_w - margin)
                px = max(margin, min(px, max_x))
                if py < margin:
                    py = d_pos.y() + anchor_w.height() + 4
                self.move(int(px), int(py))

    def _activate_container(self, container):
        if not container:
            return

        anchor_w = self.anchor_widget
        desktop = self.parent() or (anchor_w.window() if anchor_w else None)

        # 1. External / Compositor-owned window
        if str(getattr(container, "win_id", "") or ""):
            try:
                if hasattr(container, "restore"):
                    container.restore()
                if hasattr(container, "activate"):
                    container.activate()
                aid = getattr(container, "app_id", "") or getattr(container, "title", "")
                if desktop and hasattr(desktop, "_set_app_active") and aid:
                    desktop._set_app_active(aid, True)
            except Exception:
                pass
            return

        # 2. In-process VitreWindowContainer
        if desktop and hasattr(desktop, "window_manager") and desktop.window_manager:
            wm = desktop.window_manager
            target_ws = getattr(container, "workspace", None)
            try:
                from src.vitre_shell.services.workspace_service import workspace_service
                current_ws = workspace_service.active()
            except Exception:
                current_ws = None
            if current_ws is None:
                current_ws = getattr(wm, "active_workspace", 0)
            if target_ws is not None and target_ws != current_ws:
                wm.set_workspace(target_ws)

            if hasattr(container, "window_state"):
                from src.vitre_shell.window_manager.container import WindowState
                if container.window_state == WindowState.MINIMIZED:
                    if hasattr(container, "restore_from_minimized"):
                        container.restore_from_minimized()
                    elif hasattr(container, "restore"):
                        container.restore()
                else:
                    if hasattr(container, "show"):
                        container.show()
                    wm.activate_window(container)
                    if hasattr(container, "raise_"):
                        container.raise_()
                    if hasattr(container, "setFocus"):
                        container.setFocus()
            else:
                if hasattr(container, "show"):
                    container.show()
                wm.activate_window(container)
                if hasattr(container, "raise_"):
                    container.raise_()
                if hasattr(container, "setFocus"):
                    container.setFocus()

            aid = getattr(container, "app_id", "")
            if hasattr(desktop, "_set_app_active") and aid:
                desktop._set_app_active(aid, True)
        elif hasattr(container, "restore") and hasattr(container, "window_state"):
            from src.vitre_shell.window_manager.container import WindowState
            if container.window_state == WindowState.MINIMIZED:
                container.restore()
            if hasattr(container, "activate"):
                container.activate()
        elif hasattr(container, "activate"):
            container.activate()
        elif hasattr(container, "activateWindow"):
            container.activateWindow()
            container.raise_()

    def _on_card_clicked(self, container):
        self.commit_peek()
        self.hide_immediate()
        if QWidget.mouseGrabber():
            try:
                QWidget.mouseGrabber().releaseMouse()
            except Exception:
                pass
        self._activate_container(container)
        self.window_clicked.emit(container)

    def start_peek(self, container):
        if not container:
            return
        if hasattr(self, "_revert_peek_timer"):
            self._revert_peek_timer.stop()
        if getattr(self, "_peek_target", None) == container:
            return
        if getattr(self, "_peek_target", None) is not None:
            self._revert_peek()

        # Minimized windows must stay minimized during hover peek.
        # The thumbnail is already displayed inside the preview card;
        # do NOT pop or unminimize onto the desktop on hover.
        is_min = False
        if isinstance(container, QWidget) and is_widget_valid(container):
            from src.vitre_shell.window_manager.container import WindowState
            is_min = (getattr(container, "window_state", None) == WindowState.MINIMIZED) or container.isHidden()
        elif str(getattr(container, "win_id", "") or ""):
            is_min = bool(getattr(container, "minimized", False))

        if is_min:
            return

        self._peek_committed = False
        self._peek_target = container

        anchor_w = self.anchor_widget
        desktop = self.parent() or (anchor_w.window() if anchor_w else None)
        wm = getattr(desktop, "window_manager", None) if desktop else None

        if self._peek_original_active is None:
            self._peek_original_active = getattr(wm, "active_window", None) if wm else None
            if self._peek_original_active is None:
                try:
                    from src.vitre_shell.services.external_windows import external_windows_service
                    self._peek_original_active = external_windows_service.focused_window(max_age=0.0)
                except Exception:
                    pass

        if isinstance(container, QWidget) and is_widget_valid(container):
            try:
                self._peek_was_minimized = False
                container.raise_()
                for dlg in getattr(container, "child_dialogs", []):
                    if dlg and (dlg.isVisible() or not dlg.isHidden()):
                        dlg.raise_()
                self.raise_()
            except Exception:
                pass
        elif str(getattr(container, "win_id", "") or ""):
            try:
                self._peek_was_minimized = False
                self.raise_()
            except Exception:
                pass

    def end_peek(self, container):
        if getattr(self, "_peek_target", None) == container:
            if hasattr(self, "_revert_peek_timer"):
                self._revert_peek_timer.start(120)

    def _revert_peek(self):
        if getattr(self, "_peek_committed", False) or getattr(self, "_peek_target", None) is None:
            self._peek_target = None
            return

        target = self._peek_target
        was_min = getattr(self, "_peek_was_minimized", False)
        orig_active = self._peek_original_active
        self._peek_target = None
        self._peek_was_minimized = False

        anchor_w = self.anchor_widget
        desktop = self.parent() or (anchor_w.window() if anchor_w else None)
        wm = getattr(desktop, "window_manager", None) if desktop else None

        if isinstance(target, QWidget) and is_widget_valid(target):
            try:
                if was_min:
                    if hasattr(target, "minimize"):
                        target.minimize(animate=False)
                    else:
                        target.hide()
                elif orig_active is not None and is_widget_valid(orig_active):
                    if hasattr(wm, "activate_window"):
                        wm.activate_window(orig_active, animate=False)
                    else:
                        orig_active.raise_()
            except Exception:
                pass
        elif str(getattr(target, "win_id", "") or ""):
            try:
                if was_min and hasattr(target, "minimize"):
                    target.minimize()
                elif orig_active and hasattr(orig_active, "activate"):
                    orig_active.activate()
            except Exception:
                pass

        if self.isVisible():
            self.raise_()

    def commit_peek(self):
        self._peek_committed = True
        if hasattr(self, "_revert_peek_timer"):
            self._revert_peek_timer.stop()
        self._peek_target = None
        self._peek_original_active = None
        self._peek_was_minimized = False

    def _is_cursor_in_corridor(self) -> bool:
        if not self.isVisible():
            return False
        try:
            cursor_pos = QCursor.pos()
            pop_rect = QRect(self.mapToGlobal(QPoint(0, 0)), self.size())
            anchor_w = self.anchor_widget
            if anchor_w and is_widget_valid(anchor_w):
                anc_rect = QRect(anchor_w.mapToGlobal(QPoint(0, 0)), anchor_w.size())
                corridor = pop_rect.united(anc_rect).adjusted(-12, -12, 12, 12)
            else:
                corridor = pop_rect.adjusted(-12, -12, 12, 12)
            return corridor.contains(cursor_pos)
        except Exception:
            return False

    def enterEvent(self, event):
        self._hovered = True
        self._hide_timer.stop()
        anchor_w = self.anchor_widget
        if anchor_w and hasattr(anchor_w, "_show_timer"):
            anchor_w._show_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.schedule_hide(400)
        super().leaveEvent(event)

    def schedule_hide(self, delay_ms: int = 400):
        if getattr(self, "_hovered", False):
            return
        anchor_w = self.anchor_widget
        if anchor_w and getattr(anchor_w, "_hovered", False):
            return
        if self._is_cursor_in_corridor():
            return
        self._hide_timer.start(delay_ms)

    def _check_hide(self):
        if not self.isVisible() or getattr(self, "_is_closing", False):
            return
        if getattr(self, "_hovered", False):
            return
        anchor_w = self.anchor_widget
        if anchor_w and getattr(anchor_w, "_hovered", False):
            return
        if self._is_cursor_in_corridor():
            self._hide_timer.start(500)
            return

        if not self._should_animate():
            self.hide_immediate()
            return

        # Smooth slide down + fade out
        self.stop_animations()
        self._is_closing = True
        curr_pos = self.pos()
        curr_op = self.windowOpacity()
        end_pos = QPoint(curr_pos.x(), curr_pos.y() + 8)

        self._anim_group = QParallelAnimationGroup(self)

        pos_anim = QPropertyAnimation(self, b"pos", self._anim_group)
        pos_anim.setDuration(130)
        pos_anim.setStartValue(curr_pos)
        pos_anim.setEndValue(end_pos)
        pos_anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self._anim_group.addAnimation(pos_anim)

        op_anim = QPropertyAnimation(self, b"windowOpacity", self._anim_group)
        op_anim.setDuration(130)
        op_anim.setStartValue(curr_op)
        op_anim.setEndValue(0.0)
        op_anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self._anim_group.addAnimation(op_anim)

        def _on_hide_done():
            self._anim_group = None
            self._is_closing = False
            try:
                self.setWindowOpacity(1.0)
            except Exception:
                pass
            super(WindowPreviewPopup, self).hide()

        self._anim_group.finished.connect(_on_hide_done)
        self._anim_group.start()

    def hideEvent(self, event):
        self.stop_animations()
        try:
            self.setWindowOpacity(1.0)
        except Exception:
            pass
        if hasattr(self, "_revert_peek_timer"):
            self._revert_peek_timer.stop()
        if not getattr(self, "_peek_committed", False):
            self._revert_peek()
        self.commit_peek()
        anchor_w = self._anchor_widget
        self._anchor_widget = None
        self._safe_reset_anchor(anchor_w)
        desktop = self.parent() or (anchor_w.window() if anchor_w else None)
        if desktop:
            for host in (getattr(desktop, "dock", None), getattr(desktop, "bottom_panel", None)):
                if host and hasattr(host, "app_buttons") and host.app_buttons:
                    for btn in list(host.app_buttons.values()):
                        try:
                            btn.setDown(False)
                            btn._preview_visible = False
                            if hasattr(btn, "_show_timer"):
                                btn._show_timer.stop()
                            btn.update()
                        except Exception:
                            pass
        for c in getattr(self, "_cards", []):
            if hasattr(c, "cleanup"):
                try:
                    c.cleanup()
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


from src.vitre_ui.surfaces.panel import DockDragCoordinator


class DockAppButton(VitreButton):
    _active_drag = False

    def __init__(self, app: dict, theme=None, parent=None, icon_size: int = 28):
        super().__init__(text="", parent=parent, variant="ghost")
        self.app = app
        if theme is None:
            from src.vitre_shell.core.theme import Theme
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
        self.setAttribute(Qt.WA_Hover, True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # True when auto-added for a running app that is NOT pinned.
        self._transient = False
        self._hovered = False
        self._pressed = False
        self._drag_start_pos = None
        self._dock_owner = parent if (parent is not None and (hasattr(parent, "app_buttons") or hasattr(parent, "reorder_app_button"))) else None
        self._is_dragging = False
        self._is_sliding = False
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
        self._hovered = True
        try:
            self.update()
        except Exception:
            pass
        if (QApplication.mouseButtons() & Qt.LeftButton) or getattr(DockAppButton, "_active_drag", False) or getattr(self, "_is_dragging", False):
            super().enterEvent(event)
            return

        try:
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None

            if popup and popup.isVisible():
                popup._hide_timer.stop()
                if popup.anchor_widget != self:
                    if getattr(self, "instance_count", 0) > 0:
                        if hasattr(self, "_show_timer"):
                            self._show_timer.stop()
                        self._show_window_preview()
                    else:
                        popup.schedule_hide(250)
                super().enterEvent(event)
                return

            if getattr(self, "instance_count", 0) > 0:
                if hasattr(self, "_show_timer"):
                    self._show_timer.start(180)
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
        self._hovered = False
        self._pressed = False
        self.clearFocus()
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
        desktop = self.window()
        popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
        if popup and popup.isVisible() and popup.anchor_widget == self:
            popup.schedule_hide(350)
        super().leaveEvent(event)

    def _matches_app(self, check_id: str) -> bool:
        if not check_id:
            return False
        app_id = self.app.get("id", "")
        aid_clean = app_id.replace(".desktop", "").replace("org.gnome.", "").lower()
        w_clean = check_id.lower()
        return (
            aid_clean in w_clean or w_clean in aid_clean or
            ("files" in aid_clean and ("files" in w_clean or "nautilus" in w_clean or "thunar" in w_clean or "dolphin" in w_clean)) or
            ("nautilus" in aid_clean and "files" in w_clean) or
            ("settings" in aid_clean and "settings" in w_clean) or
            ("store" in aid_clean and "store" in w_clean) or
            ("calculator" in aid_clean and ("calculator" in w_clean or "calc" in w_clean))
        )

    def _show_window_preview(self):
        if not is_widget_valid(self):
            return
        # Hide any existing tooltip bubble immediately
        try:
            from src.vitre_ui.dialogs.tooltip import VitreToolTipManager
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

        def _get_sort_key(win):
            if hasattr(win, "order_id"):
                return getattr(win, "order_id", 0)
            try:
                from src.vitre_shell.services.external_windows import external_windows_service
                wid = str(getattr(win, "win_id", "") or getattr(win, "instance_id", "") or id(win))
                return external_windows_service.get_window_order(wid)
            except Exception:
                return id(win)

        windows.sort(key=_get_sort_key)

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
                if hasattr(container, "restore"):
                    container.restore()
                if hasattr(container, "activate"):
                    container.activate()
                desktop = self.window()
                aid = getattr(container, "app_id", "") or getattr(container, "title", "")
                if desktop and hasattr(desktop, "_set_app_active") and aid:
                    desktop._set_app_active(aid, True)
            except Exception:
                pass
            return
        desktop = self.window()
        if desktop and hasattr(desktop, "window_manager") and desktop.window_manager:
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
            if hasattr(container, "window_state"):
                from src.vitre_shell.window_manager.container import WindowState
                if container.window_state == WindowState.MINIMIZED:
                    if hasattr(container, "restore_from_minimized"):
                        container.restore_from_minimized()
                    elif hasattr(container, "restore"):
                        container.restore()
                else:
                    if hasattr(container, "show"):
                        container.show()
                    desktop.window_manager.activate_window(container)
                    if hasattr(container, "raise_"):
                        container.raise_()
                    if hasattr(container, "setFocus"):
                        container.setFocus()
            else:
                if hasattr(container, "show"):
                    container.show()
                desktop.window_manager.activate_window(container)
                if hasattr(container, "raise_"):
                    container.raise_()
                if hasattr(container, "setFocus"):
                    container.setFocus()
            aid = getattr(container, "app_id", "")
            if hasattr(desktop, "_set_app_active") and aid:
                desktop._set_app_active(aid, True)
        elif hasattr(container, "restore") and hasattr(container, "window_state"):
            from src.vitre_shell.window_manager.container import WindowState
            if container.window_state == WindowState.MINIMIZED:
                container.restore()
            if hasattr(container, "activate"):
                container.activate()
        elif hasattr(container, "activate"):
            container.activate()
        elif hasattr(container, "activateWindow"):
            container.activateWindow()
            container.raise_()

    def _base_exec(self):
        exec_name = self.app.get("exec", "")
        return exec_name.split()[0] if exec_name else exec_name

    def mousePressEvent(self, event):
        self._is_dragging = False
        self._is_sliding = False
        self._drag_start_pos = None
        self._pressed = True
        self.clearFocus()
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
                popup.commit_peek()
                popup.hide()
        except Exception:
            pass
        if hasattr(self, "_preview_visible"):
            self._preview_visible = False

        if event.button() == Qt.LeftButton:
            if event.modifiers() & Qt.ShiftModifier:
                shift_app_id = self.app.get("id", "")
                try:
                    from src.vitre_shell.window_manager.manager import SINGLE_INSTANCE_APPS
                    is_single = _normalize_pin_id(shift_app_id) in {_normalize_pin_id(s) for s in SINGLE_INSTANCE_APPS}
                except Exception:
                    is_single = False
                if not is_single:
                    desktop = self.window()
                    exec_name = self.app.get("exec", "")
                    if desktop and hasattr(desktop, "launch_app"):
                        desktop.launch_app(exec_name, force_new=True)
                    elif desktop and hasattr(desktop, "bridge"):
                        desktop.bridge.launch_app(exec_name)
                    event.accept()
                    return
            aid = self.app.get("id", "")
            desktop = self.window()
            self._is_active_at_press = bool(getattr(self, "_is_active", False))
            if not self._is_active_at_press and desktop and hasattr(desktop, "_last_active_app_id") and desktop._last_active_app_id:
                clean_aid = aid.replace(".desktop", "").lower()
                clean_last = str(desktop._last_active_app_id).replace(".desktop", "").lower()
                if clean_aid in clean_last or clean_last in clean_aid:
                    self._is_active_at_press = True
            if not self._is_active_at_press and desktop and hasattr(desktop, "_is_app_active"):
                self._is_active_at_press = bool(desktop._is_app_active(aid))
            self._drag_start_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            try:
                self.update()
            except Exception:
                pass
        elif event.button() == Qt.MiddleButton:
            try:
                desktop = self.window()
                exec_name = self.app.get("exec", "")
                if hasattr(desktop, "launch_app"):
                    desktop.launch_app(exec_name)
                elif hasattr(desktop, "bridge"):
                    desktop.bridge.launch_app(exec_name)
            except Exception:
                pass
            event.accept()
            return
        super().mousePressEvent(event)

    def _safe_grab_mouse(self):
        try:
            if self.mouseGrabber() is None:
                self.grabMouse()
        except Exception:
            pass

    def _safe_release_mouse(self):
        try:
            if self.mouseGrabber() == self:
                self.releaseMouse()
        except Exception:
            pass

    def _cancel_slide(self):
        was_sliding = getattr(self, "_is_sliding", False)
        self._is_sliding = False
        self._is_dragging = False
        self._drag_start_pos = None
        self._hovered = False
        self._pressed = False
        self.clearFocus()
        if hasattr(self, "_is_active_at_press"):
            self._is_active_at_press = None
        DockAppButton._active_drag = False
        self._safe_release_mouse()
        if was_sliding:
            owner = self._owning_dock()
            if owner is not None:
                target_dock = getattr(owner, "dock_container", None) or owner
                if hasattr(target_dock, "handle_drag_cancel"):
                    target_dock.handle_drag_cancel(self)
        try:
            self.setDown(False)
            self.update()
        except Exception:
            pass

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and getattr(self, "_is_sliding", False):
            self._cancel_slide()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        self._pressed = False
        self._hovered = False
        self.clearFocus()
        if getattr(self, "_is_sliding", False):
            self._cancel_slide()
        super().focusOutEvent(event)

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.ActivationChange, QEvent.Type.FocusOut):
            self._pressed = False
            self._hovered = False
            self.clearFocus()
            if getattr(self, "_is_sliding", False):
                self._cancel_slide()
        super().changeEvent(event)

    def mouseMoveEvent(self, event):
        if getattr(self, "_is_sliding", False) and not (event.buttons() & Qt.LeftButton):
            self._cancel_slide()
            event.accept()
            return

        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_pos", None) is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            delta = (pos - self._drag_start_pos).manhattanLength()
            if delta >= 6 or getattr(self, "_is_sliding", False):
                self._is_sliding = True
                self._is_dragging = True
                DockAppButton._active_drag = True
                self._safe_grab_mouse()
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

                owner = self._owning_dock()
                if owner is not None:
                    target_dock = getattr(owner, "dock_container", None) or owner
                    container = getattr(target_dock, "container", None) or getattr(target_dock, "dock_container", None) or target_dock
                    if container is not None:
                        if hasattr(event, "globalPosition"):
                            g_pos = event.globalPosition().toPoint()
                        elif hasattr(event, "globalPos"):
                            g_pos = event.globalPos()
                        else:
                            g_pos = self.mapToGlobal(pos)
                        pos_in_c = container.mapFromGlobal(g_pos)
                        grab_offset = self._drag_start_pos.x() if getattr(self, "_drag_start_pos", None) is not None else -1
                        if hasattr(target_dock, "handle_drag_move"):
                            target_dock.handle_drag_move(self, pos_in_c, grab_offset)
                        elif hasattr(target_dock, "reorder_app_button"):
                            target_dock.reorder_app_button(self.app.get("id", ""), pos_in_c.x())

                try:
                    self.setDown(True)
                    self.update()
                except Exception:
                    pass
                event.accept()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        was_sliding = getattr(self, "_is_sliding", False) or getattr(self, "_is_dragging", False)
        self._is_sliding = False
        self._is_dragging = False
        self._drag_start_pos = None
        self._hovered = False
        self._pressed = False
        self.clearFocus()
        if hasattr(self, "_is_active_at_press"):
            self._is_active_at_press = None
        DockAppButton._active_drag = False
        self._safe_release_mouse()

        if was_sliding:
            owner = self._owning_dock()
            if owner is not None:
                target_dock = getattr(owner, "dock_container", None) or owner
                if hasattr(target_dock, "handle_drag_release"):
                    target_dock.handle_drag_release(self)
                elif hasattr(target_dock, "_save_dock_order"):
                    try:
                        target_dock._save_dock_order()
                    except Exception:
                        pass
            try:
                self.setDown(False)
                self.update()
            except Exception:
                pass
            event.accept()
            return

        super().mouseReleaseEvent(event)
        self._pressed = False
        self._hovered = False
        self.clearFocus()
        try:
            self.setDown(False)
            self.update()
        except Exception:
            pass

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            owner = self._owning_dock()
            if owner is not None and hasattr(owner, "dragMoveEvent"):
                owner.dragMoveEvent(event)
            else:
                event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            owner = self._owning_dock()
            if owner is not None and hasattr(owner, "dropEvent"):
                owner.dropEvent(event)
            else:
                event.acceptProposedAction()
        else:
            super().dropEvent(event)

    def _owning_dock(self):
        if getattr(self, "_dock_owner", None) is not None:
            return self._dock_owner
        obj = self.parent()
        while obj is not None:
            if obj.__class__.__name__ != "DockContainer" and hasattr(obj, "app_buttons") and (
                isinstance(obj, Dock)
                or hasattr(obj, "dock_container")
                or hasattr(obj, "reorder_app_button")
                or any(cls.__name__ in ("Dock", "Panel", "ShellPanel", "ShellTopPanel", "ShellBottomPanel", "VitrePanel") for cls in obj.__class__.__mro__)
            ):
                return obj
            obj = obj.parent() if hasattr(obj, "parent") else None
        return None

    def _set_pinned(self, pin: bool):
        owner = self._owning_dock()
        if owner is not None and hasattr(owner, "set_pinned"):
            owner.set_pinned(self.app.get("id", ""), pin)

    def contextMenuEvent(self, event):
        from src.vitre_ui import VitreMenu
        from src.vitre_shell.core.i18n import _
        menu = VitreMenu(theme=getattr(self, "theme", None), parent=self)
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
                lambda: desktop.launch_app(exec_name, force_new=True) if hasattr(desktop, "launch_app") else desktop.bridge.launch_app(exec_name),
                icon_name="plus",
            )

        if self.instance_count > 0:
            def _close():
                # 1. Close external/Wayland windows matching this dock button
                try:
                    from src.vitre_shell.services.external_windows import external_windows_service
                    for w in external_windows_service.snapshot():
                        aid = getattr(w, "app_id", "") or ""
                        tit = getattr(w, "title", "") or ""
                        if self._matches_app(aid) or self._matches_app(tit):
                            try:
                                w.close()
                            except Exception:
                                pass
                except Exception:
                    pass

                # 2. Top-level registered apps
                try:
                    from src.vitre_shell.services import toplevel_apps
                    clean_norm = _normalize_pin_id(app_id) or exec_name
                    if toplevel_apps.is_toplevel_app(exec_name or app_id):
                        toplevel_apps.close_all(clean_norm)
                except Exception:
                    pass

                # 3. In-process window manager containers
                if desktop is not None and hasattr(desktop, "window_manager") and desktop.window_manager:
                    desktop.window_manager.close_app(
                        app_id,
                        workspace=getattr(desktop.window_manager, "active_workspace", None)
                    )

            def _minimize():
                # 1. Minimize external/Wayland windows matching this dock button
                try:
                    from src.vitre_shell.services.external_windows import external_windows_service
                    for w in external_windows_service.snapshot():
                        aid = getattr(w, "app_id", "") or ""
                        tit = getattr(w, "title", "") or ""
                        if self._matches_app(aid) or self._matches_app(tit):
                            try:
                                w.minimize()
                            except Exception:
                                pass
                except Exception:
                    pass

                # 2. Top-level registered apps
                try:
                    from src.vitre_shell.services import toplevel_apps
                    clean_norm = _normalize_pin_id(app_id) or exec_name
                    if toplevel_apps.is_toplevel_app(exec_name or app_id):
                        toplevel_apps.minimize(clean_norm)
                except Exception:
                    pass

                # 3. In-process window manager containers
            def _toggle_maximize():
                # 1. External/Wayland windows matching this dock button
                try:
                    from src.vitre_shell.services.external_windows import external_windows_service
                    for w in external_windows_service.snapshot():
                        aid = getattr(w, "app_id", "") or ""
                        tit = getattr(w, "title", "") or ""
                        if self._matches_app(aid) or self._matches_app(tit):
                            try:
                                if hasattr(w, "toggle_maximize"):
                                    w.toggle_maximize()
                            except Exception:
                                pass
                except Exception:
                    pass

                # 2. In-process window manager containers
                if hasattr(desktop, "window_manager") and desktop.window_manager:
                    wins = desktop.window_manager.get_windows_for_app(app_id)
                    for win in wins:
                        if hasattr(win, "toggle_maximize"):
                            win.toggle_maximize()

            menu.add_action(_('Maximize / Restore'), _toggle_maximize, icon_name="window_maximize")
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
        # Do not call super().paintEvent(event):
        # DockAppButton implements its own complete visual presentation (frosted glass surface,
        # active app window indicator, hover card, pressed feedback, app icon pixmap, and running instance dots).
        # VitreButton.paintEvent would paint a conflicting ghost card, pressed box, and focus ring underneath.
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        is_active_drag = getattr(DockAppButton, "_active_drag", False)
        is_pressed = self.isDown() or getattr(self, "_pressed", False) or getattr(self, "_is_sliding", False)
        is_hovered = getattr(self, "_hovered", False) and not is_active_drag and not is_pressed
        is_active = getattr(self, "_is_active", False)

        if getattr(self, "_is_sliding", False):
            accent = _rgba_to_qcolor(self.theme.accent, "#3b82f6")
            painter.setPen(QPen(accent, 1.5))
            painter.setBrush(QColor(255, 255, 255, 30))
            painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 8, 8)
        elif is_active:
            accent = _rgba_to_qcolor(self.theme.accent, "#38bdf8")
            margin_adj = 3 if is_pressed else 2
            r = 7 if is_pressed else 8

            # Highlight active (focused) application window
            border_col = QColor(accent)
            border_col.setAlpha(160 if is_hovered else 110)

            fill_col = QColor(accent)
            fill_col.setAlpha(70 if is_hovered else (50 if is_pressed else 42))

            painter.setPen(QPen(border_col, 1))
            painter.setBrush(QBrush(fill_col))
            painter.drawRoundedRect(self.rect().adjusted(margin_adj, margin_adj, -margin_adj, -margin_adj), r, r)
        elif is_pressed:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 25))
            painter.drawRoundedRect(self.rect().adjusted(3, 3, -3, -3), 7, 7)
        elif is_hovered:
            border_col = _rgba_to_qcolor(getattr(self.theme, "border", "rgba(255, 255, 255, 0.12)"))
            hover_bg = _rgba_to_qcolor(getattr(self.theme, "surface_hover", "rgba(255, 255, 255, 0.15)"))
            painter.setPen(QPen(border_col, 1))
            painter.setBrush(QBrush(hover_bg))
            painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 8, 8)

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


class Dock(VitreCard):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent=parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("bottomDock")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.size_hint = theme.dock_height
        self.setFixedHeight(self.size_hint)

        self.main_layout = VitreLayout.horizontal(parent=self, spacing=0, margins=(8, 4, 8, 4))

        self.container = QWidget(self)
        self.container.setAcceptDrops(True)
        self.container.installEventFilter(self)
        self.dock_layout = VitreLayout.horizontal(parent=self.container, spacing=6, margins=(0, 0, 0, 0))
        self.drag_coordinator = DockDragCoordinator()

        self.app_buttons = {}
        for app in self._all_apps():
            btn = DockAppButton(app, theme, self)
            btn.clicked.connect(lambda _=False, b=btn, a=app: self._on_app_clicked(a.get("exec", ""), a.get("id", ""), button=b))
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

        self.main_layout.addStretch(1)
        self.main_layout.addWidget(self.container)
        self.main_layout.addStretch(1)
        self.update_alignment()

        # Subscribe to icon theme and language changes for live dock update
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
            bus.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_icon_theme_changed(self, theme_id=None):
        """Live updates dock buttons when icon theme changes."""
        for btn in self.findChildren(DockAppButton):
            btn.update_icon()

    def _on_language_changed(self, lang_code=None):
        """Live updates dock buttons and tooltips when system language changes."""
        from src.vitre_shell.services.apps_manager import apps_manager
        app_map = {a.get("id", ""): a for a in apps_manager.apps}
        for aid, btn in list(self.app_buttons.items()):
            if not is_widget_valid(btn):
                continue
            fresh_app = app_map.get(aid)
            if fresh_app:
                btn.app = fresh_app
                new_name = fresh_app.get("name", "")
                if new_name:
                    btn.setToolTip(new_name)
            else:
                curr_tip = btn.toolTip()
                if curr_tip:
                    btn.setToolTip(_(curr_tip))
            btn.update()
        self.update()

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

    def _on_app_clicked(self, exec_name: str, app_id: str = "", button=None):
        # Dismiss any dock preview popup immediately on app launch or activation
        desktop = self.window()
        try:
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup and popup.isVisible():
                popup.hide()
        except Exception:
            pass
        if QWidget.mouseGrabber():
            try:
                QWidget.mouseGrabber().releaseMouse()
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
        lookup_candidates = [c for c in (base_exec, exec_name, app_id) if c]

        was_active = getattr(button, "_is_active_at_press", None) if button else None
        if button is not None:
            button._is_active_at_press = None

        if desktop and hasattr(desktop, "toggle_embedded_app"):
            for cand in lookup_candidates:
                if desktop.toggle_embedded_app(cand, was_active=was_active):
                    return

        target_launch = exec_name or app_id
        if desktop and hasattr(desktop, "bridge") and desktop.bridge and hasattr(desktop.bridge, "launch_app"):
            desktop.bridge.launch_app(target_launch)
        elif desktop and hasattr(desktop, "launch_app"):
            desktop.launch_app(target_launch)

    def update_active_app(self, app_id):
        if not app_id:
            for btn in list(self.app_buttons.values()):
                if is_widget_valid(btn):
                    try:
                        btn.set_active_app(False)
                    except Exception:
                        pass
            return
        aid = str(app_id).strip().lower()
        for btn_id, btn in list(self.app_buttons.items()):
            if is_widget_valid(btn):
                try:
                    match = False
                    if hasattr(btn, "_matches_app"):
                        match = btn._matches_app(aid)
                    if not match:
                        bid = btn_id.lower()
                        match = (bid in aid or aid in bid or
                                 ("terminal" in bid and "terminal" in aid) or
                                 ("files" in bid and "files" in aid) or
                                 ("settings" in bid and "settings" in aid) or
                                 ("store" in bid and "store" in aid) or
                                 ("notepad" in bid and "notepad" in aid) or
                                 ("editor" in bid and "editor" in aid) or
                                 ("calculator" in bid and "calculator" in aid))
                    btn.set_active_app(match)
                except Exception:
                    pass

    def eventFilter(self, watched, event):
        if watched is getattr(self, "container", None):
            t = event.type()
            if t == QEvent.DragEnter:
                self.dragEnterEvent(event)
                return True
            elif t == QEvent.DragMove:
                self.dragMoveEvent(event)
                return True
            elif t == QEvent.Drop:
                self.dropEvent(event)
                return True
        return super().eventFilter(watched, event)

    def _pos_in_container(self, event) -> QPoint:
        if hasattr(event, "globalPosition"):
            g_pos = event.globalPosition().toPoint()
        elif hasattr(event, "globalPos"):
            g_pos = event.globalPos()
        else:
            g_pos = self.mapToGlobal(event.pos())
        return self.container.mapFromGlobal(g_pos)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self._pos_in_container(event)
                self.reorder_app_button(app_id, pos_in_c.x())
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self._pos_in_container(event)
                self.reorder_app_button(app_id, pos_in_c.x())
                self._save_dock_order()
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def handle_drag_move(self, dragged_btn, pos_in_c: QPoint, grab_offset: int = -1):
        if not hasattr(self, "drag_coordinator"):
            self.drag_coordinator = DockDragCoordinator()
        self.drag_coordinator.update_drag(self.container, self.dock_layout, dragged_btn, pos_in_c, grab_offset)

    def handle_drag_release(self, dragged_btn):
        if hasattr(self, "drag_coordinator"):
            self.drag_coordinator.finish_drag(self.container, self.dock_layout, dragged_btn)
        self._clear_all_buttons_hover()
        self._save_dock_order()

    def handle_drag_cancel(self, dragged_btn):
        if hasattr(self, "drag_coordinator"):
            self.drag_coordinator.cancel_drag(self.container, self.dock_layout, dragged_btn)
        self._clear_all_buttons_hover()

    def _clear_all_buttons_hover(self):
        for btn in list(self.app_buttons.values()):
            if is_widget_valid(btn):
                if hasattr(btn, "_hovered"):
                    btn._hovered = False
                if hasattr(btn, "_pressed"):
                    btn._pressed = False
                if hasattr(btn, "_is_sliding"):
                    btn._is_sliding = False
                if hasattr(btn, "_is_dragging"):
                    btn._is_dragging = False
                if hasattr(btn, "setDown"):
                    btn.setDown(False)
                if hasattr(btn, "clearFocus"):
                    btn.clearFocus()
                btn.update()
        if hasattr(self, "dock_layout") and self.dock_layout is not None:
            for i in range(self.dock_layout.count()):
                item = self.dock_layout.itemAt(i)
                w = item.widget() if item else None
                if is_widget_valid(w):
                    if hasattr(w, "_hovered"):
                        w._hovered = False
                    if hasattr(w, "_pressed"):
                        w._pressed = False
                    if hasattr(w, "_is_sliding"):
                        w._is_sliding = False
                    if hasattr(w, "_is_dragging"):
                        w._is_dragging = False
                    if hasattr(w, "setDown"):
                        w.setDown(False)
                    if hasattr(w, "clearFocus"):
                        w.clearFocus()
                    w.update()

    def leaveEvent(self, event):
        self._clear_all_buttons_hover()
        super().leaveEvent(event)

    def reorder_app_button(self, app_id: str, drop_x: int):
        dragged_btn = self.app_buttons.get(app_id)
        if not dragged_btn:
            dragged_btn = self._find_button(app_id)
        if not dragged_btn:
            return

        lay = self.dock_layout
        count = lay.count()
        if count <= 1:
            return

        current_idx = lay.indexOf(dragged_btn)
        if current_idx == -1:
            return

        btn_w = dragged_btn.width() if dragged_btn.width() > 0 else 42
        spacing = lay.spacing() if lay.spacing() >= 0 else 6
        slot_w = max(1, btn_w + spacing)

        # Cursor grab offset relative to button center
        grab_offset = getattr(dragged_btn, "_drag_start_pos", None)
        if grab_offset is not None and hasattr(grab_offset, "x"):
            cursor_offset = grab_offset.x()
        else:
            cursor_offset = btn_w // 2
        btn_center_x = drop_x - cursor_offset + (btn_w // 2)

        # Directional hysteresis calculation to prevent jumping / jitter at slot borders
        target_idx = current_idx
        while target_idx < count - 1:
            thresh_right = (target_idx + 0.65) * slot_w + (btn_w / 2)
            if btn_center_x > thresh_right:
                target_idx += 1
            else:
                break

        while target_idx > 0:
            thresh_left = (target_idx - 0.65) * slot_w + (btn_w / 2)
            if btn_center_x < thresh_left:
                target_idx -= 1
            else:
                break

        target_idx = max(0, min(count - 1, target_idx))
        if current_idx != target_idx:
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
            try:
                self.theme.config.save()
            except Exception:
                pass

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
        btn.clicked.connect(lambda _=False, b=btn, a=app_dict: self._on_app_clicked(a.get("exec", ""), a.get("id", ""), button=b))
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
        paint_frosted_glass(self, painter, radius=getattr(self.theme, "radius_lg", 16))
        painter.end()

