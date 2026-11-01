# -*- coding: utf-8 -*-
"""
Vitre UI - VitreProgressDialog
Modern frosted-glass modal progress and task monitoring dialog for Artan Linux native apps.
Features:
  - Acrylic frosted-glass backdrop with modal lock
  - Smooth integrated VitreProgressBar
  - Live file/item status label with automatic ellipsis truncation
  - Items count & percentage sub-label
  - Optional Cancel button emitting `cancelled` signal
  - Drop-in replacement for QProgressDialog and custom task windows
"""

from typing import Optional, Callable
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QApplication
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont, QFontMetrics

from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.controls.progressbar import VitreProgressBar
from src.vitre_ui.controls.button import VitreButton
from src.vitre_shell.core.i18n import _


class VitreProgressDialog(VitreDialog):
    """
    Modern theme-reactive frosted glass progress dialog.
    """
    cancelled = Signal()

    def __init__(
        self,
        title: str = "",
        message: str = "",
        icon_name: str = "package",
        cancellable: bool = True,
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        dlg_title = title if title else _("Progress")
        super().__init__(
            title=dlg_title,
            icon_name=icon_name,
            parent=parent,
            modal=True,
            theme=theme,
            id=id,
            **kwargs,
        )
        self._is_cancelled = False
        self._cancellable = cancellable
        self._auto_close = False

        self.setMinimumWidth(420)
        self.setMaximumWidth(540)

        self.content_layout.setContentsMargins(20, 16, 20, 20)
        self.content_layout.setSpacing(12)

        # 1. Operation Message / Main Label
        self.msg_label = QLabel(message or _("Please wait..."), self)
        self.msg_label.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: 600;")
        self.msg_label.setWordWrap(True)
        self.content_layout.addWidget(self.msg_label)

        # 2. Detailed Item / File Path Label (Elided)
        self.detail_label = QLabel("", self)
        self.detail_label.setStyleSheet("color: #94a3b8; font-size: 11.5px;")
        self.content_layout.addWidget(self.detail_label)

        # 3. VitreProgressBar
        self.progress_bar = VitreProgressBar(self, size="normal")
        self.content_layout.addWidget(self.progress_bar)

        # 4. Stats Row (Items count + Percentage)
        stats_row = QHBoxLayout()
        stats_row.setSpacing(8)

        self.stats_label = QLabel("", self)
        self.stats_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        stats_row.addWidget(self.stats_label)
        stats_row.addStretch(1)

        self.percent_label = QLabel("0%", self)
        self.percent_label.setStyleSheet("color: #38bdf8; font-size: 11.5px; font-weight: 700;")
        stats_row.addWidget(self.percent_label)
        self.content_layout.addLayout(stats_row)

        # 5. Bottom Buttons (Cancel)
        self.btn_row = QHBoxLayout()
        self.btn_row.addStretch(1)

        self.cancel_btn = VitreButton(_("Cancel"), variant="default", size="small", parent=self)
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.cancel_btn.setVisible(cancellable)
        self.btn_row.addWidget(self.cancel_btn)
        self.content_layout.addLayout(self.btn_row)

    def set_status(self, text: str):
        """Sets the secondary detailed status label (e.g. current file name)."""
        fm = self.detail_label.fontMetrics()
        elided = fm.elidedText(text, Qt.ElideMiddle, max(200, self.width() - 60))
        self.detail_label.setText(elided)

    def set_message(self, message: str):
        """Sets the primary operation title label."""
        self.msg_label.setText(message)

    def set_progress(
        self,
        value: int,
        maximum: int = 100,
        status_text: str = "",
        stats_text: str = ""
    ):
        """Updates progress value, maximum, and labels."""
        self.progress_bar.setRange(0, maximum)
        self.progress_bar.setValue(value)

        if maximum > 0:
            pct = int((value / maximum) * 100)
            self.percent_label.setText(f"{pct}%")
        else:
            self.percent_label.setText("")

        if status_text:
            self.set_status(status_text)
        if stats_text:
            self.stats_label.setText(stats_text)

        QApplication.processEvents()

    def set_cancellable(self, cancellable: bool):
        self._cancellable = cancellable
        self.cancel_btn.setVisible(cancellable)

    def is_cancelled(self) -> bool:
        return self._is_cancelled

    def _on_cancel(self):
        self._is_cancelled = True
        self.cancelled.emit()
        self.reject()


__all__ = ["VitreProgressDialog"]

