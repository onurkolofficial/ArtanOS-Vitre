"""
Vitre Files - Dialogs
File properties, new folder, and rename dialogs.
"""

import os
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QFrame, QGridLayout, QWidget
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_files.file_model import FileInfo


class FilePropertiesDialog(QDialog):
    """
    Detailed file / folder properties information dialog.
    """
    def __init__(self, file_info: FileInfo, theme=None, parent=None):
        super().__init__(parent)
        self.file_info = file_info
        self.theme = theme
        self.setWindowTitle(f"{file_info.name} - {_('Properties')}")
        self.setFixedSize(380, 420)
        self.setWindowFlags(self.windowFlags() | Qt.Dialog)

        self._init_ui()
        self._apply_style()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header with Icon and Name
        header = QHBoxLayout()
        header.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setPixmap(SvgIconHelper.pixmap(self.file_info.icon_name, "#38bdf8", 44))
        header.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_name = QLabel(self.file_info.name)
        lbl_name.setObjectName("propTitle")
        lbl_name.setWordWrap(True)
        title_col.addWidget(lbl_name)

        lbl_type = QLabel(self.file_info.file_type)
        lbl_type.setObjectName("propSub")
        title_col.addWidget(lbl_type)
        header.addLayout(title_col, 1)

        layout.addLayout(header)

        # Separator line
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setObjectName("propLine")
        layout.addWidget(line)

        # Grid Details
        grid = QGridLayout()
        grid.setSpacing(10)
        grid.setColumnStretch(1, 1)

        row = 0
        def add_prop(label_text: str, val_text: str):
            nonlocal row
            l = QLabel(label_text)
            l.setObjectName("propLabel")
            v = QLabel(val_text)
            v.setObjectName("propValue")
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(l, row, 0, Qt.AlignTop)
            grid.addWidget(v, row, 1, Qt.AlignTop)
            row += 1

        add_prop(_("Location:"), str(self.file_info.path.parent))
        add_prop(_("Size:"), f"{self.file_info.size_str} ({self.file_info.size_bytes:,} bytes)")
        
        if self.file_info.is_dir:
            try:
                sub_count = len(list(self.file_info.path.iterdir()))
                add_prop(_("Contents:"), f"{sub_count} {_('items')}")
            except Exception:
                pass

        add_prop(_("Modified:"), self.file_info.modified_str)
        add_prop(_("Permissions:"), self.file_info.permissions)
        add_prop(_("MIME Type:"), self.file_info.mime_type)

        layout.addLayout(grid)
        layout.addStretch(1)

        # Close Button
        btn_close = QPushButton(_("Close"))
        btn_close.setObjectName("propCloseBtn")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setFixedHeight(34)
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)

    def _apply_style(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg = "#f8fafc" if is_light else "#0f172a"
        text = "#0f172a" if is_light else "#ffffff"
        text_muted = "#64748b" if is_light else "#94a3b8"
        border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"

        self.setStyleSheet(f"""
            QDialog {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 12px;
            }}
            QLabel#propTitle {{
                font-size: 15px;
                font-weight: 700;
                color: {text};
            }}
            QLabel#propSub {{
                font-size: 12px;
                color: {text_muted};
            }}
            QFrame#propLine {{
                background: {border};
                max-height: 1px;
                border: none;
            }}
            QLabel#propLabel {{
                font-size: 12.5px;
                font-weight: 600;
                color: {text_muted};
            }}
            QLabel#propValue {{
                font-size: 12.5px;
                color: {text};
            }}
            QPushButton#propCloseBtn {{
                background: {btn_bg};
                border: 1px solid {border};
                border-radius: 7px;
                color: {text};
                font-weight: 600;
                font-size: 13px;
            }}
            QPushButton#propCloseBtn:hover {{
                background: rgba(56, 189, 248, 0.25);
                border-color: #38bdf8;
            }}
        """)


class NewItemDialog(QDialog):
    """
    Dialog for creating a new folder or file.
    """
    def __init__(self, title: str, prompt: str, default_name: str, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setWindowTitle(title)
        self.setFixedSize(340, 160)
        self.setWindowFlags(self.windowFlags() | Qt.Dialog)

        self._init_ui(prompt, default_name)
        self._apply_style()

    def _init_ui(self, prompt: str, default_name: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        lbl = QLabel(prompt)
        lbl.setObjectName("inputPrompt")
        layout.addWidget(lbl)

        self.input_field = QLineEdit(default_name)
        self.input_field.setObjectName("inputField")
        self.input_field.selectAll()
        self.input_field.returnPressed.connect(self.accept)
        layout.addWidget(self.input_field)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(8)

        btn_cancel = QPushButton(_("Cancel"))
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_ok = QPushButton(_("Create"))
        btn_ok.setObjectName("btnOk")
        btn_ok.clicked.connect(self.accept)
        btn_box.addWidget(btn_ok)

        layout.addLayout(btn_box)

    def get_text(self) -> str:
        return self.input_field.text().strip()

    def _apply_style(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg = "#f8fafc" if is_light else "#0f172a"
        text = "#0f172a" if is_light else "#ffffff"
        border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"

        self.setStyleSheet(f"""
            QDialog {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 10px;
            }}
            QLabel#inputPrompt {{
                font-size: 13px;
                font-weight: 600;
                color: {text};
            }}
            QLineEdit#inputField {{
                background: rgba(0, 0, 0, 0.05) if {str(is_light).lower()} else rgba(255, 255, 255, 0.06);
                border: 1px solid {border};
                border-radius: 6px;
                padding: 6px 10px;
                color: {text};
                font-size: 13px;
            }}
            QLineEdit#inputField:focus {{
                border-color: #38bdf8;
            }}
            QPushButton {{
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12.5px;
                border: 1px solid {border};
                color: {text};
            }}
            QPushButton#btnOk {{
                background: #0284c7 if {str(is_light).lower()} else #38bdf8;
                color: #ffffff;
                font-weight: 600;
                border: none;
            }}
        """)
