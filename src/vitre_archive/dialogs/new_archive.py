# -*- coding: utf-8 -*-
"""
Vitre Archive - New Archive Dialog
Standardized VitreDialog for configuring archive creation:
filename, format, compression level, and optional encryption.
"""

from pathlib import Path
from typing import Optional, Sequence, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QFormLayout,
    QLineEdit,
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreDialog,
    VitreInput,
    VitreSelectBox,
    VitreButton,
    VitreLayout,
    VitreText,
)
from src.vitre_archive.core.constants import PRIMARY_CREATE_FORMATS, COMPRESSION_LEVELS
from src.vitre_archive.core.models import (
    suggest_archive_name,
    format_label,
    default_extension,
)


class NewArchiveDialog(VitreDialog):
    """
    Modern VitreDialog for creating a new archive with format, compression, and password options.
    """

    def __init__(self, sources: Sequence[Path], parent: Optional[QWidget] = None):
        super().__init__(
            title=_("New Archive"),
            icon_name="archive_manager",
            parent=parent,
            modal=True,
        )
        self.sources = [Path(str(s)) for s in sources]
        self.setMinimumWidth(440)
        self.setMaximumWidth(520)

        self.content_layout.setContentsMargins(22, 16, 22, 18)
        self.content_layout.setSpacing(14)

        # Form layout
        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # 1. Archive name
        self.name_edit = VitreInput(parent=self)
        self.name_edit.setFixedHeight(36)
        self.name_edit.setText(suggest_archive_name(self.sources, "zip"))
        form.addRow(self._make_label(_("Archive Name:")), self.name_edit)

        # 2. Format selector
        self.fmt_combo = VitreSelectBox(parent=self)
        self.fmt_combo.setFixedHeight(36)
        for fmt in PRIMARY_CREATE_FORMATS:
            self.fmt_combo.addItem(format_label(fmt), fmt)
        self.fmt_combo.currentIndexChanged.connect(self._on_fmt_changed)
        form.addRow(self._make_label(_("Format:")), self.fmt_combo)

        # 3. Compression level
        self.level_combo = VitreSelectBox(parent=self)
        self.level_combo.setFixedHeight(36)
        for label, lvl in COMPRESSION_LEVELS:
            self.level_combo.addItem(label, lvl)
        self.level_combo.setCurrentIndex(1)  # Default: Normal (6)
        form.addRow(self._make_label(_("Compression:")), self.level_combo)

        # 4. Optional Password
        self.pass_edit = VitreInput(parent=self)
        self.pass_edit.setFixedHeight(36)
        self.pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.pass_edit.setPlaceholderText(_("Optional (ZIP / 7Z only)"))
        form.addRow(self._make_label(_("Password:")), self.pass_edit)

        self.content_layout.addLayout(form)

        # Action Buttons
        btn_row = VitreLayout.horizontal(spacing=10)
        btn_row.addStretch(1)

        cancel_btn = VitreButton(
            text=_("Cancel"),
            variant="secondary",
            size="normal",
            parent=self,
        )
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        create_btn = VitreButton(
            text=_("Create"),
            variant="primary",
            size="normal",
            parent=self,
        )
        create_btn.setDefault(True)
        create_btn.clicked.connect(self.accept)
        btn_row.addWidget(create_btn)

        self.content_layout.addLayout(btn_row)

    def _make_label(self, text: str) -> VitreText:
        return VitreText(
            text,
            parent=self,
            variant="secondary",
            size="caption",
            weight="medium",
        )

    def _on_fmt_changed(self, idx: int):
        fmt = self.fmt_combo.itemData(idx)
        base = self.name_edit.text().strip() or "archive"
        stem = base
        for ext in (".tar.gz", ".tar.bz2", ".tar.xz", ".zip", ".rar", ".tar", ".7z", ".iso"):
            if stem.lower().endswith(ext):
                stem = stem[: -len(ext)]
                break
        else:
            if "." in stem:
                stem = stem.rsplit(".", 1)[0]
        self.name_edit.setText(stem + default_extension(fmt))

        supports_pw = fmt in ("zip", "7z")
        self.pass_edit.setEnabled(supports_pw)
        if not supports_pw:
            self.pass_edit.clear()
        self.level_combo.setEnabled(fmt != "iso")

    def values(self) -> Tuple[str, str, int, Optional[str]]:
        """Returns (archive_name, format_id, compression_level, password_or_none)."""
        pwd = self.pass_edit.text()
        return (
            self.name_edit.text().strip(),
            self.fmt_combo.currentData(),
            self.level_combo.currentData(),
            pwd if pwd else None,
        )
