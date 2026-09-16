"""
Vitre Desktop Environment - Native Qt6 Widgets
Panel, Dock, Launcher, Wallpaper, Notification stack, OSD,
System Tray Flyout, Quick Settings Flyout, Calendar Flyout, Notification Center Flyout,
and Desktop Shortcuts Layer.

Synchronized with screenshots and .BackupWeb/src/vitre_shell/ui/index.html & css/style.css.
"""

import json
import sys
from pathlib import Path
from typing import Union, Optional, List, Dict, Any, Callable, Tuple
from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLineEdit, QMenu, QToolButton, QFrame, QSlider, QScrollArea, QApplication,
    QGraphicsOpacityEffect, QToolTip, QStackedWidget, QSizePolicy,
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QDateTime, QDate, QRect, QRectF, QPoint, QPointF,
    QEvent, QMimeData, Property, QEasingCurve, QPropertyAnimation, QFileSystemWatcher,
    QUrl,
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush, QAction, QDrag, QDragEnterEvent, QDragMoveEvent, QDragLeaveEvent, QDropEvent,
    QShortcut, QKeySequence, QGuiApplication, QKeyEvent,
)

from src.vitre_shell.i18n import _, get_language
from src.vitre_shell.qvitre.svgicons import SvgIconHelper, HAS_SVG
from src.vitre_shell.qvitre.scroll import enable_drag_scroll
from src.vitre_shell.qvitre.animation import WidgetAnimator
from src.vitre_shell.qvitre.slider import QVitreSlider
from src.vitre_shell.qvitre.dialog import QVitreDialog
from src.vitre_shell.core.blur import SharedBlurProvider, _generate_noise_pixmap


def _extract_drag_paths(mime: QMimeData) -> List[Path]:
    """Helper to safely extract existing Path list from QMimeData."""
    paths = []
    if mime.hasFormat("application/x-vitre-files"):
        try:
            raw = mime.data("application/x-vitre-files").data().decode("utf-8")
            paths = [Path(p) for p in json.loads(raw)]
        except Exception:
            pass
    elif mime.hasUrls():
        paths = [Path(u.toLocalFile()) for u in mime.urls() if u.toLocalFile()]
    elif mime.hasText():
        try:
            parsed = json.loads(mime.text())
            if isinstance(parsed, list):
                paths = [Path(p) for p in parsed]
            else:
                paths = [Path(mime.text())]
        except Exception:
            paths = [Path(mime.text())]
    return [p for p in paths if p.exists()]


# --------------------------------------------------------------------------- #
# Clickable Icon Label (Interactive Icon Button with Hand Cursor)
# --------------------------------------------------------------------------- #
class ClickableIconLabel(QLabel):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)


# --------------------------------------------------------------------------- #
# Frosted Glass Paint Utility
# --------------------------------------------------------------------------- #
def _rgba_to_qcolor(value: str, fallback: str = "#000000") -> QColor:
    """Safely parse an rgba()/rgb()/hex color string into a QColor.

    PySide6's QColor(string) is unreliable with rgba() floats (often yields an
    invalid/opaque color), so we parse alpha explicitly to avoid flat fills.
    """
    if value is None:
        return QColor(fallback)
    s = str(value).strip()
    if s.startswith("rgba("):
        parts = s[5:-1].split(",")
        if len(parts) == 4:
            try:
                r = int(float(parts[0]))
                g = int(float(parts[1]))
                b = int(float(parts[2]))
                a = float(parts[3])
                if a > 1.0:
                    a = a / 255.0
                return QColor(r, g, b, int(max(0.0, min(1.0, a)) * 255 + 0.5))
            except (ValueError, TypeError):
                pass
    if s.startswith("rgb("):
        parts = s[4:-1].split(",")
        if len(parts) == 3:
            try:
                return QColor(int(float(parts[0])), int(float(parts[1])), int(float(parts[2])))
            except (ValueError, TypeError):
                pass
    c = QColor(s)
    return c if c.isValid() else QColor(fallback)


def paint_frosted_glass(widget: QWidget, painter: QPainter, radius: float = 8.0):
    """Paints Windows 11-style frosted glass:
      1. Blurred wallpaper crop slice (disabled when blurEnabled=False)
      2. Noise grain overlay (obscures remaining wallpaper detail)
      3. Translucent tint overlay
      4. 1px specular highlight border
    When blurEnabled is False, only a solid opaque surface color is drawn.
    """
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    w_w = widget.width()
    w_h = widget.height()
    if w_w <= 0 or w_h <= 0:
        return

    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, w_w, w_h), radius, radius)
    painter.setClipPath(path)

    try:
        from src.vitre_shell.core.config import config as _cfg
        blur_on = bool(_cfg.get("theme.blurEnabled", True))
    except Exception:
        blur_on = True

    if blur_on:
        # 1. Paint blurred crop slice from desktop or SharedBlurProvider.
        # NOTE: on-screen wallpaper is aspect-cover + center-crop, so the
        # slice must use the same cover mapping (see SharedBlurProvider
        # .get_slice). Naive stretch mapping shifts left/right and squeezes
        # the right edge.
        desktop = widget.window()
        bw = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper and not desktop.blurred_wallpaper.isNull():
            bw = desktop.blurred_wallpaper
        elif hasattr(SharedBlurProvider, "_cached_pixmap") and SharedBlurProvider._cached_pixmap and not SharedBlurProvider._cached_pixmap.isNull():
            bw = SharedBlurProvider._cached_pixmap
        else:
            bw = SharedBlurProvider.get_blurred_pixmap()

        if bw and not bw.isNull() and bw.width() > 0 and bw.height() > 0:
            try:
                gpos = widget.mapToGlobal(QPoint(0, 0))
                global_geo = QRect(gpos, QSize(w_w, w_h))
                crop = SharedBlurProvider.get_slice(global_geo)
            except Exception:
                crop = None
            # Fallback: direct 1:1 crop when blur cache already matches the
            # desktop size (e.g. in-shell desktop.blurred_wallpaper).
            if (crop is None or crop.isNull()) and bw is not None and not bw.isNull():
                try:
                    pos = widget.mapTo(desktop, QPoint(0, 0)) if desktop else widget.mapToGlobal(QPoint(0, 0))
                    if bw.width() == (desktop.width() if desktop else bw.width()) and bw.height() == (desktop.height() if desktop else bw.height()):
                        crop = bw.copy(max(0, pos.x()), max(0, pos.y()), w_w, w_h)
                except Exception:
                    pass
            if crop is not None and not crop.isNull():
                painter.drawPixmap(QRect(0, 0, w_w, w_h), crop)

        # 2. Noise grain overlay (Windows Acrylic style)
        noise_pm = _generate_noise_pixmap()
        if not noise_pm.isNull():
            old_op = painter.compositionMode()
            painter.setCompositionMode(QPainter.CompositionMode_Overlay)
            nx = w_w // noise_pm.width() + 1
            ny = w_h // noise_pm.height() + 1
            for ix in range(nx):
                for iy in range(ny):
                    painter.drawPixmap(ix * noise_pm.width(), iy * noise_pm.height(), noise_pm)
            painter.setCompositionMode(old_op)

    # 3. Paint semi-transparent glass surface tint (always drawn, higher alpha when blur off)
    theme = getattr(widget, "theme", None)
    if blur_on:
        surf_color = theme.surface if theme else "rgba(18, 18, 18, 0.55)"
    else:
        surf_color = theme.surface_solid if theme else "#121212"
    border_color = theme.border if theme else "rgba(255, 255, 255, 0.14)"
    painter.fillPath(path, QBrush(_rgba_to_qcolor(surf_color, "#121212")))

    # 4. Paint 1px highlight border
    painter.setClipping(False)
    painter.setPen(QPen(_rgba_to_qcolor(border_color, "#ffffff"), 1.0))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(0.5, 0.5, w_w - 1, w_h - 1), radius, radius)


# --------------------------------------------------------------------------- #
# Wallpaper Layer
# --------------------------------------------------------------------------- #
class WallpaperLayer(QLabel):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._path = ""
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background: #000000;")

    def set_wallpaper(self, path: str):
        if not path:
            return
        resolved = str(path)
        if not Path(resolved).exists():
            try:
                from src.vitre_shell.services.wallpaper_service import wallpaper_service
                for w in wallpaper_service.wallpapers:
                    if w["name"] == resolved or w["path"] == resolved:
                        resolved = w["path"]
                        break
            except Exception:
                pass
        self._path = resolved
        self._rescale()

    def _rescale(self):
        if not self._path:
            return
        pm = QPixmap(self._path)
        if pm.isNull():
            return
        self._pixmap = pm
        w = max(self.width(), 320)
        h = max(self.height(), 240)
        scaled = pm.scaled(
            QSize(w, h), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
        )
        self.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()

    def mousePressEvent(self, event):
        desktop = self.window()
        if desktop and hasattr(desktop, "_hide_flyouts_and_launcher"):
            desktop._hide_flyouts_and_launcher()
        elif desktop and hasattr(desktop, "_hide_flyouts"):
            desktop._hide_flyouts()
            if hasattr(desktop, "launcher") and desktop.launcher and desktop.launcher.isVisible():
                desktop.launcher.animate_close()
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        desktop = self.window()
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        if desktop and hasattr(desktop, "show_desktop_context_menu"):
            desktop.show_desktop_context_menu(gpos)
        else:
            super().contextMenuEvent(event)


# --------------------------------------------------------------------------- #
# Desktop Shortcut Item (Movable, Selectable, Double-Click Launchable)
# --------------------------------------------------------------------------- #
def _get_icon_for_desktop_file(path: Path) -> str:
    from src.vitre_shell.qvitre.svgicons import get_icon_for_file
    return get_icon_for_file(path)


class DesktopShortcutItem(QToolButton):
    def __init__(
        self,
        name: str,
        icon_name: str,
        exec_cmd: str,
        bridge=None,
        theme=None,
        layer=None,
        file_path: Optional[Path] = None,
        parent=None,
        is_special: bool = False,
        special_id: Optional[str] = None,
    ):
        super().__init__(parent or layer)
        if theme is None:
            from src.vitre_shell.theme import Theme
            from src.vitre_shell.core.config import config as app_config
            theme = Theme(app_config)
        self.file_path = Path(file_path).resolve() if file_path else None
        self.exec_cmd = exec_cmd
        self.bridge = bridge
        self.theme = theme
        self.layer = layer
        self.icon_name = icon_name
        self.is_special = is_special
        self.special_id = special_id
        self.raw_name = name
        self.base_w = 88
        self.base_h = 82

        self.setObjectName("desktopShortcut")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        super().setText(name)

        from src.vitre_shell.core.config import config as app_config
        self.icon_size = getattr(layer, "current_icon_size", int(app_config.get("desktop.iconSize", 44)))
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAcceptDrops(True)

        self._drag_start_global_pos = None
        self._ctrl_at_press = False
        self._was_selected_at_press = False
        self._is_renaming = False
        self._is_cut = False

        # Inline Rename Editor
        self.name_edit = QLineEdit(self)
        self.name_edit.setObjectName("desktopShortcutEdit")
        self.name_edit.setAlignment(Qt.AlignCenter)
        self.name_edit.hide()
        self.name_edit.installEventFilter(self)

        self.set_icon_size(self.icon_size)

    def text(self) -> str:
        return getattr(self, "raw_name", "") or super().text()

    def setText(self, text: str):
        self.raw_name = text
        super().setText(text)
        self._update_display_mode()

    def set_icon_size(self, size: int):
        """Dynamically scales icon, button dimensions, font size, and geometry."""
        self.icon_size = size
        if size <= 36:
            self.base_w, self.base_h = 76, 72
        elif size >= 56:
            self.base_w, self.base_h = 104, 96
        else:
            self.base_w, self.base_h = 88, 82

        self.setIconSize(QSize(size, size))
        self.setFixedSize(self.base_w, self.base_h)
        if hasattr(self, "name_edit"):
            icon_y = 6
            text_top = icon_y + size + 4
            self.name_edit.setGeometry(2, text_top, max(10, self.base_w - 4), 24)
        self.update_theme()
        self.update_icon()
        self._update_display_mode()

    def _is_focused(self) -> bool:
        return (self.property("selected") is True) or self.hasFocus()

    def _update_display_mode(self):
        is_foc = self._is_focused()
        if is_foc:
            self.raise_()
            font_px = 11 if self.icon_size <= 36 else (13 if self.icon_size >= 56 else 12)
            font = QFont(self.font())
            font.setPixelSize(font_px)
            font.setBold(True)
            fm = QFontMetrics(font)
            text_w = max(40, self.base_w - 8)
            raw = self.raw_name or ""
            words = raw.split()
            has_long_word = any(fm.horizontalAdvance(w) > text_w for w in words)
            flags = (Qt.TextWordWrap | Qt.TextWrapAnywhere | Qt.AlignHCenter) if has_long_word else (Qt.TextWordWrap | Qt.AlignHCenter)
            text_rect = fm.boundingRect(QRect(0, 0, text_w, 1000), flags, raw)
            icon_y = 6
            text_top = icon_y + self.icon_size + 4
            needed_h = max(self.base_h, text_top + text_rect.height() + 8)
            if self.height() != needed_h or self.width() != self.base_w:
                self.setFixedSize(self.base_w, needed_h)
        else:
            if self.height() != self.base_h or self.width() != self.base_w:
                self.setFixedSize(self.base_w, self.base_h)
        self.update()

    def set_selected(self, selected: bool):
        if self.property("selected") != selected:
            self.setProperty("selected", selected)
            self.style().unpolish(self)
            self.style().polish(self)
        self._update_display_mode()

    def set_cut(self, is_cut: bool):
        self._is_cut = is_cut
        self.setProperty("cut", is_cut)
        self.style().unpolish(self)
        self.style().polish(self)
        try:
            if is_cut:
                from PySide6.QtWidgets import QGraphicsOpacityEffect
                eff = QGraphicsOpacityEffect(self)
                eff.setOpacity(0.50)
                self.setGraphicsEffect(eff)
            else:
                self.setGraphicsEffect(None)
        except Exception:
            pass
        self.update()

    def is_cut(self) -> bool:
        return getattr(self, "_is_cut", False) or (self.property("cut") is True)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._update_display_mode()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._update_display_mode()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def update_icon(self):
        """Refreshes shortcut icon honoring the active icon theme and icon size."""
        if self.file_path and not getattr(self, "is_special", False):
            self.icon_name = _get_icon_for_desktop_file(self.file_path)
        icon_sz = getattr(self, "icon_size", 44)
        icon_col = SvgIconHelper.get_theme_color(self.icon_name, "#38bdf8")
        icon = SvgIconHelper.icon(self.icon_name, icon_col, icon_sz)
        self.setIcon(icon)
        self.update()

    def update_theme(self):
        self.setStyleSheet("""
            QToolButton#desktopShortcut {
                background-color: transparent;
                border: none;
                color: transparent;
            }
            QLineEdit#desktopShortcutEdit {
                background: rgba(15, 23, 42, 0.95);
                border: 1.5px solid #38bdf8;
                border-radius: 4px;
                color: #ffffff;
                font-size: 11px;
                font-weight: 600;
                padding: 1px 2px;
            }
        """)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        is_selected = self.property("selected") is True
        is_cut = getattr(self, "_is_cut", False) or (self.property("cut") is True)
        is_drag_over = self.property("drag_over") is True
        is_hover = self.underMouse()
        is_foc = self._is_focused()

        accent = getattr(self.theme, "accent", "#3b82f6")

        # 1. Background selection / hover card
        card_rect = self.rect().adjusted(1, 1, -1, -1)
        if is_drag_over:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.35)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 1.5, Qt.DashLine))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_cut:
            fill_col = QColor(0, 0, 0, 160 if not is_hover else 200)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 1.5, Qt.DashLine))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_selected or is_foc:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.35 if is_hover else 0.25)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 1.5))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_hover:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.12)
            border_col = QColor(accent)
            border_col.setAlphaF(0.35)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(border_col, 1.5))
            painter.drawRoundedRect(card_rect, 8, 8)

        # 2. Icon
        icon_sz = getattr(self, "icon_size", 44)
        icon_x = (self.width() - icon_sz) // 2
        icon_y = 6
        icon = self.icon()
        if not icon.isNull():
            icon.paint(painter, icon_x, icon_y, icon_sz, icon_sz)

        # 3. Text (only when not renaming)
        if not getattr(self, "_is_renaming", False):
            font_px = 11 if icon_sz <= 36 else (13 if icon_sz >= 56 else 12)
            font = QFont(self.font())
            font.setPixelSize(font_px)
            font.setBold(True)
            painter.setFont(font)
            fm = QFontMetrics(font)

            text_top = icon_y + icon_sz + 4
            text_x = 4
            text_w = max(10, self.width() - 8)
            raw = self.raw_name or ""

            if is_foc:
                display_text = raw
                words = raw.split()
                has_long_word = any(fm.horizontalAdvance(w) > text_w for w in words)
                flags = (Qt.TextWordWrap | Qt.TextWrapAnywhere | Qt.AlignHCenter | Qt.AlignTop) if has_long_word else (Qt.TextWordWrap | Qt.AlignHCenter | Qt.AlignTop)
                text_rect = QRect(text_x, text_top, text_w, max(20, self.height() - text_top - 4))
            else:
                display_text = fm.elidedText(raw, Qt.ElideMiddle, text_w)
                flags = Qt.AlignHCenter | Qt.AlignTop
                text_rect = QRect(text_x, text_top, text_w, max(20, self.height() - text_top - 4))

            # 1px border / drop shadow for distinct readability across all wallpapers
            outline_color = QColor(0, 0, 0, 200)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
                painter.setPen(outline_color)
                painter.drawText(text_rect.translated(dx, dy), flags, display_text)

            painter.setPen(QColor(255, 255, 255))
            painter.drawText(text_rect, flags, display_text)

    def _can_accept_drop(self, mime: QMimeData) -> bool:
        if getattr(self, "special_id", None) == "trash":
            sources = _extract_drag_paths(mime)
            return bool(sources)
        if not self.file_path or not self.file_path.is_dir():
            return False
        sources = _extract_drag_paths(mime)
        if not sources:
            return False
        target_res = self.file_path.resolve()
        for src in sources:
            src_res = src.resolve()
            if src_res == target_res or target_res.is_relative_to(src_res) or src_res.parent == target_res:
                return False
        return True

    def dragEnterEvent(self, event: QDragEnterEvent):
        if self._can_accept_drop(event.mimeData()):
            self.setProperty("drag_over", True)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent):
        if self._can_accept_drop(event.mimeData()):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.setProperty("drag_over", False)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self.setProperty("drag_over", False)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

        if self._can_accept_drop(event.mimeData()):
            sources = _extract_drag_paths(event.mimeData())
            if getattr(self, "special_id", None) == "trash":
                from src.vitre_files.operations import FileOperations
                ok = FileOperations.trash_or_delete_items(sources)
                if ok:
                    if self.layer:
                        self.layer.load_desktop_items()
                    if self.bridge:
                        try:
                            self.bridge.play_sound("trash")
                        except Exception:
                            pass
                event.acceptProposedAction()
                return

            target_res = self.file_path.resolve()
            valid_sources = [
                s for s in sources
                if s.resolve() != target_res
                and not target_res.is_relative_to(s.resolve())
                and s.resolve().parent != target_res
            ]
            if valid_sources:
                from src.vitre_files.operations import FileOperations
                ok = FileOperations.move_items(valid_sources, self.file_path)
                if ok:
                    if self.layer:
                        self.layer.load_desktop_items()
                    from src.vitre_shell.core.config import config
                    if config.get("notifications.allEvents", False) and self.bridge and hasattr(self.bridge, "show_notification"):
                        self.bridge.show_notification({
                            "app_name": "Artan Linux",
                            "summary": _("Files Moved"),
                            "body": _("Moved to {folder}").format(folder=self.file_path.name),
                            "timeout_ms": 10000,
                        })
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def mousePressEvent(self, event):
        desktop = self.window()
        if desktop and hasattr(desktop, "window_manager") and desktop.window_manager:
            desktop.window_manager.clear_active_focus()
        self.setFocus()
        if event.button() == Qt.LeftButton:
            self._drag_start_global_pos = event.globalPosition().toPoint()
            self._ctrl_at_press = bool(event.modifiers() & Qt.ControlModifier)
            self._was_selected_at_press = self.property("selected") is True

            if not self._ctrl_at_press:
                if not self._was_selected_at_press:
                    self.layer.clear_selection()
                    self.layer.select_button(self)

            event.accept()
            return
        elif event.button() == Qt.RightButton:
            self.setFocus()
            if not (self.property("selected") is True) and not (event.modifiers() & Qt.ControlModifier):
                self.layer.clear_selection()
                self.layer.select_button(self)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_renaming:
            super().mouseMoveEvent(event)
            return

        if (event.buttons() & Qt.LeftButton) and self._drag_start_global_pos is not None:
            cur_global = event.globalPosition().toPoint()
            delta = cur_global - self._drag_start_global_pos
            if delta.manhattanLength() >= QApplication.startDragDistance():
                self._drag_start_global_pos = None

                selected_btns = self.layer.selected_buttons() if self.layer else []
                if self not in selected_btns:
                    selected_btns = [self]

                paths = [str(b.file_path.resolve()) for b in selected_btns if b.file_path and b.file_path.exists()]
                if not paths:
                    super().mouseMoveEvent(event)
                    return

                drag = QDrag(self)
                mime = QMimeData()
                mime.setData("application/x-vitre-files", json.dumps(paths).encode("utf-8"))
                mime.setUrls([QUrl.fromLocalFile(p) for p in paths])
                mime.setText(json.dumps(paths))
                drag.setMimeData(mime)

                # Icon preview & badge
                sz = getattr(self, "icon_size", 44)
                if len(selected_btns) > 1:
                    pix = SvgIconHelper.pixmap("package", "#38bdf8", sz)
                    p = QPainter(pix)
                    p.setBrush(QBrush(QColor("#0284c7")))
                    p.setPen(QPen(QColor("#ffffff"), 1))
                    p.drawEllipse(sz // 2, 0, 20, 20)
                    p.setFont(QFont("Segoe UI", 9, QFont.Bold))
                    p.setPen(QColor("#ffffff"))
                    p.drawText(QRect(sz // 2, 0, 20, 20), Qt.AlignCenter, str(len(selected_btns)))
                    p.end()
                else:
                    pix = SvgIconHelper.pixmap(self.icon_name, "#38bdf8", sz)

                drag.setPixmap(pix)
                drag.setHotSpot(QPoint(sz // 2, sz // 2))
                drag.exec(Qt.MoveAction | Qt.CopyAction)
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_global_pos = None
            if self._ctrl_at_press:
                self.layer.toggle_button(self)
            else:
                if self._was_selected_at_press:
                    self.layer.clear_selection()
                    self.layer.select_button(self)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _launch_item(self):
        desktop = self.window()
        if self.file_path and self.file_path.is_dir():
            if desktop and hasattr(desktop, "open_embedded_app"):
                desktop.open_embedded_app(f"vitre-files '{self.file_path}'")
            elif self.bridge:
                self.bridge.launch_app(f"vitre-files '{self.file_path}'")
        elif self.file_path and self.file_path.suffix.lower() == ".desktop":
            if self.bridge:
                self.bridge.launch_app(self.exec_cmd)
        elif self.file_path and self.file_path.is_file():
            from src.vitre_files.operations import FileOperations
            FileOperations.open_item(self.file_path, bridge=self.bridge)
        else:
            if self.bridge:
                self.bridge.launch_app(self.exec_cmd)

    def _request_admin_auth(self, action_text: str = "") -> bool:
        """Shows frosted AdminAuthDialog for desktop shortcut elevation."""
        try:
            from src.vitre_shell.services.auth_service import is_running_as_admin as _is_admin
            if _is_admin():
                return True
        except Exception:
            pass
        try:
            from src.vitre_files.dialogs import AdminAuthDialog
            dlg = AdminAuthDialog(theme=self.theme, parent=self.window() or self, action_text=action_text or _("Enter password to run as administrator"))
            from PySide6.QtWidgets import QDialog as _QDialog
            return dlg.exec() == _QDialog.Accepted and dlg.is_authenticated()
        except Exception:
            return True

    def _launch_item_as_admin(self):
        """Launch the same shortcut with elevated privileges (with auth dialog)."""
        if not self._request_admin_auth():
            return
        try:
            from src.vitre_shell.services.auth_service import is_running_as_admin
        except Exception:
            is_running_as_admin = lambda: False

        # If already running as admin, just launch normally (already elevated)
        desktop = self.window()
        if self.file_path and self.file_path.is_dir():
            target = f"vitre-files '{self.file_path}'"
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(target, as_admin=True)
                    return
                except TypeError:
                    self.bridge.launch_app(target)
            # Fallback via apps_manager directly
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(target, as_admin=True)
            except Exception:
                pass
            return
        elif self.file_path and self.file_path.suffix.lower() == ".desktop":
            # For .desktop, use the stored Exec. Terminal and Files will be elevated via pkexec/runas
            exec_cmd = self.exec_cmd or ""
            # Heuristic: ensure vitre-terminal / vitre-files are launched elevated
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(exec_cmd, as_admin=True)
                    return
                except TypeError:
                    self.bridge.launch_app(exec_cmd)
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(exec_cmd, as_admin=True)
            except Exception:
                pass
            return
        elif self.file_path and self.file_path.is_file():
            # For regular files, open parent folder as admin or file with admin handler?
            # Fallback: open parent folder in admin file manager
            parent = str(self.file_path.parent) if self.file_path else ""
            target = f"vitre-files '{parent}'" if parent else "vitre-files"
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(target, as_admin=True)
                    return
                except TypeError:
                    pass
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(target, as_admin=True)
            except Exception:
                pass
            return
        else:
            exec_cmd = self.exec_cmd or ""
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(exec_cmd, as_admin=True)
                    return
                except TypeError:
                    self.bridge.launch_app(exec_cmd)
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(exec_cmd, as_admin=True)
            except Exception:
                pass

    def start_rename(self):
        """Starts inline rename directly over the desktop shortcut item."""
        if getattr(self, "is_special", False):
            return
        if not self.file_path or not self.file_path.exists():
            curr_name = self.text()
            is_dir = False
            stem = curr_name
        else:
            curr_name = self.file_path.name
            is_dir = self.file_path.is_dir()
            stem = self.file_path.stem

        self._is_renaming = True
        icon_y = 6
        text_top = icon_y + getattr(self, "icon_size", 44) + 4
        self.name_edit.setGeometry(2, text_top, max(10, self.width() - 4), 24)
        self.name_edit.setText(curr_name)
        self.name_edit.show()
        self.name_edit.raise_()
        self.name_edit.setFocus()
        if is_dir or "." not in curr_name:
            self.name_edit.selectAll()
        else:
            self.name_edit.setSelection(0, len(stem))
        self.update()

    def _commit_rename(self):
        if not self._is_renaming:
            return
        self._is_renaming = False
        new_name = self.name_edit.text().strip()
        self.name_edit.hide()
        self.update()
        if not new_name:
            return
        if self.file_path and self.file_path.exists():
            if new_name != self.file_path.name:
                from src.vitre_files.operations import FileOperations
                ok = FileOperations.rename_item(self.file_path, new_name)
                if ok:
                    self.layer.load_desktop_items()
        else:
            self.setText(new_name)

    def _cancel_rename(self):
        self._is_renaming = False
        self.name_edit.hide()
        self.update()

    def eventFilter(self, watched, event):
        if watched == self.name_edit:
            et = event.type()
            if et == QEvent.KeyPress:
                if event.key() == Qt.Key_Escape:
                    self._cancel_rename()
                    return True
                elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
                    self._commit_rename()
                    return True
            elif et == QEvent.FocusOut:
                self._commit_rename()
                return False
        return super().eventFilter(watched, event)

    def _rename_item(self):
        self.start_rename()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._launch_item()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _empty_trash(self):
        if not self.file_path or not self.file_path.exists():
            return
        import shutil
        cleared = 0
        try:
            for item in list(self.file_path.iterdir()):
                try:
                    if item.is_dir() and not item.is_symlink():
                        shutil.rmtree(item, ignore_errors=True)
                    else:
                        item.unlink(missing_ok=True)
                    cleared += 1
                except Exception:
                    pass
            if self.bridge:
                try:
                    self.bridge.play_sound("trash")
                except Exception:
                    pass
                from src.vitre_shell.core.config import config
                if config.get("notifications.allEvents", False) and hasattr(self.bridge, "show_notification"):
                    self.bridge.show_notification({
                        "app_name": "Artan Linux",
                        "summary": _("Trash Emptied"),
                        "body": _("Trash emptied") if cleared > 0 else _("Trash is empty"),
                        "timeout_ms": 10000,
                    })
        except Exception:
            pass

    def contextMenuEvent(self, event):
        from src.vitre_shell.qvitre import QVitreMenu
        menu = QVitreMenu(theme=self.theme, parent=self)

        menu.add_action(_("Open"), self._launch_item, icon_name="play")
        if getattr(self, "is_special", False):
            if getattr(self, "special_id", None) == "trash":
                menu.add_action(_("Empty Trash"), self._empty_trash, icon_name="trash")
            menu.addSeparator()
            menu.add_action(_("Remove"), lambda: self.layer.remove_shortcut(self), icon_name="trash")
        else:
            # Admin launch for app shortcuts (.desktop) — Terminal and Files will be elevated
            if self.file_path and self.file_path.suffix.lower() == ".desktop":
                menu.add_action(_("Open as Administrator"), self._launch_item_as_admin, icon_name="shield")
            menu.addSeparator()
            if self.file_path and self.file_path.is_dir():
                menu.add_action(_("Open as Administrator"), self._launch_item_as_admin, icon_name="shield")
                menu.addSeparator()
            if self.file_path and hasattr(self.layer, "_action_copy"):
                menu.add_action(_("Copy (Ctrl+C)"), lambda: self.layer._action_copy(self), icon_name="copy")
                menu.add_action(_("Cut (Ctrl+X)"), lambda: self.layer._action_cut(self), icon_name="split_horizontal")
                try:
                    from src.vitre_files.operations import clipboard
                    if self.file_path.is_dir() and clipboard.has_items():
                        menu.add_action(_("Paste into Folder"), self._paste_into_folder, icon_name="clipboard")
                except Exception:
                    pass
                menu.addSeparator()
            menu.add_action(_("Rename"), self._rename_item, icon_name="file_plus")
            menu.add_action(_("Remove"), lambda: self.layer.remove_shortcut(self), icon_name="trash")

        menu.addSeparator()
        menu.add_action(_("Properties"), self._show_properties, icon_name="info")

        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        menu.exec(gpos)

    def _paste_into_folder(self):
        if not self.file_path or not self.file_path.is_dir():
            return
        try:
            from src.vitre_files.operations import FileOperations, clipboard
            if not clipboard.has_items():
                return
            ok = FileOperations.paste_from_clipboard(self.file_path)
            if hasattr(self.layer, "_update_cut_state"):
                self.layer._update_cut_state(notify_bus=True)
            if ok and self.layer:
                self.layer.load_desktop_items()
        except Exception:
            pass

    def _show_properties(self):
        try:
            from src.vitre_files.dialogs import FilePropertiesDialog
            from src.vitre_files.file_model import FileInfo
            selected_btns = self.layer.selected_buttons() if self.layer and hasattr(self.layer, "selected_buttons") else []
            if len(selected_btns) > 1 and self in selected_btns:
                items = []
                for b in selected_btns:
                    target_path = b.file_path
                    if not target_path or not target_path.exists():
                        if getattr(b, "is_special", False):
                            if b.special_id == "home":
                                target_path = Path.home()
                            elif b.special_id == "trash":
                                target_path = Path.home() / ".local" / "share" / "Trash"
                            else:
                                target_path = Path.home() / "Desktop"
                        else:
                            target_path = Path.home() / "Desktop"
                    items.append(FileInfo(target_path))
                dlg = FilePropertiesDialog(items, theme=self.theme, parent=self.window())
                dlg.exec()
                return

            target_path = self.file_path
            if not target_path or not target_path.exists():
                if getattr(self, "is_special", False):
                    if self.special_id == "home":
                        target_path = Path.home()
                    elif self.special_id == "trash":
                        target_path = Path.home() / ".local" / "share" / "Trash"
                        target_path.mkdir(parents=True, exist_ok=True)
                    else:
                        target_path = Path.home() / "Desktop"
                else:
                    target_path = Path.home() / "Desktop"
            info = FileInfo(target_path)
            dlg = FilePropertiesDialog(info, theme=self.theme, parent=self.window())
            dlg.exec()
        except Exception as e:
            logger.debug(f"Error opening shortcut properties: {e}")

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._launch_item()
            event.accept()
            return
        elif event.key() == Qt.Key_F2:
            self._rename_item()
            event.accept()
            return
        elif event.key() in (Qt.Key_Delete, Qt.Key_Back):
            if not getattr(self, "_is_renaming", False):
                self.layer.remove_shortcut(self)
                event.accept()
                return
        if not getattr(self, "_is_renaming", False):
            if (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_X:
                if self.layer and hasattr(self.layer, "_action_cut"):
                    self.layer._action_cut(self)
                    event.accept()
                    return
            elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_C:
                if self.layer and hasattr(self.layer, "_action_copy"):
                    self.layer._action_copy(self)
                    event.accept()
                    return
            elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_V:
                if self.layer and hasattr(self.layer, "_action_paste"):
                    self.layer._action_paste()
                    event.accept()
                    return
            elif event.key() == Qt.Key_Escape:
                if self.layer and hasattr(self.layer, "_action_cancel_cut"):
                    self.layer._action_cancel_cut()
                    event.accept()
                    return
        super().keyPressEvent(event)


# --------------------------------------------------------------------------- #
# Desktop Shortcuts Layer
# --------------------------------------------------------------------------- #
class DesktopShortcutsLayer(QWidget):
    GRID_START_X = 16
    GRID_START_Y = 60
    GRID_CELL_W = 96
    GRID_CELL_H = 92

    @property
    def current_icon_size(self) -> int:
        from src.vitre_shell.core.config import config
        return int(config.get("desktop.iconSize", 44))

    @property
    def cell_width(self) -> int:
        s = self.current_icon_size
        if s <= 36:
            return 84
        elif s >= 56:
            return 114
        return self.GRID_CELL_W

    @property
    def cell_height(self) -> int:
        s = self.current_icon_size
        if s <= 36:
            return 80
        elif s >= 56:
            return 106
        return self.GRID_CELL_H

    def set_bottom_reserve(self, reserve: int):
        if reserve != self._bottom_reserve:
            self._bottom_reserve = reserve
            if self._initial_placed:
                self.arrange_default_grid()

    def __init__(self, bridge, theme, parent=None, desktop_dir: Optional[Path] = None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)
        self.setObjectName("desktop_shortcuts_layer")
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass
        self.buttons: List[DesktopShortcutItem] = []
        self._initial_placed = False
        self._bottom_reserve = 100

        self.desktop_dir = (Path(desktop_dir) if desktop_dir else Path.home() / "Desktop").resolve()
        try:
            self.desktop_dir.mkdir(parents=True, exist_ok=True)
        except PermissionError:
            # Fallback for privileged /root without permission (non-root watching /root)
            try:
                import logging as _lg
                _lg.getLogger("Artan Linux.Desktop").debug(f"Desktop dir not creatable {self.desktop_dir}")
            except Exception:
                pass

        self.watcher = QFileSystemWatcher(self)
        if self.desktop_dir.exists():
            try:
                import os as _os
                p_str = str(self.desktop_dir)
                # Skip privileged unreadable dirs
                if _os.access(p_str, _os.R_OK | _os.X_OK):
                    ok = False
                    try:
                        ok = self.watcher.addPath(p_str)
                    except Exception:
                        ok = False
                    if not ok:
                        try:
                            import logging as _lg2
                            _lg2.getLogger("Artan Linux.Desktop").debug(f"Watcher skip {p_str}")
                        except Exception:
                            pass
                else:
                    try:
                        import logging as _lg3
                        _lg3.getLogger("Artan Linux.Desktop").debug(f"Watcher skipped unreadable {p_str}")
                    except Exception:
                        pass
            except Exception:
                pass
        try:
            self.watcher.directoryChanged.connect(self._on_desktop_dir_changed)
        except Exception:
            pass

        self.ensure_default_shortcuts()
        self.load_desktop_items()

        # Subscribe to icon theme and desktop config changes for live reactivity
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
            bus.subscribe("desktop_icon_size_changed", self._on_desktop_icon_size_changed)
            bus.subscribe("desktop_show_home_changed", self._on_show_home_changed)
            bus.subscribe("desktop_show_trash_changed", self._on_show_trash_changed)
            bus.subscribe("language_changed", self._on_language_changed)
            bus.subscribe("clipboard_changed", lambda data=None: self._update_cut_state(notify_bus=False))
        except Exception:
            pass

        try:
            from src.vitre_shell.core.config import config
            config.subscribe(self._on_config_changed)
        except Exception:
            pass

    def _on_icon_theme_changed(self, theme_id=None):
        """Live updates all desktop shortcuts when icon theme changes."""
        for btn in self.buttons:
            if hasattr(btn, "update_icon"):
                btn.update_icon()

    def _on_language_changed(self, lang_code=None):
        """Retranslates virtual shortcuts (Home, Trash) and desktop app icons."""
        for btn in self.buttons:
            if getattr(btn, "is_special", False):
                if btn.special_id == "home":
                    btn.setText(_("Home Folder"))
                elif btn.special_id == "trash":
                    btn.setText(_("Trash"))
            elif btn.file_path and btn.file_path.suffix.lower() == ".desktop":
                name, icon, exec_cmd = self._parse_desktop_file(btn.file_path)
                btn.setText(name)
        self.update()

    def _on_desktop_icon_size_changed(self, size: int):
        for btn in self.buttons:
            if hasattr(btn, "set_icon_size"):
                btn.set_icon_size(size)
        self.arrange_default_grid()
        self.update()

    def _on_show_home_changed(self, show: bool):
        self.sync_special_shortcuts()

    def _on_show_trash_changed(self, show: bool):
        self.sync_special_shortcuts()

    def _on_config_changed(self, key_path: str, value: Any):
        if key_path == "desktop.iconSize":
            try:
                self._on_desktop_icon_size_changed(int(value))
            except Exception:
                pass
        elif key_path in ("desktop.showHome", "desktop.showTrash"):
            self.sync_special_shortcuts()

    def sync_special_shortcuts(self):
        """Synchronizes virtual system desktop shortcuts (Home, Trash) with config."""
        from src.vitre_shell.core.config import config
        show_home = bool(config.get("desktop.showHome", True))
        show_trash = bool(config.get("desktop.showTrash", True))
        needs_layout = False

        # --- 1. Home Folder ---
        home_btn = next((b for b in self.buttons if getattr(b, "special_id", None) == "home"), None)
        if show_home:
            if not home_btn:
                home_path = Path.home()
                home_btn = DesktopShortcutItem(
                    name=_("Home Folder"),
                    icon_name="home",
                    exec_cmd=f"vitre-files '{home_path}'",
                    bridge=self.bridge,
                    theme=self.theme,
                    layer=self,
                    file_path=home_path,
                    parent=self,
                    is_special=True,
                    special_id="home",
                )
                home_btn.show()
                self.buttons.insert(0, home_btn)
                needs_layout = True
            else:
                if not home_btn.isVisible():
                    home_btn.show()
        else:
            if home_btn:
                self.buttons.remove(home_btn)
                home_btn.hide()
                home_btn.deleteLater()
                needs_layout = True

        # --- 2. Trash ---
        trash_btn = next((b for b in self.buttons if getattr(b, "special_id", None) == "trash"), None)
        if show_trash:
            if not trash_btn:
                import os
                trash_path = Path(os.path.expanduser("~/.local/share/Trash/files"))
                try:
                    trash_path.mkdir(parents=True, exist_ok=True)
                except Exception:
                    pass
                trash_btn = DesktopShortcutItem(
                    name=_("Trash"),
                    icon_name="trash",
                    exec_cmd=f"vitre-files '{trash_path}'",
                    bridge=self.bridge,
                    theme=self.theme,
                    layer=self,
                    file_path=trash_path,
                    parent=self,
                    is_special=True,
                    special_id="trash",
                )
                trash_btn.show()
                idx = 1 if (show_home and any(getattr(b, "special_id", None) == "home" for b in self.buttons)) else 0
                self.buttons.insert(idx, trash_btn)
                needs_layout = True
            else:
                if not trash_btn.isVisible():
                    trash_btn.show()
        else:
            if trash_btn:
                self.buttons.remove(trash_btn)
                trash_btn.hide()
                trash_btn.deleteLater()
                needs_layout = True

        if needs_layout:
            if self._initial_placed:
                self.arrange_default_grid()
        self.update()

    def _handle_delete_key(self):
        """Global DEL handler for desktop — shows confirmation for selected shortcuts."""
        try:
            sel = self.selected_buttons()
            if not sel:
                return
            # Check if any rename edit is active — don't delete while editing
            for b in sel:
                if getattr(b, "_is_renaming", False):
                    return
            # Trigger confirmation for first selected (handles multi internally)
            self.remove_shortcut(sel[0])
        except Exception:
            pass

    def _update_cut_state(self, notify_bus: bool = False):
        """Synchronizes visual cut state (darkening + opacity) on desktop shortcut buttons."""
        try:
            from src.vitre_files.operations import clipboard
            cut_paths = {p.resolve() for p in clipboard.items} if (clipboard.is_cut and clipboard.has_items()) else set()
        except Exception:
            cut_paths = set()

        for btn in self.buttons:
            if getattr(btn, "is_special", False) or not btn.file_path:
                if hasattr(btn, "set_cut") and btn.is_cut():
                    btn.set_cut(False)
                continue
            is_cut = btn.file_path.resolve() in cut_paths
            if hasattr(btn, "set_cut"):
                btn.set_cut(is_cut)

        if notify_bus:
            try:
                from src.vitre_shell.core.event_bus import bus
                from src.vitre_files.operations import clipboard
                bus.emit("clipboard_changed", {"is_cut": clipboard.is_cut, "items": list(cut_paths)})
            except Exception:
                pass

    def _action_cut(self, target_btn=None):
        sel = self.selected_buttons()
        if not sel and target_btn:
            sel = [target_btn]
        paths = [b.file_path for b in sel if b.file_path and b.file_path.exists() and not getattr(b, "is_special", False)]
        if paths:
            try:
                from src.vitre_files.operations import clipboard
                clipboard.set_cut(paths)
                self._update_cut_state(notify_bus=True)
            except Exception:
                pass

    def _action_copy(self, target_btn=None):
        sel = self.selected_buttons()
        if not sel and target_btn:
            sel = [target_btn]
        paths = [b.file_path for b in sel if b.file_path and b.file_path.exists() and not getattr(b, "is_special", False)]
        if paths:
            try:
                from src.vitre_files.operations import clipboard
                clipboard.set_copy(paths)
                self._update_cut_state(notify_bus=True)
            except Exception:
                pass

    def _action_paste(self):
        try:
            from src.vitre_files.operations import FileOperations, clipboard
            if not clipboard.has_items():
                return
            ok = FileOperations.paste_from_clipboard(self.desktop_dir)
            self._update_cut_state(notify_bus=True)
            if ok:
                self.load_desktop_items()
        except Exception:
            pass

    def _action_cancel_cut(self):
        try:
            from src.vitre_files.operations import clipboard
            if clipboard.is_cut:
                clipboard.clear()
                self._update_cut_state(notify_bus=True)
        except Exception:
            pass

    def keyPressEvent(self, event):
        # Don't interfere with inline rename
        if any(getattr(b, "_is_renaming", False) for b in self.buttons):
            super().keyPressEvent(event)
            return

        if (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_X:
            self._action_cut()
            event.accept()
            return
        elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_C:
            self._action_copy()
            event.accept()
            return
        elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_V:
            self._action_paste()
            event.accept()
            return
        elif event.key() == Qt.Key_Escape:
            self._action_cancel_cut()
            event.accept()
            return
        elif event.key() in (Qt.Key_Delete, Qt.Key_Back):
            sel = self.selected_buttons()
            if sel:
                self._handle_delete_key()
                event.accept()
                return
        super().keyPressEvent(event)

    def _on_desktop_dir_changed(self, path_str: str):
        self.load_desktop_items()

    # Canonical English names for built-in apps (stable `Name=` fallback).
    SYSTEM_DESKTOP_NAMES_EN = {
        "vitre-store": "Vitre Store",
        "vitre-files": "Vitre Files",
        "vitre-terminal": "Vitre Terminal",
        "vitre-settings": "Settings",
        "vitre-sysman": "System Manager",
    }

    def ensure_default_shortcuts(self):
        """Ensures essential system .desktop entries exist in ~/Desktop.

        Writes a stable English `Name=` plus a `Name[<lang>]=` entry for the
        current language (when not English), so desktop shortcuts keep working
        and re-localize after a language switch instead of freezing the name
        that was active at creation time.
        """
        from src.vitre_shell.core.config import config
        if config.get("desktop.initialized_defaults", False):
            return

        try:
            try:
                from src.vitre_shell.i18n import get_current_language
                curr_lang = (get_current_language() or "en").split("_")[0].split("-")[0].lower()
            except Exception:
                curr_lang = "en"
            defaults = [
                ("vitre-store.desktop", "vitre-store", "store", "vitre-store"),
                ("vitre-files.desktop", "vitre-files", "folder", "vitre-files"),
                ("vitre-terminal.desktop", "vitre-terminal", "terminal", "vitre-terminal"),
                ("vitre-settings.desktop", "vitre-settings", "settings", "vitre-settings"),
                ("vitre-sysman.desktop", "vitre-sysman", "sysman", "vitre-sysman"),
            ]
            live_names = {
                "vitre-store": _("Vitre Store"),
                "vitre-files": _("Vitre Files"),
                "vitre-terminal": _("Vitre Terminal"),
                "vitre-settings": _("Settings"),
                "vitre-sysman": _("System Manager"),
            }
            try:
                entries = [e for e in self.desktop_dir.iterdir() if not e.name.startswith(".")]
            except Exception:
                entries = []

            existing_filenames = {e.name.lower() for e in entries}

            for filename, app_id, icon, exec_cmd in defaults:
                if filename.lower() not in existing_filenames:
                    fpath = self.desktop_dir / filename
                    name_en = self.SYSTEM_DESKTOP_NAMES_EN[app_id]
                    name_live = live_names[app_id]
                    lines = [
                        "[Desktop Entry]",
                        "Type=Application",
                        f"Name={name_en}",
                    ]
                    if curr_lang not in ("en", "") and name_live and name_live != name_en:
                        lines.append(f"Name[{curr_lang}]={name_live}")
                    lines += [
                        f"Exec={exec_cmd}",
                        f"Icon={icon}",
                        "Terminal=false",
                    ]
                    fpath.write_text("\n".join(lines) + "\n", encoding="utf-8")

            config.set("desktop.initialized_defaults", True)
            config.save()
        except Exception:
            pass

    def _parse_desktop_file(self, path: Path) -> Tuple[str, str, str]:
        import re
        from src.vitre_shell.qvitre.svgicons import get_icon_for_file
        from src.vitre_shell.i18n import get_current_language
        stem = path.stem.lower()
        # Yinelenen kısayolların `_1`, `_2` ekini yoksay (örn. `vitre-terminal_1`).
        norm_stem = re.sub(r'_\d+$', '', stem)
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
            "vitre-sysman": _("System Manager"),
        }
        if norm_stem in system_app_names:
            name = system_app_names[norm_stem]
        else:
            name = path.stem

        icon = get_icon_for_file(path)
        exec_cmd = path.stem
        try:
            curr_lang = (get_current_language() or "en").split("_")[0].split("-")[0].lower()
            content = path.read_text(encoding="utf-8", errors="ignore")
            name_generic = None
            name_localized = None
            for line in content.splitlines():
                line = line.strip()
                if line.startswith(f"Name[{curr_lang}]="):
                    name_localized = line.split("=", 1)[1].strip()
                elif line.startswith("Name=") and not line.startswith("Name["):
                    name_generic = line.split("=", 1)[1].strip()
                elif line.startswith("Icon="):
                    icon = line.split("=", 1)[1].strip()
                elif line.startswith("Exec="):
                    exec_cmd = line.split("=", 1)[1].strip()
            if norm_stem in system_app_names:
                # Prefer the file's own localization when available so shipped
                # localized desktop files are honored; otherwise fall back to
                # the live in-app translation (updates on language switch).
                name = name_localized or system_app_names[norm_stem]
            else:
                name = name_localized or name_generic or name
        except Exception:
            pass
        return name, icon, exec_cmd

    def load_desktop_items(self):
        """Scans ~/Desktop directory and creates/synchronizes desktop icon items."""
        if not self.desktop_dir.exists():
            return

        try:
            raw_entries = [p for p in self.desktop_dir.iterdir() if not p.name.startswith(".")]
        except Exception:
            raw_entries = []

        current_paths = {p.resolve() for p in raw_entries}

        # Remove buttons for files that no longer exist (skip special buttons)
        for btn in list(self.buttons):
            if getattr(btn, "is_special", False):
                continue
            if btn.file_path and btn.file_path not in current_paths:
                self.buttons.remove(btn)
                btn.hide()
                btn.deleteLater()

        existing_btn_paths = {b.file_path for b in self.buttons if b.file_path}
        new_buttons = []

        for p in raw_entries:
            p_res = p.resolve()
            if p_res in existing_btn_paths:
                # Update text if name changed
                for btn in self.buttons:
                    if btn.file_path == p_res:
                        if p.suffix.lower() == ".desktop":
                            name, icon, exec_cmd = self._parse_desktop_file(p)
                        else:
                            name = p.name
                            icon = _get_icon_for_desktop_file(p)
                            exec_cmd = f"vitre-files '{p}'" if p.is_dir() else str(p)
                        if btn.text() != name:
                            btn.setText(name)
                        if btn.exec_cmd != exec_cmd:
                            btn.exec_cmd = exec_cmd
                        if getattr(btn, "icon_name", None) != icon:
                            btn.icon_name = icon
                            btn.update_icon()
                continue

            if p.suffix.lower() == ".desktop":
                name, icon, exec_cmd = self._parse_desktop_file(p)
            elif p.is_dir():
                name = p.name
                icon = "folder"
                exec_cmd = f"vitre-files '{p}'"
            else:
                name = p.name
                icon = _get_icon_for_desktop_file(p)
                exec_cmd = str(p)

            btn = DesktopShortcutItem(
                name=name,
                icon_name=icon,
                exec_cmd=exec_cmd,
                bridge=self.bridge,
                theme=self.theme,
                layer=self,
                file_path=p,
                parent=self
            )
            btn.show()
            self.buttons.append(btn)
            new_buttons.append(btn)

        self.sync_special_shortcuts()

        if not self._initial_placed:
            self.arrange_default_grid()
        elif new_buttons and self._initial_placed and self.width() > 300 and self.height() > 300:
            self.snap_buttons_to_grid(new_buttons)

        self._update_cut_state(notify_bus=False)
        self.update()

    def _get_shortcut_id(self, btn: DesktopShortcutItem) -> str:
        if getattr(btn, "is_special", False) and getattr(btn, "special_id", None):
            return f"special:{btn.special_id}"
        if btn.file_path:
            return btn.file_path.name
        return btn.text()

    def save_shortcut_positions(self):
        """Saves current grid coordinates of all desktop shortcuts to config."""
        if not self.buttons:
            return
        from src.vitre_shell.core.config import config
        cw = self.cell_width
        ch = self.cell_height
        positions = {}
        for btn in self.buttons:
            sid = self._get_shortcut_id(btn)
            col = max(0, round((btn.x() - self.GRID_START_X) / cw))
            row = max(0, round((btn.y() - self.GRID_START_Y) / ch))
            positions[sid] = {"col": col, "row": row}
        config.set("desktop.shortcut_positions", positions)
        config.save()

    def arrange_default_grid(self, reset_to_default: bool = False):
        """
        Positions all desktop shortcuts according to saved grid positions,
        or default vertical column layout (alt alta: top-to-bottom, left-to-right)
        for any shortcuts that don't have saved positions.
        """
        from src.vitre_shell.core.config import config
        saved_positions = {} if reset_to_default else config.get("desktop.shortcut_positions", {})

        cw = self.cell_width
        ch = self.cell_height

        # Determine realistic available vertical height (avoid premature clamping on unlaid-out widget)
        avail_h = 0
        if self.parentWidget() and self.parentWidget().height() > 480:
            avail_h = self.parentWidget().height()
        elif self.height() > 480:
            avail_h = self.height()

        if avail_h <= 480:
            screen = self.screen() or (QGuiApplication.primaryScreen() if QGuiApplication.instance() else None)
            if screen:
                avail_h = screen.geometry().height()
            else:
                avail_h = 768

        max_h = max(300, avail_h - self._bottom_reserve)
        max_rows = max(1, (max_h - self.GRID_START_Y) // ch)

        occupied = {}
        unpositioned = []

        if not reset_to_default and saved_positions:
            for btn in self.buttons:
                sid = self._get_shortcut_id(btn)
                pos_info = saved_positions.get(sid)
                if pos_info and "col" in pos_info and "row" in pos_info:
                    c = int(pos_info["col"])
                    r = int(pos_info["row"])
                    if (c, r) not in occupied and r < max_rows:
                        occupied[(c, r)] = btn
                        target_x = self.GRID_START_X + c * cw
                        target_y = self.GRID_START_Y + r * ch
                        btn.move(target_x, target_y)
                    else:
                        unpositioned.append(btn)
                else:
                    unpositioned.append(btn)
        else:
            unpositioned = list(self.buttons)

        # Place remaining/unpositioned items vertically (alt alta: top-to-bottom, column 0 first, then column 1...)
        cur_col = 0
        cur_row = 0
        for btn in unpositioned:
            while (cur_col, cur_row) in occupied or cur_row >= max_rows:
                if cur_row >= max_rows:
                    cur_row = 0
                    cur_col += 1
                else:
                    cur_row += 1
            occupied[(cur_col, cur_row)] = btn
            target_x = self.GRID_START_X + cur_col * cw
            target_y = self.GRID_START_Y + cur_row * ch
            btn.move(target_x, target_y)
            cur_row += 1

        self._initial_placed = True
        if reset_to_default or unpositioned:
            self.save_shortcut_positions()

    def snap_buttons_to_grid(self, moved_buttons=None):
        if not moved_buttons:
            moved_buttons = self.buttons

        cw = self.cell_width
        ch = self.cell_height
        btn_w = 76 if self.current_icon_size <= 36 else (104 if self.current_icon_size >= 56 else 88)
        btn_h = 72 if self.current_icon_size <= 36 else (96 if self.current_icon_size >= 56 else 82)

        max_w = max(100, self.width())
        max_h = max(100, self.height() - self._bottom_reserve)
        max_cols = max(1, (max_w - self.GRID_START_X - btn_w) // cw + 1)
        max_rows = max(1, (max_h - self.GRID_START_Y - btn_h) // ch + 1)

        occupied = {}
        for btn in self.buttons:
            if btn not in moved_buttons:
                col = max(0, round((btn.x() - self.GRID_START_X) / cw))
                row = max(0, round((btn.y() - self.GRID_START_Y) / ch))
                occupied[(col, row)] = btn

        for btn in moved_buttons:
            ideal_col = max(0, min(max_cols - 1, round((btn.x() - self.GRID_START_X) / cw)))
            ideal_row = max(0, min(max_rows - 1, round((btn.y() - self.GRID_START_Y) / ch)))

            if (ideal_col, ideal_row) not in occupied:
                occupied[(ideal_col, ideal_row)] = btn
                target_x = self.GRID_START_X + ideal_col * cw
                target_y = self.GRID_START_Y + ideal_row * ch
                btn.move(target_x, target_y)
            else:
                best_cell = None
                min_dist = float("inf")
                for c in range(max_cols):
                    for r in range(max_rows):
                        if (c, r) not in occupied:
                            dist = (c - ideal_col) ** 2 + (r - ideal_row) ** 2
                            if dist < min_dist:
                                min_dist = dist
                                best_cell = (c, r)
                if best_cell:
                    occupied[best_cell] = btn
                    target_x = self.GRID_START_X + best_cell[0] * cw
                    target_y = self.GRID_START_Y + best_cell[1] * ch
                    btn.move(target_x, target_y)
                else:
                    target_x = self.GRID_START_X + ideal_col * cw
                    target_y = self.GRID_START_Y + ideal_row * ch
                    btn.move(target_x, target_y)

        self.save_shortcut_positions()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._initial_placed and self.width() > 200 and self.height() > 200:
            self.arrange_default_grid()
        elif self._initial_placed:
            screen = self.screen() or (QGuiApplication.primaryScreen() if QGuiApplication.instance() else None)
            screen_w = screen.geometry().width() if screen else 1024
            screen_h = screen.geometry().height() if screen else 768
            # Only pull back offscreen icons when desktop layer is at or near full display resolution
            if self.width() >= (screen_w - 60) and self.height() >= (screen_h - 100):
                usable_h = self.height() - self._bottom_reserve
                offscreen = [
                    b for b in self.buttons
                    if (b.x() + b.width() > self.width()) or (b.y() + b.height() > usable_h)
                ]
                if offscreen:
                    self.snap_buttons_to_grid(offscreen)

    def mousePressEvent(self, event):
        desktop = self.window()
        if desktop and hasattr(desktop, "_hide_flyouts_and_launcher"):
            desktop._hide_flyouts_and_launcher()
        elif desktop and hasattr(desktop, "_hide_flyouts"):
            desktop._hide_flyouts()
            if hasattr(desktop, "launcher") and desktop.launcher and desktop.launcher.isVisible():
                desktop.launcher.animate_close()
        if event.button() == Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            over_button = False
            for btn in self.buttons:
                if btn.geometry().contains(pos):
                    over_button = True
                    break
            if not over_button:
                if not (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                    self.clear_selection()
                    self.setFocus()
                event.ignore()
                return
            else:
                event.ignore()
                return
        super().mousePressEvent(event)

    def selected_buttons(self):
        return [b for b in self.buttons if b.property("selected") is True]

    def clear_selection(self):
        for btn in self.buttons:
            if hasattr(btn, "set_selected"):
                btn.set_selected(False)
            elif btn.property("selected"):
                btn.setProperty("selected", False)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
                btn.update()
            btn.clearFocus()

    def select_button(self, btn):
        if hasattr(btn, "set_selected"):
            btn.set_selected(True)
        elif not btn.property("selected"):
            btn.setProperty("selected", True)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()

    def deselect_button(self, btn):
        if hasattr(btn, "set_selected"):
            btn.set_selected(False)
        elif btn.property("selected"):
            btn.setProperty("selected", False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()
        btn.clearFocus()

    def toggle_button(self, btn):
        if btn.property("selected"):
            self.deselect_button(btn)
        else:
            self.select_button(btn)

    def is_button_selected(self, btn):
        return btn.property("selected") is True

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        mime = event.mimeData()
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        if mime.hasFormat("application/x-vitre-shortcut"):
            raw = mime.data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            if app_info:
                self.add_shortcut_at(app_info, pos)
                event.acceptProposedAction()
                return

        sources = _extract_drag_paths(mime)
        if sources:
            desktop_res = self.desktop_dir.resolve()
            source_set = {s.resolve() for s in sources}
            existing_btn_paths = {b.file_path.resolve() for b in self.buttons if b.file_path}
            all_internal = all(s.resolve() in existing_btn_paths for s in sources)

            if all_internal:
                moved_buttons = [b for b in self.buttons if b.file_path and b.file_path.resolve() in source_set]
                if moved_buttons:
                    base_btn = moved_buttons[0]
                    base_offset = pos - QPoint(base_btn.width() // 2, base_btn.height() // 2)
                    orig_base_pos = base_btn.pos()
                    for btn in moved_buttons:
                        delta = btn.pos() - orig_base_pos
                        new_x = max(8, min(self.width() - btn.width() - 8, base_offset.x() + delta.x()))
                        new_y = max(8, min(self.height() - btn.height() - 8, base_offset.y() + delta.y()))
                        btn.move(new_x, new_y)
                    self.snap_buttons_to_grid(moved_buttons)
                event.acceptProposedAction()
                return
            else:
                valid_sources = [
                    s for s in sources
                    if s.resolve() != desktop_res
                    and not desktop_res.is_relative_to(s.resolve())
                    and s.resolve().parent != desktop_res
                    and s.resolve() not in existing_btn_paths
                ]
                if valid_sources:
                    from src.vitre_files.operations import FileOperations
                    ok = FileOperations.move_items(valid_sources, self.desktop_dir)
                    if ok:
                        self.load_desktop_items()
                    event.acceptProposedAction()
                    return

        super().dropEvent(event)

    def add_shortcut_at(self, app_info: dict, drop_pos: QPoint):
        base_name = app_info.get("name", "App")
        icon = app_info.get("icon", "application-x-executable")
        exec_cmd = app_info.get("exec", "")
        if not exec_cmd:
            return

        import re
        # Dosya adını yerelleşmiş görünen addan değil, gerçek paket/uygulama
        # kimliğinden üret (örn. "vitre-terminal.desktop"). Böylece dil
        # değişiminde `_parse_desktop_file` doğru paketi bulur.
        app_id = (app_info.get("id") or "").strip()
        if app_id:
            slug = re.sub(r'[^a-zA-Z0-9_.\-]', '_', app_id)
        else:
            slug = re.sub(r'[^a-zA-Z0-9_\-]', '_', base_name.lower())
        desktop_file = self.desktop_dir / f"{slug}.desktop"
        idx = 1
        while desktop_file.exists():
            desktop_file = self.desktop_dir / f"{slug}_{idx}.desktop"
            idx += 1

        content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={base_name}\n"
            f"Exec={exec_cmd}\n"
            f"Icon={icon}\n"
            "Terminal=false\n"
        )
        try:
            desktop_file.write_text(content, encoding="utf-8")
        except Exception:
            pass

        btn = DesktopShortcutItem(
            name=base_name,
            icon_name=icon,
            exec_cmd=exec_cmd,
            bridge=self.bridge,
            theme=self.theme,
            layer=self,
            file_path=desktop_file,
            parent=self,
        )
        btn.move(drop_pos.x() - btn.width() // 2, drop_pos.y() - btn.height() // 2)
        btn.show()
        self.buttons.append(btn)
        self.snap_buttons_to_grid([btn])
        self.clear_selection()
        self.select_button(btn)

        from src.vitre_shell.core.config import config
        if config.get("notifications.allEvents", False) and self.bridge and hasattr(self.bridge, "show_notification"):
            self.bridge.show_notification({
                "app_name": "Artan Linux",
                "summary": _("Shortcut Created"),
                "body": base_name,
                "timeout_ms": 10000,
            })

    def remove_shortcut(self, btn: Optional[DesktopShortcutItem] = None):
        selected = self.selected_buttons()
        if btn is None and selected:
            btn = selected[0]

        # Safety check: if removing a special shortcut, toggle setting off instead of trashing path!
        if btn and getattr(btn, "is_special", False):
            from src.vitre_shell.core.config import config
            from src.vitre_shell.core.event_bus import bus
            if btn.special_id == "home":
                config.set("desktop.showHome", False)
                bus.emit("desktop_show_home_changed", False)
            elif btn.special_id == "trash":
                config.set("desktop.showTrash", False)
                bus.emit("desktop_show_trash_changed", False)
            return

        # Show frosted delete confirmation before trashing — matches File Manager flow
        try:
            # If multiple shortcuts selected, confirm all selected instead of single
            targets = []
            if btn in selected and len(selected) > 1:
                targets = [b.file_path for b in selected if b.file_path and b.file_path.exists() and not getattr(b, "is_special", False)]
            elif btn and btn.file_path and btn.file_path.exists() and not getattr(btn, "is_special", False):
                targets = [btn.file_path]
            else:
                targets = []

            if targets:
                from pathlib import Path as _Path
                from PySide6.QtWidgets import QDialog as _QDialog
                from src.vitre_files.dialogs import DeleteConfirmDialog, ProtectedFolderDialog
                from src.vitre_files.operations import FileOperations

                protected_items = [t for t in targets if FileOperations.is_protected_folder(t)]
                if len(protected_items) == len(targets):
                    dlg = ProtectedFolderDialog(protected_items, theme=self.theme, parent=self.window() or self)
                    dlg.exec()
                    return
                elif protected_items:
                    targets = [t for t in targets if not FileOperations.is_protected_folder(t)]
                    if not targets:
                        return

                # Build FileInfo-like list from paths for richer chips
                dlg = DeleteConfirmDialog(targets, theme=self.theme, parent=self.window() or self, is_desktop=True)
                if dlg.exec() != _QDialog.Accepted:
                    return
                # After confirmation, trash all targets
                from src.vitre_files.operations import FileOperations
                FileOperations.trash_or_delete_items(targets)
                if hasattr(self, "bridge") and self.bridge:
                    self.bridge.play_sound("trash")
                # Remove corresponding buttons
                remaining = []
                for b in list(self.buttons):
                    if b.file_path and b.file_path.resolve() in {p.resolve() for p in targets}:
                        b.hide()
                        b.deleteLater()
                    else:
                        remaining.append(b)
                self.buttons = remaining
                self.update()
                return
        except Exception:
            pass
        # Fallback single trash
        if btn.file_path and btn.file_path.exists():
            from src.vitre_files.operations import FileOperations
            FileOperations.trash_or_delete_items([btn.file_path])
            if hasattr(self, "bridge") and self.bridge:
                self.bridge.play_sound("trash")
        if btn in self.buttons:
            self.buttons.remove(btn)
            btn.hide()
            btn.deleteLater()
            self.save_shortcut_positions()
            self.update()

    def update_theme(self):
        for btn in self.buttons:
            btn.update_theme()


# --------------------------------------------------------------------------- #
# Brand Button
# --------------------------------------------------------------------------- #
class BrandButton(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("brandBtn")
        self.setText("Artan")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Application Menu (Super)"))
        self.setIcon(SvgIconHelper.icon("artan", theme.text, 16))
        self.setIconSize(QSize(16, 16))

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Application Menu (Super)"))
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Workspace Capsule Bar
# --------------------------------------------------------------------------- #
class WorkspaceBar(QFrame):
    workspace_changed = Signal(int)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("workspaceBar")
        try:
            from src.vitre_shell.core.config import config
            self._active_ws = int(config.get("workspaces.active", 0))
        except Exception:
            self._active_ws = 0
        self.buttons = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(4)

        for i in range(4):
            btn = QPushButton(str(i + 1))
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _=False, idx=i: self.set_workspace(idx))
            layout.addWidget(btn)
            self.buttons.append(btn)

        self._refresh()

    def set_workspace(self, idx: int):
        if self._active_ws != idx:
            self._active_ws = idx
            self.workspace_changed.emit(idx)
            self._refresh()

    def set_active_index(self, idx: int):
        """Updates the active button indicator without emitting the workspace_changed signal."""
        if self._active_ws != idx and 0 <= idx < len(self.buttons):
            self._active_ws = idx
            self._refresh()

    def _refresh(self):
        for i, btn in enumerate(self.buttons):
            if i == self._active_ws:
                btn.setObjectName("wsBtnActive")
                btn.setFixedSize(28, 20)
            else:
                btn.setObjectName("wsBtn")
                btn.setFixedSize(20, 20)
            btn.style().unpolish(btn)
            btn.style().polish(btn)


# --------------------------------------------------------------------------- #
# Center Clock Capsule
# --------------------------------------------------------------------------- #
class ClockWidget(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("clockWidget")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Calendar & Clock"))

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        # Connect to event bus and VitreLocales for real-time format, config and language updates
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("clock_format_changed", self._on_format_changed)
            bus.subscribe("config_changed", self._on_config_changed)
            bus.subscribe("theme_changed", self._on_theme_changed)
            bus.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

        self._tick()

    def closeEvent(self, event):
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _on_format_changed(self, *args):
        try:
            self._tick()
        except (RuntimeError, Exception):
            pass

    def _on_language_changed(self, *args):
        try:
            from src.vitre_locales import _
            self.setToolTip(_("Calendar & Clock"))
            self._tick()
        except (RuntimeError, Exception):
            pass

    def _on_config_changed(self, key=None, val=None, *args):
        try:
            if key is None or any(k in str(key).lower() for k in ("clock", "date", "panel", "time", "seconds")):
                self._tick()
        except (RuntimeError, Exception):
            pass

    def _on_theme_changed(self, *args):
        try:
            self._tick()
        except (RuntimeError, Exception):
            pass

    def _tick(self):
        try:
            now = QDateTime.currentDateTime()
            try:
                from src.vitre_shell.core.config import config
                show_sec = bool(config.get("panel.showSeconds", False))
                clock_fmt = str(config.get("panel.clockFormat", "24h"))
                date_fmt = str(config.get("panel.dateFormat", "dd.MM.yyyy"))
            except Exception:
                show_sec = bool(self.theme.config.get("panel.showSeconds", False)) if hasattr(self.theme, "config") else False
                clock_fmt = str(self.theme.config.get("panel.clockFormat", "24h")) if hasattr(self.theme, "config") else "24h"
                date_fmt = str(self.theme.config.get("panel.dateFormat", "dd.MM.yyyy")) if hasattr(self.theme, "config") else "dd.MM.yyyy"
            
            if clock_fmt == "12h":
                time_format = "hh:mm:ss AP" if show_sec else "hh:mm AP"
            else:
                time_format = "HH:mm:ss" if show_sec else "HH:mm"

            from src.vitre_locales import format_localized_date, format_localized_time
            date_str = format_localized_date(now, date_fmt)
            time_str = format_localized_time(now, time_format)
            self.setText(f"{time_str}  |  {date_str}")
        except (RuntimeError, Exception):
            pass


# --------------------------------------------------------------------------- #
# Status Pill Capsule
# --------------------------------------------------------------------------- #
class StatusPill(QFrame):
    clicked = Signal()

    def __init__(self, theme, bridge, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.bridge = bridge
        self.setObjectName("statusPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Quick Settings & Control Center"))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 10, 2)
        layout.setSpacing(8)

        self._wifi_on = True
        self._bt_on = False
        self._vol = 65
        self._muted = False
        self._bat_present = True
        self._bat_pct = 88
        self._bat_charging = False

        # Wi-Fi icon
        self.wifi_icon = QLabel()
        self.wifi_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.wifi_icon)

        # Bluetooth icon
        self.bt_icon = QLabel()
        self.bt_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bt_icon)

        # Volume icon
        self.vol_icon = QLabel()
        self.vol_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.vol_icon)

        # Battery icon + percentage text
        self.bat_icon = QLabel()
        self.bat_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bat_icon)

        self.bat_label = QLabel("%88")
        self.bat_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bat_label)

        self._refresh_icons()

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Quick Settings & Control Center"))
        except Exception:
            pass

    def click(self):
        self.clicked.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if self.rect().contains(pos):
                self.clicked.emit()
        else:
            super().mouseReleaseEvent(event)

    def update_theme(self):
        self._refresh_icons()
        self.update()

    def _refresh_icons(self):
        wifi_color = self.theme.text if self._wifi_on else self.theme.text_secondary
        self.wifi_icon.setPixmap(
            SvgIconHelper.pixmap("wifi" if self._wifi_on else "wifi_off", wifi_color, 14)
        )
        bt_color = self.theme.text if self._bt_on else self.theme.text_secondary
        self.bt_icon.setPixmap(
            SvgIconHelper.pixmap("bluetooth", bt_color, 14)
        )
        if self._muted or self._vol == 0:
            vol_name = "volume_mute"
        elif self._vol < 40:
            vol_name = "volume_low"
        else:
            vol_name = "volume_high"
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, self.theme.text, 14, fixed=True))
        self.bat_icon.setPixmap(SvgIconHelper.pixmap("battery", self.theme.text, 14, fixed=True))

    def update_state(self, state: dict):
        # Faz 1: değer değişmediyse pahalı ikon render + label/layout işini atla.
        # (Her snapshot + bus olayında çağrılır; çoğu zaman hiçbir şey değişmez.)
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)

        aud = state.get("audio", {})
        muted = aud.get("muted", False)
        vol = aud.get("volume", 65)

        bat = state.get("battery", {})
        bat_present = bat.get("present", True)
        bat_pct = bat.get("percentage", 88)
        bat_charging = bat.get("charging", False)

        sig = (wifi_on, bt_on, muted, vol, bat_present, bat_pct, bat_charging)
        if sig == getattr(self, "_last_state_sig", None):
            return
        self._last_state_sig = sig

        self._wifi_on = wifi_on
        self._bt_on = bt_on
        self._muted = muted
        self._vol = vol

        self._refresh_icons()

        self._bat_present = bat_present
        if self._bat_present:
            self._bat_pct = bat_pct
            self._bat_charging = bat_charging
            ch_suffix = " ⚡" if self._bat_charging else ""
            self.bat_label.setText(f"%{self._bat_pct}{ch_suffix}")
            self.bat_label.show()
            self.bat_icon.show()
        else:
            self.bat_icon.hide()
            self.bat_label.hide()


# --------------------------------------------------------------------------- #
# Tray Toggle Button (Chevron with open/close state icon)
# --------------------------------------------------------------------------- #
class TrayToggleButton(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("trayBtn")
        self.is_open = False
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("System Tray"))
        self.setIcon(SvgIconHelper.icon("chevron_up", theme.text, 14))
        self.setIconSize(QSize(14, 14))

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("System Tray"))
        except Exception:
            pass

    def set_open(self, is_open: bool):
        self.is_open = is_open
        icon_name = "chevron_down" if is_open else "chevron_up"
        self.setIcon(SvgIconHelper.icon(icon_name, self.theme.text, 14))


# --------------------------------------------------------------------------- #
# Notification Badge Button
# --------------------------------------------------------------------------- #
class NotifBadgeButton(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("notifBtn")
        self._unread_count = 2
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Notification Center"))

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Notification Center"))
        except Exception:
            pass

    def set_unread(self, count: int):
        if self._unread_count != count:
            self._unread_count = count
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw Bell SVG
        bell_pm = SvgIconHelper.pixmap("bell", self.theme.text, 15)
        x = (self.width() - bell_pm.width()) // 2
        y = (self.height() - bell_pm.height()) // 2
        painter.drawPixmap(x, y, bell_pm)

        # Draw red dot if unread notifications exist
        if self._unread_count > 0:
            painter.setPen(QPen(QColor(self.theme.bg), 1.5))
            painter.setBrush(QBrush(QColor(self.theme.danger)))
            painter.drawEllipse(QRectF(self.width() - 8, 3, 6, 6))

        painter.end()


def create_app_drag_pixmap(app: dict, theme) -> tuple[QPixmap, QPoint]:
    """Render a premium semi-transparent floating shortcut preview for dragging to desktop."""
    w, h = 88, 82
    pix = QPixmap(w, h)
    pix.fill(Qt.transparent)

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.setRenderHint(QPainter.TextAntialiasing)

    # 1. Background card with rounded corners & accent border
    bg_rect = QRectF(2, 2, w - 4, h - 4)
    path = QPainterPath()
    path.addRoundedRect(bg_rect, 10, 10)

    # Fill & Border
    accent = theme.accent if theme else "#0078d7"
    painter.fillPath(path, QBrush(QColor(18, 22, 30, 220)))
    border_pen = QPen(QColor(accent), 1.5)
    painter.strokePath(path, border_pen)

    # 2. Draw Icon
    icon_name = app.get("icon", "")
    qicon = QIcon.fromTheme(icon_name)
    if qicon.isNull():
        qicon = QIcon.fromTheme("application-x-executable")
    icon_size = 40
    pm = qicon.pixmap(icon_size, icon_size)
    ix = (w - icon_size) // 2
    iy = 8
    painter.drawPixmap(ix, iy, pm)

    # 3. Draw App Name
    font = QFont("Inter", 9)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor(255, 255, 255, 240))

    name = app.get("name", "App")
    fm = painter.fontMetrics()
    elided = fm.elidedText(name, Qt.ElideRight, w - 12)
    text_rect = QRect(6, 52, w - 12, 24)
    painter.drawText(text_rect, Qt.AlignHCenter | Qt.AlignTop, elided)

    painter.end()
    return pix, QPoint(w // 2, h // 2)


# --------------------------------------------------------------------------- #
# Window Preview Popup (shown on dock hover)
# --------------------------------------------------------------------------- #
class _PreviewCard(QFrame):
    """Clickable, hoverable card inside the window preview popup."""
    clicked = Signal(object)
    closed = Signal(object)

    def __init__(self, container, theme, parent=None):
        super().__init__(parent)
        self.container = container
        self.theme = theme
        self.setObjectName("previewCard")
        self.setFixedSize(184, 142)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMouseTracking(True)
        self._hovered = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 8)
        lay.setSpacing(4)

        # Header: Mini Icon + Title + Close Button
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(4)

        icon_name = getattr(container, "icon_name", "") or getattr(container, "app_id", "app")
        mini_icon = QLabel(self)
        mini_icon.setFixedSize(14, 14)
        mini_icon.setPixmap(SvgIconHelper.icon(icon_name, "#38bdf8", 14).pixmap(14, 14))
        header.addWidget(mini_icon)

        card_title = getattr(container, "title", None) or container.windowTitle() or getattr(container, "app_id", "Window")
        title_lbl = QLabel(card_title, self)
        title_lbl.setObjectName("previewTitle")
        title_lbl.setStyleSheet("color: #f1f5f9; font-size: 11px; font-weight: 600;")
        fm = title_lbl.fontMetrics()
        title_lbl.setText(fm.elidedText(title_lbl.text(), Qt.ElideRight, 130))
        header.addWidget(title_lbl, 1)

        self.close_btn = QPushButton("✕", self)
        self.close_btn.setFixedSize(16, 16)
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setToolTip(_("Close Window") if "_" in globals() else "Close Window")
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #94a3b8;
                border: none;
                border-radius: 8px;
                font-size: 9px;
                font-weight: bold;
                padding: 0px;
            }
            QPushButton:hover {
                background: #ef4444;
                color: #ffffff;
            }
        """)
        self.close_btn.clicked.connect(self._on_close_clicked)
        header.addWidget(self.close_btn)

        lay.addLayout(header)

        # Thumbnail preview
        self._thumb = QLabel(self)
        self._thumb.setFixedSize(168, 104)
        self._thumb.setAlignment(Qt.AlignCenter)
        self._thumb.setStyleSheet("background: rgba(0, 0, 0, 0.25); border-radius: 6px;")

        pixmap = getattr(container, "_cached_preview_pixmap", None)
        if pixmap is None or pixmap.isNull():
            try:
                if container.isVisible() and container.width() > 0 and container.height() > 0:
                    pixmap = container.grab()
            except Exception:
                pixmap = None

        if pixmap and not pixmap.isNull() and pixmap.width() > 0:
            scaled = pixmap.scaled(168, 104, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            cropped = scaled.copy(
                max(0, (scaled.width() - 168) // 2),
                max(0, (scaled.height() - 104) // 2),
                168, 104,
            )
            self._thumb.setPixmap(cropped)
        else:
            fallback_icon = SvgIconHelper.icon(icon_name, "#38bdf8", 36)
            self._thumb.setPixmap(fallback_icon.pixmap(36, 36))

        lay.addWidget(self._thumb, 0, Qt.AlignCenter)

        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; }"
        )

    def _on_close_clicked(self):
        self.closed.emit(self.container)
        if hasattr(self.container, "close_window"):
            self.container.close_window()
        elif hasattr(self.container, "reject"):
            self.container.reject()
        elif hasattr(self.container, "close"):
            self.container.close()

    def enterEvent(self, event):
        self._hovered = True
        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.12); border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 8px; }"
        )
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.setStyleSheet(
            "#previewCard { background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; }"
        )
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.container)
        super().mousePressEvent(event)


class WindowPreviewPopup(QFrame):
    """Floating popup that shows live window previews positioned directly above the dockbar icon."""
    window_clicked = Signal(object)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("windowPreviewPopup")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        self._cards = []
        self._anchor_widget = None
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._check_hide)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 10, 10, 10)
        self._layout.setSpacing(8)
        self.hide()

    def show_previews(self, windows, anchor: Union[QWidget, QPoint]):
        self._hide_timer.stop()

        # Hide any tooltip immediately when preview is opened
        try:
            from src.vitre_shell.qvitre.tooltip import VitreToolTipManager
            VitreToolTipManager.hide_tooltip(immediate=True)
        except Exception:
            pass
        QToolTip.hideText()

        if self._anchor_widget and self._anchor_widget != anchor:
            if hasattr(self._anchor_widget, "_preview_visible"):
                self._anchor_widget._preview_visible = False

        if isinstance(anchor, QWidget):
            self._anchor_widget = anchor
            if hasattr(self._anchor_widget, "_preview_visible"):
                self._anchor_widget._preview_visible = True
        else:
            self._anchor_widget = None

        for c in self._cards:
            c.hide()
            c.setParent(None)
            c.deleteLater()
        self._cards.clear()
        while self._layout.count():
            child = self._layout.takeAt(0)
            w = child.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if not windows:
            self.hide()
            return

        for win in windows:
            card = _PreviewCard(win, self.theme, self)
            card.clicked.connect(self._on_card_clicked)
            card.closed.connect(lambda c=win: self._on_card_closed(c))
            self._cards.append(card)
            self._layout.addWidget(card)

        num_cards = len(windows)
        pop_w = 20 + num_cards * 184 + max(0, num_cards - 1) * 8
        pop_h = 162
        self.setFixedSize(pop_w, pop_h)
        self._layout.activate()

        desktop = self.parent() or (self._anchor_widget.window() if self._anchor_widget else None)

        if isinstance(anchor, QWidget) and desktop:
            btn_pos = anchor.mapTo(desktop, QPoint(0, 0))
            icon_center_x = btn_pos.x() + anchor.width() // 2
            icon_top_y = btn_pos.y()

            # Center horizontally on the dock app icon
            px = icon_center_x - pop_w // 2
            margin = 8
            max_x = max(margin, desktop.width() - pop_w - margin)
            px = max(margin, min(px, max_x))

            # Position directly above the dockbar
            spacing = 8
            py = icon_top_y - pop_h - spacing
            if py < margin:
                # Dock is at top or not enough space above: position below icon
                py = icon_top_y + anchor.height() + spacing

            self.move(int(px), int(py))
        elif isinstance(anchor, QPoint):
            px = anchor.x() - pop_w // 2
            py = anchor.y() - pop_h - 8
            if desktop:
                margin = 8
                px = max(margin, min(px, desktop.width() - pop_w - margin))
                py = max(margin, min(py, desktop.height() - pop_h - margin))
            self.move(int(px), int(py))
        elif self._anchor_widget:
            g_pos = self._anchor_widget.mapToGlobal(QPoint(self._anchor_widget.width() // 2, 0))
            px = g_pos.x() - pop_w // 2
            py = g_pos.y() - pop_h - 8
            self.move(int(px), int(py))

        self.show()
        self.raise_()
        self.update()

    def _on_card_closed(self, container):
        desktop = self.parent() or (self._anchor_widget.window() if self._anchor_widget else None)
        if desktop and hasattr(desktop, "window_manager") and self._anchor_widget:
            remaining = [
                c for c in desktop.window_manager.containers
                if c != container and hasattr(self._anchor_widget, "_matches_app") and self._anchor_widget._matches_app(c.app_id or "")
            ]
            if remaining:
                self.show_previews(remaining, self._anchor_widget)
                return
        self.hide()

    def _on_card_clicked(self, container):
        self.hide()
        self.window_clicked.emit(container)

    def enterEvent(self, event):
        self._hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.schedule_hide(250)
        super().leaveEvent(event)

    def schedule_hide(self, delay_ms: int = 300):
        self._hide_timer.start(delay_ms)

    def _check_hide(self):
        if not self.isVisible():
            return
        if self.underMouse():
            return
        if self._anchor_widget is not None and self._anchor_widget.underMouse():
            return
        self.hide()
        if self._anchor_widget and hasattr(self._anchor_widget, "_preview_visible"):
            self._anchor_widget._preview_visible = False

    def hideEvent(self, event):
        if self._anchor_widget and hasattr(self._anchor_widget, "_preview_visible"):
            self._anchor_widget._preview_visible = False
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Frosted dark acrylic glass container
        bg_color = QColor(18, 20, 28, 240)
        border_color = QColor(255, 255, 255, 30)

        painter.setPen(QPen(border_color, 1))
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        painter.end()


# --------------------------------------------------------------------------- #
# Dock App Icon Button (42x42px with active running indicator dot)
# --------------------------------------------------------------------------- #
def _normalize_pin_id(pid: str) -> str:
    """Normalizes app ids for pinned/running comparisons (strips .desktop, case)."""
    return (pid or "").replace(".desktop", "").strip().lower()


class DockAppButton(QPushButton):
    def __init__(self, app: dict, theme=None, parent=None, icon_size: int = 28):
        super().__init__(parent)
        self.app = app
        if theme is None:
            from src.vitre_shell.theme import Theme
            from src.vitre_shell.core.config import config as app_config
            theme = Theme(app_config)
        self.theme = theme
        self.icon_size = icon_size
        self.setObjectName("dockAppBtn")
        self.running = False
        self.instance_count = 0
        self._is_active = False
        self.setFixedSize(42, 42)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(app.get("name", ""))
        self.setMouseTracking(True)

        # True when auto-added for a running app that is NOT pinned.
        self._transient = False
        self._drag_start_pos = None
        self._preview_popup = None
        self._preview_visible = False
        self.update_icon(icon_size)

    def update_icon(self, size: Optional[int] = None):
        """Refreshes dock icon honoring the active icon theme."""
        if size is not None:
            self.icon_size = size
        sz = getattr(self, "icon_size", 28)
        icon_name = self.app.get("icon", "") or self.app.get("exec", "") or self.app.get("name", "")
        icon_col = SvgIconHelper.get_theme_color(icon_name, "#38bdf8")
        self.qicon = SvgIconHelper.icon(icon_name, icon_col, sz)
        self.setIcon(self.qicon)
        self.setIconSize(QSize(sz, sz))
        self.update()

    def set_running(self, running_or_count: Union[bool, int]):
        if isinstance(running_or_count, bool):
            count = 1 if running_or_count else 0
        else:
            count = max(0, int(running_or_count))
        if self.instance_count != count or self.running != (count > 0):
            self.instance_count = count
            self.running = (count > 0)
            self.update()

    def set_active_app(self, active: bool):
        if self._is_active != active:
            self._is_active = active
            self.update()

    def event(self, event):
        if event.type() == QEvent.ToolTip:
            # If app has running windows or preview is visible, do not show native tooltip
            if self.instance_count > 0 or getattr(self, "_preview_visible", False):
                event.accept()
                return True
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup and popup.isVisible():
                if getattr(popup, "_anchor_widget", None) == self:
                    event.accept()
                    return True
        return super().event(event)

    def enterEvent(self, event):
        if self.instance_count > 0:
            self._show_window_preview()
        else:
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None)
            if popup and popup.isVisible():
                popup.hide()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._schedule_hide_preview()
        super().leaveEvent(event)

    def _matches_app(self, check_id: str) -> bool:
        if not check_id:
            return False
        app_id = self.app.get("id", "")
        aid_clean = app_id.replace(".desktop", "").replace("org.gnome.", "").lower()
        w_clean = check_id.lower()
        return (
            aid_clean in w_clean or w_clean in aid_clean or
            ("terminal" in aid_clean and "terminal" in w_clean) or
            ("files" in aid_clean and "files" in w_clean) or
            ("nautilus" in aid_clean and "files" in w_clean) or
            ("settings" in aid_clean and "settings" in w_clean) or
            ("store" in aid_clean and "store" in w_clean)
        )

    def _show_window_preview(self):
        # Hide any existing tooltip bubble immediately
        try:
            from src.vitre_shell.qvitre.tooltip import VitreToolTipManager
            VitreToolTipManager.hide_tooltip(immediate=True)
        except Exception:
            pass
        QToolTip.hideText()

        desktop = self.window()
        if not desktop or not hasattr(desktop, "window_manager"):
            return
        wm = desktop.window_manager
        all_containers = wm.containers if hasattr(wm, "containers") else []
        active_ws = getattr(wm, "active_workspace", 0)
        matched_containers = [
            c for c in all_containers
            if self._matches_app(c.app_id or "") and getattr(c, "workspace", 0) == active_ws
        ]
        if not matched_containers:
            return

        windows = []
        for c in matched_containers:
            windows.append(c)
            for dlg in getattr(c, "child_dialogs", []):
                if dlg and (dlg.isVisible() or not dlg.isHidden()) and dlg not in windows:
                    windows.append(dlg)

        # Shared popup per desktop instance
        popup = getattr(desktop, "_dock_preview_popup", None)
        if popup is None:
            popup = WindowPreviewPopup(self.theme, desktop)
            desktop._dock_preview_popup = popup

        self._preview_popup = popup
        try:
            self._preview_popup.window_clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self._preview_popup.window_clicked.connect(self._on_preview_clicked)
        self._preview_popup.show_previews(windows, self)
        self._preview_visible = True

    def _schedule_hide_preview(self):
        if self._preview_popup is not None:
            self._preview_popup.schedule_hide(250)

    def _really_hide_preview(self):
        if self._preview_popup is not None:
            self._preview_popup._check_hide()

    def _on_preview_clicked(self, container):
        if container:
            desktop = self.window()
            if desktop and hasattr(desktop, "window_manager"):
                target_ws = getattr(container, "workspace", None)
                if target_ws is not None and getattr(desktop.window_manager, "active_workspace", 0) != target_ws:
                    desktop.window_manager.set_workspace(target_ws)
                desktop.window_manager.activate_window(container)
            elif hasattr(container, "activate"):
                container.activate()
            elif hasattr(container, "activateWindow"):
                container.activateWindow()
                container.raise_()

    def _base_exec(self):
        exec_name = self.app.get("exec", "")
        return exec_name.split()[0] if exec_name else exec_name

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            self.update()
        elif event.button() == Qt.MiddleButton:
            desktop = self.window()
            exec_name = self.app.get("exec", "")
            if hasattr(desktop, "open_embedded_app"):
                desktop.open_embedded_app(exec_name)
            elif hasattr(desktop, "bridge"):
                desktop.bridge.launch_app(exec_name)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_pos", None) is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                drag = QDrag(self)
                mime = QMimeData()
                data = json.dumps({
                    "id": self.app.get("id", ""),
                    "name": self.app.get("name", ""),
                    "icon": self.app.get("icon", ""),
                    "exec": self.app.get("exec", ""),
                })
                mime.setData("application/x-vitre-shortcut", data.encode("utf-8"))
                mime.setText(self.app.get("name", ""))
                drag.setMimeData(mime)
                pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
                drag.setPixmap(pix)
                drag.setHotSpot(hotspot)
                self.setDown(False)
                self.update()
                drag.exec(Qt.CopyAction | Qt.MoveAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start_pos = None
        self.update()
        super().mouseReleaseEvent(event)

    def _owning_dock(self):
        """Walks up the parent chain to find the Dock/Panel hosting this button."""
        obj = self.parent()
        while obj is not None:
            if isinstance(obj, (Dock, Panel)) and hasattr(obj, "app_buttons"):
                return obj
            obj = obj.parent() if hasattr(obj, "parent") else None
        return None

    def _set_pinned(self, pin: bool):
        owner = self._owning_dock()
        if owner is not None and hasattr(owner, "set_pinned"):
            owner.set_pinned(self.app.get("id", ""), pin)

    def contextMenuEvent(self, event):
        from src.vitre_shell.qvitre.menu import QVitreMenu
        from src.vitre_shell.i18n import _
        menu = QVitreMenu(theme=getattr(self, "theme", None), parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        exec_name = self.app.get("exec", "")
        app_id = self.app.get("id", "")
        desktop = self.window()

        try:
            from src.vitre_shell.window_manager.manager import SINGLE_INSTANCE_APPS
            is_single_instance = _normalize_pin_id(app_id) in {_normalize_pin_id(s) for s in SINGLE_INSTANCE_APPS}
        except Exception:
            is_single_instance = False

        # Tek pencereli uygulamalarda (Ayarlar, Mağaza) "yeni pencere" anlamsız:
        # zaten açıksa mevcut pencereye odaklanılır, menüde gösterilmez.
        if not is_single_instance:
            menu.add_action(
                _('Open in New Window'),
                lambda: desktop.open_embedded_app(exec_name, force_new=True) if hasattr(desktop, "open_embedded_app") else desktop.bridge.launch_app(exec_name),
                icon_name="plus",
            )

        if self.instance_count > 0:
            menu.add_action(
                _('Close All') if self.instance_count > 1 else _('Close Window'),
                lambda: desktop.window_manager.close_app(
                    app_id,
                    workspace=getattr(desktop.window_manager, "active_workspace", None)
                ) if hasattr(desktop, "window_manager") else None,
                icon_name="window_close",
            )

        owner = self._owning_dock()
        if owner is not None and hasattr(owner, "is_pinned"):
            if any(not a.isSeparator() for a in menu.actions()):
                menu.add_separator()
            if owner.is_pinned(app_id):
                menu.add_action(
                    _('Unpin from Dock'),
                    lambda: self._set_pinned(False),
                    icon_name="pin",
                )
            else:
                menu.add_action(
                    _('Pin to Dock'),
                    lambda: self._set_pinned(True),
                    icon_name="pin",
                )

        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        menu.exec(gp)
        event.accept()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        is_pressed = self.isDown()

        if self._is_active:
            painter.setPen(Qt.NoPen)
            accent = QColor(self.theme.accent)
            accent.setAlpha(50 if is_pressed else 40)
            painter.setBrush(QBrush(accent))
            margin_adj = 4 if is_pressed else 2
            painter.drawRoundedRect(self.rect().adjusted(margin_adj, margin_adj, -margin_adj, -margin_adj), 7 if is_pressed else 8, 7 if is_pressed else 8)
        elif is_pressed:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 25))
            painter.drawRoundedRect(self.rect().adjusted(3, 3, -3, -3), 7, 7)

        # Scale down slightly when mouse is held down for tactile click feedback
        icon_size = 23 if is_pressed else 28
        pixmap = self.qicon.pixmap(icon_size, icon_size)
        x = (self.width() - icon_size) // 2
        y = (self.height() - icon_size) // 2 - (2 if self.instance_count > 0 else 0) + (1 if is_pressed else 0)
        painter.drawPixmap(x, y, pixmap)

        if self.instance_count > 0:
            painter.setPen(Qt.NoPen)
            accent_col = QColor(self.theme.accent)
            painter.setBrush(QBrush(accent_col))

            dot_y = self.height() - (4.0 if is_pressed else 5.0)
            if self.instance_count == 1:
                dot_w = 4.0
                dot_h = 4.0
                dot_x = (self.width() - dot_w) / 2.0
                painter.drawEllipse(QRectF(dot_x, dot_y, dot_w, dot_h))
            elif self.instance_count == 2:
                dot_w = 3.5
                dot_h = 3.5
                spacing = 3.5
                total_w = 2 * dot_w + spacing
                start_x = (self.width() - total_w) / 2.0
                painter.drawEllipse(QRectF(start_x, dot_y, dot_w, dot_h))
                painter.drawEllipse(QRectF(start_x + dot_w + spacing, dot_y, dot_w, dot_h))
            else:
                dot_w = 3.2
                dot_h = 3.2
                spacing = 2.5
                num_dots = min(self.instance_count, 3)
                total_w = num_dots * dot_w + (num_dots - 1) * spacing
                start_x = (self.width() - total_w) / 2.0
                for i in range(num_dots):
                    painter.drawEllipse(QRectF(start_x + i * (dot_w + spacing), dot_y, dot_w, dot_h))

        painter.end()


# --------------------------------------------------------------------------- #
# Dock (Centered Floating App Dock)
# --------------------------------------------------------------------------- #
class Dock(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("bottomDock")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.size_hint = theme.dock_height
        self.setFixedHeight(self.size_hint)

        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(8, 4, 8, 4)
        self.main_layout.setSpacing(0)

        self.container = QWidget(self)
        self.dock_layout = QHBoxLayout(self.container)
        self.dock_layout.setContentsMargins(0, 0, 0, 0)
        self.dock_layout.setSpacing(6)

        self.app_buttons = {}
        for app in self._all_apps():
            btn = DockAppButton(app, theme, self)
            btn.clicked.connect(lambda _=False, e=app.get("exec", ""): self._on_app_clicked(e))
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

        self.main_layout.addStretch(1)
        self.main_layout.addWidget(self.container)
        self.main_layout.addStretch(1)
        self.update_alignment()

        # Subscribe to icon theme changes for live dock update
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
        except Exception:
            pass

    def _on_icon_theme_changed(self, theme_id=None):
        """Live updates dock buttons when icon theme changes."""
        for btn in self.findChildren(DockAppButton):
            btn.update_icon()

    def update_alignment(self):
        dock_width = self.theme.config.get("panel.dockWidth", "full") if hasattr(self.theme, "config") else "full"
        app_align = self.theme.config.get("panel.appAlign", "center") if hasattr(self.theme, "config") else "center"
        if dock_width == "full":
            left_s = 1 if app_align in ("center", "right") else 0
            right_s = 1 if app_align in ("center", "left") else 0
            self.main_layout.setStretch(0, left_s)
            self.main_layout.setStretch(2, right_s)
        else:
            self.main_layout.setStretch(0, 0)
            self.main_layout.setStretch(2, 0)

    def _on_app_clicked(self, exec_name: str):
        base_exec = exec_name.split()[0] if exec_name else exec_name
        desktop = self.window()
        if desktop and hasattr(desktop, "toggle_embedded_app"):
            if desktop.toggle_embedded_app(base_exec):
                return
            if desktop.toggle_embedded_app(exec_name):
                return
        if desktop and hasattr(desktop, "bridge"):
            desktop.bridge.launch_app(exec_name)

    def update_active_app(self, app_id):
        if not app_id:
            for btn in self.app_buttons.values():
                btn.set_active_app(False)
            return
        aid = app_id.lower()
        for btn_id, btn in self.app_buttons.items():
            bid = btn_id.lower()
            match = (bid in aid or aid in bid or
                     ("terminal" in bid and "terminal" in aid) or
                     ("files" in bid and "files" in aid) or
                     ("settings" in bid and "settings" in aid) or
                     ("store" in bid and "store" in aid))
            btn.set_active_app(match)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self.container.mapFrom(self, pos)
                self.reorder_app_button(app_id, pos_in_c.x())
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self.container.mapFrom(self, pos)
                self.reorder_app_button(app_id, pos_in_c.x())
                self._save_dock_order()
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def reorder_app_button(self, app_id: str, drop_x: int):
        dragged_btn = self.app_buttons.get(app_id)
        if not dragged_btn:
            return

        lay = self.dock_layout
        count = lay.count()
        if count <= 1:
            return

        target_idx = 0
        for i in range(count):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if w and w is not dragged_btn:
                btn_center = w.x() + w.width() // 2
                if drop_x > btn_center:
                    target_idx = i + 1
                else:
                    target_idx = i
                    break

        target_idx = max(0, min(count - 1, target_idx))
        current_idx = lay.indexOf(dragged_btn)
        if current_idx != -1 and current_idx != target_idx:
            lay.removeWidget(dragged_btn)
            lay.insertWidget(target_idx, dragged_btn)

    def _save_dock_order(self):
        lay = self.dock_layout
        new_pinned = []
        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if isinstance(w, DockAppButton) and hasattr(w, "app"):
                if getattr(w, "_transient", False):
                    continue
                app_id = w.app.get("id", "")
                if app_id:
                    new_pinned.append(app_id)
        if hasattr(self.theme, "config"):
            self.theme.config.set("dock.pinnedApps", new_pinned)

    def _pinned_ids(self):
        try:
            return list(self.theme.config.get("dock.pinnedApps", []))
        except Exception:
            return []

    def is_pinned(self, app_id: str) -> bool:
        norm = _normalize_pin_id(app_id)
        return any(_normalize_pin_id(p) == norm for p in self._pinned_ids())

    def set_pinned(self, app_id: str, pin: bool):
        """Pins/unpins an app and syncs the visible buttons."""
        try:
            cfg = self.theme.config
        except Exception:
            return
        pinned = self._pinned_ids()
        norm = _normalize_pin_id(app_id)
        if pin:
            if not any(_normalize_pin_id(p) == norm for p in pinned):
                pinned.append(app_id)
        else:
            pinned = [p for p in pinned if _normalize_pin_id(p) != norm]
        try:
            cfg.set("dock.pinnedApps", pinned)
            cfg.save()
        except Exception:
            pass
        btn = self._find_button(app_id)
        if btn is not None:
            if pin:
                btn._transient = False
            elif btn.instance_count == 0:
                self._remove_button(app_id)
            else:
                btn._transient = True

    def _find_button(self, app_id: str):
        for btn in list(self.app_buttons.values()):
            try:
                if btn._matches_app(app_id):
                    return btn
            except Exception:
                continue
        return None

    def ensure_running_button(self, app_dict: dict):
        """Adds a transient button for a running app that has none. Returns the button."""
        aid = (app_dict or {}).get("id", "")
        if not aid:
            return None
        existing = self._find_button(aid)
        if existing is not None:
            return existing
        btn = DockAppButton(dict(app_dict), self.theme, self)
        btn._transient = True
        btn.clicked.connect(lambda _=False, e=app_dict.get("exec", ""): self._on_app_clicked(e))
        self.dock_layout.addWidget(btn)
        self.app_buttons[aid] = btn
        return btn

    def _remove_button(self, app_id: str) -> bool:
        target = None
        target_key = None
        for key, btn in list(self.app_buttons.items()):
            try:
                if btn._matches_app(app_id):
                    target, target_key = btn, key
                    break
            except Exception:
                continue
        if target is None:
            return False
        try:
            self.dock_layout.removeWidget(target)
            target.hide()
            target.deleteLater()
        except Exception:
            pass
        try:
            del self.app_buttons[target_key]
        except KeyError:
            pass
        return True

    def prune_idle_transient_buttons(self):
        """Removes transient buttons that are neither pinned nor running."""
        for key, btn in list(self.app_buttons.items()):
            try:
                if (getattr(btn, "_transient", False)
                        and btn.instance_count == 0
                        and not self.is_pinned(btn.app.get("id", ""))):
                    self._remove_button(btn.app.get("id", ""))
            except Exception:
                continue

    def sizeHint(self):
        count = len(self.app_buttons)
        w = 16 + (count * 42) + ((count - 1) * 6) if count else 120
        return QSize(max(w, 120), self.size_hint)

    def _all_apps(self):
        from src.vitre_shell.services.apps_manager import apps_manager
        pinned = self.theme.config.get("dock.pinnedApps", [])
        app_map = {a["id"]: a for a in apps_manager.apps}
        matched = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched.append(app_map[pid])
            elif cleaned in app_map:
                matched.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if (cleaned in aid or cleaned in aname or
                        (cleaned == "nautilus" and "files" in aid) or
                        (cleaned == "systemmonitor" and ("sysmon" in aid or "sysman" in aid)) or
                        (cleaned == "firefox" and "browser" in aid)):
                        if a not in matched:
                            matched.append(a)
                            break
        return matched or apps_manager.apps

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Panel (Top Floating Bar & Unified Single Bottom Bar)
# --------------------------------------------------------------------------- #
class Panel(QFrame):
    open_launcher = Signal()
    toggle_tray = Signal()
    toggle_quick_settings = Signal()
    toggle_calendar = Signal()
    toggle_notifications = Signal()

    def __init__(self, bridge, theme, variant="single_bottom", parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.variant = variant
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._vol = None

        if variant == "top":
            self.setObjectName("topPanel")
            self.height_hint = theme.panel_height
            self.setFixedHeight(self.height_hint)
        else:
            self.setObjectName("singleBottomPanel")
            self.height_hint = theme.dock_height
            self.setFixedHeight(self.height_hint)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)

        # ==================== LEFT SECTION ====================
        self.brand_btn = BrandButton(theme, self)
        self.brand_btn.clicked.connect(self.open_launcher)
        layout.addWidget(self.brand_btn)

        if variant == "top":
            self.workspaces = WorkspaceBar(theme, self)
            layout.addWidget(self.workspaces)
            try:
                from src.vitre_shell.core.config import config
                hide_ws = bool(config.get("panel.hideWorkspaces", not config.get("panel.showWorkspaces", True)))
                self.workspaces.setVisible(not hide_ws)
            except Exception:
                pass

        # ==================== CENTER SECTION ====================
        layout.addStretch(1)

        if variant == "top":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)
        else:
            self.dock_container = QWidget(self)
            self.dock_layout = QHBoxLayout(self.dock_container)
            self.dock_layout.setContentsMargins(0, 0, 0, 0)
            self.dock_layout.setSpacing(6)
            self._build_dock_apps()
            layout.addWidget(self.dock_container)

        layout.addStretch(1)

        # ==================== RIGHT SECTION ====================
        # System Tray Chevron
        self.tray_btn = TrayToggleButton(theme, self)
        self.tray_btn.clicked.connect(self.toggle_tray)
        layout.addWidget(self.tray_btn)

        # Quick Status Pill
        self.status_pill = StatusPill(theme, bridge, self)
        self.status_pill.clicked.connect(self.toggle_quick_settings)
        layout.addWidget(self.status_pill)

        # Notification Bell
        self.notif_btn = NotifBadgeButton(theme, self)
        self.notif_btn.clicked.connect(self.toggle_notifications)
        layout.addWidget(self.notif_btn)

        if variant == "single_bottom":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)

        # Normalize every panel control to a uniform height
        if self.variant == "top":
            inner_h = max(26, self.height_hint - 20)  # e.g. 50 -> 30, 44 -> 26
            icon_h = inner_h
        else:
            inner_h = max(32, self.height_hint - 10)  # e.g. 52 -> 42
            icon_h = inner_h
        for w in (self.brand_btn, self.clock, self.status_pill, getattr(self, "workspaces", None)):
            if w is not None:
                w.setFixedHeight(inner_h)
        for w in (self.tray_btn, self.notif_btn):
            w.setFixedSize(icon_h, icon_h)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

    def _build_dock_apps(self):
        from src.vitre_shell.services.apps_manager import apps_manager
        pinned = self.theme.config.get("dock.pinnedApps", [])
        
        app_map = {}
        for a in apps_manager.apps:
            app_map[a["id"]] = a
            app_map[f"{a['id']}.desktop"] = a

        matched_apps = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched_apps.append(app_map[pid])
            elif cleaned in app_map:
                matched_apps.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if (cleaned in aid or cleaned in aname or
                        (cleaned == "nautilus" and "files" in aid) or
                        (cleaned == "systemmonitor" and ("sysmon" in aid or "sysman" in aid)) or
                        (cleaned == "firefox" and "browser" in aid)):
                        if a not in matched_apps:
                            matched_apps.append(a)
                            break

        if not matched_apps:
            matched_apps = apps_manager.apps

        self.app_buttons = {}
        dock_icon_h = self.theme.dock_height - 6
        for app in matched_apps:
            btn = self._make_dock_button(app, dock_icon_h)
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

    def _make_dock_button(self, app: dict, icon_h: int = None):
        btn = DockAppButton(app, self.theme, self)
        if icon_h is not None:
            btn.setFixedSize(icon_h, icon_h)
        btn.clicked.connect(lambda _=False, e=app.get("exec", ""): self.bridge.launch_app(e))
        return btn

    def _pinned_ids(self):
        try:
            return list(self.theme.config.get("dock.pinnedApps", []))
        except Exception:
            return []

    def is_pinned(self, app_id: str) -> bool:
        norm = _normalize_pin_id(app_id)
        return any(_normalize_pin_id(p) == norm for p in self._pinned_ids())

    def set_pinned(self, app_id: str, pin: bool):
        """Pins/unpins an app and syncs the visible buttons."""
        try:
            cfg = self.theme.config
        except Exception:
            return
        pinned = self._pinned_ids()
        norm = _normalize_pin_id(app_id)
        if pin:
            if not any(_normalize_pin_id(p) == norm for p in pinned):
                pinned.append(app_id)
        else:
            pinned = [p for p in pinned if _normalize_pin_id(p) != norm]
        try:
            cfg.set("dock.pinnedApps", pinned)
            cfg.save()
        except Exception:
            pass
        btn = self._find_button(app_id)
        if btn is not None:
            if pin:
                btn._transient = False
            elif btn.instance_count == 0:
                self._remove_button(app_id)
            else:
                btn._transient = True

    def _find_button(self, app_id: str):
        for btn in list(getattr(self, "app_buttons", {}).values()):
            try:
                if btn._matches_app(app_id):
                    return btn
            except Exception:
                continue
        return None

    def ensure_running_button(self, app_dict: dict):
        """Adds a transient button for a running app that has none. Returns the button."""
        aid = (app_dict or {}).get("id", "")
        if not aid:
            return None
        existing = self._find_button(aid)
        if existing is not None:
            return existing
        btn = self._make_dock_button(dict(app_dict), getattr(self.theme, "dock_height", 52) - 6)
        btn._transient = True
        self.dock_layout.addWidget(btn)
        self.app_buttons[aid] = btn
        return btn

    def _remove_button(self, app_id: str) -> bool:
        target = None
        target_key = None
        for key, btn in list(getattr(self, "app_buttons", {}).items()):
            try:
                if btn._matches_app(app_id):
                    target, target_key = btn, key
                    break
            except Exception:
                continue
        if target is None:
            return False
        try:
            self.dock_layout.removeWidget(target)
            target.hide()
            target.deleteLater()
        except Exception:
            pass
        try:
            del self.app_buttons[target_key]
        except KeyError:
            pass
        return True

    def prune_idle_transient_buttons(self):
        """Removes transient buttons that are neither pinned nor running."""
        for key, btn in list(getattr(self, "app_buttons", {}).items()):
            try:
                if (getattr(btn, "_transient", False)
                        and btn.instance_count == 0
                        and not self.is_pinned(btn.app.get("id", ""))):
                    self._remove_button(btn.app.get("id", ""))
            except Exception:
                continue

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))

    def update_theme(self):
        if hasattr(self, "brand_btn") and self.brand_btn:
            self.brand_btn.setIcon(SvgIconHelper.icon("artan", self.theme.text, 16))
        if hasattr(self, "tray_btn") and self.tray_btn:
            icon_name = "chevron_down" if getattr(self.tray_btn, "is_open", False) else "chevron_up"
            self.tray_btn.setIcon(SvgIconHelper.icon(icon_name, self.theme.text, 14))
        if hasattr(self, "status_pill") and self.status_pill:
            self.status_pill.update_theme()
        if hasattr(self, "notif_btn") and self.notif_btn:
            self.notif_btn.update()
        if hasattr(self, "workspaces") and self.workspaces:
            self.workspaces._refresh()
        if hasattr(self, "power_btn") and self.power_btn:
            self.power_btn.setIcon(SvgIconHelper.icon("power", self.theme.accent, 16))
        self.update()

    def update_state(self, state: dict):
        if hasattr(self, "status_pill"):
            self.status_pill.update_state(state)
        if hasattr(self, "notif_btn"):
            notif = state.get("notifications", {})
            self.notif_btn.set_unread(notif.get("count", 2))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return
        cur = self._vol or 65
        new = max(0, min(150, cur + (5 if delta > 0 else -5)))
        self._vol = new
        self.bridge.set_volume(new)

    def mousePressEvent(self, event):
        event.accept()

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()


# --------------------------------------------------------------------------- #
# System Tray Flyout (#tray-panel-top)
# --------------------------------------------------------------------------- #
class SystemTrayFlyout(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("trayPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(340, 190)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(6)

        # Header
        self.lbl_title = QLabel(_("System Tray"))
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.text};")
        root.addWidget(self.lbl_title)

        self.lbl_sub = QLabel(_("Running in background"))
        self.lbl_sub.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        root.addWidget(self.lbl_sub)

        # Divider line
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {theme.border}; margin-top: 4px; margin-bottom: 4px;")
        root.addWidget(div)

        # Empty state message
        self.empty_lbl = QLabel(_("No running applications"), alignment=Qt.AlignCenter)
        self.empty_lbl.setStyleSheet(f"color: {theme.text_muted}; font-size: 12.5px; padding: 16px;")
        root.addWidget(self.empty_lbl, 1)

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def retranslate_ui(self, *args):
        try:
            self.lbl_title.setText(_("System Tray"))
            self.lbl_sub.setText(_("Running in background"))
            self.empty_lbl.setText(_("No running applications"))
        except Exception:
            pass

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Quick Settings Tile Component (Icon + Title + Subtitle)
# --------------------------------------------------------------------------- #
class QuickTile(QPushButton):
    def __init__(self, icon_name: str, title: str, subtitle: str, active: bool, theme, parent=None, cols: int = 2):
        super().__init__(parent)
        self.theme = theme
        self.icon_name = icon_name
        self.title = title
        self.subtitle = subtitle
        self.active = active
        self.cols = cols
        self.setCursor(QCursor(Qt.PointingHandCursor))

        self.icon_lbl = QLabel()
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("tileTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setObjectName("tileSub")
        self.sub_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.set_columns(cols)
        self._apply_style()

    def set_columns(self, cols: int):
        self.cols = cols
        old_l = self.layout()
        if old_l is not None:
            def _detach(layout):
                while layout.count():
                    it = layout.takeAt(0)
                    if it.widget():
                        it.widget().setParent(self)
                    elif it.layout():
                        _detach(it.layout())
            _detach(old_l)
            dummy = QWidget()
            dummy.setLayout(old_l)
            del dummy

        self._refresh_icon()

        if cols == 1:
            # 1. Liste Modu: Liste gibi alt alta
            self.setFixedHeight(44)
            self.setMinimumWidth(0)
            self.setMaximumWidth(16777215)
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

            layout = QHBoxLayout(self)
            layout.setContentsMargins(12, 4, 14, 4)
            layout.setSpacing(10)

            self.icon_lbl.setFixedSize(22, 22)
            layout.addWidget(self.icon_lbl)

            self.title_lbl.setMaximumWidth(16777215)
            self.sub_lbl.setMaximumWidth(16777215)
            self.title_lbl.setWordWrap(False)
            self.title_lbl.setStyleSheet("font-size: 12.5px; font-weight: 700; background: transparent;")
            self.title_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            layout.addWidget(self.title_lbl)

            layout.addStretch(1)

            self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent;")
            self.sub_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            layout.addWidget(self.sub_lbl)

        elif cols == 3:
            # 3. Kare Modu: Kare biçiminde ızgarada ayarlar
            self.setFixedSize(112, 84)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            layout = QVBoxLayout(self)
            layout.setContentsMargins(4, 6, 4, 6)
            layout.setSpacing(2)
            layout.setAlignment(Qt.AlignCenter)

            self.icon_lbl.setFixedSize(22, 22)
            layout.addWidget(self.icon_lbl, 0, Qt.AlignCenter)

            self.title_lbl.setMaximumWidth(104)
            self.sub_lbl.setMaximumWidth(104)
            self.title_lbl.setWordWrap(True)
            self.title_lbl.setStyleSheet("font-size: 11px; font-weight: 700; background: transparent;")
            self.title_lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.title_lbl, 0, Qt.AlignCenter)

            self.sub_lbl.setStyleSheet("font-size: 10px; background: transparent;")
            self.sub_lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.sub_lbl, 0, Qt.AlignCenter)

        else:
            # 2. Dikdörtgen Modu (Standart 2 sütunlu ızgara)
            self.setFixedSize(170, 50)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            layout = QHBoxLayout(self)
            layout.setContentsMargins(10, 4, 10, 4)
            layout.setSpacing(8)

            self.icon_lbl.setFixedSize(20, 20)
            layout.addWidget(self.icon_lbl)

            txt_box = QVBoxLayout()
            txt_box.setSpacing(1)
            txt_box.setAlignment(Qt.AlignVCenter)

            self.title_lbl.setMaximumWidth(16777215)
            self.sub_lbl.setMaximumWidth(16777215)
            self.title_lbl.setWordWrap(False)
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; background: transparent;")
            self.title_lbl.setAlignment(Qt.AlignLeft)
            txt_box.addWidget(self.title_lbl)

            self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent;")
            self.sub_lbl.setAlignment(Qt.AlignLeft)
            txt_box.addWidget(self.sub_lbl)

            layout.addLayout(txt_box)

        self._apply_style()

    def _refresh_icon(self):
        icon_color = "#ffffff" if self.active else self.theme.text
        size = 22 if self.cols == 3 else 20
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.icon_name, icon_color, size, fixed=True))

    def set_active(self, active: bool, subtitle: str = None):
        self.active = active
        if subtitle is not None:
            self.subtitle = subtitle
            self.sub_lbl.setText(subtitle)
        self._refresh_icon()
        self._apply_style()

    def update_theme(self):
        self._refresh_icon()
        self._apply_style()

    def _apply_style(self):
        self.setObjectName("quickTileActive" if self.active else "quickTile")
        self.style().unpolish(self)
        self.style().polish(self)
        for w in (getattr(self, "title_lbl", None), getattr(self, "sub_lbl", None), getattr(self, "icon_lbl", None)):
            if w is not None:
                w.style().unpolish(w)
                w.style().polish(w)
        self.update()


# --------------------------------------------------------------------------- #
# Quick Settings / Control Center Flyout (#quick-settings-panel)
# --------------------------------------------------------------------------- #
class QuickSettingsFlyout(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("quickSettingsPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(380)
        self.setFixedHeight(460)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # 1. Scroll area containing the grid of tiles
        self.scroll = QScrollArea()
        self.scroll.setObjectName("quickScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignBottom)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet("QScrollArea#quickScroll { background: transparent; border: none; }")

        self.tiles_container = QWidget()
        self.tiles_container.setObjectName("tilesContainer")
        self.tiles_container.setStyleSheet("QWidget#tilesContainer { background: transparent; }")

        # Container vertical layout: stretch at top pushes grid to the bottom (alt kısıma yaslı)
        container_vbox = QVBoxLayout(self.tiles_container)
        container_vbox.setContentsMargins(0, 0, 0, 0)
        container_vbox.setSpacing(0)
        self.top_spacer = container_vbox.addStretch(1)

        self.grid_widget = QWidget()
        self.grid_widget.setObjectName("gridWidget")
        self.grid_widget.setStyleSheet("QWidget#gridWidget { background: transparent; }")
        self.grid = QGridLayout(self.grid_widget)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        container_vbox.addWidget(self.grid_widget, 0)

        self.scroll.setWidget(self.tiles_container)
        root.addWidget(self.scroll, 1)

        # Initialize the 10 quick tiles
        self.tile_wifi = QuickTile("wifi", _("Wi-Fi"), "Artan Linux-Secure-5G", True, theme, self)
        self.tile_wifi.clicked.connect(self._toggle_wifi)

        self.tile_bt = QuickTile("bluetooth", _("Bluetooth"), _("On (2 Devices)"), True, theme, self)
        self.tile_bt.clicked.connect(self._toggle_bt)

        self.tile_airplane = QuickTile("airplane", _("Airplane Mode"), _("Off"), False, theme, self)
        self.tile_airplane.clicked.connect(self._toggle_airplane)

        self.tile_night = QuickTile("moon", _("Night Light"), _("Off"), False, theme, self)
        self.tile_night.clicked.connect(self._toggle_night)

        self.tile_power = QuickTile("leaf", _("Power Saver"), _("Off"), False, theme, self)
        self.tile_power.clicked.connect(self._toggle_power_saver)

        self.tile_dark = QuickTile("dark_mode", _("Dark Mode"), _("Dark") if theme.mode == "dark" else _("Light"), theme.mode == "dark", theme, self)
        self.tile_dark.clicked.connect(self._toggle_dark_mode)

        self.tile_hotspot = QuickTile("hotspot", _("Hotspot"), _("Off"), False, theme, self)
        self.tile_hotspot.clicked.connect(self._toggle_hotspot)

        self.tile_mirror = QuickTile("screen_mirror", _("Screen Mirroring"), _("Off"), False, theme, self)
        self.tile_mirror.clicked.connect(self._toggle_mirror)

        self.tile_rec = QuickTile("record", _("Screen Recording"), _("Off"), False, theme, self)
        self.tile_rec.clicked.connect(self._toggle_rec)

        self.tile_shot = QuickTile("screenshot", _("Screenshot"), _("Capture"), False, theme, self)
        self.tile_shot.clicked.connect(self._take_screenshot)

        self.tiles = [
            self.tile_wifi,
            self.tile_bt,
            self.tile_airplane,
            self.tile_night,
            self.tile_power,
            self.tile_dark,
            self.tile_hotspot,
            self.tile_mirror,
            self.tile_rec,
            self.tile_shot
        ]

        from src.vitre_shell.core.config import config
        init_cols = int(config.get("quickSettings.columns", 2))
        self.set_columns(init_cols)

        # 2. Volume & Brightness Sliders Capsule (Alt kısımdaki ses ve parlaklık kaydırmalarını bir kapsül içine aldık)
        self.sliders_capsule = QFrame()
        self.sliders_capsule.setObjectName("slidersCapsule")
        capsule_layout = QVBoxLayout(self.sliders_capsule)
        capsule_layout.setContentsMargins(10, 8, 12, 8)
        capsule_layout.setSpacing(4)  # Mesafeyi düşürdük

        self._muted = False

        # Volume row
        vol_box = QHBoxLayout()
        vol_box.setSpacing(8)
        self.vol_icon = ClickableIconLabel()
        self.vol_icon.setObjectName("volMuteBtn")
        self.vol_icon.setFixedSize(26, 26)
        self.vol_icon.setAlignment(Qt.AlignCenter)
        self.vol_icon.setCursor(Qt.PointingHandCursor)
        self.vol_icon.setToolTip(_("Mute"))
        self.vol_icon.setStyleSheet("""
            QLabel#volMuteBtn {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
            }
            QLabel#volMuteBtn:hover {
                background: rgba(128, 128, 128, 0.20);
                border: 1px solid rgba(128, 128, 128, 0.25);
            }
        """)
        self.vol_icon.clicked.connect(self._toggle_mute)
        self.vol_slider = QVitreSlider(Qt.Horizontal, theme=theme)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(65)
        self.vol_label = QLabel("%65")
        self.vol_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.vol_slider.valueChanged.connect(self._on_vol_changed)
        vol_box.addWidget(self.vol_icon)
        vol_box.addWidget(self.vol_slider)
        vol_box.addWidget(self.vol_label)
        capsule_layout.addLayout(vol_box)

        # Brightness row
        bright_box = QHBoxLayout()
        bright_box.setSpacing(8)
        self.bright_icon = QLabel()
        self.bright_icon.setFixedSize(26, 26)
        self.bright_icon.setAlignment(Qt.AlignCenter)
        self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", theme.text, 16, fixed=True))
        self.bright_slider = QVitreSlider(Qt.Horizontal, theme=theme)
        self.bright_slider.setRange(10, 100)
        self.bright_slider.setValue(80)
        self.bright_label = QLabel("%80")
        self.bright_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.bright_slider.valueChanged.connect(self._on_bright_changed)
        bright_box.addWidget(self.bright_icon)
        bright_box.addWidget(self.bright_slider)
        bright_box.addWidget(self.bright_label)
        capsule_layout.addLayout(bright_box)

        root.addWidget(self.sliders_capsule, 0)
        self._update_volume_display(65)
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        super().closeEvent(event)

    def retranslate_ui(self, lang_code: str = None):
        """Dynamically retranslates QuickSettingsFlyout tiles, statuses, and tooltips."""
        if hasattr(self, "tile_wifi"):
            self.tile_wifi.title_lbl.setText(_("Wi-Fi"))
        if hasattr(self, "tile_bt"):
            self.tile_bt.title_lbl.setText(_("Bluetooth"))
            if getattr(self.tile_bt, "active", False):
                self.tile_bt.sub_lbl.setText(_("On (2 Devices)"))
            else:
                self.tile_bt.sub_lbl.setText(_("Off"))
        if hasattr(self, "tile_airplane"):
            self.tile_airplane.title_lbl.setText(_("Airplane Mode"))
            self.tile_airplane.sub_lbl.setText(_("On") if self.tile_airplane.active else _("Off"))
        if hasattr(self, "tile_night"):
            self.tile_night.title_lbl.setText(_("Night Light"))
            self.tile_night.sub_lbl.setText(_("On") if self.tile_night.active else _("Off"))
        if hasattr(self, "tile_power"):
            self.tile_power.title_lbl.setText(_("Power Saver"))
            self.tile_power.sub_lbl.setText(_("On") if self.tile_power.active else _("Off"))
        if hasattr(self, "tile_dark"):
            self.tile_dark.title_lbl.setText(_("Dark Mode"))
            self.tile_dark.sub_lbl.setText(_("Dark") if self.theme.mode == "dark" else _("Light"))
        if hasattr(self, "tile_hotspot"):
            self.tile_hotspot.title_lbl.setText(_("Hotspot"))
            self.tile_hotspot.sub_lbl.setText(_("On") if self.tile_hotspot.active else _("Off"))
        if hasattr(self, "tile_mirror"):
            self.tile_mirror.title_lbl.setText(_("Screen Mirroring"))
            self.tile_mirror.sub_lbl.setText(_("On") if self.tile_mirror.active else _("Off"))
        if hasattr(self, "tile_rec"):
            self.tile_rec.title_lbl.setText(_("Screen Recording"))
            self.tile_rec.sub_lbl.setText(_("Recording") if self.tile_rec.active else _("Off"))
        if hasattr(self, "tile_shot"):
            self.tile_shot.title_lbl.setText(_("Screenshot"))
            self.tile_shot.sub_lbl.setText(_("Capture"))
        self._update_volume_display()

    def _ensure_bottom_anchored(self):
        """Ensures grid tiles stay strictly anchored at the bottom right above sliders capsule."""
        vp_w = self.scroll.viewport().width() if self.scroll.viewport().width() > 0 else (self.width() - 28)
        vp_h = self.scroll.viewport().height() if self.scroll.viewport().height() > 0 else max(200, self.height() - 110)
        if vp_w <= 0 or vp_h <= 0:
            return
        content_h = self.grid_widget.sizeHint().height()
        target_h = max(vp_h, content_h)
        self.tiles_container.resize(vp_w, target_h)
        if self.tiles_container.layout():
            self.tiles_container.layout().invalidate()
            self.tiles_container.layout().activate()
        vbar = self.scroll.verticalScrollBar()
        if vbar and vbar.maximum() > 0:
            vbar.setValue(vbar.maximum())

    def showEvent(self, event):
        super().showEvent(event)
        self._ensure_bottom_anchored()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._ensure_bottom_anchored()

    def set_columns(self, cols: int, force: bool = False):
        cols = max(1, min(3, int(cols)))
        if getattr(self, "current_cols", None) == cols and not force and getattr(self, "grid", None) and self.grid.count() > 0:
            self._ensure_bottom_anchored()
            return
        self.current_cols = cols

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().setParent(self.grid_widget)

        dummy = QWidget()
        dummy.setLayout(self.grid_widget.layout())
        del dummy

        self.grid = QGridLayout(self.grid_widget)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)

        for idx, tile in enumerate(self.tiles):
            tile.set_columns(cols)
            if cols == 1:
                self.grid.addWidget(tile, idx, 0)
            elif cols == 3:
                self.grid.addWidget(tile, idx // 3, idx % 3)
            else:
                self.grid.addWidget(tile, idx // 2, idx % 2)

        self.grid_widget.adjustSize()
        self._ensure_bottom_anchored()

    def calculate_height(self, max_height: int = 1000) -> int:
        cols = getattr(self, "current_cols", 2)
        if cols == 1:
            tiles_h = 10 * 52 - 8
        elif cols == 3:
            tiles_h = 4 * 92 - 8
        else:
            tiles_h = 5 * 58 - 8

        capsule_h = 80
        chrome_h = 34
        needed = tiles_h + capsule_h + chrome_h
        return max(240, min(max_height, needed))

    def _toggle_mute(self):
        self.bridge.toggle_mute(show_osd=False)
        self._muted = not getattr(self, "_muted", False)
        self._update_volume_display()

    def _update_volume_display(self, val: int = None):
        if val is None:
            val = self.vol_slider.value()
        muted = getattr(self, "_muted", False)
        if muted or val == 0:
            vol_name = "volume_mute"
            self.vol_label.setText(f"%0" if val == 0 else _("Muted"))
            self.vol_icon.setToolTip(_("Unmute"))
        elif val < 40:
            vol_name = "volume_low"
            self.vol_label.setText(f"%{val}")
            self.vol_icon.setToolTip(_("Mute"))
        else:
            vol_name = "volume_high"
            self.vol_label.setText(f"%{val}")
            self.vol_icon.setToolTip(_("Mute"))
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, self.theme.text, 16, fixed=True))

    def update_theme(self):
        for tile in (self.tile_wifi, self.tile_bt, self.tile_airplane, self.tile_night,
                     self.tile_power, self.tile_dark, self.tile_hotspot, self.tile_mirror,
                     self.tile_rec, self.tile_shot):
            tile.update_theme()
        self.tile_dark.set_active(self.theme.mode == "dark", _("Dark") if self.theme.mode == "dark" else _("Light"))
        self._update_volume_display()
        self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", self.theme.text, 16, fixed=True))
        self.update()

    def _toggle_wifi(self):
        self.bridge.toggle_wifi()

    def _toggle_bt(self):
        self.bridge.toggle_bluetooth()

    def _toggle_airplane(self):
        self.tile_airplane.set_active(not self.tile_airplane.active, _("On") if not self.tile_airplane.active else _("Off"))

    def _toggle_night(self):
        self.tile_night.set_active(not self.tile_night.active, _("On") if not self.tile_night.active else _("Off"))

    def _toggle_power_saver(self):
        new_act = not self.tile_power.active
        self.tile_power.set_active(new_act, _("On") if new_act else _("Off"))
        self.bridge.set_battery_profile("power-saver" if new_act else "balanced")

    def _toggle_dark_mode(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "toggle_theme"):
            desktop.toggle_theme()

    def _toggle_hotspot(self):
        self.tile_hotspot.set_active(not self.tile_hotspot.active, _("On") if not self.tile_hotspot.active else _("Off"))

    def _toggle_mirror(self):
        self.tile_mirror.set_active(not self.tile_mirror.active, _("On") if not self.tile_mirror.active else _("Off"))

    def _toggle_rec(self):
        self.tile_rec.set_active(not self.tile_rec.active, _("Recording") if not self.tile_rec.active else _("Off"))

    def _take_screenshot(self):
        self.hide()
        QTimer.singleShot(200, lambda: self.bridge.launch_app("vitre-screenshot"))

    def _on_vol_changed(self, val):
        self.bridge.set_volume(val)
        if getattr(self, "_muted", False) and val > 0:
            self._muted = False
        self._update_volume_display(val)

    def _on_bright_changed(self, val):
        self.bright_label.setText(f"%{val}")
        self.bridge.set_brightness(val)

    def update_state(self, state: dict):
        # Faz 1: değişmeyen bölümleri atla (stylesheet re-polish + ikon
        # render + slider/layout maliyetini her snapshot'ta ödeme).
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)
        ssid = net.get("ssid", "Artan Linux-Secure-5G")

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)

        aud = state.get("audio", {})
        vol = aud.get("volume", 65)
        muted = aud.get("muted", False)

        bright = state.get("brightness", {}).get("value", 80)

        sig = (wifi_on, ssid, bt_on, vol, muted, bright)
        if sig == getattr(self, "_last_state_sig", None):
            return
        self._last_state_sig = sig

        self.tile_wifi.set_active(wifi_on, ssid if wifi_on else _("Off"))

        self.tile_bt.set_active(bt_on, _("On (2 Devices)") if bt_on else _("Off"))

        self._muted = muted
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(vol)
        self.vol_slider.blockSignals(False)
        self._update_volume_display(vol)

        self.bright_slider.blockSignals(True)
        self.bright_slider.setValue(bright)
        self.bright_label.setText(f"%{bright}")
        self.bright_slider.blockSignals(False)

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)
        QTimer.singleShot(10, lambda: self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum()))

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Calendar Flyout (#calendar-panel)
# --------------------------------------------------------------------------- #
CALENDAR_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]
CALENDAR_DAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
]
CALENDAR_SHORT_WEEKDAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]

VIEW_DAYS = 0
VIEW_MONTHS = 1
VIEW_YEARS = 2


class CalendarFlyout(QFrame):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("calendarPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(320, 336)
        self.animator = WidgetAnimator(self)
        self.hide()

        self.current_date = QDate.currentDate()
        self.selected_date = self.current_date
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)
        self.view_mode = VIEW_DAYS

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(6)

        # Header Row: < [Month Year / Year / Years] >
        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        hdr.setSpacing(4)

        self.btn_prev = QPushButton("‹")
        self.btn_prev.setObjectName("calNavBtn")
        self.btn_prev.setFixedSize(28, 28)
        self.btn_prev.setCursor(Qt.PointingHandCursor)
        self.btn_prev.clicked.connect(self._on_prev_clicked)
        hdr.addWidget(self.btn_prev)

        self.btn_header = QPushButton("")
        self.btn_header.setObjectName("calHeaderBtn")
        self.btn_header.setCursor(Qt.PointingHandCursor)
        self.btn_header.clicked.connect(self._on_header_clicked)
        hdr.addWidget(self.btn_header, 1)

        self.btn_next = QPushButton("›")
        self.btn_next.setObjectName("calNavBtn")
        self.btn_next.setFixedSize(28, 28)
        self.btn_next.setCursor(Qt.PointingHandCursor)
        self.btn_next.clicked.connect(self._on_next_clicked)
        hdr.addWidget(self.btn_next)
        root.addLayout(hdr)

        # Central Stacked Views (0: Days, 1: Months, 2: Years)
        self.stack = QStackedWidget(self)
        root.addWidget(self.stack, 1)

        # -------------------------------------------------------------
        # 1. Days Page
        # -------------------------------------------------------------
        self.page_days = QWidget()
        days_vbox = QVBoxLayout(self.page_days)
        days_vbox.setContentsMargins(0, 2, 0, 0)
        days_vbox.setSpacing(2)  # Tight 2px gap between weekday labels and day numbers

        # Weekdays row
        wd_widget = QWidget()
        wd_row = QHBoxLayout(wd_widget)
        wd_row.setContentsMargins(0, 0, 0, 0)
        wd_row.setSpacing(2)
        self.wd_labels = []
        for w in CALENDAR_SHORT_WEEKDAYS:
            lbl = QLabel(_(w), alignment=Qt.AlignCenter)
            lbl.setFixedHeight(18)
            lbl.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px; font-weight: 600;")
            wd_row.addWidget(lbl)
            self.wd_labels.append(lbl)
        days_vbox.addWidget(wd_widget)

        # 7x6 Day Grid
        self.grid_days = QGridLayout()
        self.grid_days.setContentsMargins(0, 0, 0, 0)
        self.grid_days.setSpacing(2)
        days_vbox.addLayout(self.grid_days)
        self.stack.addWidget(self.page_days)

        # -------------------------------------------------------------
        # 2. Months Page (4x3 Grid)
        # -------------------------------------------------------------
        self.page_months = QWidget()
        months_vbox = QVBoxLayout(self.page_months)
        months_vbox.setContentsMargins(0, 2, 0, 0)
        months_vbox.setSpacing(0)
        self.grid_months = QGridLayout()
        self.grid_months.setContentsMargins(0, 0, 0, 0)
        self.grid_months.setSpacing(6)
        months_vbox.addLayout(self.grid_months)
        self.stack.addWidget(self.page_months)

        # -------------------------------------------------------------
        # 3. Years Page (4x3 Grid)
        # -------------------------------------------------------------
        self.page_years = QWidget()
        years_vbox = QVBoxLayout(self.page_years)
        years_vbox.setContentsMargins(0, 2, 0, 0)
        years_vbox.setSpacing(0)
        self.grid_years = QGridLayout()
        self.grid_years.setContentsMargins(0, 0, 0, 0)
        self.grid_years.setSpacing(6)
        years_vbox.addLayout(self.grid_years)
        self.stack.addWidget(self.page_years)

        # Separator Line above footer
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Plain)
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: rgba(255, 255, 255, 0.08); border: none;")
        root.addWidget(sep)

        # Footer row with Date string and "Bugün" (Today) button
        ftr = QHBoxLayout()
        ftr.setContentsMargins(0, 2, 0, 0)
        self.lbl_today = QLabel("")
        self.lbl_today.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px;")
        ftr.addWidget(self.lbl_today)
        ftr.addStretch(1)

        self.btn_today = QPushButton(_("Today"))
        self.btn_today.setObjectName("calNavBtn")
        self.btn_today.setCursor(Qt.PointingHandCursor)
        self.btn_today.clicked.connect(self._go_today)
        ftr.addWidget(self.btn_today)
        root.addLayout(ftr)

        self._update_view()

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def retranslate_ui(self, *args):
        try:
            self._update_view()
        except Exception:
            pass

    @property
    def lbl_month_year(self):
        return self.btn_header

    @property
    def grid(self):
        return self.grid_days

    def _prev_month(self):
        self._on_prev_clicked()

    def _next_month(self):
        self._on_next_clicked()

    def _render_grid(self):
        self._update_view()

    def _on_header_clicked(self):
        if self.view_mode == VIEW_DAYS:
            self.view_mode = VIEW_MONTHS
        elif self.view_mode == VIEW_MONTHS:
            self.view_mode = VIEW_YEARS
        elif self.view_mode == VIEW_YEARS:
            self.view_mode = VIEW_MONTHS
        self._update_view()

    def _on_prev_clicked(self):
        if self.view_mode == VIEW_DAYS:
            self.view_date = self.view_date.addMonths(-1)
        elif self.view_mode == VIEW_MONTHS:
            self.view_date = self.view_date.addYears(-1)
        elif self.view_mode == VIEW_YEARS:
            self.view_date = self.view_date.addYears(-12)
        self._update_view()

    def _on_next_clicked(self):
        if self.view_mode == VIEW_DAYS:
            self.view_date = self.view_date.addMonths(1)
        elif self.view_mode == VIEW_MONTHS:
            self.view_date = self.view_date.addYears(1)
        elif self.view_mode == VIEW_YEARS:
            self.view_date = self.view_date.addYears(12)
        self._update_view()

    def _go_today(self):
        self.current_date = QDate.currentDate()
        self.selected_date = self.current_date
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)
        self.view_mode = VIEW_DAYS
        self._update_view()

    def _select_day(self, d: QDate):
        self.selected_date = d
        if d.month() != self.view_date.month() or d.year() != self.view_date.year():
            self.view_date = QDate(d.year(), d.month(), 1)
        self._update_view()

    def _select_month(self, m: int):
        self.view_date = QDate(self.view_date.year(), m, 1)
        self.view_mode = VIEW_DAYS
        self._update_view()

    def _select_year(self, y: int):
        self.view_date = QDate(y, self.view_date.month(), 1)
        self.view_mode = VIEW_MONTHS
        self._update_view()

    def _update_view(self):
        cur = self.current_date
        if get_language() == "tr":
            day_name = _(CALENDAR_DAYS[cur.dayOfWeek() - 1])
            self.lbl_today.setText(f"{cur.day():02d}.{cur.month():02d}.{cur.year()} • {day_name}")
        else:
            month_name = _(CALENDAR_MONTHS[cur.month() - 1])
            self.lbl_today.setText(f"{cur.day()} {month_name} {cur.year()}")

        self.btn_today.setText(_("Today"))

        for idx, w in enumerate(CALENDAR_SHORT_WEEKDAYS):
            if idx < len(self.wd_labels):
                self.wd_labels[idx].setText(_(w))

        if self.view_mode == VIEW_DAYS:
            m_str = _(CALENDAR_MONTHS[self.view_date.month() - 1])
            self.btn_header.setText(f"{m_str} {self.view_date.year()}")
            self._render_days()
            self.stack.setCurrentIndex(VIEW_DAYS)
        elif self.view_mode == VIEW_MONTHS:
            self.btn_header.setText(f"{self.view_date.year()}")
            self._render_months()
            self.stack.setCurrentIndex(VIEW_MONTHS)
        elif self.view_mode == VIEW_YEARS:
            start_year = (self.view_date.year() // 12) * 12
            end_year = start_year + 11
            self.btn_header.setText(f"{start_year} - {end_year}")
            self._render_years()
            self.stack.setCurrentIndex(VIEW_YEARS)

    def _render_days(self):
        while self.grid_days.count():
            item = self.grid_days.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        first_day_col = self.view_date.dayOfWeek() - 1
        days_in_month = self.view_date.daysInMonth()
        prev_month = self.view_date.addMonths(-1)
        days_in_prev = prev_month.daysInMonth()

        day_num = 1
        next_day = 1
        for row in range(6):
            for col in range(7):
                btn = QPushButton()
                btn.setFixedSize(38, 28)
                btn.setCursor(Qt.PointingHandCursor)
                if row == 0 and col < first_day_col:
                    p_day = days_in_prev - (first_day_col - col - 1)
                    btn.setText(str(p_day))
                    btn.setObjectName("calDayOther")
                    target_d = QDate(prev_month.year(), prev_month.month(), p_day)
                    btn.clicked.connect(lambda _, d=target_d: self._select_day(d))
                elif day_num <= days_in_month:
                    btn.setText(str(day_num))
                    this_d = QDate(self.view_date.year(), self.view_date.month(), day_num)
                    if (this_d.year() == self.current_date.year() and
                        this_d.month() == self.current_date.month() and
                        this_d.day() == self.current_date.day()):
                        btn.setObjectName("calDayActive")
                    elif (self.selected_date and
                          this_d.year() == self.selected_date.year() and
                          this_d.month() == self.selected_date.month() and
                          this_d.day() == self.selected_date.day()):
                        btn.setObjectName("calDaySelected")
                    else:
                        btn.setObjectName("calDay")
                    btn.clicked.connect(lambda _, d=this_d: self._select_day(d))
                    day_num += 1
                else:
                    btn.setText(str(next_day))
                    btn.setObjectName("calDayOther")
                    next_m = self.view_date.addMonths(1)
                    target_d = QDate(next_m.year(), next_m.month(), next_day)
                    btn.clicked.connect(lambda _, d=target_d: self._select_day(d))
                    next_day += 1
                self.grid_days.addWidget(btn, row, col)

    def _render_months(self):
        while self.grid_months.count():
            item = self.grid_months.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for idx, m_name in enumerate(CALENDAR_MONTHS):
            m_num = idx + 1
            row = idx // 3
            col = idx % 3
            btn = QPushButton(_(m_name))
            btn.setFixedHeight(44)
            btn.setCursor(Qt.PointingHandCursor)
            if m_num == self.view_date.month():
                btn.setObjectName("calMonthBtnActive")
            else:
                btn.setObjectName("calMonthBtn")
            btn.clicked.connect(lambda _, m=m_num: self._select_month(m))
            self.grid_months.addWidget(btn, row, col)

    def _render_years(self):
        while self.grid_years.count():
            item = self.grid_years.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        start_year = (self.view_date.year() // 12) * 12
        for idx in range(12):
            yr = start_year + idx
            row = idx // 3
            col = idx % 3
            btn = QPushButton(str(yr))
            btn.setFixedHeight(44)
            btn.setCursor(Qt.PointingHandCursor)
            if yr == self.view_date.year():
                btn.setObjectName("calYearBtnActive")
            else:
                btn.setObjectName("calYearBtn")
            btn.clicked.connect(lambda _, y=yr: self._select_year(y))
            self.grid_years.addWidget(btn, row, col)

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.current_date = QDate.currentDate()
        self._update_view()
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Notification Card Item (Matching Screenshot 4)
# --------------------------------------------------------------------------- #
class NotifCardItem(QFrame):
    dismissed = Signal()

    def __init__(self, notif: dict, theme, parent=None):
        super().__init__(parent)
        self.notif = notif
        self.theme = theme
        self.setObjectName("notifCardItem")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # 36x36px Gradient Badge Icon
        icon_box = QLabel()
        icon_box.setFixedSize(36, 36)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(f"""
            background: {theme.accent_gradient if hasattr(theme, 'accent_gradient') else 'qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5)'};
            border-radius: 8px;
        """)

        # Resolve icon dynamically from notif icon or content keywords
        raw_icon = str(notif.get("icon", "")).strip()
        if not raw_icon or raw_icon == "preferences-system-notifications":
            summary_lower = str(notif.get("summary", "")).lower()
            app_lower = str(notif.get("app_name", "")).lower()
            if "artan" in app_lower or "artan" in summary_lower or "1.0" in summary_lower:
                raw_icon = "artan"
            elif "store" in app_lower or "mağaza" in summary_lower or "store" in summary_lower:
                raw_icon = "store"
            elif "panel" in summary_lower:
                raw_icon = "layout"
            elif "ayar" in summary_lower or "setting" in summary_lower:
                raw_icon = "settings"
            elif "wifi" in summary_lower or "ağ" in summary_lower or "network" in summary_lower:
                raw_icon = "wifi"
            elif "bluetooth" in summary_lower:
                raw_icon = "bluetooth"
            elif "pil" in summary_lower or "battery" in summary_lower:
                raw_icon = "battery"
            elif "ses" in summary_lower or "volume" in summary_lower:
                raw_icon = "volume_high"
            elif "terminal" in summary_lower or "terminal" in app_lower:
                raw_icon = "terminal"
            else:
                raw_icon = "bell"

        pm = SvgIconHelper.pixmap(raw_icon, "#ffffff", 20, fixed=True)
        if pm is None or pm.isNull():
            pm = SvgIconHelper.pixmap("bell", "#ffffff", 20, fixed=True)

        if pm and not pm.isNull():
            icon_box.setPixmap(pm)
        else:
            icon_box.setText("🔔")

        layout.addWidget(icon_box, 0, Qt.AlignTop)

        # Text Content
        txt_box = QVBoxLayout()
        txt_box.setSpacing(2)

        hdr_row = QHBoxLayout()
        lbl_title = QLabel(notif.get("summary", _("Notification")))
        lbl_title.setStyleSheet(f"font-weight: 700; font-size: 12.5px; color: {self.theme.text};")
        hdr_row.addWidget(lbl_title)
        hdr_row.addStretch(1)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(16, 16)
        btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        btn_close.setStyleSheet(f"background: transparent; border: none; color: {theme.text_secondary}; font-size: 11px;")
        btn_close.clicked.connect(self.dismissed)
        hdr_row.addWidget(btn_close)
        txt_box.addLayout(hdr_row)

        lbl_body = QLabel(notif.get("body", ""))
        lbl_body.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11.5px;")
        lbl_body.setWordWrap(True)
        txt_box.addWidget(lbl_body)

        lbl_time = QLabel(notif.get("time_str", _("Just now")))
        lbl_time.setStyleSheet(f"color: {theme.text_muted}; font-size: 10.5px; margin-top: 2px;")
        txt_box.addWidget(lbl_time)

        layout.addLayout(txt_box, 1)


# --------------------------------------------------------------------------- #
# Notification Center Flyout (#notification-center - Matching Screenshot 4)
# --------------------------------------------------------------------------- #
class NotificationCenterFlyout(QFrame):
    content_changed = Signal()

    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("notifCenterPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(380)
        self.setFixedHeight(160)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # Header with Clear All button
        hdr = QHBoxLayout()
        self.lbl_title = QLabel(_("Notifications"))
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.text};")
        hdr.addWidget(self.lbl_title)
        hdr.addStretch(1)

        self.btn_clear = QPushButton(_("Clear All"))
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
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {theme.border}; margin-bottom: 4px;")
        root.addWidget(div)

        # Scroll Area for notifications
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.container)

        # Boş durum etiketi — panelin tam ortasında, taşma yok (wordWrap + Expanding)
        self._empty_label = QLabel(_("No new notifications"), alignment=Qt.AlignCenter)
        self._empty_label.setWordWrap(True)
        self._empty_label.setAlignment(Qt.AlignCenter)
        self._empty_label.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12.5px; padding: 20px 16px;")
        from PySide6.QtWidgets import QSizePolicy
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

    def retranslate_ui(self, *args):
        try:
            self.lbl_title.setText(_("Notifications"))
            self.btn_clear.setText(_("Clear All"))
            self._empty_label.setText(_("No new notifications"))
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
                "app_name": "Artan Linux",
                "summary": "Artan Linux 1.0 Başlatıldı",
                "body": "Debian tabanlı Vitre Masaüstü Ortamı hazır.",
                "time_str": _("Just now"),
                "icon": "artan",
            },
            {
                "app_name": "Store",
                "summary": "Vitre Mağaza Hazır",
                "body": "Yeni yazılımları keşfedin veya güncellemeleri kontrol edin.",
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
        self.list_layout.removeWidget(card)
        card.deleteLater()
        self._check_empty()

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
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Launcher — App Launcher (Grid / List) with Frosted Glass & Fullscreen
# Matches reference screenshots: search, Tam Ekran/Panel Modu,
# Büyük/Orta/Küçük, Izgara/Liste, A-Z Harfleri/Düz Sıralı, footer.
# --------------------------------------------------------------------------- #
def _show_app_launcher_menu(widget: QWidget, app: dict, theme, gpos: QPoint):
    from src.vitre_shell.qvitre import QVitreMenu
    from src.vitre_shell.services.apps_manager import apps_manager

    menu = QVitreMenu(theme=theme, parent=widget)
    menu.setAttribute(Qt.WA_DeleteOnClose, True)

    exec_cmd = app.get("exec", "")

    def _get_launcher():
        cur = widget.parent()
        while cur:
            if cur.__class__.__name__ == "Launcher":
                return cur
            cur = cur.parent() if hasattr(cur, "parent") else None
        return None

    # 1. Aç (Open)
    def _action_open():
        launcher = _get_launcher()
        if launcher and hasattr(launcher, "animate_close"):
            launcher.animate_close()
        apps_manager.launch(exec_cmd)

    menu.add_action(_("Open"), _action_open, icon_name="play")

    # 2. Yönetici olarak aç (Open as Administrator)
    def _action_open_admin():
        launcher = _get_launcher()
        if launcher and hasattr(launcher, "animate_close"):
            launcher.animate_close()
        apps_manager.launch(exec_cmd, as_admin=True)

    menu.add_action(_("Open as Administrator"), _action_open_admin, icon_name="shield")

    menu.addSeparator()

    # 3. Masaüstüne Kısayol Oluştur (Create Shortcut)
    def _action_create_shortcut():
        desktop = widget.window()
        if desktop and hasattr(desktop, "shortcuts") and desktop.shortcuts:
            desktop.shortcuts.add_shortcut_at(app, QPoint(150, 150))
        launcher = _get_launcher()
        if launcher and hasattr(launcher, "animate_close"):
            launcher.animate_close()

    menu.add_action(_("Create Shortcut"), _action_create_shortcut, icon_name="layout")

    app_id = (app.get("id") or "").lower()
    app_exec = (app.get("exec") or "").lower()
    clean_id = app_id.replace(".desktop", "").strip()

    # Core system apps: Ayarlar (vitre-settings) & Dosya Yöneticisi (vitre-files) -> Hide option
    is_core_system = (
        clean_id in ("vitre-settings", "vitre-files", "vitre-sysman")
        or any(clean_id.startswith(x) for x in ("vitre-settings", "vitre-files", "vitre-sysman"))
        or any(app_exec.startswith(x) for x in ("vitre-settings", "vitre-files", "vitre-sysman"))
    )

    # Built-in apps that can be disabled: Terminal (vitre-terminal) & Mağaza (vitre-store) -> Disable option
    is_disable_app = (
        clean_id in ("vitre-terminal", "vitre-store")
        or any(clean_id.startswith(x) for x in ("vitre-terminal", "vitre-store"))
        or any(app_exec.startswith(x) for x in ("vitre-terminal", "vitre-store"))
    )

    if not is_core_system:
        menu.addSeparator()

        if is_disable_app:
            # 4a. Uygulamayı Devre Dışı Bırak (Disable)
            def _action_disable():
                launcher = _get_launcher()
                if launcher and hasattr(launcher, "animate_close"):
                    launcher.animate_close()

                from src.vitre_shell.qvitre.confirm_auth import AppActionConfirmDialog
                from PySide6.QtWidgets import QDialog

                confirm_dlg = AppActionConfirmDialog(
                    app=app,
                    action_type="disable",
                    theme=theme,
                    parent=widget.window() or widget
                )
                if confirm_dlg.exec() in (QDialog.Accepted, 1):
                    apps_manager.disable_app(clean_id)
                    if launcher and hasattr(launcher, "refresh_apps"):
                        launcher.refresh_apps()
                    elif launcher and hasattr(launcher, "_rebuild"):
                        launcher._rebuild()

            menu.add_action(_("Disable"), _action_disable, icon_name="eye_off")
        else:
            # 4b. Uygulamayı Kaldır (Uninstall)
            def _action_uninstall():
                is_system = app.get("is_system", False)
                if is_system:
                    from src.vitre_shell.qvitre import QVitreAlert
                    QVitreAlert.warning(
                        parent=widget,
                        title=_("System Application"),
                        message=_("This application is a core component of Vitre Desktop Environment and cannot be uninstalled."),
                        theme=theme
                    )
                    return

                launcher = _get_launcher()
                if launcher and hasattr(launcher, "animate_close"):
                    launcher.animate_close()

                from src.vitre_shell.qvitre.confirm_auth import AppActionConfirmDialog
                from PySide6.QtWidgets import QDialog
                import subprocess

                confirm_dlg = AppActionConfirmDialog(
                    app=app,
                    action_type="uninstall",
                    theme=theme,
                    parent=widget.window() or widget
                )
                if confirm_dlg.exec() in (QDialog.Accepted, 1):
                    path_str = app.get("path", "")
                    if path_str:
                        p = Path(path_str)
                        if p.exists() and str(Path.home()) in str(p):
                            try:
                                p.unlink()
                            except Exception:
                                pass
                        else:
                            try:
                                pkg_id = app_id.replace(".desktop", "")
                                subprocess.Popen(f"pkexec apt-get remove -y {pkg_id}", shell=True)
                            except Exception:
                                pass
                    apps_manager.rescan()
                    if launcher and hasattr(launcher, "refresh_apps"):
                        launcher.refresh_apps()
                    elif launcher and hasattr(launcher, "_rebuild"):
                        launcher._rebuild()

            menu.add_action(_("Uninstall"), _action_uninstall, icon_name="trash")


    menu.addSeparator()

    # 5. Uygulama Bilgisi (App Info) -> Ayarlar > Uygulamalar > [app_id]
    def _action_app_info():
        launcher = _get_launcher()
        if launcher and hasattr(launcher, "animate_close"):
            launcher.animate_close()

        app_id_val = app.get("id", "") or app.get("exec", "") or ""
        target_id = app_id_val.replace(".desktop", "").strip()

        desktop = widget.window()
        if not hasattr(desktop, "open_settings_app_info") and launcher:
            desktop = launcher.parent()
        if not hasattr(desktop, "open_settings_app_info"):
            for top in QApplication.topLevelWidgets():
                if hasattr(top, "open_settings_app_info"):
                    desktop = top
                    break

        from src.vitre_shell.core.event_bus import bus
        if desktop and hasattr(desktop, "open_settings_app_info"):
            desktop.open_settings_app_info(target_id)
        elif desktop and hasattr(desktop, "open_embedded_app"):
            desktop.open_embedded_app(f"vitre-settings -t apps --app {target_id}")
        else:
            bus.emit("open_settings_app", target_id)
            apps_manager.launch(f"vitre-settings -t apps --app {target_id}")

    menu.add_action(_("App Info"), _action_app_info, icon_name="info")

    menu.exec(gpos)


class AppPropertiesDialog(QVitreDialog):
    """Sleek frosted-glass properties dialog for applications in launcher."""
    def __init__(self, app: dict, theme, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Application Properties"),
            icon_name="info",
            theme=theme,
            parent=parent,
            modal=True
        )
        self.setFixedSize(440, 360)
        self.setAttribute(Qt.WA_DeleteOnClose, True)

        app_name = app.get("name", _("Application"))
        icon_src = app.get("icon", "") or app.get("exec", "") or "application-x-executable"
        comment = app.get("comment", "")
        category = app.get("category_display", app.get("category_key", _("Utilities")))
        exec_cmd = app.get("exec", "")
        path_str = app.get("path", "")
        app_id = app.get("id", "")
        is_system = app_id.lower() in ("vitre-files", "vitre-terminal", "vitre-settings", "vitre-store", "vitre-sysman")

        # Header with App Icon, Name, and Comment
        header = QHBoxLayout()
        header.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(54, 54)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_src, "#38bdf8", 48))
        header.addWidget(icon_lbl)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(3)
        lbl_title = QLabel(app_name)
        lbl_title.setStyleSheet(f"color: {theme.text}; font-size: 16px; font-weight: 700; background: transparent;")
        txt_col.addWidget(lbl_title)

        if comment:
            lbl_desc = QLabel(comment)
            lbl_desc.setWordWrap(True)
            lbl_desc.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12px; background: transparent;")
            txt_col.addWidget(lbl_desc)

        header.addLayout(txt_col, 1)
        self.content_layout.addLayout(header)

        # Separator line
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        border_col = getattr(theme, "border", "rgba(255, 255, 255, 0.12)")
        sep.setStyleSheet(f"background: {border_col}; max-height: 1px;")
        self.content_layout.addWidget(sep)

        # Details list
        details_layout = QVBoxLayout()
        details_layout.setSpacing(8)

        def _make_row(key_text: str, val_text: str):
            row = QHBoxLayout()
            row.setSpacing(8)
            k = QLabel(key_text)
            k.setFixedWidth(120)
            k.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12px; font-weight: 600; background: transparent;")
            v = QLabel(val_text)
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            v.setStyleSheet(f"color: {theme.text}; font-size: 12px; background: transparent;")
            row.addWidget(k)
            row.addWidget(v, 1)
            return row

        details_layout.addLayout(_make_row(_("Category:"), category))
        details_layout.addLayout(_make_row(_("Executable:"), exec_cmd))
        if path_str:
            details_layout.addLayout(_make_row(_("Desktop Entry:"), path_str))
        app_type = _("System Application") if is_system else _("Application")
        details_layout.addLayout(_make_row(_("Type:"), app_type))

        self.content_layout.addLayout(details_layout)
        self.content_layout.addStretch(1)

        # Footer close button
        btn_bar = QHBoxLayout()
        btn_bar.addStretch(1)
        btn_close = QPushButton(_("Close"), self)
        btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        btn_close.setFixedHeight(32)
        btn_close.setMinimumWidth(90)
        btn_bg = getattr(theme, "surface_hover", "rgba(255, 255, 255, 0.10)")
        btn_border = getattr(theme, "border", "rgba(255, 255, 255, 0.15)")
        btn_close.setStyleSheet(f"""
            QPushButton {{
                background: {btn_bg};
                color: {theme.text};
                border: 1px solid {btn_border};
                border-radius: 8px;
                font-size: 12.5px;
                font-weight: 600;
                padding: 0 14px;
            }}
            QPushButton:hover {{
                background: {theme.accent};
                color: #ffffff;
                border-color: {theme.accent};
            }}
        """)
        btn_close.clicked.connect(self.accept)
        btn_bar.addWidget(btn_close)
        self.content_layout.addLayout(btn_bar)


class _AppGridCard(QToolButton):
    def __init__(self, app: dict, icon_size: int, theme, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("appGridCard")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        
        icon_src = app.get("icon", "") or app.get("exec", "") or app.get("name", "")
        self.setIcon(SvgIconHelper.icon(icon_src, "#38bdf8", icon_size))
        self.setText(app.get("name", ""))
        self.setToolTip(app.get("comment", ""))
        self.setIconSize(QSize(icon_size, icon_size))
        self._icon_sz = icon_size
        self._drag_start_pos = None

    def set_icon_size(self, s: int):
        self.setIconSize(QSize(s, s))
        self._icon_sz = s
        icon_src = self.app.get("icon", "") or self.app.get("exec", "") or self.app.get("name", "")
        self.setIcon(SvgIconHelper.icon(icon_src, "#38bdf8", s))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_pos", None) is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                desktop = self.window()
                drag = QDrag(desktop if desktop else self)
                mime = QMimeData()
                data = json.dumps({
                    "id": self.app.get("id", ""),
                    "name": self.app.get("name", ""),
                    "icon": self.app.get("icon", ""),
                    "exec": self.app.get("exec", ""),
                })
                mime.setData("application/x-vitre-shortcut", data.encode("utf-8"))
                mime.setText(self.app.get("name", ""))
                drag.setMimeData(mime)
                pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
                drag.setPixmap(pix)
                drag.setHotSpot(hotspot)
                self.setDown(False)

                if desktop and hasattr(desktop, "launcher") and desktop.launcher:
                    desktop.launcher.hide()

                drag.exec(Qt.CopyAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start_pos = None
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        _show_app_launcher_menu(self, self.app, self.theme, gpos)
        event.accept()


class _AppListRow(QFrame):
    clicked = Signal(dict)

    def __init__(self, app: dict, theme, icon_size: int = 32, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("appListRow")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_StyledBackground, True)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(12)

        # Icon — boyuta göre
        icon_box = 36 if icon_size <= 32 else 42
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(icon_box, icon_box)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_src = app.get("icon", "") or app.get("exec", "") or app.get("name", "")
        pm = SvgIconHelper.pixmap(icon_src, "#38bdf8", icon_size)
        icon_lbl.setPixmap(pm)
        lay.addWidget(icon_lbl)

        # Text column
        txt = QVBoxLayout()
        txt.setSpacing(2)
        lbl_name = QLabel(app.get("name", ""))
        lbl_name.setObjectName("appListName")
        lbl_name.setStyleSheet(f"color: {theme.text}; font-weight: 700; font-size: 13px; background: transparent;")
        txt.addWidget(lbl_name)
        comment = app.get("comment", "")
        lbl_comm = QLabel(comment if comment else app.get("category_display", ""))
        lbl_comm.setObjectName("appListComment")
        lbl_comm.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11.5px; background: transparent;")
        lbl_comm.setWordWrap(False)
        txt.addWidget(lbl_comm)
        lay.addLayout(txt, 1)

        # Category pill (right)
        cat = app.get("category_display", "")
        if cat:
            pill = QLabel(cat)
            pill.setObjectName("appListPill")
            pill.setStyleSheet(
                f"background: {theme.btn_bg}; border: 1px solid {theme.border}; "
                f"border-radius: 6px; padding: 4px 10px; color: {theme.text_secondary}; font-size: 11px;"
            )
            pill.setAlignment(Qt.AlignCenter)
            lay.addWidget(pill)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_start_pos = e.position().toPoint() if hasattr(e, "position") else e.pos()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_pos", None) is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                desktop = self.window()
                drag = QDrag(desktop if desktop else self)
                mime = QMimeData()
                data = json.dumps({
                    "id": self.app.get("id", ""),
                    "name": self.app.get("name", ""),
                    "icon": self.app.get("icon", ""),
                    "exec": self.app.get("exec", ""),
                })
                mime.setData("application/x-vitre-shortcut", data.encode("utf-8"))
                mime.setText(self.app.get("name", ""))
                drag.setMimeData(mime)
                pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
                drag.setPixmap(pix)
                drag.setHotSpot(hotspot)

                if desktop and hasattr(desktop, "launcher") and desktop.launcher:
                    desktop.launcher.hide()

                drag.exec(Qt.CopyAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and getattr(self, "_drag_start_pos", None) is not None:
            self.clicked.emit(self.app)
        self._drag_start_pos = None
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, event):
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        _show_app_launcher_menu(self, self.app, self.theme, gpos)
        event.accept()


class _LetterHeader(QWidget):
    def __init__(self, letter: str, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 8, 4, 2)
        lay.setSpacing(8)
        lbl = QLabel(letter)
        # Aydınlık temada daha koyu mavi (okunabilirlik), karanlıkta canlı mavi
        blue = "#1e40af" if getattr(theme, "mode", "dark") == "light" else "#3b82f6"
        lbl.setStyleSheet(f"color: {blue}; font-weight: 800; font-size: 13px; background: transparent;")
        lbl.setFixedWidth(18)
        lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(lbl)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.border};")
        lay.addWidget(line, 1)


class _LauncherContainer(QFrame):
    """Frosted container — panel modunda 12px radius, fullscreen'da 0 radius (tam ekran kart)."""
    def __init__(self, launcher, theme, parent=None):
        super().__init__(parent)
        self.launcher = launcher
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.animator = WidgetAnimator(self)

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = self.mapToGlobal(pos)
        if getattr(self.launcher, "_fullscreen", False):
            if hasattr(self.launcher, "_is_empty_space_click") and self.launcher._is_empty_space_click(gpos):
                self.launcher.animate_close()
                event.accept()
                return
        event.accept()

    def contextMenuEvent(self, event):
        event.accept()

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        radius = 0 if getattr(self.launcher, "_fullscreen", False) else 12
        paint_frosted_glass(self, p, radius=radius)
        p.end()


class FullscreenBlurOverlay(QWidget):
    """Tam ekran bulanık arkaplan — paneller hariç, launcher ve flyout'lar için.

    Launcher'daki tam ekran blur ile aynı: Desktop.blurred_wallpaper + hafif tint.
    Paneller bunun üstünde kaldığı için keskin görünür.
    """
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("fullscreenBlurOverlay")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self._blur_opacity = 0.0
        self._anim = None
        self.hide()

    def get_blur_opacity(self) -> float:
        return self._blur_opacity

    def set_blur_opacity(self, val: float):
        self._blur_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    blur_opacity = Property(float, get_blur_opacity, set_blur_opacity)

    def mousePressEvent(self, event):
        if hasattr(self, "_active_dialog") and self._active_dialog:
            try:
                dlg = self._active_dialog
                self._active_dialog = None
                if dlg and hasattr(dlg, "reject"):
                    dlg.reject()
                event.accept()
                return
            except Exception:
                pass
        desktop = self.window()
        if desktop is None:
            desktop = self.parentWidget()
        if desktop and hasattr(desktop, "_hide_flyouts_and_launcher"):
            desktop._hide_flyouts_and_launcher()
        elif desktop and hasattr(desktop, "_hide_flyouts"):
            desktop._hide_flyouts()
            if hasattr(desktop, "launcher") and desktop.launcher and desktop.launcher.isVisible():
                desktop.launcher.animate_close()
        event.accept()

    def fade_in(self, duration: int = 200):
        if self._anim:
            self._anim.stop()
        if not self.isVisible():
            self._blur_opacity = 0.0
            self.show()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

    def fade_out(self, duration: int = 160, callback=None):
        if not self.isVisible() and self._blur_opacity <= 0.0:
            if callback:
                callback()
            return
        if self._anim:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InCubic)

        def _on_finish():
            self.hide()
            self._blur_opacity = 0.0
            if callback:
                callback()

        self._anim.finished.connect(_on_finish)
        self._anim.start()

    def paintEvent(self, event):
        if self._blur_opacity <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self._blur_opacity)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if blur_on:
            desktop = self.window()
            if desktop is None:
                desktop = self.parentWidget()
            blurred = None
            if desktop is not None and hasattr(desktop, "blurred_wallpaper"):
                blurred = getattr(desktop, "blurred_wallpaper", None)
            if blurred is None or blurred.isNull():
                blurred = SharedBlurProvider.get_blurred_pixmap()

            if blurred is not None and not blurred.isNull() and blurred.width() > 0:
                if blurred.size() != self.size():
                    # Aspect-cover + center-crop (duvar kağıdıyla hizalı)
                    _cover = blurred.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                    _cx = max(0, (_cover.width() - self.width()) // 2)
                    _cy = max(0, (_cover.height() - self.height()) // 2)
                    _crop = _cover.copy(_cx, _cy, self.width(), self.height())
                    p.drawPixmap(0, 0, _crop if not _crop.isNull() else _cover)
                else:
                    p.drawPixmap(0, 0, blurred)

            # Noise grain overlay (Windows Acrylic style)
            noise_pm = _generate_noise_pixmap()
            if not noise_pm.isNull():
                old_op = p.compositionMode()
                p.setCompositionMode(QPainter.CompositionMode_Overlay)
                nx = self.width() // noise_pm.width() + 1
                ny = self.height() // noise_pm.height() + 1
                for ix in range(nx):
                    for iy in range(ny):
                        p.drawPixmap(ix * noise_pm.width(), iy * noise_pm.height(), noise_pm)
                p.setCompositionMode(old_op)

            # Subtle contrast veil
            is_light = getattr(self.theme, "mode", "dark") == "light"
            p.fillRect(self.rect(), QColor(255, 255, 255, 25) if is_light else QColor(0, 0, 0, 40))
        else:
            # Blur disabled: semi-transparent dark/light overlay (same as launcher fallback)
            is_light = getattr(self.theme, "mode", "dark") == "light"
            if is_light:
                p.fillRect(self.rect(), QColor(255, 255, 255, 160))
            else:
                p.fillRect(self.rect(), QColor(10, 10, 14, 160))

        p.end()


class Launcher(QWidget):
    """Full application launcher overlay — Panel (frosted floating) / Fullscreen.

    Config keys:
      launcher.view        -> 'grid' | 'list'
      launcher.iconSize    -> 'small' | 'medium' | 'large'
      launcher.listGroup   -> 'alphabet' | 'flat'   (A-Z Harfleri / Düz Sıralı)
      launcher.fullscreen  -> bool
    """

    # Map iconSize -> (icon_px, card_min_w, card_min_h, font_scale)
    SIZE_MAP = {
        "small":  (28,  96, 78, 11.5),
        "medium": (40, 110, 96, 12.5),
        "large":  (52, 126, 112, 13.0),
    }
    # Liste görünümü için boyut eşlemesi (ikon, satır yüksekliği)
    LIST_SIZE_MAP = {
        "small":  (24, 48),
        "medium": (32, 56),
        "large":  (40, 64),
    }
    SIZE_ORDER = ["small", "medium", "large"]

    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("launcher")
        self.setVisible(False)
        self.setAttribute(Qt.WA_StyledBackground, False)

        # State from config
        self._view = self.theme.config.get("launcher.view", "grid")
        if self._view not in ("grid", "list"):
            # legacy 'style' mapping
            legacy = self.theme.config.get("launcher.style", "grid")
            self._view = "list" if legacy == "list" else "grid"
        self._size_key = self.theme.config.get("launcher.iconSize", "large")
        if self._size_key not in self.SIZE_MAP:
            self._size_key = "large"
        self._group = self.theme.config.get("launcher.listGroup", "alphabet")  # alphabet | flat
        self._fullscreen = bool(self.theme.config.get("launcher.fullscreen", False))
        self._category_filter = "all"
        self._search_text = ""
        self._blur_opacity = 0.0
        self._blur_anim = None
        self._is_closing = False
        self._anchored_top = True
        self._target_container_pos = QPoint(16, 54)

        # --- root overlay layout ---
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)

        # Center wrapper that will be stretched / centered (panel mode: anchored to Artan Linux button)
        self._center_wrap = QWidget(self)
        self._center_wrap.setObjectName("launcherWrap")
        self._center_wrap.setStyleSheet("background: transparent;")
        self._center_wrap.mousePressEvent = self.mousePressEvent
        self._wrap_lay = QVBoxLayout(self._center_wrap)
        self._wrap_lay.setContentsMargins(0, 0, 0, 0)
        self._wrap_lay.setAlignment(Qt.AlignCenter)
        wrap_lay = self._wrap_lay

        # Main frosted / solid panel container
        self.container = _LauncherContainer(self, self.theme, self._center_wrap)
        self.container.setObjectName("launcherContainer")
        # shadow-like border will be painted in paintEvent of container
        c_lay = QVBoxLayout(self.container)
        c_lay.setContentsMargins(16, 14, 16, 12)
        c_lay.setSpacing(10)
        self._c_lay = c_lay

        # ---- Search ----
        search_row = QHBoxLayout()
        search_row.setSpacing(0)
        self.search = QLineEdit()
        self.search.setObjectName("launcherSearch")
        self.search.setPlaceholderText(_("Search applications, settings, or commands..."))
        self.search.textChanged.connect(self._on_search)
        self.search.returnPressed.connect(self._on_search_return)
        self.search.setMinimumHeight(40)
        self.search.setClearButtonEnabled(True)
        try:
            mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
            icon_col = "#475569" if mode == "light" else "#94a3b8"
            self.search_action = self.search.addAction(SvgIconHelper.fixed_icon("search", icon_col, 15), QLineEdit.LeadingPosition)
        except Exception:
            self.search_action = None
        c_lay.addWidget(self.search)

        # ---- Control bar ----
        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        ctrl.setContentsMargins(0, 2, 0, 2)

        self.btn_fullscreen = QPushButton()
        self.btn_fullscreen.setObjectName("launcherCtrlBtn")
        self.btn_fullscreen.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_fullscreen.clicked.connect(self._toggle_fullscreen)
        ctrl.addWidget(self.btn_fullscreen)

        ctrl.addStretch(1)

        self.btn_sort = QPushButton()
        self.btn_sort.setObjectName("launcherCtrlBtn")
        self.btn_sort.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_sort.clicked.connect(self._toggle_sort)
        ctrl.addWidget(self.btn_sort)

        self.btn_size = QPushButton()
        self.btn_size.setObjectName("launcherCtrlBtn")
        self.btn_size.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_size.clicked.connect(self._cycle_size)
        ctrl.addWidget(self.btn_size)

        self.btn_view = QPushButton()
        self.btn_view.setObjectName("launcherCtrlBtn")
        self.btn_view.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_view.clicked.connect(self._toggle_view)
        ctrl.addWidget(self.btn_view)

        c_lay.addLayout(ctrl)

        # ---- Scroll area (grid or list) ----
        self.scroll = QScrollArea()
        self.scroll.setObjectName("launcherScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } "
                                  "QScrollBar:vertical { background: transparent; width: 8px; margin: 4px 0; }"
                                  "QScrollBar::handle:vertical { background: rgba(255,255,255,0.18); border-radius: 4px; min-height: 30px; }"
                                  "QScrollBar::handle:vertical:hover { background: rgba(255,255,255,0.28); }"
                                  "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }")
        self.scroll.setAlignment(Qt.AlignTop)

        self.content = QWidget()
        self.content.setObjectName("launcherContent")
        self.content.setStyleSheet("background: transparent;")
        self.scroll.setWidget(self.content)
        enable_drag_scroll(self.scroll)

        # Suppress context menu propagation on empty launcher space
        self._center_wrap.contextMenuEvent = lambda event: event.accept()
        self.scroll.contextMenuEvent = lambda event: event.accept()
        if self.scroll.viewport():
            self.scroll.viewport().contextMenuEvent = lambda event: event.accept()
        self.content.contextMenuEvent = lambda event: event.accept()

        # We keep two layouts and swap
        self._grid_layout = None
        self._list_layout = None
        self._current_cards = []  # references to widgets for cleanup

        c_lay.addWidget(self.scroll, 1)

        # ---- Footer (user + power) — büyütüldü
        self.footer = QFrame()
        self.footer.setObjectName("launcherFooter")
        self.footer.setFixedHeight(56)
        fl = QHBoxLayout(self.footer)
        fl.setContentsMargins(4, 8, 4, 4)
        fl.setSpacing(10)

        # Avatar + names
        self.avatar = QLabel("O")
        self.avatar.setFixedSize(30, 30)
        self.avatar.setAlignment(Qt.AlignCenter)
        self.avatar.setStyleSheet("background: #3b3bff; color: white; font-weight: 800; font-size: 13px; border-radius: 6px;")
        fl.addWidget(self.avatar)

        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        # Try to resolve real user name
        try:
            import getpass
            _u = getpass.getuser()
        except Exception:
            _u = "Onur"
        _display = _u.capitalize() if _u else "Onur"
        self.lbl_user = QLabel(_display)
        self.lbl_user.setStyleSheet(f"color: {self.theme.text}; font-weight: 700; font-size: 13px; background: transparent;")
        name_col.addWidget(self.lbl_user)
        self.lbl_role = QLabel(_("Artan Linux Administrator"))
        self.lbl_role.setStyleSheet(f"color: {self.theme.text_secondary}; font-size: 11px; background: transparent;")
        name_col.addWidget(self.lbl_role)
        fl.addLayout(name_col)
        fl.addStretch(1)

        self.power_btn = QPushButton()
        self.power_btn.setObjectName("launcherPowerBtn")
        self.power_btn.setFixedSize(38, 38)
        self.power_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.power_btn.setToolTip(_("Shut Down"))
        self.power_btn.setIcon(SvgIconHelper.icon("power", self.theme.text_secondary, 15))
        self.power_btn.setIconSize(QSize(15, 15))
        self.power_btn.clicked.connect(self._power_menu)
        fl.addWidget(self.power_btn)

        # Divider line above footer is drawn via stylesheet border-top
        c_lay.addWidget(self.footer)

        # Assemble wrap — stretch 0 so fixed size + layout alignment can anchor
        wrap_lay.addWidget(self.container, 0)
        self._wrap_lay = wrap_lay
        self._root.addWidget(self._center_wrap, 1)

        # Initial sync
        self._sync_controls()
        self._apply_mode_geometry()
        self._rebuild()

        # Live updates when icon theme or language changes
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", lambda _: self._rebuild())
            bus.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, lang_code=None):
        """Retranslates launcher UI controls and app names live when language changes."""
        if hasattr(self, "search"):
            self.search.setPlaceholderText(_("Search applications, settings, or commands..."))
        if hasattr(self, "lbl_role"):
            self.lbl_role.setText(_("Artan Linux Administrator"))
        if hasattr(self, "power_btn"):
            self.power_btn.setToolTip(_("Shut Down"))
        self._sync_controls()
        self._rebuild()
        self.update()

    # -- helpers --
    def _icon_px(self) -> int:
        return self.SIZE_MAP[self._size_key][0]

    def _sync_controls(self):
        icon_color = "#94a3b8"
        # Fullscreen button
        if self._fullscreen:
            # In fullscreen, button shows "Panel Modu" to go back
            self.btn_fullscreen.setIcon(SvgIconHelper.icon("minimize_screen", icon_color, 14))
            self.btn_fullscreen.setText(f" {_('Panel Mode')}")
        else:
            self.btn_fullscreen.setIcon(SvgIconHelper.icon("fullscreen", icon_color, 14))
            self.btn_fullscreen.setText(f" {_('Full Screen')}")
        self.btn_fullscreen.setIconSize(QSize(14, 14))

        # Size button — cycles Küçük/Orta/Büyük
        size_labels = {
            "small": _("Small"),
            "medium": _("Medium"),
            "large": _("Large"),
        }
        label = size_labels.get(self._size_key, _("Medium"))
        self.btn_size.setIcon(SvgIconHelper.icon("icon_size", icon_color, 14))
        self.btn_size.setIconSize(QSize(14, 14))
        self.btn_size.setText(f" {label}")

        # View toggle button
        if self._view == "grid":
            self.btn_view.setIcon(SvgIconHelper.icon("grid", icon_color, 14))
            self.btn_view.setText(f" {_('Grid')}")
        else:
            self.btn_view.setIcon(SvgIconHelper.icon("list", icon_color, 14))
            self.btn_view.setText(f" {_('List')}")
        self.btn_view.setIconSize(QSize(14, 14))

        # Sort button only visible in Liste mode
        if self._view == "list":
            self.btn_sort.show()
            if self._group == "alphabet":
                self.btn_sort.setIcon(SvgIconHelper.icon("sort_alpha", icon_color, 14))
                self.btn_sort.setText(f" {_('A-Z Alphabet')}")
            else:
                self.btn_sort.setIcon(SvgIconHelper.icon("sort_flat", icon_color, 14))
                self.btn_sort.setText(f" {_('Flat List')}")
            self.btn_sort.setIconSize(QSize(14, 14))
        else:
            self.btn_sort.hide()

        # Refresh styles
        for b in (self.btn_fullscreen, self.btn_sort, self.btn_size, self.btn_view):
            b.style().unpolish(b)
            b.style().polish(b)

    def _apply_mode_geometry(self):
        # Adjust container sizing & overlay background hint
        # Called on resize and mode toggle. Actual geometry set via showEvent/resizeEvent.
        self.update()

    # -- signal handlers --
    def _toggle_fullscreen(self):
        self._fullscreen = not self._fullscreen
        self.theme.config.set("launcher.fullscreen", self._fullscreen)
        self._sync_controls()
        # Konum ve boyut anında güncellensin — resize beklenmeden
        if self.isVisible() and self.parentWidget():
            self.setGeometry(self.parentWidget().rect())
        self._update_container_geometry()
        self._rebuild()
        self.update()
        if hasattr(self, "container") and self.container:
            self.container.update()
        # Tam ekranda paneller gizlenir (yükseklik en yukarıdan en aşağıya)
        desktop = self.window()
        if desktop is None:
            desktop = self.parentWidget()
        if desktop and hasattr(desktop, "_sync_launcher_panels"):
            desktop._sync_launcher_panels()
            # Tam ekranda launcher en üstte olmalı (paneller gizli)
            if self._fullscreen and self.isVisible():
                self.raise_()
            elif not self._fullscreen and self.isVisible():
                # Panel moduna dönerken launcher paneller altında kalsın
                self.lower()
                if hasattr(desktop, "wallpaper") and desktop.wallpaper:
                    desktop.wallpaper.lower()
                if hasattr(desktop, "shortcuts") and desktop.shortcuts:
                    desktop.shortcuts.lower()
                    desktop.wallpaper.lower()
                self.raise_()
                for p in getattr(desktop, "panels", []):
                    if p:
                        p.raise_()
                if getattr(desktop, "dock", None) and desktop.dock.isVisible():
                    desktop.dock.raise_()

    def _cycle_size(self):
        idx = self.SIZE_ORDER.index(self._size_key)
        self._size_key = self.SIZE_ORDER[(idx + 1) % len(self.SIZE_ORDER)]
        self.theme.config.set("launcher.iconSize", self._size_key)
        self._sync_controls()
        self._rebuild()

    def _toggle_view(self):
        self._view = "list" if self._view == "grid" else "grid"
        self.theme.config.set("launcher.view", self._view)
        self._sync_controls()
        self._rebuild()

    def _toggle_sort(self):
        self._group = "flat" if self._group == "alphabet" else "alphabet"
        self.theme.config.set("launcher.listGroup", self._group)
        self._sync_controls()
        self._rebuild()

    def _on_search(self, text: str):
        self._search_text = text or ""
        self._rebuild()

    def _on_search_return(self):
        # Launch first visible result on Enter
        if self._current_cards:
            first = self._current_cards[0]
            if isinstance(first, _AppGridCard):
                self._launch(first.app.get("exec", ""))
            elif isinstance(first, _AppListRow):
                self._launch(first.app.get("exec", ""))

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(QPoint(0, self.power_btn.height())))

    # -- population --
    def _filtered_apps(self):
        from src.vitre_shell.services.apps_manager import apps_manager
        # Use search + optional category filter (currently always all; could extend)
        apps = apps_manager.search(self._search_text, self._category_filter if hasattr(self, '_category_filter') else apps_manager.ALL)
        return apps

    def _clear_content(self):
        # Remove all children from content — PySide6 safe variant (no sip)
        old = self.content.layout()
        if old is not None:
            while old.count():
                item = old.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            si = sub.takeAt(0)
                            sw = si.widget()
                            if sw is not None:
                                sw.deleteLater()
                        # sub will be deleted with w==None path
            # Detach layout without sip: reparent to a temporary widget then delete
            tmp = QWidget()
            tmp.setLayout(old)
            tmp.deleteLater()
        else:
            for ch in list(self.content.findChildren(QWidget)):
                if ch.parent() is self.content:
                    ch.deleteLater()
        self._current_cards.clear()
        self._grid_layout = None
        self._list_layout = None

    def _rebuild(self):
        apps = self._filtered_apps()
        self._clear_content()

        if self._view == "grid":
            self._build_grid(apps)
        else:
            if self._group == "alphabet":
                self._build_list_grouped(apps)
            else:
                self._build_list_flat(apps)

        # After rebuild, sync scrollbar visibility and ensure container updates
        self.content.update()
        self.scroll.update()
        # Yeni kartlar için sürükle-kaydır filtresini tazele
        try:
            enable_drag_scroll(self.scroll)
        except Exception:
            pass

    def _build_grid(self, apps):
        from PySide6.QtWidgets import QGridLayout as _GL
        lay = _GL(self.content)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(14)
        lay.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self._grid_layout = lay

        icon_px = self._icon_px()
        # columns depend on fullscreen: 6 vs 4, but responsive fallback
        cols = 6 if self._fullscreen else 4
        # Dynamically shrink cols if container too narrow (e.g., small window)
        try:
            cw = max(360, self.container.width() - 40)
            card_w = self.SIZE_MAP[self._size_key][1] + 18
            max_cols = max(2, cw // card_w)
            cols = min(cols, max_cols)
        except Exception:
            pass

        for i, app in enumerate(apps):
            card = _AppGridCard(app, icon_px, self.theme, self.content)
            # Map size -> min card size
            _, cw, ch, _ = self.SIZE_MAP[self._size_key]
            card.setMinimumSize(cw, ch)
            card.setMaximumSize(cw + 12, ch + 8)
            card.clicked.connect(lambda _=False, e=app.get("exec", ""): self._launch(e))
            lay.addWidget(card, i // cols, i % cols, Qt.AlignHCenter | Qt.AlignTop)
            self._current_cards.append(card)

        # Izgara ortalansın — sağda boşluk kalmaması için kolonlar eşit esnesin, grid blok merkezde
        for c in range(cols):
            lay.setColumnStretch(c, 1)
        for c in range(cols, 8):
            lay.setColumnStretch(c, 0)
        lay.setRowStretch((len(apps) // cols) + 1, 1)

        if not apps:
            empty = QLabel(_("No results found"), alignment=Qt.AlignCenter)
            empty.setStyleSheet(f"color: {self.theme.text_muted}; font-size: 13px; padding: 32px; background: transparent;")
            lay.addWidget(empty, 0, 0, 1, cols)

    def _build_list_flat(self, apps):
        lay = QVBoxLayout(self.content)
        lay.setContentsMargins(2, 4, 6, 4)
        lay.setSpacing(2)
        lay.setAlignment(Qt.AlignTop)
        self._list_layout = lay

        icon_px, row_h = self.LIST_SIZE_MAP.get(self._size_key, (32, 56))
        for app in apps:
            row = _AppListRow(app, self.theme, icon_px, self.content)
            row.clicked.connect(lambda a, e=app.get("exec",""): self._launch(e))
            row.setFixedHeight(row_h)
            lay.addWidget(row)
            self._current_cards.append(row)

        if not apps:
            empty = QLabel(_("No results found"), alignment=Qt.AlignCenter)
            empty.setStyleSheet(f"color: {self.theme.text_muted}; font-size: 13px; padding: 32px; background: transparent;")
            lay.addWidget(empty)
        lay.addStretch(1)

    def _build_list_grouped(self, apps):
        lay = QVBoxLayout(self.content)
        lay.setContentsMargins(2, 4, 6, 4)
        lay.setSpacing(0)
        lay.setAlignment(Qt.AlignTop)
        self._list_layout = lay

        # Group by first letter (Turkish-aware upper)
        from collections import OrderedDict
        groups = OrderedDict()
        for app in sorted(apps, key=lambda a: a.get("name","").lower()):
            name = app.get("name", "").strip()
            letter = (name[0].upper() if name else "#")
            # Normalize Turkish chars: keep as-is but upper already
            if letter not in groups:
                groups[letter] = []
            groups[letter].append(app)

        # Sort letters A-Z then others
        icon_px, row_h = self.LIST_SIZE_MAP.get(self._size_key, (32, 56))
        for letter in sorted(groups.keys()):
            hdr = _LetterHeader(letter, self.theme, self.content)
            lay.addWidget(hdr)
            for app in groups[letter]:
                row = _AppListRow(app, self.theme, icon_px, self.content)
                row.clicked.connect(lambda a, e=app.get("exec",""): self._launch(e))
                row.setFixedHeight(row_h)
                lay.addWidget(row)
                self._current_cards.append(row)

        if not groups:
            empty = QLabel(_("No results found"), alignment=Qt.AlignCenter)
            empty.setStyleSheet(f"color: {self.theme.text_muted}; font-size: 13px; padding: 32px; background: transparent;")
            lay.addWidget(empty)
        lay.addStretch(1)

    def get_blur_opacity(self) -> float:
        return self._blur_opacity

    def set_blur_opacity(self, val: float):
        self._blur_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    blur_opacity = Property(float, get_blur_opacity, set_blur_opacity)

    def _launch(self, exec_cmd):
        self.bridge.launch_app(exec_cmd)
        self.animate_close()

    def animate_open(self):
        self._is_closing = False
        if self._blur_anim:
            self._blur_anim.stop()
        self._search_text = ""
        self.search.clear()
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        icon_col = "#475569" if mode == "light" else "#94a3b8"
        if getattr(self, "search_action", None):
            self.search_action.setIcon(SvgIconHelper.fixed_icon("search", icon_col, 15))
        self._rebuild()
        self.search.setFocus()
        if self.parentWidget():
            self.setGeometry(self.parentWidget().rect())
        self._update_container_geometry()
        self.show()
        self.raise_()

        # 1. Animate blur overlay
        self._blur_anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._blur_anim.setDuration(220)
        self._blur_anim.setStartValue(self._blur_opacity)
        self._blur_anim.setEndValue(1.0)
        self._blur_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._blur_anim.start()

        # 2. Animate container card
        target_pos = getattr(self, "_target_container_pos", self.container.pos())
        slide_offset = -14 if getattr(self, "_anchored_top", True) else 14
        start_pos = QPoint(target_pos.x(), target_pos.y() + slide_offset)
        self.container.animator.animate_show(start_pos, target_pos, duration=220, easing=QEasingCurve.Type.OutCubic)

    def animate_close(self, callback=None):
        if not self.isVisible() or self._is_closing:
            if callback:
                callback()
            return
        self._is_closing = True
        if self._blur_anim:
            self._blur_anim.stop()

        # 1. Animate blur overlay
        self._blur_anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._blur_anim.setDuration(160)
        self._blur_anim.setStartValue(self._blur_opacity)
        self._blur_anim.setEndValue(0.0)
        self._blur_anim.setEasingCurve(QEasingCurve.Type.InCubic)

        # 2. Animate container card
        current_pos = self.container.pos()
        slide_offset = -12 if getattr(self, "_anchored_top", True) else 12
        end_pos = QPoint(current_pos.x(), current_pos.y() + slide_offset)
        self.container.animator.animate_hide(end_pos=end_pos, duration=160, easing=QEasingCurve.Type.InCubic)

        def _on_finish():
            self.hide()
            self._is_closing = False
            self._blur_opacity = 0.0
            desktop = self.window() or self.parentWidget()
            if desktop and hasattr(desktop, "_sync_launcher_panels"):
                try:
                    desktop._sync_launcher_panels()
                    if hasattr(desktop, "_update_background_blur"):
                        desktop._update_background_blur()
                except Exception:
                    pass
            if callback:
                callback()

        self._blur_anim.finished.connect(_on_finish)
        self._blur_anim.start()

    def _power_menu(self):
        from src.vitre_shell.qvitre.menu import QVitreMenu
        from src.vitre_shell.services.session import session_service
        menu = QVitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        a_lock = menu.addAction(SvgIconHelper.icon("lock", "#ffffff", 16), _("Lock Screen (Super+L)"))
        a_switch = menu.addAction(SvgIconHelper.icon("user", "#ffffff", 16), _("Switch User"))
        a_logout = menu.addAction(SvgIconHelper.icon("log_out", "#ffffff", 16), _("Log Out"))
        menu.addSeparator()
        a_suspend = menu.addAction(SvgIconHelper.icon("moon", "#ffffff", 16), _("Sleep (Suspend)"))
        a_reboot = menu.addAction(SvgIconHelper.icon("refresh", "#ffffff", 16), _("Restart"))
        a_power = menu.addAction(SvgIconHelper.icon("power", "#f87171", 16), _("Shut Down"))

        pos = self.power_btn.mapToGlobal(QPoint(0, -180))
        act = menu.exec(pos)
        if act == a_lock:
            self.animate_close(callback=session_service.lock_screen)
        elif act == a_switch:
            self.animate_close(callback=session_service.switch_user)
        elif act == a_logout:
            self.animate_close(callback=session_service.logout)
        elif act == a_suspend:
            session_service.suspend()
        elif act == a_reboot:
            session_service.reboot()
        elif act == a_power:
            session_service.power_off()

    def _is_empty_space_click(self, global_pos: QPoint) -> bool:
        """Checks whether a click at global_pos landed on an empty area of the launcher."""
        local_pos = self.mapFromGlobal(global_pos)
        if not self.rect().contains(local_pos):
            return True
        clicked = self.childAt(local_pos)
        if clicked is None:
            return True

        cur = clicked
        while cur is not None and cur is not self:
            if isinstance(cur, (_AppGridCard, _AppListRow, _LetterHeader)):
                return False
            if isinstance(cur, (QPushButton, QToolButton, QLineEdit)):
                return False
            from PySide6.QtWidgets import QScrollBar
            if isinstance(cur, QScrollBar):
                return False
            if cur is getattr(self, "avatar", None) or cur is getattr(self, "lbl_user", None) or cur is getattr(self, "lbl_role", None):
                return False
            cur = cur.parent() if hasattr(cur, "parent") else None

        return True

    # -- events --
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.animate_close()
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        event.accept()

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = self.mapToGlobal(pos)
        if not self._fullscreen:
            c_pos = self.container.mapTo(self, QPoint(0, 0))
            abs_rect = QRect(c_pos, self.container.size())
            if not abs_rect.contains(pos):
                self.animate_close()
                event.accept()
                return
        else:
            if self._is_empty_space_click(gpos):
                self.animate_close()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

    def hideEvent(self, event):
        super().hideEvent(event)
        desktop = self.window() or self.parentWidget()
        if desktop and hasattr(desktop, "_sync_launcher_panels"):
            if getattr(desktop, "launcher", None) is not self:
                return
            try:
                desktop._sync_launcher_panels()
                if hasattr(desktop, "_update_background_blur"):
                    desktop._update_background_blur()
            except Exception:
                pass

    def showEvent(self, event):
        self._search_text = ""
        self.search.clear()
        self._rebuild()
        self.search.setFocus()
        if self.parentWidget():
            self.setGeometry(self.parentWidget().rect())
        self._update_container_geometry()
        super().showEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_container_geometry()
        if self._view == "grid" and self.isVisible():
            self._rebuild()

    def _update_container_geometry(self):
        if self.width() <= 0 or self.height() <= 0:
            return
        avail_w = self.width()
        avail_h = self.height()
        wrap = getattr(self, "_wrap_lay", None) or self._center_wrap.layout()
        if self._fullscreen:
            self.container.setMinimumSize(avail_w, avail_h)
            self.container.setMaximumSize(avail_w, avail_h)
            wrap.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            wrap.setContentsMargins(0, 0, 0, 0)
            self._target_container_pos = QPoint(0, 0)
            self._anchored_top = True
            side_pad = max(16, int(avail_w * 0.10))
            if hasattr(self, "_c_lay") and self._c_lay:
                self._c_lay.setContentsMargins(side_pad, 20, side_pad, 24)
        else:
            if hasattr(self, "_c_lay") and self._c_lay:
                self._c_lay.setContentsMargins(16, 14, 16, 12)
            desktop = self.window() or self.parentWidget()
            panel_mode = "dual"
            if desktop is not None and hasattr(desktop, "theme") and hasattr(desktop.theme, "config"):
                panel_mode = desktop.theme.config.get("panel.mode", "dual")
            elif hasattr(self, "theme") and hasattr(self.theme, "config"):
                panel_mode = self.theme.config.get("panel.mode", "dual")

            if panel_mode == "dual":
                # Dual Mode: Her zaman üst panelin altına konumlan
                tp = getattr(desktop, "top_panel", None) if desktop else None
                top_y = (tp.geometry().bottom() + 8) if (tp is not None and tp.geometry().height() > 0) else (self.theme.panel_height + 14)
                left_x = (tp.geometry().left() + 8) if (tp is not None and tp.geometry().width() > 0) else 16

                dlg_w = min(840, avail_w - 32)
                dlg_h = min(540, avail_h - top_y - 24)
                self.container.setMinimumSize(dlg_w, dlg_h)
                self.container.setMaximumSize(dlg_w, dlg_h)

                x = max(8, min(left_x, avail_w - dlg_w - 8))
                y = max(8, min(top_y, avail_h - dlg_h - 8))

                wrap.setAlignment(Qt.AlignTop | Qt.AlignLeft)
                wrap.setContentsMargins(x, y, avail_w - x - dlg_w, avail_h - y - dlg_h)
                self._target_container_pos = QPoint(x, y)
                self._anchored_top = True
            else:
                # Single Bottom Mode: Her zaman alt panelin üstüne temiz boşlukla konumlan
                bp = getattr(desktop, "bottom_panel", None) if desktop else None
                bot_panel_h = (bp.geometry().height()) if (bp is not None and bp.geometry().height() > 0) else self.theme.dock_height
                bot_y_offset = bot_panel_h + 16
                left_x = (bp.geometry().left() + 8) if (bp is not None and bp.geometry().width() > 0) else 16

                dlg_w = min(840, avail_w - 32)
                dlg_h = min(540, avail_h - bot_y_offset - 24)
                self.container.setMinimumSize(dlg_w, dlg_h)
                self.container.setMaximumSize(dlg_w, dlg_h)

                x = max(8, min(left_x, avail_w - dlg_w - 8))
                y = avail_h - bot_y_offset - dlg_h
                y = max(8, min(y, avail_h - dlg_h - bot_y_offset))

                wrap.setAlignment(Qt.AlignTop | Qt.AlignLeft)
                wrap.setContentsMargins(x, y, avail_w - x - dlg_w, avail_h - y - dlg_h)
                self._target_container_pos = QPoint(x, y)
                self._anchored_top = False

    def paintEvent(self, event):
        if self._blur_opacity <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self._blur_opacity)
        desktop = self.window() or self.parentWidget()
        blurred = None
        if desktop is not None and hasattr(desktop, "blurred_wallpaper"):
            blurred = getattr(desktop, "blurred_wallpaper", None)
        if blurred is not None and not blurred.isNull() and blurred.width() > 0:
            if blurred.size() != self.size():
                # Aspect-cover + center-crop (duvar kağıdıyla hizalı)
                _cover = blurred.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                _cx = max(0, (_cover.width() - self.width()) // 2)
                _cy = max(0, (_cover.height() - self.height()) // 2)
                _crop = _cover.copy(_cx, _cy, self.width(), self.height())
                p.drawPixmap(0, 0, _crop if not _crop.isNull() else _cover)
            else:
                p.drawPixmap(0, 0, blurred)

            # Noise grain overlay (Windows Acrylic style)
            noise_pm = _generate_noise_pixmap()
            if not noise_pm.isNull():
                old_op = p.compositionMode()
                p.setCompositionMode(QPainter.CompositionMode_Overlay)
                nx = self.width() // noise_pm.width() + 1
                ny = self.height() // noise_pm.height() + 1
                for ix in range(nx):
                    for iy in range(ny):
                        p.drawPixmap(ix * noise_pm.width(), iy * noise_pm.height(), noise_pm)
                p.setCompositionMode(old_op)

            p.fillRect(self.rect(), QColor(0, 0, 0, 70))
        else:
            p.fillRect(self.rect(), QColor(0, 0, 0, 160))
        p.end()

# Container frosted glass paint hook — monkey-patched onto instance
# We override Launcher.container paintEvent dynamically by installing an event filter?
# Simpler: subclass QFrame for container with custom paint. For minimal diff we install
# a paintEvent override via instance attribute using a small helper class.
# To keep single-file edit minimal, we instead draw container's frosted glass here
# after children via overlay? Instead we give container a custom paint via subclass above.
# So we define _LauncherContainer class and swap:
# (Handled by wrapping paint in Launcher.paintEvent drawing container area with blur slice)



# --------------------------------------------------------------------------- #
# Notifications
# --------------------------------------------------------------------------- #
class NotificationCard(QFrame):
    dismissed = Signal(int)

    def __init__(self, notif: dict, theme, parent=None):
        super().__init__(parent)
        self.notif = notif
        self.theme = theme
        self.setObjectName("notifCard")
        self.setFixedWidth(340)

        # Drop shadow effect
        try:
            from PySide6.QtWidgets import QGraphicsDropShadowEffect
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(16)
            shadow.setColor(QColor(0, 0, 0, 90))
            shadow.setOffset(0, 4)
            self.setGraphicsEffect(shadow)
        except Exception:
            pass

        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(12)

        # 1. Left Icon Badge (38x38)
        icon_name = notif.get("icon", "bell")
        if icon_name == "preferences-system-notifications":
            icon_name = "bell"

        self.icon_badge = QLabel()
        self.icon_badge.setFixedSize(38, 38)
        self.icon_badge.setAlignment(Qt.AlignCenter)
        badge_bg = getattr(theme, "banner_bg", "rgba(59, 130, 246, 0.15)")
        badge_border = getattr(theme, "banner_border", "rgba(59, 130, 246, 0.3)")
        self.icon_badge.setStyleSheet(f"""
            QLabel {{
                background: {badge_bg};
                border: 1px solid {badge_border};
                border-radius: 10px;
            }}
        """)

        accent_col = getattr(theme, "accent", "#38bdf8")
        pm = SvgIconHelper.pixmap(icon_name, accent_col, 20)
        if pm and not pm.isNull():
            self.icon_badge.setPixmap(pm)
        else:
            self.icon_badge.setText("🔔")
        root_layout.addWidget(self.icon_badge, 0, Qt.AlignTop)

        # 2. Right content layout
        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(3)

        # Top row: app_name · time_str ... [✕]
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        app_name = notif.get("app_name", "Artan Linux")
        time_str = notif.get("time_str", "")
        top_text = f"{app_name}" + (f"  ·  {time_str}" if time_str else "")
        self.lbl_top = QLabel(top_text)
        self.lbl_top.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px; font-weight: 600; background: transparent;")
        top_row.addWidget(self.lbl_top)
        top_row.addStretch(1)

        self.btn_close = QPushButton("✕")
        self.btn_close.setFixedSize(18, 18)
        self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {theme.text_muted};
                font-size: 11px;
                font-weight: bold;
                border-radius: 9px;
            }}
            QPushButton:hover {{
                background: rgba(255, 255, 255, 0.15);
                color: {theme.text};
            }}
        """)
        self.btn_close.clicked.connect(lambda: self.dismissed.emit(self.notif.get("id", -1)))
        top_row.addWidget(self.btn_close)
        content_layout.addLayout(top_row)

        # Summary title
        summary = notif.get("summary", "")
        self.lbl_summary = QLabel(summary)
        self.lbl_summary.setStyleSheet(f"color: {theme.text}; font-size: 13px; font-weight: 700; background: transparent;")
        self.lbl_summary.setWordWrap(True)
        content_layout.addWidget(self.lbl_summary)

        # Body text
        body = notif.get("body", "")
        if body:
            self.lbl_body = QLabel(body)
            self.lbl_body.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11.5px; background: transparent;")
            self.lbl_body.setWordWrap(True)
            content_layout.addWidget(self.lbl_body)

        root_layout.addLayout(content_layout, 1)

        # 10s Timer (default 10000ms)
        timeout = notif.get("timeout_ms", 10000)
        self._timer = None
        if timeout and notif.get("urgency", 1) < 2:
            self._timer = QTimer(self)
            self._timer.setSingleShot(True)
            self._timer.timeout.connect(lambda: self.dismissed.emit(self.notif.get("id", -1)))
            self._timer.start(timeout)

    def enterEvent(self, event):
        if self._timer and self._timer.isActive():
            self._timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._timer:
            self._timer.start(3000)  # 3s grace after hover
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self.dismissed.emit(self.notif.get("id", -1))
        super().mousePressEvent(event)


class NotificationStack(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("notifStack")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignTop)
        self._card_layout = layout

        self.cards = {}
        self.hide()

    def add(self, notif: dict):
        nid = notif.get("id")
        if nid is None:
            nid = id(notif)
            notif["id"] = nid

        if nid in self.cards:
            self.remove(nid)

        card = NotificationCard(notif, self.theme, self)
        card.dismissed.connect(self.remove)
        self._card_layout.insertWidget(0, card)
        self.cards[nid] = card
        card.show()

        self._update_geometry()
        self.show()
        self.raise_()

    def remove(self, nid: int):
        card = self.cards.pop(nid, None)
        if card:
            self._card_layout.removeWidget(card)
            card.deleteLater()
        self._update_geometry()
        if not self.cards:
            self.hide()

    def _update_geometry(self):
        if not self.cards:
            self.hide()
            return
        desk = self.parentWidget()
        if not desk:
            return

        top_offset = 12
        if hasattr(desk, "top_panel") and desk.top_panel and desk.top_panel.isVisible():
            top_offset = desk.top_panel.geometry().bottom() + 10

        w = 340
        x = desk.width() - w - 16

        total_h = 0
        for card in self.cards.values():
            total_h += max(card.sizeHint().height(), 64)
        total_h += max(0, len(self.cards) - 1) * self._card_layout.spacing()

        self.setGeometry(x, top_offset, w, max(total_h, 30))
        self.raise_()


# --------------------------------------------------------------------------- #
# OSD (On-Screen Display for Volume / Brightness) — sadece klavye tetikler
# --------------------------------------------------------------------------- #
class OSD(QFrame):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("osd")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(360, 84)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        # Üst satır: ikon + başlık + yüzde
        top = QHBoxLayout()
        top.setSpacing(10)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(24, 24)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        top.addWidget(self.icon_lbl)

        self.title_lbl = QLabel("", alignment=Qt.AlignLeft | Qt.AlignVCenter)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent;")
        top.addWidget(self.title_lbl)

        top.addStretch(1)

        self.percent_lbl = QLabel("", alignment=Qt.AlignRight | Qt.AlignVCenter)
        self.percent_lbl.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent; min-width: 44px;")
        top.addWidget(self.percent_lbl)
        root.addLayout(top)

        # Alt: progress bar (frosted slider görünümü)
        self.bar = QSlider(Qt.Horizontal)
        self.bar.setRange(0, 100)
        self.bar.setEnabled(False)  # sadece gösterim, sürüklenmez
        self.bar.setFixedHeight(10)
        # QSlider handle gizli, sadece groove + sub-page görünecek
        self.bar.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 6px;
                background: rgba(255,255,255,0.18);
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5);
                border-radius: 3px;
            }
            QSlider::add-page:horizontal {
                background: rgba(255,255,255,0.18);
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                width: 0px;
                height: 0px;
                margin: -4px 0;
                background: transparent;
                border: none;
            }
        """)
        root.addWidget(self.bar)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._hide_animated)

    def _hide_animated(self):
        end_pos = QPoint(self.x(), self.y() + 8)
        self.animator.animate_hide(end_pos=end_pos, duration=160)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

    def show_osd(self, data: dict):
        typ = data.get("type")
        val = int(data.get("value", 0))
        muted = data.get("muted", False)
        # Klavyeden gelen OSD — slider/panel tekerleği artık tetiklemiyor (show_osd=False)
        if typ == "volume":
            if muted or val == 0:
                icon_name = "volume_mute"
                self.title_lbl.setText(_("Volume muted"))
                self.percent_lbl.setText(_("Muted"))
            elif val < 40:
                icon_name = "volume_low"
                self.title_lbl.setText(_("Volume"))
                self.percent_lbl.setText(f"%{val}")
            else:
                icon_name = "volume_high"
                self.title_lbl.setText(_("Volume"))
                self.percent_lbl.setText(f"%{val}")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, self.theme.text, 22))
            self.bar.setValue(0 if muted else val)
        else:
            # brightness
            self.title_lbl.setText(_("Brightness"))
            self.percent_lbl.setText(f"%{val}")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("sun", self.theme.text, 22))
            self.bar.setValue(val)

        # Tema rengine göre ikon/text güncelle
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {self.theme.text}; background: transparent;")
        self.percent_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {self.theme.text}; background: transparent; min-width: 44px;")

        desktop = self.window() or self.parentWidget()
        x = (desktop.width() - self.width()) // 2 if desktop else 100
        y = (desktop.height() - self.height() - 96) if desktop else 100
        start_pos = QPoint(x, y + 14)
        end_pos = QPoint(x, y)

        self._hide_timer.stop()
        self._hide_timer.start(1800)

        if not self.isVisible() or self.animator.is_closing:
            self.animator.animate_show(start_pos, end_pos, duration=180)
        else:
            self.move(end_pos)
            self.raise_()
            self.update()
