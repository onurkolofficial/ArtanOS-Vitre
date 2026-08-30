"""
LinOS Settings - User Accounts View (Kullanıcı Hesapları)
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

from src.linos_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.linos_shell.services.auth_service import auth_service
from src.linos_shell.lock_screen import UserAvatar
from src.linos_shell.qlinos.svgicons import SvgIconHelper
from src.linos_shell.core.config import config
from src.linos_shell.i18n import _


class ChangePasswordDialog(QDialog):
    """Frosted glass modal dialog for changing user password."""

    def __init__(self, username: str, is_current_user: bool = True, parent=None):
        super().__init__(parent)
        self.username = username
        self.is_current_user = is_current_user
        self.setWindowTitle("Şifre Değiştir")
        self.setFixedWidth(380)
        self.setStyleSheet("""
            QDialog {
                background: #0f172a;
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 12px;
            }
            QLabel {
                color: #e2e8f0;
                font-size: 13px;
            }
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 8px;
                padding: 8px 12px;
                color: #ffffff;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #3b82f6;
                background: rgba(255, 255, 255, 0.1);
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel(f"'{self.username}' İçin Şifre Değiştir")
        title.setStyleSheet("font-size: 16px; font-weight: 700; color: #ffffff;")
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
        self.lbl_msg.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600;")
        self.lbl_msg.hide()
        layout.addWidget(self.lbl_msg)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        btn_cancel = QPushButton("İptal")
        btn_cancel.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #cbd5e1;
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: 600;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.16); color: #ffffff; }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_save = QPushButton("Şifreyi Güncelle")
        btn_save.setStyleSheet("""
            QPushButton {
                background: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 18px;
                font-weight: 700;
            }
            QPushButton:hover { background: #3b82f6; }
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

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Yeni Kullanıcı Ekle")
        self.setFixedWidth(400)
        self.setStyleSheet("""
            QDialog {
                background: #0f172a;
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 12px;
            }
            QLabel {
                color: #e2e8f0;
                font-size: 13px;
            }
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 8px;
                padding: 8px 12px;
                color: #ffffff;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #3b82f6;
                background: rgba(255, 255, 255, 0.1);
            }
            QCheckBox {
                color: #ffffff;
                font-size: 13px;
                font-weight: 500;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Yeni Kullanıcı Hesabı Ekle")
        title.setStyleSheet("font-size: 16px; font-weight: 700; color: #ffffff;")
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
        self.lbl_msg.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600;")
        self.lbl_msg.hide()
        layout.addWidget(self.lbl_msg)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        btn_cancel = QPushButton("İptal")
        btn_cancel.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #cbd5e1;
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: 600;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.16); color: #ffffff; }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_save = QPushButton("Kullanıcıyı Oluştur")
        btn_save.setStyleSheet("""
            QPushButton {
                background: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 18px;
                font-weight: 700;
            }
            QPushButton:hover { background: #3b82f6; }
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
    LinOS Settings - User Accounts & Authentication Management Page.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.reload_users()

    def _init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(14)

        # 1. Header Banner
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: rgba(37, 99, 235, 0.20);
                border: 1px solid rgba(59, 130, 246, 0.32);
                border-radius: 12px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setStyleSheet("""
            QLabel {
                background: rgba(255, 255, 255, 0.10);
                border: none;
                border-radius: 10px;
            }
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("user", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        title_lbl = QLabel("Kullanıcı Hesapları & Güvenlik")
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        info_col.addWidget(title_lbl)

        sub_lbl = QLabel("Sistem kullanıcılarını yönetin, şifreleri değiştirin ve yönetici izinlerini yapılandırın.")
        sub_lbl.setStyleSheet("font-size: 12px; color: #cbd5e1; background: transparent; border: none;")
        info_col.addWidget(sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)

        self.main_layout.addWidget(banner)

        # 2. Current User Profile Card Container
        self.sec_cur_user = QLabel("Aktif Kullanıcı Profili")
        self.sec_cur_user.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        self.main_layout.addWidget(self.sec_cur_user)

        self.card_profile = SettingCard()
        self.main_layout.addWidget(self.card_profile)

        # 3. System Accounts List Card Container
        sec_all = QHBoxLayout()
        lbl_all = QLabel("Tüm Sistem Hesapları")
        lbl_all.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        sec_all.addWidget(lbl_all)
        sec_all.addStretch(1)

        self.btn_add_user = QPushButton("+ Yeni Kullanıcı Ekle")
        self.btn_add_user.setCursor(Qt.PointingHandCursor)
        self.btn_add_user.setStyleSheet("""
            QPushButton {
                background: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12.5px;
                font-weight: 700;
            }
            QPushButton:hover { background: #3b82f6; }
        """)
        self.btn_add_user.clicked.connect(self._open_add_user)
        sec_all.addWidget(self.btn_add_user)
        self.main_layout.addLayout(sec_all)

        self.card_all_users = SettingCard()
        self.main_layout.addWidget(self.card_all_users)

        self.main_layout.addStretch(1)

    def reload_users(self):
        """Refreshes active user profile and system accounts list."""
        users = auth_service.get_system_users()
        curr_username = auth_service.get_current_username()

        # Find current user data
        curr_user = next((u for u in users if u["username"] == curr_username), users[0] if users else None)

        # 1. Populate Profile Card
        # Clear previous widgets inside card_profile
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
            lbl_name.setStyleSheet("font-size: 16px; font-weight: 700; color: #ffffff;")
            name_row.addWidget(lbl_name)

            is_admin = auth_service.is_admin_user(curr_user["username"])
            badge_role = QLabel("Yönetici (Admin)" if is_admin else "Standart Kullanıcı")
            badge_role.setStyleSheet(f"""
                background: {"rgba(59, 130, 246, 0.25)" if is_admin else "rgba(148, 163, 184, 0.2)"};
                color: {"#60a5fa" if is_admin else "#94a3b8"};
                border: 1px solid {"rgba(59, 130, 246, 0.4)" if is_admin else "rgba(148, 163, 184, 0.3)"};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 11px;
                font-weight: 600;
            """)
            name_row.addWidget(badge_role)
            name_row.addStretch(1)
            det_col.addLayout(name_row)

            lbl_uname = QLabel(f"Kullanıcı adı: @{curr_user['username']} | Ev dizini: {curr_user.get('home', '~')}")
            lbl_uname.setStyleSheet("font-size: 12px; color: #94a3b8;")
            det_col.addWidget(lbl_uname)

            p_lay.addLayout(det_col, 1)

            # Actions Box
            act_box = QVBoxLayout()
            act_box.setSpacing(6)

            btn_change_pw = QPushButton("🔑 Şifre Değiştir")
            btn_change_pw.setCursor(Qt.PointingHandCursor)
            btn_change_pw.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.08);
                    color: #ffffff;
                    border: 1px solid rgba(255, 255, 255, 0.16);
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-size: 12px;
                    font-weight: 600;
                }
                QPushButton:hover { background: rgba(255, 255, 255, 0.18); }
            """)
            btn_change_pw.clicked.connect(lambda: self._open_change_password(curr_user["username"], True))
            act_box.addWidget(btn_change_pw)

            btn_change_avatar = QPushButton("🖼 Avatar Değiştir")
            btn_change_avatar.setCursor(Qt.PointingHandCursor)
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
            u_title.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
            u_info.addWidget(u_title)

            u_sub = QLabel(f"@{u['username']} • UID: {u.get('uid', 1000)}")
            u_sub.setStyleSheet("font-size: 11px; color: #94a3b8;")
            u_info.addWidget(u_sub)
            u_lay.addLayout(u_info, 1)

            # User action buttons
            btn_pw = QPushButton("Şifre")
            btn_pw.setCursor(Qt.PointingHandCursor)
            btn_pw.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.08);
                    color: #cbd5e1;
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11.5px;
                }
                QPushButton:hover { background: rgba(255, 255, 255, 0.18); color: #ffffff; }
            """)
            btn_pw.clicked.connect(lambda chk=False, un=u["username"], is_curr=(u["username"] == curr_username): self._open_change_password(un, is_curr))
            u_lay.addWidget(btn_pw)

            if u["username"] not in ("root", "linos", curr_username):
                btn_del = QPushButton("Sil")
                btn_del.setCursor(Qt.PointingHandCursor)
                btn_del.setStyleSheet("""
                    QPushButton {
                        background: rgba(239, 68, 68, 0.15);
                        color: #f87171;
                        border: 1px solid rgba(239, 68, 68, 0.3);
                        border-radius: 6px;
                        padding: 4px 10px;
                        font-size: 11.5px;
                        font-weight: 600;
                    }
                    QPushButton:hover { background: rgba(239, 68, 68, 0.35); color: #ffffff; }
                """)
                btn_del.clicked.connect(lambda chk=False, un=u["username"]: self._delete_user(un))
                u_lay.addWidget(btn_del)

            self.card_all_users.add_widget(urow)

    def _open_change_password(self, username: str, is_current: bool):
        dlg = ChangePasswordDialog(username, is_current_user=is_current, parent=self)
        if dlg.exec():
            QMessageBox.information(self, "Başarılı", f"'{username}' için şifre başarıyla güncellendi.")
            self.reload_users()

    def _open_add_user(self):
        dlg = AddUserDialog(parent=self)
        if dlg.exec():
            QMessageBox.information(self, "Başarılı", "Yeni kullanıcı başarıyla oluşturuldu.")
            self.reload_users()

    def _change_avatar(self, username: str):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Avatar Görseli Seç", str(Path.home()), "Görseller (*.png *.jpg *.jpeg *.webp)"
        )
        if file_path:
            ok, msg = auth_service.set_user_avatar(username, file_path)
            if ok:
                self.reload_users()
            else:
                QMessageBox.warning(self, "Uyarı", msg)

    def _delete_user(self, username: str):
        reply = QMessageBox.question(
            self, "Kullanıcıyı Sil",
            f"'{username}' kullanıcısını ve ev dizinini silmek istediğinize emin misiniz?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            ok, msg = auth_service.delete_user(username, remove_home=True)
            if ok:
                self.reload_users()
            else:
                QMessageBox.warning(self, "Hata", msg)
