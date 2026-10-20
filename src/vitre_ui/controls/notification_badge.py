# -*- coding: utf-8 -*-
"""
Vitre UI - VitreNotifBadgeButton (Panel Notification Bell & Badge)
Native frosted glass notification button for Vitre OS desktop panels and headerbars.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QSize, QRectF, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QCursor

from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _


class VitreNotifBadgeButton(VitreButton):
    """
    Panel notification bell button with frosted acrylic styling,
    live unread count indicator badge, active flyout open state,
    and automatic dark/light theme responsiveness.
    """

    def __init__(self, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(variant="ghost", size="icon", parent=parent, id=id or kwargs.pop("id", None))
        self.theme = theme
        self.setObjectName("notifBtn")
        self._unread_count: int = 0
        self._is_open: bool = False

        self.setFixedSize(28, 28)
        self.setCheckable(True)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Notification Center"))
        self._sync_state()

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("theme_changed", self._on_theme_changed)
        except Exception:
            pass

    def _on_theme_changed(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        self.update_theme()

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Notification Center"))
        except Exception:
            pass

    @property
    def unread_count(self) -> int:
        return self._unread_count

    @unread_count.setter
    def unread_count(self, count: int):
        self.set_unread(count)

    def set_unread(self, count: int):
        cnt = max(0, int(count))
        if self._unread_count != cnt:
            self._unread_count = cnt
            self.update()

    def get_unread(self) -> int:
        return self._unread_count

    @property
    def is_open(self) -> bool:
        return self._is_open

    @is_open.setter
    def is_open(self, val: bool):
        self.set_open(val)

    @property
    def active(self) -> bool:
        return self._is_open

    @active.setter
    def active(self, val: bool):
        self.set_open(val)

    def set_open(self, is_open: bool):
        self._is_open = bool(is_open)
        self.setChecked(self._is_open)
        self._sync_state()
        self.update()

    def set_active(self, active: bool):
        self.set_open(active)

    def _sync_state(self):
        pal = getattr(self, "_palette", VitreTheme.current())
        is_dark = pal.is_dark if pal else True
        if getattr(self, "_is_open", False) or self.isChecked():
            col = getattr(pal, "accent", getattr(self.theme, "accent", "#38bdf8"))
        else:
            col = getattr(pal, "text_primary", getattr(self.theme, "text", "#ffffff" if is_dark else "#0f172a"))
        self.setIcon(SvgIconHelper.icon("bell", col, 15))
        self.setIconSize(QSize(15, 15))

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        self._sync_state()

    def update_theme(self):
        self._sync_state()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)

        # Draw red dot if unread notifications exist
        if self._unread_count > 0:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            border_col = QColor(getattr(self.theme, "bg", "#0f172a") if self.theme else "#0f172a")
            dot_col = QColor(getattr(self.theme, "danger", "#ef4444") if self.theme else "#ef4444")
            painter.setPen(QPen(border_col, 1.4))
            painter.setBrush(QBrush(dot_col))
            painter.drawEllipse(QRectF(self.width() - 8.5, 3.0, 6.0, 6.0))
            painter.end()


# Aliases
VitreNotificationBadgeButton = VitreNotifBadgeButton
NotifBadgeButton = VitreNotifBadgeButton

__all__ = ["VitreNotifBadgeButton", "VitreNotificationBadgeButton", "NotifBadgeButton"]
