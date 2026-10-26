# -*- coding: utf-8 -*-
"""
Vitre UI - Standard Tab Bar & Tab Widget Components (VitreTabBar & VitreTabWidget)
Universal acrylic tabbed navigation components for Artan Linux native applications.
Can be hosted inside VitreHeaderBar or in the window body.
"""

from typing import Optional, List, Dict, Union
import uuid

from PySide6.QtCore import Qt, Signal, QSize, QPoint, QEvent
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton,
    QScrollArea, QStackedWidget, QSizePolicy
)
from PySide6.QtGui import QIcon, QPixmap, QMouseEvent, QWheelEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import VitreRow, VitreColumn


class VitreTabItem(QFrame, VitreElementMixin):
    """
    A single acrylic tab item following the Vitre UI design language.
    Features upper rounded corners, active cyan accent, hover transitions,
    and an optional close button.
    Supports unique ID registration and querying via VitreTabItem.getId("element_id").
    """
    clicked = Signal(str)            # tab_id
    close_requested = Signal(str)    # tab_id

    def __init__(
        self,
        tab_id: str,
        title: str,
        icon: Optional[Union[str, QPixmap, QIcon]] = None,
        closable: bool = True,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.tab_id = tab_id
        self._title = title
        self._icon = icon
        self._closable = closable
        self._is_active = False

        if not self._id:
            self.setObjectName("vitreTabItem")
        self.setFixedHeight(34)
        self.setMinimumWidth(100)
        self.setMaximumWidth(220)
        self.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._init_ui()
        self.apply_palette(VitreTheme.current())

    def _init_ui(self):
        self.lay = VitreRow(self)
        self.lay.set_margins(10, 0, 8, 0)
        self.lay.set_spacing(6)

        # Tab Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(14, 14)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.lay.addWidget(self.icon_lbl)
        self._update_icon()

        # Tab Title
        self.title_lbl = QLabel(self._title, self)
        self.title_lbl.setObjectName("vitreTabTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.lay.addWidget(self.title_lbl, 1)

        # Close Button
        self.close_btn = QPushButton(self)
        self.close_btn.setObjectName("vitreTabCloseBtn")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 9))
        self.close_btn.setIconSize(QSize(9, 9))
        self.close_btn.setToolTip(_("Close Tab"))
        self.close_btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.close_btn.clicked.connect(self._on_close_clicked)
        self.lay.addWidget(self.close_btn)
        self.close_btn.setVisible(self._closable)

    def set_title(self, title: str):
        self._title = title
        self.title_lbl.setText(title)

    def title(self) -> str:
        return self._title

    def set_icon(self, icon: Optional[Union[str, QPixmap, QIcon]]):
        self._icon = icon
        self._update_icon()

    def _update_icon(self):
        if not self._icon:
            self.icon_lbl.setVisible(False)
            return

        if isinstance(self._icon, QPixmap):
            self.icon_lbl.setPixmap(self._icon)
            self.icon_lbl.setVisible(True)
        elif isinstance(self._icon, QIcon):
            self.icon_lbl.setPixmap(self._icon.pixmap(14, 14))
            self.icon_lbl.setVisible(True)
        elif isinstance(self._icon, str):
            pal = getattr(self, "_palette", VitreTheme.current())
            icon_col = pal.accent if self._is_active else pal.text_secondary
            pm = SvgIconHelper.pixmap(self._icon, icon_col, 14)
            if not pm.isNull():
                self.icon_lbl.setPixmap(pm)
                self.icon_lbl.setVisible(True)
            else:
                self.icon_lbl.setVisible(False)

    def set_active(self, active: bool):
        self._is_active = active
        self._update_icon()
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def is_active(self) -> bool:
        return self._is_active

    def _on_close_clicked(self):
        self.close_requested.emit(self.tab_id)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.tab_id)
            event.accept()
        elif event.button() == Qt.MiddleButton and self._closable:
            self.close_requested.emit(self.tab_id)
            event.accept()
        else:
            super().mousePressEvent(event)

    def _apply_style(self):
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def apply_palette(self, palette: VitrePalette):
        """Applies theme colors to the tab item according to its active/inactive state."""
        self._palette = palette
        if self._is_active:
            bg = palette.tab_active_bg
            border_bottom = f"2px solid {palette.tab_active_border}"
            title_color = palette.tab_active_text
            font_weight = "600"
            close_icon_col = palette.text_primary
        else:
            bg = palette.tab_inactive_bg
            border_bottom = "2px solid transparent"
            title_color = palette.tab_inactive_text
            font_weight = "500"
            close_icon_col = palette.text_muted

        self.close_btn.setIcon(SvgIconHelper.icon("window_close", close_icon_col, 9))
        self.setStyleSheet(f"""
            QFrame#vitreTabItem {{
                background: {bg};
                border: 1px solid {palette.border};
                border-bottom: {border_bottom};
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }}
            QFrame#vitreTabItem:hover {{
                background: {palette.bg_surface_hover};
            }}
            QLabel#vitreTabTitle {{
                color: {title_color};
                font-size: 12px;
                font-weight: {font_weight};
                background: transparent;
            }}
            QPushButton#vitreTabCloseBtn {{
                background: transparent;
                border: none;
                border-radius: 9px;
            }}
            QPushButton#vitreTabCloseBtn:hover {{
                background: {palette.danger};
            }}
        """)


class VitreTabBar(QWidget, VitreElementMixin):
    """
    Horizontal acrylic tab bar container with smooth scrolling and new tab '+' button.
    Seamlessly integrates into VitreHeaderBar or standalone layouts.
    Supports unique ID registration and querying via VitreTabBar.getId("element_id").
    """
    current_changed = Signal(int, str)       # (index, tab_id)
    tab_close_requested = Signal(int, str)   # (index, tab_id)
    new_tab_requested = Signal()

    def __init__(self, show_new_button: bool = True, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self._show_new_button = show_new_button
        self._tabs: List[VitreTabItem] = []
        self._active_index: int = -1

        if not self._id:
            self.setObjectName("vitreTabBar")
        self.setFixedHeight(38)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _init_ui(self):
        root_lay = VitreRow(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(4)

        # Scroll Area for Tabs
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("vitreTabScrollArea")
        self.scroll_area.setFixedHeight(38)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet("QScrollArea#vitreTabScrollArea { background: transparent; border: none; }")

        self.tabs_container = QWidget(self.scroll_area)
        self.tabs_container.setObjectName("vitreTabsContainer")
        self.tabs_container.setStyleSheet("QWidget#vitreTabsContainer { background: transparent; }")
        self.tabs_layout = VitreRow(self.tabs_container)
        self.tabs_layout.setContentsMargins(0, 2, 0, 0)
        self.tabs_layout.setSpacing(4)
        self.tabs_layout.addStretch(1)

        self.scroll_area.setWidget(self.tabs_container)
        root_lay.addWidget(self.scroll_area, 1)

        # New Tab (+) Button
        self.new_tab_btn = QPushButton(self)
        self.new_tab_btn.setObjectName("vitreNewTabBtn")
        self.new_tab_btn.setFixedSize(28, 28)
        self.new_tab_btn.setIcon(SvgIconHelper.icon("plus", "#94a3b8", 14))
        self.new_tab_btn.setIconSize(QSize(14, 14))
        self.new_tab_btn.setToolTip(_("New Tab (Ctrl+T)"))
        self.new_tab_btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.new_tab_btn.clicked.connect(self.new_tab_requested)
        self.new_tab_btn.setVisible(self._show_new_button)
        root_lay.addWidget(self.new_tab_btn, 0, Qt.AlignVCenter)

    def apply_palette(self, palette: VitrePalette):
        """Applies theme colors to the tab bar and all nested tab items."""
        self._palette = palette
        icon_col = palette.text_secondary
        self.new_tab_btn.setIcon(SvgIconHelper.icon("plus", icon_col, 14))
        self.setStyleSheet(f"""
            QWidget#vitreTabBar {{
                background: transparent;
            }}
            QPushButton#vitreNewTabBtn {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#vitreNewTabBtn:hover {{
                background: {palette.bg_surface_hover};
            }}
            QPushButton#vitreNewTabBtn:pressed {{
                background: {palette.bg_surface_active};
            }}
        """)
        for tab in self._tabs:
            tab.apply_palette(palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def add_tab(self, title: str, icon: Optional[Union[str, QPixmap, QIcon]] = None,
                closable: bool = True, tab_id: Optional[str] = None) -> str:
        """Adds a new tab and returns its unique tab_id."""
        tid = tab_id or uuid.uuid4().hex[:8]
        tab = VitreTabItem(tid, title=title, icon=icon, closable=closable, parent=self.tabs_container)
        tab.apply_palette(getattr(self, "_palette", VitreTheme.current()))
        tab.clicked.connect(self._on_tab_clicked)
        tab.close_requested.connect(self._on_tab_close_requested)

        # Insert before stretch
        idx = max(0, self.tabs_layout.count() - 1)
        self.tabs_layout.insertWidget(idx, tab)
        self._tabs.append(tab)

        if len(self._tabs) == 1:
            self.set_current_index(0)

        return tid

    def remove_tab(self, tab_id_or_index: Union[str, int]) -> bool:
        """Removes a tab by index or tab_id."""
        idx = self._resolve_index(tab_id_or_index)
        if idx is None or idx < 0 or idx >= len(self._tabs):
            return False

        tab = self._tabs.pop(idx)
        self.tabs_layout.removeWidget(tab)
        tab.deleteLater()

        if not self._tabs:
            self._active_index = -1
        elif idx == self._active_index:
            new_idx = max(0, min(idx, len(self._tabs) - 1))
            self.set_current_index(new_idx)
        elif idx < self._active_index:
            self._active_index -= 1

        return True

    def set_current_index(self, index: int):
        """Sets the active tab by index."""
        if index < 0 or index >= len(self._tabs):
            return

        self._active_index = index
        for i, tab in enumerate(self._tabs):
            tab.set_active(i == index)

        self.current_changed.emit(index, self._tabs[index].tab_id)

    def current_index(self) -> int:
        return self._active_index

    def current_tab(self) -> Optional[VitreTabItem]:
        if 0 <= self._active_index < len(self._tabs):
            return self._tabs[self._active_index]
        return None

    def tab_count(self) -> int:
        return len(self._tabs)

    def tab_item(self, index: int) -> Optional[VitreTabItem]:
        """Returns the VitreTabItem at given index, or None if out of range."""
        if 0 <= index < len(self._tabs):
            return self._tabs[index]
        return None

    def tab_text(self, index: int) -> str:
        """Returns the title text of the tab at given index."""
        item = self.tab_item(index)
        return item.title() if item else ""

    def set_tab_title(self, tab_id_or_index: Union[str, int], title: str):
        idx = self._resolve_index(tab_id_or_index)
        if idx is not None and 0 <= idx < len(self._tabs):
            self._tabs[idx].set_title(title)

    def set_tab_icon(self, tab_id_or_index: Union[str, int], icon: Optional[Union[str, QPixmap, QIcon]]):
        idx = self._resolve_index(tab_id_or_index)
        if idx is not None and 0 <= idx < len(self._tabs):
            self._tabs[idx].set_icon(icon)

    def _resolve_index(self, tab_id_or_index: Union[str, int]) -> Optional[int]:
        if isinstance(tab_id_or_index, int):
            return tab_id_or_index
        for i, t in enumerate(self._tabs):
            if t.tab_id == tab_id_or_index:
                return i
        return None

    def _on_tab_clicked(self, tab_id: str):
        idx = self._resolve_index(tab_id)
        if idx is not None:
            self.set_current_index(idx)

    def _on_tab_close_requested(self, tab_id: str):
        idx = self._resolve_index(tab_id)
        if idx is not None:
            self.tab_close_requested.emit(idx, tab_id)

    def wheelEvent(self, event: QWheelEvent):
        """Horizontal scrolling with mouse wheel."""
        delta = event.angleDelta().y() or event.angleDelta().x()
        sb = self.scroll_area.horizontalScrollBar()
        if sb:
            sb.setValue(sb.value() - delta)
            event.accept()
        else:
            super().wheelEvent(event)


class VitreTabWidget(QWidget, VitreElementMixin):
    """
    Complete tabbed widget containing a VitreTabBar and a QStackedWidget for tab contents.
    Can also detach and attach its VitreTabBar to an external VitreHeaderBar.
    Supports unique ID registration and querying via VitreTabWidget.getId("element_id").
    """
    current_changed = Signal(int)
    tab_close_requested = Signal(int)
    new_tab_requested = Signal()

    def __init__(self, show_new_button: bool = True, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.tab_bar = VitreTabBar(show_new_button=show_new_button, parent=self)
        self.stack = QStackedWidget(self)

        if not self._id:
            self.setObjectName("vitreTabWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.root_layout = VitreColumn(self)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        self.root_layout.addWidget(self.tab_bar)
        self.root_layout.addWidget(self.stack, 1)

        self.tab_bar.current_changed.connect(self._on_current_changed)
        self.tab_bar.tab_close_requested.connect(self._on_tab_close_requested)
        self.tab_bar.new_tab_requested.connect(self.new_tab_requested)

    def add_tab(self, *args,
                icon: Optional[Union[str, QPixmap, QIcon]] = None,
                icon_name: Optional[Union[str, QPixmap, QIcon]] = None,
                closable: bool = True) -> int:
        """
        Adds a page widget with tab title/icon and returns its index.
        Flexible signature: accepts either (widget, title) or (title, widget).
        """
        if len(args) >= 2:
            if isinstance(args[0], str):
                title, widget = args[0], args[1]
            else:
                widget, title = args[0], args[1]
        elif len(args) == 1:
            if isinstance(args[0], str):
                title, widget = args[0], QWidget()
            else:
                widget, title = args[0], "Tab"
        else:
            widget, title = QWidget(), "Tab"

        eff_icon = icon or icon_name
        self.stack.addWidget(widget)
        self.tab_bar.add_tab(title=title, icon=eff_icon, closable=closable)
        return self.stack.count() - 1

    def remove_tab(self, index: int) -> bool:
        """Removes the tab and page at index."""
        if 0 <= index < self.stack.count():
            w = self.stack.widget(index)
            self.stack.removeWidget(w)
            w.deleteLater()
            self.tab_bar.remove_tab(index)
            return True
        return False

    def current_index(self) -> int:
        return self.tab_bar.current_index()

    def set_current_index(self, index: int):
        self.tab_bar.set_current_index(index)

    def current_widget(self) -> Optional[QWidget]:
        return self.stack.currentWidget()

    def count(self) -> int:
        return self.stack.count()

    def set_tab_text(self, index: int, text: str) -> bool:
        """Updates the title of the tab at index."""
        if 0 <= index < len(self.tab_bar._tabs):
            self.tab_bar._tabs[index].set_title(text)
            return True
        return False

    setTabText = set_tab_text
    addTab = add_tab

    def attach_to_header_bar(self, header_bar):
        """Moves the VitreTabBar into the header bar center slot."""
        self.root_layout.removeWidget(self.tab_bar)
        header_bar.set_center_widget(self.tab_bar)

    def _on_current_changed(self, index: int, tab_id: str):
        self.stack.setCurrentIndex(index)
        self.current_changed.emit(index)

    def _on_tab_close_requested(self, index: int, tab_id: str):
        self.tab_close_requested.emit(index)


__all__ = ["VitreTabBar", "VitreTabItem", "VitreTabWidget"]
