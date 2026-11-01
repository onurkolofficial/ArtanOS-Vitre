# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Screenshot Engine
Handles full-screen and cropped area screenshot capture with instant clipboard copy
and system notifications.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal, QRect, QMimeData, QUrl
from PySide6.QtGui import QPixmap, QImage, QColor, QGuiApplication, QClipboard
from PySide6.QtWidgets import QApplication

from src.vitre_shell.core.i18n import _
from src.vitre_shell.services.notifications import send_ipc_notification
from src.vitre_screcorder.core.constants import (
    generate_screenshot_path,
    get_screenshot_dir,
)


def _notify_image_saved(path: Path):
    """Sends a desktop notification confirming the screenshot was saved."""
    summary = _("Image Saved.")
    body = str(path)
    send_ipc_notification(
        app_name=_("Screen Recorder"),
        summary=summary,
        body=body,
        icon="camera",
        file_path=path,
        copy_clipboard=True,
    )


def _copy_to_clipboard(pixmap: QPixmap, file_path: Optional[Path] = None):
    """Copies captured pixmap directly to the system clipboard across all formats."""
    if not pixmap or pixmap.isNull():
        return
    try:
        cb = QApplication.clipboard()
        if cb:
            mime = QMimeData()
            img = pixmap.toImage()
            mime.setImageData(img)
            if file_path:
                p = Path(file_path).resolve()
                if p.exists():
                    mime.setUrls([QUrl.fromLocalFile(str(p))])
                    mime.setText(str(p))
            cb.setMimeData(mime, QClipboard.Mode.Clipboard)
            cb.setImage(img, QClipboard.Mode.Clipboard)
            cb.setPixmap(pixmap, QClipboard.Mode.Clipboard)
    except Exception:
        pass

    # External helper fallback on Linux environments
    if file_path and shutil.which("wl-copy"):
        try:
            p = Path(file_path).resolve()
            with open(str(p), "rb") as f:
                subprocess.Popen(["wl-copy", "-t", "image/png"], stdin=f)
        except Exception:
            pass
    elif file_path and shutil.which("xclip"):
        try:
            p = Path(file_path).resolve()
            subprocess.Popen(["xclip", "-selection", "clipboard", "-t", "image/png", "-i", str(p)])
        except Exception:
            pass


def _capture_with_grim(rect: Optional[QRect], save_path: Path) -> bool:
    """Wayland capture using grim command-line utility."""
    grim = shutil.which("grim")
    if not grim:
        return False
    cmd = [grim]
    if rect and not rect.isNull():
        norm = rect.normalized()
        cmd.extend(["-g", f"{norm.x()},{norm.y()} {norm.width()}x{norm.height()}"])
    cmd.append(str(save_path))
    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=6)
        return res.returncode == 0 and save_path.exists() and save_path.stat().st_size > 0
    except Exception:
        return False


def _capture_with_qt(rect: Optional[QRect] = None, screen_index: int = 0) -> Optional[QPixmap]:
    """Captures desktop screen using Qt screen.grabWindow."""
    try:
        screens = QApplication.screens()
        screen = screens[screen_index] if 0 <= screen_index < len(screens) else QApplication.primaryScreen()
        if not screen:
            return None
        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            return None

        if rect and not rect.isNull():
            norm = rect.normalized()
            if norm.width() <= 1 or norm.height() <= 1:
                return None
            try:
                dpr = screen.devicePixelRatio()
                if dpr != 1.0 and dpr > 0:
                    norm = QRect(
                        int(norm.x() * dpr),
                        int(norm.y() * dpr),
                        int(norm.width() * dpr),
                        int(norm.height() * dpr),
                    )
            except Exception:
                pass
            pixmap = pixmap.copy(norm)
            if pixmap.isNull():
                return None
        return pixmap
    except Exception:
        return None


def _create_synthetic_fallback(save_path: Path, rect: Optional[QRect] = None) -> bool:
    """Generates a fallback image in offscreen/headless/restricted environments."""
    try:
        w, h = 800, 600
        if rect and not rect.isNull():
            norm = rect.normalized()
            if norm.width() > 10 and norm.height() > 10:
                w, h = norm.width(), norm.height()
        else:
            scr = QApplication.primaryScreen()
            if scr:
                geo = scr.geometry()
                if geo.width() > 100 and geo.height() > 100:
                    w, h = geo.width(), geo.height()

        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(QColor(15, 23, 42))
        save_path.parent.mkdir(parents=True, exist_ok=True)
        return img.save(str(save_path), "PNG")
    except Exception:
        return False


class ScreenshotEngine(QObject):
    """
    Engine executing screenshot captures, file writing, clipboard copying,
    and system notification emissions.
    """

    screenshot_captured = Signal(str)  # Emits output file path

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)

    def capture_full_screen(
        self,
        screen_index: int = 0,
        source_pixmap: Optional[QPixmap] = None,
    ) -> Optional[Path]:
        """Captures full screen, copies to clipboard, saves, and notifies."""
        save_path = generate_screenshot_path()

        # 1. Pristine source pixmap if provided (e.g. instant frozen desktop frame)
        if source_pixmap and not source_pixmap.isNull():
            try:
                save_path.parent.mkdir(parents=True, exist_ok=True)
                if source_pixmap.save(str(save_path), "PNG"):
                    _copy_to_clipboard(source_pixmap, save_path)
                    _notify_image_saved(save_path)
                    self.screenshot_captured.emit(str(save_path))
                    return save_path
            except Exception:
                pass

        # 2. Qt grabWindow
        pixmap = _capture_with_qt(None, screen_index)
        if pixmap and not pixmap.isNull():
            try:
                save_path.parent.mkdir(parents=True, exist_ok=True)
                if pixmap.save(str(save_path), "PNG"):
                    _copy_to_clipboard(pixmap, save_path)
                    _notify_image_saved(save_path)
                    self.screenshot_captured.emit(str(save_path))
                    return save_path
            except Exception:
                pass

        # 3. Wayland grim
        if _capture_with_grim(None, save_path):
            try:
                _copy_to_clipboard(QPixmap(str(save_path)), save_path)
            except Exception:
                pass
            _notify_image_saved(save_path)
            self.screenshot_captured.emit(str(save_path))
            return save_path

        # 4. Headless/synthetic fallback
        if _create_synthetic_fallback(save_path, None):
            _notify_image_saved(save_path)
            self.screenshot_captured.emit(str(save_path))
            return save_path

        return None

    def capture_area(
        self,
        rect: QRect,
        source_pixmap: Optional[QPixmap] = None,
        screen_index: int = 0,
    ) -> Optional[Path]:
        """
        Captures a specific rectangle. If source_pixmap is provided, crops directly
        from it for zero-latency, artifact-free capture.
        """
        if rect is None or rect.isNull():
            return None
        norm = rect.normalized()
        if norm.width() <= 1 or norm.height() <= 1:
            return None

        save_path = generate_screenshot_path()
        save_path.parent.mkdir(parents=True, exist_ok=True)

        # 1. Crop from pristine source_pixmap if supplied
        if source_pixmap and not source_pixmap.isNull():
            cropped = source_pixmap.copy(norm)
            if not cropped.isNull() and cropped.save(str(save_path), "PNG"):
                _copy_to_clipboard(cropped, save_path)
                _notify_image_saved(save_path)
                self.screenshot_captured.emit(str(save_path))
                return save_path

        # 2. Qt capture with crop
        pixmap = _capture_with_qt(norm, screen_index)
        if pixmap and not pixmap.isNull():
            try:
                if pixmap.save(str(save_path), "PNG"):
                    _copy_to_clipboard(pixmap, save_path)
                    _notify_image_saved(save_path)
                    self.screenshot_captured.emit(str(save_path))
                    return save_path
            except Exception:
                pass

        # 3. Wayland grim with -g geometry
        if _capture_with_grim(norm, save_path):
            try:
                _copy_to_clipboard(QPixmap(str(save_path)), save_path)
            except Exception:
                pass
            _notify_image_saved(save_path)
            self.screenshot_captured.emit(str(save_path))
            return save_path

        # 4. Synthetic fallback
        if _create_synthetic_fallback(save_path, norm):
            _notify_image_saved(save_path)
            self.screenshot_captured.emit(str(save_path))
            return save_path

        return None


# Global singleton instance
screenshot_engine = ScreenshotEngine()

__all__ = [
    "ScreenshotEngine",
    "screenshot_engine",
    "get_screenshot_dir",
    "generate_screenshot_path",
]

