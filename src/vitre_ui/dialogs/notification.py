"""
VitreNotification — Base class for toast and desktop notification cards.
Built on top of frosted-glass acrylic surfaces with auto-dismiss timers and interactive actions.
"""

from typing import Optional
from PySide6.QtWidgets import QLabel, QFrame
from PySide6.QtCore import Qt, Signal, QTimer
from src.vitre_ui.surfaces.base import VitreSurface
from src.vitre_ui.surfaces.layout import VitreColumn


class VitreNotification(VitreSurface):
    dismissed = Signal(int)

    def __init__(self, notif: dict, theme, parent=None, id: Optional[str] = None, **kwargs):
        super().__init__(theme=theme, parent=parent, id=id, **kwargs)
        self.notif = notif
        if not self._id:
            self.setObjectName("notifCard")
        self.setFixedWidth(320)

        layout = VitreColumn(self)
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


# Standard Vitre UI Component Alias
VitreNotification = VitreNotification

__all__ = [
    "VitreNotification",
    "VitreNotification"
]

