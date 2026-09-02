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
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QGraphicsDropShadowEffect, QApplication, QSizePolicy, QScrollArea,
    QLineEdit, QTextEdit, QPlainTextEdit
)
from PySide6.QtCore import Qt, QPoint, QSize, QRect, Signal, QEvent
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QCursor, QMouseEvent,
    QPainterPath, QLinearGradient, QPixmap
)

from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.scroll import enable_drag_scroll, enable_window_drag_scroll
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_shell.services.cursor_service import cursor_service

RESIZE_MARGIN = 8


class WindowState(Enum):
    NORMAL = "normal"
    MAXIMIZED = "maximized"
    MINIMIZED = "minimized"


class VitreTitleBar(QFrame):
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

        self.setObjectName("linosTitleBar")
        self.setFixedHeight(40)
        self.setMouseTracking(True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        # App Icon
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        # App Title
        self.title_lbl = QLabel(container.title)
        self.title_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl)

        # Optional Badge Pill
        self.badge_lbl = QLabel()
        self.badge_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.badge_lbl.hide()
        layout.addWidget(self.badge_lbl)

        # Center Stretch / Header custom actions container
        self.header_actions_layout = QHBoxLayout()
        self.header_actions_layout.setContentsMargins(0, 0, 0, 0)
        self.header_actions_layout.setSpacing(4)
        layout.addLayout(self.header_actions_layout, 1)

        # Window Controls (—, □, ✕)
        self.btn_min = QPushButton()
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip("Simge Durumuna Küçült")
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(self.container.minimize)
        layout.addWidget(self.btn_min)

        self.btn_max = QPushButton()
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setToolTip("Ekranı Kapla")
        self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_max.clicked.connect(self.container.toggle_maximize)
        layout.addWidget(self.btn_max)

        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip("Kapat (Alt+F4)")
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self.container.close_window)
        layout.addWidget(self.btn_close)

        self.update_theme(self.theme)

    def set_icon(self, icon_name: str, color: Optional[str] = None):
        if not color:
            mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
            color = "#0284c7" if mode == "light" else "#38bdf8"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color, 16))

    def set_title(self, title: str):
        self.title_lbl.setText(title)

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

        icon_col = "#334155" if is_light else "#e2e8f0"
        btn_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
        btn_border = "rgba(0, 0, 0, 0.09)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_hover_bg = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.20)"
        btn_hover_border = "rgba(0, 0, 0, 0.20)" if is_light else "rgba(255, 255, 255, 0.35)"

        btn_style = f"""
            QPushButton {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background: {btn_hover_bg};
                border-color: {btn_hover_border};
            }}
            QPushButton:pressed {{
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }}
        """
        self.btn_min.setStyleSheet(btn_style)
        self.btn_max.setStyleSheet(btn_style)

        is_max = (self.container.window_state == WindowState.MAXIMIZED)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", icon_col, 12))
        max_icon_name = "window_restore" if is_max else "window_maximize"
        self.btn_max.setIcon(SvgIconHelper.icon(max_icon_name, icon_col, 12))
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", icon_col, 12))

        self.btn_close.setStyleSheet(f"""
            QPushButton {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.88);
                border-color: #ef4444;
            }}
            QPushButton:pressed {{
                background: #dc2626;
                border-color: #b91c1c;
            }}
        """)

        self._apply_style(is_maximized=is_max)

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
            QFrame#linosTitleBar {{
                background: {bg_col};
                border-bottom: {border_b};
                border-top-left-radius: {tl_radius};
                border-top-right-radius: {tr_radius};
            }}
        """)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.container.activate()
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            # If clicking in top or corner resize margin of container, let container resize
            if self.container.window_state != WindowState.MAXIMIZED:
                local_in_container = self.container.mapFromGlobal(gp)
                edge = self.container._get_resize_edge(local_in_container)
                if edge != 0:
                    self.container._resizing = True
                    self.container._resize_edge = edge
                    self.container._drag_pos = gp
                    event.accept()
                    return

            self._is_dragging = True
            self._drag_start_pos = gp
            self._container_start_pos = self.container.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()

        if self.container._resizing and (event.buttons() & Qt.MouseButton.LeftButton):
            self.container._perform_resize(curr_pos)
            event.accept()
            return

        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            if self.container.window_state == WindowState.MAXIMIZED:
                max_w = max(1, self.container.width())
                ratio_x = max(0.1, min(0.9, (curr_pos.x() - self.container.x()) / max_w))

                self.container.restore()

                restored_w = self.container.width()
                new_x = int(curr_pos.x() - (restored_w * ratio_x))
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

            clamped_x = max(-self.container.width() + 100, min(new_pos.x(), parent_rect.width() - 100))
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
            event.accept()
            return
        self._is_dragging = False
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.container.toggle_maximize()
            event.accept()


class VitreWindowContainer(QWidget):
    """
    Artan Linux In-Process Embedded Window Container.
    """
    closed = Signal()
    state_changed = Signal(WindowState)
    activated = Signal()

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
        self._content_widget: Optional[QWidget] = None

        # Resizing state
        self._resizing = False
        self._resize_edge = 0
        self._drag_pos: Optional[QPoint] = None

        self.setObjectName(f"linosWindowContainer_{app_id}")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        self.setGeometry(self._normal_geometry)

        # Setup drop shadow for rich desktop depth
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setOffset(0, 8)
        self.setGraphicsEffect(self.shadow)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(1, 1, 1, 1)
        self.root_layout.setSpacing(0)

        # 1. TitleBar
        self.titlebar = VitreTitleBar(self, self, theme=self.theme)
        self.titlebar.set_icon(self.icon_name)
        self.root_layout.addWidget(self.titlebar)

        # 2. Window Scroll Area & Content Container
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("linosWindowScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self.content_area = QWidget(self.scroll_area)
        self.content_area.setObjectName("linosWindowContentArea")
        self.content_layout = QVBoxLayout(self.content_area)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(0)
        self.scroll_area.setWidget(self.content_area)

        self.root_layout.addWidget(self.scroll_area, 1)

        enable_drag_scroll(self.scroll_area)
        self._install_focus_filter_recursive(self.titlebar)
        self._install_focus_filter_recursive(self.scroll_area)

    def _install_focus_filter_recursive(self, widget: Optional[QWidget]):
        if not widget:
            return
        widget.installEventFilter(self)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)

    def childEvent(self, event):
        super().childEvent(event)
        if event.type() == QEvent.Type.ChildAdded and event.child().isWidgetType():
            child = event.child()
            self._install_focus_filter_recursive(child)
            if isinstance(child, QScrollArea):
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
                self.setCursor(Qt.CursorShape.ArrowCursor)
                if isinstance(watched, QWidget):
                    try:
                        watched.unsetCursor()
                    except Exception:
                        pass
                return True

        if et in (QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn):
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
                    if et == QEvent.Type.MouseMove:
                        if not (event.buttons() & Qt.MouseButton.LeftButton):
                            self._update_cursor_for_edge(edge)
                            watched.setCursor(self.cursor())
                            return False
                    elif et == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                        self.activate()
                        self._resizing = True
                        self._resize_edge = edge
                        self._drag_pos = gp
                        return True
                else:
                    if et == QEvent.Type.MouseMove and not self._resizing:
                        if watched.cursor().shape() in (
                            Qt.CursorShape.SizeHorCursor, Qt.CursorShape.SizeVerCursor,
                            Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeBDiagCursor
                        ):
                            try:
                                watched.unsetCursor()
                            except Exception:
                                pass

        return super().eventFilter(watched, event)

    def contextMenuEvent(self, event):
        """Consume context menu events so they do not bubble to the underlying desktop."""
        event.accept()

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
        has_internal_scroll = isinstance(widget, QScrollArea) or len(widget.findChildren(QScrollArea)) > 0
        if has_internal_scroll:
            self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        else:
            self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        # Enable drag-scroll across window container and all nested QScrollAreas in the app
        enable_window_drag_scroll(widget)
        enable_drag_scroll(self.scroll_area)

        if hasattr(widget, "update_theme") and self.theme:
            try:
                self._content_widget.update_theme(self.theme)
            except Exception:
                pass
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

        self.scroll_area.setStyleSheet(f"""
            QScrollArea#linosWindowScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollArea#linosWindowScrollArea > QWidget > QWidget {{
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
            QWidget#linosWindowContentArea {{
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

        if hasattr(self, "titlebar"):
            self.titlebar.update_active_state(active)

        self.update()

    def activate(self):
        """Brings this window to the top and sets active focus."""
        self.raise_()
        self.set_active(True)
        self.activated.emit()

    def toggle_maximize(self):
        if self.window_state == WindowState.MAXIMIZED:
            self.restore()
        else:
            self.maximize()

    def maximize(self):
        self._normal_geometry = self.geometry()
        self.window_state = WindowState.MAXIMIZED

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
            self.setGeometry(safe_rect)
        else:
            self.setGeometry(QRect(0, 0, 1280, 720))

        self.titlebar._apply_style(is_maximized=True)
        self.content_area.setStyleSheet("""
            QWidget#linosWindowContentArea {
                background: transparent;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
            }
        """)
        self.state_changed.emit(self.window_state)
        self.update()

    def restore(self):
        self.window_state = WindowState.NORMAL
        if hasattr(self, "_normal_geometry") and self._normal_geometry.isValid():
            self.setGeometry(self._normal_geometry)
        else:
            self.setGeometry(120, 80, 960, 620)

        self.titlebar._apply_style(is_maximized=False)
        self.content_area.setStyleSheet("""
            QWidget#linosWindowContentArea {
                background: transparent;
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
            }
        """)
        self.state_changed.emit(self.window_state)
        self.update()

    def minimize(self):
        self.window_state = WindowState.MINIMIZED
        self.hide()
        self.state_changed.emit(self.window_state)

    def close_window(self):
        self.closed.emit()
        self.deleteLater()

    # --------------------------------------------------------------------------- #
    # 8-Direction Window Resizing
    # --------------------------------------------------------------------------- #
    def mousePressEvent(self, event: QMouseEvent):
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
        self.setCursor(Qt.CursorShape.ArrowCursor)
        event.accept()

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
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeFDiagCursor))
        elif edge in (2 | 4, 1 | 8):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeBDiagCursor))
        else:
            self.setCursor(cursor_service.cursor(Qt.CursorShape.ArrowCursor))

    def _perform_resize(self, global_pos: QPoint):
        if not self._drag_pos:
            return
        dx = global_pos.x() - self._drag_pos.x()
        dy = global_pos.y() - self._drag_pos.y()
        self._drag_pos = global_pos

        geo = self.geometry()
        min_w, min_h = 420, 280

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
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.window_state == WindowState.NORMAL:
            self._normal_geometry = self.geometry()
        self.update()

    # --------------------------------------------------------------------------- #
    # Frosted Glass Acrylic Painting (Theme Reactive)
    # --------------------------------------------------------------------------- #
    def paintEvent(self, event):
        painter = QPainter(self)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        is_max = (self.window_state == WindowState.MAXIMIZED)

        if is_max:
            radius = 8 if self.y() > 0 else 0
        else:
            radius = 14

        if is_light:
            tint = QColor(248, 250, 252, 170)
            if is_max:
                border_col = QColor(0, 0, 0, 15) if self.y() > 0 else QColor(0, 0, 0, 0)
            else:
                accent_hex = getattr(self.theme, "accent", "#3b82f6") if self.theme else "#3b82f6"
                border_col = QColor(accent_hex) if self._is_active else QColor(0, 0, 0, 25)
        else:
            tint = QColor(15, 20, 30, 160)
            if is_max:
                border_col = QColor(255, 255, 255, 20) if self.y() > 0 else QColor(0, 0, 0, 0)
            else:
                border_col = QColor(56, 189, 248, 110) if self._is_active else QColor(255, 255, 255, 30)

        desktop_pos = self.pos()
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
            blur_enabled=blur_on
        )


__all__ = ["VitreWindowContainer", "VitreTitleBar", "WindowState"]
