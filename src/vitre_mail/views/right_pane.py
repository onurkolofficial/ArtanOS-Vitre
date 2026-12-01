# -*- coding: utf-8 -*-
"""
vitre-mail - Right Pane: Mail Reader & Inline Composer
Frameless, modern typography reader with clean sender meta, attachment chips,
and an integrated inline composer for writing, replying to, and forwarding emails.
"""

from pathlib import Path
from typing import Optional, List
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextBrowser, QTextEdit, QLineEdit, QComboBox, QScrollArea,
    QWidget, QSizePolicy, QFileDialog, QMessageBox, QMenu,
    QStackedWidget
)
from PySide6.QtGui import QColor, QFont, QCursor, QTextCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_mail.core.models import MailMessage, Attachment, FolderType, Account
from src.vitre_mail.core.storage import MailStorage


class AttachmentChip(QFrame):
    """Clean interactive chip for downloadable/viewable email attachments."""
    download_clicked = Signal(Attachment)

    def __init__(self, attachment: Attachment, parent=None):
        super().__init__(parent)
        self.attachment = attachment
        self.setObjectName("attachmentChip")
        self.setFixedHeight(36)
        self.setStyleSheet("""
            QFrame#attachmentChip {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
            }
            QFrame#attachmentChip:hover {
                background: rgba(255, 255, 255, 0.09);
                border-color: rgba(56, 189, 248, 0.4);
            }
            QFrame#attachmentChip QLabel {
                border: none;
                background: transparent;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 8, 0)
        layout.setSpacing(8)

        # File icon
        icon_name = "file_pdf" if "pdf" in attachment.name.lower() else "file_doc" if any(x in attachment.name.lower() for x in ("doc", "docx", "txt")) else "package"
        icon_lbl = QLabel(self)
        icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, size=16))
        layout.addWidget(icon_lbl)

        # Filename & size
        text_layout = QVBoxLayout()
        text_layout.setSpacing(1)
        text_layout.setContentsMargins(0, 4, 0, 4)

        name_lbl = QLabel(attachment.name, self)
        name_lbl.setStyleSheet("color: #f8fafc; font-size: 12px; font-weight: 600; border: none; background: transparent;")
        text_layout.addWidget(name_lbl)

        size_lbl = QLabel(attachment.formatted_size(), self)
        size_lbl.setStyleSheet("color: #94a3b8; font-size: 10.5px; border: none; background: transparent;")
        text_layout.addWidget(size_lbl)

        layout.addLayout(text_layout)

        # Download button
        dl_btn = QPushButton(self)
        dl_btn.setFixedSize(22, 22)
        dl_btn.setCursor(Qt.PointingHandCursor)
        dl_btn.setToolTip(_("Download"))
        dl_btn.setIcon(SvgIconHelper.icon("download", color="#38bdf8", size=13))
        dl_btn.setIconSize(QSize(13, 13))
        dl_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.2);
            }
        """)
        dl_btn.clicked.connect(lambda: self.download_clicked.emit(self.attachment))
        layout.addWidget(dl_btn)


class MailComposeView(QWidget):
    """
    Inline email composer rendered inside the application's right area.
    Supports accounts, recipients, CC/BCC, subject, formatting, attachments,
    sending, saving drafts, and canceling.
    """
    mail_sent = Signal(MailMessage)
    draft_saved = Signal(MailMessage)
    canceled = Signal()

    def __init__(self, storage: MailStorage, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.attached_files: List[Attachment] = []
        self.reply_msg_ref: Optional[MailMessage] = None

        self._init_ui()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(20, 16, 20, 16)
        root_layout.setSpacing(10)

        # 1. Header Toolbar
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 4)
        top_bar.setSpacing(8)

        self.mode_icon = QLabel(self)
        self.mode_icon.setPixmap(SvgIconHelper.pixmap("draft", color="#38bdf8", size=18))
        self.mode_icon.setStyleSheet("border: none; background: transparent;")
        top_bar.addWidget(self.mode_icon)

        self.mode_title = QLabel(_("New Message"), self)
        self.mode_title.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 700; border: none; background: transparent;")
        top_bar.addWidget(self.mode_title, 1)

        # Close / Discard button
        self.close_btn = QPushButton("✕", self)
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setToolTip(_("Close"))
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #94a3b8;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 13px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #ef4444;
                color: #ffffff;
                border-color: #ef4444;
            }
        """)
        self.close_btn.clicked.connect(self.canceled.emit)
        top_bar.addWidget(self.close_btn)

        root_layout.addLayout(top_bar)

        # 2. Form Fields Frame
        form_frame = QFrame(self)
        form_frame.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
            }
            QFrame QLabel {
                border: none;
                background: transparent;
            }
        """)
        form_layout = QVBoxLayout(form_frame)
        form_layout.setContentsMargins(12, 10, 12, 10)
        form_layout.setSpacing(8)

        # Row 1: From (Kimden)
        from_row = QHBoxLayout()
        from_row.setSpacing(10)
        lbl_from = QLabel(_("From:"), form_frame)
        lbl_from.setFixedWidth(52)
        lbl_from.setStyleSheet("color: #94a3b8; font-size: 12.5px; font-weight: 600;")
        from_row.addWidget(lbl_from)

        self.acc_combo = QComboBox(form_frame)
        self.acc_combo.setFixedHeight(30)
        self.acc_combo.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 6px;
                padding-left: 8px;
                font-size: 12.5px;
            }
        """)
        self.refresh_accounts()
        from_row.addWidget(self.acc_combo, 1)
        form_layout.addLayout(from_row)

        # Row 2: To (Kime) + CC/BCC toggles
        to_row = QHBoxLayout()
        to_row.setSpacing(10)
        lbl_to = QLabel(_("To:"), form_frame)
        lbl_to.setFixedWidth(52)
        lbl_to.setStyleSheet("color: #94a3b8; font-size: 12.5px; font-weight: 600;")
        to_row.addWidget(lbl_to)

        self.to_input = QLineEdit(form_frame)
        self.to_input.setFixedHeight(30)
        self.to_input.setPlaceholderText(_("recipient@example.com (separated by commas)"))
        self.to_input.setStyleSheet(self._input_style())
        to_row.addWidget(self.to_input, 1)

        self.cc_toggle_btn = QPushButton("CC", form_frame)
        self.cc_toggle_btn.setToolTip(_("Toggle CC"))
        self.cc_toggle_btn.setFixedSize(32, 26)
        self.cc_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.cc_toggle_btn.setStyleSheet(self._toggle_btn_style())
        self.cc_toggle_btn.clicked.connect(self._toggle_cc)
        to_row.addWidget(self.cc_toggle_btn)

        self.bcc_toggle_btn = QPushButton("BCC", form_frame)
        self.bcc_toggle_btn.setToolTip(_("Toggle BCC"))
        self.bcc_toggle_btn.setFixedSize(36, 26)
        self.bcc_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.bcc_toggle_btn.setStyleSheet(self._toggle_btn_style())
        self.bcc_toggle_btn.clicked.connect(self._toggle_bcc)
        to_row.addWidget(self.bcc_toggle_btn)

        form_layout.addLayout(to_row)

        # Row 2b: CC (hidden by default)
        self.cc_row = QHBoxLayout()
        self.cc_row.setSpacing(10)
        lbl_cc = QLabel(_("CC:"), form_frame)
        lbl_cc.setFixedWidth(52)
        lbl_cc.setStyleSheet("color: #94a3b8; font-size: 12.5px;")
        self.cc_row.addWidget(lbl_cc)
        self.cc_input = QLineEdit(form_frame)
        self.cc_input.setFixedHeight(30)
        self.cc_input.setStyleSheet(self._input_style())
        self.cc_row.addWidget(self.cc_input, 1)

        self.cc_container = QWidget(form_frame)
        self.cc_container.setLayout(self.cc_row)
        self.cc_container.setVisible(False)
        form_layout.addWidget(self.cc_container)

        # Row 2c: BCC (hidden by default)
        self.bcc_row = QHBoxLayout()
        self.bcc_row.setSpacing(10)
        lbl_bcc = QLabel(_("BCC:"), form_frame)
        lbl_bcc.setFixedWidth(52)
        lbl_bcc.setStyleSheet("color: #94a3b8; font-size: 12.5px;")
        self.bcc_row.addWidget(lbl_bcc)
        self.bcc_input = QLineEdit(form_frame)
        self.bcc_input.setFixedHeight(30)
        self.bcc_input.setStyleSheet(self._input_style())
        self.bcc_row.addWidget(self.bcc_input, 1)

        self.bcc_container = QWidget(form_frame)
        self.bcc_container.setLayout(self.bcc_row)
        self.bcc_container.setVisible(False)
        form_layout.addWidget(self.bcc_container)

        # Row 3: Subject (Konu)
        subj_row = QHBoxLayout()
        subj_row.setSpacing(10)
        lbl_subj = QLabel(_("Subject:"), form_frame)
        lbl_subj.setFixedWidth(52)
        lbl_subj.setStyleSheet("color: #94a3b8; font-size: 12.5px; font-weight: 600;")
        subj_row.addWidget(lbl_subj)

        self.subject_input = QLineEdit(form_frame)
        self.subject_input.setFixedHeight(30)
        self.subject_input.setPlaceholderText(_("Subject"))
        self.subject_input.setStyleSheet(self._input_style())
        subj_row.addWidget(self.subject_input, 1)
        form_layout.addLayout(subj_row)

        root_layout.addWidget(form_frame)

        # 3. Formatting Toolbar
        fmt_toolbar = QFrame(self)
        fmt_toolbar.setFixedHeight(36)
        fmt_toolbar.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
            }
        """)
        fmt_layout = QHBoxLayout(fmt_toolbar)
        fmt_layout.setContentsMargins(8, 2, 8, 2)
        fmt_layout.setSpacing(4)

        btn_bold = self._create_fmt_btn("bold", _("Bold (Ctrl+B)"), self._fmt_bold)
        btn_italic = self._create_fmt_btn("italic", _("Italic (Ctrl+I)"), self._fmt_italic)
        btn_underline = self._create_fmt_btn("underline", _("Underline (Ctrl+U)"), self._fmt_underline)
        fmt_layout.addWidget(btn_bold)
        fmt_layout.addWidget(btn_italic)
        fmt_layout.addWidget(btn_underline)

        fmt_layout.addSpacing(6)
        btn_bullet = self._create_fmt_btn("list_bullet", _("Bullet List"), self._fmt_bullet)
        fmt_layout.addWidget(btn_bullet)

        fmt_layout.addSpacing(6)
        btn_attach = self._create_fmt_btn("paperclip", _("Attach File"), self._add_attachment)
        fmt_layout.addWidget(btn_attach)

        fmt_layout.addStretch(1)
        root_layout.addWidget(fmt_toolbar)

        # Attachments preview list
        self.att_list_frame = QFrame(self)
        self.att_list_layout = QHBoxLayout(self.att_list_frame)
        self.att_list_layout.setContentsMargins(0, 0, 0, 0)
        self.att_list_layout.setSpacing(6)
        self.att_list_frame.setVisible(False)
        root_layout.addWidget(self.att_list_frame)

        # 4. Message Editor Body
        self.editor = QTextEdit(self)
        self.editor.setPlaceholderText(_("Write your message here..."))
        self.editor.setStyleSheet("""
            QTextEdit {
                background: rgba(255, 255, 255, 0.03);
                color: #f8fafc;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 12px;
                font-size: 13.5px;
                line-height: 1.5;
            }
            QTextEdit:focus {
                border-color: #38bdf8;
            }
        """)
        root_layout.addWidget(self.editor, 1)

        # 5. Bottom Action Buttons
        footer_layout = QHBoxLayout()
        footer_layout.setContentsMargins(0, 4, 0, 0)
        footer_layout.setSpacing(10)

        # Discard / Cancel
        cancel_btn = QPushButton(_("Discard"), self)
        cancel_btn.setFixedHeight(36)
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                color: rgba(255, 255, 255, 0.7);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding: 0 16px;
                font-size: 12.5px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
                color: #ffffff;
            }
        """)
        cancel_btn.clicked.connect(self.canceled.emit)
        footer_layout.addWidget(cancel_btn)

        footer_layout.addStretch(1)

        # Save draft
        draft_btn = QPushButton(_("Save as Draft"), self)
        draft_btn.setFixedHeight(36)
        draft_btn.setCursor(Qt.PointingHandCursor)
        draft_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #e2e8f0;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 0 16px;
                font-size: 12.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """)
        draft_btn.clicked.connect(self._save_draft)
        footer_layout.addWidget(draft_btn)

        # Send Button (Primary Glowing Blue)
        send_btn = QPushButton(self)
        send_btn.setFixedHeight(36)
        send_btn.setCursor(Qt.PointingHandCursor)
        send_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0284c7, stop:1 #38bdf8);
                color: #ffffff;
                font-size: 13px;
                font-weight: 700;
                border: 1px solid rgba(56, 189, 248, 0.6);
                border-radius: 8px;
                padding: 0 20px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0369a1, stop:1 #0284c7);
            }
        """)
        s_layout = QHBoxLayout(send_btn)
        s_layout.setContentsMargins(10, 0, 10, 0)
        s_layout.setSpacing(6)
        s_ic = QLabel(send_btn)
        s_ic.setPixmap(SvgIconHelper.pixmap("send", color="#ffffff", size=14))
        s_ic.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        s_ic.setStyleSheet("border: none; background: transparent;")
        s_layout.addWidget(s_ic)
        s_txt = QLabel(_("Send"), send_btn)
        s_txt.setStyleSheet("color: #ffffff; font-weight: 700; font-size: 13px; border: none; background: transparent;")
        s_txt.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        s_layout.addWidget(s_txt)
        send_btn.clicked.connect(self._send_email)
        footer_layout.addWidget(send_btn)

        root_layout.addLayout(footer_layout)

    def _input_style(self) -> str:
        return """
            QLineEdit {
                background: rgba(255, 255, 255, 0.05);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 6px;
                padding-left: 8px;
                padding-right: 8px;
                font-size: 12.5px;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
            }
        """

    def _toggle_btn_style(self) -> str:
        return """
            QPushButton {
                background: rgba(255, 255, 255, 0.05);
                color: #94a3b8;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 4px;
                font-size: 10px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
                color: #ffffff;
            }
        """

    def _create_fmt_btn(self, icon_name: str, tooltip: str, slot) -> QPushButton:
        btn = QPushButton(self)
        btn.setFixedSize(26, 26)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.setIcon(SvgIconHelper.icon(icon_name, color="#cbd5e1", size=13))
        btn.setIconSize(QSize(13, 13))
        btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
            }
        """)
        btn.clicked.connect(slot)
        return btn

    def _toggle_cc(self):
        vis = not self.cc_container.isVisible()
        self.cc_container.setVisible(vis)
        self.cc_toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(56, 189, 248, 0.2)' if vis else 'rgba(255, 255, 255, 0.05)'};
                color: {'#38bdf8' if vis else '#94a3b8'};
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 4px;
                font-size: 10px;
                font-weight: 700;
            }}
        """)

    def _toggle_bcc(self):
        vis = not self.bcc_container.isVisible()
        self.bcc_container.setVisible(vis)
        self.bcc_toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(56, 189, 248, 0.2)' if vis else 'rgba(255, 255, 255, 0.05)'};
                color: {'#38bdf8' if vis else '#94a3b8'};
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 4px;
                font-size: 10px;
                font-weight: 700;
            }}
        """)

    def _fmt_bold(self):
        weight = QFont.Normal if self.editor.fontWeight() > QFont.Normal else QFont.Bold
        self.editor.setFontWeight(weight)

    def _fmt_italic(self):
        self.editor.setFontItalic(not self.editor.fontItalic())

    def _fmt_underline(self):
        self.editor.setFontUnderline(not self.editor.fontUnderline())

    def _fmt_bullet(self):
        cur = self.editor.textCursor()
        cur.insertText("• ")

    def _add_attachment(self):
        paths, _selected_filter = QFileDialog.getOpenFileNames(self, _("Attach File"))
        if paths:
            for p in paths:
                path_obj = Path(p)
                size = path_obj.stat().st_size if path_obj.exists() else 0
                att = Attachment(
                    id=f"att_{path_obj.name}",
                    name=path_obj.name,
                    size_bytes=size,
                    file_path=str(path_obj)
                )
                self.attached_files.append(att)
            self._refresh_attached_chips()

    def _refresh_attached_chips(self):
        while self.att_list_layout.count() > 0:
            it = self.att_list_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if self.attached_files:
            self.att_list_frame.setVisible(True)
            for att in self.attached_files:
                chip = QFrame(self.att_list_frame)
                chip.setFixedHeight(28)
                chip.setStyleSheet("""
                    QFrame {
                        background: rgba(56, 189, 248, 0.12);
                        border: 1px solid rgba(56, 189, 248, 0.3);
                        border-radius: 6px;
                    }
                    QFrame QLabel {
                        border: none;
                        background: transparent;
                    }
                """)
                c_lay = QHBoxLayout(chip)
                c_lay.setContentsMargins(6, 0, 6, 0)
                c_lay.setSpacing(4)
                lbl = QLabel(f"📎 {att.name} ({att.formatted_size()})", chip)
                lbl.setStyleSheet("color: #ffffff; font-size: 11px;")
                c_lay.addWidget(lbl)

                del_btn = QPushButton("✕", chip)
                del_btn.setToolTip(_("Remove attachment"))
                del_btn.setFixedSize(16, 16)
                del_btn.setCursor(Qt.PointingHandCursor)
                del_btn.setStyleSheet("color: #94a3b8; font-size: 10px; border: none; background: transparent;")
                del_btn.clicked.connect(lambda checked=False, a=att: self._remove_attachment(a))
                c_lay.addWidget(del_btn)

                self.att_list_layout.addWidget(chip)
            self.att_list_layout.addStretch(1)
        else:
            self.att_list_frame.setVisible(False)

    def _remove_attachment(self, attachment: Attachment):
        if attachment in self.attached_files:
            self.attached_files.remove(attachment)
            self._refresh_attached_chips()

    def refresh_accounts(self):
        self.acc_combo.clear()
        accounts = self.storage.get_accounts()
        if not accounts:
            self.acc_combo.addItem(_("No accounts added yet"), userData="")
            self.acc_combo.setEnabled(False)
        else:
            self.acc_combo.setEnabled(True)
            for acc in accounts:
                self.acc_combo.addItem(f"{acc.name} <{acc.email}>", userData=acc.id)

    def reset_composer(self, account: Optional[Account] = None, reply_to_msg: Optional[MailMessage] = None, is_forward: bool = False):
        """Prepares composer fields for fresh compose or reply/forward."""
        self.refresh_accounts()
        self.attached_files.clear()
        self._refresh_attached_chips()
        self.reply_msg_ref = reply_to_msg

        # Account selection
        if account:
            for idx in range(self.acc_combo.count()):
                if self.acc_combo.itemData(idx) == account.id:
                    self.acc_combo.setCurrentIndex(idx)
                    break

        if reply_to_msg:
            prefix = _("Fwd: ") if is_forward else _("Re: ")
            subj = reply_to_msg.subject or ""
            if not subj.startswith(prefix) and not subj.lower().startswith(("re:", "ynt:", "fwd:", "ilt:", "fw:")):
                subj = f"{prefix}{subj}"
            self.subject_input.setText(subj)
            self.mode_title.setText(_("Forward") if is_forward else _("Reply"))

            if not is_forward:
                self.to_input.setText(reply_to_msg.sender_email)
            else:
                self.to_input.clear()

            quote = f"\n\n--- {_('Original Message')} ---\n"
            quote += f"{_('From')}: {reply_to_msg.sender_name} <{reply_to_msg.sender_email}>\n"
            quote += f"{_('Date')}: {reply_to_msg.formatted_full_date()}\n"
            quote += f"{_('Subject')}: {reply_to_msg.subject}\n\n"
            quote += reply_to_msg.body_text or ""

            self.editor.setPlainText(quote)
            self.editor.moveCursor(QTextCursor.Start)
        else:
            self.mode_title.setText(_("New Message"))
            self.to_input.clear()
            self.subject_input.clear()
            self.editor.clear()
            self.cc_input.clear()
            self.bcc_input.clear()
            self.cc_container.setVisible(False)
            self.bcc_container.setVisible(False)

        self.to_input.setFocus()

    def _send_email(self):
        recipients = self.to_input.text().strip()
        if not recipients:
            VitreAlert.warning(
                parent=self,
                title=_("Missing Information"),
                message=_("Please enter at least one recipient email address."),
                theme=getattr(self, "theme", None)
            )
            self.to_input.setFocus()
            return

        acc_id = self.acc_combo.currentData()
        acc = self.storage.get_account(acc_id)
        if not acc:
            VitreAlert.warning(
                parent=self,
                title=_("No Account Found"),
                message=_("Please add an email account first to send emails."),
                theme=getattr(self, "theme", None)
            )
            return

        sender_name = acc.name
        sender_email = acc.email

        msg = MailMessage(
            id="",
            account_id=acc_id,
            folder=FolderType.SENT,
            sender_name=sender_name,
            sender_email=sender_email,
            recipient_email=recipients,
            cc=[c.strip() for c in self.cc_input.text().split(",") if c.strip()],
            bcc=[b.strip() for b in self.bcc_input.text().split(",") if b.strip()],
            subject=self.subject_input.text().strip() or _("(No Subject)"),
            body_text=self.editor.toPlainText(),
            body_html=self.editor.toHtml(),
            is_read=True,
            attachments=list(self.attached_files),
        )

        self.storage.send_email(msg)
        self.mail_sent.emit(msg)

    def _save_draft(self):
        acc_id = self.acc_combo.currentData()
        acc = self.storage.get_account(acc_id)
        if not acc:
            VitreAlert.warning(
                parent=self,
                title=_("No Account Found"),
                message=_("Please add an email account first to save drafts."),
                theme=getattr(self, "theme", None)
            )
            return

        msg = MailMessage(
            id="",
            account_id=acc_id,
            folder=FolderType.DRAFTS,
            sender_name=acc.name,
            sender_email=acc.email,
            recipient_email=self.to_input.text().strip(),
            subject=self.subject_input.text().strip() or _("(Draft)"),
            body_text=self.editor.toPlainText(),
            body_html=self.editor.toHtml(),
            is_read=True,
            attachments=list(self.attached_files),
        )
        self.storage.save_message(msg)
        self.draft_saved.emit(msg)


class MailContentPane(QFrame):
    """
    Rightmost pane in the 3-pane layout.
    Displays action toolbar, frameless email reader, attachments,
    quick reply, and switches seamlessly to the inline composer.
    """
    reply_requested = Signal(object, bool)   # (MailMessage, reply_all)
    forward_requested = Signal(object)      # MailMessage
    delete_requested = Signal(str)          # msg_id
    archive_requested = Signal(str)         # msg_id
    star_toggled = Signal(str)              # msg_id
    compose_requested = Signal()
    add_account_requested = Signal()
    mail_sent = Signal(MailMessage)
    inline_message_sent = Signal(MailMessage)

    def __init__(self, storage: MailStorage, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.setObjectName("mailContentPane")
        self.setStyleSheet("""
            QFrame#mailContentPane {
                background: rgba(15, 23, 42, 0.4);
            }
        """)

        self.current_message: Optional[MailMessage] = None
        self.mail_sent.connect(lambda m: self.inline_message_sent.emit(m))

        self._init_ui()
        self.show_empty_state()

    def _init_ui(self):
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # QStackedWidget to toggle between Reader and Inline Composer
        self.stack = QStackedWidget(self)
        self.root_layout.addWidget(self.stack)

        # -------------------------------------------------------------
        # PAGE 0: Mail Reader View (contains Empty State or Reader)
        # -------------------------------------------------------------
        self.reader_page = QWidget(self)
        reader_page_layout = QVBoxLayout(self.reader_page)
        reader_page_layout.setContentsMargins(0, 0, 0, 0)
        reader_page_layout.setSpacing(0)

        # Empty State
        self.empty_widget = QWidget(self.reader_page)
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(16)

        icon_box = QFrame(self.empty_widget)
        icon_box.setFixedSize(80, 80)
        icon_box.setStyleSheet("""
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 40px;
        """)
        ib_layout = QVBoxLayout(icon_box)
        ib_layout.setContentsMargins(0, 0, 0, 0)
        big_mail_icon = QLabel(icon_box)
        big_mail_icon.setAlignment(Qt.AlignCenter)
        big_mail_icon.setPixmap(SvgIconHelper.pixmap("mail", color="#38bdf8", size=36))
        big_mail_icon.setStyleSheet("border: none; background: transparent;")
        ib_layout.addWidget(big_mail_icon)
        empty_layout.addWidget(icon_box, 0, Qt.AlignCenter)

        self.empty_title = QLabel(_("Select an Email"), self.empty_widget)
        self.empty_title.setAlignment(Qt.AlignCenter)
        self.empty_title.setStyleSheet("color: #f8fafc; font-size: 18px; font-weight: 700; border: none; background: transparent;")
        empty_layout.addWidget(self.empty_title)

        self.empty_desc = QLabel(_("Click a message from the list on the left to view its content, attachments, and reply options."), self.empty_widget)
        self.empty_desc.setAlignment(Qt.AlignCenter)
        self.empty_desc.setStyleSheet("color: #94a3b8; font-size: 13px; line-height: 1.5; border: none; background: transparent;")
        empty_layout.addWidget(self.empty_desc)

        self.empty_action_btn = QPushButton(_("Write New Email"), self.empty_widget)
        self.empty_action_btn.setCursor(Qt.PointingHandCursor)
        self.empty_action_btn.setFixedHeight(36)
        self.empty_action_btn.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.15);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.4);
                border-radius: 8px;
                padding: 0 18px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.25);
                color: #ffffff;
            }
        """)
        self.empty_action_btn.clicked.connect(self._on_empty_action_clicked)
        empty_layout.addWidget(self.empty_action_btn, 0, Qt.AlignCenter)

        reader_page_layout.addWidget(self.empty_widget, 1)

        # Reader Container
        self.reader_widget = QWidget(self.reader_page)
        reader_layout = QVBoxLayout(self.reader_widget)
        reader_layout.setContentsMargins(0, 0, 0, 0)
        reader_layout.setSpacing(0)

        # 1. Action Toolbar
        self.toolbar_frame = QFrame(self.reader_widget)
        self.toolbar_frame.setFixedHeight(44)
        self.toolbar_frame.setStyleSheet("""
            QFrame {
                background: rgba(15, 23, 42, 0.65);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)
        tb_layout = QHBoxLayout(self.toolbar_frame)
        tb_layout.setContentsMargins(16, 4, 16, 4)
        tb_layout.setSpacing(6)

        # Reply
        self.reply_btn = self._create_tb_btn("reply", _("Reply"))
        self.reply_btn.clicked.connect(lambda: self._on_reply(False))
        tb_layout.addWidget(self.reply_btn)

        # Reply All
        self.reply_all_btn = self._create_tb_btn("reply_all", _("Reply All"))
        self.reply_all_btn.clicked.connect(lambda: self._on_reply(True))
        tb_layout.addWidget(self.reply_all_btn)

        # Forward
        self.forward_btn = self._create_tb_btn("forward_mail", _("Forward"))
        self.forward_btn.clicked.connect(self._on_forward)
        tb_layout.addWidget(self.forward_btn)

        # Separator
        sep1 = QFrame(self.toolbar_frame)
        sep1.setFixedSize(1, 18)
        sep1.setStyleSheet("background: rgba(255, 255, 255, 0.12);")
        tb_layout.addWidget(sep1)

        # Star toggle
        self.star_tb_btn = self._create_tb_btn("star", _("Star"))
        self.star_tb_btn.clicked.connect(self._on_star)
        tb_layout.addWidget(self.star_tb_btn)

        # Archive
        self.archive_btn = self._create_tb_btn("archive", _("Archive"))
        self.archive_btn.clicked.connect(self._on_archive)
        tb_layout.addWidget(self.archive_btn)

        # Delete
        self.delete_btn = self._create_tb_btn("trash", _("Delete"))
        self.delete_btn.clicked.connect(self._on_delete)
        tb_layout.addWidget(self.delete_btn)

        tb_layout.addStretch(1)

        # More Actions (...)
        self.more_btn = self._create_tb_btn("sliders", _("More Actions"))
        self.more_btn.clicked.connect(self._show_more_menu)
        tb_layout.addWidget(self.more_btn)

        reader_layout.addWidget(self.toolbar_frame)

        # 2. Main Content Scroll Area
        content_scroll = QScrollArea(self.reader_widget)
        content_scroll.setWidgetResizable(True)
        content_scroll.setFrameShape(QFrame.NoFrame)
        content_scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                width: 6px;
                background: transparent;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.15);
                border-radius: 3px;
                min-height: 24px;
            }
        """)

        scroll_body = QWidget()
        scroll_body.setStyleSheet("background: transparent;")
        body_layout = QVBoxLayout(scroll_body)
        body_layout.setContentsMargins(24, 18, 24, 18)
        body_layout.setSpacing(14)

        # Subject Title
        self.subject_lbl = QLabel(scroll_body)
        self.subject_lbl.setWordWrap(True)
        self.subject_lbl.setStyleSheet("color: #f8fafc; font-size: 20px; font-weight: 700; line-height: 1.3; border: none; background: transparent;")
        body_layout.addWidget(self.subject_lbl)

        # Sender & Recipient Header Area (CLEAN, FRAMELESS, NO BORDERS!)
        header_area = QWidget(scroll_body)
        header_area.setStyleSheet("background: transparent; border: none;")
        h_layout = QHBoxLayout(header_area)
        h_layout.setContentsMargins(0, 2, 0, 2)
        h_layout.setSpacing(12)

        # Sender avatar
        self.header_avatar = QFrame(header_area)
        self.header_avatar.setFixedSize(40, 40)
        av_layout = QVBoxLayout(self.header_avatar)
        av_layout.setContentsMargins(0, 0, 0, 0)
        self.header_avatar_lbl = QLabel(self.header_avatar)
        self.header_avatar_lbl.setAlignment(Qt.AlignCenter)
        self.header_avatar_lbl.setStyleSheet("color: #ffffff; font-weight: 700; font-size: 14px; border: none; background: transparent;")
        av_layout.addWidget(self.header_avatar_lbl)
        h_layout.addWidget(self.header_avatar)

        # Sender details
        meta_layout = QVBoxLayout()
        meta_layout.setSpacing(2)
        meta_layout.setContentsMargins(0, 0, 0, 0)

        sender_row = QHBoxLayout()
        sender_row.setSpacing(8)
        self.sender_name_lbl = QLabel(header_area)
        self.sender_name_lbl.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: 700; border: none; background: transparent;")
        sender_row.addWidget(self.sender_name_lbl)

        self.sender_email_lbl = QLabel(header_area)
        self.sender_email_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; border: none; background: transparent;")
        sender_row.addWidget(self.sender_email_lbl, 1)

        self.date_full_lbl = QLabel(header_area)
        self.date_full_lbl.setStyleSheet("color: #64748b; font-size: 11.5px; border: none; background: transparent;")
        sender_row.addWidget(self.date_full_lbl)
        meta_layout.addLayout(sender_row)

        # To row + Account pill
        to_row = QHBoxLayout()
        to_row.setSpacing(8)
        self.to_lbl = QLabel(header_area)
        self.to_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; border: none; background: transparent;")
        to_row.addWidget(self.to_lbl, 1)

        self.account_badge = QLabel(header_area)
        self.account_badge.setStyleSheet("""
            QLabel {
                background: rgba(56, 189, 248, 0.12);
                color: #38bdf8;
                border-radius: 4px;
                padding: 1px 6px;
                font-size: 11px;
                font-weight: 600;
                border: none;
            }
        """)
        to_row.addWidget(self.account_badge)

        meta_layout.addLayout(to_row)
        h_layout.addLayout(meta_layout, 1)

        body_layout.addWidget(header_area)

        # Divider line
        divider = QFrame(scroll_body)
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: none;")
        body_layout.addWidget(divider)

        # Attachments Container (Clean, frameless outer, beautiful chips)
        self.attachments_box = QWidget(scroll_body)
        self.attachments_box.setStyleSheet("background: transparent; border: none;")
        self.att_box_layout = QVBoxLayout(self.attachments_box)
        self.att_box_layout.setContentsMargins(0, 4, 0, 4)
        self.att_box_layout.setSpacing(8)

        self.att_title_lbl = QLabel(self.attachments_box)
        self.att_title_lbl.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 700; border: none; background: transparent;")
        self.att_box_layout.addWidget(self.att_title_lbl)

        self.att_chips_layout = QHBoxLayout()
        self.att_chips_layout.setSpacing(8)
        self.att_chips_layout.setContentsMargins(0, 0, 0, 0)
        self.att_box_layout.addLayout(self.att_chips_layout)

        body_layout.addWidget(self.attachments_box)

        # Rich Email Body (HTML viewer)
        self.body_browser = QTextBrowser(scroll_body)
        self.body_browser.setOpenExternalLinks(True)
        self.body_browser.setFrameShape(QFrame.NoFrame)
        self.body_browser.setStyleSheet("""
            QTextBrowser {
                background: transparent;
                color: #e2e8f0;
                font-size: 13.5px;
                line-height: 1.6;
                selection-background-color: rgba(56, 189, 248, 0.3);
                border: none;
            }
        """)
        body_layout.addWidget(self.body_browser, 1)

        content_scroll.setWidget(scroll_body)
        reader_layout.addWidget(content_scroll, 1)

        # 3. Bottom Quick Reply Bar
        self.reply_bar = QFrame(self.reader_widget)
        self.reply_bar.setFixedHeight(50)
        self.reply_bar.setStyleSheet("""
            QFrame {
                background: rgba(15, 23, 42, 0.65);
                border-top: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)
        rb_layout = QHBoxLayout(self.reply_bar)
        rb_layout.setContentsMargins(16, 6, 16, 6)
        rb_layout.setSpacing(10)

        self.quick_input = QLineEdit(self.reply_bar)
        self.quick_input.setPlaceholderText(_("Quick reply..."))
        self.quick_input.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding-left: 12px;
                padding-right: 12px;
                font-size: 12.5px;
            }
            QLineEdit:focus {
                background: rgba(255, 255, 255, 0.09);
                border-color: #38bdf8;
            }
        """)
        self.quick_input.returnPressed.connect(self._send_quick_reply)
        rb_layout.addWidget(self.quick_input, 1)

        # Quick Send Button
        self.quick_send_btn = QPushButton(_("Reply"), self.reply_bar)
        self.quick_send_btn.setCursor(Qt.PointingHandCursor)
        self.quick_send_btn.setFixedHeight(32)
        self.quick_send_btn.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                color: #ffffff;
                border: 1px solid rgba(56, 189, 248, 0.5);
                border-radius: 6px;
                padding: 0 14px;
                font-size: 12.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #0369a1;
            }
        """)
        self.quick_send_btn.clicked.connect(self._send_quick_reply)
        rb_layout.addWidget(self.quick_send_btn)

        reader_layout.addWidget(self.reply_bar)
        reader_page_layout.addWidget(self.reader_widget, 1)

        self.stack.addWidget(self.reader_page)

        # -------------------------------------------------------------
        # PAGE 1: Inline Compose View
        # -------------------------------------------------------------
        self.compose_view = MailComposeView(self.storage, self)
        self.compose_view.mail_sent.connect(self._on_compose_sent)
        self.compose_view.draft_saved.connect(self._on_compose_draft_saved)
        self.compose_view.canceled.connect(self._on_compose_canceled)
        self.stack.addWidget(self.compose_view)

    def _create_tb_btn(self, icon_name: str, tooltip: str) -> QPushButton:
        btn = QPushButton(self.toolbar_frame)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(30)
        btn.setToolTip(tooltip)
        btn.setIcon(SvgIconHelper.icon(icon_name, color="#cbd5e1", size=14))
        btn.setIconSize(QSize(14, 14))
        btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                color: rgba(255, 255, 255, 0.85);
                font-size: 12px;
                padding-left: 8px;
                padding-right: 8px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.08);
                border-color: rgba(255, 255, 255, 0.12);
                color: #ffffff;
            }
        """)
        return btn

    def _on_empty_action_clicked(self):
        if not self.storage.get_accounts():
            self.add_account_requested.emit()
        else:
            self.compose_requested.emit()

    def show_empty_state(self):
        self.current_message = None
        self.stack.setCurrentWidget(self.reader_page)
        self.empty_widget.setVisible(True)
        self.reader_widget.setVisible(False)
        if not self.storage.get_accounts():
            self.empty_title.setText(_("Welcome to Vitre Mail"))
            self.empty_desc.setText(_("Please add an email account to get started."))
            self.empty_action_btn.setText(_("Add Account"))
        else:
            self.empty_title.setText(_("Select an Email"))
            self.empty_desc.setText(_("Click a message from the list on the left to view its content, attachments, and reply options."))
            self.empty_action_btn.setText(_("Write New Email"))

    def set_message(self, message: Optional[MailMessage]):
        self.current_message = message
        self.stack.setCurrentWidget(self.reader_page)
        if not message:
            self.show_empty_state()
            return

        self.empty_widget.setVisible(False)
        self.reader_widget.setVisible(True)

        # Subject
        self.subject_lbl.setText(message.subject or _("(No Subject)"))

        # Sender Info
        self.sender_name_lbl.setText(message.sender_name or message.sender_email)
        self.sender_email_lbl.setText(f"<{message.sender_email}>")
        self.to_lbl.setText(f"{_('To')}: {message.recipient_email}")

    def display_message(self, message: Optional[MailMessage]):
        """Alias for set_message."""
        self.set_message(message)
        if not message:
            return
        self.date_full_lbl.setText(message.formatted_full_date())

        # Account badge
        acc = self.storage.get_account(message.account_id)
        if acc:
            self.account_badge.setText(f"{acc.name} ({acc.email})")
            av_col = acc.avatar_color
        else:
            self.account_badge.setText(message.account_id)
            av_col = "#0284c7"

        # Avatar
        self.header_avatar.setStyleSheet(f"background: {av_col}; border-radius: 20px; border: none;")
        self.header_avatar_lbl.setText(message.sender_initials())

        # Star icon
        if message.is_starred:
            self.star_tb_btn.setIcon(SvgIconHelper.icon("star_filled", color="#fbbf24", size=14))
        else:
            self.star_tb_btn.setIcon(SvgIconHelper.icon("star", color="#cbd5e1", size=14))

        # Attachments
        while self.att_chips_layout.count() > 0:
            item = self.att_chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if message.attachments:
            self.attachments_box.setVisible(True)
            total_size = sum(a.size_bytes for a in message.attachments)
            total_str = f"{total_size / (1024*1024):.1f} MB" if total_size > 1024*1024 else f"{total_size / 1024:.0f} KB"
            # Using clean real bullet •
            self.att_title_lbl.setText(f"📎 {_('Attachments')} ({len(message.attachments)} dosya • {total_str})")

            for att in message.attachments:
                chip = AttachmentChip(att, self.attachments_box)
                chip.download_clicked.connect(self._on_download_attachment)
                self.att_chips_layout.addWidget(chip)
            self.att_chips_layout.addStretch(1)
        else:
            self.attachments_box.setVisible(False)

        # Message body
        if message.body_html:
            self.body_browser.setHtml(message.body_html)
        else:
            escaped = message.body_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
            self.body_browser.setHtml(f"<div style='font-family: inherit; font-size: 13.5px; color: #e2e8f0; line-height: 1.6;'>{escaped}</div>")

        # Mark message as read
        if not message.is_read:
            message.is_read = True
            self.storage.set_read_status(message.id, True)

    def open_inline_compose(self, account: Optional[Account] = None, reply_to_msg: Optional[MailMessage] = None, is_forward: bool = False):
        """Switches right pane to inline compose view."""
        self.compose_view.reset_composer(account=account, reply_to_msg=reply_to_msg, is_forward=is_forward)
        self.stack.setCurrentWidget(self.compose_view)

    def _on_compose_sent(self, msg: MailMessage):
        self.mail_sent.emit(msg)
        if self.current_message:
            self.stack.setCurrentWidget(self.reader_page)
        else:
            self.show_empty_state()

    def _on_compose_draft_saved(self, msg: MailMessage):
        self.mail_sent.emit(msg)
        if self.current_message:
            self.stack.setCurrentWidget(self.reader_page)
        else:
            self.show_empty_state()

    def _on_compose_canceled(self):
        if self.current_message:
            self.stack.setCurrentWidget(self.reader_page)
        else:
            self.show_empty_state()

    def _on_reply(self, reply_all: bool = False):
        if self.current_message:
            acc = self.storage.get_account(self.current_message.account_id)
            self.open_inline_compose(account=acc, reply_to_msg=self.current_message, is_forward=False)

    def _on_forward(self):
        if self.current_message:
            acc = self.storage.get_account(self.current_message.account_id)
            self.open_inline_compose(account=acc, reply_to_msg=self.current_message, is_forward=True)

    def _on_star(self):
        if self.current_message:
            new_star = self.storage.toggle_star(self.current_message.id)
            self.current_message.is_starred = new_star
            if new_star:
                self.star_tb_btn.setIcon(SvgIconHelper.icon("star_filled", color="#fbbf24", size=14))
            else:
                self.star_tb_btn.setIcon(SvgIconHelper.icon("star", color="#cbd5e1", size=14))
            self.star_toggled.emit(self.current_message.id)

    def _on_archive(self):
        if self.current_message:
            self.storage.move_message(self.current_message.id, FolderType.ARCHIVE)
            self.archive_requested.emit(self.current_message.id)

    def _on_delete(self):
        if self.current_message:
            self.storage.delete_message(self.current_message.id)
            self.delete_requested.emit(self.current_message.id)

    def _show_more_menu(self):
        if not self.current_message:
            return
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #0f172a;
                color: #f8fafc;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 6px;
            }
            QMenu::item {
                padding: 6px 16px;
                border-radius: 4px;
                font-size: 12.5px;
            }
            QMenu::item:selected {
                background: rgba(56, 189, 248, 0.2);
                color: #38bdf8;
            }
        """)

        act_unread = menu.addAction(_("Mark as Unread"))
        act_unread.triggered.connect(self._mark_unread)

        act_spam = menu.addAction(_("Report as Spam"))
        act_spam.triggered.connect(self._mark_spam)

        menu.exec(QCursor.pos())

    def _mark_unread(self):
        if self.current_message:
            self.storage.set_read_status(self.current_message.id, False)
            self.current_message.is_read = False

    def _mark_spam(self):
        if self.current_message:
            self.storage.move_message(self.current_message.id, FolderType.SPAM)
            self.archive_requested.emit(self.current_message.id)

    def _on_download_attachment(self, attachment: Attachment):
        dest, _selected_filter = QFileDialog.getSaveFileName(self, _("Save Attachment"), attachment.name)
        if dest:
            try:
                with open(dest, "wb") as f:
                    f.write(b"%PDF-1.4 simulated attachment file content\n" + b"x" * min(attachment.size_bytes, 1024))
                VitreAlert.information(
                    parent=self,
                    title=_("Success"),
                    message=f"'{attachment.name}' {_('successfully saved.')}",
                    theme=getattr(self, "theme", None)
                )
            except Exception as e:
                VitreAlert.warning(
                    parent=self,
                    title=_("Error"),
                    message=str(e),
                    theme=getattr(self, "theme", None)
                )

    def _send_quick_reply(self):
        text = self.quick_input.text().strip()
        if not text or not self.current_message:
            return

        orig_subj = self.current_message.subject or ""
        re_prefix = _("Re: ")
        reply_subj = orig_subj if orig_subj.lower().startswith(("re:", "ynt:")) else f"{re_prefix}{orig_subj}"

        reply_msg = MailMessage(
            id="",
            account_id=self.current_message.account_id,
            folder=FolderType.SENT,
            sender_name=_("Me"),
            sender_email=self.current_message.recipient_email,
            recipient_email=self.current_message.sender_email,
            subject=reply_subj,
            body_text=text,
            body_html=f"<p>{text}</p>",
            is_read=True,
        )
        self.storage.send_email(reply_msg)
        self.quick_input.clear()
        self.mail_sent.emit(reply_msg)
