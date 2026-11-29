# -*- coding: utf-8 -*-
"""
High-Performance Image Engine
Non-destructive image editing pipeline, pixel LUT color transforms,
filters, crop/resize/rotate transforms, markup rendering, and undo/redo history.
"""

import math
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from PySide6.QtCore import QObject, Signal, QRect, QRectF, QPointF, QSize, Qt
from PySide6.QtGui import (
    QImage, QPixmap, QPainter, QColor, QTransform, QPen, QBrush, QFont
)


class MarkupItem:
    """Represents an annotation item (pen stroke, shape, text, arrow)."""
    def __init__(self, item_type: str, data: Dict[str, Any]):
        self.type = item_type  # 'stroke', 'arrow', 'rect', 'circle', 'text', 'highlight'
        self.data = data


class ImageEngine(QObject):
    image_changed = Signal(QPixmap)      # Emits current display pixmap
    history_changed = Signal(bool, bool) # can_undo, can_redo
    file_saved = Signal(Path)

    FILTER_PRESETS = [
        "none", "grayscale", "sepia", "vivid",
        "warm", "cool", "vintage", "high_contrast", "invert"
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.filepath: Optional[Path] = None
        self._original_image: Optional[QImage] = None
        self._base_image: Optional[QImage] = None       # After crops / transforms
        self._display_pixmap: Optional[QPixmap] = None
        self._is_modified: bool = False

        # Adjustment parameters (-100 to 100, default 0)
        self.adjustments: Dict[str, Any] = {
            "brightness": 0,
            "contrast": 0,
            "saturation": 0,
            "exposure": 0,
            "warmth": 0,
            "tint": 0,
            "filter": "none",
        }

        # Annotations / markups
        self.markups: List[MarkupItem] = []

        # Undo / Redo history
        self._undo_stack: List[Dict[str, Any]] = []
        self._redo_stack: List[Dict[str, Any]] = []
        self._max_history = 20

    @property
    def has_image(self) -> bool:
        return self._base_image is not None and not self._base_image.isNull()

    @property
    def is_modified(self) -> bool:
        return self._is_modified

    @property
    def width(self) -> int:
        return self._base_image.width() if self.has_image else 0

    @property
    def height(self) -> int:
        return self._base_image.height() if self.has_image else 0

    @property
    def display_pixmap(self) -> Optional[QPixmap]:
        return self._display_pixmap

    def load_file(self, filepath: Path) -> bool:
        """Loads an image from disk and resets pipeline."""
        p = Path(filepath).resolve()
        if not p.exists() or not p.is_file():
            return False

        qimg = QImage(str(p))
        if qimg.isNull():
            return False

        # Convert to standard 32-bit ARGB for fast manipulation
        if qimg.format() != QImage.Format_ARGB32_Premultiplied:
            qimg = qimg.convertToFormat(QImage.Format_ARGB32_Premultiplied)

        self.filepath = p
        self._original_image = qimg
        self._base_image = qimg.copy()
        self._reset_adjustments()
        self.markups.clear()
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._is_modified = False

        self._render_display_pipeline()
        self._notify_history()
        return True

    def _reset_adjustments(self):
        self.adjustments = {
            "brightness": 0,
            "contrast": 0,
            "saturation": 0,
            "exposure": 0,
            "warmth": 0,
            "tint": 0,
            "filter": "none",
        }

    def _save_snapshot(self):
        """Pushes current state to undo stack."""
        if not self.has_image:
            return
        snapshot = {
            "base_image": self._base_image.copy(),
            "adjustments": dict(self.adjustments),
            "markups": list(self.markups),
        }
        self._undo_stack.append(snapshot)
        if len(self._undo_stack) > self._max_history:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._is_modified = True
        self._notify_history()

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        # Save current to redo stack
        current = {
            "base_image": self._base_image.copy(),
            "adjustments": dict(self.adjustments),
            "markups": list(self.markups),
        }
        self._redo_stack.append(current)

        state = self._undo_stack.pop()
        self._base_image = state["base_image"]
        self.adjustments = dict(state["adjustments"])
        self.markups = list(state["markups"])

        self._render_display_pipeline()
        self._notify_history()
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        current = {
            "base_image": self._base_image.copy(),
            "adjustments": dict(self.adjustments),
            "markups": list(self.markups),
        }
        self._undo_stack.append(current)

        state = self._redo_stack.pop()
        self._base_image = state["base_image"]
        self.adjustments = dict(state["adjustments"])
        self.markups = list(state["markups"])

        self._render_display_pipeline()
        self._notify_history()
        return True

    def revert_to_original(self):
        """Reverts all edits back to pristine disk file state."""
        if self._original_image is not None and not self._original_image.isNull():
            self._save_snapshot()
            self._base_image = self._original_image.copy()
            self._reset_adjustments()
            self.markups.clear()
            self._is_modified = False
            self._render_display_pipeline()
            self._notify_history()

    def _notify_history(self):
        self.history_changed.emit(len(self._undo_stack) > 0, len(self._redo_stack) > 0)

    # -------------------------------------------------------------
    # Geometry Transforms (Rotate, Flip, Crop, Resize, Straighten)
    # -------------------------------------------------------------

    def rotate_90(self, clockwise: bool = True):
        if not self.has_image:
            return
        self._save_snapshot()
        angle = 90 if clockwise else -90
        transform = QTransform().rotate(angle)
        self._base_image = self._base_image.transformed(transform, Qt.SmoothTransformation)
        self._render_display_pipeline()

    def flip(self, horizontal: bool = True):
        if not self.has_image:
            return
        self._save_snapshot()
        transform = QTransform().scale(-1 if horizontal else 1, 1 if horizontal else -1)
        self._base_image = self._base_image.transformed(transform)
        self._render_display_pipeline()

    def straighten(self, degrees: float):
        """Rotates image by arbitrary degree and crops to preserve bounds."""
        if not self.has_image or abs(degrees) < 0.01:
            return
        self._save_snapshot()
        transform = QTransform().rotate(degrees)
        rotated = self._base_image.transformed(transform, Qt.SmoothTransformation)

        # Calculate largest internal inscribed rect to avoid black corners
        w, h = self._base_image.width(), self._base_image.height()
        rad = math.radians(abs(degrees))
        sin_a = math.sin(rad)
        cos_a = math.cos(rad)

        # Inscribed bounding box formula
        crop_w = int(w * cos_a - h * sin_a) if w * cos_a > h * sin_a else int(w / (cos_a + sin_a * (w / h)))
        crop_h = int(h * cos_a - w * sin_a) if h * cos_a > w * sin_a else int(h / (cos_a + sin_a * (h / w)))
        crop_w = max(10, min(rotated.width(), crop_w))
        crop_h = max(10, min(rotated.height(), crop_h))

        cx = rotated.width() // 2
        cy = rotated.height() // 2
        crop_rect = QRect(cx - crop_w // 2, cy - crop_h // 2, crop_w, crop_h)

        self._base_image = rotated.copy(crop_rect)
        self._render_display_pipeline()

    def crop(self, rect: QRect):
        if not self.has_image or rect.isEmpty():
            return
        self._save_snapshot()
        # Bound within image
        bounded = rect.intersected(self._base_image.rect())
        if not bounded.isEmpty() and bounded.width() > 4 and bounded.height() > 4:
            self._base_image = self._base_image.copy(bounded)
            self._render_display_pipeline()

    def resize_image(self, width: int, height: int, keep_aspect: bool = True):
        if not self.has_image or width <= 0 or height <= 0:
            return
        self._save_snapshot()
        mode = Qt.KeepAspectRatio if keep_aspect else Qt.IgnoreAspectRatio
        self._base_image = self._base_image.scaled(width, height, mode, Qt.SmoothTransformation)
        self._render_display_pipeline()

    # -------------------------------------------------------------
    # Adjustments & Filters
    # -------------------------------------------------------------

    def set_adjustment(self, key: str, value: Any, commit_history: bool = False):
        if key in self.adjustments and self.adjustments[key] != value:
            if commit_history:
                self._save_snapshot()
            self.adjustments[key] = value
            self._is_modified = True
            self._render_display_pipeline()

    def set_filter(self, filter_name: str, commit_history: bool = True):
        if filter_name in self.FILTER_PRESETS:
            if commit_history:
                self._save_snapshot()
            self.adjustments["filter"] = filter_name
            self._is_modified = True
            self._render_display_pipeline()

    def add_markup(self, item: MarkupItem):
        self._save_snapshot()
        self.markups.append(item)
        self._is_modified = True
        self._render_display_pipeline()

    def remove_markup_at(self, img_pos: QPointF) -> bool:
        """Silgi: verilen konumda en üstteki markupu siler. Başarılıysa True döner."""
        if not self.markups:
            return False
        # Markupları ters sırada kontrol et (en üstteki önce)
        for i in range(len(self.markups) - 1, -1, -1):
            item = self.markups[i]
            if self._markup_contains_point(item, img_pos):
                self._save_snapshot()
                self.markups.pop(i)
                self._is_modified = True
                self._render_display_pipeline()
                return True
        return False

    def _markup_contains_point(self, item: MarkupItem, pt: QPointF) -> bool:
        """Belirtilen noktanın markup içinde olup olmadığını kontrol eder."""
        tol = 8.0  # tolerans piksel
        if item.type in ("stroke", "highlight", "arrow"):
            points = item.data.get("points", [])
            if item.type == "arrow":
                points = [item.data.get("start", QPointF()), item.data.get("end", QPointF())]
            for i in range(len(points) - 1):
                p1, p2 = points[i], points[i + 1]
                # Nokta-cizgi mesafesi
                dx = p2.x() - p1.x()
                dy = p2.y() - p1.y()
                if dx == 0 and dy == 0:
                    dist = math.hypot(pt.x() - p1.x(), pt.y() - p1.y())
                else:
                    t = max(0, min(1, ((pt.x() - p1.x()) * dx + (pt.y() - p1.y()) * dy) / (dx * dx + dy * dy)))
                    proj_x = p1.x() + t * dx
                    proj_y = p1.y() + t * dy
                    dist = math.hypot(pt.x() - proj_x, pt.y() - proj_y)
                if dist <= tol:
                    return True
        elif item.type in ("rect", "circle"):
            rect = item.data.get("rect", QRect())
            r = QRectF(rect).adjusted(-tol, -tol, tol, tol)
            if r.contains(pt):
                return True
        elif item.type == "text":
            pos = item.data.get("pos", QPointF())
            r = QRectF(pos.x() - tol, pos.y() - tol, 100 + 2 * tol, 30 + 2 * tol)
            if r.contains(pt):
                return True
        return False

    # -------------------------------------------------------------
    # Rendering Pipeline (Fast LUT & Pixel Transform)
    # -------------------------------------------------------------

    def _render_display_pipeline(self):
        """Applies adjustments, filter, and markups to base image and emits display pixmap."""
        if not self.has_image:
            self._display_pixmap = None
            self.image_changed.emit(QPixmap())
            return

        # Check if color adjustments or filters are needed
        needs_color_transform = (
            self.adjustments["brightness"] != 0 or
            self.adjustments["contrast"] != 0 or
            self.adjustments["saturation"] != 0 or
            self.adjustments["exposure"] != 0 or
            self.adjustments["warmth"] != 0 or
            self.adjustments["tint"] != 0 or
            self.adjustments["filter"] != "none"
        )

        if needs_color_transform:
            processed = self._apply_color_pipeline(self._base_image)
        else:
            processed = self._base_image.copy()

        # Render markups over image if any
        if self.markups:
            painter = QPainter(processed)
            painter.setRenderHint(QPainter.Antialiasing, True)
            self._draw_markups(painter)
            painter.end()

        self._display_pixmap = QPixmap.fromImage(processed)
        self.image_changed.emit(self._display_pixmap)

    def _apply_color_pipeline(self, src: QImage) -> QImage:
        """Processes RGB pixels using fast mathematical LUT and color matrices."""
        dst = src.convertToFormat(QImage.Format_ARGB32)
        w, h = dst.width(), dst.height()

        # Build 256-value Look-Up-Table (LUT) for Luminance / Contrast / Exposure
        lut = [0] * 256
        b_val = self.adjustments["brightness"]       # -100 to 100
        c_val = self.adjustments["contrast"]         # -100 to 100
        exp_val = self.adjustments["exposure"]       # -100 to 100

        # Contrast multiplier
        contrast_factor = (259 * (c_val + 255)) / (255 * (259 - c_val)) if c_val < 259 else 1.0
        exposure_factor = math.pow(2.0, exp_val / 50.0)

        for i in range(256):
            # Apply exposure
            v = i * exposure_factor
            # Apply brightness
            v += (b_val * 2.55)
            # Apply contrast
            v = contrast_factor * (v - 128) + 128
            lut[i] = max(0, min(255, int(v)))

        sat_val = (self.adjustments["saturation"] + 100) / 100.0  # 0.0 to 2.0
        warmth = self.adjustments["warmth"]  # -100 (cool/blue) to +100 (warm/red)
        tint = self.adjustments["tint"]      # -100 (green) to +100 (magenta)
        flt = self.adjustments["filter"]

        # Fast scanline pixel manipulation
        ptr = dst.bits()
        # Scanlines count * stride
        bytes_per_line = dst.bytesPerLine()

        for y in range(h):
            line = ptr[y * bytes_per_line : (y + 1) * bytes_per_line]
            for x in range(w):
                offset = x * 4
                b = lut[line[offset]]
                g = lut[line[offset + 1]]
                r = lut[line[offset + 2]]

                # Warmth & Tint balance
                if warmth != 0:
                    r = max(0, min(255, int(r + warmth * 0.4)))
                    b = max(0, min(255, int(b - warmth * 0.4)))
                if tint != 0:
                    g = max(0, min(255, int(g - tint * 0.3)))
                    r = max(0, min(255, int(r + tint * 0.2)))
                    b = max(0, min(255, int(b + tint * 0.2)))

                # Saturation adjustment
                if sat_val != 1.0:
                    gray = int(0.299 * r + 0.587 * g + 0.114 * b)
                    r = max(0, min(255, int(gray + (r - gray) * sat_val)))
                    g = max(0, min(255, int(gray + (g - gray) * sat_val)))
                    b = max(0, min(255, int(gray + (b - gray) * sat_val)))

                # Presets
                if flt == "grayscale":
                    gray = int(0.299 * r + 0.587 * g + 0.114 * b)
                    r = g = b = gray
                elif flt == "sepia":
                    tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                    tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                    tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                    r = min(255, tr)
                    g = min(255, tg)
                    b = min(255, tb)
                elif flt == "vivid":
                    gray = int(0.299 * r + 0.587 * g + 0.114 * b)
                    r = min(255, max(0, int(gray + (r - gray) * 1.4 + 10)))
                    g = min(255, max(0, int(gray + (g - gray) * 1.4 + 5)))
                    b = min(255, max(0, int(gray + (b - gray) * 1.4)))
                elif flt == "warm":
                    r = min(255, int(r * 1.15))
                    b = max(0, int(b * 0.85))
                elif flt == "cool":
                    r = max(0, int(r * 0.85))
                    b = min(255, int(b * 1.2))
                elif flt == "vintage":
                    r = min(255, int(r * 1.1 + 15))
                    g = int(g * 0.95)
                    b = max(0, int(b * 0.85 - 10))
                elif flt == "high_contrast":
                    gray = (r + g + b) // 3
                    factor = 1.6
                    r = min(255, max(0, int(factor * (r - 128) + 128)))
                    g = min(255, max(0, int(factor * (g - 128) + 128)))
                    b = min(255, max(0, int(factor * (b - 128) + 128)))
                elif flt == "invert":
                    r = 255 - r
                    g = 255 - g
                    b = 255 - b

                line[offset] = b
                line[offset + 1] = g
                line[offset + 2] = r

        return dst

    def _draw_markups(self, painter: QPainter):
        """Draws all user markups onto the destination canvas."""
        for item in self.markups:
            if item.type == "stroke":
                points = item.data.get("points", [])
                color = QColor(item.data.get("color", "#ef4444"))
                width = item.data.get("width", 4)
                if len(points) >= 2:
                    pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                    painter.setPen(pen)
                    for i in range(len(points) - 1):
                        painter.drawLine(points[i], points[i + 1])

            elif item.type == "highlight":
                points = item.data.get("points", [])
                color = QColor(item.data.get("color", "#facc15"))
                color.setAlpha(110)
                width = item.data.get("width", 24)
                if len(points) >= 2:
                    pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                    painter.setPen(pen)
                    for i in range(len(points) - 1):
                        painter.drawLine(points[i], points[i + 1])

            elif item.type == "rect":
                rect = item.data.get("rect", QRect())
                color = QColor(item.data.get("color", "#ef4444"))
                width = item.data.get("width", 3)
                fill_color = item.data.get("fill", "transparent")
                pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(QBrush(QColor(fill_color)))
                painter.drawRoundedRect(rect, 4, 4)

            elif item.type == "circle":
                rect = item.data.get("rect", QRect())
                color = QColor(item.data.get("color", "#ef4444"))
                width = item.data.get("width", 3)
                fill_color = item.data.get("fill", "transparent")
                pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(QBrush(QColor(fill_color)))
                painter.drawEllipse(rect)

            elif item.type == "arrow":
                start = item.data.get("start", QPointF())
                end = item.data.get("end", QPointF())
                color = QColor(item.data.get("color", "#ef4444"))
                width = item.data.get("width", 4)
                pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                painter.setPen(pen)
                painter.drawLine(start, end)

                # Draw arrow head
                dx = end.x() - start.x()
                dy = end.y() - start.y()
                angle = math.atan2(dy, dx)
                head_len = max(16.0, width * 3.5)
                p1 = end - QPointF(head_len * math.cos(angle - math.pi / 6), head_len * math.sin(angle - math.pi / 6))
                p2 = end - QPointF(head_len * math.cos(angle + math.pi / 6), head_len * math.sin(angle + math.pi / 6))
                painter.setBrush(QBrush(color))
                painter.drawPolygon([end, p1, p2])

            elif item.type == "text":
                pos = item.data.get("pos", QPointF())
                text = item.data.get("text", "")
                color = QColor(item.data.get("color", "#ffffff"))
                size = item.data.get("font_size", 20)
                font = QFont("Inter, sans-serif", size, QFont.Bold)
                painter.setFont(font)
                painter.setPen(QColor(0, 0, 0, 160))
                painter.drawText(pos + QPointF(2, 2), text)
                painter.setPen(color)
                painter.drawText(pos, text)

    # -------------------------------------------------------------
    # Save & Export
    # -------------------------------------------------------------

    def save(self, filepath: Optional[Path] = None, quality: int = 95) -> bool:
        """Saves current processed image to disk."""
        target = filepath or self.filepath
        if not target or not self.has_image:
            return False

        # Apply full render to output QImage
        final_img = self._apply_color_pipeline(self._base_image)
        if self.markups:
            painter = QPainter(final_img)
            painter.setRenderHint(QPainter.Antialiasing, True)
            self._draw_markups(painter)
            painter.end()

        ext = target.suffix.lower().lstrip(".")
        format_map = {
            "jpg": "JPEG",
            "jpeg": "JPEG",
            "png": "PNG",
            "webp": "WEBP",
            "bmp": "BMP",
            "tiff": "TIFF",
            "tif": "TIFF",
        }
        fmt = format_map.get(ext, "PNG")

        success = final_img.save(str(target), fmt, quality)
        if success:
            self.filepath = target
            self._original_image = final_img.copy()
            self._base_image = final_img.copy()
            self._reset_adjustments()
            self.markups.clear()
            self._is_modified = False
            self._render_display_pipeline()
            self._notify_history()
            self.file_saved.emit(target)
        return success
