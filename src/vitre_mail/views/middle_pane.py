# -*- coding: utf-8 -*-
"""
vitre-mail - Middle Pane: Mail List & Filtering
Displays search bar, filter tabs (Tümü, Okunmamış, Yıldızlı, Ekli),
folder title, and compact interactive mail cards with unread dots, stars, and tags.
"""

from typing import Optional, List, Dict
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QScrollArea, QWidget, QSizePolicy, QMenu
)
from PySide6.QtGui import QColor, QFont, QCursor, QAction

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_mail.core.models import Account, AccountType, MailMessage, FolderType
from src.vitre_mail.core.storage import MailStorage


class ElidedLabel(QLabel):
    """
    QLabel that automatically truncates text with ellipsis ('...')
    when it doesn't fit within the allocated width, preventing layout distortion.
    """
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._full_text = text or ""
        self._displayed_text = ""
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._update_elided()

    def setText(self, text: str):
        self._full_text = text or ""
        self._update_elided()

    def text(self) -> str:
        return super().text()

    def full_text(self) -> str:
        return self._full_text

    @property
    def displayed_text(self) -> str:
        return super().text()

    def setStyleSheet(self, styleSheet: str):
        super().setStyleSheet(styleSheet)
        self._update_elided()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_elided()

    def _update_elided(self):
        w = self.width()
        if w <= 0 or not self._full_text:
            if self._displayed_text != self._full_text:
                self._displayed_text = self._full_text
                super().setText(self._full_text)
            return

        fm = self.fontMetrics()
        avail_w = max(0, w - 2)
        elided = fm.elidedText(self._full_text, Qt.ElideRight, avail_w)
        if self._displayed_text != elided:
            self._displayed_text = elided
            super().setText(elided)
            if elided != self._full_text:
                self.setToolTip(self._full_text)
            else:
                self.setToolTip("")


class MailCardWidget(QFrame):
    """Compact email card in the middle list, designed to fit cleanly inside the panel."""
    clicked = Signal(str)           # msg_id
    star_clicked = Signal(str)      # msg_id
    action_requested = Signal(str, str)  # (action_type, msg_id)

    def __init__(self, message: MailMessage, show_account_badge: bool = False, parent=None):
        super().__init__(parent)
        self.message = message
        self.show_account_badge = show_account_badge
        self.is_selected = False

        self.setObjectName("mailCardWidget")
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(72)

        self._init_ui()
        self._update_style()

    def _init_ui(self):
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(10, 7, 10, 7)
        root_layout.setSpacing(8)

        # 1. Left: Sender Avatar circle (32x32)
        self.avatar_frame = QFrame(self)
        self.avatar_frame.setFixedSize(32, 32)
        self.avatar_frame.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        bg_col = self._get_avatar_color()
        self.avatar_frame.setStyleSheet(f"""
            QFrame {{
                background: {bg_col};
                border-radius: 16px;
                border: none;
            }}
        """)
        av_layout = QVBoxLayout(self.avatar_frame)
        av_layout.setContentsMargins(0, 0, 0, 0)
        self.avatar_label = QLabel(self.message.sender_initials(), self.avatar_frame)
        self.avatar_label.setAlignment(Qt.AlignCenter)
        self.avatar_label.setStyleSheet("color: #ffffff; font-weight: 700; font-size: 11.5px; border: none; background: transparent;")
        av_layout.addWidget(self.avatar_label)
        root_layout.addWidget(self.avatar_frame, 0, Qt.AlignVCenter)

        # 2. Middle: Sender, Subject, Snippet
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        text_layout.setContentsMargins(0, 0, 0, 0)

        # Top row: Sender Name (ElidedLabel)
        self.sender_label = ElidedLabel(self.message.sender_name or self.message.sender_email, self)
        self.sender_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(self.sender_label)

        # Middle row: Subject (ElidedLabel)
        self.subject_label = ElidedLabel(self.message.subject or _("(No Subject)"), self)
        self.subject_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(self.subject_label)

        # Bottom row: Snippet & Badges
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(6)
        bottom_row.setContentsMargins(0, 0, 0, 0)

        self.snippet_label = ElidedLabel(self.message.snippet or "", self)
        self.snippet_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.snippet_label.setStyleSheet("color: #64748b; font-size: 11px; border: none; background: transparent;")
        bottom_row.addWidget(self.snippet_label, 1)

        # Attachment clip icon
        if self.message.attachments:
            clip_icon = QLabel(self)
            clip_icon.setPixmap(SvgIconHelper.pixmap("paperclip", color="#94a3b8", size=12))
            clip_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            clip_icon.setStyleSheet("border: none; background: transparent;")
            bottom_row.addWidget(clip_icon, 0)

        # Account pill badge (if unified view)
        if self.show_account_badge:
            acc_pill = QLabel(self._get_account_display(), self)
            acc_pill.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            acc_pill.setStyleSheet("""
                QLabel {
                    background: rgba(255, 255, 255, 0.08);
                    color: #94a3b8;
                    font-size: 9.5px;
                    font-weight: 600;
                    border-radius: 4px;
                    padding: 1px 4px;
                    border: none;
                }
            """)
            bottom_row.addWidget(acc_pill, 0)

        text_layout.addLayout(bottom_row)
        root_layout.addLayout(text_layout, 1)

        # 3. Right: Date, Unread Dot & Star Button
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(2)

        # Top right row: unread dot + date
        top_right = QHBoxLayout()
        top_right.setSpacing(4)
        top_right.setContentsMargins(0, 0, 0, 0)
        top_right.addStretch(1)

        self.unread_dot = QFrame(self)
        self.unread_dot.setFixedSize(6, 6)
        self.unread_dot.setStyleSheet("background: #38bdf8; border-radius: 3px; border: none;")
        self.unread_dot.setVisible(not self.message.is_read)
        top_right.addWidget(self.unread_dot, 0, Qt.AlignCenter)

        self.date_label = QLabel(self.message.formatted_date(), self)
        self.date_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.date_label.setStyleSheet("color: #94a3b8; font-size: 11px; border: none; background: transparent;")
        self.date_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top_right.addWidget(self.date_label, 0)

        right_col.addLayout(top_right)
        right_col.addStretch(1)

        # Star toggle button
        self.star_btn = QPushButton(self)
        self.star_btn.setFixedSize(20, 20)
        self.star_btn.setCursor(Qt.PointingHandCursor)
        self.star_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
            }
        """)
        self._update_star_icon()
        self.star_btn.clicked.connect(self._on_star_clicked)
        right_col.addWidget(self.star_btn, 0, Qt.AlignRight)

        root_layout.addLayout(right_col, 0)

    def _get_avatar_color(self) -> str:
        aid = self.message.account_id
        if "outlook" in aid:
            return "#0284c7"
        elif "gmail" in aid:
            return "#ea4335"
        elif "hotmail" in aid:
            return "#0078d4"
        elif "work" in aid:
            return "#059669"
        elif "school" in aid:
            return "#7c3aed"
        return "#475569"

    def _get_account_display(self) -> str:
        aid = self.message.account_id
        if "outlook" in aid:
            return "Outlook"
        elif "gmail" in aid:
            return "Gmail"
        elif "hotmail" in aid:
            return "Hotmail"
        elif "work" in aid:
            return _("Work")
        elif "school" in aid:
            return _("School")
        return _("Email")

    def _update_star_icon(self):
        if self.message.is_starred:
            pix = SvgIconHelper.pixmap("star_filled", color="#fbbf24", size=14)
        else:
            pix = SvgIconHelper.pixmap("star", color="#64748b", size=14)
        self.star_btn.setIcon(pix)

    def _update_style(self):
        font_weight = "700" if not self.message.is_read else "500"
        text_col = "#ffffff" if not self.message.is_read else "rgba(255, 255, 255, 0.82)"

        self.sender_label.setStyleSheet(f"color: {text_col}; font-weight: {font_weight}; font-size: 12.5px; border: none; background: transparent;")
        self.subject_label.setStyleSheet(f"color: {text_col}; font-weight: {font_weight}; font-size: 12px; border: none; background: transparent;")

        if self.is_selected:
            self.setStyleSheet("""
                QFrame#mailCardWidget {
                    background: rgba(56, 189, 248, 0.16);
                    border: 1px solid rgba(56, 189, 248, 0.4);
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame#mailCardWidget {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid rgba(255, 255, 255, 0.05);
                    border-radius: 8px;
                }
                QFrame#mailCardWidget:hover {
                    background: rgba(255, 255, 255, 0.07);
                    border: 1px solid rgba(255, 255, 255, 0.1);
                }
            """)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self._update_style()

    def set_read(self, is_read: bool):
        self.message.is_read = is_read
        self.unread_dot.setVisible(not is_read)
        self._update_style()

    def set_starred(self, is_starred: bool):
        self.message.is_starred = is_starred
        self._update_star_icon()

    def _on_star_clicked(self):
        self.star_clicked.emit(self.message.id)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.message.id)
        elif event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
        super().mousePressEvent(event)

    def _show_context_menu(self, pos: QPoint):
        from src.vitre_ui.controls.menu import VitreMenu
        menu = VitreMenu(parent=self)

        if self.message.is_read:
            act_read = menu.addAction(
                SvgIconHelper.icon("mail", color="#38bdf8", size=14),
                _("Mark as Unread")
            )
        else:
            act_read = menu.addAction(
                SvgIconHelper.icon("mail_open", color="#94a3b8", size=14),
                _("Mark as Read")
            )
        act_read.triggered.connect(lambda: self.action_requested.emit("toggle_read", self.message.id))

        if self.message.is_starred:
            act_star = menu.addAction(
                SvgIconHelper.icon("star", color="#94a3b8", size=14),
                _("Remove Star")
            )
        else:
            act_star = menu.addAction(
                SvgIconHelper.icon("star_filled", color="#fbbf24", size=14),
                _("Add Star")
            )
        act_star.triggered.connect(lambda: self.action_requested.emit("toggle_star", self.message.id))

        menu.addSeparator()

        act_arch = menu.addAction(
            SvgIconHelper.icon("archive", color="#38bdf8", size=14),
            _("Archive")
        )
        act_arch.triggered.connect(lambda: self.action_requested.emit("archive", self.message.id))

        act_spam = menu.addAction(
            SvgIconHelper.icon("spam", color="#f59e0b", size=14),
            _("Report Spam")
        )
        act_spam.triggered.connect(lambda: self.action_requested.emit("spam", self.message.id))

        act_trash = menu.addAction(
            SvgIconHelper.icon("trash", color="#ef4444", size=14),
            _("Move to Trash")
        )
        act_trash.triggered.connect(lambda: self.action_requested.emit("trash", self.message.id))

        menu.exec(pos)


class MailListPane(QFrame):
    """
    Middle pane in the 3-pane layout.
    Houses search bar, filter tabs, folder title, and compact mail cards list.
    """
    mail_selected = Signal(str)           # msg_id
    star_toggled = Signal(str, bool)     # (msg_id, new_starred)
    read_toggled = Signal(str, bool)     # (msg_id, new_read)
    message_moved = Signal(str, str)     # (msg_id, target_folder)

    def __init__(self, storage: MailStorage, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.setObjectName("mailMiddlePane")
        self.setMinimumWidth(380)
        self.setMaximumWidth(520)
        self.setStyleSheet("""
            QFrame#mailMiddlePane {
                background: rgba(15, 23, 42, 0.55);
                border-right: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)

        self.current_account: Optional[Account] = None
        self.current_folder: str = FolderType.INBOX
        self.current_tag: Optional[str] = None
        self.active_filter: str = "all"      # "all", "unread", "starred", "attachment"
        self.selected_msg_id: Optional[str] = None
        self.card_widgets: Dict[str, MailCardWidget] = {}

        self._init_ui()
        self.reload_messages()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(10, 10, 10, 8)
        root_layout.setSpacing(10)

        # 1. Search Box
        self.search_input = QLineEdit(self)
        self.search_input.setFixedHeight(34)
        self.search_input.setPlaceholderText(_("Search emails..."))
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding-left: 32px;
                padding-right: 12px;
                font-size: 12.5px;
            }
            QLineEdit:focus {
                background: rgba(255, 255, 255, 0.09);
                border: 1px solid #38bdf8;
            }
        """)

        search_icon = QLabel(self.search_input)
        search_icon.setPixmap(SvgIconHelper.pixmap("search", color="#94a3b8", size=14))
        search_icon.move(10, 10)
        search_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        search_icon.setStyleSheet("border: none; background: transparent;")

        self.search_input.textChanged.connect(self._on_search_changed)
        root_layout.addWidget(self.search_input)

        # 2. Filter Tabs (Tümü, Okunmamış, Yıldızlı, Ekli)
        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(6)
        filter_layout.setContentsMargins(0, 0, 0, 0)

        self.filter_buttons: Dict[str, QPushButton] = {}
        filters_def = [
            ("all", _("All")),
            ("unread", _("Unread")),
            ("starred", _("Starred")),
            ("attachment", _("Has Attachment")),
        ]

        for f_key, f_title in filters_def:
            btn = QPushButton(f_title, self)
            btn.setFixedHeight(26)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.clicked.connect(lambda checked=False, k=f_key: self._set_filter(k))
            self.filter_buttons[f_key] = btn
            filter_layout.addWidget(btn)

        self._update_filter_button_styles()
        root_layout.addLayout(filter_layout)

        # 3. Header title & Mark All as Read button
        header_row = QHBoxLayout()
        header_row.setContentsMargins(2, 4, 2, 0)
        header_row.setSpacing(8)

        self.title_label = QLabel(FolderType.get_display_name(FolderType.INBOX), self)
        self.title_label.setStyleSheet("color: #f8fafc; font-size: 15px; font-weight: 700; border: none; background: transparent;")
        header_row.addWidget(self.title_label)

        self.count_label = QLabel("", self)
        self.count_label.setStyleSheet("color: #94a3b8; font-size: 11.5px; border: none; background: transparent;")
        header_row.addWidget(self.count_label, 1)

        # Mark all as read icon button
        self.mark_read_btn = QPushButton(self)
        self.mark_read_btn.setFixedSize(26, 26)
        self.mark_read_btn.setCursor(Qt.PointingHandCursor)
        self.mark_read_btn.setToolTip(_("Mark All as Read"))
        self.mark_read_btn.setIcon(SvgIconHelper.icon("check", color="#94a3b8", size=13))
        self.mark_read_btn.setIconSize(QSize(13, 13))
        self.mark_read_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
                border-color: rgba(56, 189, 248, 0.4);
            }
        """)
        self.mark_read_btn.clicked.connect(self._mark_all_read)
        header_row.addWidget(self.mark_read_btn)

        root_layout.addLayout(header_row)

        # 4. Scrollable List of Mail Cards
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("""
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

        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 2, 2, 2)
        self.list_layout.setSpacing(5)
        self.list_layout.addStretch(1)

        self.scroll_area.setWidget(self.list_container)
        root_layout.addWidget(self.scroll_area, 1)

    def _update_filter_button_styles(self):
        for k, btn in self.filter_buttons.items():
            if k == self.active_filter:
                btn.setStyleSheet("""
                    QPushButton {
                        background: rgba(56, 189, 248, 0.2);
                        color: #38bdf8;
                        border: 1px solid rgba(56, 189, 248, 0.4);
                        border-radius: 6px;
                        font-size: 11.5px;
                        font-weight: 700;
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background: rgba(255, 255, 255, 0.05);
                        color: rgba(255, 255, 255, 0.7);
                        border: 1px solid rgba(255, 255, 255, 0.08);
                        border-radius: 6px;
                        font-size: 11.5px;
                        font-weight: 500;
                    }
                    QPushButton:hover {
                        background: rgba(255, 255, 255, 0.09);
                        color: #ffffff;
                    }
                """)

    def _set_filter(self, filter_key: str):
        self.active_filter = filter_key
        self._update_filter_button_styles()
        self.reload_messages()

    def _on_search_changed(self, text: str):
        self.reload_messages()

    def set_account(self, account: Optional[Account]):
        self.current_account = account
        self.reload_messages()

    def set_folder(self, folder_id: str):
        self.current_folder = folder_id
        self.current_tag = None
        self.title_label.setText(FolderType.get_display_name(folder_id))
        self.reload_messages()

    def set_tag(self, tag_name: str):
        self.current_tag = tag_name
        self.title_label.setText(f"#{tag_name}")
        self.reload_messages()

    def set_account_and_folder(self, account: Optional[Account], folder_id: str):
        self.current_account = account
        self.current_folder = folder_id
        self.current_tag = None
        self.title_label.setText(FolderType.get_display_name(folder_id))
        self.reload_messages()

    def reload_messages(self):
        """Clears and re-populates the list cards based on current query/filter."""
        for card in self.card_widgets.values():
            card.setParent(None)
            card.deleteLater()
        self.card_widgets.clear()

        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        acc_id = self.current_account.id if self.current_account else None
        query = self.search_input.text().strip()

        if self.current_tag:
            messages = self.storage.get_messages_by_tag(self.current_tag, acc_id)
            if query:
                q = query.lower()
                messages = [m for m in messages if q in (m.subject or "").lower() or q in m.sender_name.lower()]
        else:
            messages = self.storage.get_messages(
                account_id=acc_id,
                folder=self.current_folder,
                search_query=query,
                filter_type=self.active_filter,
            )

        unread_count = sum(1 for m in messages if not m.is_read)
        self.count_label.setText(_("{unread} unread of {total} messages", total=len(messages), unread=unread_count))

        if not messages:
            empty_lbl = QLabel(_("No messages in this folder"), self.list_container)
            empty_lbl.setAlignment(Qt.AlignCenter)
            empty_lbl.setStyleSheet("color: #64748b; font-size: 13px; padding: 40px 10px; border: none; background: transparent;")
            self.list_layout.insertWidget(0, empty_lbl)
            return

        show_acc_pill = (self.current_account is None)

        for idx, msg in enumerate(messages):
            card = MailCardWidget(msg, show_account_badge=show_acc_pill, parent=self.list_container)
            card.clicked.connect(self._on_card_clicked)
            card.star_clicked.connect(self._on_card_star_clicked)
            card.action_requested.connect(self._on_card_action_requested)

            if msg.id == self.selected_msg_id:
                card.set_selected(True)

            self.card_widgets[msg.id] = card
            self.list_layout.insertWidget(idx, card)

        if self.selected_msg_id not in self.card_widgets and messages:
            self.select_first()

    def refresh_list(self):
        """Backward-compatible alias for reload_messages()."""
        self.reload_messages()

    def select_first(self):
        """Auto-selects the first email in the list."""
        if self.card_widgets:
            first_id = next(iter(self.card_widgets.keys()))
            self.select_mail(first_id)

    def select_mail(self, msg_id: str):
        self.selected_msg_id = msg_id
        for mid, card in self.card_widgets.items():
            card.set_selected(mid == msg_id)
        self.mail_selected.emit(msg_id)

    def _on_card_clicked(self, msg_id: str):
        self.select_mail(msg_id)

    def _on_card_star_clicked(self, msg_id: str):
        new_val = self.storage.toggle_star(msg_id)
        if msg_id in self.card_widgets:
            self.card_widgets[msg_id].set_starred(new_val)
        self.star_toggled.emit(msg_id, new_val)

    def _on_card_action_requested(self, action: str, msg_id: str):
        if action == "toggle_read":
            msg = self.storage.get_message(msg_id)
            if msg:
                new_read = not msg.is_read
                self.storage.set_read_status(msg_id, new_read)
                if msg_id in self.card_widgets:
                    self.card_widgets[msg_id].set_read(new_read)
                self.read_toggled.emit(msg_id, new_read)
        elif action == "toggle_star":
            self._on_card_star_clicked(msg_id)
        elif action == "archive":
            self.storage.move_message(msg_id, FolderType.ARCHIVE)
            self.message_moved.emit(msg_id, FolderType.ARCHIVE)
            self.reload_messages()
        elif action == "spam":
            self.storage.move_message(msg_id, FolderType.SPAM)
            self.message_moved.emit(msg_id, FolderType.SPAM)
            self.reload_messages()
        elif action == "trash":
            self.storage.delete_message(msg_id, permanent=False)
            self.message_moved.emit(msg_id, FolderType.TRASH)
            self.reload_messages()

    def _mark_all_read(self):
        acc_id = self.current_account.id if self.current_account else None
        self.storage.mark_all_as_read(acc_id, self.current_folder)
        self.reload_messages()
