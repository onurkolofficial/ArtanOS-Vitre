# -*- coding: utf-8 -*-
"""
Vitre Notepad - Acrylic Tab Bar & Tab Item Components
Designed for seamless window titlebar integration (matching Vitre Files).
Features flat-bottom acrylic tabs, drag-to-move window integration,
tab overflow scrolling, and new tab '+' button.
"""

from typing import Optional, List
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QEvent, QObject
from PySide6.QtWidgets import (
    QWidget, QFrame, QHBoxLayout, QLabel, QPushButton,
    QToolButton, QScrollArea, QSizePolicy
)
from PySide6.QtGui import QIcon, QMouseEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class NotepadTabItem(QFrame):
    """
    A single acrylic tab representing an open document, matching FilesTabItem styling.
    Features upper rounded corners with flat bottom to connect seamlessly to content.
    """
    clicked = Signal()
    close_requested = Signal()

    def __init__(self, tab_id: str, title: str = "Untitled.txt", is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self._title = title
        self._is_modified = False
        self._is_active = False
        self._is_markdown = False
        self.is_dark = is_dark

        self.setObjectName("notepadTabItem")
        self.setFixedHeight(34)
        self.setMinimumWidth(110)
        self.setMaximumWidth(220)
        self.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("no_drag_scroll", True)
        setattr(self, "no_drag_scroll", True)

        self._drag_start_pos = None

        self._init_ui()
        self.apply_theme(is_dark)

    def _init_ui(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 8, 0)
        lay.setSpacing(6)

        # Tab Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(15, 15)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._update_icon()
        lay.addWidget(self.icon_lbl)

        # Tab Title
        self.title_lbl = QLabel(self._title, self)
        self.title_lbl.setObjectName("tabTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 500; background: transparent;")
        lay.addWidget(self.title_lbl, 1)

        # Close Button (✕)
        self.close_btn = QPushButton(self)
        self.close_btn.setObjectName("tabCloseBtn")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 9))
        self.close_btn.setIconSize(QSize(9, 9))
        self.close_btn.setToolTip(_("Close Tab (Ctrl+W)"))
        self.close_btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.close_btn.clicked.connect(self.close_requested.emit)
        lay.addWidget(self.close_btn)

    def _update_icon(self):
        icon_name = "markdown" if self._is_markdown else "file_text"
        icon_color = "#38bdf8" if self._is_active else "#94a3b8"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, icon_color, 14))

    def set_title(self, title: str, is_markdown: bool = False):
        self._title = title
        self._is_markdown = is_markdown
        self._update_display_text()
        self._update_icon()

    def set_modified(self, modified: bool):
        if self._is_modified != modified:
            self._is_modified = modified
            self._update_display_text()

    def _update_display_text(self):
        prefix = "● " if self._is_modified else ""
        display_title = self._title if len(self._title) <= 22 else self._title[:20] + "..."
        self.title_lbl.setText(f"{prefix}{display_title}")
        self.setToolTip(f"{prefix}{self._title}")

    def set_active(self, active: bool):
        self._is_active = active
        self._update_icon()
        self.apply_theme(self.is_dark)

    def _get_window_handler(self):
        curr = self.parentWidget()
        while curr:
            if hasattr(curr, "_window_handler") and curr._window_handler:
                return curr._window_handler
            if hasattr(curr, "titlebar") and curr.titlebar:
                return curr.titlebar
            curr = curr.parentWidget()
        return None

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._drag_start_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.clicked.emit()
            wh = self._get_window_handler()
            if wh and hasattr(wh, "handle_titlebar_mouse_press"):
                wh.handle_titlebar_mouse_press(e)
            elif hasattr(self.window(), "start_window_drag"):
                self.window().start_window_drag(e)
            e.accept()
            return
        elif e.button() == Qt.MiddleButton:
            self.close_requested.emit()
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        if e.buttons() & Qt.LeftButton:
            wh = self._get_window_handler()
            if wh and hasattr(wh, "handle_titlebar_mouse_move"):
                wh.handle_titlebar_mouse_move(e)
                e.accept()
                return
            elif hasattr(self.window(), "start_window_drag"):
                self.window().start_window_drag(e)
                e.accept()
                return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_mouse_release"):
            wh.handle_titlebar_mouse_release(e)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        if is_dark:
            if self._is_active:
                bg = "rgba(255, 255, 255, 0.09)"
                border = "rgba(56, 189, 248, 0.35)"
                text_col = "#ffffff"
                font_weight = "600"
            else:
                bg = "rgba(255, 255, 255, 0.03)"
                border = "rgba(255, 255, 255, 0.06)"
                text_col = "#94a3b8"
                font_weight = "500"
            hover_bg = "rgba(255, 255, 255, 0.07)"
            close_hover = "rgba(239, 68, 68, 0.35)"
            icon_col = "#38bdf8" if self._is_active else "#cbd5e1"
        else:
            if self._is_active:
                bg = "rgba(255, 255, 255, 0.85)"
                border = "rgba(2, 132, 199, 0.35)"
                text_col = "#0f172a"
                font_weight = "600"
            else:
                bg = "rgba(255, 255, 255, 0.45)"
                border = "rgba(0, 0, 0, 0.08)"
                text_col = "#475569"
                font_weight = "500"
            hover_bg = "rgba(255, 255, 255, 0.65)"
            close_hover = "rgba(239, 68, 68, 0.25)"
            icon_col = "#0284c7" if self._is_active else "#64748b"

        self.close_btn.setIcon(SvgIconHelper.icon("window_close", icon_col, 9))
        self.setStyleSheet(f"""
            QFrame#notepadTabItem {{
                background: {bg};
                border: 1px solid {border};
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
                border-bottom: none;
            }}
            QFrame#notepadTabItem:hover {{
                background: {hover_bg if not self._is_active else bg};
            }}
            QLabel#tabTitle {{
                color: {text_col};
                font-weight: {font_weight};
                background: transparent;
            }}
            QPushButton#tabCloseBtn {{
                background: transparent;
                border: none;
                border-radius: 9px;
                padding: 0px;
            }}
            QPushButton#tabCloseBtn:hover {{
                background: {close_hover};
            }}
        """)


class _NotepadScrollAreaViewportFilter(QObject):
    def __init__(self, tab_bar: 'NotepadTabBar', parent=None):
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


class _NotepadTabsScrollContainer(QWidget):
    """Internal container inside QScrollArea that delegates empty-space mouse events to NotepadTabBar."""
    def __init__(self, tab_bar: 'NotepadTabBar', parent=None):
        super().__init__(parent)
        self.tab_bar = tab_bar
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")
        self.setProperty("no_drag_scroll", True)
        setattr(self, "no_drag_scroll", True)

    def mousePressEvent(self, e: QMouseEvent):
        self.tab_bar.mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        self.tab_bar.mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        self.tab_bar.mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        self.tab_bar.mouseDoubleClickEvent(e)


class NotepadTabBar(QFrame):
    """
    Multi-tab bar container for Vitre Notepad with '+' button, scrollable tabs overflow,
    and window dragging / double-click maximize integration.
    """
    tab_selected = Signal(int)       # index
    tab_close_requested = Signal(int)# index
    new_tab_requested = Signal()

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("notepadTabBar")
        self.setFixedHeight(38)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")
        self.setProperty("no_drag_scroll", True)
        setattr(self, "no_drag_scroll", True)

        self._tabs: List[NotepadTabItem] = []
        self._current_index = -1
        self._window_handler = None

        self._init_ui()
        self.apply_theme(is_dark)

    def set_window_handler(self, handler):
        """Sets parent window manager or titlebar to delegate drag and double-click resize events."""
        self._window_handler = handler

    def _get_window_handler(self):
        if self._window_handler:
            return self._window_handler
        curr = self.parentWidget()
        while curr:
            if hasattr(curr, "_window_handler") and curr._window_handler:
                return curr._window_handler
            if hasattr(curr, "titlebar") and curr.titlebar:
                return curr.titlebar
            curr = curr.parentWidget()
        return None

    def _init_ui(self):
        main_lay = QHBoxLayout(self)
        main_lay.setContentsMargins(4, 2, 4, 0)
        main_lay.setSpacing(4)

        # Scroll area for tabs
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFixedHeight(36)
        self.scroll_area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")
        self.scroll_area.setProperty("no_drag_scroll", True)
        setattr(self.scroll_area, "no_drag_scroll", True)

        self._vp_filter = _NotepadScrollAreaViewportFilter(self, self.scroll_area.viewport())
        self.scroll_area.viewport().installEventFilter(self._vp_filter)

        # Container for tab items
        self.tabs_container = _NotepadTabsScrollContainer(self, self.scroll_area)
        self.tabs_layout = QHBoxLayout(self.tabs_container)
        self.tabs_layout.setContentsMargins(0, 0, 0, 0)
        self.tabs_layout.setSpacing(4)

        # '+' New Tab button inside tabs layout
        self.btn_new_tab = QPushButton(self.tabs_container)
        self.btn_new_tab.setObjectName("newTabBtn")
        self.btn_new_tab.setFixedSize(28, 28)
        self.btn_new_tab.setIconSize(QSize(12, 12))
        self.btn_new_tab.setToolTip(_("New Tab (Ctrl+T)"))
        self.btn_new_tab.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_new_tab.clicked.connect(self.new_tab_requested.emit)
        self.tabs_layout.addWidget(self.btn_new_tab, 0, Qt.AlignVCenter)

        self.tabs_layout.addStretch(1)
        self.scroll_area.setWidget(self.tabs_container)
        main_lay.addWidget(self.scroll_area, 1)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        icon_col = "#cbd5e1" if is_dark else "#475569"
        btn_bg = "rgba(255, 255, 255, 0.05)" if is_dark else "rgba(0, 0, 0, 0.05)"
        btn_border = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"
        btn_hover = "rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.10)"
        btn_hover_border = "rgba(56, 189, 248, 0.40)" if is_dark else "rgba(2, 132, 199, 0.35)"

        self.btn_new_tab.setIcon(SvgIconHelper.icon("plus", icon_col, 12))
        self.btn_new_tab.setStyleSheet(f"""
            QPushButton#newTabBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#newTabBtn:hover {{
                background: {btn_hover};
                border-color: {btn_hover_border};
            }}
            QPushButton#newTabBtn:pressed {{
                background: rgba(56, 189, 248, 0.30);
                border-color: #38bdf8;
            }}
        """)

        for tab in self._tabs:
            tab.apply_theme(is_dark)

    def add_tab(self, tab_id: str, title: str = "Untitled.txt", is_markdown: bool = False) -> int:
        item = NotepadTabItem(tab_id, title=title, is_dark=self.is_dark, parent=self.tabs_container)
        idx = len(self._tabs)
        item.clicked.connect(lambda it=item: self._on_item_clicked(it))
        item.close_requested.connect(lambda it=item: self._on_item_close(it))

        # Insert before '+' button (which is before the stretch)
        plus_idx = self.tabs_layout.indexOf(self.btn_new_tab)
        if plus_idx >= 0:
            self.tabs_layout.insertWidget(plus_idx, item)
        else:
            self.tabs_layout.insertWidget(self.tabs_layout.count() - 1, item)

        self._tabs.append(item)
        item.set_title(title, is_markdown=is_markdown)
        return idx

    def _on_item_clicked(self, item: NotepadTabItem):
        try:
            idx = self._tabs.index(item)
            self.set_current_index(idx)
            self.tab_selected.emit(idx)
        except ValueError:
            pass

    def _on_item_close(self, item: NotepadTabItem):
        try:
            idx = self._tabs.index(item)
            self.tab_close_requested.emit(idx)
        except ValueError:
            pass

    def remove_tab(self, index: int):
        if 0 <= index < len(self._tabs):
            item = self._tabs.pop(index)
            self.tabs_layout.removeWidget(item)
            item.deleteLater()

    def set_current_index(self, index: int):
        if 0 <= index < len(self._tabs):
            self._current_index = index
            for i, tab in enumerate(self._tabs):
                tab.set_active(i == index)
            self.scroll_area.ensureWidgetVisible(self._tabs[index])

    def current_index(self) -> int:
        return self._current_index

    def count(self) -> int:
        return len(self._tabs)

    def set_tab_title(self, index: int, title: str, is_markdown: bool = False):
        if 0 <= index < len(self._tabs):
            self._tabs[index].set_title(title, is_markdown=is_markdown)

    def set_tab_modified(self, index: int, modified: bool):
        if 0 <= index < len(self._tabs):
            self._tabs[index].set_modified(modified)

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            wh = self._get_window_handler()
            if wh and hasattr(wh, "handle_titlebar_mouse_press"):
                wh.handle_titlebar_mouse_press(e)
                e.accept()
                return
            top_win = self.window()
            if hasattr(top_win, "start_window_drag"):
                top_win.start_window_drag(e)
                e.accept()
                return
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            wh = self._get_window_handler()
            if wh and hasattr(wh, "handle_titlebar_context_menu"):
                wh.handle_titlebar_context_menu(gp)
                e.accept()
                return
            top_win = self.window()
            if hasattr(top_win, "show_window_context_menu"):
                top_win.show_window_context_menu(gp)
                e.accept()
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_mouse_move"):
            wh.handle_titlebar_mouse_move(e)
            e.accept()
            return
        top_win = self.window()
        if hasattr(top_win, "titlebar") and hasattr(top_win.titlebar, "mouseMoveEvent"):
            top_win.titlebar.mouseMoveEvent(e)
            e.accept()
            return
        elif hasattr(top_win, "start_window_drag"):
            top_win.start_window_drag(e)
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_mouse_release"):
            wh.handle_titlebar_mouse_release(e)
            e.accept()
            return
        top_win = self.window()
        if hasattr(top_win, "titlebar") and hasattr(top_win.titlebar, "mouseReleaseEvent"):
            top_win.titlebar.mouseReleaseEvent(e)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            wh = self._get_window_handler()
            if wh and hasattr(wh, "handle_titlebar_double_click"):
                wh.handle_titlebar_double_click(e)
                e.accept()
                return
            top_win = self.window()
            if hasattr(top_win, "_toggle_maximize"):
                top_win._toggle_maximize()
                e.accept()
                return
        super().mouseDoubleClickEvent(e)
