# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Settings Dialog (dialogs/settings_dialog.py)
Centered acrylic settings window for capture countdown delay, audio recording,
cursor capture, and quick output folder access.
"""

from __future__ import annotations

import os
import subprocess
from typing import Optional

from PySide6.QtCore import Qt, QPoint, QTimer, Signal
from PySide6.QtGui import QCursor, QColor, QPainter
from PySide6.QtWidgets import QApplication

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreButton,
    VitreColumn,
    VitreRow,
    VitreSpacer,
    VitreSurface,
    VitreSwitch,
    VitreText,
    VitreTheme,
)
from src.vitre_screcorder.core.constants import (
    APP_TITLE,
    get_screenshot_dir,
    get_video_records_dir,
)


class VitreRecorderSettingsDialog(VitreSurface):
    """
    Centered acrylic settings dialog for the Screen Recorder.
    """

    settings_changed = Signal()

    def __init__(self, parent_bar):
        super().__init__(radius=16, parent=None, id="screc_settings_dialog")
        self.bar = parent_bar
        self._backdrop_origin: Optional[QPoint] = None
        self._arvit_token: Optional[str] = None

        # Use [Vitre System Dialog] without 'screcorder-hud' so Arvit keeps it centered
        # in layer_top rather than snapping it to the top HUD bar's y=60 offset.
        self.setWindowTitle(f"[Vitre System Dialog] {APP_TITLE} Settings")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(480, 410)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = VitreColumn(self, spacing=14, margins=(22, 16, 22, 18), id="screc_settings_root")

        # 1. Header Bar
        header = VitreRow(spacing=10)
        lbl_hdr = VitreText(
            _("Screen Recorder Settings"),
            parent=self,
            size="subtitle",
            weight="bold",
            id="screc_settings_title",
        )
        header.add_widget(lbl_hdr)
        header.add_spacer(stretch=1)

        self.btn_close = VitreButton(
            icon="close",
            variant="ghost",
            size="icon",
            parent=self,
            id="screc_settings_close",
        )
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.clicked.connect(self.hide)
        header.add_widget(self.btn_close)
        layout.add_layout(header)

        layout.add_widget(VitreSpacer(height=1, line=True, parent=self))

        # 2. Countdown Delay Section
        sec_delay = VitreColumn(spacing=8)
        sec_delay.add_widget(
            VitreText(
                _("CAPTURE COUNTDOWN DELAY"),
                parent=self,
                variant="muted",
                size="small",
                weight="bold",
            )
        )

        delay_row = VitreRow(spacing=10)
        self.btn_delay_0 = VitreButton(
            _("None (0s)"),
            variant="primary" if self.bar.delay_seconds == 0 else "secondary",
            size="sm",
            parent=self,
            id="screc_delay_0",
        )
        self.btn_delay_0.setFixedHeight(34)
        self.btn_delay_0.clicked.connect(lambda: self._set_delay(0))
        delay_row.add_widget(self.btn_delay_0)

        self.btn_delay_3 = VitreButton(
            _("3 Seconds"),
            variant="primary" if self.bar.delay_seconds == 3 else "secondary",
            size="sm",
            parent=self,
            id="screc_delay_3",
        )
        self.btn_delay_3.setFixedHeight(34)
        self.btn_delay_3.clicked.connect(lambda: self._set_delay(3))
        delay_row.add_widget(self.btn_delay_3)

        self.btn_delay_5 = VitreButton(
            _("5 Seconds"),
            variant="primary" if self.bar.delay_seconds == 5 else "secondary",
            size="sm",
            parent=self,
            id="screc_delay_5",
        )
        self.btn_delay_5.setFixedHeight(34)
        self.btn_delay_5.clicked.connect(lambda: self._set_delay(5))
        delay_row.add_widget(self.btn_delay_5)

        sec_delay.add_layout(delay_row)
        layout.add_layout(sec_delay)

        layout.add_widget(VitreSpacer(height=1, line=True, parent=self))

        # 3. Audio & Cursor Toggles Section
        sec_toggles = VitreColumn(spacing=10)
        sec_toggles.add_widget(
            VitreText(
                _("RECORDING OPTIONS"),
                parent=self,
                variant="muted",
                size="small",
                weight="bold",
            )
        )

        audio_row = VitreRow(spacing=10)
        audio_row.add_widget(
            VitreText(
                _("Record Audio (Microphone & System)"),
                parent=self,
                size="body",
                weight="medium",
            )
        )
        audio_row.add_spacer(stretch=1)
        self.switch_audio = VitreSwitch(parent=self, id="screc_switch_audio")
        self.switch_audio.setChecked(self.bar.include_audio)
        self.switch_audio.toggled.connect(self._on_audio_toggled)
        audio_row.add_widget(self.switch_audio)
        sec_toggles.add_layout(audio_row)

        cursor_row = VitreRow(spacing=10)
        cursor_row.add_widget(
            VitreText(
                _("Capture Mouse Cursor in Recording"),
                parent=self,
                size="body",
                weight="medium",
            )
        )
        cursor_row.add_spacer(stretch=1)
        self.switch_cursor = VitreSwitch(parent=self, id="screc_switch_cursor")
        self.switch_cursor.setChecked(self.bar.include_cursor)
        self.switch_cursor.toggled.connect(self._on_cursor_toggled)
        cursor_row.add_widget(self.switch_cursor)
        sec_toggles.add_layout(cursor_row)
        layout.add_layout(sec_toggles)

        layout.add_widget(VitreSpacer(height=1, line=True, parent=self))

        # 4. Storage Folders Section
        sec_folders = VitreColumn(spacing=8)
        sec_folders.add_widget(
            VitreText(
                _("STORAGE LOCATIONS"),
                parent=self,
                variant="muted",
                size="small",
                weight="bold",
            )
        )

        folder_row = VitreRow(spacing=10)
        btn_open_shots = VitreButton(
            _("Screenshots Folder"),
            icon="camera",
            variant="secondary",
            size="sm",
            parent=self,
            id="screc_btn_open_shots",
        )
        btn_open_shots.setFixedHeight(34)
        btn_open_shots.clicked.connect(self._open_screenshots_dir)
        folder_row.add_widget(btn_open_shots)

        btn_open_records = VitreButton(
            _("Recordings Folder"),
            icon="video",
            variant="secondary",
            size="sm",
            parent=self,
            id="screc_btn_open_records",
        )
        btn_open_records.setFixedHeight(34)
        btn_open_records.clicked.connect(self._open_records_dir)
        folder_row.add_widget(btn_open_records)
        sec_folders.add_layout(folder_row)
        layout.add_layout(sec_folders)

        layout.add_spacer(stretch=1)

    def show_centered(self) -> None:
        """Positions dialog centered on active screen and displays it above everything."""
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen is None:
            screens = QApplication.screens()
            screen = screens[0] if screens else None

        geo_x = 0
        geo_y = 0
        geo_w = self.width()
        geo_h = self.height()
        if screen:
            geo = screen.geometry()
            geo_x = geo.x()
            geo_y = geo.y()
            geo_w = geo.width()
            geo_h = geo.height()

        cx = geo_x + (geo_w - self.width()) // 2
        cy = geo_y + (geo_h - self.height()) // 2
        cx = max(0, cx)
        cy = max(0, cy)

        self._backdrop_origin = QPoint(cx, cy)
        self.move(cx, cy)

        # Show first so the window is mapped and appears in the compositor's
        # window list; only then can BIND/SETPOS target this dialog instead of
        # falling back to the process-wide main-window token (which moved the HUD bar).
        self.show()
        self.raise_()
        self.activateWindow()

        self._position_on_compositor(cx, cy, attempt=0)

    def _position_on_compositor(self, cx: int, cy: int, attempt: int) -> None:
        """Binds and moves this dialog after it is mapped on the compositor."""
        if not hasattr(self.bar, "controller"):
            return
        tok = self.bar.controller.sync_compositor_window(
            self,
            cx,
            cy,
            token_attr="_arvit_token",
            match_hints=("settings",),
            use_process_token=False,
        )
        if tok is None and attempt < 8:
            QTimer.singleShot(
                60, lambda: self._position_on_compositor(cx, cy, attempt + 1)
            )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        try:
            from src.vitre_shell.core.blur import SharedBlurProvider
            from src.vitre_shell.core.config import config
            blur_on = bool(config.get("theme.blurEnabled", True))
        except Exception:
            SharedBlurProvider = None
            blur_on = True

        origin = getattr(self, "_backdrop_origin", None)
        if origin is None:
            try:
                origin = self.mapToGlobal(QPoint(0, 0))
            except Exception:
                origin = QPoint(0, 0)

        tint = QColor(15, 23, 42, 235)
        border = QColor(255, 255, 255, 45)
        try:
            if VitreTheme.is_light():
                tint = QColor(248, 250, 252, 240)
                border = QColor(0, 0, 0, 35)
        except Exception:
            pass

        if SharedBlurProvider:
            SharedBlurProvider.paint_frosted_glass(
                painter=painter,
                rect=self.rect(),
                global_pos=origin,
                tint_color=tint,
                border_color=border,
                corner_radius=16,
                blur_enabled=blur_on,
            )
        else:
            super().paintEvent(event)

    def _set_delay(self, seconds: int) -> None:
        self.bar.delay_seconds = seconds
        self.btn_delay_0.set_variant("primary" if seconds == 0 else "secondary")
        self.btn_delay_3.set_variant("primary" if seconds == 3 else "secondary")
        self.btn_delay_5.set_variant("primary" if seconds == 5 else "secondary")
        self.settings_changed.emit()

    def _on_audio_toggled(self, checked: bool) -> None:
        self.bar.include_audio = checked
        self.settings_changed.emit()

    def _on_cursor_toggled(self, checked: bool) -> None:
        self.bar.include_cursor = checked
        self.settings_changed.emit()

    def _open_screenshots_dir(self) -> None:
        d = get_screenshot_dir()
        try:
            if os.name == "nt":
                os.startfile(str(d))
            else:
                subprocess.Popen(["xdg-open", str(d)])
        except Exception:
            pass
        self.hide()

    def _open_records_dir(self) -> None:
        d = get_video_records_dir()
        try:
            if os.name == "nt":
                os.startfile(str(d))
            else:
                subprocess.Popen(["xdg-open", str(d)])
        except Exception:
            pass
        self.hide()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            event.accept()
        else:
            super().keyPressEvent(event)


__all__ = [
    "VitreRecorderSettingsDialog",
]
