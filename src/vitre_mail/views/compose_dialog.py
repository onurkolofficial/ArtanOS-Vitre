# -*- coding: utf-8 -*-
"""
vitre-mail - Compose Mail Dialog
Modal dialog for composing, replying to, and forwarding emails.
Supports multiple accounts, attachments, rich text formatting, and drafts.
"""

from typing import Optional, List
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTextEdit, QComboBox, QFileDialog, QFrame,
    QMessageBox, QSizePolicy, QWidget
)
from PySide6.QtGui import QFont, QTextCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_mail.core.models import Account, MailMessage, Attachment, FolderType
from src.vitre_mail.core.storage import MailStorage


class ComposeMailDialog(QDialog):
    """Rich mail composer window."""
    mail_sent = Signal(MailMessage)

    def __init__(
        self,
        storage: MailStorage,
        default_account: Optional[Account] = None,
        reply_to_msg: Optional[MailMessage] = None,
        is_forward: bool = False,
        parent=None
    ):
        super().__init__(parent)
        self.storage = storage
        self.default_account = default_account
        self.reply_to_msg = reply_to_msg
        self.is_forward = is_forward

        self.setWindowTitle(_("New Email - Vitre Mail"))
        self.resize(720, 600)
        self.setMinimumSize(560, 480)
        self.setStyleSheet("""
            QDialog {
                background: #0f172a;
                color: #f8fafc;
            }
        """)

        self.attached_files: List[Attachment] = []
        self._init_ui()
        self._prefill_if_reply()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(20, 20, 20, 16)
        root_layout.setSpacing(12)

        # 1. Header / Title
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 4)

        title_icon = QLabel(self)
        title_icon.setPixmap(SvgIconHelper.pixmap("draft", color="#38bdf8", size=20))
        header_row.addWidget(title_icon)

        title_text = _("Forward") if self.is_forward else (_("Reply") if self.reply_to_msg else _("New Mail"))
        title_lbl = QLabel(title_text, self)
        title_lbl.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 700;")
        header_row.addWidget(title_lbl, 1)

        root_layout.addLayout(header_row)

        # 2. Form Fields Frame
        form_frame = QFrame(self)
        form_frame.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
            }
        """)
        form_layout = QVBoxLayout(form_frame)
        form_layout.setContentsMargins(12, 10, 12, 10)
        form_layout.setSpacing(8)

        # Row 1: From (Kimden)
        from_row = QHBoxLayout()
        from_row.setSpacing(10)
        lbl_from = QLabel(_("From:"), form_frame)
        lbl_from.setFixedWidth(50)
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
        accounts = self.storage.get_accounts()
        if not accounts:
            self.acc_combo.addItem(_("No accounts added yet"), userData="")
            self.acc_combo.setEnabled(False)
        else:
            default_idx = 0
            for idx, acc in enumerate(accounts):
                self.acc_combo.addItem(f"{acc.name} <{acc.email}>", userData=acc.id)
                if self.default_account and acc.id == self.default_account.id:
                    default_idx = idx
            self.acc_combo.setCurrentIndex(default_idx)
        from_row.addWidget(self.acc_combo, 1)
        form_layout.addLayout(from_row)

        # Row 2: To (Kime) + CC/BCC toggles
        to_row = QHBoxLayout()
        to_row.setSpacing(10)
        lbl_to = QLabel(_("To:"), form_frame)
        lbl_to.setFixedWidth(50)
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
        lbl_cc.setFixedWidth(50)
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
        lbl_bcc.setFixedWidth(50)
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
        lbl_subj.setFixedWidth(50)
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
        cancel_btn.clicked.connect(self.reject)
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
        s_layout.addWidget(s_ic)
        s_txt = QLabel(_("Send"), send_btn)
        s_txt.setStyleSheet("color: #ffffff; font-weight: 700; font-size: 13px;")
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
        cur = self.editor.textCursor()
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

    def _prefill_if_reply(self):
        if not self.reply_to_msg:
            return

        prefix = _("Fwd: ") if self.is_forward else _("Re: ")
        subj = self.reply_to_msg.subject or ""
        if not subj.startswith(prefix) and not subj.lower().startswith(("re:", "ynt:", "fwd:", "ilt:", "fw:")):
            subj = f"{prefix}{subj}"
        self.subject_input.setText(subj)

        if not self.is_forward:
            self.to_input.setText(self.reply_to_msg.sender_email)

        # Quoted text
        quote = f"\n\n--- {_('Original Message')} ---\n"
        quote += f"{_('From')}: {self.reply_to_msg.sender_name} <{self.reply_to_msg.sender_email}>\n"
        quote += f"{_('Date')}: {self.reply_to_msg.formatted_full_date()}\n"
        quote += f"{_('Subject')}: {self.reply_to_msg.subject}\n\n"
        quote += self.reply_to_msg.body_text or ""

        self.editor.setPlainText(quote)
        self.editor.moveCursor(QTextCursor.Start)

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
        alert = VitreAlert.information(
            parent=self,
            title=_("Success"),
            message=_("Email sent successfully."),
            theme=getattr(self, "theme", None)
        )
        alert.accepted.connect(self.accept)
        alert.rejected.connect(self.accept)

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
        alert = VitreAlert.information(
            parent=self,
            title=_("Saved"),
            message=_("Message saved to drafts."),
            theme=getattr(self, "theme", None)
        )
        alert.accepted.connect(self.accept)
        alert.rejected.connect(self.accept)
