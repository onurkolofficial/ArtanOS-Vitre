"""
Common utilities, helpers, and base dialogs for Vitre Desktop Environment widgets.
"""
import json
import sys
from pathlib import Path
from typing import Union, Optional, List, Dict, Any, Callable, Tuple

from PySide6.QtWidgets import (
    QWidget, QMenu, QToolButton, QScrollArea, QApplication,
    QGraphicsOpacityEffect, QToolTip, QStackedWidget, QSizePolicy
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

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui import VitreLabel
from src.vitre_ui.core.svgicons import SvgIconHelper, HAS_SVG, get_icon_for_file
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
            lines = [line.strip() for line in mime.text().splitlines() if line.strip()]
            paths = [Path(line) for line in lines]
    return [p for p in paths if p.exists()]


class ClickableIconLabel(VitreLabel):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__("", parent=parent)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)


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

    # 3. Resolve active design tokens from modern Vitre UI Theme Engine
    from src.vitre_ui import VitreTheme, VitrePalette
    raw_theme = getattr(widget, "theme", None)
    if isinstance(raw_theme, VitrePalette):
        pal = raw_theme
    elif raw_theme is not None and hasattr(raw_theme, "mode"):
        pal = VitreTheme.palette(mode=getattr(raw_theme, "mode"))
    else:
        pal = VitreTheme.current()

    # Surface tint: translucent acrylic glass when blur is on, opaque solid backdrop when blur is off
    surf_color = pal.bg_surface if blur_on else pal.bg_surface_solid
    border_color = pal.border
    painter.fillPath(path, QBrush(_rgba_to_qcolor(surf_color, "#121212")))

    # 4. Paint 1px highlight border
    painter.setClipping(False)
    painter.setPen(QPen(_rgba_to_qcolor(border_color, "#ffffff"), 1.0))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(0.5, 0.5, w_w - 1, w_h - 1), radius, radius)


def _get_icon_for_desktop_file(path: Path) -> str:
    from src.vitre_ui.core.svgicons import get_icon_for_file
    return get_icon_for_file(path)


def create_app_drag_pixmap(app: dict, theme) -> tuple[QPixmap, QPoint]:
    """Render a premium semi-transparent floating shortcut preview for dragging to desktop."""
    w, h = 88, 82
    pix = QPixmap(w, h)
    pix.fill(Qt.transparent)

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.setRenderHint(QPainter.TextAntialiasing)

    from src.vitre_ui.core.theme import VitreTheme, ThemeMode
    from src.vitre_ui.core.svgicons import SvgIconHelper

    pal = VitreTheme.current()
    is_light = (pal.mode == ThemeMode.LIGHT) if pal else (getattr(theme, "mode", "dark") == "light")

    # 1. Background card with rounded corners & accent border
    bg_rect = QRectF(2, 2, w - 4, h - 4)
    path = QPainterPath()
    path.addRoundedRect(bg_rect, 10, 10)

    # Fill & Border
    accent = pal.accent if pal else (getattr(theme, "accent", "#38bdf8") if theme else "#38bdf8")
    card_bg = QColor(255, 255, 255, 220) if is_light else QColor(18, 22, 30, 220)
    painter.fillPath(path, QBrush(card_bg))
    border_pen = QPen(QColor(accent), 1.5)
    painter.strokePath(path, border_pen)

    # 2. Draw Vector Icon via SvgIconHelper
    icon_src = app.get("icon", "") or app.get("exec", "") or "application-x-executable"
    icon_size = 40
    pm = SvgIconHelper.pixmap(icon_src, accent, icon_size)
    if pm and not pm.isNull():
        ix = (w - icon_size) // 2
        iy = 8
        painter.drawPixmap(ix, iy, pm)

    # 3. Draw App Name
    font = QFont("Inter", 9)
    font.setBold(True)
    painter.setFont(font)
    text_color = QColor(15, 23, 42, 240) if is_light else QColor(255, 255, 255, 240)
    painter.setPen(text_color)

    name = app.get("name", "App")
    fm = painter.fontMetrics()
    elided = fm.elidedText(name, Qt.ElideRight, w - 12)
    text_rect = QRect(6, 52, w - 12, 24)
    painter.drawText(text_rect, Qt.AlignHCenter | Qt.AlignTop, elided)

    painter.end()
    return pix, QPoint(w // 2, h // 2)


def _normalize_pin_id(pid: str) -> str:
    """Normalizes app ids for pinned/running comparisons (strips .desktop, case)."""
    return (pid or "").replace(".desktop", "").strip().lower()


def _show_app_launcher_menu(widget: QWidget, app: dict, theme, gpos: QPoint):
    from src.vitre_ui import VitreMenu
    from src.vitre_shell.services.apps_manager import apps_manager

    menu = VitreMenu(theme=theme, parent=widget)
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
        try:
            from src.vitre_shell.services.auth_service import is_running_as_admin
            if not is_running_as_admin():
                from src.vitre_ui import AdminAuthDialog
                from PySide6.QtWidgets import QDialog as _QDialog
                win = widget.window() or widget
                dlg = AdminAuthDialog(parent=win, action_text=_("Enter password to run as administrator"))
                if dlg.exec() != _QDialog.Accepted or not dlg.is_authenticated():
                    return
        except Exception:
            pass
        win = widget.window()
        bridge = getattr(win, "bridge", None)
        if bridge and hasattr(bridge, "launch_app"):
            bridge.launch_app(exec_cmd, as_admin=True)
        else:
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

                from src.vitre_ui.dialogs.dialog_auth import AppActionConfirmDialog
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
            # 4b. Uninstall application
            def _action_uninstall():
                is_system = app.get("is_system", False)
                if is_system:
                    from src.vitre_ui import VitreAlert
                    VitreAlert.warning(
                        parent=widget,
                        title=_("System Application"),
                        message=_("This application is a core component of Vitre Desktop Environment and cannot be uninstalled."),
                        theme=theme
                    )
                    return

                launcher = _get_launcher()
                if launcher and hasattr(launcher, "animate_close"):
                    launcher.animate_close()

                from src.vitre_ui.dialogs.dialog_auth import AppActionConfirmDialog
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

        # Close the launcher before Settings appears. An animated close can be
        # left running behind the new window, so use the immediate variant.
        closed = set()
        for cand in (launcher, getattr(desktop, "launcher", None)):
            if cand is None or id(cand) in closed:
                continue
            closed.add(id(cand))
            try:
                if hasattr(cand, "close_immediate"):
                    cand.close_immediate()
                elif hasattr(cand, "animate_close"):
                    cand.animate_close()
                else:
                    cand.hide()
            except Exception:
                pass

        from src.vitre_shell.core.event_bus import bus
        if desktop and hasattr(desktop, "open_settings_app_info"):
            desktop.open_settings_app_info(target_id)
        elif desktop and hasattr(desktop, "launch_app"):
            desktop.launch_app(f"vitre-settings -t apps --app {target_id}")
        else:
            bus.emit("open_settings_app", target_id)
            apps_manager.launch(f"vitre-settings -t apps --app {target_id}")

    menu.add_action(_("App Info"), _action_app_info, icon_name="info")

    menu.exec(gpos)

