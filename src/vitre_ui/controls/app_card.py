# -*- coding: utf-8 -*-
"""
Vitre UI - VitreAppGridCard & VitreAppListRow
Modern theme-reactive application launcher controls:
- VitreAppGridCard: Elevated frosted grid card with vector icon, clean typography, hover glow, and drag & drop.
- VitreAppListRow: Sleek row layout with icon, title, description, category badge, and hover interactions.
- VitreLetterHeader: Alphabetical group separator header for categorized list views.
"""

import json
from typing import Optional, Dict, Any
from PySide6.QtWidgets import (
    QWidget, QLabel, QFrame, QToolButton, QVBoxLayout, QHBoxLayout,
    QApplication, QSizePolicy
)
from PySide6.QtCore import Qt, QSize, Signal, QPoint, QMimeData, QRect
from PySide6.QtGui import QIcon, QCursor, QDrag, QPainter, QColor, QFont

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.controls.badge import VitreBadge


class VitreAppGridCard(QToolButton, VitreElementMixin):
    """
    Modern theme-reactive grid item for application launchers and stores.
    Supports drag & drop to desktop/dock, right-click context menu, and active focus.
    """

    def __init__(self, app: dict, icon_size: int = 48, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.app = app
        self.theme = theme
        self.setObjectName("appGridCard")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.TabFocus)

        self._icon_sz = icon_size
        self._drag_start_pos: Optional[QPoint] = None

        self._setup_content()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _setup_content(self):
        icon_src = self.app.get("icon", "") or self.app.get("exec", "") or self.app.get("name", "")
        pal = VitreTheme.current()
        accent = pal.accent if pal else "#38bdf8"
        self.setIcon(SvgIconHelper.icon(icon_src, accent, self._icon_sz))
        self.setText(self.app.get("name", ""))
        self.setToolTip(self.app.get("comment", "") or self.app.get("name", ""))
        self.setIconSize(QSize(self._icon_sz, self._icon_sz))

    def set_icon_size(self, size: int):
        self._icon_sz = size
        self.setIconSize(QSize(size, size))
        icon_src = self.app.get("icon", "") or self.app.get("exec", "") or self.app.get("name", "")
        pal = getattr(self, "_palette", VitreTheme.current())
        accent = pal.accent if pal else "#38bdf8"
        self.setIcon(SvgIconHelper.icon(icon_src, accent, size))

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        text_color = palette.text_primary
        hover_bg = palette.bg_surface_hover
        active_bg = palette.bg_surface_active
        border_hover = palette.border_bright
        radius = int(getattr(self.theme, "radius_md", 8) if self.theme else 8)

        self.setStyleSheet(f"""
            QToolButton#appGridCard {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: {radius}px;
                color: {text_color};
                font-size: 12px;
                font-weight: 500;
                padding: 8px 4px 6px 4px;
                margin: 0px;
            }}
            QToolButton#appGridCard:hover {{
                background: {hover_bg};
                border: 1px solid {border_hover};
            }}
            QToolButton#appGridCard:pressed {{
                background: {active_bg};
                border: 1px solid {palette.accent};
            }}
            QToolButton#appGridCard:focus {{
                border: 1.5px solid {palette.accent};
            }}
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and self._drag_start_pos is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                self._start_drag()
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start_pos = None
        super().mouseReleaseEvent(event)

    def _start_drag(self):
        desktop = self.window()
        if not (desktop and hasattr(desktop, "shortcuts")):
            p = self.parentWidget()
            while p is not None:
                if hasattr(p, "shortcuts"):
                    desktop = p
                    break
                p = p.parentWidget()

        pos = self._drag_start_pos or QPoint(0, 0)
        gpos = self.mapToGlobal(pos)
        self.setDown(False)

        # 1. Primary path: Native seamless desktop drag session (hardware-accelerated, robust on X11/Wayland)
        if desktop and hasattr(desktop, "start_app_drag"):
            desktop.start_app_drag(self.app, gpos)
            return

        # 2. Fallback path for isolated test runners or external drops
        try:
            from src.vitre_shell.components.common import create_app_drag_pixmap
        except Exception:
            create_app_drag_pixmap = None

        cur = self
        launcher = None
        while cur is not None:
            if cur.__class__.__name__ == "Launcher":
                launcher = cur
                break
            cur = cur.parentWidget() if hasattr(cur, "parentWidget") else None

        if launcher is None and desktop and hasattr(desktop, "launcher"):
            launcher = desktop.launcher

        drag = QDrag(self)
        mime = QMimeData()
        payload = {
            "id": self.app.get("id", ""),
            "name": self.app.get("name", ""),
            "icon": self.app.get("icon", ""),
            "exec": self.app.get("exec", "") or self.app.get("id", ""),
            "path": str(self.app.get("path", "")),
        }
        mime.setData("application/x-vitre-shortcut", json.dumps(payload).encode("utf-8"))
        mime.setText(self.app.get("name", ""))
        drag.setMimeData(mime)

        if create_app_drag_pixmap:
            pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
            drag.setPixmap(pix)
            drag.setHotSpot(hotspot)

        if launcher and hasattr(launcher, "set_drag_mode"):
            launcher.set_drag_mode(True)

        try:
            drag.exec(Qt.CopyAction)
        finally:
            if launcher:
                if hasattr(launcher, "close_immediate"):
                    launcher.close_immediate()
                else:
                    launcher.hide()

    def contextMenuEvent(self, event):
        try:
            from src.vitre_shell.components.common import _show_app_launcher_menu
            gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            _show_app_launcher_menu(self, self.app, self.theme, gpos)
            event.accept()
        except Exception:
            super().contextMenuEvent(event)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


class VitreAppListRow(QFrame, VitreElementMixin):
    """
    Modern theme-reactive row item for application list views.
    Includes app icon, bold title, secondary description/comment, and category pill.
    """

    clicked = Signal(dict)

    def __init__(self, app: dict, theme=None, icon_size: int = 32, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.app = app
        self.theme = theme
        self.setObjectName("appListRow")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.TabFocus)

        self._icon_sz = icon_size
        self._drag_start_pos: Optional[QPoint] = None

        self._build_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _build_ui(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 12, 6)
        lay.setSpacing(12)

        # Icon box
        icon_box = max(36, self._icon_sz + 4)
        self.icon_lbl = QLabel()
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.icon_lbl.setFixedSize(icon_box, icon_box)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        icon_src = self.app.get("icon", "") or self.app.get("exec", "") or self.app.get("name", "")
        pal = VitreTheme.current()
        accent = pal.accent if pal else "#38bdf8"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_src, accent, self._icon_sz))
        lay.addWidget(self.icon_lbl)

        # Text column
        txt = QVBoxLayout()
        txt.setSpacing(2)
        self.lbl_name = QLabel(self.app.get("name", ""))
        self.lbl_name.setObjectName("appListName")
        self.lbl_name.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        txt.addWidget(self.lbl_name)

        comment = self.app.get("comment", "")
        self.lbl_comm = QLabel(comment if comment else self.app.get("category_display", ""))
        self.lbl_comm.setObjectName("appListComment")
        self.lbl_comm.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.lbl_comm.setWordWrap(False)
        txt.addWidget(self.lbl_comm)
        lay.addLayout(txt, 1)

        # Category Badge pill
        cat = self.app.get("category_display", "")
        if cat:
            self.badge = VitreBadge(cat, variant="neutral")
            self.badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            lay.addWidget(self.badge)
        else:
            self.badge = None

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        radius = int(getattr(self.theme, "radius_md", 8) if self.theme else 8)
        hover_bg = palette.bg_surface_hover
        active_bg = palette.bg_surface_active
        border_hover = palette.border_bright

        self.lbl_name.setStyleSheet(f"color: {palette.text_primary}; font-weight: 600; font-size: 13px; background: transparent;")
        self.lbl_comm.setStyleSheet(f"color: {palette.text_secondary}; font-size: 11.5px; background: transparent;")

        self.setStyleSheet(f"""
            QFrame#appListRow {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: {radius}px;
            }}
            QFrame#appListRow:hover {{
                background: {hover_bg};
                border: 1px solid {border_hover};
            }}
            QFrame#appListRow:focus {{
                border: 1.5px solid {palette.accent};
            }}
        """)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_start_pos = e.position().toPoint() if hasattr(e, "position") else e.pos()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and self._drag_start_pos is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                self._start_drag()
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._drag_start_pos is not None:
            self.clicked.emit(self.app)
        self._drag_start_pos = None
        super().mouseReleaseEvent(e)

    def _start_drag(self):
        desktop = self.window()
        if not (desktop and hasattr(desktop, "shortcuts")):
            p = self.parentWidget()
            while p is not None:
                if hasattr(p, "shortcuts"):
                    desktop = p
                    break
                p = p.parentWidget()

        pos = self._drag_start_pos or QPoint(0, 0)
        gpos = self.mapToGlobal(pos)

        # 1. Primary path: Native seamless desktop drag session (hardware-accelerated, robust on X11/Wayland)
        if desktop and hasattr(desktop, "start_app_drag"):
            desktop.start_app_drag(self.app, gpos)
            return

        # 2. Fallback path for isolated test runners or external drops
        try:
            from src.vitre_shell.components.common import create_app_drag_pixmap
        except Exception:
            create_app_drag_pixmap = None

        cur = self
        launcher = None
        while cur is not None:
            if cur.__class__.__name__ == "Launcher":
                launcher = cur
                break
            cur = cur.parentWidget() if hasattr(cur, "parentWidget") else None

        if launcher is None and desktop and hasattr(desktop, "launcher"):
            launcher = desktop.launcher

        drag = QDrag(self)
        mime = QMimeData()
        payload = {
            "id": self.app.get("id", ""),
            "name": self.app.get("name", ""),
            "icon": self.app.get("icon", ""),
            "exec": self.app.get("exec", "") or self.app.get("id", ""),
            "path": str(self.app.get("path", "")),
        }
        mime.setData("application/x-vitre-shortcut", json.dumps(payload).encode("utf-8"))
        mime.setText(self.app.get("name", ""))
        drag.setMimeData(mime)

        if create_app_drag_pixmap:
            pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
            drag.setPixmap(pix)
            drag.setHotSpot(hotspot)

        if launcher and hasattr(launcher, "set_drag_mode"):
            launcher.set_drag_mode(True)

        try:
            drag.exec(Qt.CopyAction)
        finally:
            if launcher:
                if hasattr(launcher, "close_immediate"):
                    launcher.close_immediate()
                else:
                    launcher.hide()

    def contextMenuEvent(self, event):
        try:
            from src.vitre_shell.components.common import _show_app_launcher_menu
            gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            _show_app_launcher_menu(self, self.app, self.theme, gpos)
            event.accept()
        except Exception:
            super().contextMenuEvent(event)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


class VitreLetterHeader(QWidget, VitreElementMixin):
    """
    Clean alphabetical section header for grouped application lists.
    """

    def __init__(self, letter: str, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 10, 6, 4)
        lay.setSpacing(10)

        self.lbl = QLabel(letter)
        self.lbl.setFixedWidth(22)
        self.lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl)

        self.line = QFrame()
        self.line.setFixedHeight(1)
        lay.addWidget(self.line, 1)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette: VitrePalette):
        accent = palette.accent
        border_col = palette.border
        self.lbl.setStyleSheet(f"color: {accent}; font-weight: 800; font-size: 13px; background: transparent;")
        self.line.setStyleSheet(f"background: {border_col};")

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = [
    "VitreAppGridCard",
    "VitreAppListRow",
    "VitreLetterHeader",
]
