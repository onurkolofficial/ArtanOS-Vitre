"""
Vitre Terminal - Modern Tab Bar Widget
Provides sleek tabs with close buttons, '+' new tab trigger, context menus, inline renaming,
and seamless window dragging through empty tab bar space.
"""

from typing import Optional, List
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QMenu, QInputDialog,
    QFrame, QSizePolicy, QApplication
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QColor, QPainter, QBrush, QPen, QFont, QIcon, QMouseEvent

from src.vitre_terminal.icon_helper import IconHelper


class TabItemWidget(QFrame):
    """A single tab pill containing an icon, title, and close button."""
    clicked = Signal()
    close_requested = Signal()
    context_menu_requested = Signal(QPoint)
    rename_requested = Signal()

    def __init__(self, tab_id: str, title: str = "Terminal", parent=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self._title = title
        self.is_active = False
        self._drag_start_pos: Optional[QPoint] = None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.setMinimumWidth(100)
        self.setMaximumWidth(220)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

        self._init_ui()
        self.update_style()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 2, 6, 2)
        layout.setSpacing(6)

        # Tab Icon (Vector Terminal icon with fallback to emoji)
        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(IconHelper.pixmap("terminal", "#38bdf8", 13))
        self.icon_lbl.setFixedSize(14, 14)
        self.icon_lbl.setScaledContents(True)
        layout.addWidget(self.icon_lbl)

        # Tab Title
        self.title_lbl = QLabel(self._title)
        self.title_lbl.setStyleSheet("""
            font-family: 'Inter', -apple-system, sans-serif;
            font-size: 11px;
            font-weight: 500;
        """)
        layout.addWidget(self.title_lbl, 1)

        # Close Button (✕)
        self.close_btn = QPushButton()
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setIcon(IconHelper.icon("window_close", "#94a3b8", 10))
        self.close_btn.setIconSize(QSize(10, 10))
        self.close_btn.setToolTip("Sekmeyi Kapat (Ctrl+Shift+W)")
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 9px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.4);
            }
        """)
        self.close_btn.clicked.connect(self.close_requested.emit)
        layout.addWidget(self.close_btn)

    def set_title(self, title: str):
        self._title = title
        # Truncate title if too long
        display_text = title if len(title) <= 22 else title[:20] + "..."
        self.title_lbl.setText(display_text)
        self.setToolTip(title)

    def set_active(self, active: bool):
        self.is_active = active
        self.update_style()

    def update_style(self):
        if self.is_active:
            self.setStyleSheet("""
                TabItemWidget {
                    background: rgba(30, 41, 59, 0.65);
                    border: 1px solid rgba(56, 189, 248, 0.4);
                    border-bottom: 2px solid #38bdf8;
                    border-top-left-radius: 6px;
                    border-top-right-radius: 6px;
                    border-bottom-left-radius: 0px;
                    border-bottom-right-radius: 0px;
                }
            """)
            self.title_lbl.setStyleSheet("color: #f8fafc; font-weight: 600; font-size: 11px;")
            self.icon_lbl.setPixmap(IconHelper.pixmap("terminal", "#38bdf8", 13))
        else:
            self.setStyleSheet("""
                TabItemWidget {
                    background: rgba(15, 23, 42, 0.35);
                    border: 1px solid rgba(255, 255, 255, 0.05);
                    border-bottom: 1px solid rgba(56, 189, 248, 0.2);
                    border-top-left-radius: 6px;
                    border-top-right-radius: 6px;
                    border-bottom-left-radius: 0px;
                    border-bottom-right-radius: 0px;
                }
                TabItemWidget:hover {
                    background: rgba(30, 41, 59, 0.50);
                    border-color: rgba(56, 189, 248, 0.25);
                }
            """)
            self.title_lbl.setStyleSheet("color: #94a3b8; font-weight: 500; font-size: 11px;")
            self.icon_lbl.setPixmap(IconHelper.pixmap("terminal", "#94a3b8", 13))

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_pos = event.globalPosition().toPoint()
            self.clicked.emit()
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.close_requested.emit()
        elif event.button() == Qt.MouseButton.RightButton:
            self.context_menu_requested.emit(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent):
        if (event.buttons() & Qt.MouseButton.LeftButton) and self._drag_start_pos:
            curr_pos = event.globalPosition().toPoint()
            # If dragged more than 5 pixels, forward to window drag
            if (curr_pos - self._drag_start_pos).manhattanLength() > 5:
                top_win = self.window()
                if hasattr(top_win, "start_window_drag"):
                    top_win.start_window_drag(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.rename_requested.emit()


class VitreTabBar(QWidget):
    """
    Artan Linux Tab Bar managing multiple tab item pills, '+' new tab button,
    and background window dragging.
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
        self.setFixedHeight(38)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")
        self.tabs: List[TabItemWidget] = []
        self.active_tab_id: Optional[str] = None
        self._drag_start_pos: Optional[QPoint] = None

        self._init_ui()

    def _style_btn(self, btn: QPushButton):
        btn.setStyleSheet("""
            QPushButton {
                background: rgba(30, 41, 59, 0.55);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.20);
                border-color: rgba(56, 189, 248, 0.45);
            }
            QPushButton:pressed {
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }
        """)

    def _init_ui(self):
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(4, 4, 4, 0)
        self.main_layout.setSpacing(4)

        # Tabs container layout
        self.tabs_layout = QHBoxLayout()
        self.tabs_layout.setContentsMargins(0, 0, 0, 0)
        self.tabs_layout.setSpacing(4)
        self.main_layout.addLayout(self.tabs_layout)

        # '+' New Tab Button
        self.new_tab_btn = QPushButton()
        self.new_tab_btn.setFixedSize(28, 28)
        self.new_tab_btn.setIcon(IconHelper.icon("plus", "#e2e8f0", 12))
        self.new_tab_btn.setIconSize(QSize(12, 12))
        self.new_tab_btn.setToolTip("Yeni Sekme Aç (Ctrl+Shift+T)")
        self._style_btn(self.new_tab_btn)
        self.new_tab_btn.clicked.connect(self.new_tab_requested.emit)
        self.main_layout.addWidget(self.new_tab_btn)

        self.main_layout.addStretch(1)

        # Kept for compatibility (split feature removed per request)
        self.split_h_btn = None
        self.split_v_btn = None

        # Search Button
        self.search_btn = QPushButton()
        self.search_btn.setFixedSize(28, 28)
        self.search_btn.setIcon(IconHelper.icon("search", "#e2e8f0", 13))
        self.search_btn.setIconSize(QSize(13, 13))
        self.search_btn.setToolTip("Terminalde Ara (Ctrl+Shift+F)")
        self._style_btn(self.search_btn)
        self.search_btn.clicked.connect(self.search_requested.emit)
        self.main_layout.addWidget(self.search_btn)

        # Quick Commands Button
        self.quick_cmd_btn = QPushButton()
        self.quick_cmd_btn.setFixedSize(28, 28)
        self.quick_cmd_btn.setIcon(IconHelper.icon("zap", "#e2e8f0", 13))
        self.quick_cmd_btn.setIconSize(QSize(13, 13))
        self.quick_cmd_btn.setToolTip("Hızlı Komutlar Menüsü")
        self._style_btn(self.quick_cmd_btn)
        self.quick_cmd_btn.clicked.connect(self.quick_commands_requested.emit)
        self.main_layout.addWidget(self.quick_cmd_btn)

        # Settings Button (⚙️)
        self.settings_btn = QPushButton()
        self.settings_btn.setFixedSize(28, 28)
        self.settings_btn.setIcon(IconHelper.icon("settings", "#e2e8f0", 14))
        self.settings_btn.setIconSize(QSize(14, 14))
        self.settings_btn.setToolTip("Terminal Ayarları (Ctrl+,)")
        self._style_btn(self.settings_btn)
        self.settings_btn.clicked.connect(self.settings_requested.emit)
        self.main_layout.addWidget(self.settings_btn)

    def add_tab(self, tab_id: str, title: str = "Terminal") -> TabItemWidget:
        """Adds a new tab pill to the tab bar."""
        tab_item = TabItemWidget(tab_id=tab_id, title=title, parent=self)
        tab_item.clicked.connect(lambda: self.select_tab(tab_id))
        tab_item.close_requested.connect(lambda: self.close_tab_requested.emit(tab_id))
        tab_item.context_menu_requested.connect(lambda pos: self._show_tab_menu(tab_id, pos))
        tab_item.rename_requested.connect(lambda: self._prompt_rename(tab_id))

        self.tabs.append(tab_item)
        self.tabs_layout.addWidget(tab_item)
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
        """Activates a specific tab pill."""
        prev = self.active_tab_id
        self.active_tab_id = tab_id
        for item in self.tabs:
            item.set_active(item.tab_id == tab_id)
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
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #0f172a;
                color: #e2e8f0;
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 6px;
                padding: 4px;
                font-family: 'Inter', -apple-system, sans-serif;
                font-size: 12px;
            }
            QMenu::item {
                padding: 6px 20px 6px 12px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background: rgba(56, 189, 248, 0.25);
                color: #38bdf8;
            }
            QMenu::separator {
                height: 1px;
                background: rgba(255, 255, 255, 0.1);
                margin: 4px 8px;
            }
        """)

        act_new = menu.addAction("Yeni Sekme (Ctrl+Shift+T)", self.new_tab_requested.emit)
        act_new.setIcon(IconHelper.icon("plus", "#38bdf8", 14))

        act_dup = menu.addAction("Sekmeyi Çoğalt", lambda: self.duplicate_tab_requested.emit(tab_id))
        act_dup.setIcon(IconHelper.icon("copy", "#38bdf8", 14))

        act_ren = menu.addAction("Yeniden Adlandır...", lambda: self._prompt_rename(tab_id))
        act_ren.setIcon(IconHelper.icon("sliders", "#38bdf8", 14))

        menu.addSeparator()

        act_close = menu.addAction("Sekmeyi Kapat (Ctrl+Shift+W)", lambda: self.close_tab_requested.emit(tab_id))
        act_close.setIcon(IconHelper.icon("window_close", "#ef4444", 14))

        if len(self.tabs) > 1:
            act_other = menu.addAction("Diğer Sekmeleri Kapat", lambda: self.close_other_tabs_requested.emit(tab_id))
            act_other.setIcon(IconHelper.icon("trash", "#ef4444", 14))

            act_right = menu.addAction("Sağdaki Sekmeleri Kapat", lambda: self.close_right_tabs_requested.emit(tab_id))
            act_right.setIcon(IconHelper.icon("trash", "#ef4444", 14))

        menu.exec(global_pos)

    def _prompt_rename(self, tab_id: str):
        """Shows input dialog to rename a tab."""
        current_title = "Terminal"
        for item in self.tabs:
            if item.tab_id == tab_id:
                current_title = item._title
                break

        new_title, ok = QInputDialog.getText(
            self, "Sekmeyi Yeniden Adlandır", "Yeni sekme adı:", text=current_title
        )
        if ok and new_title.strip():
            self.update_tab_title(tab_id, new_title.strip())

    # --------------------------------------------------------------------------- #
    # Mouse & Window Drag Events on Empty Tab Bar Space
    # --------------------------------------------------------------------------- #
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            top_win = self.window()
            if hasattr(top_win, "start_window_drag"):
                top_win.start_window_drag(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            # Double click on empty space opens new tab
            self.new_tab_requested.emit()
