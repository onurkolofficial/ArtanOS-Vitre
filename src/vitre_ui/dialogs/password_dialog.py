# -*- coding: utf-8 -*-
"""
Vitre UI - VitrePasswordDialog
Modern frosted-glass acrylic password input dialog with visibility toggle.
Features:
  - Frosted acrylic backdrop with modal lock
  - Masked password input field with show/hide eye toggle button
  - Standardized VitreButton controls for Cancel and OK
  - Classmethod `getPassword(parent, title, message)` drop-in API
"""

from typing import Optional, Tuple
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QDialog
)
from PySide6.QtCore import Qt, QTimer

from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.controls.input import VitreInput
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _


class VitrePasswordDialog(VitreDialog):
    """
    Modern frosted-glass password prompt dialog for Artan Linux native apps.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "",
        message: str = "",
        placeholder: str = "",
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        dlg_title = title if title else _("Password Required")
        super().__init__(
            title=dlg_title,
            icon_name="lock",
            parent=parent,
            modal=True,
            theme=theme,
            id=id,
            **kwargs,
        )

        self.setMinimumWidth(380)
        self.setMaximumWidth(480)

        self.content_layout.setContentsMargins(20, 16, 20, 20)
        self.content_layout.setSpacing(14)

        if message:
            self.msg_label = QLabel(message, self)
            self.msg_label.setWordWrap(True)
            self.msg_label.setStyleSheet("color: #e2e8f0; font-size: 13px;")
            self.content_layout.addWidget(self.msg_label)

        # Password input + Eye toggle
        pw_box = QHBoxLayout()
        pw_box.setSpacing(6)

        self.pass_edit = QLineEdit(self)
        self.pass_edit.setFixedHeight(34)
        self.pass_edit.setEchoMode(QLineEdit.Password)
        self.pass_edit.setPlaceholderText(placeholder or _("Enter password..."))
        self.pass_edit.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 7px;
                padding: 6px 12px;
                color: #e2e8f0;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
                background: rgba(255, 255, 255, 0.09);
            }
        """)
        self.pass_edit.returnPressed.connect(self.accept)
        pw_box.addWidget(self.pass_edit, 1)

        self.toggle_btn = QPushButton(self)
        self.toggle_btn.setFixedSize(34, 34)
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.setToolTip(_("Show / Hide password"))
        self.toggle_btn.setIcon(SvgIconHelper.icon("eye", color="#94a3b8"))
        self.toggle_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 7px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
                border-color: #38bdf8;
            }
        """)
        self.toggle_btn.clicked.connect(self._toggle_echo)
        pw_box.addWidget(self.toggle_btn)
        self.content_layout.addLayout(pw_box)

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)

        self.cancel_btn = VitreButton(_("Cancel"), variant="default", size="small", parent=self)
        self.cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_btn)

        self.ok_btn = VitreButton(_("OK"), variant="accent", size="small", parent=self)
        self.ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.ok_btn)

        self.content_layout.addLayout(btn_row)
        QTimer.singleShot(60, self.pass_edit.setFocus)

    def _toggle_echo(self):
        if self.pass_edit.echoMode() == QLineEdit.Password:
            self.pass_edit.setEchoMode(QLineEdit.Normal)
        else:
            self.pass_edit.setEchoMode(QLineEdit.Password)

    @property
    def password(self) -> str:
        return self.pass_edit.text()

    @classmethod
    def getPassword(cls, parent: Optional[QWidget], title: str, message: str) -> Tuple[str, bool]:
        dlg = cls(parent=parent, title=title, message=message)
        if dlg.exec() == QDialog.Accepted:
            return dlg.password, True
        return "", False


__all__ = ["VitrePasswordDialog"]

