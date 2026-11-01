# -*- coding: utf-8 -*-
"""
Vitre Notepad - Acrylic Tab Bar & Tab Item Components
Designed for seamless window titlebar integration (matching Vitre Files).
Features flat-bottom acrylic tabs, drag-to-move window integration,
tab overflow scrolling, and VitreMenu tab context menu.
"""

from typing import Optional, List
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QEvent, QObject, QRectF, QPointF
from PySide6.QtWidgets import (
    QWidget, QFrame, QPushButton,
    QToolButton, QScrollArea, QSizePolicy
)
from src.vitre_ui import VitreLayout, VitreLabel, VitreText, VitreButton
from PySide6.QtGui import QIcon, QMouseEvent, QContextMenuEvent, QPainter, QPainterPath, QColor, QBrush, QPen

from src.vitre_shell.core.i18n import _
from src.vitre_ui import SvgIconHelper, VitreMenu, VitreTheme, VitrePalette, Colors
from src.vitre_shell.services.cursor_service import cursor_service


class NotepadTabItem(QFrame):
    """
    A single acrylic tab representing an open document, matching FilesTabItem styling.
    Features elevated glass cards, antialiased borders, active bottom accent line,
    and isolated mouse clicks (no unwanted window dragging).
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
        self._is_hovered = False

        self.setObjectName("notepadTabItem")
        self.setFixedHeight(34)
        self.setMinimumWidth(170)
        self.setMaximumWidth(280)
        self.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setProperty("no_drag_scroll", True)
        setattr(self, "no_drag_scroll", True)

        self._drag_start_pos = None

        self._init_ui()
        self.apply_theme(is_dark)

    def _init_ui(self):
        lay = VitreLayout.horizontal(parent=self, spacing=6, margins=(10, 0, 8, 0))

        # Tab Icon
        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(15, 15)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._update_icon()
        lay.addWidget(self.icon_lbl)

        # Tab Title
        self.title_lbl = VitreText(self._title, size=12, weight="medium", parent=self)
        self.title_lbl.setObjectName("tabTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.title_lbl, 1)

        # Close Button (✕)
        self.close_btn = VitreButton(parent=self, variant="ghost")
        self.close_btn.setObjectName("tabCloseBtn")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 10))
        self.close_btn.setIconSize(QSize(10, 10))
        self.close_btn.setToolTip(_("Close Tab (Ctrl+W)"))
        self.close_btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.close_btn.clicked.connect(self.close_requested.emit)
        lay.addWidget(self.close_btn)

    def _update_icon(self):
        icon_name = "markdown" if self._is_markdown else "file_text"
        if self._is_active:
            icon_color = "#38bdf8" if self.is_dark else "#0284c7"
        else:
            icon_color = "#94a3b8" if self.is_dark else "#64748b"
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
        display_title = self._title if len(self._title) <= 28 else self._title[:26] + "..."
        self.title_lbl.setText(f"{prefix}{display_title}")
        self.setToolTip(f"{prefix}{self._title}")

    def set_active(self, active: bool):
        self._is_active = active
        self._update_icon()
        self.apply_theme(self.is_dark)

    def enterEvent(self, event):
        self._is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self.update()
        super().leaveEvent(event)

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
            self.clicked.emit()
            e.accept()
            return
        elif e.button() == Qt.MiddleButton:
            self.close_requested.emit()
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        super().mouseReleaseEvent(e)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = 8.0

        accent = "#38bdf8" if self.is_dark else "#0284c7"
        accent_q = Colors.to_qcolor(accent)

        is_hovered = getattr(self, "_is_hovered", False)

        if self._is_active:
            if not self.is_dark:
                bg = QColor(255, 255, 255, 245)
                border = Colors.to_qcolor(accent, 0.50)
            else:
                bg = QColor(255, 255, 255, 38)
                border = Colors.to_qcolor(accent, 0.55)
        elif is_hovered:
            if not self.is_dark:
                bg = QColor(0, 0, 0, 18)
                border = QColor(0, 0, 0, 32)
            else:
                bg = QColor(255, 255, 255, 24)
                border = QColor(255, 255, 255, 38)
        else:
            if not self.is_dark:
                bg = QColor(0, 0, 0, 10)
                border = QColor(0, 0, 0, 18)
            else:
                bg = QColor(255, 255, 255, 12)
                border = QColor(255, 255, 255, 22)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)

        # Active tab bottom accent line (prominent modern indicator)
        if self._is_active:
            accent_pen = QPen(accent_q, 2.5)
            accent_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(accent_pen)
            line_y = h - 2.0
            painter.drawLine(QPointF(10.0, line_y), QPointF(w - 10.0, line_y))

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        self._update_icon()
        if is_dark:
            text_col = "#ffffff" if self._is_active else "#94a3b8"
            font_weight = "600" if self._is_active else "500"
            close_icon = "#cbd5e1" if self._is_active else "#64748b"
        else:
            text_col = "#0f172a" if self._is_active else "#475569"
            font_weight = "600" if self._is_active else "500"
            close_icon = "#64748b" if self._is_active else "#94a3b8"

        self.close_btn.setIcon(SvgIconHelper.icon("window_close", close_icon, 10))
        self.setStyleSheet(f"""
            QFrame#notepadTabItem {{
                background: transparent;
                border: none;
            }}
            QLabel#tabTitle {{
                color: {text_col};
                font-size: 12px;
                font-weight: {font_weight};
                background: transparent;
                border: none;
            }}
            QPushButton#tabCloseBtn {{
                background: transparent;
                border: none;
                border-radius: 9px;
                padding: 0px;
            }}
            QPushButton#tabCloseBtn:hover {{
                background: rgba(239, 68, 68, 0.45);
            }}
        """)
        self.update()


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
        main_lay = VitreLayout.horizontal(parent=self, spacing=4, margins=(4, 2, 4, 0))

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
        self.tabs_layout = VitreLayout.horizontal(parent=self.tabs_container, spacing=4, margins=0)

        # '+' New Tab button inside tabs layout
        self.btn_new_tab = VitreButton(parent=self.tabs_container, variant="ghost")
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
