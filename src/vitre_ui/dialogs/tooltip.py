"""
VitreToolTip - Modern Frosted Glass Animated Tooltips for Vitre Desktop.
Features:
  - Acrylic frosted glass blur backdrop matching system blur setting (SharedBlurProvider)
  - Fast, snappy fade-in and fade-out animations with subtle direction-aware slide
  - Smart panel anchoring:
    * Top panel buttons (Clock, Brand, Quick Settings, Tray, Notifications, etc.) appear UNDER the button
    * Bottom panel & dock buttons (DockAppButton unlaunched shortcuts, etc.) appear ABOVE the button
    * Horizontally centered to the button and clamped to screen boundaries
  - Cursor-relative placement for standard window widgets
  - Seamless global event filter for all Qt widgets
"""

import sys
import weakref
from typing import Optional, Tuple
from PySide6.QtWidgets import (
    QWidget, QApplication, QToolTip, QPushButton, QAbstractItemView
)
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QBrush, QPen, QCursor
)
from PySide6.QtCore import (
    Qt, QPoint, QRect, QRectF, QSize, QPropertyAnimation,
    QParallelAnimationGroup, QEasingCurve, QTimer, QObject,
    QEvent, Property
)
from src.vitre_ui.core.element import VitreElementMixin

try:
    from src.vitre_shell.core.blur import (
        SharedBlurProvider, enable_window_blur, disable_window_blur
    )
    HAS_BLUR = True
except Exception:
    HAS_BLUR = False
    SharedBlurProvider = None
    enable_window_blur = lambda *a, **k: False
    disable_window_blur = lambda *a, **k: None


def resolve_anchor_widget(widget: Optional[QWidget]) -> Optional[QWidget]:
    """
    Finds the main button / shortcut widget for centering, climbing up from
    any inner child labels or icons if necessary.
    """
    if widget is None:
        return None

    curr = widget
    while curr is not None:
        cls_name = curr.__class__.__name__
        obj_name = curr.objectName() or ""
        # Known panel buttons & shortcuts
        if (
            cls_name in (
                "DockAppButton", "BrandButton", "ClockWidget", "VitreClockWidget",
                "StatusPill", "TrayToggleButton", "NotifBadgeButton", "VitreNotifBadgeButton",
                "VitreNotificationBadgeButton", "VitreButton", "VitreIconButton"
            ) or
            obj_name in ("dockAppBtn", "brandBtn", "clockWidget", "statusPill", "trayBtn", "notifBtn", "desktopShortcut") or
            (isinstance(curr, QPushButton) and detect_panel_placement(curr)[0])
        ):
            return curr
        if hasattr(curr, "app") and hasattr(curr, "instance_count"):
            return curr
        if curr.isWindow():
            break
        curr = curr.parentWidget()

    return widget


def detect_panel_placement(widget: Optional[QWidget]) -> Tuple[bool, str]:
    """
    Detects if a widget is part of a top/bottom panel or dock.
    Returns:
        (is_panel: bool, position: str) where position is 'top' or 'bottom'.
    """
    if widget is None:
        return False, "cursor"

    # 1. Inspect objectName and ancestry
    p = widget
    while p is not None:
        try:
            name = p.objectName() or ""
            if name == "topPanel":
                return True, "top"
            elif name in ("singleBottomPanel", "bottomDock"):
                return True, "bottom"
            if hasattr(p, "variant"):
                v = getattr(p, "variant")
                if v == "top":
                    return True, "top"
                elif v in ("single_bottom", "bottom", "dock"):
                    return True, "bottom"
            p = p.parentWidget()
        except Exception:
            break

    # 2. Check known widget classes / object names
    try:
        w_name = widget.objectName() or ""
        cls_name = widget.__class__.__name__
        if w_name in ("dockAppBtn",) or cls_name == "DockAppButton":
            return True, "bottom"
        if w_name in ("brandBtn", "clockWidget", "statusPill", "trayBtn", "notifBtn") or cls_name in (
            "BrandButton", "ClockWidget", "VitreClockWidget", "StatusPill", "TrayToggleButton", "NotifBadgeButton",
            "VitreNotifBadgeButton", "VitreNotificationBadgeButton"
        ):
            gpos = widget.mapToGlobal(QPoint(0, 0))
            screen = QApplication.screenAt(gpos) or QApplication.primaryScreen()
            if screen:
                s_geo = screen.geometry()
                if gpos.y() + widget.height() / 2.0 < s_geo.center().y():
                    return True, "top"
                else:
                    return True, "bottom"
            return True, "top"
    except Exception:
        pass

    # 3. Check screen geometry proximity for panel containers
    try:
        gpos = widget.mapToGlobal(QPoint(0, 0))
        screen = QApplication.screenAt(gpos) or QApplication.primaryScreen()
        if screen:
            s_geo = screen.geometry()
            # Top panel buttons are located at the very top (e.g. y <= top + 65)
            if s_geo.top() <= gpos.y() <= s_geo.top() + 65 and 0 < widget.height() <= 65:
                return True, "top"
            # Bottom panel/dock buttons are located near the bottom
            elif gpos.y() + widget.height() >= s_geo.bottom() - 80 and 0 < widget.height() <= 80:
                return True, "bottom"
    except Exception:
        pass

    return False, "cursor"


def calculate_tooltip_geometry(widget: Optional[QWidget], tip_size: QSize, cursor_pos: Optional[QPoint] = None) -> Tuple[QPoint, QPoint, str]:
    """
    Calculates (target_pos, start_pos, orientation) for the tooltip.
    Panel tooltips are strictly centered horizontally on the shortcut/button,
    and placed at a floating distance above (dock/bottom) or below (top panel).
    """
    tip_w = tip_size.width()
    tip_h = tip_size.height()

    target_widget = resolve_anchor_widget(widget) if widget else None
    if target_widget is None:
        target_widget = widget

    is_panel, orientation = detect_panel_placement(target_widget) if target_widget else (False, "cursor")

    cpos = cursor_pos or QCursor.pos()
    screen = None

    if is_panel and target_widget is not None:
        try:
            btn_gpos = target_widget.mapToGlobal(QPoint(0, 0))
            btn_w = target_widget.width()
            btn_h = target_widget.height()

            # Guard against unmapped / zero dimension target widgets during startup
            if btn_w <= 16:
                sh_w = target_widget.sizeHint().width()
                btn_w = sh_w if sh_w > 16 else 38
            if btn_h <= 16:
                sh_h = target_widget.sizeHint().height()
                btn_h = sh_h if sh_h > 16 else 38

            # If global position is unmapped (0, 0) but cursor is far away, use cursor
            if btn_gpos.x() == 0 and btn_gpos.y() == 0 and (cpos.x() > 50 or cpos.y() > 50):
                btn_gpos = QPoint(cpos.x() - btn_w // 2, cpos.y() - btn_h // 2)

            # Exact horizontal center axis of the shortcut or button
            btn_center_x = btn_gpos.x() + (btn_w / 2.0)
            center_x = int(round(btn_center_x - (tip_w / 2.0)))

            screen = QApplication.screenAt(btn_gpos) or QApplication.screenAt(cpos) or QApplication.primaryScreen()
            s_geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

            # Floating gap (12px) separating tooltip cleanly from the panel button
            floating_gap = 12

            if orientation == "top":
                # Appears UNDER the button with floating gap
                target_x = center_x
                target_y = btn_gpos.y() + btn_h + floating_gap
                start_y = target_y - 6  # slide down 6px into place
                # Guard: Top panel tooltip must never be placed higher than panel bottom
                if target_y < s_geo.top() + btn_h + floating_gap:
                    target_y = s_geo.top() + btn_h + floating_gap
                    start_y = target_y - 6
            else:
                # Appears ABOVE the button with floating gap
                target_x = center_x
                target_y = btn_gpos.y() - tip_h - floating_gap
                start_y = target_y + 6  # slide up 6px into place
                # Critical guard: Bottom panel tooltip must never be placed in the top half of the screen!
                if target_y < s_geo.center().y():
                    target_y = s_geo.bottom() - tip_h - floating_gap - 48
                    start_y = target_y + 6

            # Clamp within screen bounds while maintaining centering wherever possible
            target_x = max(s_geo.left() + 8, min(target_x, s_geo.right() - tip_w - 8))
            target_y = max(s_geo.top() + 6, min(target_y, s_geo.bottom() - tip_h - 6))
            start_x = target_x
            return QPoint(target_x, target_y), QPoint(start_x, start_y), orientation
        except Exception:
            pass

    # Cursor-relative fallback for normal window widgets
    screen = screen or QApplication.screenAt(cpos) or QApplication.primaryScreen()
    s_geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

    target_x = cpos.x() + 10
    target_y = cpos.y() + 20

    if target_y + tip_h > s_geo.bottom() - 8:
        target_y = cpos.y() - tip_h - 10
        start_y = target_y + 4
        orientation = "bottom"
    else:
        start_y = target_y - 4
        orientation = "top"

    target_x = max(s_geo.left() + 8, min(target_x, s_geo.right() - tip_w - 8))
    target_y = max(s_geo.top() + 6, min(target_y, s_geo.bottom() - tip_h - 6))
    start_x = target_x
    return QPoint(target_x, target_y), QPoint(start_x, start_y), orientation


class VitreToolTip(QWidget, VitreElementMixin):
    """
    A lightweight, top-level frosted glass tooltip widget with fast fade animations
    using internal contentOpacity to avoid QPA platform windowOpacity limitations.
    Supports unique ID registration and querying via VitreToolTip.getId("element_id").
    """
    def __init__(self, theme=None, parent=None, id: Optional[str] = None, **kwargs):
        super().__init__(None)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        if not self._id:
            self.setObjectName("vitreToolTip")
        self.setWindowFlags(
            Qt.WindowType.ToolTip |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.NoDropShadowWindowHint |
            Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)

        self._text: str = ""
        self._target_pos: QPoint = QPoint(0, 0)
        self._content_opacity: float = 1.0
        self._anim_group: Optional[QPropertyAnimation] = None
        self._hide_anim: Optional[QPropertyAnimation] = None
        self._slide_anim: Optional[QPropertyAnimation] = None
        self._is_hiding: bool = False

        # Subscribe to dynamic theme updates
        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_vitre_theme_changed)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("theme_changed", self.update_theme)
        except Exception:
            pass

    def _on_vitre_theme_changed(self, pal):
        self.update_theme()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        self.update()

    @Property(float)
    def contentOpacity(self) -> float:
        return self._content_opacity

    @contentOpacity.setter
    def contentOpacity(self, value: float):
        val = max(0.0, min(1.0, float(value)))
        if abs(self._content_opacity - val) > 0.001:
            self._content_opacity = val
            self.update()

    def windowOpacity(self) -> float:
        """Compatibility helper returning content opacity without calling QPA."""
        return self._content_opacity

    def setWindowOpacity(self, level: float):
        """Compatibility helper routing to contentOpacity without calling QPA."""
        self.contentOpacity = level

    def get_theme(self):
        if self.theme:
            return self.theme
        try:
            from src.vitre_ui.core.theme import VitreTheme
            cur = VitreTheme.current()
            if cur:
                return cur
        except Exception:
            pass
        try:
            from src.vitre_shell.core.config import config
            from src.vitre_shell.core.theme import Theme
            self.theme = Theme(config)
            return self.theme
        except Exception:
            return None

    def is_blur_enabled(self) -> bool:
        try:
            from src.vitre_shell.core.config import config
            return bool(config.get("theme.blurEnabled", config.get("theme.blur", True)))
        except Exception:
            theme = self.get_theme()
            if theme:
                return getattr(theme, "blur", True)
            return True

    def calculate_size(self, text: str) -> QSize:
        theme = self.get_theme()
        font = self.font()
        font_family = getattr(theme, "font_family", "Inter, Ubuntu, sans-serif").split(",")[0].strip()
        font.setFamily(font_family)
        font.setPointSize(10)
        font.setWeight(QFont.Weight.Medium)
        fm = QFontMetrics(font)

        lines = text.split("\n")
        max_w = 0
        for line in lines:
            w = fm.horizontalAdvance(line.strip())
            if w > max_w:
                max_w = w
        line_h = fm.height()
        total_h = line_h * len(lines) + max(0, (len(lines) - 1) * 4)

        # Comfortable, modern elevated capsule padding:
        # Base height strictly 38px, with 10px vertical padding
        tip_w = max(58, max_w + 28)
        tip_h = max(38, total_h + 18)
        return QSize(tip_w, tip_h)

    def show_tooltip(self, text: str, target_pos: QPoint, start_pos: QPoint, immediate: bool = False):
        """Displays tooltip with snappy fade-in animation."""
        self._stop_animations()
        self._is_hiding = False
        self._text = text
        self._target_pos = target_pos

        sz = self.calculate_size(text)
        self.setFixedSize(sz)

        theme = self.get_theme()
        is_dark = (getattr(theme, "mode", "dark") == "dark")
        if self.is_blur_enabled():
            try:
                enable_window_blur(int(self.winId()), is_dark=is_dark)
            except Exception:
                pass
        else:
            try:
                disable_window_blur(int(self.winId()))
            except Exception:
                pass

        # Always position at target_pos directly
        self.move(target_pos)

        if immediate or self.isVisible():
            # If already visible from another button, immediately snap to the new button's target position!
            self._content_opacity = 1.0
            self.show()
            self.raise_()
            self.update()
            return

        self._content_opacity = 0.0
        self.show()
        self.raise_()
        self.update()

        # Fast 90ms fade in using contentOpacity
        self._anim_group = QPropertyAnimation(self, b"contentOpacity", self)
        self._anim_group.setDuration(90)
        self._anim_group.setStartValue(0.0)
        self._anim_group.setEndValue(1.0)
        self._anim_group.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim_group.start()

    def transition_to(self, text: str, new_target: QPoint):
        """Immediately moves to new target position and refreshes content."""
        self._stop_animations()
        self._is_hiding = False
        self._text = text
        self._target_pos = new_target

        sz = self.calculate_size(text)
        self.setFixedSize(sz)
        self.move(new_target)
        self._content_opacity = 1.0
        self.show()
        self.raise_()
        self.update()

    def hide_tooltip(self, immediate: bool = False):
        """Hides tooltip with fast fade-out animation."""
        if not self.isVisible() and self._content_opacity <= 0.001:
            return

        self._stop_animations()
        self._is_hiding = True

        if immediate:
            self._content_opacity = 0.0
            self.hide()
            return

        # Fast 70ms fade out using contentOpacity
        self._hide_anim = QPropertyAnimation(self, b"contentOpacity", self)
        self._hide_anim.setDuration(70)
        self._hide_anim.setStartValue(self._content_opacity)
        self._hide_anim.setEndValue(0.0)
        self._hide_anim.setEasingCurve(QEasingCurve.Type.InQuad)
        self._hide_anim.finished.connect(self._on_hide_finished)
        self._hide_anim.start()

    def _on_hide_finished(self):
        if self._is_hiding:
            self._content_opacity = 0.0
            self.hide()

    def _stop_animations(self):
        if self._anim_group and self._anim_group.state() == QPropertyAnimation.State.Running:
            self._anim_group.stop()
        if self._hide_anim and self._hide_anim.state() == QPropertyAnimation.State.Running:
            self._hide_anim.stop()
        if self._slide_anim and self._slide_anim.state() == QPropertyAnimation.State.Running:
            self._slide_anim.stop()

    def paintEvent(self, event):
        if self._content_opacity <= 0.001:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.setOpacity(self._content_opacity)

        theme = self.get_theme()
        is_dark = True
        if hasattr(theme, "mode"):
            is_dark = (str(theme.mode).lower() != "light")
        elif hasattr(theme, "is_dark"):
            is_dark = bool(theme.is_dark)

        blur_on = self.is_blur_enabled()

        if blur_on:
            tint = QColor(18, 22, 34, 215) if is_dark else QColor(255, 255, 255, 225)
            border_col = QColor(255, 255, 255, 38) if is_dark else QColor(0, 0, 0, 24)
        else:
            tint = QColor(18, 22, 34, 255) if is_dark else QColor(255, 255, 255, 255)
            border_col = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 28)

        gpos = self.mapToGlobal(QPoint(0, 0))
        corner_radius = 9.5
        if HAS_BLUR and SharedBlurProvider is not None:
            SharedBlurProvider.paint_frosted_glass(
                painter=painter,
                rect=self.rect(),
                global_pos=gpos,
                tint_color=tint,
                border_color=border_col,
                corner_radius=corner_radius,
                blur_enabled=blur_on
            )
        else:
            path = QPainterPath()
            path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), corner_radius, corner_radius)
            painter.fillPath(path, QBrush(tint))
            painter.setPen(QPen(border_col, 1.0))
            painter.drawPath(path)

        # Subtle specular top highlight line for depth
        specular_pen = QPen(QColor(255, 255, 255, 45) if is_dark else QColor(255, 255, 255, 140), 1.0)
        painter.setPen(specular_pen)
        painter.drawLine(12, 1, self.width() - 12, 1)

        # Draw tooltip text - crystal clear text contrast
        raw_text = getattr(theme, "text_primary", None) or getattr(theme, "text", None)
        if is_dark:
            text_color = QColor(raw_text or "#ffffff")
        else:
            if raw_text and str(raw_text).lower() in ("#ffffff", "#fff", "white", "rgb(255,255,255)"):
                text_color = QColor("#0f172a")
            else:
                text_color = QColor(raw_text or "#0f172a")

        painter.setPen(text_color)
        font = self.font()
        font_family = getattr(theme, "font_family", "Inter, Ubuntu, sans-serif").split(",")[0].strip()
        font.setFamily(font_family)
        font.setPointSize(10)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)

        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._text)
        painter.end()


class VitreToolTipManager:
    """
    Singleton coordinator managing the active VitreToolTip instance and event filter.
    """
    _instance: Optional[VitreToolTip] = None
    _current_widget: Optional[weakref.ref] = None
    _leave_timer: Optional[QTimer] = None
    _auto_hide_timer: Optional[QTimer] = None

    @classmethod
    def get_tooltip(cls) -> VitreToolTip:
        if cls._instance is None:
            cls._instance = VitreToolTip()
        return cls._instance

    @classmethod
    def show_for_widget(cls, widget: QWidget, text: str, cursor_pos: Optional[QPoint] = None):
        if not text or not text.strip():
            cls.hide_tooltip(immediate=True)
            return

        cls._cancel_leave_timer()
        tip = cls.get_tooltip()

        # If already showing for this exact widget, text, and close position, do nothing
        current = cls.current_widget()
        cpos = cursor_pos or QCursor.pos()
        if (
            current is not None and
            current == widget and
            tip.isVisible() and
            not tip._is_hiding and
            tip._text == text and
            (tip._target_pos - cpos).manhattanLength() < 25
        ):
            return

        try:
            cls._current_widget = weakref.ref(widget)
        except Exception:
            cls._current_widget = None

        tip_size = tip.calculate_size(text)
        target_pos, start_pos, orient = calculate_tooltip_geometry(widget, tip_size, cursor_pos)

        # Immediately transition to the new target position
        if tip.isVisible():
            tip.transition_to(text, target_pos)
        else:
            tip.show_tooltip(text, target_pos, start_pos)

        # Start 5000ms safety auto-hide timer
        if cls._auto_hide_timer is None:
            cls._auto_hide_timer = QTimer()
            cls._auto_hide_timer.setSingleShot(True)
            cls._auto_hide_timer.timeout.connect(lambda: cls.hide_tooltip(immediate=False))
        cls._auto_hide_timer.start(5000)

    @classmethod
    def show_text(cls, text: str, pos: QPoint, widget: Optional[QWidget] = None):
        """Direct API equivalent to QToolTip.showText."""
        if not text or not text.strip():
            cls.hide_tooltip(immediate=True)
            return
        cls.show_for_widget(widget, text, pos)

    @classmethod
    def hide_tooltip(cls, immediate: bool = False):
        cls._cancel_leave_timer()
        if cls._auto_hide_timer is not None and cls._auto_hide_timer.isActive():
            cls._auto_hide_timer.stop()
        cls._current_widget = None
        if cls._instance is not None:
            cls._instance.hide_tooltip(immediate=immediate)

    @classmethod
    def schedule_leave_hide(cls, delay: int = 40):
        """
        Starts a short grace period when leaving before fading out.
        Crucially: does NOT restart the timer if already running, preventing
        continuous mouse movements from postponing the hide indefinitely!
        """
        if cls._leave_timer is None:
            cls._leave_timer = QTimer()
            cls._leave_timer.setSingleShot(True)
            cls._leave_timer.timeout.connect(lambda: cls.hide_tooltip(immediate=False))
        if not cls._leave_timer.isActive():
            cls._leave_timer.start(delay)

    @classmethod
    def _cancel_leave_timer(cls):
        if cls._leave_timer is not None and cls._leave_timer.isActive():
            cls._leave_timer.stop()

    @classmethod
    def current_widget(cls) -> Optional[QWidget]:
        if cls._current_widget is not None:
            try:
                w = cls._current_widget()
                if w is not None:
                    return w
            except Exception:
                pass
        return None

    @classmethod
    def is_visible(cls) -> bool:
        return cls._instance is not None and cls._instance.isVisible() and not cls._instance._is_hiding


class VitreToolTipFilter(QObject):
    """
    Application-wide event filter intercepting QEvent.ToolTip to render frosted glass tooltips.
    """
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        et = event.type()

        # 1. Intercept ToolTip event
        if et == QEvent.Type.ToolTip:
            if isinstance(watched, QWidget):
                # Don't show tooltip on VitreToolTip itself
                if watched.objectName() == "vitreToolTip":
                    return True

                # Extract tooltip text
                tip_text = watched.toolTip()
                target_widget = watched
                if not tip_text:
                    p = watched.parentWidget()
                    # If watched is a viewport of an item view (QAbstractItemView such as QTableWidget)
                    if p and isinstance(p, QAbstractItemView):
                        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                        idx = p.indexAt(pos)
                        if idx.isValid():
                            tip_text = idx.data(Qt.ItemDataRole.ToolTipRole)
                            if not tip_text and hasattr(p, "model") and p.model() and idx.column() != 0:
                                row_0_idx = p.model().index(idx.row(), 0)
                                if row_0_idx.isValid():
                                    tip_text = row_0_idx.data(Qt.ItemDataRole.ToolTipRole)
                            if tip_text:
                                target_widget = watched

                    if not tip_text:
                        while p and not tip_text and not p.isWindow():
                            tip_text = p.toolTip()
                            if tip_text:
                                target_widget = p
                                break
                            p = p.parentWidget()

                if tip_text and tip_text.strip():
                    # Resolve to main button/shortcut if child was hovered
                    anchor = resolve_anchor_widget(target_widget)
                    if anchor is not None:
                        target_widget = anchor

                    # CRITICAL: Suppress tooltip if dock preview is visible or app is actively running.
                    # Inactive applications (instance_count == 0, preview closed) will still display tooltips normally.
                    if (
                        getattr(target_widget, "_preview_visible", False) or
                        getattr(target_widget, "instance_count", 0) > 0
                    ):
                        VitreToolTipManager.hide_tooltip(immediate=True)
                        event.accept()
                        return True

                    # Check if dock preview popup is visible on desktop for dock items
                    desktop = target_widget.window() if hasattr(target_widget, "window") else None
                    popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
                    if popup and popup.isVisible():
                        if (
                            getattr(popup, "_anchor_widget", None) == target_widget or
                            getattr(target_widget, "objectName", lambda: "")() == "dockAppBtn"
                        ):
                            VitreToolTipManager.hide_tooltip(immediate=True)
                            event.accept()
                            return True

                    # Suppress tooltips if hovering inside the preview popup itself (unless it's an explicit action button like close)
                    curr_p = watched
                    while curr_p is not None:
                        if getattr(curr_p, "objectName", lambda: "")() == "windowPreviewPopup":
                            if not isinstance(watched, QPushButton):
                                VitreToolTipManager.hide_tooltip(immediate=True)
                                event.accept()
                                return True
                            break
                        if curr_p.isWindow():
                            break
                        curr_p = curr_p.parentWidget()

                    global_pos = None
                    if hasattr(event, "globalPosition"):
                        global_pos = event.globalPosition().toPoint()
                    elif hasattr(event, "globalPos"):
                        global_pos = event.globalPos()

                    VitreToolTipManager.show_for_widget(target_widget, tip_text.strip(), global_pos)
                    event.accept()
                    return True

            return False

        # 2. Intercept Enter on ANY other widget: immediately dismiss previous tooltip!
        if et == QEvent.Type.Enter:
            if isinstance(watched, QWidget) and watched.objectName() != "vitreToolTip":
                if VitreToolTipManager.is_visible():
                    cur = VitreToolTipManager.current_widget()
                    if cur is not None and cur != watched:
                        # If watched is not cur, and watched is not child or anchor of cur
                        anchor = resolve_anchor_widget(watched)
                        if anchor != cur and watched.parentWidget() != cur:
                            VitreToolTipManager.hide_tooltip(immediate=True)

        # 3. Intercept Leave event for smooth grace period
        if et == QEvent.Type.Leave:
            if isinstance(watched, QWidget):
                cur = VitreToolTipManager.current_widget()
                if cur is not None and (watched == cur or resolve_anchor_widget(watched) == cur):
                    VitreToolTipManager.schedule_leave_hide(40)

        # 4. Intercept MouseMove: hide when cursor moves away from active tooltip widget
        if et == QEvent.Type.MouseMove:
            if VitreToolTipManager.is_visible():
                cur = VitreToolTipManager.current_widget()
                if cur is not None:
                    try:
                        gpos = cur.mapToGlobal(QPoint(0, 0))
                        rect = QRect(gpos, cur.size())
                        cpos = QCursor.pos()
                        # If cursor is more than 15px outside the widget, dismiss immediately
                        if not rect.adjusted(-15, -15, 15, 15).contains(cpos):
                            VitreToolTipManager.hide_tooltip(immediate=True)
                        elif not rect.adjusted(-2, -2, 2, 2).contains(cpos):
                            VitreToolTipManager.schedule_leave_hide(40)
                    except Exception:
                        pass

        # 5. Intercept Clicks, Keys, Wheel, Focus to dismiss immediately
        if et in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick,
            QEvent.Type.Wheel,
            QEvent.Type.KeyPress,
            QEvent.Type.WindowDeactivate,
            QEvent.Type.ApplicationDeactivate,
            QEvent.Type.FocusOut
        ):
            if VitreToolTipManager.is_visible():
                VitreToolTipManager.hide_tooltip(immediate=True)

        return False


_filter_installed = False

def install_vitre_tooltip_filter(app: Optional[QApplication] = None):
    """
    Installs the Vitre frosted glass tooltip filter and hooks QToolTip methods.
    """
    global _filter_installed
    if _filter_installed:
        return

    qapp = app or QApplication.instance()
    if not qapp:
        return

    flt = VitreToolTipFilter(qapp)
    qapp.installEventFilter(flt)
    setattr(qapp, "_vitre_tooltip_filter", flt)

    # Monkeypatch QToolTip methods so programmatic calls also use VitreToolTip
    try:
        QToolTip.showText = lambda pos, text, w=None, rect=QRect(), msec=0: VitreToolTipManager.show_text(text, pos, w)
        QToolTip.hideText = lambda: VitreToolTipManager.hide_tooltip(immediate=True)
    except Exception:
        pass

    _filter_installed = True


# Standard Vitre UI Component Aliases
Tooltip = VitreToolTip
ToolTip = VitreToolTip
ToolTipManager = VitreToolTipManager
ToolTipFilter = VitreToolTipFilter

__all__ = [
    "VitreToolTip",
    "Tooltip",
    "ToolTip",
    "VitreToolTipManager",
    "ToolTipManager",
    "VitreToolTipFilter",
    "ToolTipFilter",
    "install_vitre_tooltip_filter",
    "calculate_tooltip_geometry",
    "detect_panel_placement",
    "resolve_anchor_widget",
]

