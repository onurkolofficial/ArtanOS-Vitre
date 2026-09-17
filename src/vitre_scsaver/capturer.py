"""
Screenshot Capture Engine for Vitre Screen Recorder & Saver.
Captures full-screen or selected areas and saves them to ~/Pictures/Screenshots/Screen_{DATE}.png
"""

import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List

from PySide6.QtCore import QObject, Signal, QRect, QTimer
from PySide6.QtGui import QPixmap, QGuiApplication, QScreen
from PySide6.QtWidgets import QApplication


def get_screenshot_dir() -> Path:
    """Returns the screenshots directory (~/Pictures/Screenshots) ensuring it exists."""
    pictures_dir = Path.home() / "Pictures"
    screenshots_dir = pictures_dir / "Screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    return screenshots_dir


def generate_screenshot_path() -> Path:
    """Generates a timestamped screenshot filepath: Screen_YYYY-MM-DD_HH-mm-ss.png"""
    date_str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"Screen_{date_str}.png"
    return get_screenshot_dir() / filename


def list_recent_screenshots(limit: int = 12) -> List[Path]:
    """Returns recent screenshots sorted by modification time (newest first)."""
    s_dir = get_screenshot_dir()
    if not s_dir.exists():
        return []
    files = [f for f in s_dir.iterdir() if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg")]
    files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return files[:limit]


class ScreenshotEngine(QObject):
    """
    Handles screenshot capturing for full-screen and cropped areas.
    """
    screenshot_captured = Signal(str)  # Emits saved file path

    def __init__(self, parent=None):
        super().__init__(parent)

    def capture_full_screen(self, screen_index: int = 0) -> Optional[Path]:
        """Captures the entire primary or selected screen and saves it."""
        app = QApplication.instance() or QGuiApplication.instance()
        if not app:
            return None

        screens = QApplication.screens()
        screen = screens[screen_index] if 0 <= screen_index < len(screens) else QApplication.primaryScreen()
        if not screen:
            return None

        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            return None

        save_path = generate_screenshot_path()
        pixmap.save(str(save_path), "PNG")
        self.screenshot_captured.emit(str(save_path))
        return save_path

    def capture_area(self, rect: QRect, screen_index: int = 0) -> Optional[Path]:
        """Captures a specific rectangle from the screen and saves it."""
        app = QApplication.instance() or QGuiApplication.instance()
        if not app:
            return None

        screens = QApplication.screens()
        screen = screens[screen_index] if 0 <= screen_index < len(screens) else QApplication.primaryScreen()
        if not screen:
            return None

        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            return None

        # Ensure valid normalized rectangle
        norm_rect = rect.normalized()
        if norm_rect.width() <= 1 or norm_rect.height() <= 1:
            return None

        cropped = pixmap.copy(norm_rect)
        save_path = generate_screenshot_path()
        cropped.save(str(save_path), "PNG")
        self.screenshot_captured.emit(str(save_path))
        return save_path


screenshot_engine = ScreenshotEngine()
