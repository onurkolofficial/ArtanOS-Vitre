"""
Vitre Desktop Environment - Lock & Login Screen (Oturum / Kilit Ekranı)
Frosted acrylic glass fullscreen lock screen with PAM password verification,
live clock, user switching, network/battery/power indicators, and smooth animations.
"""

import sys
import time
from pathlib import Path
from typing import Optional, Dict, Any, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QGraphicsDropShadowEffect, QFrame, QSizePolicy, QApplication, QMenu
)
from PySide6.QtGui import (
    QPainter, QColor, QPixmap, QFont, QPen, QBrush, QLinearGradient,
    QKeyEvent, QAction, QIcon, QPainterPath, QCursor
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, QPoint, QRectF, QPropertyAnimation,
    QEasingCurve, Signal
)

from .services.auth_service import auth_service
from .services.session import session_service
from .services.wallpaper_service import wallpaper_service
from .services.battery import battery_service
from .services.network import network_service


class UserAvatar(QWidget):
    """Circular avatar displaying user photo or modern gradient initial badge."""

    def __init__(self, size: int = 80, parent=None):
        super().__init__(parent)
        self.avatar_size = size
        self.setFixedSize(size, size)
        self.avatar_path: Optional[str] = None
        self.initial: str = "L"
        self._pixmap: Optional[QPixmap] = None

    def set_user(self, display_name: str, avatar_path: Optional[str] = None):
        self.avatar_path = avatar_path
        self.initial = (display_name[0] if display_name else "L").upper()
        if self.avatar_path and Path(self.avatar_path).exists():
            pm = QPixmap(self.avatar_path)
            if not pm.isNull():
                self._pixmap = pm.scaled(
                    self.avatar_size * 2, self.avatar_size * 2,
                    Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
                )
            else:
                self._pixmap = None
        else:
            self._pixmap = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        rect = QRectF(2, 2, self.avatar_size - 4, self.avatar_size - 4)
        path = QPainterPath()
        path.addEllipse(rect)

        # Outer Gradient Glow Ring
        grad = QLinearGradient(0, 0, self.avatar_size, self.avatar_size)
        grad.setColorAt(0.0, QColor("#3b82f6"))
        grad.setColorAt(1.0, QColor("#8b5cf6"))
        painter.setPen(QPen(QBrush(grad), 2.5))
        painter.setBrush(QColor(15, 23, 42, 180))
        painter.drawEllipse(rect)

        painter.save()
        painter.setClipPath(path)

        if self._pixmap and not self._pixmap.isNull():
            # Draw cropped circular image
            x = (self.avatar_size - self._pixmap.width() // 2) // 2
            y = (self.avatar_size - self._pixmap.height() // 2) // 2
            painter.drawPixmap(x, y, self._pixmap.width() // 2, self._pixmap.height() // 2, self._pixmap)
        else:
            # Draw gradient initial badge
            painter.setPen(Qt.NoPen)
            bg_grad = QLinearGradient(0, 0, self.avatar_size, self.avatar_size)
            bg_grad.setColorAt(0.0, QColor(59, 130, 246, 200))
            bg_grad.setColorAt(1.0, QColor(139, 92, 246, 200))
            painter.setBrush(bg_grad)
            painter.drawRect(0, 0, self.avatar_size, self.avatar_size)

            painter.setPen(QColor("#ffffff"))
            font = QFont("Inter", int(self.avatar_size * 0.42), QFont.Bold)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter, self.initial)

        painter.restore()


class LoginCard(QFrame):
    """Frosted glass center card for user authentication and user selection."""
    authenticated = Signal(str)  # Emits username on successful unlock

    def __init__(self, parent=None):
        super().__init__(parent)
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

        # 1. Avatar
        self.avatar = UserAvatar(size=84, parent=self)
        layout.addWidget(self.avatar, alignment=Qt.AlignCenter)

        # 2. Display Name
        self.lbl_name = QLabel("Artan Linux User", self)
        self.lbl_name.setStyleSheet("color: #ffffff; font-size: 19px; font-weight: 700; background: transparent;")
        self.lbl_name.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_name)

        # 3. Username / Role pill
        self.lbl_user = QLabel("@linos", self)
        self.lbl_user.setStyleSheet("color: #94a3b8; font-size: 13px; font-weight: 500; background: transparent;")
        self.lbl_user.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_user)

        # 4. User Switcher Bar (Hidden if only 1 user)
        self.user_switcher_box = QWidget(self)
        self.user_switcher_box.setStyleSheet("background: transparent;")
        sw_layout = QHBoxLayout(self.user_switcher_box)
        sw_layout.setContentsMargins(0, 4, 0, 4)
        sw_layout.setSpacing(8)
        sw_layout.setAlignment(Qt.AlignCenter)

        self.btn_prev_user = QPushButton("‹", self.user_switcher_box)
        self.btn_prev_user.setFixedSize(24, 24)
        self.btn_prev_user.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.1);
                color: #ffffff;
                border-radius: 12px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.25); }
        """)
        self.btn_prev_user.clicked.connect(self._prev_user)
        sw_layout.addWidget(self.btn_prev_user)

        self.lbl_switch_hint = QLabel("Kullanıcı Değiştir", self.user_switcher_box)
        self.lbl_switch_hint.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 600;")
        sw_layout.addWidget(self.lbl_switch_hint)

        self.btn_next_user = QPushButton("›", self.user_switcher_box)
        self.btn_next_user.setFixedSize(24, 24)
        self.btn_next_user.setStyleSheet(self.btn_prev_user.styleSheet())
        self.btn_next_user.clicked.connect(self._next_user)
        sw_layout.addWidget(self.btn_next_user)

        layout.addWidget(self.user_switcher_box)

        # 5. Password Input Container
        self.pw_container = QFrame(self)
        self.pw_container.setStyleSheet("""
            QFrame {
                background: rgba(0, 0, 0, 0.45);
                border: 1.2px solid rgba(255, 255, 255, 0.18);
                border-radius: 12px;
            }
            QFrame:focus-within {
                border: 1.5px solid #3b82f6;
                background: rgba(0, 0, 0, 0.6);
            }
        """)
        pw_layout = QHBoxLayout(self.pw_container)
        pw_layout.setContentsMargins(12, 4, 6, 4)
        pw_layout.setSpacing(6)

        # Lock icon indicator
        lbl_lock = QLabel("🔒", self.pw_container)
        lbl_lock.setStyleSheet("color: #94a3b8; font-size: 14px; border: none; background: transparent;")
        pw_layout.addWidget(lbl_lock)

        # Password LineEdit
        self.txt_password = QLineEdit(self.pw_container)
        self.txt_password.setEchoMode(QLineEdit.Password)
        self.txt_password.setPlaceholderText("Şifre / Parola girin...")
        self.txt_password.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                color: #ffffff;
                font-size: 14px;
                padding: 6px 0px;
            }
        """)
        self.txt_password.returnPressed.connect(self.attempt_login)
        pw_layout.addWidget(self.txt_password)

        # Eye visibility toggle button
        self.btn_eye = QPushButton("👁", self.pw_container)
        self.btn_eye.setFixedSize(28, 28)
        self.btn_eye.setCursor(Qt.PointingHandCursor)
        self.btn_eye.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #94a3b8;
                font-size: 14px;
            }
            QPushButton:hover { color: #ffffff; }
        """)
        self.btn_eye.clicked.connect(self._toggle_password_visibility)
        pw_layout.addWidget(self.btn_eye)

        # Submit arrow button
        self.btn_submit = QPushButton("➔", self.pw_container)
        self.btn_submit.setFixedSize(32, 32)
        self.btn_submit.setCursor(Qt.PointingHandCursor)
        self.btn_submit.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3b82f6, stop:1 #2563eb);
                border: none;
                border-radius: 8px;
                color: #ffffff;
                font-size: 15px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #60a5fa, stop:1 #3b82f6);
            }
            QPushButton:pressed { background: #1d4ed8; }
        """)
        self.btn_submit.clicked.connect(self.attempt_login)
        pw_layout.addWidget(self.btn_submit)

        layout.addWidget(self.pw_container)

        # 6. Error & Status Badge
        self.lbl_error = QLabel("", self)
        self.lbl_error.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600; background: transparent;")
        self.lbl_error.setAlignment(Qt.AlignCenter)
        self.lbl_error.hide()
        layout.addWidget(self.lbl_error)

        # 7. CapsLock Warning
        self.lbl_caps = QLabel("⇪ Caps Lock Açık", self)
        self.lbl_caps.setStyleSheet("color: #fbbf24; font-size: 11px; font-weight: bold; background: transparent;")
        self.lbl_caps.setAlignment(Qt.AlignCenter)
        self.lbl_caps.hide()
        layout.addWidget(self.lbl_caps)

    def load_users(self):
        """Loads system users into card."""
        self.users = auth_service.get_system_users()
        if not self.users:
            self.users = [{"username": "linos", "display_name": "Artan Linux User", "avatar": None}]
        self.current_user_idx = 0
        self.user_switcher_box.setVisible(len(self.users) > 1)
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

    def _prev_user(self):
        if len(self.users) > 1:
            self.current_user_idx = (self.current_user_idx - 1) % len(self.users)
            self._update_user_view()

    def _next_user(self):
        if len(self.users) > 1:
            self.current_user_idx = (self.current_user_idx + 1) % len(self.users)
            self._update_user_view()

    def _toggle_password_visibility(self):
        if self.txt_password.echoMode() == QLineEdit.Password:
            self.txt_password.setEchoMode(QLineEdit.Normal)
            self.btn_eye.setText("🙈")
        else:
            self.txt_password.setEchoMode(QLineEdit.Password)
            self.btn_eye.setText("👁")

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

        # Check credentials via PAM
        ok = auth_service.authenticate(username, password)
        self._is_authenticating = False
        self.btn_submit.setEnabled(True)

        if ok:
            self.lbl_error.setStyleSheet("color: #4ade80; font-size: 12px; font-weight: 600;")
            self.lbl_error.setText("✓ Giriş başarılı...")
            self.lbl_error.show()
            QTimer.singleShot(150, lambda: self.authenticated.emit(username))
        else:
            self.lbl_error.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600;")
            self.lbl_error.setText("Hatalı şifre. Lütfen tekrar deneyin.")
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


class LockScreenOverlay(QWidget):
    """
    Fullscreen Frosted Acrylic Lock Screen widget.
    Integrates directly with Desktop Shell or runs standalone in Greeter.
    """
    unlocked = Signal(str)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

        # Ticking timer for Clock & Date
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start(1000)

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(40, 30, 40, 30)
        main_layout.setSpacing(0)

        # -------------------------------------------------------------------
        # 1. Top Status Bar (Logo, Network, Battery, Keyboard Layout, Power)
        # -------------------------------------------------------------------
        top_bar = QWidget(self)
        top_bar.setStyleSheet("background: transparent;")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(12)

        # Logo & System Title
        lbl_logo = QLabel("✦ Artan Linux", top_bar)
        lbl_logo.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 800;")
        top_layout.addWidget(lbl_logo)

        top_layout.addStretch()

        # Keyboard layout pill (TR / EN toggle)
        self.btn_layout = QPushButton("TR", top_bar)
        self.btn_layout.setFixedSize(36, 28)
        self.btn_layout.setCursor(Qt.PointingHandCursor)
        self.btn_layout.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.12);
                border: 1px solid rgba(255, 255, 255, 0.18);
                border-radius: 6px;
                color: #ffffff;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.25); }
        """)
        self.btn_layout.clicked.connect(self._toggle_kb_layout)
        top_layout.addWidget(self.btn_layout)

        # Network Indicator Pill
        self.lbl_net = QLabel("🌐 Bağlı", top_bar)
        self.lbl_net.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 600; padding: 4px 8px;")
        top_layout.addWidget(self.lbl_net)

        # Battery Indicator Pill
        self.lbl_bat = QLabel("⚡ %100", top_bar)
        self.lbl_bat.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 600; padding: 4px 8px;")
        top_layout.addWidget(self.lbl_bat)

        # Power Menu Action Button
        self.btn_power = QPushButton("⏻", top_bar)
        self.btn_power.setFixedSize(32, 28)
        self.btn_power.setCursor(Qt.PointingHandCursor)
        self.btn_power.setStyleSheet("""
            QPushButton {
                background: rgba(239, 68, 68, 0.25);
                border: 1px solid rgba(239, 68, 68, 0.4);
                border-radius: 6px;
                color: #f87171;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover { background: rgba(239, 68, 68, 0.5); color: #ffffff; }
        """)
        self.btn_power.clicked.connect(self._show_power_menu)
        top_layout.addWidget(self.btn_power)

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
        main_layout.addSpacing(24)

        # -------------------------------------------------------------------
        # 3. Center Login Card
        # -------------------------------------------------------------------
        self.login_card = LoginCard(self)
        self.login_card.authenticated.connect(self._on_authenticated)
        main_layout.addWidget(self.login_card, alignment=Qt.AlignCenter)

        main_layout.addStretch(2)

        # -------------------------------------------------------------------
        # 4. Bottom Action Footer
        # -------------------------------------------------------------------
        footer = QWidget(self)
        footer.setStyleSheet("background: transparent;")
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(0, 0, 0, 0)
        f_layout.setSpacing(16)
        f_layout.setAlignment(Qt.AlignCenter)

        btn_logout = QPushButton("🚪 Oturumu Kapat", footer)
        btn_logout.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                color: #cbd5e1;
                font-size: 13px;
                font-weight: 600;
                padding: 6px 14px;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.18); color: #ffffff; }
        """)
        btn_logout.clicked.connect(session_service.logout)
        f_layout.addWidget(btn_logout)

        btn_reboot = QPushButton("🔄 Yeniden Başlat", footer)
        btn_reboot.setStyleSheet(btn_logout.styleSheet())
        btn_reboot.clicked.connect(session_service.reboot)
        f_layout.addWidget(btn_reboot)

        btn_shutdown = QPushButton("⏻ Bilgisayarı Kapat", footer)
        btn_shutdown.setStyleSheet(btn_logout.styleSheet())
        btn_shutdown.clicked.connect(session_service.power_off)
        f_layout.addWidget(btn_shutdown)

        main_layout.addWidget(footer)

        self._on_tick()

    def _on_tick(self):
        """Updates clock, date, network, and battery status."""
        now = time.localtime()
        self.lbl_clock.setText(time.strftime("%H:%M", now))

        # Localized Turkish date format
        days = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
        months = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        d_str = f"{days[now.tm_wday]}, {now.tm_mday} {months[now.tm_mon - 1]} {now.tm_year}"
        self.lbl_date.setText(d_str)

        # Battery update
        if hasattr(battery_service, "percent"):
            pct = battery_service.percent
            charging = getattr(battery_service, "is_charging", False)
            icon = "⚡" if charging else "🔋"
            self.lbl_bat.setText(f"{icon} %{pct}")

    def _toggle_kb_layout(self):
        cur = self.btn_layout.text()
        self.btn_layout.setText("EN" if cur == "TR" else "TR")

    def _show_power_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #0f172a;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 4px;
                color: #ffffff;
                font-size: 13px;
            }
            QMenu::item {
                padding: 6px 18px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background: #2563eb;
            }
        """)
        a_suspend = menu.addAction("💤 Uyku Modu (Suspend)")
        a_reboot = menu.addAction("🔄 Yeniden Başlat")
        a_poweroff = menu.addAction("⏻ Bilgisayarı Kapat")

        action = menu.exec(QCursor.pos())
        if action == a_suspend:
            session_service.suspend()
        elif action == a_reboot:
            session_service.reboot()
        elif action == a_poweroff:
            session_service.power_off()

    def show_lock(self):
        """Displays lock screen overlay, reloads users, and focuses input."""
        self.login_card.load_users()
        self.resize(self.parent().size() if self.parent() else QSize(1280, 800))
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
        # Detect CapsLock
        if event.key() == Qt.Key_CapsLock:
            self.login_card.lbl_caps.setVisible(not self.login_card.lbl_caps.isVisible())
        elif event.key() == Qt.Key_Escape:
            self.login_card.txt_password.clear()
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        w, h = self.width(), self.height()

        # 1. Background Wallpaper with Gaussian Blur
        wp_path = getattr(wallpaper_service, "current_wallpaper", "")
        if wp_path and Path(wp_path).exists():
            pm = QPixmap(wp_path)
            if not pm.isNull():
                scaled = pm.scaled(QSize(w, h), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                cx = max(0, (scaled.width() - w) // 2)
                cy = max(0, (scaled.height() - h) // 2)
                painter.drawPixmap(0, 0, scaled.copy(cx, cy, w, h))
        else:
            painter.fillRect(0, 0, w, h, QColor("#0f172a"))

        # 2. Dark Acrylic Glass Vignette Overlay
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(10, 15, 30, 160))
        grad.setColorAt(0.5, QColor(15, 23, 42, 210))
        grad.setColorAt(1.0, QColor(5, 10, 20, 240))
        painter.fillRect(0, 0, w, h, grad)
