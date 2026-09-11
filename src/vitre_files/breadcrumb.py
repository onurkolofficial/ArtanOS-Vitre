"""
Vitre Files - Breadcrumb Navigation & Path Editor
Interactive breadcrumb buttons with quick toggle to editable path line (Ctrl+L).
"""

import os
from pathlib import Path
from typing import Optional, List, Tuple

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QLineEdit, QFrame,
    QCompleter, QFileSystemModel, QApplication
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QRect, QEvent
from PySide6.QtGui import QKeyEvent, QIcon

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_files.file_model import get_standard_folder_display_name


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


class BreadcrumbBar(QFrame):
    """
    Combined breadcrumb pill bar and editable path input widget.
    """
    path_selected = Signal(Path)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("breadcrumbBar")
        self.setFixedHeight(34)

        self._current_path: Path = Path.home()
        self._is_editing: bool = False
        self._filter_installed: bool = False

        self._init_ui()
        self.update_theme(self.theme)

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
        self.path_input.setObjectName("pathInput")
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

    @property
    def current_path(self) -> Path:
        return self._current_path

    def set_path(self, path: Path):
        self._current_path = path.resolve()
        self.path_input.setText(str(self._current_path))
        self._rebuild_breadcrumbs()

    def _rebuild_breadcrumbs(self):
        # Clear existing breadcrumbs
        while self.pills_layout.count():
            item = self.pills_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Build parts
        parts: List[Tuple[str, Path]] = []
        curr = self._current_path

        # If in home, show Home icon
        home = Path.home()
        is_in_home = False
        try:
            rel = curr.relative_to(home)
            is_in_home = True
        except ValueError:
            is_in_home = False

        # Check if trash
        trash_files = Path(os.path.expanduser("~/.local/share/Trash/files")).resolve()
        trash_dir = Path(os.path.expanduser("~/.local/share/Trash")).resolve()

        if curr in (trash_files, trash_dir):
            parts.append((_("Trash"), curr))
        elif is_in_home:
            # Build home-relative path
            sub_parts = rel.parts
            cum_path = home
            parts.append((_("Home"), home))
            for sp in sub_parts:
                cum_path = cum_path / sp
                parts.append((get_standard_folder_display_name(cum_path, sp), cum_path))
        else:
            # System root path
            cum_path = Path(curr.anchor)
            parts.append((curr.anchor, cum_path))
            for sp in curr.parts[1:]:
                cum_path = cum_path / sp
                parts.append((get_standard_folder_display_name(cum_path, sp), cum_path))

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        sep_col = "#64748b" if is_light else "rgba(255, 255, 255, 0.40)"

        for i, (label, target_path) in enumerate(parts):
            if i > 0:
                sep = QLabel("›")
                sep.setStyleSheet(f"color: {sep_col}; font-size: 13px; font-weight: 700; background: transparent; padding: 0 1px;")
                self.pills_layout.addWidget(sep)

            btn = QPushButton(f" {label} ")
            btn.setObjectName("breadcrumbPill")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(str(target_path))
            
            # If home, add home icon
            if i == 0 and is_in_home:
                btn.setIcon(SvgIconHelper.fixed_icon("home", "#38bdf8" if mode == "dark" else "#0284c7", 12))
                btn.setIconSize(QSize(12, 12))

            # Is active current dir
            is_last = (i == len(parts) - 1)
            btn.setProperty("is_last", is_last)
            btn.clicked.connect(lambda checked=False, p=target_path: self._on_pill_clicked(p))
            self.pills_layout.addWidget(btn)

        self.pills_layout.addStretch(1)

    def _on_pill_clicked(self, path: Path):
        if path != self._current_path:
            self.path_selected.emit(path)

    def retranslate_ui(self):
        """Retranslates breadcrumb labels when locale changes."""
        self._rebuild_breadcrumbs()

    def _install_event_filter(self):
        if not self._filter_installed:
            app = QApplication.instance()
            if app:
                app.installEventFilter(self)
                self._filter_installed = True

    def _remove_event_filter(self):
        if self._filter_installed:
            app = QApplication.instance()
            if app:
                try:
                    app.removeEventFilter(self)
                except Exception:
                    pass
            self._filter_installed = False

    def start_editing(self):
        if self._is_editing:
            return
        self._is_editing = True
        self.pills_widget.hide()
        self.path_input.setText(str(self._current_path))
        self.path_input.show()
        self.path_input.setFocus()
        self.path_input.selectAll()
        self._install_event_filter()

    def stop_editing(self):
        if not self._is_editing:
            return
        self._is_editing = False
        self._remove_event_filter()
        self.path_input.setText(str(self._current_path))
        # Clear focus from path_input and the window so Qt does not auto-advance
        # focus to the next focusable widget (e.g. search_input) when path_input is hidden
        if self.path_input.hasFocus():
            self.path_input.clearFocus()
            win = self.window()
            if win:
                win.clearFocus()
        self.path_input.hide()
        self.pills_widget.show()

    def eventFilter(self, watched, event):
        if self._is_editing and event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            pos = None
            if hasattr(event, "globalPosition"):
                pos = event.globalPosition().toPoint()
            elif hasattr(event, "globalPos"):
                pos = event.globalPos()

            if pos is not None:
                # If click is inside BreadcrumbBar itself, continue editing
                if self.isVisible():
                    bar_rect = QRect(self.mapToGlobal(QPoint(0, 0)), self.size())
                    if bar_rect.contains(pos):
                        return super().eventFilter(watched, event)

                # If click is inside completer popup, continue editing
                c = self.path_input.completer()
                if c and c.popup() and c.popup().isVisible():
                    popup = c.popup()
                    pop_rect = QRect(popup.mapToGlobal(QPoint(0, 0)), popup.size())
                    if pop_rect.contains(pos):
                        return super().eventFilter(watched, event)

            # Click was outside breadcrumb bar and outside completer popup -> revert
            self.stop_editing()

        return super().eventFilter(watched, event)

    def hideEvent(self, event):
        self.stop_editing()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.stop_editing()
        super().closeEvent(event)

    def _on_input_return(self):
        text = self.path_input.text().strip()
        p = Path(os.path.expanduser(text)).resolve()
        if p.exists() and p.is_dir():
            self.stop_editing()
            self.path_selected.emit(p)
        else:
            self.stop_editing()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._is_editing:
            # Click on empty area starts editing
            self.start_editing()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape and self._is_editing:
            self.stop_editing()
            event.accept()
            return
        super().keyPressEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg_col = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        border_col = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.10)"
        pill_col = "#0f172a" if is_light else "#e2e8f0"
        pill_hover = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"

        self.setStyleSheet(f"""
            QFrame#breadcrumbBar {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 7px;
            }}
            QPushButton#breadcrumbPill {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 5px;
                padding: 2px 6px;
                font-size: 12px;
                font-weight: 500;
                color: {pill_col};
            }}
            QPushButton#breadcrumbPill:hover {{
                background: {pill_hover};
                border-color: {border_col};
            }}
            QPushButton#breadcrumbPill[is_last="true"] {{
                font-weight: 700;
            }}
            QLineEdit#pathInput {{
                background: transparent;
                border: none;
                padding: 2px 6px;
                font-size: 12.5px;
                color: {pill_col};
                placeholder-text-color: {"#475569" if is_light else "rgba(255, 255, 255, 0.45)"};
            }}
        """)
        self._rebuild_breadcrumbs()
