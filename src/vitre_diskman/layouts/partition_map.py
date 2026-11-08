# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Interactive Partition Map Layout
Renders a graphical, proportionally scaled, interactive visual map of all
partitions on the selected physical disk drive.
"""

from typing import List, Optional, Dict, Tuple
from PySide6.QtWidgets import QWidget, QToolTip
from PySide6.QtCore import Qt, QRectF, Signal, QPoint
from PySide6.QtGui import QPainter, QColor, QBrush, QPen, QFont, QLinearGradient, QPainterPath

from src.vitre_shell.core.i18n import _
from src.vitre_diskman.core.models import DiskDrive, Partition, format_bytes

FS_COLORS: Dict[str, QColor] = {
    "ext4": QColor(16, 185, 129),        # Emerald Green
    "ext3": QColor(5, 150, 105),
    "ntfs": QColor(14, 165, 233),        # Sky Blue
    "vfat": QColor(245, 158, 11),        # Amber
    "fat32": QColor(245, 158, 11),
    "btrfs": QColor(139, 92, 246),       # Purple / Violet
    "exfat": QColor(6, 182, 212),        # Teal / Cyan
    "swap": QColor(249, 115, 22),        # Orange
    "unallocated": QColor(100, 116, 139) # Slate / Gray
}


class PartitionMapWidget(QWidget):
    """
    Graphical multi-segment partition strip representing the physical disk layout.
    Supports hover inspection, clickable partition selection, and proportional scaling.
    """
    partition_selected = Signal(object)  # emits Partition

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(54)
        self.setMouseTracking(True)

        self._drive: Optional[DiskDrive] = None
        self._slices: List[Partition] = []
        self._slice_rects: List[Tuple[QRectF, Partition]] = []
        self._selected_partition: Optional[Partition] = None
        self._hovered_idx: int = -1

    def set_drive(self, drive: Optional[DiskDrive], selected_partition: Optional[Partition] = None):
        """Updates the drive being visualized."""
        self._drive = drive
        self._selected_partition = selected_partition
        self._hovered_idx = -1
        if drive:
            self._slices = drive.get_layout_slices()
        else:
            self._slices = []
        self.update()

    def retranslate_ui(self):
        """Triggers repaint to re-render localized strings."""
        self.update()

    def set_selected_partition(self, partition: Optional[Partition]):
        """Sets selected partition to highlight."""
        self._selected_partition = partition
        self.update()

    def _get_fs_color(self, fs: str, is_unallocated: bool) -> QColor:
        if is_unallocated:
            return FS_COLORS["unallocated"]
        key = (fs or "").lower()
        return FS_COLORS.get(key, QColor(99, 102, 241))  # default Indigo

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)

        w = self.width()
        h = self.height()
        r = 8.0  # corner radius

        self._slice_rects = []

        if not self._drive or not self._slices or self._drive.size_bytes <= 0:
            # Empty / no disk state
            bg_path = QPainterPath()
            bg_path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)
            painter.fillPath(bg_path, QColor(30, 41, 59, 120))
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
            painter.drawPath(bg_path)

            painter.setPen(QColor(148, 163, 184))
            font = QFont()
            font.setPointSize(9)
            painter.setFont(font)
            painter.drawText(self.rect(), Qt.AlignCenter, _("Bölüm haritası yükleniyor..."))
            return

        total_bytes = self._drive.size_bytes
        avail_width = float(w - 2)

        # Base background clip path
        clip_path = QPainterPath()
        clip_path.addRoundedRect(QRectF(1, 1, w - 2, h - 2), r, r)
        painter.setClipPath(clip_path)

        curr_x = 1.0
        min_slice_width = 32.0  # minimum pixel width so small partitions (e.g. 512MB EFI) are visible

        # Pre-calculate widths
        raw_widths = []
        for s in self._slices:
            frac = max(0.001, s.size_bytes / total_bytes)
            raw_w = frac * avail_width
            raw_widths.append(raw_w)

        # Normalization with minimum width clamping
        total_raw = sum(raw_widths)
        scale = avail_width / total_raw if total_raw > 0 else 1.0

        for i, (s, raw_w) in enumerate(zip(self._slices, raw_widths)):
            slice_w = max(min_slice_width, raw_w * scale)
            if i == len(self._slices) - 1:
                slice_w = max(10.0, (w - 1) - curr_x)

            rect = QRectF(curr_x, 1.0, slice_w, h - 2)
            self._slice_rects.append((rect, s))

            # Base Color
            base_col = self._get_fs_color(s.filesystem, s.is_unallocated)
            is_hovered = (i == self._hovered_idx)
            is_selected = (self._selected_partition is not None and
                           ((self._selected_partition.path and self._selected_partition.path == s.path) or
                            (self._selected_partition.name and self._selected_partition.name == s.name)))

            # Gradient Fill
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            if s.is_unallocated:
                c1 = QColor(base_col.red(), base_col.green(), base_col.blue(), 110 if is_hovered else 80)
                c2 = QColor(base_col.red() - 20, base_col.green() - 20, base_col.blue() - 20, 140 if is_hovered else 110)
            else:
                alpha = 240 if is_hovered or is_selected else 200
                c1 = QColor(base_col.red(), base_col.green(), base_col.blue(), alpha)
                c2 = QColor(max(0, base_col.red() - 30), max(0, base_col.green() - 30), max(0, base_col.blue() - 30), alpha)

            grad.setColorAt(0.0, c1)
            grad.setColorAt(1.0, c2)

            painter.fillRect(rect, grad)

            # Draw used space sub-bar if partition is mounted and not unallocated
            if not s.is_unallocated and s.size_bytes > 0:
                used_ratio = min(1.0, max(0.0, s.used_bytes / s.size_bytes))
                used_h = 3.5
                used_rect = QRectF(rect.x() + 2, rect.bottom() - used_h - 2, (rect.width() - 4) * used_ratio, used_h)
                painter.fillRect(used_rect, QColor(255, 255, 255, 160))

            # Border line between slices
            painter.setPen(QPen(QColor(15, 23, 42, 180), 1.2))
            painter.drawLine(rect.topRight(), rect.bottomRight())

            # Text Labels inside partition if width permits
            if slice_w >= 48:
                font = QFont()
                font.setPointSize(8)
                font.setBold(True)
                painter.setFont(font)
                painter.setPen(QColor(255, 255, 255, 240) if not s.is_unallocated else QColor(203, 213, 225))

                title = s.label or s.name if not s.is_unallocated else _("Unallocated")
                if slice_w < 70 and len(title) > 8:
                    title = title[:6] + ".."

                text_rect = QRectF(rect.x() + 4, rect.y() + 6, rect.width() - 8, 16)
                painter.drawText(text_rect, Qt.AlignCenter | Qt.TextSingleLine, title)

                # Secondary size label
                if slice_w >= 64:
                    font.setPointSize(7)
                    font.setBold(False)
                    painter.setFont(font)
                    painter.setPen(QColor(255, 255, 255, 190) if not s.is_unallocated else QColor(148, 163, 184))
                    size_rect = QRectF(rect.x() + 4, rect.y() + 23, rect.width() - 8, 14)
                    painter.drawText(size_rect, Qt.AlignCenter | Qt.TextSingleLine, format_bytes(s.size_bytes))

            curr_x += slice_w

        # Disable clip for selection overlay
        painter.setClipping(False)

        # Highlight Selected Slice with a crisp glow ring
        if self._selected_partition:
            for rect, s in self._slice_rects:
                if ((self._selected_partition.path and self._selected_partition.path == s.path) or
                    (self._selected_partition.name and self._selected_partition.name == s.name)):
                    sel_pen = QPen(QColor(255, 255, 255, 240), 2.5)
                    painter.setPen(sel_pen)
                    painter.setBrush(Qt.NoBrush)
                    sel_rect = rect.adjusted(1, 1, -1, -1)
                    painter.drawRoundedRect(sel_rect, 4, 4)
                    break

        # Outer border
        outer_pen = QPen(QColor(255, 255, 255, 40), 1.2)
        painter.setPen(outer_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)

    def mouseMoveEvent(self, event):
        pos = event.position() if hasattr(event, "position") else event.pos()
        hovered = -1
        for i, (rect, s) in enumerate(self._slice_rects):
            if rect.contains(pos):
                hovered = i
                title = s.label or s.name if not s.is_unallocated else _("Unallocated Space")
                lines = [
                    f"{title} ({s.filesystem_display})",
                    f"{_('Capacity')}: {format_bytes(s.size_bytes)}"
                ]
                if not s.is_unallocated:
                    lines.append(f"{_('Used')}: {format_bytes(s.used_bytes)} ({s.usage_percent:.1f}%)")
                    lines.append(f"{_('Free Space')}: {format_bytes(s.free_bytes)}")
                    lines.append(f"{_('Mount Point')}: {s.mount_point or _('Disconnected')}")

                tooltip = "\n".join(lines)
                QToolTip.showText(event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos(), tooltip, self)
                break

        if hovered != self._hovered_idx:
            self._hovered_idx = hovered
            self.setCursor(Qt.PointingHandCursor if hovered >= 0 else Qt.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hovered_idx = -1
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position() if hasattr(event, "position") else event.pos()
            for rect, s in self._slice_rects:
                if rect.contains(pos):
                    self._selected_partition = s
                    self.partition_selected.emit(s)
                    self.update()
                    return
        super().mousePressEvent(event)

