# -*- coding: utf-8 -*-
"""
Vitre UI - NewItemDialog (VitreNewItemDialog)
Modern frosted glass dialog for creating new files or folders in Artan Linux.
"""

from typing import Optional, Tuple
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.controls.input import VitreInput
from src.vitre_ui.core.theme import VitreTheme, VitrePalette


class NewItemDialog(VitreDialog):
    """
    Modern frosted glass modal dialog for naming newly created files or folders.
    """
    def __init__(
        self,
        title: str = "",
        prompt: str = "",
        default_name: str = "",
        item_type: str = "folder",
        theme=None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs
    ):
        dlg_title = title or (_("New Folder") if item_type == "folder" else _("New File"))
        icon_name = "folder_plus" if item_type == "folder" else "file_plus"
        super().__init__(
            title=dlg_title,
            icon_name=icon_name,
            parent=parent,
            modal=True,
            theme=theme,
            id=id or "new_item_dialog",
            **kwargs
        )
        self.setMinimumWidth(360)
        self.setMaximumWidth(440)

        self._prompt = prompt or (_("Enter folder name:") if item_type == "folder" else _("Enter file name:"))
        self._default_name = default_name
        self._item_type = item_type
        self._result_name = ""

        self._init_content()

    def _init_content(self):
        container = QWidget(self)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(12)

        self.lbl_prompt = QLabel(self._prompt, container)
        self.lbl_prompt.setFont(QFont("Inter", 10, QFont.Weight.Medium))
        layout.addWidget(self.lbl_prompt)

        self.input_field = VitreInput(container)
        self.input_field.setText(self._default_name)
        self.input_field.returnPressed.connect(self._on_accept)
        layout.addWidget(self.input_field)

        # Pre-select stem if creating file with extension
        if "." in self._default_name and self._item_type != "folder":
            stem_len = self._default_name.rfind(".")
            self.input_field.setSelection(0, stem_len)
        else:
            self.input_field.selectAll()

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        btn_layout.addStretch(1)

        self.btn_cancel = VitreButton(container, variant="secondary", size="md")
        self.btn_cancel.setText(_("Cancel"))
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_create = VitreButton(container, variant="primary", size="md")
        self.btn_create.setText(_("Create"))
        self.btn_create.clicked.connect(self._on_accept)
        btn_layout.addWidget(self.btn_create)

        layout.addLayout(btn_layout)
        self.set_content(container)

    def _on_accept(self):
        txt = self.input_field.text().strip()
        if not txt:
            return
        self._result_name = txt
        self.accept()

    def get_text(self) -> str:
        """Returns entered name string."""
        return self._result_name or self.input_field.text().strip()

    @classmethod
    def get_item_name(
        cls,
        title: str,
        prompt: str,
        default_name: str,
        item_type: str = "folder",
        parent: Optional[QWidget] = None
    ) -> Tuple[str, bool]:
        """Convenience helper matching Qt static dialog methods."""
        dlg = cls(
            title=title,
            prompt=prompt,
            default_name=default_name,
            item_type=item_type,
            parent=parent
        )
        ok = (dlg.exec() == QDialog.DialogCode.Accepted)
        return dlg.get_text(), ok


# Aliases
VitreNewItemDialog = NewItemDialog

__all__ = ["NewItemDialog", "VitreNewItemDialog"]

