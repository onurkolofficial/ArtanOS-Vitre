"""
Vitre Files - Breadcrumb Navigation & Path Editor
Interactive breadcrumb buttons with quick toggle to editable path line (Ctrl+L).
"""

import os
from pathlib import Path
from typing import Optional, List, Tuple

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QLineEdit, QFrame,
    QCompleter, QFileSystemModel
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QKeyEvent, QIcon

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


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
        self.path_input = QLineEdit(self)
        self.path_input.setObjectName("pathInput")
        self.path_input.hide()
        self.path_input.returnPressed.connect(self._on_input_return)
        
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

        if is_in_home:
            # Build home-relative path
            sub_parts = rel.parts
            cum_path = home
            parts.append((_("Home"), home))
            for sp in sub_parts:
                cum_path = cum_path / sp
                parts.append((sp, cum_path))
        else:
            # System root path
            cum_path = Path(curr.anchor)
            parts.append((curr.anchor, cum_path))
            for sp in curr.parts[1:]:
                cum_path = cum_path / sp
                parts.append((sp, cum_path))

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        sep_col = "rgba(15, 23, 42, 0.40)" if is_light else "rgba(255, 255, 255, 0.40)"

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
                btn.setIcon(SvgIconHelper.icon("home", "#38bdf8" if mode == "dark" else "#0284c7", 12))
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

    def start_editing(self):
        self._is_editing = True
        self.pills_widget.hide()
        self.path_input.setText(str(self._current_path))
        self.path_input.show()
        self.path_input.setFocus()
        self.path_input.selectAll()

    def stop_editing(self):
        self._is_editing = False
        self.path_input.hide()
        self.pills_widget.show()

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
            }}
        """)
        self._rebuild_breadcrumbs()
