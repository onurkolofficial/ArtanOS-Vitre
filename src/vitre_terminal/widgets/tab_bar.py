# -*- coding: utf-8 -*-
"""
Vitre Terminal - Widgets Subsystem: Modern Tab Bar
Provides sleek tabs with close buttons, '+' new tab trigger, context menus, inline renaming,
and seamless window dragging through empty tab bar space.
"""

from typing import Optional, List
from PySide6.QtWidgets import (
    QWidget, QPushButton, QMenu,
    QFrame, QSizePolicy, QApplication, QScrollArea
)
from src.vitre_ui import VitreLayout, VitreLabel, VitreText, VitreButton, Colors
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QObject, QEvent, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QBrush, QPen, QFont, QIcon, QMouseEvent, QPainterPath

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_ui import VitreInputDialog
from src.vitre_shell.core.i18n import _


class TabItemWidget(QFrame):
    """A single acrylic tab pill containing an icon, title, and close button matching Vitre Files styling."""
    clicked = Signal()
    close_requested = Signal()
    context_menu_requested = Signal(QPoint)
    rename_requested = Signal()

    def __init__(self, tab_id: str, title: str = "Terminal", parent=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self._title = title
        self.is_active = False
        self._is_hovered = False
        self._drag_start_pos: Optional[QPoint] = None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.setMinimumWidth(170)
        self.setMaximumWidth(280)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._init_ui()
        self.update_style()

    def _init_ui(self):
        layout = VitreLayout.horizontal(parent=self, spacing=6, margins=(10, 0, 8, 0))

        # Tab Icon (Vector Terminal icon with fallback to emoji)
        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("terminal", "#38bdf8", 14))
        self.icon_lbl.setFixedSize(15, 15)
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        # Tab Title
        self.title_lbl = VitreText(self._title, size=12, weight="medium", parent=self)
        self.title_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.title_lbl.setStyleSheet("""
            font-size: 12px;
            font-weight: 500;
            background: transparent;
        """)
        layout.addWidget(self.title_lbl, 1)

        # Close Button (✕)
        self.close_btn = VitreButton(parent=self, variant="ghost")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 10))
        self.close_btn.setIconSize(QSize(10, 10))
        self.close_btn.setToolTip(_("Close Tab (Ctrl+Shift+W)"))
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 9px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.45);
            }
        """)
        self.close_btn.clicked.connect(self.close_requested.emit)
        layout.addWidget(self.close_btn)

    def set_title(self, title: str):
        self._title = title
        display_text = title if len(title) <= 28 else title[:26] + "..."
        self.title_lbl.setText(display_text)
        self.setToolTip(title)

    def retranslate_ui(self):
        """Refreshes tab item localized tooltips."""
        self.close_btn.setToolTip(_("Close Tab (Ctrl+Shift+W)"))

    def set_active(self, active: bool):
        self.is_active = active
        self.update_style()

    def enterEvent(self, event):
        self._is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.close_requested.emit()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.context_menu_requested.emit(gp)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = 8.0

        accent = "#38bdf8"
        accent_q = Colors.to_qcolor(accent)
        is_hovered = getattr(self, "_is_hovered", False)

        if self.is_active:
            bg = QColor(255, 255, 255, 38)
            border = Colors.to_qcolor(accent, 0.55)
        elif is_hovered:
            bg = QColor(255, 255, 255, 24)
            border = QColor(255, 255, 255, 38)
        else:
            bg = QColor(255, 255, 255, 12)
            border = QColor(255, 255, 255, 22)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)

        if self.is_active:
            accent_pen = QPen(accent_q, 2.5)
            accent_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(accent_pen)
            line_y = h - 2.0
            painter.drawLine(QPointF(10.0, line_y), QPointF(w - 10.0, line_y))

    def update_style(self):
        if self.is_active:
            self.setStyleSheet("""
                TabItemWidget {
                    background: transparent;
                    border: none;
                }
            """)
            self.title_lbl.setStyleSheet("color: #ffffff; font-weight: 600; font-size: 12px; background: transparent;")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("terminal", "#38bdf8", 14))
            self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#cbd5e1", 10))
        else:
            self.setStyleSheet("""
                TabItemWidget {
                    background: transparent;
                    border: none;
                }
            """)
            self.title_lbl.setStyleSheet("color: #94a3b8; font-weight: 500; font-size: 12px; background: transparent;")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("terminal", "#94a3b8", 14))
            self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#64748b", 10))
        self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.rename_requested.emit()


class _ScrollAreaViewportFilter(QObject):
    def __init__(self, tab_bar, parent=None):
        super().__init__(parent)
        self.tab_bar = tab_bar

    def eventFilter(self, watched, event):
        et = event.type()
        if et == QEvent.Type.MouseButtonPress:
            self.tab_bar.mousePressEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.MouseMove:
            self.tab_bar.mouseMoveEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.MouseButtonRelease:
            self.tab_bar.mouseReleaseEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.MouseButtonDblClick:
            self.tab_bar.mouseDoubleClickEvent(event)
            return event.isAccepted()
        return False


class _TabsScrollContainer(QWidget):
    """Internal container inside QScrollArea that delegates empty-space mouse events to VitreTabBar."""
    def __init__(self, tab_bar: 'VitreTabBar', parent=None):
        super().__init__(parent)
        self.tab_bar = tab_bar
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")
        self.setProperty("no_drag_scroll", True)
        setattr(self, "no_drag_scroll", True)

    def mousePressEvent(self, event: QMouseEvent):
        self.tab_bar.mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        self.tab_bar.mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self.tab_bar.mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        self.tab_bar.mouseDoubleClickEvent(event)

    def wheelEvent(self, event):
        self.tab_bar.wheelEvent(event)


class VitreTabBar(QWidget):
    """
    Artan Linux Tab Bar managing multiple tab item pills, '+' new tab button,
    scrollable overflow on many tabs, and background window dragging & double-click resizing.
    """
    tab_selected = Signal(str)
    new_tab_requested = Signal()
    close_tab_requested = Signal(str)
    duplicate_tab_requested = Signal(str)
    close_other_tabs_requested = Signal(str)
    close_right_tabs_requested = Signal(str)
    search_requested = Signal()
    quick_commands_requested = Signal()
    settings_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(48)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")
        self.tabs: List[TabItemWidget] = []
        self.active_tab_id: Optional[str] = None
        self._drag_start_pos: Optional[QPoint] = None
        self._window_handler = None

        self._init_ui()

    def count(self) -> int:
        """Returns the number of active tabs in the tab bar."""
        return len(self.tabs)

    def set_window_handler(self, handler):
        """Sets the parent window manager / titlebar to delegate drag and double-click resize events."""
        self._window_handler = handler

    def _style_btn(self, btn: QPushButton):
        btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.16);
                border-color: rgba(255, 255, 255, 0.25);
            }
            QPushButton:pressed {
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }
        """)

    def _init_ui(self):
        self.main_layout = VitreLayout.horizontal(parent=self, spacing=4, margins=(4, 0, 4, 0))

        # 1. Scroll Area for horizontal scrolling when many tabs are open
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")
        self.scroll_area.setFixedHeight(38)
        self.scroll_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.scroll_area.wheelEvent = self.wheelEvent
        self.scroll_area.setProperty("no_drag_scroll", True)
        setattr(self.scroll_area, "no_drag_scroll", True)
        self._vp_filter = _ScrollAreaViewportFilter(self, self.scroll_area.viewport())
        self.scroll_area.viewport().installEventFilter(self._vp_filter)

        # Container inside Scroll Area
        self.tabs_container = _TabsScrollContainer(self, self.scroll_area)
        self.tabs_layout = VitreLayout.horizontal(parent=self.tabs_container, spacing=4, margins=0)

        # '+' New Tab Button
        self.new_tab_btn = VitreButton(parent=self.tabs_container, variant="ghost")
        self.new_tab_btn.setFixedSize(28, 28)
        self.new_tab_btn.setIcon(SvgIconHelper.icon("plus", "#ffffff", 12))
        self.new_tab_btn.setIconSize(QSize(12, 12))
        self.new_tab_btn.setToolTip(_("Open New Tab (Ctrl+Shift+T)"))
        self.new_tab_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
            }
            QPushButton:pressed {
                background: rgba(255, 255, 255, 0.22);
            }
        """)
        self.new_tab_btn.clicked.connect(self.new_tab_requested.emit)
        self.tabs_layout.addWidget(self.new_tab_btn, 0, Qt.AlignVCenter)

        self.tabs_layout.addStretch(1)
        self.scroll_area.setWidget(self.tabs_container)

        self.main_layout.addWidget(self.scroll_area, 1, Qt.AlignVCenter)

        # Kept for compatibility
        self.split_h_btn = None
        self.split_v_btn = None

        # Search Button (Helper)
        self.search_btn = VitreButton(parent=self, variant="ghost")
        self.search_btn.setFixedSize(28, 28)
        self.search_btn.setIcon(SvgIconHelper.icon("search", "#ffffff", 13))
        self.search_btn.setIconSize(QSize(13, 13))
        self.search_btn.setToolTip(_("Search in Terminal (Ctrl+Shift+F)"))
        self._style_btn(self.search_btn)
        self.search_btn.clicked.connect(self.search_requested.emit)
        self.main_layout.addWidget(self.search_btn, 0, Qt.AlignVCenter)

        # Quick Commands Button (Helper)
        self.quick_cmd_btn = VitreButton(parent=self, variant="ghost")
        self.quick_cmd_btn.setFixedSize(28, 28)
        self.quick_cmd_btn.setIcon(SvgIconHelper.icon("zap", "#ffffff", 13))
        self.quick_cmd_btn.setIconSize(QSize(13, 13))
        self.quick_cmd_btn.setToolTip(_("Quick Commands Menu"))
        self._style_btn(self.quick_cmd_btn)
        self.quick_cmd_btn.clicked.connect(self.quick_commands_requested.emit)
        self.main_layout.addWidget(self.quick_cmd_btn, 0, Qt.AlignVCenter)

        # Settings Button (Helper ⚙️)
        self.settings_btn = VitreButton(parent=self, variant="ghost")
        self.settings_btn.setFixedSize(28, 28)
        self.settings_btn.setIcon(SvgIconHelper.icon("settings", "#ffffff", 14))
        self.settings_btn.setIconSize(QSize(14, 14))
        self.settings_btn.setToolTip(_("Terminal Settings (Ctrl+,)"))
        self._style_btn(self.settings_btn)
        self.settings_btn.clicked.connect(self.settings_requested.emit)
        self.main_layout.addWidget(self.settings_btn, 0, Qt.AlignVCenter)

    def retranslate_ui(self):
        """Updates tooltips across tab bar buttons and all tab pills on language change."""
        self.new_tab_btn.setToolTip(_("Open New Tab (Ctrl+Shift+T)"))
        self.search_btn.setToolTip(_("Search in Terminal (Ctrl+Shift+F)"))
        self.quick_cmd_btn.setToolTip(_("Quick Commands Menu"))
        self.settings_btn.setToolTip(_("Terminal Settings (Ctrl+,)"))
        for item in self.tabs:
            if hasattr(item, "retranslate_ui"):
                item.retranslate_ui()

    def add_tab(self, tab_id: str, title: str = "Terminal") -> TabItemWidget:
        """Adds a new tab pill to the tab bar."""
        tab_item = TabItemWidget(tab_id=tab_id, title=title, parent=self.tabs_container)
        tab_item.clicked.connect(lambda: self.select_tab(tab_id))
        tab_item.close_requested.connect(lambda: self.close_tab_requested.emit(tab_id))
        tab_item.context_menu_requested.connect(lambda pos: self._show_tab_menu(tab_id, pos))
        tab_item.rename_requested.connect(lambda: self._prompt_rename(tab_id))

        self.tabs.append(tab_item)

        # Insert tab before new_tab_btn
        idx = self.tabs_layout.indexOf(self.new_tab_btn)
        if idx >= 0:
            self.tabs_layout.insertWidget(idx, tab_item)
        else:
            self.tabs_layout.addWidget(tab_item)

        # Scroll to newly added tab
        self.scroll_area.ensureWidgetVisible(tab_item)
        return tab_item

    def remove_tab(self, tab_id: str):
        """Removes tab pill from the tab bar."""
        for item in list(self.tabs):
            if item.tab_id == tab_id:
                self.tabs_layout.removeWidget(item)
                self.tabs.remove(item)
                item.deleteLater()
                break

    def select_tab(self, tab_id: str, emit_signal: bool = True):
        """Activates a specific tab pill and scrolls it into view."""
        prev = self.active_tab_id
        self.active_tab_id = tab_id
        for item in self.tabs:
            is_active = (item.tab_id == tab_id)
            item.set_active(is_active)
            if is_active:
                self.scroll_area.ensureWidgetVisible(item)
        if emit_signal and prev != tab_id:
            self.tab_selected.emit(tab_id)

    def update_tab_title(self, tab_id: str, title: str):
        """Updates display title on a specific tab."""
        for item in self.tabs:
            if item.tab_id == tab_id:
                item.set_title(title)
                break

    def get_tab_count(self) -> int:
        return len(self.tabs)

    def _show_tab_menu(self, tab_id: str, global_pos: QPoint):
        """Context menu for tabs."""
        menu = VitreMenu(parent=self)

        act_new = menu.addAction(_("New Tab (Ctrl+Shift+T)"), self.new_tab_requested.emit)
        act_new.setIcon(SvgIconHelper.icon("plus", "#38bdf8", 14))

        act_dup = menu.addAction(_("Duplicate Tab"), lambda: self.duplicate_tab_requested.emit(tab_id))
        act_dup.setIcon(SvgIconHelper.icon("copy", "#38bdf8", 14))

        act_ren = menu.addAction(_("Rename..."), lambda: self._prompt_rename(tab_id))
        act_ren.setIcon(SvgIconHelper.icon("sliders", "#38bdf8", 14))

        menu.addSeparator()

        act_close = menu.addAction(_("Close Tab (Ctrl+Shift+W)"), lambda: self.close_tab_requested.emit(tab_id))
        act_close.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 14))

        if len(self.tabs) > 1:
            act_other = menu.addAction(_("Close Other Tabs"), lambda: self.close_other_tabs_requested.emit(tab_id))
            act_other.setIcon(SvgIconHelper.icon("trash", "#ef4444", 14))

            act_right = menu.addAction(_("Close Tabs to the Right"), lambda: self.close_right_tabs_requested.emit(tab_id))
            act_right.setIcon(SvgIconHelper.icon("trash", "#ef4444", 14))

        menu.exec(global_pos)

    def _prompt_rename(self, tab_id: str):
        """Shows input dialog to rename a tab."""
        current_title = "Terminal"
        for item in self.tabs:
            if item.tab_id == tab_id:
                current_title = item._title
                break

        new_title, ok = VitreInputDialog.getText(
            parent=self.window() or self,
            title=_("Rename Tab"),
            label=_("New tab name:"),
            text=current_title
        )
        if ok and new_title.strip():
            self.update_tab_title(tab_id, new_title.strip())

    # --------------------------------------------------------------------------- #
    # Mouse, Scroll & Window Drag Events on Empty Tab Bar Space
    # --------------------------------------------------------------------------- #
    def wheelEvent(self, event):
        """Scrolls tabs horizontally when mouse wheel is turned."""
        delta = event.angleDelta().y() or event.angleDelta().x()
        sb = self.scroll_area.horizontalScrollBar()
        sb.setValue(sb.value() - delta)
        event.accept()

    def _get_window_handler(self):
        if self._window_handler:
            return self._window_handler
        curr = self
        while curr:
            if hasattr(curr, "header_bar") and curr.header_bar:
                return curr.header_bar
            if hasattr(curr, "titlebar") and curr.titlebar:
                return curr.titlebar
            curr = curr.parentWidget()
        top_win = self.window()
        return getattr(top_win, "header_bar", None) or getattr(top_win, "titlebar", None)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            wh = self._get_window_handler()
            if wh:
                if hasattr(wh, "handle_titlebar_mouse_press"):
                    wh.handle_titlebar_mouse_press(event)
                    event.accept()
                    return
                elif hasattr(wh, "mousePressEvent"):
                    wh.mousePressEvent(event)
                    event.accept()
                    return
            top_win = self.window()
            if hasattr(top_win, "start_window_drag"):
                top_win.start_window_drag(event)
                event.accept()
                return
            try:
                from src.vitre_shell.core.window_move import begin_move
                if begin_move():
                    event.accept()
                    return
            except Exception:
                pass
        elif event.button() == Qt.MouseButton.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            wh = self._get_window_handler()
            if wh and hasattr(wh, "handle_titlebar_context_menu"):
                wh.handle_titlebar_context_menu(gp)
                event.accept()
                return
            top_win = self.window()
            if hasattr(top_win, "show_window_context_menu"):
                top_win.show_window_context_menu(gp)
                event.accept()
                return

    def mouseMoveEvent(self, event: QMouseEvent):
        wh = self._get_window_handler()
        if wh:
            if hasattr(wh, "handle_titlebar_mouse_move"):
                wh.handle_titlebar_mouse_move(event)
                event.accept()
                return
            elif hasattr(wh, "mouseMoveEvent"):
                wh.mouseMoveEvent(event)
                event.accept()
                return
        top_win = self.window()
        if hasattr(top_win, "titlebar") and hasattr(top_win.titlebar, "mouseMoveEvent"):
            top_win.titlebar.mouseMoveEvent(event)
            event.accept()
            return

    def mouseReleaseEvent(self, event: QMouseEvent):
        wh = self._get_window_handler()
        if wh:
            if hasattr(wh, "handle_titlebar_mouse_release"):
                wh.handle_titlebar_mouse_release(event)
                event.accept()
                return
            elif hasattr(wh, "mouseReleaseEvent"):
                wh.mouseReleaseEvent(event)
                event.accept()
                return
        top_win = self.window()
        if hasattr(top_win, "titlebar") and hasattr(top_win.titlebar, "mouseReleaseEvent"):
            top_win.titlebar.mouseReleaseEvent(event)
            event.accept()
            return

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        """Double clicking empty space maximizes/restores the window."""
        if event.button() == Qt.MouseButton.LeftButton:
            wh = self._get_window_handler()
            if wh:
                if hasattr(wh, "handle_titlebar_double_click"):
                    wh.handle_titlebar_double_click(event)
                    event.accept()
                    return
                elif hasattr(wh, "mouseDoubleClickEvent"):
                    wh.mouseDoubleClickEvent(event)
                    event.accept()
                    return
            top_win = self.window()
            if hasattr(top_win, "_toggle_maximize"):
                top_win._toggle_maximize()
                event.accept()
                return
            elif hasattr(top_win, "toggle_maximize"):
                top_win.toggle_maximize()
                event.accept()
                return
            elif hasattr(top_win, "isMaximized"):
                if top_win.isMaximized():
                    top_win.showNormal()
                else:
                    top_win.showMaximized()
                event.accept()
                return


__all__ = ["TabItemWidget", "VitreTabBar"]
