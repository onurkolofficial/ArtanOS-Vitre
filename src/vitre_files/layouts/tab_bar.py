"""
Vitre Files - Multi-Tab Bar Component
Modern acrylic tabs with path icons, dynamic directory titles, close buttons, '+' trigger,
middle-click closure, right-click tab management context menu, and keyboard shortcuts.
"""

from pathlib import Path
from typing import Optional, List
from PySide6.QtWidgets import (
    QWidget, QFrame, QMenu, QSizePolicy, QScrollArea
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QObject, QEvent, QRectF, QPointF
from PySide6.QtGui import QMouseEvent, QPainter, QPainterPath, QColor, QPen, QBrush

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui import VitreButton, VitreText, VitreLayout, Colors


class FilesTabItem(QFrame, VitreElementMixin):
    """A single tab representing an open directory browsing session."""
    clicked = Signal(str)           # tab_id
    close_requested = Signal(str)   # tab_id
    context_menu_requested = Signal(str, QPoint)  # tab_id, global_pos
    middle_clicked = Signal(str)    # tab_id

    def __init__(self, tab_id: str, title: str = "Home", path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self._title = title
        self._path = path or Path.home()
        self.theme = theme
        self.is_active = False
        self._is_hovered = False

        self.setObjectName("filesTabItem")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        self.setMinimumWidth(170)
        self.setMaximumWidth(280)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = VitreLayout.horizontal(self, spacing=6, margins=(10, 0, 8, 0))

        # Tab Icon (Folder / Home / Desktop icon)
        self.icon_lbl = VitreText("", parent=self)
        self.icon_lbl.setFixedSize(15, 15)
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        # Tab Title
        self.title_lbl = VitreText(self._title, parent=self, variant="primary", size="caption", weight="medium")
        self.title_lbl.setObjectName("tabTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl, 1)

        # Close Button (x)
        self.close_btn = VitreButton(parent=self, variant="ghost", size="icon")
        self.close_btn.setObjectName("tabCloseBtn")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setIconSize(QSize(10, 10))
        self.close_btn.setToolTip(_("Close Tab (Ctrl+W)"))
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(lambda: self.close_requested.emit(self.tab_id))
        layout.addWidget(self.close_btn)

    def set_tab_data(self, title: str, path: Optional[Path] = None):
        if path:
            self._path = path
            from src.vitre_files.core import get_standard_folder_display_name
            self._title = get_standard_folder_display_name(path, title)
        else:
            self._title = title
        display_title = self._title if len(self._title) <= 30 else self._title[:28] + "..."
        self.title_lbl.setText(display_title)
        self.setToolTip(str(self._path))
        self.update_theme(self.theme)

    def retranslate_ui(self):
        self.close_btn.setToolTip(_("Close Tab (Ctrl+W)"))
        if self._path:
            from src.vitre_files.core import get_standard_folder_display_name
            self._title = get_standard_folder_display_name(self._path)
            display_title = self._title if len(self._title) <= 30 else self._title[:28] + "..."
            self.title_lbl.setText(display_title)

    def set_active(self, active: bool):
        self.is_active = active
        self.update_theme(self.theme)

    def _get_window_handler(self):
        curr = self.parentWidget()
        while curr:
            if hasattr(curr, "_window_handler") and curr._window_handler:
                return curr._window_handler
            if hasattr(curr, "titlebar") and curr.titlebar:
                return curr.titlebar
            curr = curr.parentWidget()
        return None

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.tab_id)
            event.accept()
            return
        elif event.button() == Qt.MiddleButton:
            self.middle_clicked.emit(self.tab_id)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        super().mouseReleaseEvent(event)

    def enterEvent(self, event):
        self._is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = 8.0

        is_light = (getattr(self.theme, "mode", "dark") == "light") if self.theme else False
        accent = getattr(self.theme, "accent", "#38bdf8") if self.theme else "#38bdf8"
        accent_q = Colors.to_qcolor(accent)

        is_hovered = getattr(self, "_is_hovered", False)

        if self.is_active:
            if is_light:
                bg = QColor(255, 255, 255, 245)
                border = Colors.to_qcolor(accent, 0.50)
            else:
                bg = QColor(255, 255, 255, 38)
                border = Colors.to_qcolor(accent, 0.55)
        elif is_hovered:
            if is_light:
                bg = QColor(0, 0, 0, 18)
                border = QColor(0, 0, 0, 32)
            else:
                bg = QColor(255, 255, 255, 24)
                border = QColor(255, 255, 255, 38)
        else:
            if is_light:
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
        if self.is_active:
            accent_pen = QPen(accent_q, 2.5)
            accent_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(accent_pen)
            line_y = h - 2.0
            painter.drawLine(QPointF(10.0, line_y), QPointF(w - 10.0, line_y))

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.context_menu_requested.emit(self.tab_id, gp)
        event.accept()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        # Determine icon based on path
        p_str = str(self._path).lower()
        if self._path == Path.home():
            icon_name = "home"
        elif "desktop" in p_str or "masaüstü" in p_str:
            icon_name = "display"
        elif "download" in p_str or "indirilenler" in p_str:
            icon_name = "download"
        elif "document" in p_str or "belgeler" in p_str:
            icon_name = "documents"
        elif "music" in p_str or "müzik" in p_str:
            icon_name = "audio"
        elif "picture" in p_str or "resimler" in p_str:
            icon_name = "image"
        elif "video" in p_str or "videolar" in p_str:
            icon_name = "video"
        else:
            icon_name = "folder"

        accent = getattr(self.theme, "accent", "#38bdf8") if self.theme else "#38bdf8"
        if self.is_active:
            icon_col = accent
            text_col = "#0f172a" if is_light else "#ffffff"
            font_weight = "700"
            close_col = "#64748b" if is_light else "#cbd5e1"
        else:
            icon_col = "#64748b" if is_light else "#94a3b8"
            text_col = "#475569" if is_light else "#94a3b8"
            font_weight = "500"
            close_col = "#94a3b8" if is_light else "#64748b"

        self.icon_lbl.setPixmap(SvgIconHelper.fixed_pixmap(icon_name, icon_col, 15))
        self.close_btn.setIcon(SvgIconHelper.fixed_icon("window_close", close_col, 10))

        self.setStyleSheet(f"""
            QFrame#filesTabItem {{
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


class _FilesScrollAreaViewportFilter(QObject):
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


class _FilesTabsScrollContainer(QWidget):
    """Internal container inside QScrollArea that delegates empty-space mouse events to FilesTabBar."""
    def __init__(self, tab_bar: 'FilesTabBar', parent=None):
        super().__init__(parent)
        self.tab_bar = tab_bar
        self.setAttribute(Qt.WA_TranslucentBackground, True)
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


class FilesTabBar(QFrame, VitreElementMixin):
    """
    Multi-tab bar container for Vitre Files with '+' button, scrollable tabs overflow,
    empty-space window dragging and double-click toggle maximize.
    """
    new_tab_requested = Signal()
    tab_selected = Signal(str)           # tab_id
    close_tab_requested = Signal(str)    # tab_id
    duplicate_tab_requested = Signal(str)# tab_id
    close_other_tabs_requested = Signal(str) # tab_id

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("filesTabBar")
        self.setFixedHeight(48)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")

        self._tabs: List[FilesTabItem] = []
        self._active_tab_id: Optional[str] = None
        self._window_handler = None
        self._is_embedded_in_titlebar = False

        self._init_ui()
        self.update_theme(self.theme)

    def count(self) -> int:
        """Returns the number of open tabs."""
        return len(self._tabs)

    def set_window_handler(self, handler):
        """Sets the parent window manager / titlebar to delegate drag and double-click resize events."""
        self._window_handler = handler
        self._is_embedded_in_titlebar = True
        self.update_theme(self.theme)

    def _init_ui(self):
        self.main_layout = VitreLayout.horizontal(self, spacing=4, margins=(4, 0, 4, 0))

        # 1. Scroll Area for horizontal scrolling when many tabs are open
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(self.scroll_area.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")
        self.scroll_area.setFixedHeight(38)
        self.scroll_area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.scroll_area.wheelEvent = self.wheelEvent
        self.scroll_area.setProperty("no_drag_scroll", True)
        setattr(self.scroll_area, "no_drag_scroll", True)
        self._vp_filter = _FilesScrollAreaViewportFilter(self, self.scroll_area.viewport())
        self.scroll_area.viewport().installEventFilter(self._vp_filter)

        # Tabs Layout inside Scroll Area
        self.tabs_container = _FilesTabsScrollContainer(self, self.scroll_area)
        self.tabs_layout = VitreLayout.horizontal(self.tabs_container, spacing=4, margins=0)

        # New Tab (+) Button
        self.btn_new_tab = VitreButton(parent=self.tabs_container, variant="ghost", size="icon")
        self.btn_new_tab.setObjectName("newTabBtn")
        self.btn_new_tab.setFixedSize(28, 28)
        self.btn_new_tab.set_radius(7.0)
        self.btn_new_tab.setIconSize(QSize(13, 13))
        self.btn_new_tab.setToolTip(_("New Tab (Ctrl+T)"))
        self.btn_new_tab.setCursor(Qt.PointingHandCursor)
        self.btn_new_tab.clicked.connect(self.new_tab_requested.emit)
        self.tabs_layout.addWidget(self.btn_new_tab, 0, Qt.AlignVCenter)

        self.tabs_layout.addStretch(1)
        self.scroll_area.setWidget(self.tabs_container)

        self.main_layout.addWidget(self.scroll_area, 1)

    def add_tab(self, tab_id: str, title: str, path: Optional[Path] = None) -> FilesTabItem:
        if path:
            from src.vitre_files.core import get_standard_folder_display_name
            title = get_standard_folder_display_name(path, title)
        item = FilesTabItem(tab_id=tab_id, title=title, path=path, theme=self.theme, parent=self.tabs_container)
        item.clicked.connect(self.tab_selected.emit)
        item.close_requested.connect(self.close_tab_requested.emit)
        item.middle_clicked.connect(self.close_tab_requested.emit)
        item.context_menu_requested.connect(self._show_tab_context_menu)

        self._tabs.append(item)

        # Insert before btn_new_tab
        idx = self.tabs_layout.indexOf(self.btn_new_tab)
        if idx >= 0:
            self.tabs_layout.insertWidget(idx, item)
        else:
            self.tabs_layout.addWidget(item)

        self.scroll_area.ensureWidgetVisible(item)
        return item

    def retranslate_ui(self):
        """Retranslates new tab button tooltip and all tab titles."""
        self.btn_new_tab.setToolTip(_("New Tab (Ctrl+T)"))
        for tab in self._tabs:
            tab.retranslate_ui()

    def remove_tab(self, tab_id: str):
        for item in list(self._tabs):
            if item.tab_id == tab_id:
                self._tabs.remove(item)
                self.tabs_layout.removeWidget(item)
                item.deleteLater()
                break

    def select_tab(self, tab_id: str, emit_signal: bool = False):
        self._active_tab_id = tab_id
        for item in self._tabs:
            is_active = (item.tab_id == tab_id)
            item.set_active(is_active)
            if is_active:
                self.scroll_area.ensureWidgetVisible(item)
        if emit_signal:
            self.tab_selected.emit(tab_id)

    def update_tab(self, tab_id: str, title: str, path: Optional[Path] = None):
        for item in self._tabs:
            if item.tab_id == tab_id:
                item.set_tab_data(title, path)
                break

    def get_tabs(self) -> List[FilesTabItem]:
        return list(self._tabs)

    def get_tab(self, tab_id: str) -> Optional[FilesTabItem]:
        for t in self._tabs:
            if t.tab_id == tab_id:
                return t
        return None

    # --------------------------------------------------------------------------- #
    # Mouse, Scroll & Window Drag Events on Empty Tab Bar Space
    # --------------------------------------------------------------------------- #
    def wheelEvent(self, event):
        """Scrolls tabs horizontally with mouse wheel."""
        delta = event.angleDelta().y() or event.angleDelta().x()
        sb = self.scroll_area.horizontalScrollBar()
        sb.setValue(sb.value() - delta)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            if self._window_handler and hasattr(self._window_handler, "handle_titlebar_mouse_press"):
                self._window_handler.handle_titlebar_mouse_press(event)
                event.accept()
                return
            top_win = self.window()
            if hasattr(top_win, "start_window_drag"):
                top_win.start_window_drag(event)
                event.accept()
                return
        elif event.button() == Qt.RightButton:
            # Let contextMenuEvent be the single source of truth for the window context menu.
            event.accept()
            return
        super().mousePressEvent(event)

    def _get_window_handler(self):
        if self._window_handler:
            return self._window_handler
        curr = self
        while curr:
            if hasattr(curr, "_window_handler") and curr._window_handler:
                return curr._window_handler
            if hasattr(curr, "header_bar") and curr.header_bar:
                return curr.header_bar
            if hasattr(curr, "titlebar") and curr.titlebar:
                return curr.titlebar
            curr = curr.parentWidget()
        top_win = self.window()
        return getattr(top_win, "header_bar", None) or getattr(top_win, "titlebar", None)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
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
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._window_handler and hasattr(self._window_handler, "handle_titlebar_mouse_move"):
            self._window_handler.handle_titlebar_mouse_move(event)
            event.accept()
            return
        top_win = self.window()
        if hasattr(top_win, "titlebar") and hasattr(top_win.titlebar, "mouseMoveEvent"):
            top_win.titlebar.mouseMoveEvent(event)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._window_handler and hasattr(self._window_handler, "handle_titlebar_mouse_release"):
            self._window_handler.handle_titlebar_mouse_release(event)
            event.accept()
            return
        top_win = self.window()
        if hasattr(top_win, "titlebar") and hasattr(top_win.titlebar, "mouseReleaseEvent"):
            top_win.titlebar.mouseReleaseEvent(event)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        """Double clicking empty space maximizes/restores the window."""
        if event.button() == Qt.LeftButton:
            if self._window_handler and hasattr(self._window_handler, "handle_titlebar_double_click"):
                self._window_handler.handle_titlebar_double_click(event)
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
        super().mouseDoubleClickEvent(event)

    def _show_tab_context_menu(self, tab_id: str, global_pos: QPoint):
        menu = VitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        menu.add_action(_("New Tab (Ctrl+T)"), self.new_tab_requested.emit, icon_name="plus")
        menu.add_action(_("Duplicate Tab"), lambda: self.duplicate_tab_requested.emit(tab_id), icon_name="copy")
        menu.addSeparator()
        menu.add_action(_("Close Tab (Ctrl+W)"), lambda: self.close_tab_requested.emit(tab_id), icon_name="window_close")
        
        if len(self._tabs) > 1:
            menu.add_action(_("Close Other Tabs"), lambda: self.close_other_tabs_requested.emit(tab_id))

        menu.exec(global_pos)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        tb_bg = "transparent"
        if self._is_embedded_in_titlebar:
            tb_border = "transparent"
        else:
            tb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.07)"

        accent = getattr(self.theme, "accent", "#38bdf8") if self.theme else "#38bdf8"
        icon_col = accent if not is_light else "#0f172a"

        self.setStyleSheet(f"""
            QFrame#filesTabBar {{
                background: {tb_bg};
                border-bottom: 1px solid {tb_border};
            }}
            QPushButton#newTabBtn {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 0px;
            }}
            QPushButton#newTabBtn:hover {{
                background: {"rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"};
                border: 1px solid {"rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.16)"};
            }}
        """)

        self.btn_new_tab.setIcon(SvgIconHelper.fixed_icon("plus", icon_col, 13))

        for tab in self._tabs:
            tab.update_theme(self.theme)
