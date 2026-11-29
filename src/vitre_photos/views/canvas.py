# -*- coding: utf-8 -*-
"""
Interactive Photo Canvas
Supports smooth sub-pixel zoom, panning, interactive crop handles,
markup drawing, and floating navigation arrows.
"""

import math
from typing import Optional, List
from PySide6.QtCore import Qt, QRect, QRectF, QPoint, QPointF, QSize, Signal
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtGui import (
    QPainter, QPixmap, QColor, QPen, QBrush, QWheelEvent,
    QMouseEvent, QPaintEvent, QCursor, QFont
)

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.element import VitreElementMixin
from ..core.image_engine import MarkupItem


class PhotoCanvas(QWidget, VitreElementMixin):
    zoom_changed = Signal(float)       # Zoom level (e.g. 1.0 = 100%)
    request_next = Signal()
    request_prev = Signal()
    double_clicked = Signal()
    crop_applied = Signal(QRect)
    markup_created = Signal(object)    # Emits MarkupItem when a drawing/shape is completed
    markup_removed_at = Signal(QPointF)  # Emits image position when eraser removes a markup

    # Interaction modes
    MODE_VIEW = "view"
    MODE_CROP = "crop"
    MODE_MARKUP = "markup"

    def __init__(self, parent=None, id: Optional[str] = None):
        super().__init__(parent)
        self.init_element(id or "photosCanvas")
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)

        self._pixmap: Optional[QPixmap] = None
        self._zoom: float = 1.0
        self._min_zoom: float = 0.05
        self._max_zoom: float = 30.0
        self._pan_offset: QPointF = QPointF(0, 0)

        self._is_panning: bool = False
        self._pan_start: QPointF = QPointF(0, 0)

        # Mode
        self._mode: str = self.MODE_VIEW

        # When True the canvas auto-refits the image on resize (default).
        # Manual zoom (Ctrl++, wheel, zoom_100) switches this off so the
        # user's chosen scale is preserved across window resizes.
        self._fit_mode: bool = True

        # Floating nav arrow hover state
        self._hover_prev: bool = False
        self._hover_next: bool = False
        # Navigation arrows visibility (kapatılabilir, örn. edit panel açıkken)
        self._nav_arrows_visible: bool = True

        # Crop tool state. The crop rect is stored in IMAGE pixel coordinates
        # (relative to the pixmap) so it stays glued to the image across
        # zoom/pan/canvas resizes; it is mapped to screen coords only when
        # drawing and hit-testing (see _crop_screen_rect).
        self._crop_rect: QRectF = QRectF()
        self._crop_drag_handle: Optional[str] = None
        self._crop_aspect_ratio: Optional[float] = None # None=free, or w/h ratio
        self._crop_start_point: QPointF = QPointF()

        # Markup tool state
        self._active_markup_tool: str = "pen"  # 'pen', 'highlighter', 'arrow', 'rect', 'circle', 'text', 'eraser'
        self._markup_color: str = "#ef4444"
        self._markup_width: int = 4
        self._markup_fill: str = "#ffffff"
        self._current_stroke_points: List[QPointF] = []
        self._shape_start: Optional[QPointF] = None
        self._eraser_start: Optional[QPointF] = None

    # -------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------

    def set_pixmap(self, pixmap: Optional[QPixmap], keep_transform: bool = False):
        self._pixmap = pixmap
        if self._mode == self.MODE_CROP and self._pixmap and not self._pixmap.isNull():
            # The image may have been transformed (rotate/flip/undo) under an
            # active crop: keep the box inside the new bounds, re-init when it
            # no longer overlaps the image at all.
            clamped = self._crop_rect.normalized().intersected(self._image_bounds())
            if not clamped.isEmpty():
                self._crop_rect = clamped
            else:
                self._init_crop_rect()
        if not keep_transform or self._pixmap is None:
            self.zoom_to_fit()
        elif self._fit_mode:
            # In fit-to-window mode, refit each new image to the canvas.
            self.zoom_to_fit()
        else:
            self.update()

    def get_zoom(self) -> float:
        return self._zoom

    def set_mode(self, mode: str):
        self._mode = mode
        if mode == self.MODE_CROP:
            self._init_crop_rect()
        self.update()

    def set_crop_aspect_ratio(self, ratio: Optional[float]):
        """Sets fixed aspect ratio for crop rectangle (None for free)."""
        self._crop_aspect_ratio = ratio
        if self._mode == self.MODE_CROP and not self._crop_rect.isEmpty():
            self._apply_aspect_ratio_to_crop()
        self.update()

    def set_markup_tool(self, tool: str, color: str = "#ef4444", width: int = 4, fill: str = "#ffffff"):
        self._active_markup_tool = tool
        self._markup_color = color
        self._markup_width = width
        self._markup_fill = fill

    def set_nav_arrows_visible(self, visible: bool):
        """Floating navigation oklarını göster/gizle (örn. edit panel açıkken kapatılır)."""
        self._nav_arrows_visible = bool(visible)
        self.update()

    def zoom_to_fit(self):
        """Calculates optimal zoom to fit image entirely inside window."""
        if not self._pixmap or self._pixmap.isNull():
            self._zoom = 1.0
            self._pan_offset = QPointF(0, 0)
            self.zoom_changed.emit(self._zoom)
            self.update()
            return

        w, h = self.width(), self.height()
        pw, ph = self._pixmap.width(), self._pixmap.height()
        if w <= 0 or h <= 0 or pw <= 0 or ph <= 0:
            return

        # Fit with margin padding
        avail_w = max(10, w - 48)
        avail_h = max(10, h - 48)
        scale_x = avail_w / pw
        scale_y = avail_h / ph
        self._zoom = min(scale_x, scale_y)
        self._pan_offset = QPointF(0, 0)
        self._fit_mode = True
        self.zoom_changed.emit(self._zoom)
        self.update()

    def zoom_100(self):
        """Sets zoom to 1:1 original pixel scale."""
        self._zoom = 1.0
        self._pan_offset = QPointF(0, 0)
        self._fit_mode = False
        self.zoom_changed.emit(self._zoom)
        self.update()

    def zoom_in(self):
        self._apply_zoom_at(self._zoom * 1.25, QPointF(self.width() / 2, self.height() / 2))

    def zoom_out(self):
        self._apply_zoom_at(self._zoom / 1.25, QPointF(self.width() / 2, self.height() / 2))

    def get_crop_image_rect(self) -> QRect:
        """Returns the crop rect in original pixel coordinates on the image."""
        if not self._pixmap or self._pixmap.isNull() or self._crop_rect.isEmpty():
            return QRect()
        r = self._crop_rect.normalized().intersected(self._image_bounds())
        if r.isEmpty():
            return QRect()
        return QRect(
            int(round(r.x())), int(round(r.y())),
            int(round(r.width())), int(round(r.height())),
        )

    # -------------------------------------------------------------
    # Geometry Helpers
    # -------------------------------------------------------------

    def _get_image_screen_rect(self) -> QRectF:
        if not self._pixmap or self._pixmap.isNull():
            return QRectF()
        sw = self._pixmap.width() * self._zoom
        sh = self._pixmap.height() * self._zoom
        cx = self.width() / 2 + self._pan_offset.x()
        cy = self.height() / 2 + self._pan_offset.y()
        return QRectF(cx - sw / 2, cy - sh / 2, sw, sh)

    def _image_bounds(self) -> QRectF:
        """Full image area in image pixel coordinates."""
        if not self._pixmap or self._pixmap.isNull():
            return QRectF()
        return QRectF(0, 0, self._pixmap.width(), self._pixmap.height())

    def _crop_screen_rect(self) -> QRectF:
        """Maps the crop rect (image coords) onto current screen coords."""
        if self._crop_rect.isEmpty():
            return QRectF()
        tl = self._image_to_screen_coords(self._crop_rect.topLeft())
        br = self._image_to_screen_coords(self._crop_rect.bottomRight())
        return QRectF(tl, br).normalized()

    def _screen_to_image_coords(self, pt: QPointF) -> QPointF:
        r = self._get_image_screen_rect()
        if r.width() <= 0 or r.height() <= 0:
            return QPointF()
        scale = self._pixmap.width() / r.width()
        return QPointF((pt.x() - r.x()) * scale, (pt.y() - r.y()) * scale)

    def _image_to_screen_coords(self, pt: QPointF) -> QPointF:
        r = self._get_image_screen_rect()
        if not self._pixmap or self._pixmap.width() <= 0:
            return QPointF()
        scale = r.width() / self._pixmap.width()
        return QPointF(r.x() + pt.x() * scale, r.y() + pt.y() * scale)

    def _apply_zoom_at(self, new_zoom: float, pivot: QPointF):
        clamped = max(self._min_zoom, min(self._max_zoom, new_zoom))
        if abs(clamped - self._zoom) < 0.0001:
            return

        # Zoom centered at pivot point
        old_center = QPointF(self.width() / 2, self.height() / 2) + self._pan_offset
        factor = clamped / self._zoom
        self._pan_offset = (old_center - pivot) * factor + pivot - QPointF(self.width() / 2, self.height() / 2)
        self._zoom = clamped
        self._fit_mode = False
        self._clamp_pan_offset()
        self.zoom_changed.emit(self._zoom)
        self.update()

    def _can_pan(self) -> bool:
        """Returns True when the scaled image exceeds the viewport in at least
        one dimension, so panning is meaningful in that direction."""
        if not self._pixmap or self._pixmap.isNull():
            return False
        sw = self._pixmap.width() * self._zoom
        sh = self._pixmap.height() * self._zoom
        return sw > self.width() or sh > self.height()

    def _clamp_pan_offset(self):
        """Clamps the pan offset so the image never overscrolls past its own
        edges. When the scaled image fits inside the viewport in a dimension,
        the offset for that dimension is forced to zero (centered, no pan)."""
        if not self._pixmap or self._pixmap.isNull():
            self._pan_offset = QPointF(0, 0)
            return
        sw = self._pixmap.width() * self._zoom
        sh = self._pixmap.height() * self._zoom
        W = max(1, self.width())
        H = max(1, self.height())

        max_dx = max(0.0, (sw - W) / 2.0)
        max_dy = max(0.0, (sh - H) / 2.0)

        self._pan_offset.setX(min(max(self._pan_offset.x(), -max_dx), max_dx))
        self._pan_offset.setY(min(max(self._pan_offset.y(), -max_dy), max_dy))

    # -------------------------------------------------------------
    # Painting
    # -------------------------------------------------------------

    def paintEvent(self, event: QPaintEvent):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        # Background
        painter.fillRect(self.rect(), QColor("#090d14"))

        # Draw checkerboard pattern if image has transparency
        img_rect = self._get_image_screen_rect()
        if self._pixmap and not self._pixmap.isNull():
            if self._pixmap.hasAlpha():
                self._draw_checkerboard(painter, img_rect)

            # Draw image
            painter.drawPixmap(img_rect.toRect(), self._pixmap)

            # Subtle outline around image
            painter.setPen(QColor(255, 255, 255, 25))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(img_rect)

        # Draw overlays according to mode
        if self._mode == self.MODE_CROP:
            self._draw_crop_overlay(painter)
        elif self._mode == self.MODE_MARKUP:
            self._draw_active_markup_preview(painter)

        # Draw floating navigation arrows
        if self._mode == self.MODE_VIEW and self._nav_arrows_visible:
            self._draw_floating_nav_arrows(painter)

        painter.end()

    def _draw_checkerboard(self, painter: QPainter, rect: QRectF):
        painter.save()
        painter.setClipRect(rect)
        grid_size = 12
        c1 = QColor("#1e293b")
        c2 = QColor("#0f172a")
        start_x = int(rect.x())
        start_y = int(rect.y())
        end_x = int(rect.right())
        end_y = int(rect.bottom())

        for y in range(start_y, end_y, grid_size):
            for x in range(start_x, end_x, grid_size):
                color = c1 if ((x // grid_size) + (y // grid_size)) % 2 == 0 else c2
                painter.fillRect(x, y, grid_size, grid_size, color)
        painter.restore()

    def _draw_floating_nav_arrows(self, painter: QPainter):
        """Draws frosted glass floating arrow buttons on left and right hover zones."""
        h = self.height()
        btn_size = 46
        margin = 18

        # Left arrow
        left_rect = QRectF(margin, (h - btn_size) / 2, btn_size, btn_size)
        bg_left = QColor(15, 23, 42, 190) if self._hover_prev else QColor(15, 23, 42, 90)
        border_left = QColor(255, 255, 255, 120) if self._hover_prev else QColor(255, 255, 255, 30)

        painter.setPen(QPen(border_left, 1.5))
        painter.setBrush(QBrush(bg_left))
        painter.drawRoundedRect(left_rect, btn_size / 2, btn_size / 2)

        icon_color = "#ffffff" if self._hover_prev else "#cbd5e1"
        icon_pm = SvgIconHelper.pixmap("chevron_left", icon_color, 20)
        painter.drawPixmap(int(left_rect.x() + (btn_size - 20) / 2), int(left_rect.y() + (btn_size - 20) / 2), icon_pm)

        # Right arrow
        right_rect = QRectF(self.width() - margin - btn_size, (h - btn_size) / 2, btn_size, btn_size)
        bg_right = QColor(15, 23, 42, 190) if self._hover_next else QColor(15, 23, 42, 90)
        border_right = QColor(255, 255, 255, 120) if self._hover_next else QColor(255, 255, 255, 30)

        painter.setPen(QPen(border_right, 1.5))
        painter.setBrush(QBrush(bg_right))
        painter.drawRoundedRect(right_rect, btn_size / 2, btn_size / 2)

        icon_color = "#ffffff" if self._hover_next else "#cbd5e1"
        icon_pm = SvgIconHelper.pixmap("chevron_right", icon_color, 20)
        painter.drawPixmap(int(right_rect.x() + (btn_size - 20) / 2), int(right_rect.y() + (btn_size - 20) / 2), icon_pm)

    def _draw_crop_overlay(self, painter: QPainter):
        """Draws dark backdrop, crop box, rule of thirds grid, and resize handles."""
        if self._crop_rect.isEmpty():
            return

        # Dim background outside crop box
        mask_color = QColor(0, 0, 0, 160)
        full_rect = self.rect()
        cr = self._crop_screen_rect()

        painter.fillRect(QRectF(0, 0, full_rect.width(), cr.y()), mask_color)
        painter.fillRect(QRectF(0, cr.bottom(), full_rect.width(), full_rect.height() - cr.bottom()), mask_color)
        painter.fillRect(QRectF(0, cr.y(), cr.x(), cr.height()), mask_color)
        painter.fillRect(QRectF(cr.right(), cr.y(), full_rect.width() - cr.right(), cr.height()), mask_color)

        # Border
        painter.setPen(QPen(QColor("#38bdf8"), 1.8))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(cr)

        # Rule of thirds grid lines
        painter.setPen(QPen(QColor(255, 255, 255, 70), 1.0, Qt.DashLine))
        x1 = cr.x() + cr.width() / 3
        x2 = cr.x() + 2 * cr.width() / 3
        y1 = cr.y() + cr.height() / 3
        y2 = cr.y() + 2 * cr.height() / 3

        painter.drawLine(QPointF(x1, cr.y()), QPointF(x1, cr.bottom()))
        painter.drawLine(QPointF(x2, cr.y()), QPointF(x2, cr.bottom()))
        painter.drawLine(QPointF(cr.x(), y1), QPointF(cr.right(), y1))
        painter.drawLine(QPointF(cr.x(), y2), QPointF(cr.right(), y2))

        # Corner and edge handles
        handles = self._get_crop_handles()
        painter.setPen(QPen(QColor("#0284c7"), 1.5))
        painter.setBrush(QBrush(QColor("#ffffff")))
        for h_name, h_rect in handles.items():
            painter.drawRoundedRect(h_rect, 2, 2)

    def _draw_active_markup_preview(self, painter: QPainter):
        """Draws the in-progress markup being created by current mouse drag."""
        color = QColor(self._markup_color)
        if self._active_markup_tool == "pen" and len(self._current_stroke_points) >= 2:
            pen = QPen(color, self._markup_width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            for i in range(len(self._current_stroke_points) - 1):
                p1 = self._image_to_screen_coords(self._current_stroke_points[i])
                p2 = self._image_to_screen_coords(self._current_stroke_points[i + 1])
                painter.drawLine(p1, p2)

        elif self._active_markup_tool == "highlighter" and len(self._current_stroke_points) >= 2:
            color.setAlpha(110)
            pen = QPen(color, self._markup_width * 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            for i in range(len(self._current_stroke_points) - 1):
                p1 = self._image_to_screen_coords(self._current_stroke_points[i])
                p2 = self._image_to_screen_coords(self._current_stroke_points[i + 1])
                painter.drawLine(p1, p2)

        elif self._shape_start and self._current_stroke_points:
            p_start = self._image_to_screen_coords(self._shape_start)
            p_end = self._image_to_screen_coords(self._current_stroke_points[-1])
            rect = QRectF(p_start, p_end).normalized()
            pen = QPen(color, self._markup_width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)

            if self._active_markup_tool == "rect":
                painter.drawRoundedRect(rect, 4, 4)
            elif self._active_markup_tool == "circle":
                painter.drawEllipse(rect)
            elif self._active_markup_tool == "arrow":
                painter.drawLine(p_start, p_end)
                dx = p_end.x() - p_start.x()
                dy = p_end.y() - p_start.y()
                angle = math.atan2(dy, dx)
                head_len = max(14.0, self._markup_width * 3.5)
                a1 = p_end - QPointF(head_len * math.cos(angle - math.pi / 6), head_len * math.sin(angle - math.pi / 6))
                a2 = p_end - QPointF(head_len * math.cos(angle + math.pi / 6), head_len * math.sin(angle + math.pi / 6))
                painter.setBrush(QBrush(color))
                painter.drawPolygon([p_end, a1, a2])

    # -------------------------------------------------------------
    # Mouse & Keyboard Event Handlers
    # -------------------------------------------------------------

    def resizeEvent(self, event):
        """Refits the image to the canvas when the window is resized.

        Only applies when the canvas is in fit-to-window mode (the default).
        Manual zoom (Ctrl++, wheel, zoom_100) switches fit mode off so the
        user's chosen scale is preserved across resizes.
        """
        super().resizeEvent(event)
        if self._fit_mode and self._pixmap and not self._pixmap.isNull():
            self.zoom_to_fit()
        self._clamp_pan_offset()

    def wheelEvent(self, event: QWheelEvent):
        # Zoom with wheel
        delta = event.angleDelta().y()
        if delta != 0:
            factor = 1.15 if delta > 0 else 1 / 1.15
            pivot = event.position() if hasattr(event, "position") else event.pos()
            self._apply_zoom_at(self._zoom * factor, pivot)
            event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        pos = event.position() if hasattr(event, "position") else event.pos()

        # Check navigation arrow clicks
        if self._mode == self.MODE_VIEW and self._nav_arrows_visible and event.button() == Qt.LeftButton:
            btn_size = 46
            margin = 18
            left_rect = QRectF(margin, (self.height() - btn_size) / 2, btn_size, btn_size)
            right_rect = QRectF(self.width() - margin - btn_size, (self.height() - btn_size) / 2, btn_size, btn_size)
            if left_rect.contains(pos):
                self.request_prev.emit()
                event.accept()
                return
            elif right_rect.contains(pos):
                self.request_next.emit()
                event.accept()
                return

        if self._mode == self.MODE_VIEW:
            # Panning
            if event.button() in (Qt.LeftButton, Qt.MiddleButton):
                if not self._can_pan():
                    event.accept()
                    return
                self._is_panning = True
                self._pan_start = pos
                self.setCursor(Qt.ClosedHandCursor)
                event.accept()

        elif self._mode == self.MODE_CROP:
            if event.button() == Qt.LeftButton:
                img_pos = self._screen_to_image_coords(pos)
                handle = self._hit_test_crop_handle(pos)
                if handle:
                    self._crop_drag_handle = handle
                    self._crop_start_point = img_pos
                elif self._crop_screen_rect().contains(pos):
                    # Dragging inside the box moves it
                    self._crop_drag_handle = "move"
                    self._crop_start_point = img_pos
                else:
                    # New crop box drawn from scratch
                    self._crop_drag_handle = "br"
                    self._crop_rect = QRectF(img_pos, img_pos)
                    self._crop_start_point = img_pos
                event.accept()

        elif self._mode == self.MODE_MARKUP:
            if event.button() == Qt.LeftButton:
                img_pos = self._screen_to_image_coords(pos)
                if self._active_markup_tool == "eraser":
                    self._eraser_start = img_pos
                else:
                    self._shape_start = img_pos
                    self._current_stroke_points = [img_pos]
                event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position() if hasattr(event, "position") else event.pos()

        # Update hover for nav buttons
        if self._mode == self.MODE_VIEW and self._nav_arrows_visible:
            btn_size = 46
            margin = 18
            left_rect = QRectF(margin, (self.height() - btn_size) / 2, btn_size, btn_size)
            right_rect = QRectF(self.width() - margin - btn_size, (self.height() - btn_size) / 2, btn_size, btn_size)
            new_prev = left_rect.contains(pos)
            new_next = right_rect.contains(pos)
            if new_prev != self._hover_prev or new_next != self._hover_next:
                self._hover_prev = new_prev
                self._hover_next = new_next
                self.update()

        # Handle panning
        if self._is_panning and self._mode == self.MODE_VIEW:
            delta = pos - self._pan_start
            self._pan_offset += delta
            self._pan_start = pos
            self._clamp_pan_offset()
            self.update()
            event.accept()
            return

        # Handle crop resizing
        if self._mode == self.MODE_CROP:
            if self._crop_drag_handle:
                self._update_crop_handle_drag(pos)
                self.update()
            else:
                # Update cursor
                handle = self._hit_test_crop_handle(pos)
                if handle in ("tl", "br"):
                    self.setCursor(Qt.SizeFDiagCursor)
                elif handle in ("tr", "bl"):
                    self.setCursor(Qt.SizeBDiagCursor)
                elif handle in ("t", "b"):
                    self.setCursor(Qt.SizeVerCursor)
                elif handle in ("l", "r"):
                    self.setCursor(Qt.SizeHorCursor)
                elif self._crop_screen_rect().contains(pos):
                    self.setCursor(Qt.SizeAllCursor)
                else:
                    self.setCursor(Qt.CrossCursor)

        # Handle markup drawing
        elif self._mode == self.MODE_MARKUP:
            if self._active_markup_tool == "eraser":
                self.setCursor(Qt.CrossCursor)
                if event.buttons() & Qt.LeftButton:
                    img_pos = self._screen_to_image_coords(pos)
                    if hasattr(self, "_eraser_start") and self._eraser_start is not None:
                        delta = math.hypot(img_pos.x() - self._eraser_start.x(), img_pos.y() - self._eraser_start.y())
                        if delta >= 4.0:
                            self.markup_removed_at.emit(img_pos)
                            self._eraser_start = img_pos
                        self.update()
            else:
                self.setCursor(Qt.CrossCursor)
                if event.buttons() & Qt.LeftButton:
                    img_pos = self._screen_to_image_coords(pos)
                    self._current_stroke_points.append(img_pos)
                    self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._is_panning:
            self._is_panning = False
            self.setCursor(Qt.ArrowCursor)
            event.accept()

        if self._mode == self.MODE_CROP:
            self._crop_drag_handle = None
            self._crop_rect = self._crop_rect.normalized()
            event.accept()

        if self._mode == self.MODE_MARKUP and event.button() == Qt.LeftButton:
            if self._active_markup_tool == "eraser":
                self._eraser_start = None
            else:
                if self._current_stroke_points:
                    self._commit_current_markup()
                self._current_stroke_points = []
                self._shape_start = None
            self.update()
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self._mode == self.MODE_VIEW:
            # Toggle between Fit and 100%
            if abs(self._zoom - 1.0) < 0.05:
                self.zoom_to_fit()
            else:
                self.zoom_100()
            self.double_clicked.emit()
            event.accept()

    # -------------------------------------------------------------
    # Crop Logic & Handles
    # -------------------------------------------------------------

    def _init_crop_rect(self):
        img = self._image_bounds()
        if img.isEmpty():
            self._crop_rect = QRectF()
            return
        # Initial crop box is 80% centered on image (image pixel coords)
        pad_x = img.width() * 0.1
        pad_y = img.height() * 0.1
        self._crop_rect = QRectF(pad_x, pad_y, img.width() - 2 * pad_x, img.height() - 2 * pad_y)
        if self._crop_aspect_ratio:
            self._apply_aspect_ratio_to_crop()

    def _apply_aspect_ratio_to_crop(self):
        if not self._crop_aspect_ratio or self._crop_rect.isEmpty():
            return
        img = self._image_bounds()
        ratio = self._crop_aspect_ratio
        cx = self._crop_rect.center().x()
        cy = self._crop_rect.center().y()
        w = self._crop_rect.width()
        h = w / ratio
        if h > img.height():
            h = img.height()
            w = h * ratio
        if w > img.width():
            w = img.width()
            h = w / ratio
        # Keep centered but fully inside the image
        x = min(max(cx - w / 2, img.left()), img.right() - w)
        y = min(max(cy - h / 2, img.top()), img.bottom() - h)
        self._crop_rect = QRectF(x, y, w, h)

    def _get_crop_handles(self) -> dict:
        r = self._crop_screen_rect()
        s = 10.0
        return {
            "tl": QRectF(r.left() - s / 2, r.top() - s / 2, s, s),
            "tr": QRectF(r.right() - s / 2, r.top() - s / 2, s, s),
            "bl": QRectF(r.left() - s / 2, r.bottom() - s / 2, s, s),
            "br": QRectF(r.right() - s / 2, r.bottom() - s / 2, s, s),
            "t":  QRectF(r.center().x() - s / 2, r.top() - s / 2, s, s),
            "b":  QRectF(r.center().x() - s / 2, r.bottom() - s / 2, s, s),
            "l":  QRectF(r.left() - s / 2, r.center().y() - s / 2, s, s),
            "r":  QRectF(r.right() - s / 2, r.center().y() - s / 2, s, s),
        }

    def _hit_test_crop_handle(self, pt: QPointF) -> Optional[str]:
        handles = self._get_crop_handles()
        for name, rect in handles.items():
            # expand hit rect slightly for touch/mouse ease
            expanded = rect.adjusted(-4, -4, 4, 4)
            if expanded.contains(pt):
                return name
        return None

    def _update_crop_handle_drag(self, pos: QPointF):
        """Applies the active crop drag. `pos` is in widget (screen) coords;
        all crop math runs in image pixel coords so the box stays glued to
        the image regardless of zoom/pan/canvas size."""
        if not self._pixmap or self._pixmap.isNull():
            return
        h = self._crop_drag_handle
        r = self._crop_rect
        img = self._image_bounds()
        img_pos = self._screen_to_image_coords(pos)

        if h == "move":
            delta = img_pos - self._crop_start_point
            r.translate(delta)
            # Clamp inside the image, edge-riding instead of rejecting
            if r.width() <= img.width():
                if r.left() < img.left():
                    r.moveLeft(img.left())
                elif r.right() > img.right():
                    r.moveRight(img.right())
            if r.height() <= img.height():
                if r.top() < img.top():
                    r.moveTop(img.top())
                elif r.bottom() > img.bottom():
                    r.moveBottom(img.bottom())
            self._crop_start_point = img_pos

        else:
            # Resizing by handles (clamped to image bounds)
            clamped_x = max(img.left(), min(img.right(), img_pos.x()))
            clamped_y = max(img.top(), min(img.bottom(), img_pos.y()))

            if "l" in h:
                r.setLeft(clamped_x)
            if "r" in h:
                r.setRight(clamped_x)
            if "t" in h:
                r.setTop(clamped_y)
            if "b" in h:
                r.setBottom(clamped_y)

            if self._crop_aspect_ratio:
                # Maintain aspect ratio
                ratio = self._crop_aspect_ratio
                w = abs(r.width())
                target_h = w / ratio
                if "t" in h:
                    r.setTop(r.bottom() - target_h)
                else:
                    r.setBottom(r.top() + target_h)

        self._crop_rect = r

    def _commit_current_markup(self):
        """Builds a MarkupItem and emits it via markup_created signal."""
        tool = self._active_markup_tool
        if tool in ("pen", "highlighter"):
            item_type = "highlight" if tool == "highlighter" else "stroke"
            item = MarkupItem(item_type, {
                "points": list(self._current_stroke_points),
                "color": self._markup_color,
                "width": self._markup_width,
            })
            self.markup_created.emit(item)

        elif tool in ("rect", "circle"):
            if self._shape_start and len(self._current_stroke_points) >= 1:
                r = QRectF(self._shape_start, self._current_stroke_points[-1]).normalized()
                item = MarkupItem(tool, {
                    "rect": r.toRect(),
                    "color": self._markup_color,
                    "width": self._markup_width,
                    "fill": self._markup_fill,
                })
                self.markup_created.emit(item)

        elif tool == "arrow":
            if self._shape_start and len(self._current_stroke_points) >= 1:
                item = MarkupItem("arrow", {
                    "start": self._shape_start,
                    "end": self._current_stroke_points[-1],
                    "color": self._markup_color,
                    "width": self._markup_width,
                })
                self.markup_created.emit(item)
