# -*- coding: utf-8 -*-
"""
Vitre UI - VitreAllocationBar (src/vitre_ui/controls/allocation_bar.py)
Multi-segment visual storage, partition, or memory allocation bar with labels and legend.
Eliminates custom QPainter boilerplate in disk and system management views.
"""

from dataclasses import dataclass
from typing import List, Optional, Sequence
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPainterPath
from PySide6.QtWidgets import QWidget

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette


@dataclass
class VitreAllocationSegment:
    label: str
    weight: float = 1.0
    variant: str = "accent"   # 'accent', 'success', 'warning', 'danger', 'indigo', 'muted' or hex color


class VitreAllocationBar(QWidget, VitreElementMixin):
    """
    Visual multi-segment bar displaying proportional partitions or resource usage.
    Supports unique ID registration and querying via VitreAllocationBar.getId("element_id").
    """

    def __init__(
        self,
        segments: Optional[Sequence[VitreAllocationSegment]] = None,
        legend: str = "",
        height: int = 64,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self._segments: List[VitreAllocationSegment] = list(segments or [])
        self._legend: str = legend
        self.setFixedHeight(max(36, int(height)))
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_segments(self, segments: Sequence[VitreAllocationSegment], legend: Optional[str] = None):
        """Updates the segments and optional footer legend text."""
        self._segments = list(segments)
        if legend is not None:
            self._legend = legend
        self.update()
        return self

    def set_legend(self, legend: str):
        self._legend = legend
        self.update()
        return self

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    @staticmethod
    def _resolve_segment_colors(variant: str):
        v = (variant or "accent").lower()
        if v == "success":
            return QColor(16, 185, 129, 190), QColor(52, 211, 153, 230)
        if v == "indigo":
            return QColor(99, 102, 241, 190), QColor(165, 180, 252, 230)
        if v == "warning":
            return QColor(245, 158, 11, 190), QColor(251, 191, 36, 230)
        if v == "danger":
            return QColor(239, 68, 68, 190), QColor(248, 113, 113, 230)
        if v == "muted":
            return QColor(100, 116, 139, 140), QColor(148, 163, 184, 180)
        if v.startswith("#"):
            c = Colors.to_qcolor(v)
            return QColor(c.red(), c.green(), c.blue(), 190), QColor(c.red(), c.green(), c.blue(), 235)
        return QColor(56, 189, 248, 190), QColor(125, 211, 252, 230)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        r = self.rect().adjusted(1, 1, -1, -1)
        pal = getattr(self, "_palette", VitreTheme.current())

        bg_path = QPainterPath()
        bg_path.addRoundedRect(r, 10, 10)
        bg_col = QColor(9, 13, 22, 160) if pal.is_dark else QColor(241, 245, 249, 210)
        border_col = QColor(255, 255, 255, 22) if pal.is_dark else QColor(0, 0, 0, 25)
        painter.fillPath(bg_path, QBrush(bg_col))
        painter.setPen(QPen(border_col, 1.0))
        painter.drawPath(bg_path)

        if not self._segments:
            painter.end()
            return

        bar_x = 12
        bar_y = 10
        bar_w = max(80, r.width() - 24)
        bar_h = 24
        gap = 4

        total_weight = sum(max(0.01, float(s.weight)) for s in self._segments)
        avail_w = max(40, bar_w - gap * (len(self._segments) - 1))

        cur_x = bar_x
        f = painter.font()
        f.setPointSize(8)
        f.setBold(True)
        painter.setFont(f)

        for idx, seg in enumerate(self._segments):
            if idx == len(self._segments) - 1:
                seg_w = max(48, (bar_x + bar_w) - cur_x)
            else:
                ratio = max(0.08, float(seg.weight) / total_weight)
                seg_w = max(64, int(avail_w * ratio))

            fill_col, stroke_col = self._resolve_segment_colors(seg.variant)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(stroke_col, 1.0))
            painter.drawRoundedRect(cur_x, bar_y, seg_w, bar_h, 5, 5)

            painter.setPen(QColor("#ffffff"))
            align = Qt.AlignCenter if seg_w < 120 else (Qt.AlignVCenter | Qt.AlignLeft)
            text_x = cur_x if seg_w < 120 else cur_x + 8
            text_w = seg_w if seg_w < 120 else max(10, seg_w - 16)
            painter.drawText(text_x, bar_y, text_w, bar_h, align, seg.label)

            cur_x += seg_w + gap

        if self._legend:
            f.setBold(False)
            f.setPointSize(8)
            painter.setFont(f)
            painter.setPen(Colors.to_qcolor(pal.text_secondary))
            painter.drawText(bar_x, bar_y + bar_h + 4, bar_w, 20, Qt.AlignVCenter | Qt.AlignLeft, self._legend)

        painter.end()


__all__ = ["VitreAllocationBar", "VitreAllocationSegment"]
