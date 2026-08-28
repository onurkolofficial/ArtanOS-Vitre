"""
LinOS Settings - Battery History 24-Hour Usage Curve Graph
Draws smooth anti-aliased gradient curves with time axis and percentage grids.
"""

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QPainterPath, QFont


class BatteryHistoryGraph(QWidget):
    """
    Smooth visual area chart showing 24-hour battery consumption history.
    """
    def __init__(self, history_points: list = None, parent=None):
        super().__init__(parent)
        self.history = history_points or [85, 82, 80, 78, 72, 68, 65, 60, 58, 54, 50, 45, 75, 88, 92, 90, 85, 82, 79, 75, 72, 70, 68, 88]
        self.setFixedHeight(120)

    def set_history(self, points: list):
        self.history = points
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        pad_x = 10.0
        pad_y = 10.0
        graph_w = w - pad_x * 2.0
        graph_h = h - pad_y * 2.0

        # Background box
        painter.setPen(QPen(QColor(255, 255, 255, 20), 1))
        painter.setBrush(QColor(0, 0, 0, 80))
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        # Horizontal grid lines (100%, 50%, 0%)
        painter.setPen(QPen(QColor(255, 255, 255, 18), 1, Qt.DashLine))
        y_100 = pad_y
        y_50 = pad_y + graph_h / 2.0
        y_0 = pad_y + graph_h
        painter.drawLine(QPointF(pad_x, y_100), QPointF(w - pad_x, y_100))
        painter.drawLine(QPointF(pad_x, y_50), QPointF(w - pad_x, y_50))
        painter.drawLine(QPointF(pad_x, y_0), QPointF(w - pad_x, y_0))

        # Y-axis labels
        painter.setPen(QColor(255, 255, 255, 90))
        font = QFont(self.font().family(), 8)
        painter.setFont(font)
        painter.drawText(QRectF(pad_x + 2, y_100 - 8, 30, 14), Qt.AlignLeft, "%100")
        painter.drawText(QRectF(pad_x + 2, y_50 - 7, 30, 14), Qt.AlignLeft, "%50")
        painter.drawText(QRectF(pad_x + 2, y_0 - 12, 30, 14), Qt.AlignLeft, "%0")

        if not self.history or len(self.history) < 2:
            return

        # Calculate coordinates
        coords = []
        n = len(self.history)
        for i, val in enumerate(self.history):
            cx = pad_x + (i / float(n - 1)) * graph_w
            cy = pad_y + graph_h - (val / 100.0) * graph_h
            coords.append(QPointF(cx, cy))

        # Build area path
        area_path = QPainterPath()
        area_path.moveTo(coords[0].x(), y_0)
        area_path.lineTo(coords[0])

        for pt in coords[1:]:
            area_path.lineTo(pt)

        area_path.lineTo(coords[-1].x(), y_0)
        area_path.closeSubpath()

        # Fill gradient
        grad = QLinearGradient(0, pad_y, 0, h - pad_y)
        grad.setColorAt(0.0, QColor(59, 130, 246, 90))
        grad.setColorAt(1.0, QColor(59, 130, 246, 0))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(area_path)

        # Draw line stroke
        line_path = QPainterPath()
        line_path.moveTo(coords[0])
        for pt in coords[1:]:
            line_path.lineTo(pt)

        painter.setPen(QPen(QColor("#3b82f6"), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(line_path)

        # Draw data points
        for i, pt in enumerate(coords):
            is_last = (i == len(coords) - 1)
            r = 3.5 if is_last else 1.8
            pt_color = QColor("#10b981") if is_last else QColor("#60a5fa")
            painter.setPen(QPen(QColor("#ffffff"), 1.0))
            painter.setBrush(pt_color)
            painter.drawEllipse(pt, r, r)
