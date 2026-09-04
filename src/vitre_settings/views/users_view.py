"""
Vitre Settings - User Accounts View (Kullanıcı Hesapları)
Allows managing system users, changing passwords, creating new accounts,
configuring administrative privileges, avatars, and login behavior.
"""

from pathlib import Path
from typing import Optional, Dict, Any, List
import sys

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QDialog, QCheckBox, QFileDialog, QMessageBox, QGridLayout,
    QSizePolicy, QGraphicsDropShadowEffect, QApplication
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QPropertyAnimation, QEasingCurve, QRect
from PySide6.QtGui import QFont, QCursor, QColor, QPainter, QPixmap

from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.auth_service import auth_service
from src.vitre_shell.lock_screen import UserAvatar
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_shell.core.config import config
from src.vitre_shell.i18n import _


class _FrostedDialogCard(QFrame):
    """
    Frosted glass card container that renders live Gaussian blurred backdrop,
    subtle acrylic noise texture, and Vitre's signature blue border.
    """
    def __init__(self, parent_dialog: QDialog, tokens: dict, blur_enabled: bool = True):
        super().__init__(parent_dialog)
        self.dialog = parent_dialog
        self.tokens = tokens
        self.blur_enabled = blur_enabled
        self.setAttribute(Qt.WA_StyledBackground, False)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        is_light = self.tokens.get("is_light", False)
        tint = QColor(248, 250, 252, 230) if is_light else QColor(15, 20, 30, 235)
        border = QColor(2, 132, 199, 230) if is_light else QColor(56, 189, 248, 220)

        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border,
            corner_radius=14,
            blur_enabled=self.blur_enabled,
            border_width=1.2
        )


def _create_modern_input_field(
    tokens: dict,
    icon_name: str,
    placeholder: str,
    is_password: bool = False
) -> tuple[QFrame, QLineEdit, Optional[QPushButton]]:
    """
    Builds a modern 42px input container with icon, borderless QLineEdit,
    and optional eye toggle button.
    """
    is_light = tokens.get("is_light", False)
    text_col = tokens.get("text_main", "#ffffff" if not is_light else "#0f172a")
    text_muted = tokens.get("text_muted", "#94a3b8")
    border_col = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
    bg_col = "rgba(0, 0, 0, 0.03)" if is_light else "rgba(0, 0, 0, 0.32)"
    focus_border = "#0284c7" if is_light else "#38bdf8"
    focus_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(0, 0, 0, 0.45)"

    container = QFrame()
    container.setFixedHeight(42)
    container.setObjectName("modernInputContainer")
    container.setStyleSheet(f"""
        QFrame#modernInputContainer {{
            background: {bg_col};
            border: 1.2px solid {border_col};
            border-radius: 10px;
        }}
        QFrame#modernInputContainer:focus-within {{
            border: 1.2px solid {focus_border};
            background: {focus_bg};
        }}
    """)

    lay = QHBoxLayout(container)
    lay.setContentsMargins(12, 0, 10, 0)
    lay.setSpacing(8)

    icon_lbl = QLabel()
    icon_lbl.setFixedSize(16, 16)
    icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, text_muted, 16))
    icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    lay.addWidget(icon_lbl)

    txt = QLineEdit()
    txt.setPlaceholderText(placeholder)
    txt.setStyleSheet(f"""
        QLineEdit {{
            background: transparent;
            border: none;
            color: {text_col};
            font-size: 13px;
            padding: 0px;
        }}
    """)
    lay.addWidget(txt, 1)

    btn_eye = None
    if is_password:
        txt.setEchoMode(QLineEdit.Password)
        btn_eye = QPushButton()
        btn_eye.setFixedSize(28, 28)
        btn_eye.setCursor(QCursor(Qt.PointingHandCursor))
        btn_eye.setIcon(SvgIconHelper.icon("eye", text_muted, 15))
        btn_eye.setIconSize(QSize(15, 15))
        btn_eye.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background: {"rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"};
            }}
        """)

        def _toggle_pw():
            if txt.echoMode() == QLineEdit.Password:
                txt.setEchoMode(QLineEdit.Normal)
                btn_eye.setIcon(SvgIconHelper.icon("eye_off", focus_border, 15))
            else:
                txt.setEchoMode(QLineEdit.Password)
                btn_eye.setIcon(SvgIconHelper.icon("eye", text_muted, 15))

        btn_eye.clicked.connect(_toggle_pw)
        lay.addWidget(btn_eye)

    def _on_press(ev):
        txt.setFocus()
        QFrame.mousePressEvent(container, ev)

    container.mousePressEvent = _on_press
    return container, txt, btn_eye


class ChangePasswordDialog(QDialog):
    """Modal dialog for changing user password with Vitre frosted glass styling."""

    def __init__(self, username: str, is_current_user: bool = True, parent=None, theme=None):
        super().__init__(parent)
        self.username = username
        self.is_current_user = is_current_user
        self.theme = theme
        self.tokens = get_theme_tokens(self.theme)
        is_light = self.tokens["is_light"]

        try:
            from src.vitre_shell.core.config import config as shell_cfg
            self._blur_enabled = bool(shell_cfg.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True

        self.setWindowTitle("Şifre Değiştir")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(True)
        self.setFixedWidth(430)

        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._positioned = False

        self._init_ui()

    def _init_ui(self):
        tokens = self.tokens
        is_light = tokens["is_light"]
        text_col = tokens["text_main"]
        text_muted = tokens["text_muted"]
        accent_blue = "#0284c7" if is_light else "#38bdf8"
        accent_gradient_start = "#0284c7" if is_light else "#38bdf8"
        accent_gradient_end = "#1d4ed8" if is_light else "#2563eb"
        accent_hover_start = "#38bdf8" if is_light else "#60a5fa"
        accent_hover_end = "#2563eb" if is_light else "#3b82f6"

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(16, 16, 16, 16)

        # Frosted glass acrylic card
        self.card = _FrostedDialogCard(self, tokens, self._blur_enabled)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 80 if is_light else 140))
        self.card.setGraphicsEffect(shadow)

        card_lay = QVBoxLayout(self.card)
        card_lay.setContentsMargins(22, 20, 22, 20)
        card_lay.setSpacing(12)

        # 1. Header with icon badge, title, subtitle, and close button
        hdr = QHBoxLayout()
        hdr.setSpacing(12)

        badge = QLabel()
        badge.setFixedSize(40, 40)
        badge.setStyleSheet(f"""
            QLabel {{
                background: {'rgba(2, 132, 199, 0.12)' if is_light else 'rgba(56, 189, 248, 0.15)'};
                border-radius: 10px;
                border: 1px solid {'rgba(2, 132, 199, 0.25)' if is_light else 'rgba(56, 189, 248, 0.25)'};
            }}
        """)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(SvgIconHelper.pixmap("lock", accent_blue, 20))
        hdr.addWidget(badge)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        t1 = QLabel("Şifre Değiştir")
        t1.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {text_col}; background: transparent; border: none;")
        sub_text = f"@{self.username} • Şifrenizi yenileyin" if self.is_current_user else f"@{self.username} • Kullanıcı şifresini yenileyin"
        t2 = QLabel(sub_text)
        t2.setStyleSheet(f"font-size: 11.5px; color: {text_muted}; background: transparent; border: none;")
        t2.setWordWrap(True)
        titles.addWidget(t1)
        titles.addWidget(t2)
        hdr.addLayout(titles, 1)

        btn_cls = QPushButton()
        btn_cls.setFixedSize(28, 28)
        btn_cls.setCursor(QCursor(Qt.PointingHandCursor))
        btn_cls.setIcon(SvgIconHelper.icon("window_close", text_muted, 11))
        btn_cls.setIconSize(QSize(11, 11))
        btn_cls.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.06)'};
                border: 1px solid {'rgba(0, 0, 0, 0.08)' if is_light else 'rgba(255, 255, 255, 0.10)'};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.85);
                border-color: #ef4444;
            }}
        """)
        btn_cls.clicked.connect(self.reject)
        hdr.addWidget(btn_cls, 0, Qt.AlignTop)

        card_lay.addLayout(hdr)
        card_lay.addSpacing(4)

        # 2. Password inputs
        if self.is_current_user:
            lbl_cur = QLabel("Mevcut Şifre")
            lbl_cur.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
            card_lay.addWidget(lbl_cur)
            self.cnt_current, self.txt_current, self.btn_eye_current = _create_modern_input_field(
                tokens, "lock", "Mevcut şifrenizi girin...", is_password=True
            )
            self.txt_current.returnPressed.connect(self._save_password)
            card_lay.addWidget(self.cnt_current)
        else:
            self.txt_current = None
            self.cnt_current = None
            self.btn_eye_current = None

        lbl_new = QLabel("Yeni Şifre")
        lbl_new.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        card_lay.addWidget(lbl_new)
        self.cnt_new, self.txt_new, self.btn_eye_new = _create_modern_input_field(
            tokens, "lock", "Yeni şifre...", is_password=True
        )
        self.txt_new.returnPressed.connect(self._save_password)
        card_lay.addWidget(self.cnt_new)

        lbl_confirm = QLabel("Yeni Şifre (Tekrar)")
        lbl_confirm.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        card_lay.addWidget(lbl_confirm)
        self.cnt_confirm, self.txt_confirm, self.btn_eye_confirm = _create_modern_input_field(
            tokens, "lock", "Yeni şifreyi tekrar girin...", is_password=True
        )
        self.txt_confirm.returnPressed.connect(self._save_password)
        card_lay.addWidget(self.cnt_confirm)

        # 3. Message / Error display
        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet(f"color: {'#dc2626' if is_light else '#f87171'}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.hide()
        card_lay.addWidget(self.lbl_msg)

        # 4. Action buttons
        card_lay.addSpacing(4)
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.06)'};
                border: 1px solid {'rgba(0, 0, 0, 0.12)' if is_light else 'rgba(255, 255, 255, 0.12)'};
                border-radius: 8px;
                color: {text_col};
                font-weight: 600;
                font-size: 13px;
                padding: 0 16px;
            }}
            QPushButton:hover {{
                background: {'rgba(0, 0, 0, 0.09)' if is_light else 'rgba(255, 255, 255, 0.12)'};
            }}
        """)
        self.btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(self.btn_cancel)

        self.btn_save = QPushButton("Şifreyi Güncelle")
        self.btn_save.setFixedHeight(36)
        self.btn_save.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_save.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {accent_gradient_start}, stop:1 {accent_gradient_end});
                border: none;
                border-radius: 8px;
                color: #ffffff;
                font-weight: 700;
                font-size: 13px;
                padding: 0 18px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {accent_hover_start}, stop:1 {accent_hover_end});
            }}
        """)
        self.btn_save.clicked.connect(self._save_password)
        btn_box.addWidget(self.btn_save)

        card_lay.addLayout(btn_box)
        main_lay.addWidget(self.card)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            card_geo = QRect(self.card.mapToGlobal(QPoint(0, 0)), self.card.size())
            if not card_geo.contains(gp):
                event.accept()
                return
            # Allow dragging by clicking header area (top 60px of the card)
            header_rect = QRect(card_geo.x(), card_geo.y(), card_geo.width(), 60)
            if header_rect.contains(gp):
                self._is_dragging = True
                self._drag_start_pos = gp - self.pos()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.move(gp - self._drag_start_pos)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._positioned:
            self._positioned = True
            p = self.parentWidget()
            if p:
                p_geo = p.rect()
                p_center = p.mapToGlobal(p_geo.center())
                self.move(p_center.x() - self.width() // 2, p_center.y() - self.height() // 2)
            else:
                screen = QApplication.primaryScreen()
                if screen:
                    sg = screen.availableGeometry()
                    self.move(sg.center().x() - self.width() // 2, sg.center().y() - self.height() // 2)

        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                border_color = ctypes.c_int(0x00f8bd38)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_color), ctypes.sizeof(border_color))
            except Exception:
                pass

        self.raise_()
        self.activateWindow()
        if self.txt_current:
            self.txt_current.setFocus()
        else:
            self.txt_new.setFocus()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _shake(self):
        target = getattr(self, "card", self)
        orig = target.pos()
        anim = QPropertyAnimation(target, b"pos", self)
        anim.setDuration(340)
        anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        x, y = orig.x(), orig.y()
        anim.setKeyValueAt(0.0, QPoint(x, y))
        anim.setKeyValueAt(0.15, QPoint(x - 10, y))
        anim.setKeyValueAt(0.35, QPoint(x + 10, y))
        anim.setKeyValueAt(0.55, QPoint(x - 6, y))
        anim.setKeyValueAt(0.75, QPoint(x + 6, y))
        anim.setKeyValueAt(0.90, QPoint(x - 2, y))
        anim.setKeyValueAt(1.0, QPoint(x, y))
        self._shake_anim = anim
        anim.start()

    def _save_password(self):
        cur_pw = self.txt_current.text() if self.txt_current else ""
        new_pw = self.txt_new.text()
        conf_pw = self.txt_confirm.text()

        if not new_pw:
            self.lbl_msg.setText("Yeni şifre boş olamaz.")
            self.lbl_msg.show()
            self._shake()
            return

        if new_pw != conf_pw:
            self.lbl_msg.setText("Yeni şifreler birbiriyle eşleşmiyor.")
            self.lbl_msg.show()
            self._shake()
            return

        bypass = not self.is_current_user
        ok, msg = auth_service.change_password(self.username, cur_pw, new_pw, bypass_current=bypass)
        if ok:
            self.accept()
        else:
            self.lbl_msg.setText(msg)
            self.lbl_msg.show()
            self._shake()


class AddUserDialog(QDialog):
    """Dialog for creating a new Linux user account with Vitre frosted glass styling."""

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.tokens = get_theme_tokens(self.theme)
        is_light = self.tokens["is_light"]

        try:
            from src.vitre_shell.core.config import config as shell_cfg
            self._blur_enabled = bool(shell_cfg.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True

        self.setWindowTitle("Yeni Kullanıcı Ekle")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(True)
        self.setFixedWidth(470)

        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._positioned = False

        self._init_ui()

    def _init_ui(self):
        tokens = self.tokens
        is_light = tokens["is_light"]
        text_col = tokens["text_main"]
        text_muted = tokens["text_muted"]
        accent_blue = "#0284c7" if is_light else "#38bdf8"
        accent_gradient_start = "#0284c7" if is_light else "#38bdf8"
        accent_gradient_end = "#1d4ed8" if is_light else "#2563eb"
        accent_hover_start = "#38bdf8" if is_light else "#60a5fa"
        accent_hover_end = "#2563eb" if is_light else "#3b82f6"

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(16, 16, 16, 16)

        # Frosted glass acrylic card
        self.card = _FrostedDialogCard(self, tokens, self._blur_enabled)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 80 if is_light else 140))
        self.card.setGraphicsEffect(shadow)

        card_lay = QVBoxLayout(self.card)
        card_lay.setContentsMargins(22, 20, 22, 20)
        card_lay.setSpacing(10)

        # 1. Header
        hdr = QHBoxLayout()
        hdr.setSpacing(12)

        badge = QLabel()
        badge.setFixedSize(40, 40)
        badge.setStyleSheet(f"""
            QLabel {{
                background: {'rgba(2, 132, 199, 0.12)' if is_light else 'rgba(56, 189, 248, 0.15)'};
                border-radius: 10px;
                border: 1px solid {'rgba(2, 132, 199, 0.25)' if is_light else 'rgba(56, 189, 248, 0.25)'};
            }}
        """)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(SvgIconHelper.pixmap("user_plus", accent_blue, 20))
        hdr.addWidget(badge)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        t1 = QLabel("Yeni Kullanıcı Ekle")
        t1.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {text_col}; background: transparent; border: none;")
        t2 = QLabel("Sisteme giriş yapabilen yeni bir kullanıcı hesabı tanımlayın.")
        t2.setStyleSheet(f"font-size: 11.5px; color: {text_muted}; background: transparent; border: none;")
        t2.setWordWrap(True)
        titles.addWidget(t1)
        titles.addWidget(t2)
        hdr.addLayout(titles, 1)

        btn_cls = QPushButton()
        btn_cls.setFixedSize(28, 28)
        btn_cls.setCursor(QCursor(Qt.PointingHandCursor))
        btn_cls.setIcon(SvgIconHelper.icon("window_close", text_muted, 11))
        btn_cls.setIconSize(QSize(11, 11))
        btn_cls.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.06)'};
                border: 1px solid {'rgba(0, 0, 0, 0.08)' if is_light else 'rgba(255, 255, 255, 0.10)'};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.85);
                border-color: #ef4444;
            }}
        """)
        btn_cls.clicked.connect(self.reject)
        hdr.addWidget(btn_cls, 0, Qt.AlignTop)

        card_lay.addLayout(hdr)
        card_lay.addSpacing(2)

        # 2. Username
        lbl_u = QLabel("Kullanıcı Adı (Giriş için, küçük harf)")
        lbl_u.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        card_lay.addWidget(lbl_u)
        self.cnt_username, self.txt_username, _ = _create_modern_input_field(
            tokens, "user", "örnek: ahmet"
        )
        self.txt_username.returnPressed.connect(self._create_user)
        card_lay.addWidget(self.cnt_username)

        # 3. Display Name
        lbl_n = QLabel("Görünen Ad (Ad Soyad)")
        lbl_n.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        card_lay.addWidget(lbl_n)
        self.cnt_name, self.txt_name, _ = _create_modern_input_field(
            tokens, "user_check", "örnek: Ahmet Yılmaz"
        )
        self.txt_name.returnPressed.connect(self._create_user)
        card_lay.addWidget(self.cnt_name)

        # 4. Passwords
        lbl_p = QLabel("Şifre")
        lbl_p.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        card_lay.addWidget(lbl_p)
        self.cnt_password, self.txt_password, self.btn_eye_password = _create_modern_input_field(
            tokens, "lock", "Hesap şifresi...", is_password=True
        )
        self.txt_password.returnPressed.connect(self._create_user)
        card_lay.addWidget(self.cnt_password)

        lbl_c = QLabel("Şifre (Tekrar)")
        lbl_c.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        card_lay.addWidget(lbl_c)
        self.cnt_confirm, self.txt_confirm, self.btn_eye_confirm = _create_modern_input_field(
            tokens, "lock", "Şifreyi tekrar girin...", is_password=True
        )
        self.txt_confirm.returnPressed.connect(self._create_user)
        card_lay.addWidget(self.cnt_confirm)

        # 5. Sudo Permission Card Row
        card_lay.addSpacing(4)
        self.sudo_frame = QFrame()
        self.sudo_frame.setCursor(QCursor(Qt.PointingHandCursor))
        self.sudo_frame.setStyleSheet(f"""
            QFrame {{
                background: {'rgba(0, 0, 0, 0.03)' if is_light else 'rgba(255, 255, 255, 0.04)'};
                border: 1px solid {'rgba(0, 0, 0, 0.10)' if is_light else 'rgba(255, 255, 255, 0.10)'};
                border-radius: 10px;
            }}
            QFrame:hover {{
                background: {'rgba(0, 0, 0, 0.06)' if is_light else 'rgba(255, 255, 255, 0.06)'};
                border-color: {'rgba(0, 0, 0, 0.16)' if is_light else 'rgba(255, 255, 255, 0.16)'};
            }}
        """)
        sudo_lay = QHBoxLayout(self.sudo_frame)
        sudo_lay.setContentsMargins(12, 10, 12, 10)
        sudo_lay.setSpacing(12)

        s_badge = QLabel()
        s_badge.setFixedSize(32, 32)
        s_badge.setStyleSheet(f"""
            QLabel {{
                background: rgba(251, 191, 36, 0.14);
                border-radius: 8px;
                border: 1px solid rgba(251, 191, 36, 0.25);
            }}
        """)
        s_badge.setAlignment(Qt.AlignCenter)
        s_badge.setPixmap(SvgIconHelper.pixmap("shield", "#fbbf24", 16))
        sudo_lay.addWidget(s_badge)

        s_info = QVBoxLayout()
        s_info.setSpacing(2)
        s_t1 = QLabel("Yönetici (Sudo) İzni")
        s_t1.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {text_col}; background: transparent; border: none;")
        s_t2 = QLabel("Bu kullanıcı sistem yapılandırmasını yönetebilir.")
        s_t2.setStyleSheet(f"font-size: 11px; color: {text_muted}; background: transparent; border: none;")
        s_info.addWidget(s_t1)
        s_info.addWidget(s_t2)
        sudo_lay.addLayout(s_info, 1)

        self.chk_admin = QCheckBox()
        self.chk_admin.setCursor(QCursor(Qt.PointingHandCursor))
        self.chk_admin.setStyleSheet(f"""
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border-radius: 5px;
                border: 1.2px solid {'rgba(0, 0, 0, 0.22)' if is_light else 'rgba(255, 255, 255, 0.22)'};
                background: {'rgba(0, 0, 0, 0.04)' if is_light else 'rgba(255, 255, 255, 0.06)'};
            }}
            QCheckBox::indicator:hover {{
                border-color: {accent_blue};
            }}
            QCheckBox::indicator:checked {{
                background: {accent_blue};
                border-color: {accent_blue};
            }}
        """)
        sudo_lay.addWidget(self.chk_admin)
        card_lay.addWidget(self.sudo_frame)

        def _toggle_sudo_click(ev):
            self.chk_admin.setChecked(not self.chk_admin.isChecked())
            QFrame.mousePressEvent(self.sudo_frame, ev)

        self.sudo_frame.mousePressEvent = _toggle_sudo_click

        # 6. Message / Error display
        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet(f"color: {'#dc2626' if is_light else '#f87171'}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.hide()
        card_lay.addWidget(self.lbl_msg)

        # 7. Action buttons
        card_lay.addSpacing(4)
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.06)'};
                border: 1px solid {'rgba(0, 0, 0, 0.12)' if is_light else 'rgba(255, 255, 255, 0.12)'};
                border-radius: 8px;
                color: {text_col};
                font-weight: 600;
                font-size: 13px;
                padding: 0 16px;
            }}
            QPushButton:hover {{
                background: {'rgba(0, 0, 0, 0.09)' if is_light else 'rgba(255, 255, 255, 0.12)'};
            }}
        """)
        self.btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(self.btn_cancel)

        self.btn_save = QPushButton("Kullanıcıyı Oluştur")
        self.btn_save.setFixedHeight(36)
        self.btn_save.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_save.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {accent_gradient_start}, stop:1 {accent_gradient_end});
                border: none;
                border-radius: 8px;
                color: #ffffff;
                font-weight: 700;
                font-size: 13px;
                padding: 0 18px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {accent_hover_start}, stop:1 {accent_hover_end});
            }}
        """)
        self.btn_save.clicked.connect(self._create_user)
        btn_box.addWidget(self.btn_save)

        card_lay.addLayout(btn_box)
        main_lay.addWidget(self.card)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            card_geo = QRect(self.card.mapToGlobal(QPoint(0, 0)), self.card.size())
            if not card_geo.contains(gp):
                event.accept()
                return
            header_rect = QRect(card_geo.x(), card_geo.y(), card_geo.width(), 60)
            if header_rect.contains(gp):
                self._is_dragging = True
                self._drag_start_pos = gp - self.pos()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.move(gp - self._drag_start_pos)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._positioned:
            self._positioned = True
            p = self.parentWidget()
            if p:
                p_geo = p.rect()
                p_center = p.mapToGlobal(p_geo.center())
                self.move(p_center.x() - self.width() // 2, p_center.y() - self.height() // 2)
            else:
                screen = QApplication.primaryScreen()
                if screen:
                    sg = screen.availableGeometry()
                    self.move(sg.center().x() - self.width() // 2, sg.center().y() - self.height() // 2)

        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                border_color = ctypes.c_int(0x00f8bd38)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_color), ctypes.sizeof(border_color))
            except Exception:
                pass

        self.raise_()
        self.activateWindow()
        self.txt_username.setFocus()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _shake(self):
        target = getattr(self, "card", self)
        orig = target.pos()
        anim = QPropertyAnimation(target, b"pos", self)
        anim.setDuration(340)
        anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        x, y = orig.x(), orig.y()
        anim.setKeyValueAt(0.0, QPoint(x, y))
        anim.setKeyValueAt(0.15, QPoint(x - 10, y))
        anim.setKeyValueAt(0.35, QPoint(x + 10, y))
        anim.setKeyValueAt(0.55, QPoint(x - 6, y))
        anim.setKeyValueAt(0.75, QPoint(x + 6, y))
        anim.setKeyValueAt(0.90, QPoint(x - 2, y))
        anim.setKeyValueAt(1.0, QPoint(x, y))
        self._shake_anim = anim
        anim.start()

    def _create_user(self):
        uname = self.txt_username.text().strip().lower()
        dname = self.txt_name.text().strip()
        pw = self.txt_password.text()
        conf = self.txt_confirm.text()
        is_admin = self.chk_admin.isChecked()

        if not uname:
            self.lbl_msg.setText("Kullanıcı adı boş olamaz.")
            self.lbl_msg.show()
            self._shake()
            return

        if pw != conf:
            self.lbl_msg.setText("Şifreler eşleşmiyor.")
            self.lbl_msg.show()
            self._shake()
            return

        ok, msg = auth_service.create_user(uname, dname, pw, is_admin=is_admin)
        if ok:
            self.accept()
        else:
            self.lbl_msg.setText(msg)
            self.lbl_msg.show()
            self._shake()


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
        dlg = ChangePasswordDialog(username, is_current_user=is_current, parent=self.window() or self, theme=self.theme)
        if dlg.exec():
            QMessageBox.information(self, "Başarılı", f"'{username}' için şifre başarıyla güncellendi.")
            self.reload_users()

    def _open_add_user(self):
        dlg = AddUserDialog(parent=self.window() or self, theme=self.theme)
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
