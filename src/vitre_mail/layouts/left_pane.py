# -*- coding: utf-8 -*-
"""
vitre-mail - Left Pane: Accounts & Collapsible Folders Navigation
Outlook-style tree navigation where folders are nested under each email account
with expandable/collapsible chevron controls, unread badges, and unified inbox.
"""

from typing import Optional, List, Dict
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QWidget, QSizePolicy
)
from PySide6.QtGui import QColor, QFont, QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_mail.core.models import Account, AccountType, FolderType
from src.vitre_mail.core.storage import MailStorage


class FolderItemButton(QPushButton):
    """Sub-item representing an individual folder nested under an account."""

    def __init__(self, folder_id: str, title: str, icon_name: str, parent=None):
        super().__init__(parent)
        self.folder_id = folder_id
        self.title_text = title
        self.icon_name = icon_name
        self.is_active = False

        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(32)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 0, 10, 0)
        layout.setSpacing(8)

        # Icon
        self.icon_label = QLabel(self)
        self.icon_label.setFixedSize(15, 15)
        self.icon_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.icon_label.setStyleSheet("border: none; background: transparent;")
        layout.addWidget(self.icon_label)

        # Title
        self.text_label = QLabel(title, self)
        self.text_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.text_label.setStyleSheet("color: rgba(255, 255, 255, 0.75); font-size: 12.5px; font-weight: 500; border: none; background: transparent;")
        layout.addWidget(self.text_label, 1)

        # Unread Badge Pill
        self.badge_label = QLabel(self)
        self.badge_label.setFixedHeight(17)
        self.badge_label.setMinimumWidth(17)
        self.badge_label.setAlignment(Qt.AlignCenter)
        self.badge_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.badge_label.setStyleSheet("""
            QLabel {
                background: #38bdf8;
                color: #0f172a;
                font-size: 10.5px;
                font-weight: 700;
                border-radius: 8px;
                padding: 0 5px;
                border: none;
            }
        """)
        self.badge_label.setVisible(False)
        layout.addWidget(self.badge_label)

        self._update_appearance()

    def set_active(self, active: bool):
        self.is_active = active
        self._update_appearance()

    def set_badge(self, count: int):
        if count > 0:
            self.badge_label.setText(str(count) if count < 100 else "99+")
            self.badge_label.setVisible(True)
        else:
            self.badge_label.setVisible(False)

    def _update_appearance(self):
        color = "#38bdf8" if self.is_active else "#94a3b8"
        pix = SvgIconHelper.pixmap(self.icon_name, color=color, size=14)
        self.icon_label.setPixmap(pix)

        if self.is_active:
            self.setStyleSheet("""
                QPushButton {
                    background: rgba(56, 189, 248, 0.16);
                    border: 1px solid rgba(56, 189, 248, 0.35);
                    border-radius: 6px;
                    text-align: left;
                }
            """)
            self.text_label.setStyleSheet("color: #ffffff; font-size: 12.5px; font-weight: 600; border: none; background: transparent;")
        else:
            self.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                    text-align: left;
                }
                QPushButton:hover {
                    background: rgba(255, 255, 255, 0.06);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                }
            """)
            self.text_label.setStyleSheet("color: rgba(255, 255, 255, 0.75); font-size: 12.5px; font-weight: 500; border: none; background: transparent;")


class AccountHeaderButton(QPushButton):
    """
    Expandable header button for an account.
    Displays chevron (> or v), provider icon/dot, account address, and unread count.
    """
    toggled = Signal(bool)
    remove_account_requested = Signal(object) # Account
    manage_accounts_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, account: Account, parent=None):
        super().__init__(parent)
        self.account = account
        self.is_expanded = False
        self.is_active = False

        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(34)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 4, 0)
        layout.setSpacing(6)

        # Chevron arrow icon
        self.chevron_lbl = QLabel(self)
        self.chevron_lbl.setFixedSize(14, 14)
        self.chevron_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.chevron_lbl.setStyleSheet("border: none; background: transparent;")
        layout.addWidget(self.chevron_lbl)

        # Provider icon / avatar dot
        self.dot = QFrame(self)
        self.dot.setFixedSize(8, 8)
        self.dot.setStyleSheet(f"background: {account.avatar_color}; border-radius: 4px; border: none;")
        self.dot.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.dot)

        # Account address (elided text)
        self.text_lbl = QLabel(account.email, self)
        self.text_lbl.setToolTip(f"{account.name} <{account.email}>")
        self.text_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.text_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.text_lbl.setStyleSheet("color: #f8fafc; font-size: 12.5px; font-weight: 600; border: none; background: transparent;")
        layout.addWidget(self.text_lbl, 1)

        # Unread count badge
        self.badge_lbl = QLabel(self)
        self.badge_lbl.setFixedHeight(16)
        self.badge_lbl.setMinimumWidth(16)
        self.badge_lbl.setAlignment(Qt.AlignCenter)
        self.badge_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.badge_lbl.setStyleSheet("""
            QLabel {
                background: rgba(56, 189, 248, 0.2);
                color: #38bdf8;
                font-size: 10px;
                font-weight: 700;
                border-radius: 8px;
                padding: 0 4px;
                border: none;
            }
        """)
        self.badge_lbl.setVisible(False)
        layout.addWidget(self.badge_lbl)

        # Options button (3 dots ···)
        self.options_btn = QPushButton(self)
        self.options_btn.setFixedSize(20, 20)
        self.options_btn.setCursor(Qt.PointingHandCursor)
        self.options_btn.setToolTip(_("Account Options"))
        self.options_btn.setText("···")
        self.options_btn.setAttribute(Qt.WA_NoMousePropagation, True)
        self.options_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #94a3b8;
                border: 1px solid transparent;
                border-radius: 4px;
                font-size: 13px;
                font-weight: 700;
                padding-bottom: 2px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
                border: 1px solid rgba(255, 255, 255, 0.18);
                color: #ffffff;
            }
        """)
        self.options_btn.clicked.connect(self._on_options_clicked)
        layout.addWidget(self.options_btn)

        self._update_chevron()
        self._update_style()

    def contextMenuEvent(self, event):
        self._show_options_menu(event.globalPos())

    def _on_options_clicked(self):
        pos = self.options_btn.mapToGlobal(QPoint(0, self.options_btn.height()))
        self._show_options_menu(pos)

    def _show_options_menu(self, global_pos: QPoint):
        from src.vitre_ui.controls.menu import VitreMenu
        menu = VitreMenu(parent=self)

        act_remove = menu.addAction(
            SvgIconHelper.icon("trash", color="#ef4444", size=14),
            _("Remove Account")
        )
        act_remove.triggered.connect(lambda: self.remove_account_requested.emit(self.account))

        menu.addSeparator()

        act_manage = menu.addAction(
            SvgIconHelper.icon("settings", color="#38bdf8", size=14),
            _("Manage Accounts...")
        )
        act_manage.triggered.connect(self.manage_accounts_requested.emit)

        act_refresh = menu.addAction(
            SvgIconHelper.icon("refresh", color="#94a3b8", size=14),
            _("Refresh All Folders")
        )
        act_refresh.triggered.connect(self.refresh_requested.emit)

        menu.exec(global_pos)

    def set_expanded(self, expanded: bool):
        self.is_expanded = expanded
        self._update_chevron()

    def set_active(self, active: bool):
        self.is_active = active
        self._update_style()

    def set_unread_badge(self, count: int):
        if count > 0:
            self.badge_lbl.setText(str(count) if count < 100 else "99+")
            self.badge_lbl.setVisible(True)
        else:
            self.badge_lbl.setVisible(False)

    def _update_chevron(self):
        icon_name = "chevron_down" if self.is_expanded else "chevron_right"
        pix = SvgIconHelper.pixmap(icon_name, color="#94a3b8", size=11)
        self.chevron_lbl.setPixmap(pix)

    def _update_style(self):
        if self.is_active:
            self.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 6px;
                    text-align: left;
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                    text-align: left;
                }
                QPushButton:hover {
                    background: rgba(255, 255, 255, 0.05);
                }
            """)


class AccountTreeSection(QWidget):
    """
    Collapsible account section containing an AccountHeaderButton
    and a nested container for its folders.
    """
    folder_selected = Signal(object, str)  # (Account, folder_id)
    account_header_clicked = Signal(object) # Account
    remove_account_requested = Signal(object) # Account
    manage_accounts_requested = Signal()

    def __init__(self, account: Account, storage: MailStorage, is_expanded: bool = False, parent=None):
        super().__init__(parent)
        self.account = account
        self.storage = storage
        self.is_expanded = is_expanded
        self.folder_buttons: Dict[str, FolderItemButton] = {}

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 1, 0, 1)
        layout.setSpacing(1)

        # Header button
        self.header_btn = AccountHeaderButton(account, self)
        self.header_btn.set_expanded(is_expanded)
        self.header_btn.clicked.connect(self._on_header_clicked)
        self.header_btn.remove_account_requested.connect(self.remove_account_requested.emit)
        self.header_btn.manage_accounts_requested.connect(self.manage_accounts_requested.emit)
        self.header_btn.refresh_requested.connect(self.update_badges)
        layout.addWidget(self.header_btn)

        # Folders container
        self.folders_container = QWidget(self)
        self.folders_container.setStyleSheet("background: transparent;")
        folders_layout = QVBoxLayout(self.folders_container)
        folders_layout.setContentsMargins(0, 0, 0, 2)
        folders_layout.setSpacing(1)

        folders_def = [
            (FolderType.INBOX, _("Inbox"), FolderType.get_icon(FolderType.INBOX)),
            (FolderType.STARRED, _("Starred"), FolderType.get_icon(FolderType.STARRED)),
            (FolderType.SENT, _("Sent"), FolderType.get_icon(FolderType.SENT)),
            (FolderType.DRAFTS, _("Drafts"), FolderType.get_icon(FolderType.DRAFTS)),
            (FolderType.ARCHIVE, _("Archive"), FolderType.get_icon(FolderType.ARCHIVE)),
            (FolderType.SPAM, _("Spam"), FolderType.get_icon(FolderType.SPAM)),
            (FolderType.TRASH, _("Trash"), FolderType.get_icon(FolderType.TRASH)),
        ]

        for f_id, f_title, f_icon in folders_def:
            btn = FolderItemButton(f_id, f_title, f_icon, self.folders_container)
            btn.clicked.connect(lambda checked=False, fid=f_id: self._on_folder_clicked(fid))
            self.folder_buttons[f_id] = btn
            folders_layout.addWidget(btn)

        self.folders_container.setVisible(is_expanded)
        layout.addWidget(self.folders_container)

        self.update_badges()

    def toggle_expand(self):
        self.is_expanded = not self.is_expanded
        self.header_btn.set_expanded(self.is_expanded)
        self.folders_container.setVisible(self.is_expanded)

    def set_expanded(self, expanded: bool):
        self.is_expanded = expanded
        self.header_btn.set_expanded(expanded)
        self.folders_container.setVisible(expanded)

    def _on_header_clicked(self):
        self.toggle_expand()
        self.account_header_clicked.emit(self.account)

    def _on_folder_clicked(self, folder_id: str):
        self.folder_selected.emit(self.account, folder_id)

    def update_badges(self):
        counts = self.storage.get_unread_counts(self.account.id)
        # Header unread count
        inbox_count = counts.get(FolderType.INBOX, 0)
        self.header_btn.set_unread_badge(inbox_count)

        # Folder item unread counts
        for fid, btn in self.folder_buttons.items():
            btn.set_badge(counts.get(fid, 0))


class AccountsFoldersPane(QFrame):
    """
    Leftmost pane in the 3-pane layout.
    Displays Outlook-style tree of accounts with nested expandable folders.
    """
    account_and_folder_selected = Signal(object, str)  # (Account or None, folder_id)
    account_changed = Signal(object)                  # Account or None
    folder_changed = Signal(str)                     # FolderType
    compose_requested = Signal()
    add_account_requested = Signal()
    manage_accounts_requested = Signal()
    account_removed = Signal(str)                     # account_id
    refresh_requested = Signal()

    def __init__(self, storage: MailStorage, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.setObjectName("mailLeftPane")
        self.setFixedWidth(240)
        self.setStyleSheet("""
            QFrame#mailLeftPane {
                background: rgba(15, 23, 42, 0.75);
                border-right: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)

        self.selected_account: Optional[Account] = None
        self.current_folder: str = FolderType.INBOX
        self.account_sections: Dict[str, AccountTreeSection] = {}

        self._init_ui()
        self.update_badges()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(8, 12, 8, 8)
        root_layout.setSpacing(8)

        # 1. App Header / Branding
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(6, 2, 6, 4)
        header_layout.setSpacing(8)

        logo_lbl = QLabel(self)
        logo_lbl.setPixmap(SvgIconHelper.pixmap("mail", color="#38bdf8", size=20))
        logo_lbl.setStyleSheet("border: none; background: transparent;")
        header_layout.addWidget(logo_lbl)

        title_lbl = QLabel("Vitre Mail", self)
        title_lbl.setStyleSheet("color: #f8fafc; font-size: 15px; font-weight: 700; letter-spacing: 0.3px; border: none; background: transparent;")
        header_layout.addWidget(title_lbl, 1)

        root_layout.addLayout(header_layout)

        # 2. Prominent Compose Button ("Yeni E-posta")
        self.compose_btn = QPushButton(self)
        self.compose_btn.setCursor(Qt.PointingHandCursor)
        self.compose_btn.setFixedHeight(36)
        self.compose_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.compose_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0284c7, stop:1 #38bdf8);
                color: #ffffff;
                font-size: 13px;
                font-weight: 700;
                border: 1px solid rgba(56, 189, 248, 0.6);
                border-radius: 8px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0369a1, stop:1 #0284c7);
                border: 1px solid #38bdf8;
            }
            QPushButton:pressed {
                background: #0284c7;
            }
        """)

        btn_layout = QHBoxLayout(self.compose_btn)
        btn_layout.setContentsMargins(10, 0, 10, 0)
        btn_layout.setSpacing(8)

        compose_icon = QLabel(self.compose_btn)
        compose_icon.setPixmap(SvgIconHelper.pixmap("draft", color="#ffffff", size=14))
        compose_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        compose_icon.setStyleSheet("border: none; background: transparent;")
        btn_layout.addWidget(compose_icon)

        compose_text = QLabel(_("New Mail"), self.compose_btn)
        compose_text.setStyleSheet("color: #ffffff; font-weight: 700; font-size: 13px; border: none; background: transparent;")
        compose_text.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        btn_layout.addWidget(compose_text, 1)

        self.compose_btn.clicked.connect(self.compose_requested.emit)
        root_layout.addWidget(self.compose_btn)

        # 3. Unified Inbox Button ("Tüm Gelen Kutuları")
        self.unified_btn = QPushButton(self)
        self.unified_btn.setCursor(Qt.PointingHandCursor)
        self.unified_btn.setFixedHeight(34)
        self.unified_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.unified_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                text-align: left;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.08);
            }
        """)
        u_lay = QHBoxLayout(self.unified_btn)
        u_lay.setContentsMargins(10, 0, 8, 0)
        u_lay.setSpacing(8)

        u_icon = QLabel(self.unified_btn)
        u_icon.setPixmap(SvgIconHelper.pixmap("inbox", color="#38bdf8", size=15))
        u_icon.setStyleSheet("border: none; background: transparent;")
        u_lay.addWidget(u_icon)

        u_txt = QLabel(_("All Inboxes"), self.unified_btn)
        u_txt.setStyleSheet("color: #f8fafc; font-size: 12.5px; font-weight: 600; border: none; background: transparent;")
        u_lay.addWidget(u_txt, 1)

        self.unified_badge = QLabel(self.unified_btn)
        self.unified_badge.setFixedHeight(16)
        self.unified_badge.setMinimumWidth(16)
        self.unified_badge.setAlignment(Qt.AlignCenter)
        self.unified_badge.setStyleSheet("""
            QLabel {
                background: #38bdf8;
                color: #0f172a;
                font-size: 10px;
                font-weight: 700;
                border-radius: 8px;
                padding: 0 4px;
                border: none;
            }
        """)
        self.unified_badge.setVisible(False)
        u_lay.addWidget(self.unified_badge)

        self.unified_btn.clicked.connect(self._select_unified)
        root_layout.addWidget(self.unified_btn)

        # 4. Scrollable Accounts Tree Area
        scroll_area = QScrollArea(self)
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

        self.accounts_container = QWidget()
        self.accounts_container.setStyleSheet("background: transparent;")
        self.accounts_layout = QVBoxLayout(self.accounts_container)
        self.accounts_layout.setContentsMargins(0, 4, 0, 4)
        self.accounts_layout.setSpacing(4)

        self._build_account_sections()

        self.accounts_layout.addStretch(1)

        # 5. Bottom Accounts Actions Container ("+ Hesap ekle" and "Hesapları Yönet")
        self.bottom_acc_container = QWidget(self.accounts_container)
        self.bottom_acc_container.setStyleSheet("background: transparent;")
        acc_actions_lay = QHBoxLayout(self.bottom_acc_container)
        acc_actions_lay.setContentsMargins(0, 0, 0, 0)
        acc_actions_lay.setSpacing(6)

        # "+ Hesap ekle" Button
        self.add_acc_btn = QPushButton(self.bottom_acc_container)
        self.add_acc_btn.setCursor(Qt.PointingHandCursor)
        self.add_acc_btn.setFixedHeight(34)
        self.add_acc_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.add_acc_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px dashed rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                color: rgba(255, 255, 255, 0.85);
                font-size: 12.5px;
                font-weight: 500;
                text-align: left;
                padding-left: 10px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.08);
                border-color: #38bdf8;
                color: #ffffff;
            }
        """)
        add_lay = QHBoxLayout(self.add_acc_btn)
        add_lay.setContentsMargins(8, 0, 8, 0)
        add_lay.setSpacing(8)

        add_ic = QLabel(self.add_acc_btn)
        add_ic.setPixmap(SvgIconHelper.pixmap("plus", color="#94a3b8", size=13))
        add_ic.setStyleSheet("border: none; background: transparent;")
        add_lay.addWidget(add_ic)

        add_lbl = QLabel(_("Add Account"), self.add_acc_btn)
        add_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.85); font-size: 12.5px; border: none; background: transparent;")
        add_lay.addWidget(add_lbl, 1)

        self.add_acc_btn.clicked.connect(self.add_account_requested.emit)
        acc_actions_lay.addWidget(self.add_acc_btn, 1)

        # "Hesapları Yönet" Settings / Manage Button
        self.manage_acc_btn = QPushButton(self.bottom_acc_container)
        self.manage_acc_btn.setCursor(Qt.PointingHandCursor)
        self.manage_acc_btn.setFixedSize(34, 34)
        self.manage_acc_btn.setToolTip(_("Manage Accounts"))
        self.manage_acc_btn.setIcon(SvgIconHelper.icon("settings", color="#94a3b8", size=14))
        self.manage_acc_btn.setIconSize(QSize(14, 14))
        self.manage_acc_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px dashed rgba(255, 255, 255, 0.15);
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.08);
                border-color: #38bdf8;
            }
        """)
        self.manage_acc_btn.clicked.connect(self.manage_accounts_requested.emit)
        acc_actions_lay.addWidget(self.manage_acc_btn)

        self.accounts_layout.addWidget(self.bottom_acc_container)

        scroll_area.setWidget(self.accounts_container)
        root_layout.addWidget(scroll_area, 1)

        # 6. Bottom Sync / Refresh Bar
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(4, 4, 4, 2)
        bottom_row.setSpacing(8)

        status_lbl = QLabel(_("Synced"), self)
        status_lbl.setStyleSheet("color: #64748b; font-size: 11px; border: none; background: transparent;")
        bottom_row.addWidget(status_lbl, 1)

        sync_btn = QPushButton(self)
        sync_btn.setFixedSize(26, 26)
        sync_btn.setCursor(Qt.PointingHandCursor)
        sync_btn.setToolTip(_("Refresh (F5)"))
        sync_btn.setIcon(SvgIconHelper.icon("refresh", color="#94a3b8", size=13))
        sync_btn.setIconSize(QSize(13, 13))
        sync_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
            }
        """)
        sync_btn.clicked.connect(self.refresh_requested.emit)
        bottom_row.addWidget(sync_btn)

        root_layout.addLayout(bottom_row)

    def _build_account_sections(self):
        """Constructs tree sections for all configured accounts."""
        accounts = self.storage.get_accounts()

        if not accounts:
            empty_hint = QLabel(_("No accounts added yet"), self.accounts_container)
            empty_hint.setAlignment(Qt.AlignCenter)
            empty_hint.setStyleSheet("color: #64748b; font-size: 11.5px; padding: 12px 4px; border: none; background: transparent;")
            self.accounts_layout.insertWidget(0, empty_hint)
            self.selected_account = None
            return

        # Expand the first account by default
        for idx, acc in enumerate(accounts):
            is_first = (idx == 0)
            sec = AccountTreeSection(acc, self.storage, is_expanded=is_first, parent=self.accounts_container)
            sec.folder_selected.connect(self._on_section_folder_selected)
            sec.account_header_clicked.connect(self._on_section_header_clicked)
            sec.remove_account_requested.connect(self._confirm_and_remove_account)
            sec.manage_accounts_requested.connect(self.manage_accounts_requested.emit)
            self.account_sections[acc.id] = sec
            self.accounts_layout.addWidget(sec)

        # Select first account's inbox initially
        if accounts:
            self.selected_account = accounts[0]
            self.current_folder = FolderType.INBOX
            if accounts[0].id in self.account_sections:
                sec = self.account_sections[accounts[0].id]
                sec.header_btn.set_active(True)
                if FolderType.INBOX in sec.folder_buttons:
                    sec.folder_buttons[FolderType.INBOX].set_active(True)

    def _select_unified(self):
        self.selected_account = None
        self.current_folder = FolderType.INBOX

        # Reset all account sections active states
        for sec in self.account_sections.values():
            sec.header_btn.set_active(False)
            for btn in sec.folder_buttons.values():
                btn.set_active(False)

        self.unified_btn.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.18);
                border: 1px solid rgba(56, 189, 248, 0.4);
                border-radius: 6px;
                text-align: left;
            }
        """)

        self.account_and_folder_selected.emit(None, FolderType.INBOX)
        self.account_changed.emit(None)
        self.folder_changed.emit(FolderType.INBOX)

    def select_inbox(self):
        """Switches view to the unified inbox."""
        self._select_unified()

    def _on_section_header_clicked(self, account: Account):
        self.selected_account = account
        self.current_folder = FolderType.INBOX

        self._reset_active_styles()
        if account.id in self.account_sections:
            sec = self.account_sections[account.id]
            sec.header_btn.set_active(True)
            if FolderType.INBOX in sec.folder_buttons:
                sec.folder_buttons[FolderType.INBOX].set_active(True)

        self.account_and_folder_selected.emit(account, FolderType.INBOX)
        self.account_changed.emit(account)
        self.folder_changed.emit(FolderType.INBOX)

    def _on_section_folder_selected(self, account: Account, folder_id: str):
        self.selected_account = account
        self.current_folder = folder_id

        self._reset_active_styles()
        if account.id in self.account_sections:
            sec = self.account_sections[account.id]
            sec.header_btn.set_active(True)
            if folder_id in sec.folder_buttons:
                sec.folder_buttons[folder_id].set_active(True)

        self.account_and_folder_selected.emit(account, folder_id)
        self.account_changed.emit(account)
        self.folder_changed.emit(folder_id)

    def _reset_active_styles(self):
        self.unified_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                text-align: left;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.08);
            }
        """)
        for sec in self.account_sections.values():
            sec.header_btn.set_active(False)
            for btn in sec.folder_buttons.values():
                btn.set_active(False)

    def update_badges(self):
        """Updates unread counts across all account trees and unified inbox."""
        total_counts = self.storage.get_unread_counts(None)
        tot_unr = total_counts.get("total", 0)
        if tot_unr > 0:
            self.unified_badge.setText(str(tot_unr) if tot_unr < 100 else "99+")
            self.unified_badge.setVisible(True)
        else:
            self.unified_badge.setVisible(False)

        for sec in self.account_sections.values():
            sec.update_badges()

    def refresh_unread_counts(self):
        """Alias for update_badges."""
        self.update_badges()

    def refresh_all(self):
        """Refreshes account sections and unread badges."""
        self.refresh_accounts_combo()
        self.update_badges()

    def refresh_accounts_combo(self):
        """Rebuilds the account tree if accounts change."""
        for sec in self.account_sections.values():
            sec.setParent(None)
            sec.deleteLater()
        self.account_sections.clear()

        # Remove everything before the stretch & add account button
        while self.accounts_layout.count() > 2:
            it = self.accounts_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        # Rebuild sections
        accounts = self.storage.get_accounts()
        if not accounts:
            empty_hint = QLabel(_("No accounts added yet"), self.accounts_container)
            empty_hint.setAlignment(Qt.AlignCenter)
            empty_hint.setStyleSheet("color: #64748b; font-size: 11.5px; padding: 12px 4px; border: none; background: transparent;")
            self.accounts_layout.insertWidget(0, empty_hint)
            self.selected_account = None
        else:
            for idx, acc in enumerate(accounts):
                is_first = (idx == 0)
                sec = AccountTreeSection(acc, self.storage, is_expanded=is_first, parent=self.accounts_container)
                sec.folder_selected.connect(self._on_section_folder_selected)
                sec.account_header_clicked.connect(self._on_section_header_clicked)
                sec.remove_account_requested.connect(self._confirm_and_remove_account)
                sec.manage_accounts_requested.connect(self.manage_accounts_requested.emit)
                self.account_sections[acc.id] = sec
                self.accounts_layout.insertWidget(idx, sec)

            if not self.selected_account and accounts:
                self.selected_account = accounts[0]
                if accounts[0].id in self.account_sections:
                    sec = self.account_sections[accounts[0].id]
                    sec.header_btn.set_active(True)
                    if FolderType.INBOX in sec.folder_buttons:
                        sec.folder_buttons[FolderType.INBOX].set_active(True)

        self.update_badges()

    def _confirm_and_remove_account(self, account: Account):
        return self.confirm_and_remove_account(account)

    def confirm_and_remove_account(self, account: Account):
        """Prompts confirmation alert and removes the account if accepted."""
        from src.vitre_ui.dialogs.alert import VitreAlert
        alert = VitreAlert.question(
            parent=self.window() or self,
            title=_("Remove Account"),
            message=_("Are you sure you want to remove '{email}'?\nAll local emails belonging to this account will be permanently deleted.").format(email=account.email),
            ok_text=_("Remove"),
            danger=True,
        )
        def _do_remove():
            self.storage.remove_account(account.id)
            if self.selected_account and self.selected_account.id == account.id:
                remaining = self.storage.get_accounts()
                self.selected_account = remaining[0] if remaining else None
            self.refresh_accounts_combo()
            self.account_removed.emit(account.id)
            if self.selected_account:
                self._on_section_header_clicked(self.selected_account)
            else:
                self._select_unified()

        alert.accepted.connect(_do_remove)
        return alert
