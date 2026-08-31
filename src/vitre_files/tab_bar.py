"""
Vitre Files - Multi-Tab Bar Component
Modern acrylic tabs with path icons, dynamic directory titles, close buttons, '+' trigger,
middle-click closure, right-click tab management context menu, and keyboard shortcuts.
"""

from pathlib import Path
from typing import Optional, List
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QMenu, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QMouseEvent

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


class FilesTabItem(QFrame):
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

        self.setObjectName("filesTabItem")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        self.setMinimumWidth(100)
        self.setMaximumWidth(220)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 6, 2)
        layout.setSpacing(6)

        # Tab Icon (Folder / Home / Desktop icon)
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(15, 15)
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        # Tab Title
        self.title_lbl = QLabel(self._title, self)
        self.title_lbl.setObjectName("tabTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl, 1)

        # Close Button (x)
        self.close_btn = QPushButton(self)
        self.close_btn.setObjectName("tabCloseBtn")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setIconSize(QSize(10, 10))
        self.close_btn.setToolTip(_("Close Tab (Ctrl+W)"))
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(lambda: self.close_requested.emit(self.tab_id))
        layout.addWidget(self.close_btn)

    def set_tab_data(self, title: str, path: Optional[Path] = None):
        self._title = title
        if path:
            self._path = path
        display_title = title if len(title) <= 20 else title[:18] + "..."
        self.title_lbl.setText(display_title)
        self.setToolTip(str(self._path))
        self.update_theme(self.theme)

    def set_active(self, active: bool):
        self.is_active = active
        self.update_theme(self.theme)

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
            icon_name = "arrow_down"
        elif "document" in p_str or "belgeler" in p_str:
            icon_name = "file_plus"
        elif "music" in p_str or "müzik" in p_str:
            icon_name = "volume_high"
        elif "picture" in p_str or "resimler" in p_str:
            icon_name = "image"
        elif "video" in p_str or "videolar" in p_str:
            icon_name = "play"
        else:
            icon_name = "folder"

        accent_col = "#0284c7" if is_light else "#38bdf8"
        icon_col = accent_col if self.is_active else ("#64748b" if is_light else "#94a3b8")
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, icon_col, 15))
        self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#94a3b8" if is_light else "#cbd5e1", 10))

        if self.is_active:
            bg = "rgba(255, 255, 255, 0.70)" if is_light else "rgba(30, 41, 59, 0.70)"
            border = "rgba(2, 132, 199, 0.40)" if is_light else "rgba(56, 189, 248, 0.40)"
            bottom_bar = accent_col
            text_col = "#0f172a" if is_light else "#ffffff"
            font_weight = "600"
        else:
            bg = "rgba(0, 0, 0, 0.03)" if is_light else "rgba(15, 23, 42, 0.35)"
            border = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.05)"
            bottom_bar = "transparent"
            text_col = "rgba(15, 23, 42, 0.70)" if is_light else "rgba(255, 255, 255, 0.65)"
            font_weight = "500"

        hover_bg = "rgba(255, 255, 255, 0.85)" if is_light else "rgba(30, 41, 59, 0.55)"

        self.setStyleSheet(f"""
            QFrame#filesTabItem {{
                background: {bg};
                border: 1px solid {border};
                border-bottom: 2px solid {bottom_bar};
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
            }}
            QFrame#filesTabItem:hover {{
                background: {hover_bg};
            }}
            QLabel#tabTitle {{
                color: {text_col};
                font-size: 11.5px;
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
                background: rgba(239, 68, 68, 0.35);
            }}
        """)


class FilesTabBar(QFrame):
    """
    Multi-tab bar container for Vitre Files with '+' button and tab context menu.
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
        self.setFixedHeight(38)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._tabs: List[FilesTabItem] = []
        self._active_tab_id: Optional[str] = None

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(10, 4, 10, 0)
        self.main_layout.setSpacing(4)

        # Tabs Layout
        self.tabs_layout = QHBoxLayout()
        self.tabs_layout.setContentsMargins(0, 0, 0, 0)
        self.tabs_layout.setSpacing(4)
        self.main_layout.addLayout(self.tabs_layout)

        # New Tab (+) Button
        self.btn_new_tab = QPushButton(self)
        self.btn_new_tab.setObjectName("newTabBtn")
        self.btn_new_tab.setFixedSize(26, 26)
        self.btn_new_tab.setIconSize(QSize(13, 13))
        self.btn_new_tab.setToolTip(_("New Tab (Ctrl+T)"))
        self.btn_new_tab.setCursor(Qt.PointingHandCursor)
        self.btn_new_tab.clicked.connect(self.new_tab_requested.emit)
        self.main_layout.addWidget(self.btn_new_tab, 0, Qt.AlignVCenter)

        self.main_layout.addStretch(1)

    def add_tab(self, tab_id: str, title: str, path: Optional[Path] = None) -> FilesTabItem:
        item = FilesTabItem(tab_id=tab_id, title=title, path=path, theme=self.theme, parent=self)
        item.clicked.connect(self.tab_selected.emit)
        item.close_requested.connect(self.close_tab_requested.emit)
        item.middle_clicked.connect(self.close_tab_requested.emit)
        item.context_menu_requested.connect(self._show_tab_context_menu)

        self._tabs.append(item)
        self.tabs_layout.addWidget(item)
        return item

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
            item.set_active(item.tab_id == tab_id)
        if emit_signal:
            self.tab_selected.emit(tab_id)

    def update_tab(self, tab_id: str, title: str, path: Optional[Path] = None):
        for item in self._tabs:
            if item.tab_id == tab_id:
                item.set_tab_data(title, path)
                break

    def get_tabs(self) -> List[FilesTabItem]:
        return list(self._tabs)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.new_tab_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _show_tab_context_menu(self, tab_id: str, global_pos: QPoint):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        bg_col = "rgba(255, 255, 255, 0.96)" if is_light else "rgba(15, 20, 30, 0.96)"
        text_col = "#0f172a" if is_light else "#ffffff"
        border_col = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        icon_col = "#0284c7" if is_light else "#38bdf8"

        menu = QMenu(self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        menu.setStyleSheet(f"""
            QMenu {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 8px;
                padding: 4px;
                color: {text_col};
                font-size: 12px;
            }}
            QMenu::item {{
                padding: 6px 18px;
                border-radius: 5px;
            }}
            QMenu::item:selected {{
                background: rgba(56, 189, 248, 0.25);
                color: {text_col};
            }}
            QMenu::separator {{
                height: 1px;
                background: rgba(255, 255, 255, 0.10);
                margin: 4px 6px;
            }}
        """)

        menu.addAction(SvgIconHelper.icon("plus", icon_col, 13), _("New Tab (Ctrl+T)"), self.new_tab_requested.emit)
        menu.addAction(SvgIconHelper.icon("copy", icon_col, 13), _("Duplicate Tab"), lambda: self.duplicate_tab_requested.emit(tab_id))
        menu.addSeparator()
        menu.addAction(SvgIconHelper.icon("window_close", "#ef4444", 13), _("Close Tab (Ctrl+W)"), lambda: self.close_tab_requested.emit(tab_id))
        
        if len(self._tabs) > 1:
            menu.addAction(_("Close Other Tabs"), lambda: self.close_other_tabs_requested.emit(tab_id))

        menu.exec(global_pos)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        tb_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(0, 0, 0, 0.20)"
        tb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.07)"
        btn_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
        btn_hover = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.15)"
        icon_col = "#334155" if is_light else "#e2e8f0"

        self.setStyleSheet(f"""
            QFrame#filesTabBar {{
                background: {tb_bg};
                border-bottom: 1px solid {tb_border};
            }}
            QPushButton#newTabBtn {{
                background: {btn_bg};
                border: 1px solid {tb_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#newTabBtn:hover {{
                background: {btn_hover};
                border-color: #38bdf8;
            }}
        """)

        self.btn_new_tab.setIcon(SvgIconHelper.icon("plus", icon_col, 13))

        for tab in self._tabs:
            tab.update_theme(self.theme)

    def get_tabs(self) -> List[FilesTabItem]:
        return list(self._tabs)

    def get_tab(self, tab_id: str) -> Optional[FilesTabItem]:
        for t in self._tabs:
            if t.tab_id == tab_id:
                return t
        return None
