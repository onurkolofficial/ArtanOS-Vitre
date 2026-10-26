# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Drag & Drop Target View (DebDropZoneView)
Interactive landing area for dropping .deb files or browsing packages,
with glassmorphism visual feedback and recent package quick access.
"""

from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QFileDialog, QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent, QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreBadge, VitreFileDialog, SvgIconHelper
)
from src.vitre_debinstaller.data.storage.installer_storage import deb_installer_storage


class DebDropZoneView(QWidget):
    """
    Drop zone view styled with Vitre UI design tokens and drag-over glow effects.
    """
    package_selected = Signal(Path)

    def __init__(self, storage=None, parent=None):
        super().__init__(parent)
        self.storage = storage or deb_installer_storage
        self._drag_over = False
        self._init_ui()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(28, 24, 28, 24)
        root_layout.setSpacing(18)
        root_layout.setAlignment(Qt.AlignCenter)

        # -------------------------------------------------------------
        # 1. Main Drop Zone Card
        # -------------------------------------------------------------
        self.drop_card = QFrame(self)
        self.drop_card.setObjectName("debDropCard")
        self.drop_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.drop_card.setMinimumHeight(280)
        self.drop_card.setMaximumWidth(680)

        card_layout = QVBoxLayout(self.drop_card)
        card_layout.setAlignment(Qt.AlignCenter)
        card_layout.setContentsMargins(36, 36, 36, 36)
        card_layout.setSpacing(16)

        # Circular Icon Frame
        self.icon_frame = QFrame(self.drop_card)
        self.icon_frame.setFixedSize(88, 88)
        self.icon_frame.setObjectName("dropIconContainer")
        icon_box = QVBoxLayout(self.icon_frame)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setContentsMargins(0, 0, 0, 0)

        self.icon_lbl = QLabel(self.icon_frame)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("package", color="#38bdf8", size=44))
        icon_box.addWidget(self.icon_lbl)
        card_layout.addWidget(self.icon_frame, 0, Qt.AlignCenter)

        # Main Title
        self.title_lbl = QLabel(_("Drop a .deb package here"), self.drop_card)
        self.title_lbl.setAlignment(Qt.AlignCenter)
        self.title_lbl.setStyleSheet("""
            font-size: 20px;
            font-weight: 700;
            color: #f8fafc;
            background: transparent;
        """)
        card_layout.addWidget(self.title_lbl)

        # Subtitle
        self.subtitle_lbl = QLabel(_("or click the button below to browse your computer"), self.drop_card)
        self.subtitle_lbl.setAlignment(Qt.AlignCenter)
        self.subtitle_lbl.setStyleSheet("""
            font-size: 13px;
            color: #94a3b8;
            background: transparent;
        """)
        card_layout.addWidget(self.subtitle_lbl)

        # Primary Browse Action Button
        card_layout.addSpacing(6)
        self.browse_btn = VitreButton(
            text=_("Choose .deb File"),
            icon="folder",
            variant="primary",
            size="large",
            parent=self.drop_card
        )
        self.browse_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.browse_btn.clicked.connect(self._on_browse_clicked)
        card_layout.addWidget(self.browse_btn, 0, Qt.AlignCenter)

        root_layout.addWidget(self.drop_card, 0, Qt.AlignCenter)

        # -------------------------------------------------------------
        # 2. Recent Packages Section (Optional quick access)
        # -------------------------------------------------------------
        self.recent_container = QWidget(self)
        self.recent_container.setMaximumWidth(680)
        recent_layout = QVBoxLayout(self.recent_container)
        recent_layout.setContentsMargins(0, 8, 0, 0)
        recent_layout.setSpacing(8)

        recent_header = QHBoxLayout()
        self.recent_title_lbl = QLabel(_("Recent Packages"), self.recent_container)
        self.recent_title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #94a3b8; text-transform: uppercase;")
        recent_header.addWidget(self.recent_title_lbl)
        recent_header.addStretch()

        self.clear_recent_btn = VitreButton(
            text=_("Clear"),
            variant="ghost",
            size="small",
            parent=self.recent_container
        )
        self.clear_recent_btn.clicked.connect(self._on_clear_recent)
        recent_header.addWidget(self.clear_recent_btn)
        recent_layout.addLayout(recent_header)

        self.recent_list_layout = QVBoxLayout()
        self.recent_list_layout.setSpacing(6)
        recent_layout.addLayout(self.recent_list_layout)

        root_layout.addWidget(self.recent_container, 0, Qt.AlignCenter)

        self._update_card_styles()
        self.refresh_recent_packages()

    def _update_card_styles(self):
        border_color = "#38bdf8" if self._drag_over else "rgba(255, 255, 255, 0.12)"
        bg_color = "rgba(56, 189, 248, 0.08)" if self._drag_over else "rgba(15, 23, 42, 0.45)"
        self.drop_card.setStyleSheet(f"""
            QFrame#debDropCard {{
                background: {bg_color};
                border: 2px dashed {border_color};
                border-radius: 16px;
            }}
            QFrame#dropIconContainer {{
                background: rgba(56, 189, 248, 0.12);
                border: 1px solid rgba(56, 189, 248, 0.25);
                border-radius: 44px;
            }}
        """)

    def refresh_recent_packages(self):
        """Rebuilds the list of recently opened deb packages."""
        # Clear existing items
        while self.recent_list_layout.count():
            item = self.recent_list_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        recent_paths = self.storage.get("recent_packages", [])
        valid_items = []
        for p_str in recent_paths:
            p = Path(p_str)
            if p.exists() and p.is_file():
                valid_items.append(p)
            if len(valid_items) >= 3:
                break

        if not valid_items:
            self.recent_container.hide()
            return

        self.recent_container.show()
        for path in valid_items:
            btn = VitreButton(
                text=path.name,
                icon="package",
                variant="secondary",
                size="medium",
                parent=self.recent_container
            )
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setToolTip(str(path))
            btn.clicked.connect(lambda checked=False, p=path: self.package_selected.emit(p))
            self.recent_list_layout.addWidget(btn)

    def _on_clear_recent(self):
        self.storage.clear_recent_packages()
        self.refresh_recent_packages()

    def retranslate_ui(self):
        self.title_lbl.setText(_("Drop a .deb package here"))
        self.subtitle_lbl.setText(_("or click the button below to browse your computer"))
        self.browse_btn.setText(_("Choose .deb File"))
        self.recent_title_lbl.setText(_("Recent Packages"))
        self.clear_recent_btn.setText(_("Clear"))

    def _on_browse_clicked(self):
        title = _("Select Debian Package")
        directory = str(Path.home() / "Downloads")
        filter_str = _("Debian Packages (*.deb);;All Files (*)")
        file_path = ""
        try:
            file_path, selected_filter = VitreFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        except Exception:
            file_path, selected_filter = QFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        if file_path:
            self.package_selected.emit(Path(file_path))

    # Drag and Drop handlers
    def dragEnterEvent(self, event: QDragEnterEvent):
        if self._has_deb_mime(event):
            event.acceptProposedAction()
            self._drag_over = True
            self._update_card_styles()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self._drag_over = False
        self._update_card_styles()

    def dropEvent(self, event: QDropEvent):
        self._drag_over = False
        self._update_card_styles()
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
