# -*- coding: utf-8 -*-
"""
Vitre Archive - Vitre Dialogs & Progress Monitoring Windows
Acrylic frosted glass, frameless design, custom titlebars, and theme compatibility.

Provides:
- VitreArchiveMessageBox: Drop-in replacement for QMessageBox (information, warning, critical, question)
- VitrePasswordDialog: Replaces raw QInputDialog for password-protected archives
- NewArchiveDialog: Acrylic frameless dialog for creating archives (ZIP, 7Z, TAR, ISO)
- ArchiveProgressDialog: Live compression & extraction monitoring window with current file name,
                         percentage, progress bar, item count, and cancel support.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple

from PySide6.QtCore import Qt, Signal, QThread, QTimer, QSize
from PySide6.QtGui import QFont, QFontMetrics, QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QProgressBar, QComboBox, QFormLayout, QFrame,
    QDialog, QApplication,
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.controls.selectbox import VitreSelectBox
from src.vitre_ui.core.svgicons import SvgIconHelper
from .models import format_label, suggest_archive_name, default_extension, PRIMARY_CREATE_FORMATS
from .engine import ArchiveError



# ---------------------------------------------------------------------------
# 1. VitreArchiveMessageBox (Bilgi, Uyarı, Hata, Soru)
# ---------------------------------------------------------------------------

class VitreArchiveMessageBox(VitreDialog):
    """
    Vitre acrylic frosted-glass message box for alerts, errors, and questions.
    Drop-in replacement for standard OS QMessageBox.
    """

    def __init__(
        self,
        title: str = "",
        message: str = "",
        msg_type: str = "information",  # "information", "warning", "critical", "question"
        parent: Optional[QWidget] = None,
        buttons: Optional[Sequence[Tuple[str, bool, bool]]] = None,  # [(text, is_primary, return_val)]
    ):
        icon_map = {
            "information": "info",
            "warning": "warning",
            "critical": "warning",
            "question": "info",
        }
        dlg_icon = icon_map.get(msg_type, "info")
        super().__init__(title=title or _("Archive Manager"), icon_name=dlg_icon, parent=parent, modal=True)

        self.msg_type = msg_type
        self.result_value = False
        self.setMinimumWidth(380)
        self.setMaximumWidth(520)

        # İçerik alanı
        self.content_layout.setContentsMargins(20, 16, 20, 18)
        self.content_layout.setSpacing(16)

        # Üst sıra: İkon rozeti + Mesaj
        top_row = QHBoxLayout()
        top_row.setSpacing(14)
        top_row.setAlignment(Qt.AlignTop)

        # İkon rozeti
        color_map = {
            "information": ("#0284c7", "rgba(2, 132, 199, 0.16)", "rgba(56, 189, 248, 0.35)"),
            "warning": ("#f59e0b", "rgba(245, 158, 11, 0.16)", "rgba(245, 158, 11, 0.4)"),
            "critical": ("#ef4444", "rgba(239, 68, 68, 0.16)", "rgba(239, 68, 68, 0.4)"),
            "question": ("#818cf8", "rgba(99, 102, 241, 0.16)", "rgba(129, 140, 248, 0.4)"),
        }
        fg_col, bg_col, border_col = color_map.get(msg_type, color_map["information"])

        badge = QFrame(self)
        badge.setFixedSize(44, 44)
        badge.setStyleSheet(f"""
            QFrame {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 12px;
            }}
        """)
        badge_lay = QVBoxLayout(badge)
        badge_lay.setContentsMargins(0, 0, 0, 0)
        badge_lay.setAlignment(Qt.AlignCenter)

        icon_label = QLabel(badge)
        pm = SvgIconHelper.pixmap(dlg_icon, color=fg_col, size=24)
        icon_label.setPixmap(pm)
        badge_lay.addWidget(icon_label)
        top_row.addWidget(badge, 0, Qt.AlignTop)

        # Mesaj etiketi
        msg_label = QLabel(message, self)
        msg_label.setWordWrap(True)
        msg_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        msg_label.setStyleSheet("""
            QLabel {
                color: #e2e8f0;
                font-size: 13px;
                line-height: 1.45;
                font-family: inherit;
            }
        """)
        top_row.addWidget(msg_label, 1)
        self.content_layout.addLayout(top_row)

        # Alt buton sırası
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)

        default_buttons = [(_("OK"), True, True)] if msg_type != "question" else [
            (_("No"), False, False),
            (_("Yes"), True, True),
        ]
        btn_specs = buttons or default_buttons

        for text, is_primary, val in btn_specs:
            btn = QPushButton(text, self)
            btn.setCursor(Qt.PointingHandCursor)
            if is_primary:
                btn.setObjectName("vitreMsgPrimaryBtn")
                btn.setStyleSheet("""
                    QPushButton#vitreMsgPrimaryBtn {
                        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                        color: #ffffff;
                        font-weight: 600;
                        font-size: 12px;
                        border: 1px solid rgba(255, 255, 255, 0.2);
                        border-radius: 7px;
                        padding: 7px 22px;
                        min-width: 76px;
                    }
                    QPushButton#vitreMsgPrimaryBtn:hover {
                        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
                        border-color: rgba(255, 255, 255, 0.35);
                    }
                    QPushButton#vitreMsgPrimaryBtn:pressed {
                        background: #0369a1;
                    }
                """)
                btn.setDefault(True)
            else:
                btn.setObjectName("vitreMsgSecondaryBtn")
                btn.setStyleSheet("""
                    QPushButton#vitreMsgSecondaryBtn {
                        background: rgba(255, 255, 255, 0.08);
                        color: #cbd5e1;
                        font-weight: 500;
                        font-size: 12px;
                        border: 1px solid rgba(255, 255, 255, 0.14);
                        border-radius: 7px;
                        padding: 7px 18px;
                        min-width: 70px;
                    }
                    QPushButton#vitreMsgSecondaryBtn:hover {
                        background: rgba(255, 255, 255, 0.14);
                        color: #ffffff;
                        border-color: rgba(255, 255, 255, 0.25);
                    }
                    QPushButton#vitreMsgSecondaryBtn:pressed {
                        background: rgba(255, 255, 255, 0.06);
                    }
                """)
            btn.clicked.connect(lambda checked=False, v=val: self._on_btn_clicked(v))
            btn_row.addWidget(btn)

        self.content_layout.addLayout(btn_row)

    def _on_btn_clicked(self, val: bool):
        self.result_value = val
        if val:
            self.accept()
        else:
            self.reject()

    # -- Statik Yardımcılar (QMessageBox API uyumlu) -------------------------

    @classmethod
    def information(cls, parent: Optional[QWidget], title: str, message: str) -> None:
        dlg = cls(title=title, message=message, msg_type="information", parent=parent)
        dlg.exec()

    @classmethod
    def warning(cls, parent: Optional[QWidget], title: str, message: str) -> None:
        dlg = cls(title=title, message=message, msg_type="warning", parent=parent)
        dlg.exec()

    @classmethod
    def critical(cls, parent: Optional[QWidget], title: str, message: str) -> None:
        dlg = cls(title=title, message=message, msg_type="critical", parent=parent)
        dlg.exec()

    @classmethod
    def question(cls, parent: Optional[QWidget], title: str, message: str, default_yes: bool = True) -> bool:
        dlg = cls(title=title, message=message, msg_type="question", parent=parent)
        return dlg.exec() == QDialog.Accepted


# ---------------------------------------------------------------------------
# 2. VitrePasswordDialog (Parola Girişi)
# ---------------------------------------------------------------------------

class VitrePasswordDialog(VitreDialog):
    """
    Vitre styled password prompt dialog.
    """

    def __init__(self, parent: Optional[QWidget] = None, title: str = "", message: str = ""):
        super().__init__(title=title or _("Password Required"), icon_name="lock", parent=parent, modal=True)
        self.setMinimumWidth(380)

        self.content_layout.setContentsMargins(20, 16, 20, 18)
        self.content_layout.setSpacing(14)

        if message:
            msg_label = QLabel(message, self)
            msg_label.setWordWrap(True)
            msg_label.setStyleSheet("color: #e2e8f0; font-size: 13px;")
            self.content_layout.addWidget(msg_label)

        # Parola kutusu + Göster/Gizle butonu
        pw_box = QHBoxLayout()
        pw_box.setSpacing(6)

        self.pass_edit = QLineEdit(self)
        self.pass_edit.setEchoMode(QLineEdit.Password)
        self.pass_edit.setPlaceholderText(_("Enter archive password..."))
        self.pass_edit.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 7px;
                padding: 7px 12px;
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
        self.toggle_btn.setFixedSize(34, 32)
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

        # Butonlar
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)

        cancel_btn = QPushButton(_("Cancel"), self)
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #cbd5e1;
                font-weight: 500;
                font-size: 12px;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 7px;
                padding: 7px 18px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        ok_btn = QPushButton(_("OK"), self)
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.setDefault(True)
        ok_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                color: #ffffff;
                font-weight: 600;
                font-size: 12px;
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 7px;
                padding: 7px 22px;
                min-width: 76px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
            }
        """)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)

        self.content_layout.addLayout(btn_row)
        QTimer.singleShot(50, self.pass_edit.setFocus)

    def _toggle_echo(self):
        if self.pass_edit.echoMode() == QLineEdit.Password:
            self.pass_edit.setEchoMode(QLineEdit.Normal)
        else:
            self.pass_edit.setEchoMode(QLineEdit.Password)

    @classmethod
    def getPassword(cls, parent: Optional[QWidget], title: str, message: str) -> Tuple[str, bool]:
        dlg = cls(parent=parent, title=title, message=message)
        if dlg.exec() == QDialog.Accepted:
            return dlg.pass_edit.text(), True
        return "", False


# ---------------------------------------------------------------------------
# 3. NewArchiveDialog (Yeni Arşiv Oluşturma Penceresi)
# ---------------------------------------------------------------------------

class NewArchiveDialog(VitreDialog):
    """
    Vitre styled frameless acrylic dialog for configuring a new archive.
    """

    def __init__(self, sources: Sequence[Path], parent: Optional[QWidget] = None):
        super().__init__(title=_("New Archive"), icon_name="package", parent=parent, modal=True)
        self.sources = [Path(str(s)) for s in sources]
        self.setMinimumWidth(440)
        self.setMaximumWidth(520)

        self.content_layout.setContentsMargins(22, 16, 22, 18)
        self.content_layout.setSpacing(14)

        # Form alanı
        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        input_qss = """
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 7px;
                padding: 6px 10px;
                color: #e2e8f0;
                font-size: 12px;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
                background: rgba(255, 255, 255, 0.09);
            }
        """

        self.name_edit = QLineEdit(self)
        self.name_edit.setFixedHeight(34)
        self.name_edit.setText(suggest_archive_name(self.sources, "zip"))
        self.name_edit.setStyleSheet(input_qss)
        form.addRow(self._make_label(_("Archive name:")), self.name_edit)

        self.fmt_combo = VitreSelectBox(parent=self)
        self.fmt_combo.setFixedHeight(34)
        for fmt in PRIMARY_CREATE_FORMATS:
            self.fmt_combo.addItem(format_label(fmt), fmt)
        self.fmt_combo.currentIndexChanged.connect(self._on_fmt_changed)
        form.addRow(self._make_label(_("Format:")), self.fmt_combo)

        self.level_combo = VitreSelectBox(parent=self)
        self.level_combo.setFixedHeight(34)
        self.level_combo.addItem(_("Normal"), 6)
        self.level_combo.addItem(_("Fastest"), 1)
        self.level_combo.addItem(_("Maximum"), 9)
        form.addRow(self._make_label(_("Compression:")), self.level_combo)

        self.pass_edit = QLineEdit(self)
        self.pass_edit.setFixedHeight(34)
        self.pass_edit.setEchoMode(QLineEdit.Password)
        self.pass_edit.setPlaceholderText(_("Optional (ZIP / 7Z only)"))
        self.pass_edit.setStyleSheet(input_qss)
        form.addRow(self._make_label(_("Password:")), self.pass_edit)

        self.content_layout.addLayout(form)

        # Butonlar
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)

        cancel_btn = QPushButton(_("Cancel"), self)
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #cbd5e1;
                font-weight: 500;
                font-size: 12px;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 7px;
                padding: 7px 18px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        create_btn = QPushButton(_("Create"), self)
        create_btn.setCursor(Qt.PointingHandCursor)
        create_btn.setDefault(True)
        create_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                color: #ffffff;
                font-weight: 600;
                font-size: 12px;
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 7px;
                padding: 7px 22px;
                min-width: 80px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
            }
        """)
        create_btn.clicked.connect(self.accept)
        btn_row.addWidget(create_btn)

        self.content_layout.addLayout(btn_row)

    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text, self)
        lbl.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 500;")
        return lbl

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
        pwd = self.pass_edit.text()
        return (
            self.name_edit.text().strip(),
            self.fmt_combo.currentData(),
            self.level_combo.currentData(),
            pwd if pwd else None,
        )


# ---------------------------------------------------------------------------
# 4. ArchiveProgressDialog (Sıkıştırma ve Çıkarma Canlı İzleme Penceresi)
# ---------------------------------------------------------------------------

class _ArchiveTaskWorker(QThread):
    progressed = Signal(int, int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, task: Callable[[Callable], any], parent=None):
        super().__init__(parent)
        self._task = task
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            result = self._task(self._prog_callback)
        except ArchiveError as e:
            self.failed.emit(str(e))
        except Exception as e:
            self.failed.emit(f"{e}")
        else:
            self.done.emit(result)

    def _prog_callback(self, done_n: int, total_n: int, name: str = "") -> Optional[bool]:
        if self._cancelled:
            return False  # engine.py _emit'e iptal sinyali
        try:
            self.progressed.emit(int(done_n), int(total_n), str(name))
        except Exception:
            pass
        return True


class ArchiveProgressDialog(VitreDialog):
    """
    Dedicated live monitoring window for compression and extraction.
    Displays:
    - Operation status ("Sıkıştırılıyor..." / "Creating archive...")
    - Active file name currently being processed with path eliding
    - Overall progress bar with smooth modern gradient
    - Progress percentage ("68%")
    - Item counter ("14 / 45 dosya")
    - Cancel button to gracefully abort the operation
    """

    cancelled = Signal()

    def __init__(
        self,
        title: str = "",
        action_text: str = "",
        icon_name: str = "archive",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(title=title or _("Compressing..."), icon_name=icon_name, parent=parent, modal=True)
        self.is_cancelled = False
        self.setMinimumWidth(460)
        self.setMaximumWidth(520)

        self.content_layout.setContentsMargins(20, 16, 20, 18)
        self.content_layout.setSpacing(14)

        # 1. Başlık sırası: Eylem adı + Büyük yüzde rozeti
        header_row = QHBoxLayout()
        header_row.setSpacing(12)

        self.action_label = QLabel(action_text or _("Compressing files..."), self)
        self.action_label.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 14px;
                font-weight: 600;
            }
        """)
        header_row.addWidget(self.action_label, 1)

        self.pct_label = QLabel("0%", self)
        self.pct_label.setStyleSheet("""
            QLabel {
                color: #38bdf8;
                font-size: 18px;
                font-weight: 700;
            }
        """)
        header_row.addWidget(self.pct_label, 0, Qt.AlignRight)
        self.content_layout.addLayout(header_row)

        # 2. İşlenen dosya kartı
        file_card = QFrame(self)
        file_card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding: 6px 10px;
            }
        """)
        file_lay = QHBoxLayout(file_card)
        file_lay.setContentsMargins(4, 2, 4, 2)
        file_lay.setSpacing(8)

        file_ico = QLabel(file_card)
        file_ico.setPixmap(SvgIconHelper.pixmap("file", color="#94a3b8", size=16))
        file_lay.addWidget(file_ico)

        self.file_label = QLabel(_("Preparing..."), file_card)
        self.file_label.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 500;")
        file_lay.addWidget(self.file_label, 1)
        self.content_layout.addWidget(file_card)

        # 3. İlerleme çubuğu
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(12)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background: rgba(255, 255, 255, 0.07);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                            stop:0 #0284c7, stop:0.5 #38bdf8, stop:1 #34d399);
                border-radius: 5px;
            }
        """)
        self.content_layout.addWidget(self.progress_bar)

        # 4. Detay & Sayaç sırası
        detail_row = QHBoxLayout()
        self.count_label = QLabel("", self)
        self.count_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        detail_row.addWidget(self.count_label)

        detail_row.addStretch(1)

        self.status_label = QLabel(_("Please wait..."), self)
        self.status_label.setStyleSheet("color: #64748b; font-size: 11px;")
        detail_row.addWidget(self.status_label)
        self.content_layout.addLayout(detail_row)

        # 5. İptal butonu sırası
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        self.cancel_btn = QPushButton(_("Cancel"), self)
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background: rgba(239, 68, 68, 0.12);
                color: #fca5a5;
                font-weight: 500;
                font-size: 12px;
                border: 1px solid rgba(239, 68, 68, 0.3);
                border-radius: 7px;
                padding: 6px 18px;
                min-width: 72px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.25);
                color: #ffffff;
                border-color: rgba(239, 68, 68, 0.5);
            }
            QPushButton:disabled {
                background: rgba(255, 255, 255, 0.04);
                color: #64748b;
                border-color: rgba(255, 255, 255, 0.08);
            }
        """)
        self.cancel_btn.clicked.connect(self._on_cancel)
        btn_row.addWidget(self.cancel_btn)
        self.content_layout.addLayout(btn_row)

    def on_progress(self, done_n: int, total_n: int, name: str):
        if self.is_cancelled:
            return
        total_n = max(total_n, 1)
        pct = int(min(100, max(0, done_n * 100 / total_n)))
        self.progress_bar.setValue(pct)
        self.pct_label.setText(f"{pct}%")

        if name:
            clean_name = os.path.basename(name.replace("\\", "/").rstrip("/")) or name
            # Uzun isimleri nazikçe kısalt
            fm = QFontMetrics(self.file_label.font())
            elided = fm.elidedText(clean_name, Qt.ElideMiddle, 340)
            self.file_label.setText(elided)
            self.file_label.setToolTip(name)

        self.count_label.setText(f"{done_n} / {total_n} " + _("items"))

    def _on_cancel(self):
        self.is_cancelled = True
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setText(_("Cancelling..."))
        self.status_label.setText(_("Cancelling operation..."))
        self.cancelled.emit()

    @classmethod
    def run_task(
        cls,
        parent: Optional[QWidget],
        title: str,
        task_fn: Callable[[Callable], any],
        action_text: str = "",
        icon_name: str = "archive",
        on_done: Optional[Callable[[any], None]] = None,
        on_fail: Optional[Callable[[str], None]] = None,
    ) -> ArchiveProgressDialog:
        """
        Runs an archive task in a worker thread, displays this live monitoring window,
        and cleanly handles completion, cancellation, and errors.
        """
        dlg = cls(title=title, action_text=action_text, icon_name=icon_name, parent=parent)
        worker = _ArchiveTaskWorker(task_fn, parent=dlg)

        worker.progressed.connect(dlg.on_progress)
        dlg.cancelled.connect(worker.cancel)

        def _handle_done(result):
            dlg.accept()
            if on_done:
                on_done(result)

        def _handle_failed(err_msg: str):
            dlg.reject()
            if on_fail:
                on_fail(err_msg)
            else:
                VitreArchiveMessageBox.warning(parent, title or _("Archive Manager"), err_msg)

        worker.done.connect(_handle_done)
        worker.failed.connect(_handle_failed)

        worker.start()
        dlg.exec()
        return dlg


# Standard Vitre UI Component Aliases
VitreArchiveMessageBox = VitreArchiveMessageBox
VitrePasswordDialog = VitrePasswordDialog

__all__ = [
    "VitreArchiveMessageBox",
    "VitrePasswordDialog",
    "VitreArchiveMessageBox",
    "VitrePasswordDialog",
    "NewArchiveDialog",
    "ArchiveProgressDialog",
]

