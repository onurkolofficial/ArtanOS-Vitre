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
from src.vitre_shell.views.lock_screen import UserAvatar
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import VitreMessageBox
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_shell.core.config import config
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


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
        btn_eye.setIcon(SvgIconHelper.fixed_icon("eye", text_muted, 15))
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
                btn_eye.setIcon(SvgIconHelper.fixed_icon("eye_off", focus_border, 15))
            else:
                txt.setEchoMode(QLineEdit.Password)
                btn_eye.setIcon(SvgIconHelper.fixed_icon("eye", text_muted, 15))

        btn_eye.clicked.connect(_toggle_pw)
        lay.addWidget(btn_eye)

    def _on_press(ev):
        txt.setFocus()
        QFrame.mousePressEvent(container, ev)

    container.mousePressEvent = _on_press
    return container, txt, btn_eye


class ChangePasswordDialog(QDialog):
    """Modal dialog for changing user password with Vitre frosted glass window styling."""

    def __init__(self, username: str, is_current_user: bool = True, parent=None, theme=None):
        # Resolve desktop and container
        desktop = None
        parent_container = None
        curr = parent
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    parent_container = curr
                    desktop = curr.parentWidget()
                    break
                if hasattr(curr, "window_manager") or hasattr(curr, "bridge"):
                    desktop = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        if not desktop and parent:
            desktop = parent.window()

        super().__init__(desktop or parent)
        self._parent_container = parent_container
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

        self.setWindowTitle(_("Change Password"))
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setModal(True)
        self.setFixedWidth(430)

        self._is_dragging = False
        self._drag_start_pos = None
        self._window_start_pos = None
        self._initial_positioned = False

        self._init_ui()
        self.adjustSize()

        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=True)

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

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.root = QWidget(self)
        self.root.setObjectName("dialogRoot")
        self.root.setStyleSheet("QWidget#dialogRoot { background: transparent; }")
        outer.addWidget(self.root, 1)

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Titlebar
        titlebar = QFrame(self.root)
        titlebar.setObjectName("dialogTitleBar")
        titlebar.setFixedHeight(40)
        titlebar.setStyleSheet("QFrame#dialogTitleBar { background: transparent; border: none; }")
        tb_layout = QHBoxLayout(titlebar)
        tb_layout.setContentsMargins(14, 0, 10, 0)
        tb_layout.setSpacing(8)

        icon_lbl = QLabel(titlebar)
        icon_lbl.setFixedSize(18, 18)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("lock", accent_blue, 16))
        tb_layout.addWidget(icon_lbl)

        title_lbl = QLabel(_("Change Password"), titlebar)
        title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {text_col}; background: transparent; border: none;")
        tb_layout.addWidget(title_lbl)

        tb_layout.addStretch(1)

        btn_close_tb = QPushButton(titlebar)
        btn_close_tb.setFixedSize(28, 28)
        btn_close_tb.setIcon(SvgIconHelper.fixed_icon("window_close", text_muted, 12))
        btn_close_tb.setIconSize(QSize(12, 12))
        btn_close_tb.setCursor(QCursor(Qt.PointingHandCursor))
        btn_close_tb.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.06)'};
                border: 1px solid {'rgba(0, 0, 0, 0.08)' if is_light else 'rgba(255, 255, 255, 0.10)'};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.88);
                border-color: #ef4444;
            }}
            QPushButton:pressed {{
                background: #dc2626;
                border-color: #b91c1c;
            }}
        """)
        btn_close_tb.clicked.connect(self.reject)
        tb_layout.addWidget(btn_close_tb, 0, Qt.AlignVCenter)
        layout.addWidget(titlebar)

        # Titlebar dragging
        titlebar.mousePressEvent = self._titlebar_mouse_press
        titlebar.mouseMoveEvent = self._titlebar_mouse_move
        titlebar.mouseReleaseEvent = self._titlebar_mouse_release

        # Content area
        content = QWidget(self.root)
        content.setObjectName("dialogContent")
        content.setStyleSheet("QWidget#dialogContent { background: transparent; }")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(20, 10, 20, 18)
        content_layout.setSpacing(10)

        # Subtitle
        sub_text = f"@{self.username} • {_('Update your password')}" if self.is_current_user else f"@{self.username} • {_('Update user password')}"
        lbl_sub = QLabel(sub_text)
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {text_muted}; background: transparent; border: none;")
        lbl_sub.setWordWrap(True)
        content_layout.addWidget(lbl_sub)
        content_layout.addSpacing(2)

        # 2. Password inputs
        if self.is_current_user:
            lbl_cur = QLabel(_("Current Password"))
            lbl_cur.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
            content_layout.addWidget(lbl_cur)
            self.cnt_current, self.txt_current, self.btn_eye_current = _create_modern_input_field(
                tokens, "lock", _("Enter current password..."), is_password=True
            )
            self.txt_current.returnPressed.connect(self._save_password)
            content_layout.addWidget(self.cnt_current)
        else:
            self.txt_current = None
            self.cnt_current = None
            self.btn_eye_current = None

        lbl_new = QLabel(_("New Password"))
        lbl_new.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        content_layout.addWidget(lbl_new)
        self.cnt_new, self.txt_new, self.btn_eye_new = _create_modern_input_field(
            tokens, "lock", _("New password..."), is_password=True
        )
        self.txt_new.returnPressed.connect(self._save_password)
        content_layout.addWidget(self.cnt_new)

        lbl_confirm = QLabel(_("Confirm New Password"))
        lbl_confirm.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        content_layout.addWidget(lbl_confirm)
        self.cnt_confirm, self.txt_confirm, self.btn_eye_confirm = _create_modern_input_field(
            tokens, "lock", _("Re-enter new password..."), is_password=True
        )
        self.txt_confirm.returnPressed.connect(self._save_password)
        content_layout.addWidget(self.cnt_confirm)

        # 3. Message / Error display
        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet(f"color: {'#dc2626' if is_light else '#f87171'}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.hide()
        content_layout.addWidget(self.lbl_msg)

        # 4. Action buttons
        content_layout.addSpacing(4)
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"))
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

        self.btn_save = QPushButton(_("Update Password"))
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

        content_layout.addLayout(btn_box)
        layout.addWidget(content, 1)

    def _titlebar_mouse_press(self, event):
        if event.button() == Qt.LeftButton:
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.pos()
            self.raise_()
            self.activateWindow()
            event.accept()

    def _titlebar_mouse_move(self, event):
        if self._is_dragging and (event.buttons() & Qt.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            p = self.parentWidget()
            if p:
                new_x = max(0, min(new_pos.x(), p.width() - self.width()))
                new_y = max(32, min(new_pos.y(), p.height() - self.height()))
                self.move(new_x, new_y)
            else:
                self.move(new_pos)
            self.update()
            event.accept()

    def _titlebar_mouse_release(self, event):
        self._is_dragging = False
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        is_light = self.tokens.get("is_light", False)
        tint = QColor(248, 250, 252, 170) if is_light else QColor(15, 20, 30, 160)
        is_active = self.isActiveWindow()
        border_w = 2.0 if is_active else 1.0
        if is_light:
            border = QColor(2, 132, 199, 220) if is_active else QColor(0, 0, 0, 25)
        else:
            border = QColor(56, 189, 248, 210) if is_active else QColor(255, 255, 255, 30)
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border,
            corner_radius=14,
            blur_enabled=self._blur_enabled,
            border_width=border_w
        )

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_initial_positioned", False):
            self._initial_positioned = True
            p = self.parentWidget()
            if self._parent_container:
                cg = self._parent_container.geometry()
                cx = cg.x() + (cg.width() - self.width()) // 2
                cy = cg.y() + (cg.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
            elif p:
                cx = (p.width() - self.width()) // 2
                cy = (p.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
        self.raise_()
        self.activateWindow()
        self.update()
        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=True)
        if hasattr(self, "txt_current") and self.txt_current:
            self.txt_current.setFocus()
        elif hasattr(self, "txt_new") and self.txt_new:
            self.txt_new.setFocus()

    def _unregister_from_container(self):
        try:
            if self._parent_container and hasattr(self._parent_container, "unregister_child_dialog"):
                self._parent_container.unregister_child_dialog(self)
        except Exception:
            pass

    def done(self, r):
        self._unregister_from_container()
        super().done(r)

    def hideEvent(self, event):
        self._unregister_from_container()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._unregister_from_container()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _shake(self):
        orig = self.pos()
        anim = QPropertyAnimation(self, b"pos", self)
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
            self.lbl_msg.setText(_("New password cannot be empty."))
            self.lbl_msg.show()
            self._shake()
            return

        if new_pw != conf_pw:
            self.lbl_msg.setText(_("New passwords do not match."))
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
    """Dialog for creating a new Linux user account with Vitre frosted glass window styling."""

    def __init__(self, parent=None, theme=None):
        # Resolve desktop and container
        desktop = None
        parent_container = None
        curr = parent
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    parent_container = curr
                    desktop = curr.parentWidget()
                    break
                if hasattr(curr, "window_manager") or hasattr(curr, "bridge"):
                    desktop = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        if not desktop and parent:
            desktop = parent.window()

        super().__init__(desktop or parent)
        self._parent_container = parent_container
        self.theme = theme
        self.tokens = get_theme_tokens(self.theme)
        is_light = self.tokens["is_light"]

        try:
            from src.vitre_shell.core.config import config as shell_cfg
            self._blur_enabled = bool(shell_cfg.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True

        self.setWindowTitle(_("Add New User"))
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setModal(True)
        self.setFixedWidth(460)

        self._is_dragging = False
        self._drag_start_pos = None
        self._window_start_pos = None
        self._initial_positioned = False

        self._init_ui()
        self.adjustSize()

        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=True)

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

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.root = QWidget(self)
        self.root.setObjectName("dialogRoot")
        self.root.setStyleSheet("QWidget#dialogRoot { background: transparent; }")
        outer.addWidget(self.root, 1)

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Titlebar
        titlebar = QFrame(self.root)
        titlebar.setObjectName("dialogTitleBar")
        titlebar.setFixedHeight(40)
        titlebar.setStyleSheet("QFrame#dialogTitleBar { background: transparent; border: none; }")
        tb_layout = QHBoxLayout(titlebar)
        tb_layout.setContentsMargins(14, 0, 10, 0)
        tb_layout.setSpacing(8)

        icon_lbl = QLabel(titlebar)
        icon_lbl.setFixedSize(18, 18)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("user_plus", accent_blue, 16))
        tb_layout.addWidget(icon_lbl)

        title_lbl = QLabel(_("Add New User"), titlebar)
        title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {text_col}; background: transparent; border: none;")
        tb_layout.addWidget(title_lbl)

        tb_layout.addStretch(1)

        btn_close_tb = QPushButton(titlebar)
        btn_close_tb.setFixedSize(28, 28)
        btn_close_tb.setIcon(SvgIconHelper.fixed_icon("window_close", text_muted, 12))
        btn_close_tb.setIconSize(QSize(12, 12))
        btn_close_tb.setCursor(QCursor(Qt.PointingHandCursor))
        btn_close_tb.setStyleSheet(f"""
            QPushButton {{
                background: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.06)'};
                border: 1px solid {'rgba(0, 0, 0, 0.08)' if is_light else 'rgba(255, 255, 255, 0.10)'};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.88);
                border-color: #ef4444;
            }}
            QPushButton:pressed {{
                background: #dc2626;
                border-color: #b91c1c;
            }}
        """)
        btn_close_tb.clicked.connect(self.reject)
        tb_layout.addWidget(btn_close_tb, 0, Qt.AlignVCenter)
        layout.addWidget(titlebar)

        # Titlebar dragging
        titlebar.mousePressEvent = self._titlebar_mouse_press
        titlebar.mouseMoveEvent = self._titlebar_mouse_move
        titlebar.mouseReleaseEvent = self._titlebar_mouse_release

        # Content area
        content = QWidget(self.root)
        content.setObjectName("dialogContent")
        content.setStyleSheet("QWidget#dialogContent { background: transparent; }")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(20, 10, 20, 18)
        content_layout.setSpacing(10)

        # Subtitle
        lbl_sub = QLabel(_("Define a new user account that can log into the system."))
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {text_muted}; background: transparent; border: none;")
        lbl_sub.setWordWrap(True)
        content_layout.addWidget(lbl_sub)
        content_layout.addSpacing(2)

        # 2. Username
        lbl_u = QLabel(_("Username (for login, lowercase)"))
        lbl_u.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        content_layout.addWidget(lbl_u)
        self.cnt_username, self.txt_username, _btn = _create_modern_input_field(
            tokens, "user", _("e.g. alex")
        )
        self.txt_username.returnPressed.connect(self._create_user)
        content_layout.addWidget(self.cnt_username)

        # 3. Display Name
        lbl_n = QLabel(_("Display Name (Full Name)"))
        lbl_n.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        content_layout.addWidget(lbl_n)
        self.cnt_name, self.txt_name, _btn = _create_modern_input_field(
            tokens, "user_check", _("e.g. Alex Morgan")
        )
        self.txt_name.returnPressed.connect(self._create_user)
        content_layout.addWidget(self.cnt_name)

        # 4. Passwords
        lbl_p = QLabel(_("Password"))
        lbl_p.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        content_layout.addWidget(lbl_p)
        self.cnt_password, self.txt_password, self.btn_eye_password = _create_modern_input_field(
            tokens, "lock", _("Account password..."), is_password=True
        )
        self.txt_password.returnPressed.connect(self._create_user)
        content_layout.addWidget(self.cnt_password)

        lbl_c = QLabel(_("Confirm Password"))
        lbl_c.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_muted}; background: transparent; border: none;")
        content_layout.addWidget(lbl_c)
        self.cnt_confirm, self.txt_confirm, self.btn_eye_confirm = _create_modern_input_field(
            tokens, "lock", _("Re-enter password..."), is_password=True
        )
        self.txt_confirm.returnPressed.connect(self._create_user)
        content_layout.addWidget(self.cnt_confirm)

        # 5. Sudo Permission Card Row
        content_layout.addSpacing(2)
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
        s_t1 = QLabel(_("Administrator (Sudo) Permission"))
        s_t1.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {text_col}; background: transparent; border: none;")
        s_t2 = QLabel(_("This user can manage system configurations."))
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
        content_layout.addWidget(self.sudo_frame)

        def _toggle_sudo_click(ev):
            self.chk_admin.setChecked(not self.chk_admin.isChecked())
            QFrame.mousePressEvent(self.sudo_frame, ev)

        self.sudo_frame.mousePressEvent = _toggle_sudo_click

        # 6. Message / Error display
        self.lbl_msg = QLabel("")
        self.lbl_msg.setStyleSheet(f"color: {'#dc2626' if is_light else '#f87171'}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.hide()
        content_layout.addWidget(self.lbl_msg)

        # 7. Action buttons
        content_layout.addSpacing(4)
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"))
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

        self.btn_save = QPushButton(_("Create User"))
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

        content_layout.addLayout(btn_box)
        layout.addWidget(content, 1)

    def _titlebar_mouse_press(self, event):
        if event.button() == Qt.LeftButton:
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.pos()
            self.raise_()
            self.activateWindow()
            event.accept()

    def _titlebar_mouse_move(self, event):
        if self._is_dragging and (event.buttons() & Qt.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            p = self.parentWidget()
            if p:
                new_x = max(0, min(new_pos.x(), p.width() - self.width()))
                new_y = max(32, min(new_pos.y(), p.height() - self.height()))
                self.move(new_x, new_y)
            else:
                self.move(new_pos)
            self.update()
            event.accept()

    def _titlebar_mouse_release(self, event):
        self._is_dragging = False
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        is_light = self.tokens.get("is_light", False)
        tint = QColor(248, 250, 252, 170) if is_light else QColor(15, 20, 30, 160)
        is_active = self.isActiveWindow()
        border_w = 2.0 if is_active else 1.0
        if is_light:
            border = QColor(2, 132, 199, 220) if is_active else QColor(0, 0, 0, 25)
        else:
            border = QColor(56, 189, 248, 210) if is_active else QColor(255, 255, 255, 30)
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border,
            corner_radius=14,
            blur_enabled=self._blur_enabled,
            border_width=border_w
        )

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_initial_positioned", False):
            self._initial_positioned = True
            p = self.parentWidget()
            if self._parent_container:
                cg = self._parent_container.geometry()
                cx = cg.x() + (cg.width() - self.width()) // 2
                cy = cg.y() + (cg.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
            elif p:
                cx = (p.width() - self.width()) // 2
                cy = (p.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
        self.raise_()
        self.activateWindow()
        self.update()
        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=True)
        if hasattr(self, "txt_username") and self.txt_username:
            self.txt_username.setFocus()

    def _unregister_from_container(self):
        try:
            if self._parent_container and hasattr(self._parent_container, "unregister_child_dialog"):
                self._parent_container.unregister_child_dialog(self)
        except Exception:
            pass

    def done(self, r):
        self._unregister_from_container()
        super().done(r)

    def hideEvent(self, event):
        self._unregister_from_container()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._unregister_from_container()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _shake(self):
        orig = self.pos()
        anim = QPropertyAnimation(self, b"pos", self)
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
            self.lbl_msg.setText(_("Username cannot be empty."))
            self.lbl_msg.show()
            self._shake()
            return

        if pw != conf:
            self.lbl_msg.setText(_("Passwords do not match."))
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
        vl_subscribe(self.retranslate_ui)
        try:
            self.destroyed.connect(lambda: vl_unsubscribe(self.retranslate_ui))
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        super().closeEvent(event)

    def _init_ui(self):
        if self.layout() is not None:
            self.retranslate_ui()
            return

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
        self.title_lbl = QLabel(_("User Accounts & Security"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Manage system users, change passwords, and configure administrator permissions."))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)

        self.main_layout.addWidget(self.banner)

        # 2. Current User Profile Card Container
        self.sec_cur_user = QLabel(_("Active User Profile"))
        self.sec_cur_user.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        self.main_layout.addWidget(self.sec_cur_user)

        self.card_profile = SettingCard(theme=self.theme)
        self.main_layout.addWidget(self.card_profile)

        # 3. System Accounts List Card Container
        sec_all = QHBoxLayout()
        self.lbl_all = QLabel(_("All System Accounts"))
        self.lbl_all.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        sec_all.addWidget(self.lbl_all)
        sec_all.addStretch(1)

        self.btn_add_user = QPushButton(f"+ {_('Add New User')}")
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

    def retranslate_ui(self, lang_code=None):
        """Updates all UI text elements dynamically on language change without recreating layout."""
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("User Accounts & Security"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Manage system users, change passwords, and configure administrator permissions."))
        if hasattr(self, "sec_cur_user"):
            self.sec_cur_user.setText(_("Active User Profile"))
        if hasattr(self, "lbl_all"):
            self.lbl_all.setText(_("All System Accounts"))
        if hasattr(self, "btn_add_user"):
            self.btn_add_user.setText(f"+ {_('Add New User')}")
        self.reload_users()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#usersBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
        if hasattr(self, "icon_lbl"):
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("user", tokens['banner_icon_fg'], 26))
        if hasattr(self, "title_lbl"):
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        if hasattr(self, "sec_cur_user"):
            self.sec_cur_user.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "lbl_all"):
            self.lbl_all.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        if hasattr(self, "btn_add_user"):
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
        if hasattr(self, "card_profile"):
            self.card_profile.update_theme(self.theme)
        if hasattr(self, "card_all_users"):
            self.card_all_users.update_theme(self.theme)
        self.reload_users()

    def reload_users(self):
        """Refreshes active user profile and system accounts list."""
        tokens = get_theme_tokens(self.theme)
        users = auth_service.get_system_users()
        curr_username = auth_service.get_current_username()

        # Find current user data
        curr_user = next((u for u in users if u["username"] == curr_username), users[0] if users else None)

        # 1. Populate Profile Card
        while self.card_profile._layout.count():
            item = self.card_profile._layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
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
            badge_role = QLabel(_("Administrator") if is_admin else _("Standard User"))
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

            home_path = curr_user.get('home', '~')
            lbl_uname = QLabel(_("Username: @{username} | Home: {home}", username=curr_user['username'], home=home_path))
            lbl_uname.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            det_col.addWidget(lbl_uname)

            p_lay.addLayout(det_col, 1)

            # Actions Box
            act_box = QVBoxLayout()
            act_box.setSpacing(6)

            btn_change_pw = QPushButton(f"  {_('Change Password')}")
            btn_change_pw.setCursor(Qt.PointingHandCursor)
            btn_change_pw.setIcon(SvgIconHelper.fixed_icon("lock", tokens['btn_text'], 13))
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

            btn_change_avatar = QPushButton(f"  {_('Change Avatar')}")
            btn_change_avatar.setCursor(Qt.PointingHandCursor)
            btn_change_avatar.setIcon(SvgIconHelper.fixed_icon("image", tokens['btn_text'], 13))
            btn_change_avatar.setIconSize(QSize(13, 13))
            btn_change_avatar.setStyleSheet(btn_change_pw.styleSheet())
            btn_change_avatar.clicked.connect(lambda: self._change_avatar(curr_user["username"]))
            act_box.addWidget(btn_change_avatar)

            p_lay.addLayout(act_box)
            self.card_profile.add_widget(prof_widget)

        # 2. Populate All Users Card
        if hasattr(self.card_all_users, "_separators"):
            self.card_all_users._separators.clear()
        while self.card_all_users._layout.count():
            item = self.card_all_users._layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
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
            btn_pw = QPushButton(_("Password"))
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

            if u["username"] not in ("root", "artan", curr_username):
                btn_del = QPushButton(_("Delete"))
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
            VitreMessageBox.information(self, _("Success"), _("Password successfully updated for '{username}'.", username=username))
            self.reload_users()

    def _open_add_user(self):
        dlg = AddUserDialog(parent=self.window() or self, theme=self.theme)
        if dlg.exec():
            VitreMessageBox.information(self, _("Success"), _("New user created successfully."))
            self.reload_users()

    def _change_avatar(self, username: str):
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        file_path, selected_filter = VitreFileDialog.getOpenFileName(
            self, _("Select Avatar Image"), str(Path.home()), f"{_('Image Files')} (*.png *.jpg *.jpeg *.webp)"
        )
        if file_path:
            ok, msg = auth_service.set_user_avatar(username, file_path)
            if ok:
                self.reload_users()
            else:
                VitreMessageBox.warning(self, _("Warning"), msg)

    def _delete_user(self, username: str):
        try:
            from src.vitre_files.dialogs import DeleteConfirmDialog
            dlg = DeleteConfirmDialog([f"@{username}"], theme=getattr(self, "theme", None), parent=self.window() or self)
            dlg.lbl_title.setText(_("Delete User '{username}'", username=username))
            dlg.lbl_desc.setText(_("Are you sure you want to delete user '{username}' and their home directory? This action cannot be undone.", username=username))
            dlg.btn_delete.setText(_("Delete User"))
            from PySide6.QtWidgets import QDialog
            if dlg.exec() != QDialog.Accepted:
                return
        except Exception:
            reply = VitreMessageBox.question(
                self, _("Delete User"),
                _("Are you sure you want to delete user '{username}' and their home directory?", username=username),
                VitreMessageBox.Yes | VitreMessageBox.No
            )
            if reply != VitreMessageBox.Yes:
                return

        ok, msg = auth_service.delete_user(username, remove_home=True)
        if ok:
            self.reload_users()
        else:
            VitreMessageBox.warning(self, _("Error"), msg)

