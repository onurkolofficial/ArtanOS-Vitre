# -*- coding: utf-8 -*-
"""
vitre-mail - Main Window & Embedded Content Widget
Combines the 3-pane layout (Accounts/Folders, Mail List, Content Reader),
wires interactive signals, keyboard shortcuts, and supports both standalone
and Vitre Window Manager embedded execution.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, QPoint, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QFrame, QSystemTrayIcon, QApplication
)
from PySide6.QtGui import QKeySequence, QShortcut, QCloseEvent, QMouseEvent, QPainter, QColor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import SharedBlurProvider

from .models import Account, MailMessage, FolderType
from .storage import MailStorage
from .left_pane import AccountsFoldersPane
from .middle_pane import MailListPane
from .right_pane import MailContentPane
from .compose_dialog import ComposeMailDialog
from .account_dialog import AddAccountDialog, ManageAccountsDialog
from .tray import VitreMailTrayIcon
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class MailContentWidget(QWidget):
    """
    Core 3-pane content widget for Vitre Mail.
    Can run standalone inside VitreMailWindow or embedded directly in VitreWindowManager.
    """
    title_changed = Signal(str)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("mailContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QWidget#mailContentWidget { background: transparent; }")

        # Scroll properties for Vitre Window Manager integration
        self.has_internal_scroll = True
        self.setProperty("has_internal_scroll", True)
        self.setProperty("no_drag_scroll", True)
        self.setMinimumWidth(820)
        self.setMinimumHeight(520)

        self.storage = MailStorage()
        self._init_ui()
        self._connect_signals()
        self._setup_shortcuts()

        # Initial message selection
        self.middle_pane.select_first()

    def _init_ui(self):
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Leftmost pane: Accounts & Folders (~230px)
        self.left_pane = AccountsFoldersPane(self.storage, self)
        root_layout.addWidget(self.left_pane)

        # 2. Middle pane: Mail List (~340-400px)
        self.middle_pane = MailListPane(self.storage, self)
        root_layout.addWidget(self.middle_pane)

        # 3. Rightmost pane: Mail Content / Reader (expands, 1)
        self.right_pane = MailContentPane(self.storage, self)
        root_layout.addWidget(self.right_pane, 1)

    def _connect_signals(self):
        # Left -> Middle / Right
        self.left_pane.account_and_folder_selected.connect(self._on_account_and_folder_selected)
        self.left_pane.account_changed.connect(self._on_account_changed)
        self.left_pane.folder_changed.connect(self._on_folder_changed)
        self.left_pane.compose_requested.connect(self.open_compose)
        self.left_pane.add_account_requested.connect(self.open_add_account)
        self.left_pane.manage_accounts_requested.connect(self.open_manage_accounts)
        self.left_pane.account_removed.connect(self._on_account_removed)
        self.left_pane.refresh_requested.connect(self.refresh_all)

        # Middle -> Right
        self.middle_pane.mail_selected.connect(self._on_mail_selected)
        self.middle_pane.star_toggled.connect(self._on_middle_star_toggled)
        self.middle_pane.read_toggled.connect(self._on_middle_read_toggled)
        self.middle_pane.message_moved.connect(self._on_middle_message_moved)

        # Right -> Left / Middle / Actions
        self.right_pane.delete_requested.connect(self._on_right_delete_requested)
        self.right_pane.archive_requested.connect(self._on_right_archive_requested)
        self.right_pane.star_toggled.connect(self._on_right_star_toggled)
        self.right_pane.compose_requested.connect(self.open_compose)
        self.right_pane.add_account_requested.connect(self.open_add_account)
        self.right_pane.mail_sent.connect(lambda m: self.refresh_all())

    def _setup_shortcuts(self):
        # Ctrl+N -> Compose
        sc_new = QShortcut(QKeySequence("Ctrl+N"), self)
        sc_new.activated.connect(self.open_compose)

        # Ctrl+F -> Search
        sc_find = QShortcut(QKeySequence("Ctrl+F"), self)
        sc_find.activated.connect(self.middle_pane.search_input.setFocus)

        # F5 -> Refresh
        sc_ref = QShortcut(QKeySequence("F5"), self)
        sc_ref.activated.connect(self.refresh_all)

        # Delete -> Delete selected mail
        sc_del = QShortcut(QKeySequence(Qt.Key_Delete), self)
        sc_del.activated.connect(self._delete_current_mail)

    def _on_account_and_folder_selected(self, account: Optional[Account], folder_id: str):
        self.middle_pane.set_account_and_folder(account, folder_id)
        self.left_pane.update_badges()
        self.middle_pane.select_first()

    def _on_account_changed(self, account: Optional[Account]):
        self.middle_pane.set_account(account)
        self.left_pane.update_badges()
        self.middle_pane.select_first()

    def _on_folder_changed(self, folder_id: str):
        self.middle_pane.set_folder(folder_id)
        self.middle_pane.select_first()

    def _on_tag_selected(self, tag_name: str):
        self.middle_pane.set_tag(tag_name)
        self.middle_pane.select_first()

    def _on_mail_selected(self, msg_id: str):
        msg = self.storage.get_message(msg_id)
        self.right_pane.set_message(msg)
        self.left_pane.update_badges()

    def _on_middle_star_toggled(self, msg_id: str, new_starred: bool):
        if self.right_pane.current_message and self.right_pane.current_message.id == msg_id:
            self.right_pane.current_message.is_starred = new_starred
            icon_name = "star_filled" if new_starred else "star"
            color = "#fbbf24" if new_starred else "#cbd5e1"
            self.right_pane.star_tb_btn.setIcon(SvgIconHelper.icon(icon_name, color=color, size=14))

    def _on_middle_read_toggled(self, msg_id: str, new_read: bool):
        self.left_pane.update_badges()

    def _on_middle_message_moved(self, msg_id: str, target_folder: str):
        if self.right_pane.current_message and self.right_pane.current_message.id == msg_id:
            self.right_pane.show_empty_state()
        self.left_pane.update_badges()

    def _on_right_delete_requested(self, msg_id: str):
        self.middle_pane.reload_messages()
        self.right_pane.show_empty_state()
        self.left_pane.update_badges()

    def _on_right_archive_requested(self, msg_id: str):
        self.middle_pane.reload_messages()
        self.right_pane.show_empty_state()
        self.left_pane.update_badges()

    def _on_right_star_toggled(self, msg_id: str):
        if msg_id in self.middle_pane.card_widgets:
            msg = self.storage.get_message(msg_id)
            if msg:
                self.middle_pane.card_widgets[msg_id].set_starred(msg.is_starred)

    def open_compose(self):
        if not self.storage.get_accounts():
            self.open_add_account()
            return
        curr_acc = self.left_pane.selected_account
        self.right_pane.open_inline_compose(account=curr_acc)

    def open_add_account(self):
        dlg = AddAccountDialog(self.storage, parent=self)
        dlg.account_added.connect(self._on_account_added)
        dlg.exec()

    def _on_account_added(self, account: Optional[Account] = None):
        self.left_pane.refresh_accounts_combo()
        self.left_pane.update_badges()
        self.middle_pane.reload_messages()
        self.right_pane.compose_view.refresh_accounts()
        self.right_pane.show_empty_state()
        win = self.window()
        if hasattr(win, "tray_icon") and win.tray_icon:
            win.tray_icon.update_badge()

    def _on_account_removed(self, account_id: str):
        self.left_pane.refresh_accounts_combo()
        self.left_pane.update_badges()
        self.middle_pane.reload_messages()
        self.right_pane.compose_view.refresh_accounts()
        if self.right_pane.current_message and self.right_pane.current_message.account_id == account_id:
            self.right_pane.show_empty_state()
        if not self.storage.get_accounts():
            self.middle_pane.reload_messages()
            self.right_pane.show_empty_state()
        win = self.window()
        if hasattr(win, "tray_icon") and win.tray_icon:
            win.tray_icon.update_badge()

    def open_manage_accounts(self):
        dlg = ManageAccountsDialog(self.storage, parent=self)
        dlg.account_removed.connect(self._on_account_removed)
        dlg.add_account_requested.connect(self._on_account_added)
        dlg.exec()

    def refresh_all(self):
        self.left_pane.update_badges()
        self.middle_pane.reload_messages()
        if self.right_pane.current_message:
            reloaded = self.storage.get_message(self.right_pane.current_message.id)
            self.right_pane.set_message(reloaded)

    def _delete_current_mail(self):
        if self.right_pane.current_message:
            mid = self.right_pane.current_message.id
            self.storage.delete_message(mid)
            self._on_right_delete_requested(mid)


class VitreMailTitleBar(QFrame):
    """Custom compact acrylic titlebar for standalone window mode."""

    def __init__(self, window: 'VitreMailWindow'):
        super().__init__(window)
        self.win = window
        self.setFixedHeight(48)
        self.setStyleSheet("""
            QFrame {
                background: rgba(15, 23, 42, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(6)

        # App Icon & Title
        icon_lbl = QLabel(self)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("mail", color="#38bdf8", size=16))
        layout.addWidget(icon_lbl)

        self.title_lbl = QLabel(_("Vitre Mail"), self)
        self.title_lbl.setStyleSheet("color: #f8fafc; font-size: 13px; font-weight: 600;")
        layout.addWidget(self.title_lbl, 1)

        # Window Controls (Minimize, Maximize, Close)
        btn_min = self._make_ctrl_btn("window_minimize", self.win.showMinimized, tooltip=_("Minimize"))
        self.btn_max = self._make_ctrl_btn("window_maximize", self.win._toggle_maximize, tooltip=_("Maximize"))
        btn_close = self._make_ctrl_btn("window_close", self.win.close, is_close=True, tooltip=_("Close"))

        layout.addWidget(btn_min, 0, Qt.AlignVCenter)
        layout.addWidget(self.btn_max, 0, Qt.AlignVCenter)
        layout.addWidget(btn_close, 0, Qt.AlignVCenter)

        self._drag_pos = None

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.win and hasattr(self.win, "show_window_context_menu"):
            self.win.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def set_maximized(self, is_max: bool):
        rad = "0px" if is_max else "12px"
        self.setStyleSheet(f"""
            QFrame {{
                background: rgba(15, 23, 42, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: {rad};
                border-top-right-radius: {rad};
            }}
        """)

    def _make_ctrl_btn(self, icon_name: str, slot, is_close: bool = False, tooltip: str = "") -> QPushButton:
        btn = QPushButton(self)
        btn.setFixedSize(28, 28)
        btn.setCursor(Qt.PointingHandCursor)
        if tooltip:
            btn.setToolTip(tooltip)
        btn.setIcon(SvgIconHelper.icon(icon_name, color="#ffffff", size=12))
        btn.setIconSize(QSize(12, 12))
        if is_close:
            btn.setStyleSheet("""
                QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
                QPushButton:hover { background: rgba(239, 68, 68, 0.88); }
            """)
        else:
            btn.setStyleSheet("""
                QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
                QPushButton:hover { background: rgba(255, 255, 255, 0.18); }
            """)
        btn.clicked.connect(slot)
        return btn

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.win.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.handle_titlebar_context_menu(gp)
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.LeftButton and self._drag_pos is not None:
            self.win.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.win._toggle_maximize()


class VitreMailWindow(FrostedGlassMixin, QMainWindow):
    """
    Top-level standalone application window for Vitre Mail.
    Renders with frameless frosted glass acrylic styling,
    supports background execution in system tray, and native notifications.
    """

    def __init__(self, parent=None, start_in_tray: bool = False):
        super().__init__(parent)
        self.setWindowTitle(_("Vitre Mail"))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(1140, 720)
        self.setMinimumSize(840, 540)

        self._is_maximized = False
        self._normal_geometry = self.geometry()
        self._force_quit = False

        # Root container
        central = QWidget(self)
        central.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCentralWidget(central)

        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)

        # Titlebar
        self.titlebar = VitreMailTitleBar(self)
        central_layout.addWidget(self.titlebar)

        # Content Widget
        self.content_widget = MailContentWidget(parent=self)
        central_layout.addWidget(self.content_widget, 1)

        # System Tray Icon integration
        self.tray_icon: Optional[VitreMailTrayIcon] = None
        try:
            self.tray_icon = VitreMailTrayIcon(
                window=self,
                storage=self.content_widget.storage,
                theme=getattr(self.content_widget, "theme", None),
                parent=self
            )
            if QSystemTrayIcon.isSystemTrayAvailable():
                self.tray_icon.show()
        except Exception:
            pass

        if start_in_tray:
            self.hide()
        else:
            self.show()
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    def closeEvent(self, event: QCloseEvent):
        """
        When closed via window controls, hides to system tray instead of exiting,
        allowing background email sync and notifications to remain active.
        """
        if getattr(self, "_force_quit", False):
            if self.tray_icon:
                self.tray_icon.hide()
            event.accept()
        elif self.tray_icon:
            event.ignore()
            self.hide()
        else:
            event.accept()

    def force_quit(self):
        """Terminates the application completely."""
        self._force_quit = True
        if self.tray_icon:
            self.tray_icon.hide()
        self.close()
        QApplication.quit()

    def check_for_new_mail(self):
        """Triggers manual mail check and updates tray."""
        if self.tray_icon:
            self.tray_icon.check_new_mail()
        else:
            self.content_widget.refresh_all()

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "set_maximized"):
            self.titlebar.set_maximized(self._frosted_is_maximized())
        self.update()



def create_mail_widget(theme=None) -> MailContentWidget:
    """Factory creating embedded content widget for Vitre Shell Window Manager."""
    return MailContentWidget(theme=theme)
