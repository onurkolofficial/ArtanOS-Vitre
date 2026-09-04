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
    QGraphicsOpacityEffect, QToolTip,
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QDateTime, QDate, QRect, QRectF, QPoint, QPointF,
    QEvent, QMimeData, Property, QEasingCurve, QPropertyAnimation, QFileSystemWatcher,
    QUrl,
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont,
    QPen, QBrush, QAction, QDrag, QDragEnterEvent, QDragMoveEvent, QDragLeaveEvent, QDropEvent,
    QShortcut, QKeySequence, QGuiApplication, QKeyEvent,
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper, HAS_SVG
from src.vitre_shell.qvitre.scroll import enable_drag_scroll
from src.vitre_shell.qvitre.animation import WidgetAnimator
from src.vitre_shell.qvitre.slider import QVitreSlider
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
        # 1. Paint blurred crop slice from desktop or SharedBlurProvider
        desktop = widget.window()
        bw = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper and not desktop.blurred_wallpaper.isNull():
            bw = desktop.blurred_wallpaper
        elif hasattr(SharedBlurProvider, "_cached_pixmap") and SharedBlurProvider._cached_pixmap and not SharedBlurProvider._cached_pixmap.isNull():
            bw = SharedBlurProvider._cached_pixmap
        else:
            bw = SharedBlurProvider.get_blurred_pixmap()

        if bw and not bw.isNull() and bw.width() > 0 and bw.height() > 0:
            pos = widget.mapTo(desktop, QPoint(0, 0)) if desktop else widget.mapToGlobal(QPoint(0, 0))
            d_w = max(1, desktop.width() if desktop else bw.width())
            d_h = max(1, desktop.height() if desktop else bw.height())

            scale_x = bw.width() / float(d_w)
            scale_y = bw.height() / float(d_h)

            sx = int(pos.x() * scale_x)
            sy = int(pos.y() * scale_y)
            sw = int(w_w * scale_x)
            sh = int(w_h * scale_y)

            sx = max(0, min(sx, bw.width() - 1))
            sy = max(0, min(sy, bw.height() - 1))
            sw = max(1, min(sw, bw.width() - sx))
            sh = max(1, min(sh, bw.height() - sy))

            crop = bw.copy(sx, sy, sw, sh)
            if not crop.isNull():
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
        self._path = path
        self._rescale()

    def _rescale(self):
        if not self._path:
            return
        pm = QPixmap(self._path)
        if pm.isNull():
            return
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

        self.setObjectName("desktopShortcut")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setText(name)

        from src.vitre_shell.core.config import config as app_config
        self.icon_size = getattr(layer, "current_icon_size", int(app_config.get("desktop.iconSize", 44)))
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAcceptDrops(True)

        self._drag_start_global_pos = None
        self._ctrl_at_press = False
        self._was_selected_at_press = False
        self._is_renaming = False

        # Inline Rename Editor
        self.name_edit = QLineEdit(self)
        self.name_edit.setObjectName("desktopShortcutEdit")
        self.name_edit.setAlignment(Qt.AlignCenter)
        self.name_edit.hide()
        self.name_edit.installEventFilter(self)

        self.set_icon_size(self.icon_size)

    def set_icon_size(self, size: int):
        """Dynamically scales icon, button dimensions, font size, and geometry."""
        self.icon_size = size
        if size <= 36:
            btn_w, btn_h = 76, 72
        elif size >= 56:
            btn_w, btn_h = 104, 96
        else:
            btn_w, btn_h = 88, 82

        self.setIconSize(QSize(size, size))
        self.setFixedSize(btn_w, btn_h)
        if hasattr(self, "name_edit"):
            self.name_edit.setGeometry(2, max(0, btn_h - 26), max(10, btn_w - 4), 24)
        self.update_theme()
        self.update_icon()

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
        accent = self.theme.accent
        accent_trans = self.theme.translucent(accent, 0.25)
        accent_hover = self.theme.translucent(accent, 0.12)
        text_color = "#ffffff"
        size = getattr(self, "icon_size", 44)
        font_px = 11 if size <= 36 else (13 if size >= 56 else 12)
        self.setStyleSheet(f"""
            QToolButton#desktopShortcut {{
                color: {text_color};
                background-color: transparent;
                border: 1.5px solid transparent;
                border-radius: 8px;
                font-size: {font_px}px;
                font-weight: 600;
                padding: 4px;
            }}
            QToolButton#desktopShortcut:hover {{
                background-color: {accent_hover};
                border: 1.5px solid {self.theme.translucent(accent, 0.35)};
                color: {text_color};
            }}
            QToolButton#desktopShortcut[selected="true"] {{
                border: 1.5px solid {accent};
                background-color: {accent_trans};
                color: {text_color};
            }}
            QToolButton#desktopShortcut[selected="true"]:hover {{
                background-color: {self.theme.translucent(accent, 0.35)};
                color: {text_color};
            }}
            QToolButton#desktopShortcut[drag_over="true"] {{
                border: 1.5px dashed {accent};
                background-color: {self.theme.translucent(accent, 0.35)};
                color: {text_color};
            }}
            QLineEdit#desktopShortcutEdit {{
                background: rgba(15, 23, 42, 0.95);
                border: 1.5px solid #38bdf8;
                border-radius: 4px;
                color: #ffffff;
                font-size: 11px;
                font-weight: 600;
                padding: 1px 2px;
            }}
        """)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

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
                        if hasattr(self.bridge, "show_notification"):
                            self.bridge.show_notification({
                                "app_name": "Artan Linux",
                                "summary": _("Files Moved to Trash"),
                                "body": _("{count} öğe çöp kutusuna taşındı").format(count=len(sources)),
                                "timeout_ms": 2500,
                            })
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
                    if self.bridge and hasattr(self.bridge, "show_notification"):
                        self.bridge.show_notification({
                            "app_name": "Artan Linux",
                            "summary": _("Files Moved"),
                            "body": _("Moved to {folder}").format(folder=self.file_path.name),
                            "timeout_ms": 2500,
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
            dlg = AdminAuthDialog(theme=self.theme, parent=self.window() or self, action_text=action_text or _("Yönetici olarak çalıştırmak için şifrenizi girin"))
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
        self.name_edit.setGeometry(2, max(0, self.height() - 26), max(10, self.width() - 4), 24)
        self.name_edit.setText(curr_name)
        self.name_edit.show()
        self.name_edit.raise_()
        self.name_edit.setFocus()
        if is_dir or "." not in curr_name:
            self.name_edit.selectAll()
        else:
            self.name_edit.setSelection(0, len(stem))

    def _commit_rename(self):
        if not self._is_renaming:
            return
        self._is_renaming = False
        new_name = self.name_edit.text().strip()
        self.name_edit.hide()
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
                if hasattr(self.bridge, "show_notification"):
                    self.bridge.show_notification({
                        "app_name": "Artan Linux",
                        "summary": _("Trash Emptied"),
                        "body": _("Çöp kutusu boşaltıldı") if cleared > 0 else _("Trash is empty"),
                        "timeout_ms": 2500,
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
                menu.add_action(_("Yönetici olarak aç"), self._launch_item_as_admin, icon_name="shield")
            menu.addSeparator()
            if self.file_path and self.file_path.is_dir():
                menu.add_action(_("Yönetici olarak aç"), self._launch_item_as_admin, icon_name="shield")
                menu.addSeparator()
            menu.add_action(_("Rename"), self._rename_item, icon_name="file_plus")
            menu.add_action(_("Remove"), lambda: self.layer.remove_shortcut(self), icon_name="trash")

        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        menu.exec(gpos)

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

    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)
        self.buttons: List[DesktopShortcutItem] = []
        self._initial_placed = False

        self.desktop_dir = (Path.home() / "Desktop").resolve()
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

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Delete, Qt.Key_Back):
            # Don't interfere with inline rename
            if any(getattr(b, "_is_renaming", False) for b in self.buttons):
                super().keyPressEvent(event)
                return
            sel = self.selected_buttons()
            if sel:
                self._handle_delete_key()
                event.accept()
                return
        super().keyPressEvent(event)

    def _on_desktop_dir_changed(self, path_str: str):
        self.load_desktop_items()

    def ensure_default_shortcuts(self):
        """Ensures essential system .desktop entries exist in ~/Desktop if empty."""
        try:
            entries = [e for e in self.desktop_dir.iterdir() if not e.name.startswith(".")]
            if not entries:
                defaults = [
                    ("vitre-store.desktop", _("Vitre Store"), "store", "vitre-store"),
                    ("vitre-files.desktop", _("Files"), "folder", "vitre-files"),
                    ("vitre-terminal.desktop", _("Terminal"), "terminal", "vitre-terminal"),
                    ("vitre-settings.desktop", _("Settings"), "settings", "vitre-settings"),
                ]
                for filename, name, icon, exec_cmd in defaults:
                    fpath = self.desktop_dir / filename
                    content = (
                        "[Desktop Entry]\n"
                        "Type=Application\n"
                        f"Name={name}\n"
                        f"Exec={exec_cmd}\n"
                        f"Icon={icon}\n"
                        "Terminal=false\n"
                    )
                    fpath.write_text(content, encoding="utf-8")
        except Exception:
            pass

    def _parse_desktop_file(self, path: Path) -> Tuple[str, str, str]:
        from src.vitre_shell.qvitre.svgicons import get_icon_for_file
        name = path.stem
        icon = get_icon_for_file(path)
        exec_cmd = path.stem
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            for line in content.splitlines():
                line = line.strip()
                if line.startswith("Name=") and not line.startswith("Name["):
                    name = line.split("=", 1)[1].strip()
                elif line.startswith("Icon="):
                    icon = line.split("=", 1)[1].strip()
                elif line.startswith("Exec="):
                    exec_cmd = line.split("=", 1)[1].strip()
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
        elif new_buttons:
            self.snap_buttons_to_grid(new_buttons)

        self.update()

    def arrange_default_grid(self):
        cw = self.cell_width
        ch = self.cell_height
        max_h = max(200, self.height() - 80)
        max_rows = max(1, (max_h - self.GRID_START_Y) // ch)

        cur_col = 0
        cur_row = 0

        for btn in self.buttons:
            if cur_row >= max_rows and cur_row > 0:
                cur_row = 0
                cur_col += 1
            target_x = self.GRID_START_X + cur_col * cw
            target_y = self.GRID_START_Y + cur_row * ch
            btn.move(target_x, target_y)
            cur_row += 1
        self._initial_placed = True

    def snap_buttons_to_grid(self, moved_buttons=None):
        if not moved_buttons:
            moved_buttons = self.buttons

        cw = self.cell_width
        ch = self.cell_height
        btn_w = 76 if self.current_icon_size <= 36 else (104 if self.current_icon_size >= 56 else 88)
        btn_h = 72 if self.current_icon_size <= 36 else (96 if self.current_icon_size >= 56 else 82)

        max_w = max(100, self.width())
        max_h = max(100, self.height())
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._initial_placed and self.width() > 100 and self.height() > 100:
            self.arrange_default_grid()
        elif self.width() > 100 and self.height() > 100:
            self.snap_buttons_to_grid(self.buttons)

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
            if btn.property("selected"):
                btn.setProperty("selected", False)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
                btn.update()

    def select_button(self, btn):
        if not btn.property("selected"):
            btn.setProperty("selected", True)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()

    def deselect_button(self, btn):
        if btn.property("selected"):
            btn.setProperty("selected", False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()

    def toggle_button(self, btn):
        if btn.property("selected"):
            self.deselect_button(btn)
        else:
            self.select_button(btn)

    def is_button_selected(self, btn):
        return btn.property("selected") is True

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-linos-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat("application/x-linos-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        mime = event.mimeData()
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        if mime.hasFormat("application/x-linos-shortcut"):
            raw = mime.data("application/x-linos-shortcut").data().decode("utf-8")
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

        if self.bridge and hasattr(self.bridge, "show_notification"):
            self.bridge.show_notification({
                "app_name": "Artan Linux",
                "summary": _("Shortcut Created"),
                "body": base_name,
                "timeout_ms": 2500,
            })

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key.Key_Delete, Qt.Key_Back):
            selected = self.selected_buttons()
            if selected:
                self.remove_shortcut(selected[0])
                event.accept()
                return
        super().keyPressEvent(event)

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
                from src.vitre_files.dialogs import DeleteConfirmDialog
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

        # Connect to event bus for real-time format and config updates
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("clock_format_changed", self._on_format_changed)
            bus.subscribe("config_changed", self._on_config_changed)
            bus.subscribe("theme_changed", self._on_theme_changed)
        except Exception:
            pass

        self._tick()

    def _on_format_changed(self, *args):
        try:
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

            date_str = now.toString(date_fmt)
            time_str = now.toString(time_format)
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
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, self.theme.text, 14))
        self.bat_icon.setPixmap(SvgIconHelper.pixmap("battery", self.theme.text, 14))

    def update_state(self, state: dict):
        net = state.get("network", {})
        self._wifi_on = net.get("wifi_enabled", True)

        bt = state.get("bluetooth", {})
        self._bt_on = bt.get("enabled", False)

        aud = state.get("audio", {})
        self._muted = aud.get("muted", False)
        self._vol = aud.get("volume", 65)

        self._refresh_icons()

        bat = state.get("battery", {})
        self._bat_present = bat.get("present", True)
        if self._bat_present:
            self._bat_pct = bat.get("percentage", 88)
            self._bat_charging = bat.get("charging", False)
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

        if isinstance(anchor, QWidget):
            self._anchor_widget = anchor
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
        aid_clean = app_id.replace(".desktop", "").replace("linos-", "").replace("org.gnome.", "").lower()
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
                mime.setData("application/x-linos-shortcut", data.encode("utf-8"))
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

    def contextMenuEvent(self, event):
        from PySide6.QtWidgets import QMenu
        from src.vitre_shell.core.i18n import _
        menu = QMenu(self)
        menu.setObjectName("dockContextMenu")

        exec_name = self.app.get("exec", "")
        app_id = self.app.get("id", "")
        desktop = self.window()

        act_new = menu.addAction(f"➕  {_('New Window')}")
        act_new.triggered.connect(lambda: desktop.open_embedded_app(exec_name) if hasattr(desktop, "open_embedded_app") else desktop.bridge.launch_app(exec_name))

        if self.instance_count > 0:
            act_close = menu.addAction(f"✕  {_('Close All') if self.instance_count > 1 else _('Close Window')}")
            act_close.triggered.connect(lambda: desktop.window_manager.close_app(
                app_id,
                workspace=getattr(desktop.window_manager, "active_workspace", None)
            ) if hasattr(desktop, "window_manager") else None)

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
        if event.mimeData().hasFormat("application/x-linos-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-linos-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-linos-shortcut").data().decode("utf-8")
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
        if event.mimeData().hasFormat("application/x-linos-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-linos-shortcut").data().decode("utf-8")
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
                app_id = w.app.get("id", "")
                if app_id:
                    new_pinned.append(app_id)
        if hasattr(self.theme, "config"):
            self.theme.config.set("dock.pinnedApps", new_pinned)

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
            cleaned = pid.replace(".desktop", "").replace("linos-", "").replace("org.gnome.", "").lower()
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
                        (cleaned == "systemmonitor" and "sysmon" in aid) or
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
            cleaned = pid.replace(".desktop", "").replace("linos-", "").replace("org.gnome.", "").lower()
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
                        (cleaned == "systemmonitor" and "sysmon" in aid) or
                        (cleaned == "firefox" and "browser" in aid)):
                        if a not in matched_apps:
                            matched_apps.append(a)
                            break

        if not matched_apps:
            matched_apps = apps_manager.apps

        self.app_buttons = {}
        dock_icon_h = self.theme.dock_height - 6
        for app in matched_apps:
            btn = DockAppButton(app, self.theme, self)
            btn.setFixedSize(dock_icon_h, dock_icon_h)
            btn.clicked.connect(lambda _=False, e=app.get("exec", ""): self.bridge.launch_app(e))
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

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
        lbl_title = QLabel(_("System Tray"))
        lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.text};")
        root.addWidget(lbl_title)

        lbl_sub = QLabel(_("Running in background"))
        lbl_sub.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        root.addWidget(lbl_sub)

        # Divider line
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {theme.border}; margin-top: 4px; margin-bottom: 4px;")
        root.addWidget(div)

        # Empty state message
        self.empty_lbl = QLabel(_("No running applications"), alignment=Qt.AlignCenter)
        self.empty_lbl.setStyleSheet(f"color: {theme.text_muted}; font-size: 12.5px; padding: 16px;")
        root.addWidget(self.empty_lbl, 1)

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
    def __init__(self, icon_name: str, title: str, subtitle: str, active: bool, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.icon_name = icon_name
        self.title = title
        self.active = active
        self.setFixedSize(148, 50)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._apply_style()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(20, 20)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._refresh_icon()
        layout.addWidget(self.icon_lbl)

        txt_box = QVBoxLayout()
        txt_box.setSpacing(1)
        txt_box.setAlignment(Qt.AlignVCenter)

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("tileTitle")
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; background: transparent;")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        txt_box.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setObjectName("tileSub")
        self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent;")
        self.sub_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        txt_box.addWidget(self.sub_lbl)

        layout.addLayout(txt_box)

    def _refresh_icon(self):
        icon_color = "#ffffff" if self.active else self.theme.text
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.icon_name, icon_color, 18))

    def set_active(self, active: bool, subtitle: str = None):
        self.active = active
        if subtitle is not None:
            self.sub_lbl.setText(subtitle)
        self._refresh_icon()
        self._apply_style()

    def update_theme(self):
        self._refresh_icon()
        self._apply_style()

    def _apply_style(self):
        self.setObjectName("quickTileActive" if self.active else "quickTile")
        # Repolish tile and its labels so descendant QSS (QFrame#quickTile QLabel) güncellenir
        for w in (self, getattr(self, "title_lbl", None), getattr(self, "sub_lbl", None), getattr(self, "icon_lbl", None)):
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
        self.setFixedSize(380, 460)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # 2-column Grid of 10 Tiles (matching screenshot 3)
        grid = QGridLayout()
        grid.setSpacing(8)
        root.addLayout(grid)

        self.tile_wifi = QuickTile("wifi", _("Wi-Fi"), "Artan Linux-Secure-5G", True, theme, self)
        self.tile_wifi.clicked.connect(self._toggle_wifi)
        grid.addWidget(self.tile_wifi, 0, 0)

        self.tile_bt = QuickTile("bluetooth", _("Bluetooth"), _("On (2 Devices)"), True, theme, self)
        self.tile_bt.clicked.connect(self._toggle_bt)
        grid.addWidget(self.tile_bt, 0, 1)

        self.tile_airplane = QuickTile("airplane", _("Airplane Mode"), _("Off"), False, theme, self)
        self.tile_airplane.clicked.connect(self._toggle_airplane)
        grid.addWidget(self.tile_airplane, 1, 0)

        self.tile_night = QuickTile("moon", _("Night Light"), _("Off"), False, theme, self)
        self.tile_night.clicked.connect(self._toggle_night)
        grid.addWidget(self.tile_night, 1, 1)

        self.tile_power = QuickTile("leaf", _("Power Saver"), _("Off"), False, theme, self)
        self.tile_power.clicked.connect(self._toggle_power_saver)
        grid.addWidget(self.tile_power, 2, 0)

        self.tile_dark = QuickTile("dark_mode", _("Dark Mode"), _("Dark") if theme.mode == "dark" else _("Light"), theme.mode == "dark", theme, self)
        self.tile_dark.clicked.connect(self._toggle_dark_mode)
        grid.addWidget(self.tile_dark, 2, 1)

        self.tile_hotspot = QuickTile("hotspot", _("Hotspot"), _("Off"), False, theme, self)
        self.tile_hotspot.clicked.connect(self._toggle_hotspot)
        grid.addWidget(self.tile_hotspot, 3, 0)

        self.tile_mirror = QuickTile("screen_mirror", _("Screen Mirroring"), _("Off"), False, theme, self)
        self.tile_mirror.clicked.connect(self._toggle_mirror)
        grid.addWidget(self.tile_mirror, 3, 1)

        self.tile_rec = QuickTile("record", _("Screen Recording"), _("Off"), False, theme, self)
        self.tile_rec.clicked.connect(self._toggle_rec)
        grid.addWidget(self.tile_rec, 4, 0)

        self.tile_shot = QuickTile("screenshot", _("Screenshot"), _("Capture"), False, theme, self)
        self.tile_shot.clicked.connect(self._take_screenshot)
        grid.addWidget(self.tile_shot, 4, 1)

        # Volume & Brightness — aralarındaki boşluk azaltıldı (2px)
        sliders_wrap = QVBoxLayout()
        sliders_wrap.setSpacing(2)
        sliders_wrap.setContentsMargins(0, 4, 0, 0)

        vol_box = QHBoxLayout()
        vol_box.setSpacing(1)
        self.vol_icon = QLabel()
        self.vol_icon.setFixedSize(18, 18)
        self.vol_icon.setPixmap(SvgIconHelper.pixmap("volume_high", theme.text, 16))
        self.vol_slider = QVitreSlider(Qt.Horizontal, theme=theme)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(65)
        self.vol_label = QLabel("%65")
        self.vol_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.vol_slider.valueChanged.connect(self._on_vol_changed)
        vol_box.addWidget(self.vol_icon)
        vol_box.addWidget(self.vol_slider)
        vol_box.addWidget(self.vol_label)
        sliders_wrap.addLayout(vol_box)

        bright_box = QHBoxLayout()
        bright_box.setSpacing(1)
        self.bright_icon = QLabel()
        self.bright_icon.setFixedSize(18, 18)
        self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", theme.text, 16))
        self.bright_slider = QVitreSlider(Qt.Horizontal, theme=theme)
        self.bright_slider.setRange(10, 100)
        self.bright_slider.setValue(80)
        self.bright_label = QLabel("%80")
        self.bright_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.bright_slider.valueChanged.connect(self._on_bright_changed)
        bright_box.addWidget(self.bright_icon)
        bright_box.addWidget(self.bright_slider)
        bright_box.addWidget(self.bright_label)
        sliders_wrap.addLayout(bright_box)

        root.addLayout(sliders_wrap)

    def update_theme(self):
        for tile in (self.tile_wifi, self.tile_bt, self.tile_airplane, self.tile_night,
                     self.tile_power, self.tile_dark, self.tile_hotspot, self.tile_mirror,
                     self.tile_rec, self.tile_shot):
            tile.update_theme()
        self.tile_dark.set_active(self.theme.mode == "dark", _("Dark") if self.theme.mode == "dark" else _("Light"))
        self.vol_icon.setPixmap(SvgIconHelper.pixmap("volume_high", self.theme.text, 16))
        self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", self.theme.text, 16))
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
        QTimer.singleShot(200, lambda: self.bridge.launch_app("linos-screenshot"))

    def _on_vol_changed(self, val):
        self.vol_label.setText(f"%{val}")
        self.bridge.set_volume(val)

    def _on_bright_changed(self, val):
        self.bright_label.setText(f"%{val}")
        self.bridge.set_brightness(val)

    def update_state(self, state: dict):
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)
        ssid = net.get("ssid", "Artan Linux-Secure-5G")
        self.tile_wifi.set_active(wifi_on, ssid if wifi_on else _("Off"))

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)
        self.tile_bt.set_active(bt_on, _("On (2 Devices)") if bt_on else _("Off"))

        aud = state.get("audio", {})
        vol = aud.get("volume", 65)
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(vol)
        self.vol_label.setText(f"%{vol}")
        self.vol_slider.blockSignals(False)

        bright = state.get("brightness", {}).get("value", 80)
        self.bright_slider.blockSignals(True)
        self.bright_slider.setValue(bright)
        self.bright_label.setText(f"%{bright}")
        self.bright_slider.blockSignals(False)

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
# Calendar Flyout (#calendar-panel)
# --------------------------------------------------------------------------- #
class CalendarFlyout(QFrame):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("calendarPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(320, 340)
        self.animator = WidgetAnimator(self)
        self.hide()

        self.current_date = QDate.currentDate()
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # Month / Year header row
        hdr = QHBoxLayout()
        self.btn_prev = QPushButton("‹")
        self.btn_prev.setObjectName("calNavBtn")
        self.btn_prev.setFixedSize(28, 28)
        self.btn_prev.clicked.connect(self._prev_month)
        hdr.addWidget(self.btn_prev)

        self.lbl_month_year = QLabel("", alignment=Qt.AlignCenter)
        self.lbl_month_year.setStyleSheet("font-weight: 700; font-size: 13px;")
        hdr.addWidget(self.lbl_month_year, 1)

        self.btn_next = QPushButton("›")
        self.btn_next.setObjectName("calNavBtn")
        self.btn_next.setFixedSize(28, 28)
        self.btn_next.clicked.connect(self._next_month)
        hdr.addWidget(self.btn_next)
        root.addLayout(hdr)

        # Weekdays row
        weekdays = [_("Mo"), _("Tu"), _("We"), _("Th"), _("Fr"), _("Sa"), _("Su")]
        wd_row = QHBoxLayout()
        for w in weekdays:
            lbl = QLabel(w, alignment=Qt.AlignCenter)
            lbl.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px; font-weight: 600;")
            wd_row.addWidget(lbl)
        root.addLayout(wd_row)

        # 7x6 Day Grid
        self.grid = QGridLayout()
        self.grid.setSpacing(2)
        root.addLayout(self.grid)

        # Footer row with "Bugün" (Today) button
        ftr = QHBoxLayout()
        self.lbl_today = QLabel(self.current_date.toString("d MMMM yyyy"))
        self.lbl_today.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px;")
        ftr.addWidget(self.lbl_today)
        ftr.addStretch(1)

        self.btn_today = QPushButton(_("Today"))
        self.btn_today.setObjectName("calNavBtn")
        self.btn_today.clicked.connect(self._go_today)
        ftr.addWidget(self.btn_today)
        root.addLayout(ftr)

        self._render_grid()

    def _prev_month(self):
        self.view_date = self.view_date.addMonths(-1)
        self._render_grid()

    def _next_month(self):
        self.view_date = self.view_date.addMonths(1)
        self._render_grid()

    def _go_today(self):
        self.current_date = QDate.currentDate()
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)
        self._render_grid()

    def _render_grid(self):
        self.lbl_month_year.setText(self.view_date.toString("MMMM yyyy"))
        while self.grid.count():
            item = self.grid.takeAt(0)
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
                btn.setFixedSize(36, 26)
                if row == 0 and col < first_day_col:
                    p_day = days_in_prev - (first_day_col - col - 1)
                    btn.setText(str(p_day))
                    btn.setObjectName("calDayOther")
                elif day_num <= days_in_month:
                    btn.setText(str(day_num))
                    if (self.view_date.year() == self.current_date.year() and
                        self.view_date.month() == self.current_date.month() and
                        day_num == self.current_date.day()):
                        btn.setObjectName("calDayActive")
                    else:
                        btn.setObjectName("calDay")
                    day_num += 1
                else:
                    btn.setText(str(next_day))
                    btn.setObjectName("calDayOther")
                    next_day += 1
                self.grid.addWidget(btn, row, col)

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
            border-radius: 6px;
            font-size: 18px;
        """)
        icon_sym = "🚀" if "1.0" in notif.get("summary", "") or "Artan Linux" in notif.get("app_name", "") else "🛍️"
        icon_box.setText(icon_sym)
        layout.addWidget(icon_box)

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
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("notifCenterPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(380, 400)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # Header with Clear All button
        hdr = QHBoxLayout()
        lbl_title = QLabel(_("Notifications"))
        lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.text};")
        hdr.addWidget(lbl_title)
        hdr.addStretch(1)

        self.btn_clear = QPushButton(_("Clear All"))
        self.btn_clear.setStyleSheet(f"background: transparent; border: none; color: {theme.accent}; font-weight: 600; font-size: 12px;")
        self.btn_clear.setCursor(QCursor(Qt.PointingHandCursor))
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
        self._empty_label.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12px; padding: 32px 16px;")
        from PySide6.QtWidgets import QSizePolicy
        self._empty_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        root.addWidget(self._empty_label, 0, Qt.AlignCenter)
        root.addWidget(self.scroll, 1)
        # Başlangıçta boş — scroll gizli, etiket ortada (seed sonrası tersine dönecek)
        self._empty_label.show()
        self.scroll.hide()
        enable_drag_scroll(self.scroll)

        # Populate default welcome notifications matching Screenshot 4
        self._seed_default_notifications()

    def _seed_default_notifications(self):
        defaults = [
            {
                "app_name": "Artan Linux",
                "summary": "Artan Linux 1.0 Başlatıldı",
                "body": "Debian tabanlı Vitre Masaüstü Ortamı hazır.",
                "time_str": _("Just now"),
            },
            {
                "app_name": "Store",
                "summary": "Vitre Mağaza Hazır",
                "body": "Yeni yazılımları keşfedin veya güncellemeleri kontrol edin.",
                "time_str": _("Just now"),
            }
        ]
        for notif in reversed(defaults):
            self.add_notification(notif)

    def _clear_all(self):
        self.bridge.clear_notifications()
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._empty_label.show()
        self.scroll.hide()

    def add_notification(self, notif: dict):
        self._empty_label.hide()
        self.scroll.show()
        card = NotifCardItem(notif, self.theme, self)
        card.dismissed.connect(lambda: self._remove_card(card))
        self.list_layout.insertWidget(0, card)
        try:
            enable_drag_scroll(self.scroll)
        except Exception:
            pass

    def _remove_card(self, card):
        card.deleteLater()
        QTimer.singleShot(100, self._check_empty)

    def _check_empty(self):
        if self.list_layout.count() <= 1:
            self._empty_label.show()
            self.scroll.hide()
        else:
            self._empty_label.hide()
            self.scroll.show()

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
                mime.setData("application/x-linos-shortcut", data.encode("utf-8"))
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
                mime.setData("application/x-linos-shortcut", data.encode("utf-8"))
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
                    scaled = blurred.scaled(self.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                    p.drawPixmap(0, 0, scaled)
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
    SIZE_LABEL_TR = {"small": "Küçük", "medium": "Orta", "large": "Büyük"}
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
        self.search.setPlaceholderText("Uygulama, ayar veya komut ara...")
        self.search.textChanged.connect(self._on_search)
        self.search.returnPressed.connect(self._on_search_return)
        self.search.setMinimumHeight(40)
        self.search.setClearButtonEnabled(True)
        # Leading magnifier icon (matches screenshot 🔍)
        try:
            act = self.search.addAction(QIcon.fromTheme("system-search"), QLineEdit.LeadingPosition)
            if act.icon().isNull():
                # fallback: use text emoji via placeholder styling is already padded
                pass
        except Exception:
            pass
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
        self.lbl_role = QLabel("Artan Linux Administrator")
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

        # Live updates when icon theme changes
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", lambda _: self._rebuild())
        except Exception:
            pass

    # -- helpers --
    def _icon_px(self) -> int:
        return self.SIZE_MAP[self._size_key][0]

    def _sync_controls(self):
        icon_color = "#94a3b8"
        # Fullscreen button
        if self._fullscreen:
            # In fullscreen, button shows "Panel Modu" to go back
            self.btn_fullscreen.setIcon(SvgIconHelper.icon("minimize_screen", icon_color, 14))
            self.btn_fullscreen.setText(" Panel Modu")
        else:
            self.btn_fullscreen.setIcon(SvgIconHelper.icon("fullscreen", icon_color, 14))
            self.btn_fullscreen.setText(" Tam Ekran")
        self.btn_fullscreen.setIconSize(QSize(14, 14))

        # Size button — cycles Küçük/Orta/Büyük
        label = self.SIZE_LABEL_TR.get(self._size_key, "Orta")
        self.btn_size.setIcon(SvgIconHelper.icon("icon_size", icon_color, 14))
        self.btn_size.setIconSize(QSize(14, 14))
        self.btn_size.setText(f" {label}")

        # View toggle button
        if self._view == "grid":
            self.btn_view.setIcon(SvgIconHelper.icon("grid", icon_color, 14))
            self.btn_view.setText(" Izgara")
        else:
            self.btn_view.setIcon(SvgIconHelper.icon("list", icon_color, 14))
            self.btn_view.setText(" Liste")
        self.btn_view.setIconSize(QSize(14, 14))

        # Sort button only visible in Liste mode
        if self._view == "list":
            self.btn_sort.show()
            if self._group == "alphabet":
                self.btn_sort.setIcon(SvgIconHelper.icon("sort_alpha", icon_color, 14))
                self.btn_sort.setText(" A-Z Harfleri")
            else:
                self.btn_sort.setIcon(SvgIconHelper.icon("sort_flat", icon_color, 14))
                self.btn_sort.setText(" Düz Sıralı")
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
            empty = QLabel("Sonuç bulunamadı", alignment=Qt.AlignCenter)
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
            empty = QLabel("Sonuç bulunamadı", alignment=Qt.AlignCenter)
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
            empty = QLabel("Sonuç bulunamadı", alignment=Qt.AlignCenter)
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
        from PySide6.QtWidgets import QMenu
        from src.vitre_shell.services.session import session_service
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #0f172a;
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 10px;
                padding: 6px;
                color: #ffffff;
                font-size: 13px;
            }
            QMenu::item {
                padding: 8px 20px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background: #2563eb;
            }
        """)
        a_lock = menu.addAction(SvgIconHelper.icon("lock", "#ffffff", 16), "Ekranı Kilitle (Super+L)")
        a_switch = menu.addAction(SvgIconHelper.icon("user", "#ffffff", 16), "Kullanıcı Değiştir")
        a_logout = menu.addAction(SvgIconHelper.icon("log_out", "#ffffff", 16), "Oturumu Kapat")
        menu.addSeparator()
        a_suspend = menu.addAction(SvgIconHelper.icon("moon", "#ffffff", 16), "Uyku Modu (Suspend)")
        a_reboot = menu.addAction(SvgIconHelper.icon("refresh", "#ffffff", 16), "Yeniden Başlat")
        a_power = menu.addAction(SvgIconHelper.icon("power", "#f87171", 16), "Bilgisayarı Kapat")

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
                scaled = blurred.scaled(self.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                p.drawPixmap(0, 0, scaled)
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

    def __init__(self, notif, theme, parent=None):
        super().__init__(parent)
        self.notif = notif
        self.theme = theme
        self.setObjectName("notifCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)
        title = QLabel(f"<b>{notif.get('app_name','')}</b>  ·  {notif.get('time_str','')}")
        title.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px;")
        body = QLabel(f"<b>{notif.get('summary','')}</b><br>{notif.get('body','')}")
        body.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(body)

        timeout = notif.get("timeout_ms", 5000)
        if timeout and notif.get("urgency", 1) < 2:
            QTimer.singleShot(timeout, lambda: self.dismissed.emit(notif.get("id", -1)))

    def mousePressEvent(self, event):
        self.dismissed.emit(self.notif.get("id", -1))


class NotificationStack(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setWindowFlags(Qt.FramelessWindowHint)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addStretch(1)
        self.cards = {}

    def add(self, notif):
        card = NotificationCard(notif, self.theme, self)
        card.dismissed.connect(self.remove)
        self.layout().insertWidget(0, card)
        self.cards[notif.get("id")] = card

    def remove(self, nid):
        card = self.cards.pop(nid, None)
        if card:
            card.setParent(None)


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
