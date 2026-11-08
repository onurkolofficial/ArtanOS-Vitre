# -*- coding: utf-8 -*-
"""
vitre-mail - Add Account Dialog
Supports Outlook, Gmail, Hotmail, İş (Work/Exchange), Okul (University),
and Diğer (Custom IMAP/SMTP) with automated server presets and custom configurations.
Conforms to ArtanOS Vitre system window and frosted-glass acrylic background styling.
"""

from typing import Optional, Dict
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QFrame, QCheckBox, QMessageBox, QGridLayout,
    QWidget, QScrollArea, QSizePolicy
)
from PySide6.QtGui import QColor, QPainter

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_mail.core.models import Account, AccountType
from src.vitre_mail.core.storage import MailStorage


class ProviderCard(QPushButton):
    """Selectable card button for email provider preset."""

    def __init__(self, provider_id: str, title: str, subtitle: str, color_hex: str, icon_name: str, parent=None):
        super().__init__(parent)
        self.provider_id = provider_id
        self.title_text = title
        self.color_hex = color_hex
        self.icon_name = icon_name
        self.is_selected = False

        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(58)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        # Icon box
        self.icon_box = QFrame(self)
        self.icon_box.setFixedSize(32, 32)
        self.icon_box.setStyleSheet(f"background: {color_hex}; border-radius: 16px; border: none;")
        ib_lay = QVBoxLayout(self.icon_box)
        ib_lay.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = QLabel(self.icon_box)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color="#ffffff", size=16))
        self.icon_lbl.setStyleSheet("background: transparent; border: none;")
        ib_lay.addWidget(self.icon_lbl)
        layout.addWidget(self.icon_box)

        # Text
        txt_layout = QVBoxLayout()
        txt_layout.setSpacing(1)
        txt_layout.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(title, self)
        self.lbl_title.setStyleSheet("color: #ffffff; font-size: 12.5px; font-weight: 700; background: transparent; border: none;")
        txt_layout.addWidget(self.lbl_title)

        self.lbl_sub = QLabel(subtitle, self)
        self.lbl_sub.setStyleSheet("color: #94a3b8; font-size: 10.5px; background: transparent; border: none;")
        txt_layout.addWidget(self.lbl_sub)

        layout.addLayout(txt_layout, 1)
        self._update_style()

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self._update_style()

    def _update_style(self):
        if self.is_selected:
            self.setStyleSheet("""
                QPushButton {
                    background: rgba(56, 189, 248, 0.18);
                    border: 1.5px solid #38bdf8;
                    border-radius: 10px;
                    text-align: left;
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.04);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 10px;
                    text-align: left;
                }
                QPushButton:hover {
                    background: rgba(255, 255, 255, 0.08);
                    border-color: rgba(56, 189, 248, 0.4);
                }
            """)


class AddAccountDialog(VitreDialog):
    """
    Frosted-glass acrylic dialog for adding email accounts with presets.
    Conforms to ArtanOS Vitre system window and dialog styling.
    """
    account_added = Signal(Account)

    PRESETS = {
        AccountType.OUTLOOK: {
            "name": "Outlook / Office 365",
            "sub": "outlook.office365.com",
            "color": "#0284c7",
            "icon": "mail",
            "incoming": "outlook.office365.com",
            "in_port": 993,
            "outgoing": "smtp.office365.com",
            "out_port": 587,
        },
        AccountType.GMAIL: {
            "name": "Google Gmail",
            "sub": "imap.gmail.com",
            "color": "#ea4335",
            "icon": "mail",
            "incoming": "imap.gmail.com",
            "in_port": 993,
            "outgoing": "smtp.gmail.com",
            "out_port": 465,
        },
        AccountType.HOTMAIL: {
            "name": "Hotmail / Live",
            "sub": "outlook.office365.com",
            "color": "#0078d4",
            "icon": "mail",
            "incoming": "outlook.office365.com",
            "in_port": 993,
            "outgoing": "smtp.office365.com",
            "out_port": 587,
        },
        AccountType.WORK: {
            "name": "İş / Kurumsal",
            "sub": "Exchange / Kurumsal IMAP",
            "color": "#059669",
            "icon": "briefcase",
            "incoming": "mail.sirket.com",
            "in_port": 993,
            "outgoing": "smtp.sirket.com",
            "out_port": 587,
        },
        AccountType.SCHOOL: {
            "name": "Okul / Üniversite",
            "sub": ".edu / .edu.tr Öğrenci & Akademik",
            "color": "#7c3aed",
            "icon": "school",
            "incoming": "posta.universite.edu.tr",
            "in_port": 993,
            "outgoing": "smtp.universite.edu.tr",
            "out_port": 587,
        },
        AccountType.OTHER: {
            "name": "Diğer / Özel",
            "sub": "Standart IMAP & SMTP",
            "color": "#f59e0b",
            "icon": "globe",
            "incoming": "mail.ornek.com",
            "in_port": 993,
            "outgoing": "smtp.ornek.com",
            "out_port": 587,
        },
    }

    def __init__(self, storage: MailStorage, parent=None):
        super().__init__(
            title=_("Add New Email Account"),
            icon_name="mail",
            parent=parent,
            modal=True
        )
        self.storage = storage
        self.selected_preset: str = AccountType.OUTLOOK

        self.resize(585, 630)
        self.setMinimumSize(540, 560)

        self.provider_cards: Dict[str, ProviderCard] = {}
        self._init_ui()
        self._select_preset(AccountType.OUTLOOK)

    def _init_ui(self):
        self.content_layout.setContentsMargins(18, 12, 18, 16)
        self.content_layout.setSpacing(12)

        # Subtitle
        sub_lbl = QLabel(_("Select an email provider or configure custom IMAP/SMTP settings."), self.content_widget)
        sub_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; background: transparent; border: none;")
        self.content_layout.addWidget(sub_lbl)

        # Grid of Provider Cards
        grid = QGridLayout()
        grid.setSpacing(8)
        grid.setContentsMargins(0, 0, 0, 0)

        presets_list = [
            (AccountType.OUTLOOK, 0, 0),
            (AccountType.GMAIL, 0, 1),
            (AccountType.HOTMAIL, 1, 0),
            (AccountType.WORK, 1, 1),
            (AccountType.SCHOOL, 2, 0),
            (AccountType.OTHER, 2, 1),
        ]

        for p_key, row, col in presets_list:
            info = self.PRESETS[p_key]
            card = ProviderCard(p_key, _(info["name"]), _(info["sub"]), info["color"], info["icon"], self.content_widget)
            card.clicked.connect(lambda checked=False, k=p_key: self._select_preset(k))
            self.provider_cards[p_key] = card
            grid.addWidget(card, row, col)

        self.content_layout.addLayout(grid)

        # Credentials Form Frame
        form_frame = QFrame(self.content_widget)
        form_frame.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
            }
        """)
        form_layout = QVBoxLayout(form_frame)
        form_layout.setContentsMargins(14, 12, 14, 12)
        form_layout.setSpacing(8)

        # Name
        self.name_input = QLineEdit(form_frame)
        self.name_input.setFixedHeight(38)
        self.name_input.setPlaceholderText(_("Display Name (e.g. Onur Kol)"))
        self.name_input.setStyleSheet(self._input_style())
        form_layout.addWidget(self.name_input)

        # Email
        self.email_input = QLineEdit(form_frame)
        self.email_input.setFixedHeight(38)
        self.email_input.setPlaceholderText(_("Email Address (e.g. yourname@outlook.com)"))
        self.email_input.setStyleSheet(self._input_style())
        form_layout.addWidget(self.email_input)

        # Password
        self.pwd_input = QLineEdit(form_frame)
        self.pwd_input.setFixedHeight(38)
        self.pwd_input.setEchoMode(QLineEdit.Password)
        self.pwd_input.setPlaceholderText(_("Password or App Password"))
        self.pwd_input.setStyleSheet(self._input_style())
        form_layout.addWidget(self.pwd_input)

        # Advanced Toggle Button
        self.adv_btn = QPushButton(f"▼ {_('Advanced Server Settings (IMAP / SMTP)')}", form_frame)
        self.adv_btn.setCursor(Qt.PointingHandCursor)
        self.adv_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #38bdf8;
                border: none;
                text-align: left;
                font-size: 11.5px;
                font-weight: 600;
                padding: 2px 0;
            }
            QPushButton:hover {
                text-decoration: underline;
            }
        """)
        self.adv_btn.clicked.connect(self._toggle_advanced)
        form_layout.addWidget(self.adv_btn)

        # Advanced Box (collapsible)
        self.adv_box = QWidget(form_frame)
        adv_layout = QVBoxLayout(self.adv_box)
        adv_layout.setContentsMargins(0, 2, 0, 0)
        adv_layout.setSpacing(8)

        # Incoming IMAP
        in_row = QHBoxLayout()
        in_row.setSpacing(8)
        self.in_host = QLineEdit(self.adv_box)
        self.in_host.setFixedHeight(38)
        self.in_host.setPlaceholderText(_("Incoming IMAP Server"))
        self.in_host.setStyleSheet(self._input_style())
        in_row.addWidget(self.in_host, 1)

        self.in_port = QLineEdit("993", self.adv_box)
        self.in_port.setFixedWidth(68)
        self.in_port.setFixedHeight(38)
        self.in_port.setAlignment(Qt.AlignCenter)
        self.in_port.setStyleSheet(self._port_input_style())
        in_row.addWidget(self.in_port)
        adv_layout.addLayout(in_row)

        # Outgoing SMTP
        out_row = QHBoxLayout()
        out_row.setSpacing(8)
        self.out_host = QLineEdit(self.adv_box)
        self.out_host.setFixedHeight(38)
        self.out_host.setPlaceholderText(_("Outgoing SMTP Server"))
        self.out_host.setStyleSheet(self._input_style())
        out_row.addWidget(self.out_host, 1)

        self.out_port = QLineEdit("587", self.adv_box)
        self.out_port.setFixedWidth(68)
        self.out_port.setFixedHeight(38)
        self.out_port.setAlignment(Qt.AlignCenter)
        self.out_port.setStyleSheet(self._port_input_style())
        out_row.addWidget(self.out_port)
        adv_layout.addLayout(out_row)

        # SSL
        self.ssl_cb = QCheckBox(_("Use SSL / TLS Encryption"), self.adv_box)
        self.ssl_cb.setChecked(True)
        self.ssl_cb.setStyleSheet("color: #cbd5e1; font-size: 11.5px; background: transparent; border: none;")
        adv_layout.addWidget(self.ssl_cb)

        self.adv_box.setVisible(False)
        form_layout.addWidget(self.adv_box)

        self.content_layout.addWidget(form_frame)

        # Footer Buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.setContentsMargins(0, 4, 0, 0)

        cancel_btn = QPushButton(_("Cancel"), self.content_widget)
        cancel_btn.setFixedHeight(36)
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                color: rgba(255, 255, 255, 0.75);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 0 18px;
                font-size: 12.5px;
                font-weight: 500;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
                color: #ffffff;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        footer.addWidget(cancel_btn)

        footer.addStretch(1)

        save_btn = QPushButton(_("Add Account"), self.content_widget)
        save_btn.setFixedHeight(36)
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0284c7, stop:1 #38bdf8);
                color: #ffffff;
                font-size: 12.5px;
                font-weight: 600;
                border: 1px solid rgba(56, 189, 248, 0.6);
                border-radius: 8px;
                padding: 0 20px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0369a1, stop:1 #0284c7);
            }
        """)
        save_btn.clicked.connect(self._save_account)
        footer.addWidget(save_btn)

        self.content_layout.addLayout(footer)

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
            mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        except Exception:
            blur_on = True
            mode = "dark"

        is_light = (mode == "light")
        if is_light:
            tint = QColor(248, 250, 252, 175)
            border_col = QColor(2, 132, 199, 210) if self.isActiveWindow() else QColor(0, 0, 0, 30)
        else:
            tint = QColor(15, 20, 30, 170)
            border_col = QColor(56, 189, 248, 210) if self.isActiveWindow() else QColor(255, 255, 255, 30)

        border_w = 2.0 if self.isActiveWindow() else 1.0
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border_col,
            corner_radius=14,
            blur_enabled=blur_on,
            border_width=border_w
        )

    def _input_style(self) -> str:
        return """
            QLineEdit {
                background: rgba(255, 255, 255, 0.05);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding: 0 12px;
                font-size: 13px;
                selection-background-color: #0284c7;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
                background: rgba(255, 255, 255, 0.08);
            }
            QLineEdit:hover {
                border-color: rgba(255, 255, 255, 0.18);
            }
        """

    def _port_input_style(self) -> str:
        return """
            QLineEdit {
                background: rgba(255, 255, 255, 0.05);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding: 0 4px;
                font-size: 13px;
                font-weight: 500;
                selection-background-color: #0284c7;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
                background: rgba(255, 255, 255, 0.08);
            }
            QLineEdit:hover {
                border-color: rgba(255, 255, 255, 0.18);
            }
        """

    def _select_preset(self, preset_key: str):
        self.selected_preset = preset_key
        for k, card in self.provider_cards.items():
            card.set_selected(k == preset_key)

        info = self.PRESETS.get(preset_key, self.PRESETS[AccountType.OTHER])

        from src.vitre_locales import get_language
        is_tr = (get_language() == "tr")

        in_host = info["incoming"]
        out_host = info["outgoing"]
        if not is_tr:
            in_host = (
                in_host.replace("mail.sirket.com", "mail.company.com")
                .replace("posta.universite.edu.tr", "mail.university.edu")
                .replace("mail.ornek.com", "mail.example.com")
            )
            out_host = (
                out_host.replace("smtp.sirket.com", "smtp.company.com")
                .replace("smtp.universite.edu.tr", "smtp.university.edu")
                .replace("smtp.ornek.com", "smtp.example.com")
            )

        self.in_host.setText(in_host)
        self.in_port.setText(str(info["in_port"]))
        self.out_host.setText(out_host)
        self.out_port.setText(str(info["out_port"]))

        # Email placeholder hint
        if is_tr:
            hint = {
                AccountType.OUTLOOK: "ornek@outlook.com",
                AccountType.GMAIL: "ornek@gmail.com",
                AccountType.HOTMAIL: "ornek@hotmail.com",
                AccountType.WORK: "ad.soyad@sirketiniz.com",
                AccountType.SCHOOL: "ogrenci@universite.edu.tr",
            }.get(preset_key, "adiniz@alanadiniz.com")
            eg_text = "örn."
        else:
            hint = {
                AccountType.OUTLOOK: "user@outlook.com",
                AccountType.GMAIL: "user@gmail.com",
                AccountType.HOTMAIL: "user@hotmail.com",
                AccountType.WORK: "user@company.com",
                AccountType.SCHOOL: "student@university.edu",
            }.get(preset_key, "user@example.com")
            eg_text = "e.g."

        self.email_input.setPlaceholderText(f"{_('Email Address')} ({eg_text} {hint})")

    def _toggle_advanced(self):
        vis = not self.adv_box.isVisible()
        self.adv_box.setVisible(vis)
        arrow = "▲" if vis else "▼"
        self.adv_btn.setText(f"{arrow} {_('Advanced Server Settings (IMAP / SMTP)')}")

    def _save_account(self):
        email = self.email_input.text().strip()
        if not email or "@" not in email:
            VitreAlert.warning(
                parent=self,
                title=_("Invalid Email"),
                message=_("Please enter a valid email address."),
                theme=self.theme
            )
            self.email_input.setFocus()
            return

        name = self.name_input.text().strip() or email.split("@")[0].capitalize()
        pwd = self.pwd_input.text()

        try:
            in_p = int(self.in_port.text().strip())
            out_p = int(self.out_port.text().strip())
        except ValueError:
            in_p, out_p = 993, 587

        info = self.PRESETS.get(self.selected_preset, self.PRESETS[AccountType.OTHER])

        account = Account(
            id="",
            name=name,
            email=email,
            type=self.selected_preset,
            avatar_color=info["color"],
            incoming_server=self.in_host.text().strip() or info["incoming"],
            incoming_port=in_p,
            outgoing_server=self.out_host.text().strip() or info["outgoing"],
            outgoing_port=out_p,
            use_ssl=self.ssl_cb.isChecked(),
            password=pwd,
        )

        saved = self.storage.add_account(account)
        self.account_added.emit(saved)
        alert = VitreAlert.information(
            parent=self,
            title=_("Account Added"),
            message=f"'{saved.email}' {_('account was successfully added and synchronized.')}",
            theme=self.theme
        )
        alert.accepted.connect(self.accept)
        alert.rejected.connect(self.accept)


class ManageAccountsDialog(VitreDialog):
    """
    Frosted-glass acrylic dialog for viewing and managing (removing) email accounts.
    Conforms to ArtanOS Vitre system window and dialog styling.
    """
    account_removed = Signal(str)
    add_account_requested = Signal()

    def __init__(self, storage: MailStorage, parent=None):
        super().__init__(
            title=_("Manage Accounts"),
            icon_name="settings",
            parent=parent,
            modal=True
        )
        self.storage = storage
        self.resize(540, 480)
        self.setMinimumSize(460, 380)

        self._init_ui()
        self._populate_accounts()

    def _init_ui(self):
        self.content_layout.setContentsMargins(18, 12, 18, 16)
        self.content_layout.setSpacing(12)

        # Subtitle
        sub_lbl = QLabel(_("View and manage your configured email accounts."), self.content_widget)
        sub_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; background: transparent; border: none;")
        self.content_layout.addWidget(sub_lbl)

        # Scroll Area for accounts list
        scroll_area = QScrollArea(self.content_widget)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                width: 4px;
                background: transparent;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.15);
                border-radius: 2px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 4, 0, 4)
        self.cards_layout.setSpacing(8)

        scroll_area.setWidget(self.cards_container)
        self.content_layout.addWidget(scroll_area, 1)

        # Footer Buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.setContentsMargins(0, 4, 0, 0)

        # "+ Yeni Hesap Ekle" button
        self.add_btn = QPushButton(self.content_widget)
        self.add_btn.setFixedHeight(36)
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.12);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.35);
                border-radius: 8px;
                padding: 0 16px;
                font-size: 12.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.22);
                border-color: #38bdf8;
                color: #ffffff;
            }
        """)
        add_b_lay = QHBoxLayout(self.add_btn)
        add_b_lay.setContentsMargins(10, 0, 10, 0)
        add_b_lay.setSpacing(6)
        add_ic = QLabel(self.add_btn)
        add_ic.setPixmap(SvgIconHelper.pixmap("plus", color="#38bdf8", size=13))
        add_ic.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        add_ic.setStyleSheet("border: none; background: transparent;")
        add_b_lay.addWidget(add_ic)
        add_lbl = QLabel(_("Add New Account"), self.add_btn)
        add_lbl.setStyleSheet("color: inherit; font-size: 12.5px; font-weight: 600; border: none; background: transparent;")
        add_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        add_b_lay.addWidget(add_lbl)

        self.add_btn.clicked.connect(self._on_add_account_clicked)
        footer.addWidget(self.add_btn)

        footer.addStretch(1)

        # "Kapat" button
        close_btn = QPushButton(_("Close"), self.content_widget)
        close_btn.setFixedHeight(36)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: rgba(255, 255, 255, 0.85);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 0 20px;
                font-size: 12.5px;
                font-weight: 500;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)

        self.content_layout.addLayout(footer)

    def _populate_accounts(self):
        # Clear existing cards
        while self.cards_layout.count() > 0:
            it = self.cards_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        accounts = self.storage.get_accounts()
        if not accounts:
            empty_box = QFrame(self.cards_container)
            empty_box.setStyleSheet("background: transparent; border: none;")
            eb_lay = QVBoxLayout(empty_box)
            eb_lay.setAlignment(Qt.AlignCenter)
            eb_lay.setSpacing(10)
            eb_lay.setContentsMargins(0, 30, 0, 30)

            ic = QLabel(empty_box)
            ic.setPixmap(SvgIconHelper.pixmap("mail", color="#64748b", size=36))
            ic.setAlignment(Qt.AlignCenter)
            ic.setStyleSheet("border: none; background: transparent;")
            eb_lay.addWidget(ic)

            lbl = QLabel(_("No registered accounts found"), empty_box)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("color: #94a3b8; font-size: 13px; font-weight: 600; border: none; background: transparent;")
            eb_lay.addWidget(lbl)

            self.cards_layout.addWidget(empty_box)
            self.cards_layout.addStretch(1)
            return

        for acc in accounts:
            card = self._create_account_card(acc)
            self.cards_layout.addWidget(card)

        self.cards_layout.addStretch(1)

    def _create_account_card(self, acc: Account) -> QFrame:
        card = QFrame(self.cards_container)
        card.setFixedHeight(68)
        card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
            }
            QFrame:hover {
                background: rgba(255, 255, 255, 0.07);
                border-color: rgba(255, 255, 255, 0.14);
            }
        """)
        lay = QHBoxLayout(card)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)

        # Avatar circle with initial or color
        avatar = QFrame(card)
        avatar.setFixedSize(38, 38)
        avatar.setStyleSheet(f"background: {acc.avatar_color}; border-radius: 19px; border: none;")
        av_lay = QVBoxLayout(avatar)
        av_lay.setContentsMargins(0, 0, 0, 0)
        av_lbl = QLabel(avatar)
        av_lbl.setAlignment(Qt.AlignCenter)
        av_lbl.setPixmap(SvgIconHelper.pixmap("mail", color="#ffffff", size=18))
        av_lbl.setStyleSheet("background: transparent; border: none;")
        av_lay.addWidget(av_lbl)
        lay.addWidget(avatar)

        # Text Info
        txt_box = QVBoxLayout()
        txt_box.setSpacing(2)
        txt_box.setContentsMargins(0, 0, 0, 0)

        # Top row: Name & Provider badge
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        top_row.setContentsMargins(0, 0, 0, 0)

        name_lbl = QLabel(acc.name, card)
        name_lbl.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: 700; background: transparent; border: none;")
        top_row.addWidget(name_lbl)

        type_lbl = QLabel(acc.type.upper(), card)
        type_lbl.setStyleSheet("""
            color: #38bdf8;
            font-size: 9.5px;
            font-weight: 700;
            background: rgba(56, 189, 248, 0.15);
            border: 1px solid rgba(56, 189, 248, 0.3);
            border-radius: 4px;
            padding: 1px 5px;
        """)
        top_row.addWidget(type_lbl)
        top_row.addStretch(1)
        txt_box.addLayout(top_row)

        # Email and message count
        msg_count = len(self.storage.get_messages(account_id=acc.id))
        sub_text = f"{acc.email}  •  {msg_count} {_('messages')}"
        sub_lbl = QLabel(sub_text, card)
        sub_lbl.setStyleSheet("color: #94a3b8; font-size: 11.5px; background: transparent; border: none;")
        txt_box.addWidget(sub_lbl)

        lay.addLayout(txt_box, 1)

        # Destructive "Kaldır" (Remove) Button
        remove_btn = QPushButton(card)
        remove_btn.setCursor(Qt.PointingHandCursor)
        remove_btn.setFixedHeight(32)
        remove_btn.setToolTip(_("Remove Account"))
        remove_btn.setStyleSheet("""
            QPushButton {
                background: rgba(239, 68, 68, 0.1);
                color: #f87171;
                border: 1px solid rgba(239, 68, 68, 0.25);
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #dc2626;
                color: #ffffff;
                border-color: #b91c1c;
            }
            QPushButton:pressed {
                background: #b91c1c;
            }
        """)
        r_lay = QHBoxLayout(remove_btn)
        r_lay.setContentsMargins(8, 0, 8, 0)
        r_lay.setSpacing(6)

        r_icon = QLabel(remove_btn)
        r_icon.setPixmap(SvgIconHelper.pixmap("trash", color="#ef4444", size=12))
        r_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        r_icon.setStyleSheet("border: none; background: transparent;")
        r_lay.addWidget(r_icon)

        r_text = QLabel(_("Remove"), remove_btn)
        r_text.setStyleSheet("color: inherit; font-size: 12px; font-weight: 600; border: none; background: transparent;")
        r_text.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        r_lay.addWidget(r_text)

        remove_btn.clicked.connect(lambda checked=False, a=acc: self._confirm_and_remove(a))
        lay.addWidget(remove_btn)

        return card

    def _confirm_and_remove(self, account: Account):
        alert = VitreAlert.question(
            parent=self,
            title=_("Remove Account"),
            message=_("Are you sure you want to remove '{email}'?\nAll local emails belonging to this account will be permanently deleted.").format(email=account.email),
            ok_text=_("Remove"),
            danger=True,
        )
        def _do_remove():
            self.storage.remove_account(account.id)
            self.account_removed.emit(account.id)
            self._populate_accounts()

        alert.accepted.connect(_do_remove)
        return alert

    def _on_add_account_clicked(self):
        add_dlg = AddAccountDialog(self.storage, parent=self)
        def _on_added(acc: Account):
            self._populate_accounts()
            self.add_account_requested.emit()
        add_dlg.account_added.connect(_on_added)
        add_dlg.exec()

