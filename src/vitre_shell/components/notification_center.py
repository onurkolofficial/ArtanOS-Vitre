"""
Notification Center Flyout for Vitre Desktop Environment.
"""
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QScrollArea, QApplication, QSizePolicy
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QPoint, QEvent, Property, QEasingCurve, QPropertyAnimation
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush
)

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.animation import WidgetAnimator
from src.vitre_ui.controls.scroll import enable_drag_scroll
from src.vitre_shell.components.common import paint_frosted_glass, _rgba_to_qcolor

from src.vitre_ui import (
    VitreLayout, VitreCard, VitreText, VitreButton
)
from src.vitre_ui.dialogs.notification import VitreNotificationItem


class NotifCardItem(VitreNotificationItem):
    """
    Notification Center flyout item card.
    Subclasses VitreNotificationItem (Vitre UI) for frosted glass card styling,
    hover highlights, dynamic icon resolving, and localization.
    """
    def __init__(self, notif: dict, theme=None, parent: Optional[QWidget] = None, **kwargs):
        super().__init__(notif=notif, theme=theme, parent=parent, **kwargs)


class NotificationCenterFlyout(VitreCard):
    content_changed = Signal()

    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent=parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("notifCenterPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(380)
        self.setFixedHeight(160)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = VitreLayout.vertical(parent=self, spacing=8, margins=(14, 12, 14, 12))

        # Header with Clear All button
        hdr = VitreLayout.horizontal()
        self.lbl_title = VitreText(_("Notifications"), parent=self)
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.text};")
        hdr.addWidget(self.lbl_title)
        hdr.addStretch(1)

        self.btn_clear = VitreButton(_("Clear All"), parent=self, variant="ghost")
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
        self.div = VitreCard(parent=self)
        self.div.setFixedHeight(1)
        self.div.setStyleSheet(f"background: {theme.border}; margin-bottom: 4px;")
        root.addWidget(self.div)

        # Scroll Area for notifications
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_layout = VitreLayout.vertical(parent=self.container, spacing=8, margins=0)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.container)

        # Boş durum etiketi — panelin tam ortasında, taşma yok (wordWrap + Expanding)
        self._empty_label = VitreText(_("No new notifications"), align=Qt.AlignCenter, parent=self, wrap=True)
        self._empty_label.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12.5px; padding: 20px 16px;")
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

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("language_changed", self.retranslate_ui)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("theme_changed", self.update_theme)
        except Exception:
            pass

        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_vitre_theme_changed)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("notification_closed", self._on_notification_closed)
        except Exception:
            pass

    def _on_notification_closed(self, data):
        """Removes a toast-dismissed notification from the history flyout."""
        if not isinstance(data, dict):
            return
        try:
            nid = int(data.get("id"))
            reason = int(data.get("reason", 2))
        except (TypeError, ValueError):
            return
        # Expired toasts (reason 1) stay in the notification center history;
        # explicit user/CloseNotification dismissals remove them.
        if reason == 1:
            return
        for i in range(self.list_layout.count()):
            item = self.list_layout.itemAt(i)
            w = item.widget() if item else None
            if isinstance(w, NotifCardItem) and w.notif.get("id") == nid:
                self.list_layout.removeWidget(w)
                w.deleteLater()
                break
        self._check_empty()

    def _on_vitre_theme_changed(self, pal):
        self.update_theme()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme

        # In case new_theme was a string (e.g. from bus "light" / "dark"), sync with current theme
        try:
            from src.vitre_ui.core.theme import VitreTheme
            pal = VitreTheme.current()
        except Exception:
            pal = None

        text_pri = getattr(self.theme, "text", None) or getattr(pal, "text_primary", "#ffffff")
        text_sec = getattr(self.theme, "text_secondary", None) or getattr(pal, "text_secondary", "#94a3b8")
        text_muted = getattr(self.theme, "text_muted", None) or getattr(pal, "text_muted", "#64748b")
        accent = getattr(self.theme, "accent", None) or getattr(pal, "accent", "#38bdf8")
        border = getattr(self.theme, "border", None) or getattr(pal, "border", "rgba(255, 255, 255, 0.12)")

        if hasattr(self, "lbl_title") and self.lbl_title:
            self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {text_pri}; background: transparent;")

        if hasattr(self, "btn_clear") and self.btn_clear:
            self.btn_clear.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    color: {accent};
                    font-weight: 600;
                    font-size: 12px;
                }}
                QPushButton:disabled {{
                    color: {text_muted};
                }}
            """)

        if hasattr(self, "div") and self.div:
            self.div.setStyleSheet(f"background: {border}; margin-bottom: 4px;")

        if hasattr(self, "_empty_label") and self._empty_label:
            self._empty_label.setStyleSheet(f"color: {text_sec}; font-size: 12.5px; padding: 20px 16px; background: transparent;")

        # Update all active item cards
        if hasattr(self, "list_layout"):
            for i in range(self.list_layout.count()):
                item = self.list_layout.itemAt(i)
                if item:
                    w = item.widget()
                    if w and hasattr(w, "update_theme"):
                        w.update_theme(self.theme)

        self.update()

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
                "app_name": "ArtanOS",
                "summary": _("ArtanOS 1.0 Started"),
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
        nid = card.notif.get("id") if getattr(card, "notif", None) else None
        self.list_layout.removeWidget(card)
        card.deleteLater()
        self._check_empty()
        # Keep the service queue/history in sync with the flyout dismissal.
        if nid is not None:
            try:
                if self.bridge and hasattr(self.bridge, "dismiss_notification"):
                    self.bridge.dismiss_notification(nid)
                else:
                    from src.vitre_shell.services.notifications import notification_service
                    notification_service.dismiss(nid)
            except Exception:
                pass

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
        paint_frosted_glass(self, painter, radius=getattr(self.theme, "radius_lg", 16))
        painter.end()

