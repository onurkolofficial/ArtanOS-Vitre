# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Drag & Drop Target Zone
Interactive landing area for dragging and dropping .deb files or selecting via file picker.
"""

from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QFileDialog
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent, QPainter, QColor, QPen

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


class DebDropZone(QFrame):
    """
    Drop zone widget with glassmorphism styling and drag-over visual feedback.
    """
    package_selected = Signal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._drag_over = False
        self._init_ui()

    def _init_ui(self):
        self.setObjectName("debDropZone")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(18)

        # 1. Circular Icon Container
        self.icon_frame = QFrame(self)
        self.icon_frame.setFixedSize(96, 96)
        self.icon_frame.setObjectName("dropIconFrame")
        icon_layout = QVBoxLayout(self.icon_frame)
        icon_layout.setAlignment(Qt.AlignCenter)
        icon_layout.setContentsMargins(0, 0, 0, 0)

        self.icon_lbl = QLabel(self.icon_frame)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("package", color="#38bdf8", size=48))
        icon_layout.addWidget(self.icon_lbl)
        layout.addWidget(self.icon_frame, 0, Qt.AlignCenter)

        # 2. Main Prompt
        self.title_lbl = QLabel(_("Drop a .deb package here"), self)
        self.title_lbl.setAlignment(Qt.AlignCenter)
        self.title_lbl.setStyleSheet("""
            QLabel {
                font-size: 20px;
                font-weight: 700;
                color: #f8fafc;
                background: transparent;
            }
        """)
        layout.addWidget(self.title_lbl)

        # 3. Subtitle
        self.subtitle_lbl = QLabel(_("or click the button below to browse your computer"), self)
        self.subtitle_lbl.setAlignment(Qt.AlignCenter)
        self.subtitle_lbl.setStyleSheet("""
            QLabel {
                font-size: 13px;
                color: #94a3b8;
                background: transparent;
            }
        """)
        layout.addWidget(self.subtitle_lbl)

        # 4. Action Button
        layout.addSpacing(6)
        self.browse_btn = QPushButton(_("Choose .deb File"), self)
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.setFixedHeight(42)
        self.browse_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                color: #ffffff;
                font-size: 14px;
                font-weight: 600;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 10px;
                padding: 0 24px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
                border: 1px solid rgba(255, 255, 255, 0.25);
            }
            QPushButton:pressed {
                background: #0284c7;
            }
        """)
        self.browse_btn.clicked.connect(self._on_browse_clicked)
        layout.addWidget(self.browse_btn, 0, Qt.AlignCenter)

        self._update_styles()

    def retranslate_ui(self):
        self.title_lbl.setText(_("Drop a .deb package here"))
        self.subtitle_lbl.setText(_("or click the button below to browse your computer"))
        self.browse_btn.setText(_("Choose .deb File"))

    def _update_styles(self):
        border_color = "#38bdf8" if self._drag_over else "rgba(255, 255, 255, 0.12)"
        bg_color = "rgba(56, 189, 248, 0.08)" if self._drag_over else "rgba(15, 23, 42, 0.45)"
        self.setStyleSheet(f"""
            QFrame#debDropZone {{
                background: {bg_color};
                border: 2px dashed {border_color};
                border-radius: 16px;
            }}
            QFrame#dropIconFrame {{
                background: rgba(56, 189, 248, 0.12);
                border: 1px solid rgba(56, 189, 248, 0.25);
                border-radius: 48px;
            }}
        """)

    def _on_browse_clicked(self):
        title = _("Select Debian Package")
        directory = str(Path.home() / "Downloads")
        filter_str = _("Debian Packages (*.deb);;All Files (*)")
        file_path = ""
        try:
            from src.vitre_shell.qvitre.dialog import QVitreFileDialog
            file_path, _filter = QVitreFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        except Exception:
            file_path, _filter = QFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        if file_path:
            self.package_selected.emit(Path(file_path))

    def dragEnterEvent(self, event: QDragEnterEvent):
        if self._has_deb_mime(event):
            event.acceptProposedAction()
            self._drag_over = True
            self._update_styles()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self._drag_over = False
        self._update_styles()

    def dropEvent(self, event: QDropEvent):
        self._drag_over = False
        self._update_styles()
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.suffix.lower() == ".deb" and p.is_file():
                event.acceptProposedAction()
                self.package_selected.emit(p)
                return
        event.ignore()

    def _has_deb_mime(self, event: QDragEnterEvent) -> bool:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".deb"):
                    return True
        return False
