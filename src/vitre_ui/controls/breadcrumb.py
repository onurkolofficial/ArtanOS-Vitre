# -*- coding: utf-8 -*-
"""
Vitre UI - VitreBreadcrumbBar Component
Modern fluent breadcrumb navigation and editable path control for ArtanOS.
Supports interactive segment pills, chevron dividers, auto-completion,
and inline direct path editing (Ctrl+L).
"""

import os
from pathlib import Path
from typing import Optional, List, Union

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QLineEdit, QFrame,
    QCompleter, QFileSystemModel, QApplication, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QRect, QEvent
from PySide6.QtGui import QKeyEvent, QIcon, QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette, Colors


class PathLineEdit(QLineEdit):
    """
    Editable path input with Escape cancel and focus-out notification.
    """
    focus_lost = Signal()
    escape_pressed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_MacShowFocusRect, False)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape:
            c = self.completer()
            if c and c.popup() and c.popup().isVisible():
                c.popup().hide()
                event.accept()
                return
            self.escape_pressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        c = self.completer()
        if c and c.popup() and c.popup().isVisible():
            return
        self.focus_lost.emit()


class VitreBreadcrumbBar(QFrame, VitreElementMixin):
    """
    Combined breadcrumb segment pill bar and inline editable path input.
    """
    path_selected = Signal(object)  # Path
    path_edited = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or "vitreBreadcrumbBar")
        self.setObjectName("vitreBreadcrumbBar")
        self.setFixedHeight(34)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._current_path: Path = Path.home()
        self._is_editing: bool = False
        self._filter_installed: bool = False
        self._palette: Optional[VitrePalette] = None

        self._init_ui()
        self.apply_palette(VitreTheme.current())

    def _init_ui(self):
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(6, 2, 6, 2)
        self.layout.setSpacing(2)

        # 1. Breadcrumbs Container
        self.pills_widget = QWidget(self)
        self.pills_layout = QHBoxLayout(self.pills_widget)
        self.pills_layout.setContentsMargins(0, 0, 0, 0)
        self.pills_layout.setSpacing(2)
        self.layout.addWidget(self.pills_widget, 1)

        # 2. Editable Path Input (Hidden by default)
        self.path_input = PathLineEdit(self)
        self.path_input.setObjectName("vitrePathInput")
        self.path_input.hide()
        self.path_input.returnPressed.connect(self._on_input_return)
        self.path_input.focus_lost.connect(self.stop_editing)
        self.path_input.escape_pressed.connect(self.stop_editing)

        # Setup path auto-completer
        completer_model = QFileSystemModel(self.path_input)
        completer_model.setRootPath("")
        completer = QCompleter(completer_model, self.path_input)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.path_input.setCompleter(completer)

        self.layout.addWidget(self.path_input, 1)

    def set_path(self, path: Union[Path, str]):
        """Sets the current active path and updates the breadcrumb pills."""
        if isinstance(path, str):
            path = Path(path)
        self._current_path = path.resolve()
        self.path_input.setText(str(self._current_path))
        self._rebuild_pills()

    def current_path(self) -> Path:
        """Returns the current path represented by the breadcrumb."""
        return self._current_path

    def _get_display_name_for_path(self, p: Path) -> str:
        try:
            home = Path.home().resolve()
            if p.resolve() == home:
                return _("Home")
            name = p.name or str(p)
            norm = name.strip().lower()
            translations = {
                "desktop": _("Desktop"),
                "documents": _("Documents"),
                "downloads": _("Downloads"),
                "music": _("Music"),
                "pictures": _("Pictures"),
                "videos": _("Videos"),
                "trash": _("Trash"),
            }
            if norm in translations:
                return translations[norm]
            return name
        except Exception:
            return p.name or str(p)

    def _get_icon_for_path(self, p: Path) -> Optional[str]:
        try:
            home = Path.home().resolve()
            if p.resolve() == home:
                return "home"
            name = (p.name or "").lower()
            icon_map = {
                "desktop": "desktop",
                "documents": "file_text",
                "downloads": "download",
                "music": "music",
                "pictures": "image",
                "videos": "video",
                "trash": "trash",
            }
            return icon_map.get(name, "folder")
        except Exception:
            return "folder"

    def _rebuild_pills(self):
        # Clear existing pills
        while self.pills_layout.count():
            item = self.pills_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        # Build segments list from the appropriate start to current path.
        # If the current location is inside (or at) the user's home directory,
        # begin the chain at "Home" instead of the filesystem root. This avoids
        # showing the intermediate "/home" folder as a separate "home" pill
        # right next to the translated "Home" pill, which looks like a
        # duplicate "home / Home".
        home = Path.home().resolve()
        try:
            current_resolved = self._current_path.resolve()
        except Exception:
            current_resolved = self._current_path

        if current_resolved == home or home in current_resolved.parents:
            start_segment = home
        else:
            start_segment = Path("/").resolve()

        segments = []
        curr = current_resolved
        visited = set()
        while curr and curr not in visited:
            visited.add(curr)
            segments.append(curr)
            if curr == start_segment:
                break
            parent = curr.parent
            if parent == curr:
                break
            curr = parent
        segments.reverse()

        accent_color = self._palette.accent if self._palette else "#38bdf8"
        text_color = self._palette.text_primary if self._palette else "#f8fafc"

        for i, segment in enumerate(segments):
            is_last = (i == len(segments) - 1)
            display_name = self._get_display_name_for_path(segment)
            icon_name = self._get_icon_for_path(segment)

            btn = QPushButton(self.pills_widget)
            btn.setObjectName("breadcrumbPill")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setText(f" {display_name}")
            btn.setToolTip(str(segment))

            if icon_name:
                icon_col = accent_color if is_last else text_color
                btn.setIcon(SvgIconHelper.icon(icon_name, icon_col, 14))
                btn.setIconSize(QSize(14, 14))

            # Store path in button and connect click
            target_p = segment
            btn.clicked.connect(lambda checked=False, p=target_p: self._on_pill_clicked(p))
            self.pills_layout.addWidget(btn)

            # Chevron separator (if not last)
            if not is_last:
                sep = QLabel(self.pills_widget)
                sep.setObjectName("breadcrumbSep")
                sep.setFixedSize(14, 14)
                sep_color = "rgba(255,255,255,0.3)" if (self._palette and self._palette.is_dark) else "rgba(0,0,0,0.3)"
                sep.setPixmap(SvgIconHelper.pixmap("chevron_right", sep_color, 10))
                sep.setAlignment(Qt.AlignCenter)
                self.pills_layout.addWidget(sep)

        self.pills_layout.addStretch(1)

    def _on_pill_clicked(self, path: Path):
        self.set_path(path)
        self.path_selected.emit(path)

    def start_editing(self):
        """Swaps segment pills for the editable text input."""
        if self._is_editing:
            return
        self._is_editing = True
        self.pills_widget.hide()
        self.path_input.setText(str(self._current_path))
        self.path_input.show()
        self.path_input.setFocus()
        self.path_input.selectAll()

    def stop_editing(self):
        """Restores segment pills."""
        if not self._is_editing:
            return
        self._is_editing = False
        self.path_input.hide()
        self.pills_widget.show()

    def _on_input_return(self):
        txt = self.path_input.text().strip()
        if not txt:
            self.stop_editing()
            return
        cand = Path(txt).expanduser().resolve()
        self.stop_editing()
        if cand.exists():
            self.set_path(cand)
            self.path_selected.emit(cand)
            self.path_edited.emit(str(cand))
        else:
            self.set_path(self._current_path)

    def mouseDoubleClickEvent(self, event):
        self.start_editing()
        event.accept()

    def mousePressEvent(self, event):
        child = self.childAt(event.pos())
        if child is None or child == self.pills_widget or child == self:
            self.start_editing()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_L:
            self.start_editing()
            event.accept()
            return
        super().keyPressEvent(event)


    def update_theme(self, theme=None):
        """Compatibility helper to apply active theme or VitrePalette."""
        if isinstance(theme, VitrePalette):
            self.apply_palette(theme)
        else:
            self.apply_palette(VitreTheme.current())

    def apply_palette(self, palette: VitrePalette):
        """Applies dynamic theme styling to pills and input."""
        self._palette = palette
        is_dark = palette.is_dark if hasattr(palette, "is_dark") else True

        bg = "rgba(255, 255, 255, 0.04)" if is_dark else "rgba(0, 0, 0, 0.03)"
        border = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"
        pill_hover = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)"
        text_primary = palette.text_primary if palette else ("#ffffff" if is_dark else "#0f172a")
        accent = palette.accent if palette else "#38bdf8"

        self.setStyleSheet(f"""
            QFrame#vitreBreadcrumbBar {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            QPushButton#breadcrumbPill {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 3px 8px;
                font-size: 13px;
                font-weight: 500;
                color: {text_primary};
            }}
            QPushButton#breadcrumbPill:hover {{
                background: {pill_hover};
                color: {accent};
            }}
            QPushButton#breadcrumbPill:pressed {{
                background: {accent};
                color: #ffffff;
            }}
            QLineEdit#vitrePathInput {{
                background: transparent;
                border: none;
                padding: 2px 8px;
                font-size: 13px;
                font-weight: 500;
                color: {text_primary};
            }}
        """)
        self._rebuild_pills()


# Aliases
BreadcrumbBar = VitreBreadcrumbBar

__all__ = ["VitreBreadcrumbBar", "BreadcrumbBar", "PathLineEdit"]
