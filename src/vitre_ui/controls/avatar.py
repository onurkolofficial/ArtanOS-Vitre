# -*- coding: utf-8 -*-
"""
Vitre UI - VitreAvatar (User Profile & Initial Avatar Component)
Hardware-accelerated circular avatar widget supporting image clipping,
smooth gradient initial badge fallbacks, dynamic accent glow rings,
and user status indicators.
"""

from pathlib import Path
from typing import Optional, Union
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRectF, QSize, Signal
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QLinearGradient,
    QPixmap, QFont
)

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.colors import Colors


class VitreAvatar(QWidget, VitreElementMixin):
    """
    Circular avatar displaying user photo or modern gradient initial badge.
    Supports status indicators (online, away, busy, offline) and theme reactivity.
    """
    clicked = Signal()

    def __init__(
        self,
        size: int = 80,
        display_name: str = "",
        avatar_path: Optional[str] = None,
        parent: Optional[QWidget] = None,
        theme=None,
        status: Optional[str] = None,
        id: Optional[str] = None,
        **kwargs
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.avatar_size = int(size)
        self.display_name = display_name or ""
        self.avatar_path = avatar_path
        self.initial = (self.display_name[0] if self.display_name else "U").upper()
        self.status = status
        self._pixmap: Optional[QPixmap] = None

        self.setFixedSize(self.avatar_size, self.avatar_size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        if self.avatar_path:
            self.set_user(self.display_name, self.avatar_path)

    def set_size(self, size: int):
        """Updates fixed size of the circular avatar."""
        self.avatar_size = int(size)
        self.setFixedSize(self.avatar_size, self.avatar_size)
        if self.avatar_path:
            self._load_pixmap()
        self.update()

    def set_user(self, display_name: str, avatar_path: Optional[str] = None):
        """Sets active user name and avatar file path."""
        self.display_name = display_name or ""
        self.initial = (self.display_name[0] if self.display_name else "U").upper()
        self.avatar_path = avatar_path
        self._load_pixmap()
        self.update()

    def set_status(self, status: Optional[str]):
        """Sets status indicator: 'online', 'busy', 'away', 'offline', or None."""
        self.status = status
        self.update()

    def _load_pixmap(self):
        if self.avatar_path and Path(self.avatar_path).exists():
            pm = QPixmap(self.avatar_path)
            if not pm.isNull():
                target_dim = self.avatar_size * 2
                self._pixmap = pm.scaled(
                    target_dim, target_dim,
                    Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
                )
            else:
                self._pixmap = None
        else:
            self._pixmap = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        rect = QRectF(2, 2, self.avatar_size - 4, self.avatar_size - 4)
        path = QPainterPath()
        path.addEllipse(rect)

        # 1. Outer Accent Glow Ring
        grad = QLinearGradient(0, 0, self.avatar_size, self.avatar_size)
        grad.setColorAt(0.0, QColor("#38bdf8"))
        grad.setColorAt(0.5, QColor("#3b82f6"))
        grad.setColorAt(1.0, QColor("#8b5cf6"))
        painter.setPen(QPen(QBrush(grad), 2.2))
        painter.setBrush(QColor(15, 23, 42, 190))
        painter.drawEllipse(rect)

        # 2. Clipped Content (Photo or Gradient Initial)
        painter.save()
        painter.setClipPath(path)

        if self._pixmap and not self._pixmap.isNull():
            x = int(rect.x() + (rect.width() - self._pixmap.width() // 2) / 2)
            y = int(rect.y() + (rect.height() - self._pixmap.height() // 2) / 2)
            painter.drawPixmap(
                x, y,
                self._pixmap.width() // 2,
                self._pixmap.height() // 2,
                self._pixmap
            )
        else:
            painter.setPen(Qt.NoPen)
            bg_grad = QLinearGradient(0, 0, self.avatar_size, self.avatar_size)
            bg_grad.setColorAt(0.0, QColor(59, 130, 246, 220))
            bg_grad.setColorAt(1.0, QColor(139, 92, 246, 220))
            painter.setBrush(bg_grad)
            painter.drawRect(self.rect())

            painter.setPen(QColor("#ffffff"))
            font_size = max(10, int(self.avatar_size * 0.42))
            font = QFont("Inter", font_size, QFont.Bold)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter, self.initial)

        painter.restore()

        # 3. Status Dot (if present)
        if self.status:
            dot_color = {
                "online": QColor("#22c55e"),
                "busy": QColor("#ef4444"),
                "away": QColor("#f59e0b"),
                "offline": QColor("#94a3b8"),
            }.get(self.status.lower(), QColor("#22c55e"))

            dot_size = max(8.0, self.avatar_size * 0.22)
            dot_x = rect.right() - dot_size + 1
            dot_y = rect.bottom() - dot_size + 1
            dot_rect = QRectF(dot_x, dot_y, dot_size, dot_size)

            painter.setPen(QPen(QColor("#0f172a"), 2.0))
            painter.setBrush(dot_color)
            painter.drawEllipse(dot_rect)


# Compatibility Alias
UserAvatar = VitreAvatar
