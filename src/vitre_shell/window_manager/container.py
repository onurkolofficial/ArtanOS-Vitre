"""
Vitre Shell Embedded Window Container
A modern, frameless, frosted-glass acrylic window container hosted directly
as an in-process widget inside the Artan Linux Desktop workspace.

Features:
- Live 60 FPS Gaussian frosted glass acrylic backdrop (Light & Dark theme reactive)
- 14px rounded corners with active accent glass highlight border (0px when maximized)
- Sleek drag-enabled header titlebar with vector icons and window controls (—, □, ✕)
- Smooth 8-direction edge & corner window resizing with interactive cursor indicators
- Safe work-area snapping and maximize / restore / minimize animations
- Double-click to maximize and proportional smooth un-maximize on titlebar drag
"""

from enum import Enum
from typing import Optional, Callable

from PySide6.QtWidgets import (
    QWidget, QFrame, QGraphicsDropShadowEffect, QApplication, QSizePolicy, QScrollArea,
    QTextEdit, QPlainTextEdit, QAbstractScrollArea
)
from PySide6.QtCore import (
    Qt, QPoint, QSize, QRect, QRectF, Signal, QEvent,
    QPropertyAnimation, QParallelAnimationGroup, QEasingCurve, Property, QThread
)
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QCursor, QMouseEvent,
    QPainterPath, QLinearGradient, QPixmap
)

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.scroll import enable_drag_scroll, enable_window_drag_scroll
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui import (
    VitreLayout, VitreCard, VitreLabel, VitreText, VitreButton
)
from src.vitre_shell.core.i18n import _

RESIZE_MARGIN = 8


def is_widget_valid(widget) -> bool:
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


class WindowState(Enum):
    NORMAL = "normal"
    MAXIMIZED = "maximized"
    MINIMIZED = "minimized"


class WindowAnimationOverlay(QWidget):
    """
    Lightweight, frameless snapshot overlay for buttery-smooth 60 FPS
    minimize and un-minimize (restore) animations to/from the dock.
    Draws a captured pixmap with rounded corners and opacity interpolation,
    or falls back to a stylized acrylic window card if no snapshot exists.
    """
    finished = Signal()

    def __init__(
        self,
        pixmap: Optional[QPixmap] = None,
        parent: Optional[QWidget] = None,
        title: str = "",
        icon_name: str = "app"
    ):
        super().__init__(parent)
        self.pixmap = pixmap
        self.window_title = title
        self.icon_name = icon_name
        self._opacity: float = 1.0
        self._anim_group: Optional[QParallelAnimationGroup] = None
        self._geom_anim: Optional[QPropertyAnimation] = None
        self._opacity_anim: Optional[QPropertyAnimation] = None

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def get_opacity(self) -> float:
        return self._opacity

    def set_opacity(self, val: float):
        self._opacity = max(0.0, min(1.0, float(val)))
        self.update()

    opacity = Property(float, get_opacity, set_opacity)

    def stop(self):
        if self._anim_group:
            self._anim_group.stop()
            self._anim_group = None

    def animate(
        self,
        start_rect: QRect,
        end_rect: QRect,
        start_opacity: float,
        end_opacity: float,
        duration: int = 200,
        easing: QEasingCurve.Type = QEasingCurve.Type.OutCubic,
        on_finished: Optional[Callable[[], None]] = None
    ):
        self.stop()
        self.setGeometry(start_rect)
        self.set_opacity(start_opacity)
        self.show()
        self.raise_()

        self._anim_group = QParallelAnimationGroup(self)

        self._geom_anim = QPropertyAnimation(self, b"geometry", self._anim_group)
        self._geom_anim.setDuration(duration)
        self._geom_anim.setStartValue(start_rect)
        self._geom_anim.setEndValue(end_rect)
        self._geom_anim.setEasingCurve(easing)
        self._anim_group.addAnimation(self._geom_anim)

        self._opacity_anim = QPropertyAnimation(self, b"opacity", self._anim_group)
        self._opacity_anim.setDuration(duration)
        self._opacity_anim.setStartValue(start_opacity)
        self._opacity_anim.setEndValue(end_opacity)
        self._opacity_anim.setEasingCurve(easing)
        self._anim_group.addAnimation(self._opacity_anim)

        def _cleanup():
            self._anim_group = None
            if on_finished:
                on_finished()
            self.finished.emit()
            self.deleteLater()

        self._anim_group.finished.connect(_cleanup)
        self._anim_group.start()

    def paintEvent(self, event):
        if self.width() <= 0 or self.height() <= 0:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setOpacity(self._opacity)

        path = QPainterPath()
        r = min(14.0, max(2.0, self.height() * 0.03))
        path.addRoundedRect(QRectF(self.rect()), r, r)
        painter.setClipPath(path)

        if self.pixmap and not self.pixmap.isNull():
            painter.drawPixmap(self.rect(), self.pixmap)
        else:
            # Fallback stylized frosted acrylic window card
            painter.fillRect(self.rect(), QColor(18, 24, 38, 230))
            tb_h = min(40, max(12, int(self.height() * 0.15)))
            painter.fillRect(QRect(0, 0, self.width(), tb_h), QColor(30, 41, 59, 240))
            painter.setPen(QPen(QColor(56, 189, 248, 160), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)


class VitreTitleBar(QFrame, VitreElementMixin):
    """
    Drag-enabled TitleBar for Artan Linux embedded window container.
    """
    def __init__(self, container: 'VitreWindowContainer', parent=None, theme=None):
        super().__init__(parent)
        self.container = container
        self.theme = theme or getattr(container, "theme", None)
        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._container_start_pos = QPoint()

        self.setObjectName("vitreTitleBar")
        self.setFixedHeight(48)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)

        layout = VitreLayout.horizontal(parent=self, spacing=6, margins=(12, 0, 8, 0))
        self.main_layout = layout

        # App Icon
        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        # App Title
        self.title_lbl = VitreText(container.title, parent=self)
        self.title_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl)

        # Optional Badge Pill
        self.badge_lbl = VitreText("", parent=self)
        self.badge_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.badge_lbl.hide()
        layout.addWidget(self.badge_lbl)

        # Center Stretch / Header custom actions container
        self.header_actions_layout = VitreLayout.horizontal(spacing=4, margins=0)
        layout.addLayout(self.header_actions_layout, 1)

        # Window Controls (—, □, ✕)
        self.btn_min = VitreButton(parent=self, variant="ghost")
        self.btn_min.setObjectName("windowMinBtn")
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(lambda _=False: self.container.minimize())
        layout.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        self.btn_max = VitreButton(parent=self, variant="ghost")
        self.btn_max.setObjectName("windowMaxBtn")
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_max.clicked.connect(lambda _=False: self.container.toggle_maximize() if getattr(self.container, "_maximizable", True) else None)
        layout.addWidget(self.btn_max, 0, Qt.AlignVCenter)

        self.btn_close = VitreButton(parent=self, variant="ghost")
        self.btn_close.setObjectName("windowCloseBtn")
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(lambda _=False: self.container.close_window())
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self.tab_bar_widget = None
        self.store_nav_widget = None
        self.store_title_widget = None
        self.store_refresh_btn = None

        self.update_theme(self.theme)

    def setup_tabbed_header(self, tab_bar_widget: QWidget):
        """
        Reconfigures titlebar for tabbed applications (Terminal, Files):
        [Icon] [TabBar (stretch)] [Min] [Max] [Close]
        """
        self.title_lbl.hide()
        self.badge_lbl.hide()
        while self.header_actions_layout.count():
            item = self.header_actions_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        tab_bar_widget.setParent(self)
        if hasattr(tab_bar_widget, "set_window_handler"):
            tab_bar_widget.set_window_handler(self)
        self.header_actions_layout.addWidget(tab_bar_widget, 1)
        self.tab_bar_widget = tab_bar_widget
        self.main_layout.setContentsMargins(8, 0, 8, 0)
        self.main_layout.setSpacing(6)

    def setup_store_header(self, nav_widget: QWidget, title_widget: QWidget, refresh_btn: VitreButton):
        """
        Reconfigures titlebar for Vitre Store:
        [Icon] [Back/Forward] [Title] [Stretch] [Refresh] [Min] [Max] [Close]
        """
        self.title_lbl.hide()
        self.badge_lbl.hide()
        while self.header_actions_layout.count():
            item = self.header_actions_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        nav_widget.setParent(self)
        title_widget.setParent(self)
        self.header_actions_layout.addWidget(nav_widget, 0, Qt.AlignVCenter)
        self.header_actions_layout.addWidget(title_widget, 0, Qt.AlignVCenter)
        self.header_actions_layout.addStretch(1)

        refresh_btn.setParent(self)
        idx = self.main_layout.indexOf(self.btn_min)
        if idx >= 0:
            self.main_layout.insertWidget(idx, refresh_btn, 0, Qt.AlignVCenter)
        else:
            self.main_layout.addWidget(refresh_btn, 0, Qt.AlignVCenter)

        self.store_nav_widget = nav_widget
        self.store_title_widget = title_widget
        self.store_refresh_btn = refresh_btn
        self.main_layout.setContentsMargins(10, 0, 8, 0)
        self.main_layout.setSpacing(8)

        self._update_store_header_theme()

    def _update_store_header_theme(self):
        if not hasattr(self, "store_refresh_btn") or not self.store_refresh_btn:
            return
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        icon_col = "#0f172a" if is_light else "#ffffff"
        btn_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.06)"
        btn_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_hover_bg = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.16)"
        btn_hover_border = "rgba(0, 0, 0, 0.15)" if is_light else "rgba(255, 255, 255, 0.25)"
        btn_disabled_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.02)"
        btn_disabled_border = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.05)"

        store_btn_style = f"""
            QPushButton#storeToolbarBtn, QPushButton#storeRefreshBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#storeToolbarBtn:hover, QPushButton#storeRefreshBtn:hover {{
                background: {btn_hover_bg};
                border-color: {btn_hover_border};
            }}
            QPushButton#storeToolbarBtn:pressed, QPushButton#storeRefreshBtn:pressed {{
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }}
            QPushButton#storeToolbarBtn:disabled, QPushButton#storeRefreshBtn:disabled {{
                background: {btn_disabled_bg};
                border: 1px solid {btn_disabled_border};
            }}
        """
        self.store_refresh_btn.setObjectName("storeRefreshBtn")
        self.store_refresh_btn.setStyleSheet(store_btn_style)
        self.store_refresh_btn.setIcon(SvgIconHelper.icon("refresh", icon_col, 13))

        if hasattr(self, "store_nav_widget") and self.store_nav_widget:
            for btn in self.store_nav_widget.findChildren(VitreButton):
                btn.setObjectName("storeToolbarBtn")
                btn.setStyleSheet(store_btn_style)

        if hasattr(self, "store_title_widget") and self.store_title_widget:
            title_col = "#0f172a" if is_light else "#ffffff"
            self.store_title_widget.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {title_col}; margin-left: 6px; background: transparent;")


    # Event delegation helpers for child widgets embedded in the titlebar
    def handle_titlebar_mouse_press(self, event: QMouseEvent):
        self.mousePressEvent(event)

    def handle_titlebar_mouse_move(self, event: QMouseEvent):
        self.mouseMoveEvent(event)

    def handle_titlebar_mouse_release(self, event: QMouseEvent):
        self.mouseReleaseEvent(event)

    def handle_titlebar_double_click(self, event: QMouseEvent):
        self.mouseDoubleClickEvent(event)

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        self._show_titlebar_context_menu(global_pos)

    def set_icon(self, icon_name: str, color: Optional[str] = None):
        if not color:
            mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
            color = "#0284c7" if mode == "light" else "#38bdf8"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color, 16))

    def set_title(self, title: str):
        self.title_lbl.setText(title)

    def retranslate_ui(self):
        """Retranslates titlebar control tooltips to active system language."""
        is_max = (self.container.window_state == WindowState.MAXIMIZED)
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_max.setToolTip(_("Restore") if is_max else _("Maximize"))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")

        if hasattr(self, "store_refresh_btn") and self.store_refresh_btn:
            self.store_refresh_btn.setToolTip(_("Refresh Catalog"))
        if hasattr(self, "store_nav_widget") and self.store_nav_widget:
            nav_btns = self.store_nav_widget.findChildren(VitreButton)
            if len(nav_btns) >= 2:
                nav_btns[0].setToolTip(_("Back"))
                nav_btns[1].setToolTip(_("Forward"))


    def set_badge(self, text: str):
        if text:
            self.badge_lbl.setText(text)
            self.badge_lbl.show()
        else:
            self.badge_lbl.hide()

    def update_active_state(self, active: bool):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        if active:
            title_col = "#0f172a" if is_light else "#ffffff"
            self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {title_col}; letter-spacing: 0.2px;")
            icon_col = "#0284c7" if is_light else "#38bdf8"
        else:
            title_col = "rgba(15, 23, 42, 0.60)" if is_light else "rgba(255, 255, 255, 0.60)"
            self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 500; color: {title_col}; letter-spacing: 0.2px;")
            icon_col = "#64748b" if is_light else "rgba(255, 255, 255, 0.50)"

        self.set_icon(self.container.icon_name, icon_col)

        is_max = (self.container.window_state == WindowState.MAXIMIZED)
        btn_icon_col = "#334155" if is_light else "#e2e8f0"
        max_icon_name = "window_restore" if is_max else "window_maximize"
        self.btn_max.setIcon(SvgIconHelper.icon(max_icon_name, btn_icon_col, 12))
        self.btn_max.setToolTip(_("Restore") if is_max else _("Maximize"))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        is_active = getattr(self.container, "_is_active", True)
        self.update_active_state(is_active)

        if is_light:
            self.badge_lbl.setStyleSheet("""
                background: rgba(0, 0, 0, 0.05);
                border: 1px solid rgba(0, 0, 0, 0.10);
                border-radius: 4px;
                padding: 1px 7px;
                font-size: 11px;
                font-weight: 600;
                color: #475569;
            """)
        else:
            self.badge_lbl.setStyleSheet("""
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 4px;
                padding: 1px 7px;
                font-size: 11px;
                font-weight: 600;
                color: #cbd5e1;
            """)

        icon_col = "#0f172a" if is_light else "#ffffff"
        btn_hover_bg = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_pressed_bg = "rgba(0, 0, 0, 0.15)" if is_light else "rgba(255, 255, 255, 0.22)"

        btn_style = f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:disabled {{
                background: transparent;
                opacity: 0.35;
            }}
            QPushButton:hover:enabled {{
                background: {btn_hover_bg};
            }}
            QPushButton:pressed:enabled {{
                background: {btn_pressed_bg};
            }}
        """
        self.btn_min.setStyleSheet(btn_style)
        self.btn_max.setStyleSheet(btn_style)

        is_max = (self.container.window_state == WindowState.MAXIMIZED)
        is_maximizable = getattr(self.container, "_maximizable", True)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", icon_col, 12))
        max_icon_name = "window_restore" if is_max else "window_maximize"

        if not is_maximizable:
            dimmed_col = "rgba(0, 0, 0, 0.28)" if is_light else "rgba(255, 255, 255, 0.28)"
            self.btn_max.setIcon(SvgIconHelper.icon(max_icon_name, dimmed_col, 12))
            self.btn_max.setToolTip("")
            self.btn_max.setEnabled(False)
            self.btn_max.setCursor(cursor_service.cursor(Qt.ArrowCursor))
        else:
            self.btn_max.setIcon(SvgIconHelper.icon(max_icon_name, icon_col, 12))
            self.btn_max.setToolTip(_("Restore") if is_max else _("Maximize"))
            self.btn_max.setEnabled(True)
            self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))

        self.btn_close.setIcon(SvgIconHelper.icon("window_close", icon_col, 12))

        self.btn_close.setStyleSheet(f"""
            QPushButton#windowCloseBtn, QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#windowCloseBtn:hover, QPushButton:hover {{
                background: rgba(239, 68, 68, 0.88);
            }}
            QPushButton#windowCloseBtn:pressed, QPushButton:pressed {{
                background: #dc2626;
            }}
        """)

        self._apply_style(is_maximized=is_max)
        self._update_store_header_theme()

    def _apply_style(self, is_maximized: bool = False):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        if is_maximized:
            parent = self.container.parentWidget()
            top_panel = getattr(parent, "top_panel", None) if parent else None
            has_gap = (top_panel and top_panel.isVisible()) or (self.container.y() > 0)
            tl_radius = "8px" if has_gap else "0px"
            tr_radius = "8px" if has_gap else "0px"
        else:
            tl_radius = "12px"
            tr_radius = "12px"

        bg_col = "rgba(255, 255, 255, 0.18)" if is_light else "rgba(255, 255, 255, 0.03)"
        border_b = "1px solid rgba(0, 0, 0, 0.08)" if is_light else "1px solid rgba(255, 255, 255, 0.08)"

        self.setStyleSheet(f"""
            QFrame#vitreTitleBar {{
                background: {bg_col};
                border-bottom: {border_b};
                border-top-left-radius: {tl_radius};
                border-top-right-radius: {tr_radius};
            }}
        """)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            modal_dlgs = self.container.get_modal_dialogs()
            if modal_dlgs:
                top_dlg = modal_dlgs[-1]
                self.container.activate()
                top_dlg.raise_()
                if hasattr(top_dlg, "activateWindow"):
                    top_dlg.activateWindow()
                event.accept()
                return

            self.container.activate()
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            # If clicking in top or corner resize margin of container, let container resize
            if self.container.window_state != WindowState.MAXIMIZED:
                local_in_container = self.container.mapFromGlobal(gp)
                edge = self.container._get_resize_edge(local_in_container)
                if edge != 0 and (edge not in (4,) or local_in_container.y() <= 2):
                    self.container._resizing = True
                    self.container._resize_edge = edge
                    self.container._drag_pos = gp
                    event.accept()
                    return

            self._is_dragging = True
            self._drag_start_pos = gp
            self._container_start_pos = self.container.pos()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._show_titlebar_context_menu(gp)
            event.accept()
        else:
            super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self._show_titlebar_context_menu(gp)
        event.accept()

    def _show_titlebar_context_menu(self, global_pos: QPoint):
        """Right-click titlebar context menu for window & workspace controls."""
        try:
            import time
            now = time.monotonic()
            if getattr(self, "_titlebar_context_menu_active", False):
                return
            if now - getattr(self, "_titlebar_context_menu_closed_at", 0.0) < 0.35:
                return

            self._titlebar_context_menu_active = True
            try:
                from src.vitre_ui import VitreMenu
                from src.vitre_shell.core.i18n import _
                menu = VitreMenu(theme=self.theme, parent=self)

                is_max = (self.container.window_state == WindowState.MAXIMIZED)
                if is_max:
                    menu.add_action(_("Restore"), lambda: self.container.restore(), icon_name="window_restore")
                else:
                    menu.add_action(_("Maximize"), lambda: self.container.maximize(), icon_name="window_maximize")

                menu.add_action(_("Minimize"), lambda: self.container.minimize(), icon_name="window_minimize")

                try:
                    from src.vitre_shell.core.config import config as _cfg
                    hide_ws = bool(_cfg.get("panel.hideWorkspaces", not _cfg.get("panel.showWorkspaces", True)))
                except Exception:
                    hide_ws = False

                if not hide_ws:
                    menu.add_separator()
                    ws_submenu = menu.add_submenu(_("Move to Workspace"), icon_name="layers")
                    current_ws = getattr(self.container, "workspace", 0)
                    for i in range(4):
                        ws_name = f"{_('Workspace')} {i + 1}"
                        if i == current_ws:
                            ws_name = f"✓  {ws_name}"
                        ws_submenu.add_action(ws_name, lambda _=False, idx=i: self.container.set_workspace(idx))

                menu.add_separator()
                menu.add_action(_("Close"), lambda: self.container.close_window(), icon_name="x")
                menu.exec(global_pos)
            finally:
                self._titlebar_context_menu_active = False
                self._titlebar_context_menu_closed_at = time.monotonic()
        except Exception as e:
            print(f"[TitleBar] context menu error: {e}")

    def mouseMoveEvent(self, event: QMouseEvent):
        curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()

        if self.container._resizing and (event.buttons() & Qt.MouseButton.LeftButton):
            self.container._perform_resize(curr_pos)
            event.accept()
            return

        if not self._is_dragging and not self.container._resizing and (event.buttons() & Qt.MouseButton.LeftButton):
            self._is_dragging = True
            self._drag_start_pos = curr_pos
            self._container_start_pos = self.container.pos()

        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            if self.container.window_state == WindowState.MAXIMIZED:
                max_w = max(1, self.container.width())
                ratio_x = max(0.1, min(0.9, (curr_pos.x() - self.container.x()) / max_w))

                self.container.restore(animate=False)

                restored_w = self.container.width()
                new_x = max(0, int(curr_pos.x() - (restored_w * ratio_x)))
                new_y = max(0, curr_pos.y() - 15)
                self.container.move(new_x, new_y)
                self._container_start_pos = QPoint(new_x, new_y)
                self._drag_start_pos = curr_pos

            delta = curr_pos - self._drag_start_pos
            new_pos = self._container_start_pos + delta

            # Clamp within desktop boundaries
            parent = self.container.parentWidget()
            parent_rect = parent.rect() if parent else QRect(0, 0, 1920, 1080)
            top_panel = getattr(parent, "top_panel", None) if parent else None
            min_y = (top_panel.geometry().bottom() + 6) if (top_panel and top_panel.isVisible()) else 0

            clamped_x = max(0, min(new_pos.x(), parent_rect.width() - 100))
            clamped_y = max(min_y, min(new_pos.y(), parent_rect.height() - 50))

            self.container.move(clamped_x, clamped_y)
            event.accept()
            return

        if self.container.window_state != WindowState.MAXIMIZED and not (event.buttons() & Qt.MouseButton.LeftButton):
            local_in_container = self.container.mapFromGlobal(curr_pos)
            edge = self.container._get_resize_edge(local_in_container)
            if edge != 0:
                self.container._update_cursor_for_edge(edge)
                self.setCursor(self.container.cursor())
                event.accept()
                return
            else:
                self.unsetCursor()

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self.container._resizing:
            self.container._resizing = False
            self.container._drag_pos = None
            self.container.setCursor(Qt.CursorShape.ArrowCursor)
            self.unsetCursor()
            if self.container.window_state == WindowState.NORMAL:
                self.container._normal_geometry = self.container.geometry()
            wm = getattr(self.container.parentWidget(), "window_manager", None)
            if wm:
                wm.save_workspaces_state()
            event.accept()
            return
        self._is_dragging = False
        if self.container.window_state == WindowState.NORMAL:
            self.container._normal_geometry = self.container.geometry()
        wm = getattr(self.container.parentWidget(), "window_manager", None)
        if wm:
            wm.save_workspaces_state()
        event.accept()

    def set_maximizable(self, maximizable: bool):
        self._maximizable = bool(maximizable)
        self.update_theme(self.theme)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            if not getattr(self.container, "_maximizable", True):
                event.accept()
                return
            self.container.toggle_maximize()
            event.accept()

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-files") or mime.hasUrls() or mime.hasFormat("application/x-vitre-shortcut") or mime.hasText():
            wm = getattr(self.container, "window_manager", None)
            if wm:
                wm.notify_drag_hover(self.container)
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-files") or mime.hasUrls() or mime.hasFormat("application/x-vitre-shortcut") or mime.hasText():
            wm = getattr(self.container, "window_manager", None)
            if wm:
                wm.notify_drag_hover(self.container)
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        wm = getattr(self.container, "window_manager", None)
        if wm:
            wm.cancel_drag_hover(self.container)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        wm = getattr(self.container, "window_manager", None)
        if wm:
            wm.cancel_drag_hover(self.container)
        cw = getattr(self.container, "_content_widget", None)
        if cw and hasattr(cw, "dropEvent"):
            try:
                cw.dropEvent(event)
                if event.isAccepted():
                    return
            except Exception:
                pass
        event.acceptProposedAction()


class VitreWindowContainer(QWidget):
    """
    Artan Linux In-Process Embedded Window Container.
    """
    closed = Signal()
    state_changed = Signal(WindowState)
    activated = Signal()
    workspace_changed = Signal(int)

    def __init__(
        self,
        app_id: str,
        title: str,
        icon_name: str = "app",
        parent: Optional[QWidget] = None,
        initial_size: QSize = QSize(960, 620),
        theme=None
    ):
        super().__init__(parent)
        self.app_id = app_id
        self.title = title
        self.icon_name = icon_name
        self.theme = theme or getattr(parent, "theme", None)

        self.window_state = WindowState.NORMAL
        self._normal_geometry = QRect(120, 80, initial_size.width(), initial_size.height())
        self._is_active = True
        self._maximizable: bool = True
        self._content_widget: Optional[QWidget] = None
        self.child_dialogs: list = []
        self._minimized_child_dialogs: list = []
        self.workspace: int = 0

        # Resizing state
        self._resizing = False
        self._resize_edge = 0
        self._drag_pos: Optional[QPoint] = None
        self._edge_cursor_widget: Optional[QWidget] = None

        # Animations state
        self.animations_enabled: bool = True
        try:
            from src.vitre_shell.core.config import config as _cfg
            self.animations_enabled = bool(_cfg.get("theme.animationsEnabled", True))
        except Exception:
            self.animations_enabled = True
        self._anim_duration_ms: int = 220
        self._geom_anim: Optional[QPropertyAnimation] = None
        self._current_overlay: Optional[WindowAnimationOverlay] = None
        self._is_animating_geometry: bool = False
        self._was_maximized_before_minimize: bool = False

        self.setObjectName(f"vitreWindowContainer_{app_id}")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setGeometry(self._normal_geometry)

        # Setup drop shadow for rich desktop depth
        try:
            from src.vitre_shell.core.config import config as _cfg
            self._shadows_enabled: bool = bool(_cfg.get("theme.shadowsEnabled", True))
        except Exception:
            self._shadows_enabled: bool = True

        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setOffset(0, 8)
        self.shadow.setEnabled(self._shadows_enabled)
        self.setGraphicsEffect(self.shadow)

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("shadows_changed", self.set_shadow_enabled)
        except Exception:
            pass

        self._init_ui()
        self.update_theme(self.theme)
        try:
            cursor_service.cursor_changed.connect(lambda *_: self.setCursor(cursor_service.cursor("arrow")))
        except Exception:
            pass

    def is_maximizable(self) -> bool:
        """Returns True if the container supports maximization."""
        return getattr(self, "_maximizable", True)

    def set_maximizable(self, maximizable: bool):
        """Enables or disables maximization for the container."""
        self._maximizable = bool(maximizable)
        if hasattr(self, "titlebar") and self.titlebar:
            if hasattr(self.titlebar, "btn_max"):
                self.titlebar.btn_max.setVisible(self._maximizable)

    def _init_ui(self):
        self.root_layout = VitreLayout.vertical(parent=self, spacing=0, margins=1)

        # 1. TitleBar
        self.titlebar = VitreTitleBar(self, self, theme=self.theme)
        self.titlebar.set_icon(self.icon_name)
        self.root_layout.addWidget(self.titlebar)

        # 2. Window Scroll Area & Content Container
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("vitreWindowScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(self.scroll_area.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self.content_area = QWidget(self.scroll_area)
        self.content_area.setObjectName("vitreWindowContentArea")
        self.content_layout = VitreLayout.vertical(parent=self.content_area, spacing=0, margins=0)
        self.scroll_area.setWidget(self.content_area)

        self.root_layout.addWidget(self.scroll_area, 1)

        self._has_internal_scroll = False
        def _container_scroll_wheel(ev):
            if getattr(self, "_has_internal_scroll", False):
                ev.ignore()
            else:
                QScrollArea.wheelEvent(self.scroll_area, ev)
        self.scroll_area.wheelEvent = _container_scroll_wheel

        self._install_focus_filter_recursive(self.titlebar)
        self._install_focus_filter_recursive(self.scroll_area)

    def _install_focus_filter_recursive(self, widget: Optional[QWidget]):
        if not widget:
            return
        widget.installEventFilter(self)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)

    def register_child_dialog(self, dlg: QWidget, is_modal: bool = True):
        """Registers a child/secondary dialog associated with this window."""
        if dlg:
            setattr(dlg, "_is_modal", is_modal)
            setattr(dlg, "_parent_container", self)
            if dlg not in self.child_dialogs:
                self.child_dialogs.append(dlg)
                try:
                    dlg.destroyed.connect(lambda: self.unregister_child_dialog(dlg))
                except Exception:
                    pass
            dlg.raise_()
            if hasattr(dlg, "activateWindow"):
                dlg.activateWindow()

    def unregister_child_dialog(self, dlg: QWidget):
        """Unregisters a child dialog when closed."""
        if dlg in self.child_dialogs:
            self.child_dialogs.remove(dlg)
        if hasattr(self, "_minimized_child_dialogs") and dlg in self._minimized_child_dialogs:
            self._minimized_child_dialogs.remove(dlg)

    def get_modal_dialogs(self) -> list:
        """Returns all visible modal dialogs belonging to this container."""
        return [d for d in self.child_dialogs if getattr(d, "_is_modal", True) and (d.isVisible() or not d.isHidden())]

    def set_workspace(self, ws: int, animate: Optional[bool] = None):
        """Assigns this container to a workspace (0..3) and synchronizes visibility."""
        parent = self.parentWidget()
        wm = getattr(self, "_window_manager", None) or getattr(parent, "window_manager", None)
        if wm and hasattr(wm, "move_window_to_workspace"):
            wm.move_window_to_workspace(self, ws, animate=animate)
            return

        if getattr(self, "workspace", 0) != ws:
            self.workspace = ws
            self.workspace_changed.emit(ws)
            if wm:
                if wm.active_workspace == ws:
                    if self.window_state != WindowState.MINIMIZED:
                        self.show()
                        self.raise_()
                        if hasattr(self, "_raise_child_dialogs"):
                            self._raise_child_dialogs()
                else:
                    self.hide()
                    for dlg in getattr(self, "child_dialogs", []):
                        if dlg and hasattr(dlg, "hide"):
                            dlg.hide()
                    if wm.active_window == self:
                        ws_wins = [w for w in wm.containers if getattr(w, "workspace", 0) == wm.active_workspace and w != self and w.window_state != WindowState.MINIMIZED]
                        if ws_wins:
                            wm.activate_window(ws_wins[-1])
                        else:
                            wm.clear_active_focus()
                wm.save_workspaces_state()
                if hasattr(wm, "desktop") and wm.desktop and hasattr(wm.desktop, "_update_dock_indicators"):
                    try:
                        wm.desktop._update_dock_indicators()
                    except Exception:
                        pass
                if hasattr(wm, "desktop") and wm.desktop and hasattr(wm.desktop, "_update_dock_active_app"):
                    try:
                        active_app = wm.active_window.app_id if wm.active_window else None
                        wm.desktop._update_dock_active_app(active_app)
                    except Exception:
                        pass

    def childEvent(self, event):
        super().childEvent(event)
        if event.type() == QEvent.Type.ChildAdded and event.child().isWidgetType():
            child = event.child()
            from PySide6.QtWidgets import QDialog
            if isinstance(child, QDialog) or (hasattr(child, "isWindow") and child.isWindow()):
                self.register_child_dialog(child)
            self._install_focus_filter_recursive(child)
            if isinstance(child, QScrollArea):
                is_in_tb = hasattr(self, "titlebar") and self.titlebar and (child is self.titlebar or self.titlebar.isAncestorOf(child))
                if not is_in_tb:
                    enable_drag_scroll(child)

    def eventFilter(self, watched, event):
        et = event.type()

        # 1. Resizing in progress: handle move and release regardless of which child is under cursor
        if self._resizing:
            if et == QEvent.Type.MouseMove:
                curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                self._perform_resize(curr_pos)
                return True
            elif et == QEvent.Type.MouseButtonRelease:
                self._resizing = False
                self._drag_pos = None
                if getattr(self, "_edge_cursor_widget", None) is not None:
                    try:
                        self._edge_cursor_widget.unsetCursor()
                    except Exception:
                        pass
                    self._edge_cursor_widget = None
                if isinstance(watched, QWidget):
                    try:
                        watched.unsetCursor()
                    except Exception:
                        pass
                self._update_cursor_for_edge(0)
                return True

        if et in (QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn):
            modal_dlgs = self.get_modal_dialogs()
            if modal_dlgs:
                top_dlg = modal_dlgs[-1]
                self.activate()
                top_dlg.raise_()
                if hasattr(top_dlg, "activateWindow"):
                    top_dlg.activateWindow()
                if hasattr(top_dlg, "setFocus"):
                    top_dlg.setFocus()
                if hasattr(top_dlg, "set_active"):
                    top_dlg.set_active(True)
                if et == QEvent.Type.MouseButtonPress and hasattr(top_dlg, "trigger_attention_effect"):
                    top_dlg.trigger_attention_effect()
                return True
            if not getattr(self, "_is_active", False):
                self.activate()

        # 2. Check edge hover and press on all child widgets
        if self.window_state != WindowState.MAXIMIZED and isinstance(watched, QWidget):
            gp = None
            if hasattr(event, "globalPosition"):
                gp = event.globalPosition().toPoint()
            elif hasattr(event, "globalPos"):
                gp = event.globalPos()

            if gp is not None:
                local_pos = self.mapFromGlobal(gp)
                edge = self._get_resize_edge(local_pos)

                if edge != 0:
                    is_in_tb = hasattr(self, "titlebar") and self.titlebar and (watched is self.titlebar or self.titlebar.isAncestorOf(watched))
                    if is_in_tb and edge == 4 and local_pos.y() > 2:
                        edge = 0

                if edge != 0:
                    if et == QEvent.Type.MouseMove:
                        if not (event.buttons() & Qt.MouseButton.LeftButton):
                            self._update_cursor_for_edge(edge)
                            if watched is not self:
                                watched.setCursor(self.cursor())
                                self._edge_cursor_widget = watched
                            return False
                    elif et == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                        self.activate()
                        self._resizing = True
                        self._resize_edge = edge
                        self._drag_pos = gp
                        return True
                else:
                    if et == QEvent.Type.MouseMove and not self._resizing:
                        if getattr(self, "_edge_cursor_widget", None) is not None:
                            try:
                                self._edge_cursor_widget.unsetCursor()
                            except Exception:
                                pass
                            self._edge_cursor_widget = None
                        if cursor_service.is_resize_cursor(watched.cursor()):
                            try:
                                watched.unsetCursor()
                            except Exception:
                                pass
                        if cursor_service.is_resize_cursor(self.cursor()):
                            self._update_cursor_for_edge(0)

            # Clean up on mouse leaving or focus lost
            if et in (QEvent.Type.Leave, QEvent.Type.FocusOut) and not self._resizing:
                if getattr(self, "_edge_cursor_widget", None) is not None:
                    try:
                        self._edge_cursor_widget.unsetCursor()
                    except Exception:
                        pass
                    self._edge_cursor_widget = None
                if cursor_service.is_resize_cursor(watched.cursor()):
                    try:
                        watched.unsetCursor()
                    except Exception:
                        pass
                if cursor_service.is_resize_cursor(self.cursor()):
                    self._update_cursor_for_edge(0)

        return super().eventFilter(watched, event)

    def contextMenuEvent(self, event):
        """Consume context menu events so they do not bubble to the underlying desktop."""
        event.accept()

    @property
    def content_widget(self) -> Optional[QWidget]:
        return getattr(self, "_content_widget", None)

    @content_widget.setter
    def content_widget(self, widget: QWidget):
        self.set_content_widget(widget)

    def set_content_widget(self, widget: QWidget):
        """Attaches application content widget inside the container and enables universal drag-scroll."""
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        widget.setParent(self.content_area)
        self._content_widget = widget
        self.content_layout.addWidget(widget, 1)
        self._install_focus_filter_recursive(widget)

        # Check if the content widget itself or its descendants manage their own scroll areas
        has_internal_scroll = (
            isinstance(widget, (QScrollArea, QAbstractScrollArea))
            or len(widget.findChildren(QAbstractScrollArea)) > 0
            or getattr(widget, "has_internal_scroll", False)
            or bool(widget.property("has_internal_scroll"))
        )
        self._has_internal_scroll = has_internal_scroll
        if has_internal_scroll:
            self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.scroll_area.verticalScrollBar().setEnabled(False)
            self.scroll_area.horizontalScrollBar().setEnabled(False)
            self.scroll_area.verticalScrollBar().setValue(0)
            self.scroll_area.horizontalScrollBar().setValue(0)
        else:
            self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.scroll_area.verticalScrollBar().setEnabled(True)
            self.scroll_area.horizontalScrollBar().setEnabled(False)
            self.scroll_area.horizontalScrollBar().setValue(0)

        # Enable drag-scroll across window container and all nested QScrollAreas in the app
        enable_window_drag_scroll(widget)
        if not has_internal_scroll:
            enable_drag_scroll(self.scroll_area)

        # Check if content widget explicitly declares maximizable flag
        if hasattr(widget, "maximizable") or hasattr(widget, "is_maximizable"):
            cw_max = getattr(widget, "maximizable", True)
            if callable(getattr(widget, "is_maximizable", None)):
                cw_max = widget.is_maximizable()
            self.set_maximizable(cw_max)

        # Check if content widget requests custom titlebar header integration (Terminal, Files, Store)
        if hasattr(widget, "attach_to_titlebar"):
            try:
                widget.attach_to_titlebar(self.titlebar)
            except Exception as e:
                print(f"[VitreWindowContainer] attach_to_titlebar error: {e}")
        elif hasattr(widget, "attach_to_container"):
            try:
                widget.attach_to_container(self)
            except Exception as e:
                print(f"[VitreWindowContainer] attach_to_container error: {e}")

        if hasattr(widget, "update_theme") and self.theme:
            try:
                self._content_widget.update_theme(self.theme)
            except Exception:
                pass

    def set_title(self, title: str):
        """Updates window title text across titlebar and Qt window metadata."""
        self.title = title
        if hasattr(self, "titlebar") and self.titlebar:
            self.titlebar.set_title(title)
        self.setWindowTitle(title)

    def retranslate_ui(self):
        """Retranslates window titlebar tooltips and content widget."""
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "retranslate_ui"):
            self.titlebar.retranslate_ui()
        if hasattr(self, "_content_widget") and hasattr(self._content_widget, "retranslate_ui"):
            try:
                self._content_widget.retranslate_ui()
            except Exception:
                pass

    def set_shadow_enabled(self, enabled: bool):
        """Toggles window drop shadow on or off in response to system settings."""
        self._shadows_enabled = bool(enabled)
        is_max = (self.window_state == WindowState.MAXIMIZED)
        if hasattr(self, "shadow") and self.shadow:
            self.shadow.setEnabled(self._shadows_enabled and not is_max)
        self.update()

    def update_theme(self, theme=None):
        """Live synchronization of light/dark theme styles."""
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        is_max = (self.window_state == WindowState.MAXIMIZED)

        if is_light:
            self.shadow.setColor(QColor(0, 0, 0, 50))
            self.shadow.setBlurRadius(28 if self._is_active else 18)
            sb_track = "transparent"
            sb_handle = "rgba(0, 0, 0, 0.18)"
            sb_handle_hover = "rgba(2, 132, 199, 0.65)"
            sb_handle_pressed = "#0284c7"
            content_radius = "0px" if is_max else "12px"
        else:
            self.shadow.setColor(QColor(56, 189, 248, 80) if self._is_active else QColor(0, 0, 0, 120))
            self.shadow.setBlurRadius(36 if self._is_active else 24)
            sb_track = "transparent"
            sb_handle = "rgba(255, 255, 255, 0.18)"
            sb_handle_hover = "rgba(56, 189, 248, 0.65)"
            sb_handle_pressed = "#38bdf8"
            content_radius = "0px" if is_max else "12px"

        try:
            from src.vitre_shell.core.config import config as _cfg
            self._shadows_enabled = bool(_cfg.get("theme.shadowsEnabled", True))
        except Exception:
            self._shadows_enabled = True

        if hasattr(self, "shadow") and self.shadow:
            self.shadow.setEnabled(self._shadows_enabled and not is_max)

        self.scroll_area.setStyleSheet(f"""
            QScrollArea#vitreWindowScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollArea#vitreWindowScrollArea > QWidget > QWidget {{
                background: transparent;
            }}
            QScrollBar:vertical {{
                background: {sb_track};
                width: 8px;
                margin: 4px 2px 4px 0px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {sb_handle};
                border-radius: 4px;
                min-height: 28px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {sb_handle_hover};
            }}
            QScrollBar::handle:vertical:pressed {{
                background: {sb_handle_pressed};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                background: transparent;
                border: none;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
            QScrollBar:horizontal {{
                background: {sb_track};
                height: 8px;
                margin: 0px 4px 2px 4px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: {sb_handle};
                border-radius: 4px;
                min-width: 28px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {sb_handle_hover};
            }}
            QScrollBar::handle:horizontal:pressed {{
                background: {sb_handle_pressed};
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
                background: transparent;
                border: none;
            }}
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
                background: transparent;
            }}
        """)

        self.content_area.setStyleSheet(f"""
            QWidget#vitreWindowContentArea {{
                background: transparent;
                border-bottom-left-radius: {content_radius};
                border-bottom-right-radius: {content_radius};
            }}
        """)

        if hasattr(self, "titlebar"):
            self.titlebar.update_theme(self.theme)

        if hasattr(self, "_content_widget") and self._content_widget and hasattr(self._content_widget, "update_theme"):
            try:
                self._content_widget.update_theme(self.theme)
            except Exception:
                pass

        self.update()

    @property
    def is_active(self) -> bool:
        return getattr(self, "_is_active", False)

    def set_active(self, active: bool):
        self._is_active = active
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        if is_light:
            self.shadow.setColor(QColor(0, 0, 0, 50 if active else 22))
            self.shadow.setBlurRadius(28 if active else 14)
            self.shadow.setOffset(0, 8 if active else 4)
        else:
            self.shadow.setColor(QColor(56, 189, 248, 80) if active else QColor(0, 0, 0, 90))
            self.shadow.setBlurRadius(36 if active else 20)
            self.shadow.setOffset(0, 8 if active else 4)

        if hasattr(self, "shadow") and self.shadow:
            is_max = (self.window_state == WindowState.MAXIMIZED)
            shadows_on = getattr(self, "_shadows_enabled", True)
            self.shadow.setEnabled(shadows_on and not is_max)

        if hasattr(self, "titlebar"):
            self.titlebar.update_active_state(active)

        self.update()

        # Keep open child dialogs cleanly drawn on top so container's repaint/shadow never overwrites them
        for dlg in list(getattr(self, "child_dialogs", [])):
            if dlg and (dlg.isVisible() or not dlg.isHidden()):
                if hasattr(dlg, "set_active"):
                    dlg.set_active(active)
                dlg.raise_()
                dlg.update()

    def _should_animate(self, animate: Optional[bool] = None) -> bool:
        if animate is not None:
            return bool(animate)
        if not getattr(self, "animations_enabled", True):
            return False
        if not self.parentWidget():
            return False
        # If running in a synchronous/test thread without an active event loop, skip animations
        try:
            if QThread.currentThread().loopLevel() == 0:
                return False
        except Exception:
            pass
        return True

    def _stop_animations(self):
        self._is_animating_geometry = False
        if hasattr(self, "_geom_anim") and self._geom_anim:
            self._geom_anim.stop()
            self._geom_anim = None
        if hasattr(self, "_current_overlay") and self._current_overlay:
            self._current_overlay.stop()
            self._current_overlay.deleteLater()
            self._current_overlay = None

    def _apply_content_area_style(self, is_maximized: bool):
        radius = "0px" if is_maximized else "12px"
        self.content_area.setStyleSheet(f"""
            QWidget#vitreWindowContentArea {{
                background: transparent;
                border-bottom-left-radius: {radius};
                border-bottom-right-radius: {radius};
            }}
        """)

    def _raise_child_dialogs(self):
        for dlg in list(getattr(self, "child_dialogs", [])):
            if dlg and (dlg.isVisible() or not dlg.isHidden()):
                if hasattr(dlg, "set_active"):
                    dlg.set_active(getattr(self, "_is_active", True))
                dlg.raise_()
                dlg.update()
                if hasattr(dlg, "activateWindow"):
                    dlg.activateWindow()

    def _restore_child_dialogs(self):
        to_restore = list(getattr(self, "_minimized_child_dialogs", []))
        self._minimized_child_dialogs = []
        for dlg in to_restore:
            if dlg in getattr(self, "child_dialogs", []):
                dlg.show()
                dlg.raise_()
                dlg.update()
                if hasattr(dlg, "activateWindow"):
                    dlg.activateWindow()

    def get_dock_target_rect(self) -> QRect:
        """Returns the geometry of the target dock button or center-bottom dock area in desktop coordinates."""
        parent = self.parentWidget()
        if parent:
            if hasattr(parent, "window_manager") and hasattr(parent.window_manager, "get_dock_app_rect"):
                rect = parent.window_manager.get_dock_app_rect(self.app_id)
                if rect and rect.isValid():
                    return rect

            # Search dock or bottom_panel for the exact app button
            for host in (getattr(parent, "dock", None), getattr(parent, "bottom_panel", None)):
                if host and hasattr(host, "app_buttons") and host.app_buttons:
                    btn = host.app_buttons.get(self.app_id)
                    if not btn and hasattr(self, "app_id"):
                        clean = self.app_id.replace("vitre-", "").split()[0]
                        btn = host.app_buttons.get(clean)
                    if btn and is_widget_valid(btn) and btn.isVisible() and btn.width() > 0:
                        btn_pos = btn.mapTo(parent, QPoint(0, 0))
                        return QRect(btn_pos.x(), btn_pos.y(), btn.width(), btn.height())

            dock = getattr(parent, "dock", None)
            if dock and is_widget_valid(dock) and dock.isVisible():
                dock_p = dock.mapTo(parent, QPoint(0, 0))
                center_x = dock_p.x() + dock.width() // 2
                center_y = dock_p.y() + dock.height() // 2
                return QRect(center_x - 24, center_y - 24, 48, 48)
            d_w = parent.width() if parent.width() > 0 else 1280
            d_h = parent.height() if parent.height() > 0 else 720
            return QRect(d_w // 2 - 24, d_h - 48, 48, 48)
        return QRect(640 - 24, 672, 48, 48)

    def _notify_desktop_raise(self):
        desktop = self.parentWidget() or getattr(self, "desktop", None)
        if desktop and hasattr(desktop, "raise_notifications"):
            desktop.raise_notifications()

    def _focus_content(self):
        """Transfers keyboard focus inside this window (Alt+Tab / preview activation).

        Keeps focus untouched when it is already inside this window; otherwise
        focuses the content widget (or its first focusable descendant).
        """
        try:
            fw = QApplication.focusWidget()
            if fw is not None:
                p = fw
                while p is not None:
                    if p is self:
                        return
                    p = p.parentWidget()
            cw = getattr(self, "content_widget", None) or getattr(self, "_content_widget", None)
            candidates = []
            if cw is not None:
                try:
                    if cw.isEnabled() and cw.focusPolicy() != Qt.NoFocus:
                        candidates.append(cw)
                    for child in cw.findChildren(QWidget):
                        try:
                            if (child.isVisibleTo(self) and child.isEnabled()
                                    and child.focusPolicy() != Qt.NoFocus
                                    and child not in candidates):
                                candidates.append(child)
                        except Exception:
                            continue
                except Exception:
                    pass
            for w in candidates:
                try:
                    w.setFocus(Qt.ActiveWindowFocusReason)
                    if QApplication.focusWidget() is w:
                        return
                except Exception:
                    continue
        except Exception:
            pass

    def activate(self, *args, animate: Optional[bool] = None):
        """Brings this window to the top and sets active focus."""
        if self.window_state == WindowState.MINIMIZED:
            self.restore_from_minimized(animate=animate)
            return

        self.raise_()
        self.set_active(True)
        self.activated.emit()
        self._raise_child_dialogs()
        self._notify_desktop_raise()
        self._focus_content()

    def toggle_maximize(self, *args, animate: Optional[bool] = None):
        if not self.is_maximizable():
            return
        if self.window_state == WindowState.MAXIMIZED:
            self.restore(animate=animate)
        else:
            self.maximize(animate=animate)

    def maximize(self, *args, animate: Optional[bool] = None):
        if not self.is_maximizable():
            return
        if self.window_state == WindowState.MAXIMIZED and not getattr(self, "_is_animating_geometry", False):
            return

        if self.window_state == WindowState.NORMAL:
            self._normal_geometry = self.geometry()

        self.window_state = WindowState.MAXIMIZED
        self._was_maximized_before_minimize = False

        parent = self.parentWidget()
        if parent:
            if hasattr(parent, "window_manager") and hasattr(parent.window_manager, "get_safe_work_area"):
                safe_rect = parent.window_manager.get_safe_work_area()
            else:
                top_panel = getattr(parent, "top_panel", None)
                if top_panel and top_panel.isVisible():
                    top_inset = top_panel.geometry().bottom() + 6
                elif hasattr(parent, "top_panel_height") and getattr(parent, "top_panel_height", 0) > 0:
                    top_inset = getattr(parent, "top_panel_height", 36) + 6
                else:
                    top_inset = 0
                bottom_inset = getattr(parent, "bottom_inset", 68)
                safe_rect = QRect(
                    0,
                    top_inset,
                    parent.width(),
                    max(200, parent.height() - top_inset - bottom_inset)
                )
        else:
            safe_rect = QRect(0, 0, 1280, 720)

        should_anim = self._should_animate(animate)

        if not should_anim:
            self._stop_animations()
            self.setGeometry(safe_rect)
            self.titlebar.update_active_state(self._is_active)
            self.titlebar._apply_style(is_maximized=True)
            self._apply_content_area_style(is_maximized=True)
            if hasattr(self, "shadow") and self.shadow:
                self.shadow.setEnabled(False)
            self.state_changed.emit(self.window_state)
            self.update()
            self._raise_child_dialogs()
            return

        # Animated maximize
        self._stop_animations()
        self._is_animating_geometry = True
        start_rect = self.geometry()

        if hasattr(self, "shadow") and self.shadow:
            self.shadow.setEnabled(False)
        self.titlebar.update_active_state(self._is_active)

        self._geom_anim = QPropertyAnimation(self, b"geometry", self)
        self._geom_anim.setDuration(self._anim_duration_ms)
        self._geom_anim.setStartValue(start_rect)
        self._geom_anim.setEndValue(safe_rect)
        self._geom_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _on_max_finished():
            self._is_animating_geometry = False
            self._geom_anim = None
            self.setGeometry(safe_rect)
            self.titlebar._apply_style(is_maximized=True)
            self._apply_content_area_style(is_maximized=True)
            if hasattr(self, "shadow") and self.shadow:
                self.shadow.setEnabled(False)
            self.state_changed.emit(self.window_state)
            self.update()
            self._raise_child_dialogs()

        self._geom_anim.finished.connect(_on_max_finished)
        self._geom_anim.start()

    def restore(self, *args, animate: Optional[bool] = None):
        if self.window_state == WindowState.MINIMIZED:
            self.restore_from_minimized(animate=animate)
            return

        if self.window_state == WindowState.NORMAL and not self.isHidden() and not getattr(self, "_is_animating_geometry", False):
            return

        self.window_state = WindowState.NORMAL
        self._was_maximized_before_minimize = False
        if self.isHidden():
            self.show()

        target_rect = (
            self._normal_geometry
            if hasattr(self, "_normal_geometry") and self._normal_geometry.isValid()
            else QRect(120, 80, 960, 620)
        )

        should_anim = self._should_animate(animate)

        if not should_anim:
            self._stop_animations()
            self.setGeometry(target_rect)
            self.titlebar.update_active_state(self._is_active)
            self.titlebar._apply_style(is_maximized=False)
            self._apply_content_area_style(is_maximized=False)
            if hasattr(self, "shadow") and self.shadow:
                self.shadow.setEnabled(getattr(self, "_shadows_enabled", True))
            self.state_changed.emit(self.window_state)
            self.update()
            self._restore_child_dialogs()
            return

        # Animated restore
        self._stop_animations()
        self._is_animating_geometry = True
        start_rect = self.geometry()

        if hasattr(self, "shadow") and self.shadow:
            self.shadow.setEnabled(False)
        self.titlebar.update_active_state(self._is_active)
        self.titlebar._apply_style(is_maximized=False)
        self._apply_content_area_style(is_maximized=False)

        self._geom_anim = QPropertyAnimation(self, b"geometry", self)
        self._geom_anim.setDuration(self._anim_duration_ms)
        self._geom_anim.setStartValue(start_rect)
        self._geom_anim.setEndValue(target_rect)
        self._geom_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _on_restore_finished():
            self._is_animating_geometry = False
            self._geom_anim = None
            self.setGeometry(target_rect)
            if hasattr(self, "shadow") and self.shadow:
                self.shadow.setEnabled(getattr(self, "_shadows_enabled", True))
            self.state_changed.emit(self.window_state)
            self.update()
            self._restore_child_dialogs()

        self._geom_anim.finished.connect(_on_restore_finished)
        self._geom_anim.start()

    def minimize(self, *args, animate: Optional[bool] = None):
        if self.window_state == WindowState.MINIMIZED:
            return

        if self.window_state == WindowState.MAXIMIZED:
            self._was_maximized_before_minimize = True
        elif self.window_state == WindowState.NORMAL:
            self._was_maximized_before_minimize = False
            if not getattr(self, "_is_animating_geometry", False):
                self._normal_geometry = self.geometry()

        try:
            if self.width() > 0 and self.height() > 0:
                pix = QPixmap(self.size())
                pix.fill(Qt.transparent)
                self.render(pix)
                if not pix.isNull() and pix.width() > 0 and pix.height() > 0:
                    self._cached_preview_pixmap = pix
                else:
                    pm = self.grab()
                    if pm and not pm.isNull():
                        self._cached_preview_pixmap = pm
        except Exception:
            pass

        self._stop_animations()
        self.window_state = WindowState.MINIMIZED

        # Also hide open child dialogs when minimizing parent application, remembering only the visible ones
        self._minimized_child_dialogs = []
        for dlg in list(getattr(self, "child_dialogs", [])):
            if dlg and (dlg.isVisible() or not dlg.isHidden()):
                self._minimized_child_dialogs.append(dlg)
                dlg.hide()

        start_rect = self.geometry()
        target_rect = self.get_dock_target_rect()

        should_anim = self._should_animate(animate)

        self.hide()
        self.state_changed.emit(self.window_state)

        # Notify window manager to transfer active focus to next visible window or clear
        try:
            wm = getattr(self, "_window_manager", None) or (self.parentWidget() and getattr(self.parentWidget(), "window_manager", None))
            if wm and getattr(wm, "active_window", None) == self:
                ws_idx = getattr(self, "workspace", getattr(wm, "active_workspace", 0))
                vis = [w for w in getattr(wm, "containers", []) if getattr(w, "workspace", 0) == ws_idx and w != self and getattr(w, "window_state", None) != WindowState.MINIMIZED and not w.isHidden()]
                if vis:
                    wm.activate_window(vis[-1])
                else:
                    wm.active_window = None
                    if hasattr(wm, "active_window_changed"):
                        wm.active_window_changed.emit(None)
        except Exception:
            pass

        if should_anim:
            parent = self.parentWidget()
            if parent:
                overlay = WindowAnimationOverlay(
                    self._cached_preview_pixmap,
                    parent=parent,
                    title=self.title,
                    icon_name=self.icon_name
                )
                self._current_overlay = overlay
                overlay.animate(
                    start_rect=start_rect,
                    end_rect=target_rect,
                    start_opacity=1.0,
                    end_opacity=0.0,
                    duration=self._anim_duration_ms,
                    easing=QEasingCurve.Type.InQuad,
                    on_finished=lambda: setattr(self, "_current_overlay", None)
                )

    def restore_from_minimized(self, *args, animate: Optional[bool] = None):
        """Restores a minimized window with smooth zoom-up animation from dock."""
        self._stop_animations()

        was_max = getattr(self, "_was_maximized_before_minimize", False)
        if was_max:
            self.window_state = WindowState.MAXIMIZED
            parent = self.parentWidget()
            if parent and hasattr(parent, "window_manager") and hasattr(parent.window_manager, "get_safe_work_area"):
                target_rect = parent.window_manager.get_safe_work_area()
            else:
                target_rect = getattr(self, "_normal_geometry", QRect(0, 42, 1280, 678))
        else:
            self.window_state = WindowState.NORMAL
            target_rect = getattr(self, "_normal_geometry", QRect(120, 80, 960, 620))

        should_anim = self._should_animate(animate)

        if not should_anim:
            self.setGeometry(target_rect)
            self.show()
            self.raise_()
            self.set_active(True)
            self.titlebar.update_active_state(True)
            self.titlebar._apply_style(is_maximized=was_max)
            self._apply_content_area_style(is_maximized=was_max)
            self.state_changed.emit(self.window_state)
            self.activated.emit()
            self._restore_child_dialogs()
            self._notify_desktop_raise()
            self.update()
            self._focus_content()
            return

        # Animated restore from dock
        start_rect = self.get_dock_target_rect()
        parent = self.parentWidget()

        self.setGeometry(target_rect)
        self.titlebar.update_active_state(True)
        self.titlebar._apply_style(is_maximized=was_max)
        self._apply_content_area_style(is_maximized=was_max)

        def _on_restore_finished():
            self._current_overlay = None
            self.show()
            self.raise_()
            self.set_active(True)
            parent = self.parentWidget()
            wm = getattr(parent, "window_manager", None)
            if wm:
                wm.active_window = self
                if hasattr(wm, "_mru_containers") and self in wm._mru_containers:
                    wm._mru_containers.remove(self)
                if hasattr(wm, "_mru_containers"):
                    wm._mru_containers.insert(0, self)
                if hasattr(wm, "active_window_changed"):
                    wm.active_window_changed.emit(self.app_id)
            self.state_changed.emit(self.window_state)
            self.activated.emit()
            self._restore_child_dialogs()
            self._notify_desktop_raise()
            self.update()
            self._focus_content()

        overlay = WindowAnimationOverlay(
            self._cached_preview_pixmap,
            parent=parent,
            title=self.title,
            icon_name=self.icon_name
        )
        self._current_overlay = overlay
        overlay.animate(
            start_rect=start_rect,
            end_rect=target_rect,
            start_opacity=0.15,
            end_opacity=1.0,
            duration=self._anim_duration_ms,
            easing=QEasingCurve.Type.OutCubic,
            on_finished=_on_restore_finished
        )

    def close_window(self):
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("shadows_changed", self.set_shadow_enabled)
        except Exception:
            pass
        if hasattr(self, "_content_widget") and self._content_widget:
            if hasattr(self._content_widget, "cleanup"):
                try:
                    self._content_widget.cleanup()
                except Exception:
                    pass
        self._stop_animations()
        self.closed.emit()
        self.deleteLater()

    def closeEvent(self, event):
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("shadows_changed", self.set_shadow_enabled)
        except Exception:
            pass
        if hasattr(self, "_content_widget") and self._content_widget:
            if hasattr(self._content_widget, "cleanup"):
                try:
                    self._content_widget.cleanup()
                except Exception:
                    pass
        super().closeEvent(event)

    @property
    def window_manager(self):
        if hasattr(self, "_window_manager") and self._window_manager:
            return self._window_manager
        parent = self.parentWidget()
        if parent and hasattr(parent, "window_manager"):
            return parent.window_manager
        return None

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-files") or mime.hasUrls() or mime.hasFormat("application/x-vitre-shortcut") or mime.hasText():
            wm = self.window_manager
            if wm:
                wm.notify_drag_hover(self)
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-files") or mime.hasUrls() or mime.hasFormat("application/x-vitre-shortcut") or mime.hasText():
            wm = self.window_manager
            if wm:
                wm.notify_drag_hover(self)
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        wm = self.window_manager
        if wm:
            wm.cancel_drag_hover(self)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        wm = self.window_manager
        if wm:
            wm.cancel_drag_hover(self)
        if self._content_widget and hasattr(self._content_widget, "dropEvent"):
            try:
                self._content_widget.dropEvent(event)
                if event.isAccepted():
                    return
            except Exception:
                pass
        event.acceptProposedAction()

    # --------------------------------------------------------------------------- #
    # 8-Direction Window Resizing
    # --------------------------------------------------------------------------- #
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Delete, Qt.Key_Back, Qt.Key_Delete):
            # Forward DEL to content widget if it supports _action_delete
            if hasattr(self, "_content_widget") and self._content_widget:
                if hasattr(self._content_widget, "_action_delete"):
                    self._content_widget._action_delete()
                    event.accept()
                    return
        super().keyPressEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        modal_dlgs = self.get_modal_dialogs()
        if modal_dlgs:
            top_dlg = modal_dlgs[-1]
            self.activate()
            top_dlg.raise_()
            if hasattr(top_dlg, "activateWindow"):
                top_dlg.activateWindow()
            if hasattr(top_dlg, "setFocus"):
                top_dlg.setFocus()
            event.accept()
            return

        self.activate()
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.pos()
            edge = self._get_resize_edge(pos)
            if edge != 0 and self.window_state != WindowState.MAXIMIZED:
                self._resizing = True
                self._resize_edge = edge
                self._drag_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.pos()
        if self._resizing and (event.buttons() & Qt.MouseButton.LeftButton):
            curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._perform_resize(curr_pos)
            event.accept()
        else:
            edge = self._get_resize_edge(pos)
            self._update_cursor_for_edge(edge)
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._resizing = False
        self._drag_pos = None
        if getattr(self, "_edge_cursor_widget", None) is not None:
            try:
                self._edge_cursor_widget.unsetCursor()
            except Exception:
                pass
            self._edge_cursor_widget = None
        self._update_cursor_for_edge(0)
        event.accept()

    def leaveEvent(self, event):
        if not self._resizing:
            if getattr(self, "_edge_cursor_widget", None) is not None:
                try:
                    self._edge_cursor_widget.unsetCursor()
                except Exception:
                    pass
                self._edge_cursor_widget = None
            if cursor_service.is_resize_cursor(self.cursor()):
                self._update_cursor_for_edge(0)
        super().leaveEvent(event)

    def _get_resize_edge(self, pos: QPoint) -> int:
        if self.window_state == WindowState.MAXIMIZED:
            return 0
        edge = 0
        w, h = self.width(), self.height()
        if pos.x() <= RESIZE_MARGIN:
            edge |= 1  # Left
        elif pos.x() >= w - RESIZE_MARGIN:
            edge |= 2  # Right
        if pos.y() <= RESIZE_MARGIN:
            edge |= 4  # Top
        elif pos.y() >= h - RESIZE_MARGIN:
            edge |= 8  # Bottom
        return edge

    def _update_cursor_for_edge(self, edge: int):
        if edge in (1, 2):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeHorCursor))
        elif edge in (4, 8):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeVerCursor))
        elif edge in (1 | 4, 2 | 8):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeBDiagCursor))
        elif edge in (2 | 4, 1 | 8):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeFDiagCursor))
        else:
            self.setCursor(cursor_service.cursor(Qt.CursorShape.ArrowCursor))

    def _perform_resize(self, global_pos: QPoint):
        if not self._drag_pos:
            return
        dx = global_pos.x() - self._drag_pos.x()
        dy = global_pos.y() - self._drag_pos.y()
        self._drag_pos = global_pos

        geo = self.geometry()
        min_w = self.minimumWidth() if self.minimumWidth() > 0 else 0
        min_h = self.minimumHeight() if self.minimumHeight() > 0 else 0

        if self._content_widget:
            cw_min_w = getattr(self._content_widget, "min_width", None)
            if cw_min_w is None:
                cw_min_w = self._content_widget.minimumWidth()
            if cw_min_w > 0:
                min_w = max(min_w, cw_min_w)

            cw_min_h = getattr(self._content_widget, "min_height", None)
            if cw_min_h is None:
                cw_min_h = self._content_widget.minimumHeight()
            if cw_min_h > 0:
                header_h = self.titlebar.height() if hasattr(self, "titlebar") and self.titlebar else 38
                min_h = max(min_h, cw_min_h + header_h)

        if min_w <= 0:
            min_w = 320
        if min_h <= 0:
            min_h = 240

        if self._resize_edge & 1:  # Left
            new_w = max(min_w, geo.width() - dx)
            geo.setLeft(geo.right() - new_w)
        elif self._resize_edge & 2:  # Right
            geo.setWidth(max(min_w, geo.width() + dx))

        if self._resize_edge & 4:  # Top
            new_h = max(min_h, geo.height() - dy)
            geo.setTop(geo.bottom() - new_h)
        elif self._resize_edge & 8:  # Bottom
            geo.setHeight(max(min_h, geo.height() + dy))

        self.setGeometry(geo)

    def moveEvent(self, event):
        super().moveEvent(event)
        if self.window_state == WindowState.NORMAL:
            self._normal_geometry = self.geometry()
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.window_state == WindowState.NORMAL and not getattr(self, "_is_animating_geometry", False):
            self._normal_geometry = self.geometry()
        self.update()

    # --------------------------------------------------------------------------- #
    # Frosted Glass Acrylic Painting (Theme Reactive)
    # --------------------------------------------------------------------------- #
    def paintEvent(self, event):
        painter = QPainter(self)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        is_max = (self.window_state == WindowState.MAXIMIZED) and not getattr(self, "_is_animating_geometry", False)

        if is_max:
            radius = 8 if self.y() > 0 else 0
        else:
            radius = 14

        is_shadow_on = getattr(self, "_shadows_enabled", True)

        if is_light:
            tint = QColor(248, 250, 252, 170)
            if is_max:
                border_col = QColor(0, 0, 0, 15) if self.y() > 0 else QColor(0, 0, 0, 0)
                border_w = 1.0
            else:
                accent_hex = getattr(self.theme, "accent", "#3b82f6") if self.theme else "#3b82f6"
                if self._is_active:
                    border_col = QColor(accent_hex)
                    border_w = 2.0
                else:
                    border_col = QColor(0, 0, 0, 50) if not is_shadow_on else QColor(0, 0, 0, 25)
                    border_w = 1.0
        else:
            tint = QColor(15, 20, 30, 160)
            if is_max:
                border_col = QColor(255, 255, 255, 20) if self.y() > 0 else QColor(0, 0, 0, 0)
                border_w = 1.0
            else:
                if self._is_active:
                    border_col = QColor(56, 189, 248, 220)
                    border_w = 2.0
                else:
                    border_col = QColor(255, 255, 255, 60) if not is_shadow_on else QColor(255, 255, 255, 30)
                    border_w = 1.0

        desktop_pos = self.mapToGlobal(QPoint(0, 0))
        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=desktop_pos,
            tint_color=tint,
            border_color=border_col,
            corner_radius=radius,
            blur_enabled=blur_on,
            border_width=border_w
        )


__all__ = ["VitreWindowContainer", "VitreTitleBar", "WindowState", "WindowAnimationOverlay"]
