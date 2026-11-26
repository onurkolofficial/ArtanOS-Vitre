# -*- coding: utf-8 -*-
"""
Vitre UI - Standard Header Bar (Title Bar) Component
Provides a modern frosted glass header bar with icon, title, flexible center widget slot,
action area, universal window controls, and native Wayland compositor drag integration.
"""

from typing import Optional, Union
from PySide6.QtCore import Qt, QPoint, QSize, Signal
from PySide6.QtWidgets import QFrame, QLabel, QWidget, QSizePolicy
from PySide6.QtGui import QMouseEvent, QPixmap, QIcon

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.window_move import install_titlebar_drag
from src.vitre_ui.surfaces.window_controls import VitreWindowControls
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import VitreRow


class _HeaderBarLayProxy:
    """Proxy providing backward compatibility for old titlebar.lay queries."""
    def __init__(self, header_bar):
        self._hb = header_bar

    def indexOf(self, widget):
        idx = self._hb.main_layout.indexOf(widget)
        if idx >= 0:
            return idx
        if hasattr(self._hb, "center_layout") and self._hb.center_layout.indexOf(widget) >= 0:
            return 1
        return -1

    def __getattr__(self, name):
        return getattr(self._hb.main_layout, name)


class VitreHeaderBar(QFrame, VitreElementMixin):
    """
    Standard frosted acrylic header bar for native Vitre desktop applications.
    Supports native compositor drag, double-click to maximize, right-click context menu,
    and embedding custom center widgets (e.g., VitreTabBar, search bars, segmented switchers).
    Supports unique ID registration and querying via VitreHeaderBar.getId("element_id").
    """
    double_clicked = Signal()

    def __init__(
        self,
        window: Optional[QWidget] = None,
        title: str = "",
        icon_name: str = "app",
        show_title: bool = True,
        movable: bool = True,
        show_controls: bool = True,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent or window)
        self.init_element(id or kwargs.pop("id", None))
        self.window = window
        self._title = title
        self._icon_name = icon_name
        self._show_title = show_title
        self._movable = bool(movable)
        self._show_controls = bool(show_controls)
        self._is_maximized = False

        if not self._id:
            self.setObjectName("vitreHeaderBar")
        self.setFixedHeight(46)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        # Connect Wayland compositor drag only if window is movable
        if self._movable:
            install_titlebar_drag(self)
        self.lay = _HeaderBarLayProxy(self)

    def _init_ui(self):
        self.main_layout = VitreRow(self)
        self.main_layout.setContentsMargins(12, 0, 8, 0)
        self.main_layout.setSpacing(8)

        # -------------------------------------------------------------
        # Left Container: App Icon & Titles
        # -------------------------------------------------------------
        self.left_container = QWidget(self)
        self.left_container.setObjectName("headerLeftContainer")
        self.left_layout = VitreRow(self.left_container)
        self.left_layout.setContentsMargins(0, 0, 0, 0)
        self.left_layout.setSpacing(8)

        # App Icon
        self.icon_lbl = QLabel(self.left_container)
        self.icon_lbl.setObjectName("headerIconLabel")
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setScaledContents(True)
        self.left_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        self.set_icon(self._icon_name)

        # App Title
        self.title_lbl = QLabel(self._title, self.left_container)
        self.title_lbl.setObjectName("headerTitleLabel")
        self.title_lbl.setVisible(self._show_title)
        self.left_layout.addWidget(self.title_lbl, 0, Qt.AlignVCenter)

        # Subtitle / Document / Breadcrumb Label
        self.subtitle_lbl = QLabel("", self.left_container)
        self.subtitle_lbl.setObjectName("headerSubtitleLabel")
        self.subtitle_lbl.setVisible(False)
        self.left_layout.addWidget(self.subtitle_lbl, 0, Qt.AlignVCenter)

        self.main_layout.addWidget(self.left_container, 0, Qt.AlignVCenter)

        # -------------------------------------------------------------
        # Center Slot: Expandable (Tabs, Search, Segmented Controls, etc.)
        # -------------------------------------------------------------
        self.center_container = QWidget(self)
        self.center_container.setObjectName("headerCenterContainer")
        self.center_layout = VitreRow(self.center_container)
        self.center_layout.setContentsMargins(0, 0, 0, 0)
        self.center_layout.setSpacing(6)
        self.center_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.main_layout.addWidget(self.center_container, 1)

        # -------------------------------------------------------------
        # Right Container: Custom Action Buttons & Window Controls
        # -------------------------------------------------------------
        self.right_container = QWidget(self)
        self.right_container.setObjectName("headerRightContainer")
        self.right_layout = VitreRow(self.right_container)
        self.right_layout.setContentsMargins(0, 0, 0, 0)
        self.right_layout.setSpacing(6)

        # Extra actions container (e.g., settings gear, search toggle, etc.)
        self.actions_container = QWidget(self.right_container)
        self.actions_container.setObjectName("headerActionsContainer")
        self.actions_layout = VitreRow(self.actions_container)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(4)
        self.right_layout.addWidget(self.actions_container, 0, Qt.AlignVCenter)

        # Window Controls (—, □, ✕)
        self.controls = VitreWindowControls(window=self._resolve_window(), parent=self.right_container)
        self.controls.setVisible(self._show_controls)
        self.right_layout.addWidget(self.controls, 0, Qt.AlignVCenter)

        self.main_layout.addWidget(self.right_container, 0, Qt.AlignVCenter)

    def _resolve_window(self) -> Optional[QWidget]:
        if self.window is not None:
            return self.window
        return self.parentWidget() or self.window()

    def set_title(self, text: str):
        """Sets the application title in the header bar."""
        self._title = text
        self.title_lbl.setText(text)
        self.title_lbl.setVisible(self._show_title)

    def set_title_visible(self, visible: bool):
        """Toggles visibility of the application title text label."""
        self._show_title = bool(visible)
        self.title_lbl.setVisible(self._show_title)

    def is_title_visible(self) -> bool:
        """Returns True if the application title text label is visible."""
        return self._show_title

    def set_subtitle(self, text: str):
        """Sets the subtitle (e.g. open file name or status), hidden if empty."""
        if text:
            self.subtitle_lbl.setText(f"—  {text}")
            self.subtitle_lbl.setVisible(True)
        else:
            self.subtitle_lbl.setText("")
            self.subtitle_lbl.setVisible(False)

    def set_icon(self, icon_or_name: Union[str, QPixmap, QIcon], color: str = "#38bdf8"):
        """Sets the titlebar icon using an SvgIconHelper key, QPixmap, or QIcon."""
        if isinstance(icon_or_name, QPixmap):
            self.icon_lbl.setPixmap(icon_or_name)
            self.icon_lbl.setVisible(True)
        elif isinstance(icon_or_name, QIcon):
            self.icon_lbl.setPixmap(icon_or_name.pixmap(18, 18))
            self.icon_lbl.setVisible(True)
        elif isinstance(icon_or_name, str) and icon_or_name:
            self._icon_name = icon_or_name
            pm = SvgIconHelper.pixmap(icon_or_name, color, 18)
            if not pm.isNull():
                self.icon_lbl.setPixmap(pm)
                self.icon_lbl.setVisible(True)
            else:
                self.icon_lbl.setVisible(False)
        else:
            self.icon_lbl.setVisible(False)

    def set_center_widget(self, widget: QWidget):
        """Replaces or embeds a custom widget in the header bar center slot."""
        while self.center_layout.count():
            item = self.center_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        if widget:
            self.center_layout.addWidget(widget)

    def setup_tabbed_header(self, tab_bar_widget: QWidget):
        """Attaches a tab bar into the center slot and hides title label for tabbed UI."""
        self.set_title_visible(False)
        self.set_center_widget(tab_bar_widget)

    def add_action_widget(self, widget: QWidget):
        """Adds a custom action button or widget before the window controls."""
        self.actions_layout.addWidget(widget)

    def set_maximized(self, is_max: bool):
        """Updates control state and border radius styling when window maximizes/restores."""
        self._is_maximized = is_max
        self.controls.set_maximized(is_max)
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def retranslate_ui(self):
        """Propagates language changes to window controls."""
        self.controls.retranslate_ui()

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        """Displays standard Vitre window context menu on right click."""
        win = self._resolve_window()
        if win and hasattr(win, "show_window_context_menu"):
            win.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, e: QMouseEvent):
        if not getattr(self, "_movable", True):
            e.accept()
            return
        if e.button() == Qt.RightButton:
            # Let contextMenuEvent be the single source of truth for the context menu.
            # Consuming it here without opening the menu prevents Qt from firing a 2nd
            # context menu event when the nested modal exec loop returns.
            e.accept()
            return
        elif e.button() == Qt.LeftButton:
            win = self._resolve_window()
            wh = win.windowHandle() if win and hasattr(win, "windowHandle") else None
            if wh and hasattr(wh, "startSystemMove") and wh.startSystemMove():
                e.accept()
                return
            super().mousePressEvent(e)
        else:
            super().mousePressEvent(e)

    def handle_titlebar_mouse_press(self, event: QMouseEvent):
        """Delegates title bar mouse press (e.g. from tab bar empty areas) to trigger window drag."""
        self.mousePressEvent(event)

    def handle_titlebar_mouse_move(self, event: QMouseEvent):
        """Delegates title bar mouse move to window drag handler."""
        self.mouseMoveEvent(event)

    def handle_titlebar_mouse_release(self, event: QMouseEvent):
        """Delegates title bar mouse release to end window drag."""
        self.mouseReleaseEvent(event)

    def handle_titlebar_double_click(self, event: QMouseEvent):
        """Delegates title bar double click to toggle window maximization."""
        self.mouseDoubleClickEvent(event)

    def is_maximizable(self) -> bool:
        """Returns True if the header bar allows maximization."""
        if hasattr(self, "controls") and self.controls:
            return self.controls.is_maximizable()
        return getattr(self, "_maximizable", True)

    def set_maximizable(self, maximizable: bool):
        """Enables or disables maximization controls."""
        self._maximizable = bool(maximizable)
        if hasattr(self, "controls") and self.controls:
            self.controls.set_maximizable(self._maximizable)

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            if not self.is_maximizable():
                e.accept()
                return
            self.double_clicked.emit()
            win = self._resolve_window()
            if win:
                if hasattr(win, "is_maximizable") and not win.is_maximizable():
                    e.accept()
                    return
                if hasattr(win, "_toggle_maximize"):
                    win._toggle_maximize()
                elif win.isMaximized():
                    win.showNormal()
                    self.set_maximized(False)
                else:
                    win.showMaximized()
                    self.set_maximized(True)
            e.accept()
        else:
            super().mouseDoubleClickEvent(e)

    def _apply_style(self):
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def apply_palette(self, palette: VitrePalette):
        """Applies theme colors to header bar background, borders, and typography."""
        self._palette = palette
        top_radius = "0px" if self._is_maximized else "12px"
        self.setStyleSheet(f"""
            QFrame#vitreHeaderBar {{
                background: {palette.bg_header};
                border-bottom: 1px solid {palette.border_header};
                border-top-left-radius: {top_radius};
                border-top-right-radius: {top_radius};
            }}
            QLabel#headerTitleLabel {{
                color: {palette.text_primary};
                font-size: 13px;
                font-weight: 600;
                letter-spacing: 0.2px;
            }}
            QLabel#headerSubtitleLabel {{
                color: {palette.text_secondary};
                font-size: 12px;
                font-weight: 400;
            }}
        """)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreHeaderBar"]
