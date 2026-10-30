# -*- coding: utf-8 -*-
"""
Vitre Notepad - Acrylic Tab Bar & Tab Item Components
Designed for seamless window titlebar integration (matching Vitre Files).
Features flat-bottom acrylic tabs, drag-to-move window integration,
tab overflow scrolling, and VitreMenu tab context menu.
"""

from typing import Optional, List
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QEvent, QObject
from PySide6.QtWidgets import (
    QWidget, QFrame, QHBoxLayout, QLabel, QPushButton,
    QToolButton, QScrollArea, QSizePolicy
)
from PySide6.QtGui import QIcon, QMouseEvent, QContextMenuEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui import SvgIconHelper, VitreMenu, VitreTheme, VitrePalette, Colors
from src.vitre_shell.services.cursor_service import cursor_service


class NotepadTabItem(QFrame):
    """
    A single acrylic tab representing an open document, matching FilesTabItem styling.
    Features upper rounded corners with flat bottom to connect seamlessly to content.
    """
    clicked = Signal()
    close_requested = Signal()
    close_others_requested = Signal()
    close_right_requested = Signal()
    duplicate_requested = Signal()
    new_tab_requested = Signal()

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
        if self._is_active:
            icon_color = "#38bdf8" if self.is_dark else "#0284c7"
        else:
            icon_color = "#cbd5e1" if self.is_dark else "#64748b"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, icon_color, 14))

    def set_title(self, title: str, is_markdown: bool = False):
        self._title = title
        self._is_markdown = is_markdown
        self._update_display_text()
        self._update_icon()

    @property
    def title(self) -> str:
        return self._title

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

    def contextMenuEvent(self, event: QContextMenuEvent):
        """Right-click context menu for tab actions using VitreMenu."""
        menu = VitreMenu(menu_width=220, parent=self)
        menu.add_action(_("Close Tab"), self.close_requested.emit, left_icon="window_close", shortcut="Ctrl+W")
        menu.add_action(_("Close Other Tabs"), self.close_others_requested.emit, left_icon="x")
        menu.add_action(_("Close Tabs to the Right"), self.close_right_requested.emit, left_icon="arrow-right")
        menu.add_action(_("Rename Tab..."), self.prompt_rename_tab, left_icon="edit")
        menu.add_separator()
        menu.add_action(_("Duplicate Tab"), self.duplicate_requested.emit, left_icon="copy")
        menu.add_action(_("New Tab"), self.new_tab_requested.emit, left_icon="plus", shortcut="Ctrl+T")
        menu.exec(event.globalPos())

    def prompt_rename_tab(self):
        """Prompts user to rename the tab title using VitreInputDialog."""
        from src.vitre_ui import VitreInputDialog
        new_title, ok = VitreInputDialog.getText(
            parent=self.window() or self,
            title=_("Rename Tab"),
            label=_("Enter new tab title:"),
            text=self._title,
        )
        if ok and new_title.strip():
            self.set_title(new_title.strip(), self._is_markdown)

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
        self._update_icon()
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
    tab_selected = Signal(int)        # index
    tab_close_requested = Signal(int) # index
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
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette):
        is_dark = getattr(palette, "is_dark", True)
        if callable(is_dark):
            is_dark = is_dark()
        self.apply_theme(bool(is_dark))

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def set_window_handler(self, handler):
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
        btn_col = "#e2e8f0" if is_dark else "#0f172a"
        btn_hover = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"
        self.btn_new_tab.setIcon(SvgIconHelper.icon("plus", btn_col, 12))
        self.btn_new_tab.setStyleSheet(f"""
            QPushButton#newTabBtn {{
                background: transparent;
                border: none;
                border-radius: 6px;
            }}
            QPushButton#newTabBtn:hover {{
                background: {btn_hover};
            }}
        """)

        for tab in self._tabs:
            tab.apply_theme(is_dark)

    def add_tab(self, tab_id: str, title: str, is_markdown: bool = False) -> int:
        tab_item = NotepadTabItem(tab_id=tab_id, title=title, is_dark=self.is_dark, parent=self.tabs_container)
        tab_item.set_title(title, is_markdown=is_markdown)

        idx = len(self._tabs)
        tab_item.clicked.connect(lambda t=tab_item: self._on_tab_clicked(t))
        tab_item.close_requested.connect(lambda t=tab_item: self._on_tab_close_requested(t))
        tab_item.close_others_requested.connect(lambda t=tab_item: self._close_other_tabs(t))
        tab_item.close_right_requested.connect(lambda t=tab_item: self._close_tabs_right(t))
        tab_item.duplicate_requested.connect(lambda: self.new_tab_requested.emit())
        tab_item.new_tab_requested.connect(self.new_tab_requested.emit)

        insert_pos = self.tabs_layout.indexOf(self.btn_new_tab)
        self.tabs_layout.insertWidget(insert_pos, tab_item)
        self._tabs.append(tab_item)

        self.set_current_index(idx)
        return idx

    def _on_tab_clicked(self, tab_item: NotepadTabItem):
        if tab_item in self._tabs:
            idx = self._tabs.index(tab_item)
            self.set_current_index(idx)
            self.tab_selected.emit(idx)

    def _on_tab_close_requested(self, tab_item: NotepadTabItem):
        if tab_item in self._tabs:
            idx = self._tabs.index(tab_item)
            self.tab_close_requested.emit(idx)

    def _close_other_tabs(self, tab_item: NotepadTabItem):
        target_idx = self._tabs.index(tab_item) if tab_item in self._tabs else -1
        if target_idx < 0:
            return
        # Close in reverse order to keep indexes stable
        for i in range(len(self._tabs) - 1, -1, -1):
            if i != target_idx:
                self.tab_close_requested.emit(i)

    def _close_tabs_right(self, tab_item: NotepadTabItem):
        target_idx = self._tabs.index(tab_item) if tab_item in self._tabs else -1
        if target_idx < 0:
            return
        for i in range(len(self._tabs) - 1, target_idx, -1):
            self.tab_close_requested.emit(i)

    def remove_tab(self, index: int):
        if 0 <= index < len(self._tabs):
            tab_item = self._tabs.pop(index)
            self.tabs_layout.removeWidget(tab_item)
            tab_item.deleteLater()

            if self._current_index >= len(self._tabs):
                self._current_index = len(self._tabs) - 1
            self.set_current_index(self._current_index)

    def set_current_index(self, index: int):
        self._current_index = index
        for i, tab in enumerate(self._tabs):
            tab.set_active(i == index)

    def current_index(self) -> int:
        return self._current_index

    def tab_count(self) -> int:
        return len(self._tabs)

    count = tab_count

    def set_tab_title(self, index: int, title: str, is_markdown: bool = False):
        if 0 <= index < len(self._tabs):
            self._tabs[index].set_title(title, is_markdown=is_markdown)

    def get_tab_title(self, index: int) -> str:
        if 0 <= index < len(self._tabs):
            return self._tabs[index].title
        return ""

    def set_tab_modified(self, index: int, is_modified: bool):
        if 0 <= index < len(self._tabs):
            self._tabs[index].set_modified(is_modified)

    def get_tab(self, index: int) -> Optional[NotepadTabItem]:
        if 0 <= index < len(self._tabs):
            return self._tabs[index]
        return None

    def mousePressEvent(self, e: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_mouse_press"):
            wh.handle_titlebar_mouse_press(e)
            e.accept()
            return
        elif hasattr(self.window(), "start_window_drag"):
            self.window().start_window_drag(e)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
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

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        wh = self._get_window_handler()
        if wh and hasattr(wh, "handle_titlebar_double_click"):
            wh.handle_titlebar_double_click(e)
            e.accept()
            return
        elif hasattr(self.window(), "toggle_maximize"):
            self.window().toggle_maximize()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)
