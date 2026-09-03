"""
Vitre Settings - User Accounts View (Kullanıcı Hesapları)
Allows managing system users, changing passwords, creating new accounts,
configuring administrative privileges, avatars, and login behavior.
"""

from pathlib import Path
from typing import Optional, Dict, Any, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QDialog, QCheckBox, QFileDialog, QMessageBox, QGridLayout,
    QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont, QCursor

from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.auth_service import auth_service
from src.vitre_shell.lock_screen import UserAvatar
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.config import config
from src.vitre_shell.i18n import _


class ChangePasswordDialog(QDialog):
    """Modal dialog for changing user password."""

    def __init__(self, username: str, is_current_user: bool = True, parent=None, theme=None):
        super().__init__(parent)
        self.username = username
        self.is_current_user = is_current_user
        self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        self.setWindowTitle("Şifre Değiştir")
        self.setFixedWidth(380)
        self.setStyleSheet(f"""
            QDialog {{
                background: {'#ffffff' if is_light else '#0f172a'};
                border: 1px solid {tokens['card_border']};
                border-radius: 12px;
            }}
            QLabel {{
                color: {tokens['text_main']};
                font-size: 13px;
                background: transparent;
                border: none;
            }}
            QLineEdit {{
                background: {tokens['input_bg']};
                border: 1px solid {tokens['input_border']};
                border-radius: 8px;
                padding: 8px 12px;
                color: {tokens['text_main']};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {tokens['accent']};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel(f"'{self.username}' İçin Şifre Değiştir")
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {tokens['text_main']};")
        layout.addWidget(title)

        if self.is_current_user:
            layout.addWidget(QLabel("Mevcut Şifre:"))
            self.txt_current = QLineEdit()
            self.txt_current.setEchoMode(QLineEdit.Password)
            self.txt_current.setPlaceholderText("Mevcut şifrenizi girin...")
            layout.addWidget(self.txt_current)
        else:
            self.txt_current = None

        layout.addWidget(QLabel("Yeni Şifre:"))
        self.txt_new = QLineEdit()
        self.txt_new.setEchoMode(QLineEdit.Password)
        self.txt_new.setPlaceholderText("Yeni şifre...")
        layout.addWidget(self.txt_new)

        layout.addWidget(QLabel("Yeni Şifre (Tekrar):"))
        self.txt_confirm = QLineEdit()
        self.txt_confirm.setEchoMode(QLineEdit.Password)
        self.txt_confirm.setPlaceholderText("Yeni şifreyi tekrar girin...")
        layout.addWidget(self.txt_confirm)

        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet(f"color: {tokens['danger']}; font-size: 12px; font-weight: 600;")
        self.lbl_msg.hide()
        layout.addWidget(self.lbl_msg)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        btn_cancel = QPushButton("İptal")
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                color: {tokens['btn_text']};
                border: 1px solid {tokens['btn_border']};
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background: {tokens['btn_hover_bg']}; color: {tokens['btn_hover_text']}; }}
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_save = QPushButton("Şifreyi Güncelle")
        btn_save.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['accent']};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 18px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: {tokens['accent_light']}; }}
        """)
        btn_save.clicked.connect(self._save_password)
        btn_box.addWidget(btn_save)

        layout.addLayout(btn_box)

    def _save_password(self):
        cur_pw = self.txt_current.text() if self.txt_current else ""
        new_pw = self.txt_new.text()
        conf_pw = self.txt_confirm.text()

        if not new_pw:
            self.lbl_msg.setText("Yeni şifre boş olamaz.")
            self.lbl_msg.show()
            return

        if new_pw != conf_pw:
            self.lbl_msg.setText("Yeni şifreler birbiriyle eşleşmiyor.")
            self.lbl_msg.show()
            return

        bypass = not self.is_current_user
        ok, msg = auth_service.change_password(self.username, cur_pw, new_pw, bypass_current=bypass)
        if ok:
            self.accept()
        else:
            self.lbl_msg.setText(msg)
            self.lbl_msg.show()


class AddUserDialog(QDialog):
    """Dialog for creating a new Linux user account."""

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        self.setWindowTitle("Yeni Kullanıcı Ekle")
        self.setFixedWidth(400)
        self.setStyleSheet(f"""
            QDialog {{
                background: {'#ffffff' if is_light else '#0f172a'};
                border: 1px solid {tokens['card_border']};
                border-radius: 12px;
            }}
            QLabel {{
                color: {tokens['text_main']};
                font-size: 13px;
                background: transparent;
                border: none;
            }}
            QLineEdit {{
                background: {tokens['input_bg']};
                border: 1px solid {tokens['input_border']};
                border-radius: 8px;
                padding: 8px 12px;
                color: {tokens['text_main']};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {tokens['accent']};
            }}
            QCheckBox {{
                color: {tokens['text_main']};
                font-size: 13px;
                font-weight: 500;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Yeni Kullanıcı Hesabı Ekle")
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {tokens['text_main']};")
        layout.addWidget(title)

        layout.addWidget(QLabel("Kullanıcı Adı (Giriş için, küçük harf):"))
        self.txt_username = QLineEdit()
        self.txt_username.setPlaceholderText("örnek: ahmet")
        layout.addWidget(self.txt_username)

        layout.addWidget(QLabel("Görünen Ad (Ad Soyad):"))
        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("örnek: Ahmet Yılmaz")
        layout.addWidget(self.txt_name)

        layout.addWidget(QLabel("Şifre:"))
        self.txt_password = QLineEdit()
        self.txt_password.setEchoMode(QLineEdit.Password)
        self.txt_password.setPlaceholderText("Hesap şifresi...")
        layout.addWidget(self.txt_password)

        layout.addWidget(QLabel("Şifre (Tekrar):"))
        self.txt_confirm = QLineEdit()
        self.txt_confirm.setEchoMode(QLineEdit.Password)
        self.txt_confirm.setPlaceholderText("Şifreyi tekrar girin...")
        layout.addWidget(self.txt_confirm)

        self.chk_admin = QCheckBox("Bu kullanıcıya Yönetici (Sudo) yetkisi ver")
        layout.addWidget(self.chk_admin)

        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet(f"color: {tokens['danger']}; font-size: 12px; font-weight: 600;")
        self.lbl_msg.hide()
        layout.addWidget(self.lbl_msg)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        btn_cancel = QPushButton("İptal")
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                color: {tokens['btn_text']};
                border: 1px solid {tokens['btn_border']};
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background: {tokens['btn_hover_bg']}; color: {tokens['btn_hover_text']}; }}
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_save = QPushButton("Kullanıcıyı Oluştur")
        btn_save.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['accent']};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 18px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: {tokens['accent_light']}; }}
        """)
        btn_save.clicked.connect(self._create_user)
        btn_box.addWidget(btn_save)

        layout.addLayout(btn_box)

    def _create_user(self):
        uname = self.txt_username.text().strip().lower()
        dname = self.txt_name.text().strip()
        pw = self.txt_password.text()
        conf = self.txt_confirm.text()
        is_admin = self.chk_admin.isChecked()

        if not uname:
            self.lbl_msg.setText("Kullanıcı adı boş olamaz.")
            self.lbl_msg.show()
            return

        if pw != conf:
            self.lbl_msg.setText("Şifreler eşleşmiyor.")
            self.lbl_msg.show()
            return

        ok, msg = auth_service.create_user(uname, dname, pw, is_admin=is_admin)
        if ok:
            self.accept()
        else:
            self.lbl_msg.setText(msg)
            self.lbl_msg.show()


class UsersView(QWidget):
    """
    Vitre Settings - User Accounts & Authentication Management Page.
    """

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()
        self.reload_users()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("usersBanner")
        self.banner.setStyleSheet(f"""
            QFrame#usersBanner {{
                background: {tokens['banner_bg']};
                border: 1px solid {tokens['banner_border']};
                border-radius: 12px;
            }}
        """)
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setStyleSheet(f"""
            QLabel {{
                background: {tokens['banner_icon_bg']};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("user", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel("Kullanıcı Hesapları & Güvenlik")
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel("Sistem kullanıcılarını yönetin, şifreleri değiştirin ve yönetici izinlerini yapılandırın.")
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)

        self.main_layout.addWidget(self.banner)

        # 2. Current User Profile Card Container
        self.sec_cur_user = QLabel("Aktif Kullanıcı Profili")
        self.sec_cur_user.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        self.main_layout.addWidget(self.sec_cur_user)

        self.card_profile = SettingCard(theme=self.theme)
        self.main_layout.addWidget(self.card_profile)

        # 3. System Accounts List Card Container
        sec_all = QHBoxLayout()
        self.lbl_all = QLabel("Tüm Sistem Hesapları")
        self.lbl_all.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        sec_all.addWidget(self.lbl_all)
        sec_all.addStretch(1)

        self.btn_add_user = QPushButton("+ Yeni Kullanıcı Ekle")
        self.btn_add_user.setCursor(Qt.PointingHandCursor)
        self.btn_add_user.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['accent']};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12.5px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: {tokens['accent_light']}; }}
        """)
        self.btn_add_user.clicked.connect(self._open_add_user)
        sec_all.addWidget(self.btn_add_user)
        self.main_layout.addLayout(sec_all)

        self.card_all_users = SettingCard(theme=self.theme)
        self.main_layout.addWidget(self.card_all_users)

        self.main_layout.addStretch(1)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()
        self.reload_users()

    def reload_users(self):
        """Refreshes active user profile and system accounts list."""
        tokens = get_theme_tokens(self.theme)
        users = auth_service.get_system_users()
        curr_username = auth_service.get_current_username()

        # Find current user data
        curr_user = next((u for u in users if u["username"] == curr_username), users[0] if users else None)

        # 1. Populate Profile Card
        for i in reversed(range(self.card_profile._layout.count())):
            w = self.card_profile._layout.itemAt(i).widget()
            if w:
                w.deleteLater()

        if curr_user:
            prof_widget = QWidget()
            p_lay = QHBoxLayout(prof_widget)
            p_lay.setContentsMargins(0, 0, 0, 0)
            p_lay.setSpacing(16)

            # Avatar
            avatar = UserAvatar(size=64, parent=prof_widget)
            avatar.set_user(curr_user.get("display_name", curr_user["username"]), curr_user.get("avatar"))
            p_lay.addWidget(avatar)

            # Details
            det_col = QVBoxLayout()
            det_col.setSpacing(3)
            name_row = QHBoxLayout()
            name_row.setSpacing(8)

            lbl_name = QLabel(curr_user.get("display_name", curr_user["username"]))
            lbl_name.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
            name_row.addWidget(lbl_name)

            is_admin = auth_service.is_admin_user(curr_user["username"])
            badge_role = QLabel("Yönetici (Admin)" if is_admin else "Standart Kullanıcı")
            badge_role.setStyleSheet(f"""
                background: {tokens['highlight_bg'] if is_admin else tokens['row_bg']};
                color: {tokens['accent'] if is_admin else tokens['text_secondary']};
                border: 1px solid {tokens['highlight_border'] if is_admin else tokens['row_border']};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 11px;
                font-weight: 600;
            """)
            name_row.addWidget(badge_role)
            name_row.addStretch(1)
            det_col.addLayout(name_row)

            lbl_uname = QLabel(f"Kullanıcı adı: @{curr_user['username']} | Ev dizini: {curr_user.get('home', '~')}")
            lbl_uname.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            det_col.addWidget(lbl_uname)

            p_lay.addLayout(det_col, 1)

            # Actions Box
            act_box = QVBoxLayout()
            act_box.setSpacing(6)

            btn_change_pw = QPushButton("  Şifre Değiştir")
            btn_change_pw.setCursor(Qt.PointingHandCursor)
            btn_change_pw.setIcon(SvgIconHelper.icon("lock", tokens['btn_text'], 13))
            btn_change_pw.setIconSize(QSize(13, 13))
            btn_change_pw.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    color: {tokens['btn_text']};
                    border: 1px solid {tokens['btn_border']};
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-size: 12px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: {tokens['btn_hover_bg']};
                    border-color: {tokens['btn_hover_border']};
                    color: {tokens['btn_hover_text']};
                }}
            """)
            btn_change_pw.clicked.connect(lambda: self._open_change_password(curr_user["username"], True))
            act_box.addWidget(btn_change_pw)

            btn_change_avatar = QPushButton("  Avatar Değiştir")
            btn_change_avatar.setCursor(Qt.PointingHandCursor)
            btn_change_avatar.setIcon(SvgIconHelper.icon("image", tokens['btn_text'], 13))
            btn_change_avatar.setIconSize(QSize(13, 13))
            btn_change_avatar.setStyleSheet(btn_change_pw.styleSheet())
            btn_change_avatar.clicked.connect(lambda: self._change_avatar(curr_user["username"]))
            act_box.addWidget(btn_change_avatar)

            p_lay.addLayout(act_box)
            self.card_profile.add_widget(prof_widget)

        # 2. Populate All Users Card
        for i in reversed(range(self.card_all_users._layout.count())):
            w = self.card_all_users._layout.itemAt(i).widget()
            if w:
                w.deleteLater()

        for idx, u in enumerate(users):
            if idx > 0:
                self.card_all_users.add_separator()

            urow = QWidget()
            u_lay = QHBoxLayout(urow)
            u_lay.setContentsMargins(0, 4, 0, 4)
            u_lay.setSpacing(12)

            u_avatar = UserAvatar(size=42, parent=urow)
            u_avatar.set_user(u.get("display_name", u["username"]), u.get("avatar"))
            u_lay.addWidget(u_avatar)

            u_info = QVBoxLayout()
            u_info.setSpacing(2)
            u_title = QLabel(u.get("display_name", u["username"]))
            u_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
            u_info.addWidget(u_title)

            u_sub = QLabel(f"@{u['username']} • UID: {u.get('uid', 1000)}")
            u_sub.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            u_info.addWidget(u_sub)
            u_lay.addLayout(u_info, 1)

            # User action buttons
            btn_pw = QPushButton("Şifre")
            btn_pw.setCursor(Qt.PointingHandCursor)
            btn_pw.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    color: {tokens['btn_text']};
                    border: 1px solid {tokens['btn_border']};
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11.5px;
                }}
                QPushButton:hover {{
                    background: {tokens['btn_hover_bg']};
                    border-color: {tokens['btn_hover_border']};
                    color: {tokens['btn_hover_text']};
                }}
            """)
            btn_pw.clicked.connect(lambda chk=False, un=u["username"], is_curr=(u["username"] == curr_username): self._open_change_password(un, is_curr))
            u_lay.addWidget(btn_pw)

            if u["username"] not in ("root", "linos", curr_username):
                btn_del = QPushButton("Sil")
                btn_del.setCursor(Qt.PointingHandCursor)
                btn_del.setStyleSheet(f"""
                    QPushButton {{
                        background: {tokens['danger_bg']};
                        color: {tokens['danger']};
                        border: 1px solid {tokens['danger_border']};
                        border-radius: 6px;
                        padding: 4px 10px;
                        font-size: 11.5px;
                        font-weight: 600;
                    }}
                    QPushButton:hover {{
                        background: {tokens['danger']};
                        color: #ffffff;
                    }}
                """)
                btn_del.clicked.connect(lambda chk=False, un=u["username"]: self._delete_user(un))
                u_lay.addWidget(btn_del)

            self.card_all_users.add_widget(urow)

    def _open_change_password(self, username: str, is_current: bool):
        dlg = ChangePasswordDialog(username, is_current_user=is_current, parent=self, theme=self.theme)
        if dlg.exec():
            QMessageBox.information(self, "Başarılı", f"'{username}' için şifre başarıyla güncellendi.")
            self.reload_users()

    def _open_add_user(self):
        dlg = AddUserDialog(parent=self, theme=self.theme)
        if dlg.exec():
            QMessageBox.information(self, "Başarılı", "Yeni kullanıcı başarıyla oluşturuldu.")
            self.reload_users()

    def _change_avatar(self, username: str):
        from src.vitre_shell.qvitre.dialog import QVitreFileDialog
        file_path, _ = QVitreFileDialog.getOpenFileName(
            self, "Avatar Görseli Seç", str(Path.home()), "Görseller (*.png *.jpg *.jpeg *.webp)"
        )
        if file_path:
            ok, msg = auth_service.set_user_avatar(username, file_path)
            if ok:
                self.reload_users()
            else:
                QMessageBox.warning(self, "Uyarı", msg)

    def _delete_user(self, username: str):
        try:
            from src.vitre_files.dialogs import DeleteConfirmDialog
            dlg = DeleteConfirmDialog([f"@{username}"], theme=getattr(self, "theme", None), parent=self.window() or self)
            dlg.lbl_title.setText(f"'{username}' Kullanıcısını Sil")
            dlg.lbl_desc.setText(f"'{username}' kullanıcısını ve ev dizinini silmek istediğinize emin misiniz? Bu işlem geri alınamaz.")
            dlg.btn_delete.setText("Kullanıcıyı Sil")
            from PySide6.QtWidgets import QDialog
            if dlg.exec() != QDialog.Accepted:
                return
        except Exception:
            reply = QMessageBox.question(
                self, "Kullanıcıyı Sil",
                f"'{username}' kullanıcısını ve ev dizinini silmek istediğinize emin misiniz?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        ok, msg = auth_service.delete_user(username, remove_home=True)
        if ok:
            self.reload_users()
        else:
            QMessageBox.warning(self, "Hata", msg)
