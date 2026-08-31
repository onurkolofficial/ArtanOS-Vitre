"""
QVitreNotification — Toast / NotificationCard için base.
Mevcut widgets.py:1408 NotificationCard mantığını reuse eder, QVitreWindow tabanlı.
"""

from PySide6.QtWidgets import QVBoxLayout, QLabel, QFrame
from PySide6.QtCore import Qt, Signal, QTimer
from .base import QVitreWindow


class QVitreNotification(QVitreWindow):
    dismissed = Signal(int)

    def __init__(self, notif: dict, theme, parent=None):
        super().__init__(theme=theme, parent=parent)
        self.notif = notif
        self.setObjectName("notifCard")
        self.setFixedWidth(320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)
        title = QLabel(f"<b>{notif.get('app_name','')}</b>  ·  {notif.get('time_str','')}")
        title.setStyleSheet(f"color:{theme.text_secondary if theme else '#aaa'}; font-size:11px;")
        body = QLabel(f"<b>{notif.get('summary','')}</b><br>{notif.get('body','')}")
        body.setWordWrap(True)
        body.setStyleSheet(f"color:{theme.text if theme else '#fff'}; font-size:12px;")
        layout.addWidget(title)
        layout.addWidget(body)

        timeout = notif.get("timeout_ms", 5000)
        if timeout and notif.get("urgency", 1) < 2:
            QTimer.singleShot(timeout, lambda: self.dismissed.emit(notif.get("id", -1)))

    def mousePressEvent(self, event):
        self.dismissed.emit(self.notif.get("id", -1))
        super().mousePressEvent(event)
