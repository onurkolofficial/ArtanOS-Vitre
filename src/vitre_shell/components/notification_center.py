"""
Notification Center Flyout for Vitre Desktop Environment.
"""
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QScrollArea, QApplication, QSizePolicy
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QPoint, QEvent, Property, QEasingCurve, QPropertyAnimation
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush
)

from src.vitre_shell.i18n import _, get_language
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.animation import WidgetAnimator
from src.vitre_shell.qvitre.scroll import enable_drag_scroll
from src.vitre_shell.components.common import paint_frosted_glass, _rgba_to_qcolor

class NotifCardItem(QFrame):
    dismissed = Signal()

    def __init__(self, notif: dict, theme, parent=None):
        super().__init__(parent)
        self.notif = notif
        self.theme = theme
        self.setObjectName("notifCardItem")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # 36x36px Gradient Badge Icon
        icon_box = QLabel()
        icon_box.setFixedSize(36, 36)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(f"""
            background: {theme.accent_gradient if hasattr(theme, 'accent_gradient') else 'qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5)'};
            border-radius: 8px;
        """)

        # Resolve icon dynamically from notif icon or content keywords
        raw_icon = str(notif.get("icon", "")).strip()
        if not raw_icon or raw_icon == "preferences-system-notifications":
            summary_lower = str(notif.get("summary", "")).lower()
            app_lower = str(notif.get("app_name", "")).lower()
            if "artan" in app_lower or "artan" in summary_lower or "1.0" in summary_lower:
                raw_icon = "artan"
            elif "store" in app_lower or "mağaza" in summary_lower or "store" in summary_lower:
                raw_icon = "store"
            elif "panel" in summary_lower:
                raw_icon = "layout"
            elif "ayar" in summary_lower or "setting" in summary_lower:
                raw_icon = "settings"
            elif "wifi" in summary_lower or "ağ" in summary_lower or "network" in summary_lower:
                raw_icon = "wifi"
            elif "bluetooth" in summary_lower:
                raw_icon = "bluetooth"
            elif "pil" in summary_lower or "battery" in summary_lower:
                raw_icon = "battery"
            elif "ses" in summary_lower or "volume" in summary_lower:
                raw_icon = "volume_high"
            elif "terminal" in summary_lower or "terminal" in app_lower:
                raw_icon = "terminal"
            else:
                raw_icon = "bell"

        pm = SvgIconHelper.pixmap(raw_icon, "#ffffff", 20, fixed=True)
        if pm is None or pm.isNull():
            pm = SvgIconHelper.pixmap("bell", "#ffffff", 20, fixed=True)

        if pm and not pm.isNull():
            icon_box.setPixmap(pm)
        else:
            icon_box.setText("🔔")

        layout.addWidget(icon_box, 0, Qt.AlignTop)

        # Text Content
        txt_box = QVBoxLayout()
        txt_box.setSpacing(2)

        hdr_row = QHBoxLayout()
        summary_raw = notif.get("summary", "")
        summary_txt = _(summary_raw) if summary_raw else _("Notification")
        self.lbl_title = QLabel(summary_txt)
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 12.5px; color: {self.theme.text};")
        hdr_row.addWidget(self.lbl_title)
        hdr_row.addStretch(1)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(16, 16)
        btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        btn_close.setStyleSheet(f"background: transparent; border: none; color: {theme.text_secondary}; font-size: 11px;")
        btn_close.clicked.connect(self.dismissed)
        hdr_row.addWidget(btn_close)
        txt_box.addLayout(hdr_row)

        body_raw = notif.get("body", "")
        body_txt = _(body_raw) if body_raw else ""
        self.lbl_body = QLabel(body_txt)
        self.lbl_body.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11.5px;")
        self.lbl_body.setWordWrap(True)
        txt_box.addWidget(self.lbl_body)

        time_raw = notif.get("time_str", "")
        time_txt = _("Just now") if (not time_raw or time_raw in ("Just now", "Şimdi")) else time_raw
        self.lbl_time = QLabel(time_txt)
        self.lbl_time.setStyleSheet(f"color: {theme.text_muted}; font-size: 10.5px; margin-top: 2px;")
        txt_box.addWidget(self.lbl_time)

        layout.addLayout(txt_box, 1)

    def retranslate_ui(self):
        try:
            summary_raw = self.notif.get("summary", "")
            self.lbl_title.setText(_(summary_raw) if summary_raw else _("Notification"))
            body_raw = self.notif.get("body", "")
            self.lbl_body.setText(_(body_raw) if body_raw else "")
            time_raw = self.notif.get("time_str", "")
            if not time_raw or time_raw in ("Just now", "Şimdi"):
                self.lbl_time.setText(_("Just now"))
        except Exception:
            pass


class NotificationCenterFlyout(QFrame):
    content_changed = Signal()

    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("notifCenterPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(380)
        self.setFixedHeight(160)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # Header with Clear All button
        hdr = QHBoxLayout()
        self.lbl_title = QLabel(_("Notifications"))
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.text};")
        hdr.addWidget(self.lbl_title)
        hdr.addStretch(1)

        self.btn_clear = QPushButton(_("Clear All"))
        self.btn_clear.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {theme.accent};
                font-weight: 600;
                font-size: 12px;
            }}
            QPushButton:disabled {{
                color: {theme.text_muted};
            }}
        """)
        from src.vitre_shell.services.cursor_service import cursor_service
        self.btn_clear.setCursor(cursor_service.cursor("pointer"))
        self.btn_clear.clicked.connect(self._clear_all)
        hdr.addWidget(self.btn_clear)
        root.addLayout(hdr)

        # Divider line
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {theme.border}; margin-bottom: 4px;")
        root.addWidget(div)

        # Scroll Area for notifications
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.container)

        # Boş durum etiketi — panelin tam ortasında, taşma yok (wordWrap + Expanding)
        self._empty_label = QLabel(_("No new notifications"), alignment=Qt.AlignCenter)
        self._empty_label.setWordWrap(True)
        self._empty_label.setAlignment(Qt.AlignCenter)
        self._empty_label.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12.5px; padding: 20px 16px;")
        from PySide6.QtWidgets import QSizePolicy
        self._empty_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        root.addWidget(self._empty_label, 1, Qt.AlignCenter)
        root.addWidget(self.scroll, 1)
        self._empty_label.show()
        self.scroll.hide()
        enable_drag_scroll(self.scroll)

        # Populate default welcome notifications matching Screenshot 4
        self._seed_default_notifications()
        self._check_empty()

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def retranslate_ui(self, *args):
        try:
            self.lbl_title.setText(_("Notifications"))
            self.btn_clear.setText(_("Clear All"))
            self._empty_label.setText(_("No new notifications"))
            for i in range(self.list_layout.count()):
                item = self.list_layout.itemAt(i)
                w = item.widget() if item else None
                if w and hasattr(w, "retranslate_ui"):
                    w.retranslate_ui()
        except Exception:
            pass

    def card_count(self) -> int:
        count = 0
        for i in range(self.list_layout.count()):
            item = self.list_layout.itemAt(i)
            w = item.widget()
            if w and isinstance(w, NotifCardItem):
                count += 1
        return count

    def calculate_height(self, max_height: int = 1000) -> int:
        min_h = 160
        if self.card_count() == 0:
            return min_h
        container_h = self.container.sizeHint().height()
        chrome_h = 75
        needed = container_h + chrome_h
        return max(min_h, min(max_height, needed))

    def _seed_default_notifications(self):
        defaults = [
            {
                "app_name": "Artan Linux",
                "summary": _("Artan Linux 1.0 Started"),
                "body": _("Debian-based Vitre Desktop Environment is ready."),
                "time_str": _("Just now"),
                "icon": "artan",
            },
            {
                "app_name": _("Store"),
                "summary": _("Vitre Store Ready"),
                "body": _("Discover new software or check for updates."),
                "time_str": _("Just now"),
                "icon": "store",
            }
        ]
        for notif in reversed(defaults):
            self.add_notification(notif)

    def _clear_all(self):
        if self.bridge:
            try:
                self.bridge.clear_notifications()
            except Exception:
                pass
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._empty_label.show()
        self.scroll.hide()
        self.btn_clear.setEnabled(False)
        self.content_changed.emit()

    def add_notification(self, notif: dict):
        self._empty_label.hide()
        self.scroll.show()
        self.btn_clear.setEnabled(True)
        card = NotifCardItem(notif, self.theme, self)
        card.dismissed.connect(lambda: self._remove_card(card))
        self.list_layout.insertWidget(0, card)
        try:
            enable_drag_scroll(self.scroll)
        except Exception:
            pass
        self.content_changed.emit()

    def _remove_card(self, card):
        self.list_layout.removeWidget(card)
        card.deleteLater()
        self._check_empty()

    def _check_empty(self):
        if self.card_count() == 0:
            self._empty_label.show()
            self.scroll.hide()
            self.btn_clear.setEnabled(False)
        else:
            self._empty_label.hide()
            self.scroll.show()
            self.btn_clear.setEnabled(True)
        self.content_changed.emit()

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

