# -*- coding: utf-8 -*-
"""
Vitre UI - VitreLockScreen (Oturum / Kilit Ekranı Yüzeyi)
Hardware-accelerated frosted acrylic fullscreen lock & session screen surface.
Features:
- Centralized frosted glass backdrop with unified wallpaper blur & noise grain via VitreBackdropOverlay
- Dynamic live clock and localized calendar date formatting
- System branding with scalable VitreLogo and status indicators (Network, Battery, Keyboard layout)
- Frosted center login card (VitreLoginCard) with user avatar, password visibility toggle,
  CapsLock detection, error shake animation, and PAM authentication
- Expandable horizontal user drawer (VitreUserListDrawer) for fast multi-user switching
- Flexible operation modes: 'lock' (for active desktop sessions) and 'session' (for greeter / display manager)
"""

import sys
import time
from pathlib import Path
from typing import Optional, Dict, Any, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QGraphicsDropShadowEffect, QFrame, QSizePolicy, QApplication
)
from PySide6.QtGui import (
    QPainter, QColor, QPixmap, QFont, QPen, QBrush, QLinearGradient,
    QKeyEvent, QAction, QIcon, QPainterPath, QCursor
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, QPoint, QRectF, QPropertyAnimation,
    QEasingCurve, Signal, QLocale, QDate
)

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette, ThemeMode
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.avatar import VitreAvatar, UserAvatar
from src.vitre_ui.surfaces.backdrop import VitreBackdrop, VitreBackdropOverlay

# Safe service bridge imports with fallback
try:
    from src.vitre_shell.core.i18n import _, get_current_language, subscribe
except Exception:
    def _(text: str) -> str:
        return text
    def get_current_language() -> str:
        return "tr"
    def subscribe(fn):
        pass

try:
    from src.vitre_shell.services.auth_service import auth_service
except Exception:
    class _DummyAuth:
        def get_system_users(self):
            return [{"username": "artan", "display_name": "ArtanOS User", "avatar": None}]
        def authenticate(self, username, password):
            return bool(password)
    auth_service = _DummyAuth()

try:
    from src.vitre_shell.services.session import session_service
except Exception:
    class _DummySession:
        def logout(self): pass
        def reboot(self): pass
        def power_off(self): pass
        def suspend(self): pass
    session_service = _DummySession()

try:
    from src.vitre_shell.services.battery import battery_service
except Exception:
    class _DummyBattery:
        percent = 100
        is_charging = False
    battery_service = _DummyBattery()

try:
    from src.vitre_shell.services.network import network_service
except Exception:
    class _DummyNetwork:
        is_connected = True
        ssid = "Connected"
    network_service = _DummyNetwork()


class VitreUserListDrawer(QFrame, VitreElementMixin):
    """
    Horizontal expandable drawer displaying all system users for quick selection.
    """
    user_selected = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None, theme=None, id: Optional[str] = "userListDrawer", **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.setObjectName("userListDrawer")
        self.setStyleSheet("""
            QFrame#userListDrawer {
                background: rgba(15, 23, 42, 0.90);
                border: 1.2px solid rgba(255, 255, 255, 0.20);
                border-radius: 16px;
            }
        """)
        self.h_layout = QHBoxLayout(self)
        self.h_layout.setContentsMargins(14, 10, 14, 10)
        self.h_layout.setSpacing(12)
        self.h_layout.setAlignment(Qt.AlignCenter)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 140))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)

        self.hide()

    def set_users(self, users: List[Dict[str, Any]], current_idx: int = 0):
        """Populates user drawer with interactive user pills."""
        while self.h_layout.count():
            item = self.h_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        for idx, u in enumerate(users):
            d_name = u.get("display_name") or u.get("username") or _("User")
            u_name = u.get("username", "")
            is_active = (idx == current_idx)

            btn = QPushButton(self)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(38)
            btn.setIcon(SvgIconHelper.icon("user", "#38bdf8" if is_active else "#cbd5e1", 16))
            btn.setIconSize(QSize(16, 16))
            btn.setText(f" {d_name} (@{u_name})")
            btn.setToolTip(_("Switch to {user}").format(user=d_name))

            if is_active:
                btn.setStyleSheet("""
                    QPushButton {
                        background: rgba(59, 130, 246, 0.35);
                        border: 1.5px solid #38bdf8;
                        border-radius: 10px;
                        color: #ffffff;
                        font-size: 13px;
                        font-weight: 700;
                        padding: 6px 16px;
                        min-height: 38px;
                    }
                    QPushButton:hover {
                        background: rgba(59, 130, 246, 0.50);
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background: rgba(255, 255, 255, 0.08);
                        border: 1px solid rgba(255, 255, 255, 0.14);
                        border-radius: 10px;
                        color: #cbd5e1;
                        font-size: 13px;
                        font-weight: 600;
                        padding: 6px 16px;
                        min-height: 38px;
                    }
                    QPushButton:hover {
                        background: rgba(255, 255, 255, 0.18);
                        border: 1px solid rgba(255, 255, 255, 0.28);
                        color: #ffffff;
                    }
                """)

            btn.clicked.connect(lambda _, i=idx: self.user_selected.emit(i))
            self.h_layout.addWidget(btn)
            btn.show()


class VitreLoginCard(QFrame, VitreElementMixin):
    """
    Frosted acrylic center card for user authentication and user selection.
    Integrates VitreAvatar, modern password field, CapsLock alert, and shake animation.
    """
    authenticated = Signal(str)  # Emits username on successful unlock
    user_changed = Signal(int)   # Emits index of selected user

    def __init__(self, parent: Optional[QWidget] = None, theme=None, id: Optional[str] = "loginCard", **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.users: List[Dict[str, Any]] = []
        self.current_user_idx: int = 0
        self._is_authenticating = False

        self.setFixedWidth(380)
        self.setStyleSheet("""
            QFrame#loginCard {
                background: rgba(15, 23, 42, 0.65);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 20px;
            }
        """)
        self.setObjectName("loginCard")

        # Soft drop shadow for elevation
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(32)
        shadow.setColor(QColor(0, 0, 0, 120))
        shadow.setOffset(0, 8)
        self.setGraphicsEffect(shadow)

        self._init_ui()
        self.load_users()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)
        layout.setAlignment(Qt.AlignCenter)

        # 1. Avatar (Standard VitreAvatar)
        self.avatar = VitreAvatar(size=84, parent=self)
        layout.addWidget(self.avatar, alignment=Qt.AlignCenter)

        # 2. Display Name
        self.lbl_name = QLabel(_("ArtanOS User"), self)
        self.lbl_name.setStyleSheet("color: #ffffff; font-size: 19px; font-weight: 700; background: transparent;")
        self.lbl_name.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_name)

        # 3. Username / Role pill
        self.lbl_user = QLabel("@artan", self)
        self.lbl_user.setStyleSheet("color: #94a3b8; font-size: 13px; font-weight: 500; background: transparent;")
        self.lbl_user.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_user)

        # 4. Password Input Container
        self.pw_container = QFrame(self)
        self.pw_container.setFixedHeight(48)
        self.pw_container.setStyleSheet("""
            QFrame {
                background: rgba(0, 0, 0, 0.45);
                border: 1.2px solid rgba(255, 255, 255, 0.18);
                border-radius: 14px;
            }
            QFrame:focus-within {
                border: 1.5px solid #3b82f6;
                background: rgba(0, 0, 0, 0.60);
            }
        """)
        pw_layout = QHBoxLayout(self.pw_container)
        pw_layout.setContentsMargins(14, 0, 8, 0)
        pw_layout.setSpacing(10)
        pw_layout.setAlignment(Qt.AlignVCenter)

        # Lock icon indicator (SVG, centered)
        lbl_lock = QLabel(self.pw_container)
        lbl_lock.setFixedSize(18, 18)
        lbl_lock.setAlignment(Qt.AlignCenter)
        lbl_lock.setPixmap(SvgIconHelper.pixmap("lock", "#94a3b8", 18))
        lbl_lock.setStyleSheet("border: none; background: transparent; padding: 0px; margin: 0px;")
        pw_layout.addWidget(lbl_lock, 0, Qt.AlignVCenter)

        # Password LineEdit
        self.txt_password = QLineEdit(self.pw_container)
        self.txt_password.setEchoMode(QLineEdit.Password)
        self.txt_password.setPlaceholderText(_("Enter password..."))
        self.txt_password.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                color: #ffffff;
                font-size: 14px;
                padding: 0px 4px;
                margin: 0px;
                height: 32px;
            }
        """)
        self.txt_password.returnPressed.connect(self.attempt_login)
        pw_layout.addWidget(self.txt_password, 1, Qt.AlignVCenter)

        # Eye visibility toggle button
        self.btn_eye = QPushButton(self.pw_container)
        self.btn_eye.setFixedSize(32, 32)
        self.btn_eye.setCursor(Qt.PointingHandCursor)
        self.btn_eye.setIcon(SvgIconHelper.icon("eye", "#94a3b8", 16))
        self.btn_eye.setIconSize(QSize(16, 16))
        self.btn_eye.setToolTip(_("Show / Hide Password"))
        self.btn_eye.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
                margin: 0px;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.12); }
        """)
        self.btn_eye.clicked.connect(self._toggle_password_visibility)
        pw_layout.addWidget(self.btn_eye, 0, Qt.AlignVCenter)

        # Submit arrow button
        self.btn_submit = QPushButton(self.pw_container)
        self.btn_submit.setFixedSize(36, 36)
        self.btn_submit.setCursor(Qt.PointingHandCursor)
        self.btn_submit.setIcon(SvgIconHelper.icon("arrow_right", "#ffffff", 16))
        self.btn_submit.setIconSize(QSize(16, 16))
        self.btn_submit.setToolTip(_("Unlock"))
        self.btn_submit.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3b82f6, stop:1 #2563eb);
                border: none;
                border-radius: 9px;
                padding: 0px;
                margin: 0px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #60a5fa, stop:1 #3b82f6);
            }
            QPushButton:pressed { background: #1d4ed8; }
        """)
        self.btn_submit.clicked.connect(self.attempt_login)
        pw_layout.addWidget(self.btn_submit, 0, Qt.AlignVCenter)

        layout.addWidget(self.pw_container)

        # 5. Error & Status Badge
        self.lbl_error = QLabel("", self)
        self.lbl_error.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600; background: transparent;")
        self.lbl_error.setAlignment(Qt.AlignCenter)
        self.lbl_error.hide()
        layout.addWidget(self.lbl_error)

        # 6. CapsLock Warning
        self.lbl_caps = QFrame(self)
        self.lbl_caps.setStyleSheet("background: transparent; border: none;")
        caps_layout = QHBoxLayout(self.lbl_caps)
        caps_layout.setContentsMargins(0, 0, 0, 0)
        caps_layout.setSpacing(6)
        caps_layout.setAlignment(Qt.AlignCenter)

        caps_icon = QLabel(self.lbl_caps)
        caps_icon.setFixedSize(14, 14)
        caps_icon.setPixmap(SvgIconHelper.pixmap("caps_lock", "#fbbf24", 14))
        caps_icon.setStyleSheet("background: transparent; border: none;")
        caps_layout.addWidget(caps_icon)

        self.caps_text = QLabel(_("Caps Lock is ON"), self.lbl_caps)
        self.caps_text.setStyleSheet("color: #fbbf24; font-size: 11px; font-weight: bold; background: transparent; border: none;")
        caps_layout.addWidget(self.caps_text)

        self.lbl_caps.hide()
        layout.addWidget(self.lbl_caps)

    def retranslate_ui(self):
        """Refreshes localized labels, placeholders, and tooltips in login card."""
        self.txt_password.setPlaceholderText(_("Enter password..."))
        self.btn_eye.setToolTip(_("Show / Hide Password"))
        self.btn_submit.setToolTip(_("Unlock"))
        if hasattr(self, "caps_text"):
            self.caps_text.setText(_("Caps Lock is ON"))
        if self.users and 0 <= self.current_user_idx < len(self.users):
            u = self.users[self.current_user_idx]
            d_name = u.get("display_name")
            if not d_name or d_name in ("ArtanOS User", "ArtanOS Kullanıcısı", "ArtanOS Benutzer", "Utilisateur ArtanOS"):
                self.lbl_name.setText(_("ArtanOS User"))
            else:
                self.lbl_name.setText(d_name)

    def load_users(self):
        """Loads system users into card."""
        self.users = auth_service.get_system_users()
        if not self.users:
            self.users = [{"username": "artan", "display_name": _("ArtanOS User"), "avatar": None}]
        self.current_user_idx = 0
        self._update_user_view()

    @property
    def current_user(self) -> Dict[str, Any]:
        if self.users and 0 <= self.current_user_idx < len(self.users):
            return self.users[self.current_user_idx]
        return {"username": "artan", "display_name": _("ArtanOS User"), "avatar": None}

    def select_user(self, idx: int):
        """Selects user by index and refreshes card."""
        if self.users and 0 <= idx < len(self.users):
            self.current_user_idx = idx
            self._update_user_view()

    def _update_user_view(self):
        if not self.users:
            return
        u = self.users[self.current_user_idx]
        self.lbl_name.setText(u.get("display_name", u["username"]))
        self.lbl_user.setText(f"@{u['username']}")
        self.avatar.set_user(u.get("display_name", u["username"]), u.get("avatar"))
        self.txt_password.clear()
        self.lbl_error.hide()
        self.txt_password.setFocus()
        self.user_changed.emit(self.current_user_idx)

    def _toggle_password_visibility(self):
        if self.txt_password.echoMode() == QLineEdit.Password:
            self.txt_password.setEchoMode(QLineEdit.Normal)
            self.btn_eye.setIcon(SvgIconHelper.icon("eye_off", "#38bdf8", 16))
        else:
            self.txt_password.setEchoMode(QLineEdit.Password)
            self.btn_eye.setIcon(SvgIconHelper.icon("eye", "#94a3b8", 16))

    def attempt_login(self):
        """Validates password via PAM and emits authenticated on success."""
        if self._is_authenticating:
            return
        if not self.users:
            return

        username = self.users[self.current_user_idx]["username"]
        password = self.txt_password.text()

        self._is_authenticating = True
        self.btn_submit.setEnabled(False)
        self.lbl_error.hide()

        ok = auth_service.authenticate(username, password)
        self._is_authenticating = False
        self.btn_submit.setEnabled(True)

        if ok:
            self.lbl_error.setStyleSheet("color: #4ade80; font-size: 12px; font-weight: 600;")
            self.lbl_error.setText(_("Login successful..."))
            self.lbl_error.show()
            QTimer.singleShot(150, lambda: self.authenticated.emit(username))
        else:
            self.lbl_error.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600;")
            self.lbl_error.setText(_("Incorrect password. Please try again."))
            self.lbl_error.show()
            self._shake_card()
            self.txt_password.selectAll()
            self.txt_password.setFocus()

    def _shake_card(self):
        """Horizontal shake animation on login failure."""
        orig_pos = self.pos()
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(350)
        anim.setEasingCurve(QEasingCurve.OutQuad)

        x, y = orig_pos.x(), orig_pos.y()
        anim.setKeyValueAt(0.0, QPoint(x, y))
        anim.setKeyValueAt(0.15, QPoint(x - 14, y))
        anim.setKeyValueAt(0.35, QPoint(x + 14, y))
        anim.setKeyValueAt(0.55, QPoint(x - 10, y))
        anim.setKeyValueAt(0.75, QPoint(x + 10, y))
        anim.setKeyValueAt(0.90, QPoint(x - 4, y))
        anim.setKeyValueAt(1.0, QPoint(x, y))
        anim.start()


class VitreLockScreen(VitreBackdropOverlay):
    """
    Standardized Fullscreen Frosted Acrylic Lock Screen & Session Screen.
    Inherits VitreBackdropOverlay for centralized wallpaper blur, noise grain, and highlight levels.
    Supports both 'lock' mode (active desktop session) and 'session' mode (greeter / DM).
    """
    unlocked = Signal(str)
    logout_requested = Signal()
    reboot_requested = Signal()
    poweroff_requested = Signal()
    suspend_requested = Signal()

    def __init__(
        self,
        mode: str = "lock",
        theme=None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = "lockScreenOverlay",
        **kwargs
    ):
        super().__init__(
            theme=theme,
            level=VitreBackdrop.LEVEL_PROMINENT,
            parent=parent,
            id=id,
            dismiss_on_click=False,
            **kwargs
        )
        self.mode = mode.lower()  # 'lock' or 'session'
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

        # Ticking timer for Live Clock & Date
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start(1000)

        self._init_ui()
        subscribe(self.retranslate_ui)

    def set_mode(self, mode: str):
        """Switches between 'lock' (desktop session) and 'session' (greeter) mode."""
        self.mode = mode.lower()
        if hasattr(self, "btn_logout"):
            self.btn_logout.setVisible(self.mode == "lock")
        if hasattr(self, "btn_suspend"):
            self.btn_suspend.setVisible(self.mode == "session")

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(40, 30, 40, 30)
        main_layout.setSpacing(0)

        # -------------------------------------------------------------------
        # 1. Top Status Bar (Logo, Network, Battery, Keyboard Layout)
        # -------------------------------------------------------------------
        top_bar = QWidget(self)
        top_bar.setStyleSheet("background: transparent;")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(12)
        top_layout.setAlignment(Qt.AlignVCenter)

        # Brand Logo & Title
        brand_box = QWidget(top_bar)
        brand_box.setStyleSheet("background: transparent;")
        brand_layout = QHBoxLayout(brand_box)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(8)
        brand_layout.setAlignment(Qt.AlignVCenter)

        # Brand Logo — official artan-icon.png
        self.logo_icon = QLabel(brand_box)
        self.logo_icon.setFixedSize(24, 24)
        self.logo_icon.setScaledContents(True)
        _logo_path = Path(__file__).resolve().parent.parent.parent.parent / "artan-icon.png"
        if _logo_path.exists():
            self.logo_icon.setPixmap(QPixmap(str(_logo_path)))
        else:
            self.logo_icon.setText("A")
            self.logo_icon.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 800; background: transparent;")
        brand_layout.addWidget(self.logo_icon, 0, Qt.AlignVCenter)

        self.lbl_logo = QLabel("Artan", brand_box)
        self.lbl_logo.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 800; background: transparent;")
        brand_layout.addWidget(self.lbl_logo, 0, Qt.AlignVCenter)

        top_layout.addWidget(brand_box, 0, Qt.AlignVCenter)
        top_layout.addStretch()

        # Keyboard layout pill (TR / EN toggle)
        self.btn_layout = QPushButton("TR", top_bar)
        self.btn_layout.setToolTip(_("Keyboard Layout"))
        self.btn_layout.setFixedSize(44, 32)
        self.btn_layout.setCursor(Qt.PointingHandCursor)
        self.btn_layout.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.12);
                border: 1px solid rgba(255, 255, 255, 0.18);
                border-radius: 8px;
                color: #ffffff;
                font-size: 12px;
                font-weight: 700;
                padding: 0px;
                margin: 0px;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.25); }
        """)
        self.btn_layout.clicked.connect(self._toggle_kb_layout)
        top_layout.addWidget(self.btn_layout, 0, Qt.AlignVCenter)

        # Network Indicator Pill
        self.net_pill = QFrame(top_bar)
        self.net_pill.setFixedHeight(32)
        self.net_pill.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
            }
        """)
        net_layout = QHBoxLayout(self.net_pill)
        net_layout.setContentsMargins(10, 0, 12, 0)
        net_layout.setSpacing(6)
        net_layout.setAlignment(Qt.AlignVCenter)

        self.lbl_net_icon = QLabel(self.net_pill)
        self.lbl_net_icon.setFixedSize(14, 14)
        self.lbl_net_icon.setAlignment(Qt.AlignCenter)
        self.lbl_net_icon.setPixmap(SvgIconHelper.pixmap("wifi", "#38bdf8", 14))
        self.lbl_net_icon.setStyleSheet("border: none; background: transparent; padding: 0px; margin: 0px;")
        net_layout.addWidget(self.lbl_net_icon, 0, Qt.AlignVCenter)

        self.lbl_net = QLabel(_("Connected"), self.net_pill)
        self.lbl_net.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.lbl_net.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 600; border: none; background: transparent; padding: 0px; margin: 0px;")
        net_layout.addWidget(self.lbl_net, 0, Qt.AlignVCenter)
        top_layout.addWidget(self.net_pill, 0, Qt.AlignVCenter)

        # Battery Indicator Pill
        self.bat_pill = QFrame(top_bar)
        self.bat_pill.setFixedHeight(32)
        self.bat_pill.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
            }
        """)
        bat_layout = QHBoxLayout(self.bat_pill)
        bat_layout.setContentsMargins(10, 0, 12, 0)
        bat_layout.setSpacing(6)
        bat_layout.setAlignment(Qt.AlignVCenter)

        self.lbl_bat_icon = QLabel(self.bat_pill)
        self.lbl_bat_icon.setFixedSize(14, 14)
        self.lbl_bat_icon.setAlignment(Qt.AlignCenter)
        self.lbl_bat_icon.setPixmap(SvgIconHelper.pixmap("battery", "#38bdf8", 14))
        self.lbl_bat_icon.setStyleSheet("border: none; background: transparent; padding: 0px; margin: 0px;")
        bat_layout.addWidget(self.lbl_bat_icon, 0, Qt.AlignVCenter)

        self.lbl_bat = QLabel("%100", self.bat_pill)
        self.lbl_bat.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.lbl_bat.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 600; border: none; background: transparent; padding: 0px; margin: 0px;")
        bat_layout.addWidget(self.lbl_bat, 0, Qt.AlignVCenter)
        top_layout.addWidget(self.bat_pill, 0, Qt.AlignVCenter)

        main_layout.addWidget(top_bar)
        main_layout.addStretch(1)

        # -------------------------------------------------------------------
        # 2. Hero Clock & Date
        # -------------------------------------------------------------------
        clock_box = QWidget(self)
        clock_box.setStyleSheet("background: transparent;")
        clock_layout = QVBoxLayout(clock_box)
        clock_layout.setContentsMargins(0, 0, 0, 0)
        clock_layout.setSpacing(4)
        clock_layout.setAlignment(Qt.AlignCenter)

        self.lbl_clock = QLabel("12:00", clock_box)
        self.lbl_clock.setStyleSheet("""
            color: #ffffff;
            font-size: 68px;
            font-weight: 800;
            letter-spacing: -1px;
            background: transparent;
        """)
        self.lbl_clock.setAlignment(Qt.AlignCenter)
        clock_layout.addWidget(self.lbl_clock)

        self.lbl_date = QLabel("Pazar, 30 Ağustos 2026", clock_box)
        self.lbl_date.setStyleSheet("color: #cbd5e1; font-size: 16px; font-weight: 500; background: transparent;")
        self.lbl_date.setAlignment(Qt.AlignCenter)
        clock_layout.addWidget(self.lbl_date)

        main_layout.addWidget(clock_box)
        main_layout.addSpacing(18)

        # -------------------------------------------------------------------
        # 3. Center User Switcher Button & Horizontal Drawer
        # -------------------------------------------------------------------
        self.user_switcher_container = QWidget(self)
        self.user_switcher_container.setStyleSheet("background: transparent;")
        us_layout = QVBoxLayout(self.user_switcher_container)
        us_layout.setContentsMargins(0, 0, 0, 0)
        us_layout.setSpacing(8)
        us_layout.setAlignment(Qt.AlignCenter)

        self.btn_user_switch = QPushButton(self.user_switcher_container)
        self.btn_user_switch.setCursor(Qt.PointingHandCursor)
        self.btn_user_switch.setMinimumHeight(36)
        self.btn_user_switch.setToolTip(_("Switch User"))
        self.btn_user_switch.setIcon(SvgIconHelper.icon("user", "#38bdf8", 16))
        self.btn_user_switch.setIconSize(QSize(16, 16))
        self.btn_user_switch.setStyleSheet("""
            QPushButton {
                background: rgba(15, 23, 42, 0.70);
                border: 1.2px solid rgba(255, 255, 255, 0.22);
                border-radius: 18px;
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                padding: 6px 18px;
                min-height: 36px;
            }
            QPushButton:hover {
                background: rgba(30, 41, 59, 0.90);
                border: 1.2px solid #38bdf8;
                color: #38bdf8;
            }
        """)
        self.btn_user_switch.clicked.connect(self._toggle_user_drawer)
        us_layout.addWidget(self.btn_user_switch, alignment=Qt.AlignCenter)

        self.user_drawer = VitreUserListDrawer(self.user_switcher_container)
        self.user_drawer.user_selected.connect(self._on_user_selected)
        us_layout.addWidget(self.user_drawer, alignment=Qt.AlignCenter)

        main_layout.addWidget(self.user_switcher_container, alignment=Qt.AlignCenter)
        main_layout.addSpacing(12)

        # -------------------------------------------------------------------
        # 4. Center Login Card
        # -------------------------------------------------------------------
        self.login_card = VitreLoginCard(self)
        self.login_card.authenticated.connect(self._on_authenticated)
        self.login_card.user_changed.connect(lambda _: self._update_user_switch_button())
        main_layout.addWidget(self.login_card, alignment=Qt.AlignCenter)

        main_layout.addStretch(2)

        # -------------------------------------------------------------------
        # 5. Bottom Action Footer
        # -------------------------------------------------------------------
        footer = QWidget(self)
        footer.setStyleSheet("background: transparent;")
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(0, 0, 0, 0)
        f_layout.setSpacing(12)
        f_layout.setAlignment(Qt.AlignCenter)

        btn_style = """
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 9px;
                color: #cbd5e1;
                font-size: 13px;
                font-weight: 600;
                padding: 6px 18px;
                min-height: 38px;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.18); color: #ffffff; }
        """

        # Log Out button (shown only in lock mode)
        self.btn_logout = QPushButton(_("Log Out"), footer)
        self.btn_logout.setIcon(SvgIconHelper.icon("log_out", "#cbd5e1", 16))
        self.btn_logout.setIconSize(QSize(16, 16))
        self.btn_logout.setMinimumHeight(38)
        self.btn_logout.setToolTip(_("Log out of the current session"))
        self.btn_logout.setStyleSheet(btn_style)
        self.btn_logout.clicked.connect(self._on_logout_clicked)
        self.btn_logout.setVisible(self.mode == "lock")
        f_layout.addWidget(self.btn_logout)

        # Suspend / Sleep button (shown in session mode)
        self.btn_suspend = QPushButton(_("Sleep"), footer)
        self.btn_suspend.setIcon(SvgIconHelper.icon("moon", "#cbd5e1", 16))
        self.btn_suspend.setIconSize(QSize(16, 16))
        self.btn_suspend.setMinimumHeight(38)
        self.btn_suspend.setToolTip(_("Suspend computer"))
        self.btn_suspend.setStyleSheet(btn_style)
        self.btn_suspend.clicked.connect(self._on_suspend_clicked)
        self.btn_suspend.setVisible(self.mode == "session")
        f_layout.addWidget(self.btn_suspend)

        # Restart button
        self.btn_reboot = QPushButton(_("Restart"), footer)
        self.btn_reboot.setIcon(SvgIconHelper.icon("refresh", "#cbd5e1", 16))
        self.btn_reboot.setIconSize(QSize(16, 16))
        self.btn_reboot.setMinimumHeight(38)
        self.btn_reboot.setToolTip(_("Restart the computer"))
        self.btn_reboot.setStyleSheet(btn_style)
        self.btn_reboot.clicked.connect(self._on_reboot_clicked)
        f_layout.addWidget(self.btn_reboot)

        # Shut Down button
        self.btn_shutdown = QPushButton(_("Shut Down"), footer)
        self.btn_shutdown.setIcon(SvgIconHelper.icon("power", "#f87171", 16))
        self.btn_shutdown.setIconSize(QSize(16, 16))
        self.btn_shutdown.setMinimumHeight(38)
        self.btn_shutdown.setToolTip(_("Shut down the computer"))
        self.btn_shutdown.setStyleSheet(btn_style)
        self.btn_shutdown.clicked.connect(self._on_shutdown_clicked)
        f_layout.addWidget(self.btn_shutdown)

        main_layout.addWidget(footer)

        self._update_user_switch_button()
        self._on_tick()

    def _on_logout_clicked(self):
        self.logout_requested.emit()
        session_service.logout()

    def _on_reboot_clicked(self):
        self.reboot_requested.emit()
        session_service.reboot()

    def _on_shutdown_clicked(self):
        self.poweroff_requested.emit()
        session_service.power_off()

    def _on_suspend_clicked(self):
        self.suspend_requested.emit()
        session_service.suspend()

    def _update_user_switch_button(self):
        """Updates top-center user button text and icon with active user name."""
        if not hasattr(self, "login_card") or not hasattr(self, "btn_user_switch"):
            return
        u = self.login_card.current_user
        d_name = u.get("display_name") or u.get("username") or _("User")
        u_name = u.get("username", "")
        is_open = hasattr(self, "user_drawer") and self.user_drawer.isVisible()
        self.btn_user_switch.setIcon(SvgIconHelper.icon("user_switch" if is_open else "user", "#38bdf8", 16))
        self.btn_user_switch.setText(f" {d_name} (@{u_name})")
        self.btn_user_switch.setToolTip(_("Switch User"))

    def _toggle_user_drawer(self):
        """Toggles visibility of horizontal user list drawer."""
        if not hasattr(self, "user_drawer"):
            return
        if self.user_drawer.isVisible():
            self.user_drawer.hide()
        else:
            self.user_drawer.set_users(self.login_card.users, self.login_card.current_user_idx)
            self.user_drawer.show()
        self._update_user_switch_button()

    def _on_user_selected(self, index: int):
        """Handles selection of a user from the horizontal drawer."""
        self.login_card.select_user(index)
        if hasattr(self, "user_drawer"):
            self.user_drawer.hide()
        self._update_user_switch_button()

    def _on_tick(self):
        """Updates clock, date, network, and battery status."""
        now = time.localtime()
        self.lbl_clock.setText(time.strftime("%H:%M", now))

        # Localized Date via QLocale
        lang_code = get_current_language() or "tr"
        loc = QLocale(lang_code)
        d_str = loc.toString(QDate.currentDate(), QLocale.FormatType.LongFormat)
        self.lbl_date.setText(d_str)

        # Dynamic Network update with SVG icons
        if hasattr(self, "lbl_net_icon") and hasattr(self, "lbl_net"):
            is_conn = getattr(network_service, "is_connected", True)
            if is_conn:
                ssid = getattr(network_service, "ssid", "") or _("Connected")
                disp_ssid = ssid if len(ssid) <= 16 else (ssid[:14] + "…")
                self.lbl_net_icon.setPixmap(SvgIconHelper.pixmap("wifi", "#38bdf8", 14))
                self.lbl_net.setText(disp_ssid)
                self.net_pill.setToolTip(_("Network: Connected"))
            else:
                self.lbl_net_icon.setPixmap(SvgIconHelper.pixmap("wifi_off", "#94a3b8", 14))
                self.lbl_net.setText(_("No Connection"))
                self.net_pill.setToolTip(_("Network: Disconnected"))

        # Battery update with SVG icons
        if hasattr(battery_service, "percent") and hasattr(self, "lbl_bat"):
            pct = battery_service.percent
            charging = getattr(battery_service, "is_charging", False)
            if hasattr(self, "lbl_bat_icon"):
                if charging:
                    self.lbl_bat_icon.setPixmap(SvgIconHelper.pixmap("battery_charging", "#fbbf24", 14))
                else:
                    self.lbl_bat_icon.setPixmap(SvgIconHelper.pixmap("battery", "#38bdf8", 14))
            self.lbl_bat.setText(f"%{pct}" if (lang_code == "tr") else f"{pct}%")
            self.bat_pill.setToolTip(f"{_('Battery')}: {pct}%")

    def _toggle_kb_layout(self):
        cur = self.btn_layout.text()
        self.btn_layout.setText("EN" if cur == "TR" else "TR")

    def retranslate_ui(self, lang_code: Optional[str] = None):
        """Dynamically retranslates all widgets in the lock screen overlay."""
        if hasattr(self, "login_card"):
            self.login_card.retranslate_ui()
        if hasattr(self, "btn_logout"):
            self.btn_logout.setText(_("Log Out"))
            self.btn_logout.setToolTip(_("Log out of the current session"))
        if hasattr(self, "btn_suspend"):
            self.btn_suspend.setText(_("Sleep"))
            self.btn_suspend.setToolTip(_("Suspend computer"))
        if hasattr(self, "btn_reboot"):
            self.btn_reboot.setText(_("Restart"))
            self.btn_reboot.setToolTip(_("Restart the computer"))
        if hasattr(self, "btn_shutdown"):
            self.btn_shutdown.setText(_("Shut Down"))
            self.btn_shutdown.setToolTip(_("Shut down the computer"))
        if hasattr(self, "btn_layout"):
            self.btn_layout.setToolTip(_("Keyboard Layout"))
        if hasattr(self, "btn_user_switch"):
            self.btn_user_switch.setToolTip(_("Switch User"))
        self._update_user_switch_button()
        self._on_tick()

    def show_lock(self):
        """Displays lock screen overlay, reloads users, and focuses input."""
        self.retranslate_ui()
        self.login_card.load_users()
        if hasattr(self, "user_drawer"):
            self.user_drawer.hide()
        self._update_user_switch_button()
        p = self.parentWidget()
        if p and p.width() > 0 and p.height() > 0:
            self.setGeometry(p.rect())
        else:
            screen = (
                (QApplication.screenAt(QCursor.pos()) if QApplication.instance() else None)
                or (QApplication.primaryScreen() if QApplication.instance() else None)
            )
            if screen:
                self.setGeometry(screen.geometry())
            else:
                self.resize(1280, 800)

        self._backdrop_opacity = 1.0
        self.show()
        self.raise_()
        self.setFocus()
        self.login_card.txt_password.setFocus()

    def hide_lock(self):
        """Hides lock screen and resets password field."""
        self.login_card.txt_password.clear()
        self.hide()

    def _on_authenticated(self, username: str):
        self.hide_lock()
        self.unlocked.emit(username)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_CapsLock:
            self.login_card.lbl_caps.setVisible(not self.login_card.lbl_caps.isVisible())
        elif event.key() == Qt.Key_Escape:
            self.login_card.txt_password.clear()
        super().keyPressEvent(event)

    def paintEvent(self, event):
        # 1. Centralized wallpaper blur and noise grain from VitreBackdrop
        super().paintEvent(event)

        # 2. Dark Acrylic Glass Vignette Overlay
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(10, 15, 30, 160))
        grad.setColorAt(0.5, QColor(15, 23, 42, 210))
        grad.setColorAt(1.0, QColor(5, 10, 20, 240))
        painter.fillRect(0, 0, w, h, grad)


# Compatibility Aliases
LockScreenOverlay = VitreLockScreen
LoginCard = VitreLoginCard
UserListDrawer = VitreUserListDrawer
VitreAuthCard = VitreLoginCard
