# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Fixed Top-Center Floating Horizontal Panel (views/bar_view.py)
Native Vitre UI acrylic floating island providing quick access to full-screen and area
screenshot capture and video recording.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QRect, QPoint, QTimer, Signal
from PySide6.QtGui import QCursor, QColor, QFont, QPixmap, QPainter
from PySide6.QtWidgets import (
    QWidget,
    QStackedWidget,
    QApplication,
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreSurface,
    VitreLayout,
    VitreText,
    VitreSpacer,
    VitreButton,
    VitreBadge,
    VitreSwitch,
    VitreTheme,
)
from src.vitre_screcorder.core.constants import (
    APP_ID,
    APP_TITLE,
    MODE_SCREENSHOT,
    MODE_RECORD,
    BAR_HEIGHT,
    BAR_RADIUS,
    BAR_TOP_MARGIN,
    DELAY_OPTIONS,
    get_screenshot_dir,
    get_video_records_dir,
)
from src.vitre_screcorder.core.capturer import screenshot_engine
from src.vitre_screcorder.core.recorder import recording_engine
from src.vitre_screcorder.views.overlay_view import VitreAreaOverlay

# Fixed stable dimensions for floating HUD island (prevents shifting/sliding on mode changes)
BAR_WIDTH = 680


class _VerticalDivider(VitreSpacer):
    """Sleek vertical separator hairline for floating acrylic panels."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(width=1, height=22, line=True, parent=parent)


class VitreRecorderSettingsDialog(VitreSurface):
    """
    Centered acrylic settings window for the Screen Recorder.
    Provides clear controls for capture countdown delay, audio recording,
    cursor inclusion, and quick folder shortcuts, with a top-right [X] close button.
    """

    settings_changed = Signal()

    def __init__(self, parent_bar: VitreRecorderBar):
        super().__init__(radius=16, parent=None)
        self.bar = parent_bar
        self._backdrop_origin: Optional[QPoint] = None

        self.setWindowTitle(f"[Vitre System Dialog] {APP_TITLE} Settings screcorder-hud")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(480, 410)
        self._build_ui()

    def _build_ui(self):
        layout = VitreLayout.vertical(self, spacing=14, margins=(22, 16, 22, 18))

        # -------------------------------------------------------------------
        # 1. Header Bar: Title + Top-Right [X] Close Button
        # -------------------------------------------------------------------
        header = VitreLayout.horizontal(spacing=10)

        lbl_hdr = VitreText(_("Screen Recorder Settings"), parent=self, size="subtitle", weight="bold")
        header.addWidget(lbl_hdr)
        header.addStretch(1)

        self.btn_close = VitreButton(
            icon="close",
            variant="ghost",
            size="icon",
            parent=self,
        )
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.clicked.connect(self.hide)
        header.addWidget(self.btn_close)
        layout.addLayout(header)

        # Header separator
        sep_hdr = VitreSpacer(height=1, line=True, parent=self)
        layout.addWidget(sep_hdr)

        # -------------------------------------------------------------------
        # 2. Countdown Delay Section
        # -------------------------------------------------------------------
        sec_delay = VitreLayout.vertical(spacing=8)

        lbl_delay = VitreText(_("CAPTURE COUNTDOWN DELAY"), parent=self, variant="muted", size="small", weight="bold")
        sec_delay.addWidget(lbl_delay)

        delay_row = VitreLayout.horizontal(spacing=10)

        self.btn_delay_0 = VitreButton(
            _("None (0s)"),
            variant="primary" if self.bar.delay_seconds == 0 else "secondary",
            size="sm",
            parent=self,
        )
        self.btn_delay_0.setFixedHeight(34)
        self.btn_delay_0.clicked.connect(lambda: self._set_delay(0))
        delay_row.addWidget(self.btn_delay_0)

        self.btn_delay_3 = VitreButton(
            _("3 Seconds"),
            variant="primary" if self.bar.delay_seconds == 3 else "secondary",
            size="sm",
            parent=self,
        )
        self.btn_delay_3.setFixedHeight(34)
        self.btn_delay_3.clicked.connect(lambda: self._set_delay(3))
        delay_row.addWidget(self.btn_delay_3)

        self.btn_delay_5 = VitreButton(
            _("5 Seconds"),
            variant="primary" if self.bar.delay_seconds == 5 else "secondary",
            size="sm",
            parent=self,
        )
        self.btn_delay_5.setFixedHeight(34)
        self.btn_delay_5.clicked.connect(lambda: self._set_delay(5))
        delay_row.addWidget(self.btn_delay_5)

        sec_delay.addLayout(delay_row)
        layout.addLayout(sec_delay)

        # Separator line
        sep1 = VitreSpacer(height=1, line=True, parent=self)
        layout.addWidget(sep1)

        # -------------------------------------------------------------------
        # 3. Audio & Cursor Toggles Section
        # -------------------------------------------------------------------
        sec_toggles = VitreLayout.vertical(spacing=10)

        lbl_options = VitreText(_("RECORDING OPTIONS"), parent=self, variant="muted", size="small", weight="bold")
        sec_toggles.addWidget(lbl_options)

        # Audio toggle row
        audio_row = VitreLayout.horizontal(spacing=10)
        lbl_audio = VitreText(_("Record Audio (Microphone & System)"), parent=self, size="body", weight="medium")
        audio_row.addWidget(lbl_audio)
        audio_row.addStretch(1)

        self.switch_audio = VitreSwitch(parent=self)
        self.switch_audio.setChecked(self.bar.include_audio)
        self.switch_audio.toggled.connect(self._on_audio_toggled)
        audio_row.addWidget(self.switch_audio)
        sec_toggles.addLayout(audio_row)

        # Cursor toggle row
        cursor_row = VitreLayout.horizontal(spacing=10)
        lbl_cursor = VitreText(_("Capture Mouse Cursor in Recording"), parent=self, size="body", weight="medium")
        cursor_row.addWidget(lbl_cursor)
        cursor_row.addStretch(1)

        self.switch_cursor = VitreSwitch(parent=self)
        self.switch_cursor.setChecked(self.bar.include_cursor)
        self.switch_cursor.toggled.connect(self._on_cursor_toggled)
        cursor_row.addWidget(self.switch_cursor)
        sec_toggles.addLayout(cursor_row)
        layout.addLayout(sec_toggles)

        # Separator line
        sep2 = VitreSpacer(height=1, line=True, parent=self)
        layout.addWidget(sep2)

        # -------------------------------------------------------------------
        # 4. Storage Folders Section
        # -------------------------------------------------------------------
        sec_folders = VitreLayout.vertical(spacing=8)

        lbl_storage = VitreText(_("STORAGE LOCATIONS"), parent=self, variant="muted", size="small", weight="bold")
        sec_folders.addWidget(lbl_storage)

        folder_row = VitreLayout.horizontal(spacing=10)

        btn_open_shots = VitreButton(
            _("Screenshots Folder"),
            icon="camera",
            variant="secondary",
            size="sm",
            parent=self,
        )
        btn_open_shots.setFixedHeight(34)
        btn_open_shots.clicked.connect(self._open_screenshots_dir)
        folder_row.addWidget(btn_open_shots)

        btn_open_records = VitreButton(
            _("Recordings Folder"),
            icon="video",
            variant="secondary",
            size="sm",
            parent=self,
        )
        btn_open_records.setFixedHeight(34)
        btn_open_records.clicked.connect(self._open_records_dir)
        folder_row.addWidget(btn_open_records)
        sec_folders.addLayout(folder_row)
        layout.addLayout(sec_folders)

        layout.addStretch(1)

    def show_centered(self):
        """Positions dialog centered on active screen and displays it above everything."""
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen:
            geo = screen.geometry()
            cx = geo.x() + (geo.width() - self.width()) // 2
            cy = geo.y() + (geo.height() - self.height()) // 2
            self._backdrop_origin = QPoint(cx, cy)
            self.move(cx, cy)
            wh = self.windowHandle()
            if wh:
                try:
                    wh.setPosition(QPoint(cx, cy))
                except Exception:
                    pass

        self.show()
        self.raise_()
        self.activateWindow()

    def paintEvent(self, event):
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
            from src.vitre_ui.core.theme import VitreTheme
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

    def _set_delay(self, seconds: int):
        self.bar.delay_seconds = seconds
        self.btn_delay_0.set_variant("primary" if seconds == 0 else "secondary")
        self.btn_delay_3.set_variant("primary" if seconds == 3 else "secondary")
        self.btn_delay_5.set_variant("primary" if seconds == 5 else "secondary")
        self.settings_changed.emit()

    def _on_audio_toggled(self, checked: bool):
        self.bar.include_audio = checked
        self.settings_changed.emit()

    def _on_cursor_toggled(self, checked: bool):
        self.bar.include_cursor = checked
        self.settings_changed.emit()

    def _open_screenshots_dir(self):
        d = get_screenshot_dir()
        try:
            if os.name == "nt":
                os.startfile(str(d))
            else:
                subprocess.Popen(["xdg-open", str(d)])
        except Exception:
            pass
        self.hide()

    def _open_records_dir(self):
        d = get_video_records_dir()
        try:
            if os.name == "nt":
                os.startfile(str(d))
            else:
                subprocess.Popen(["xdg-open", str(d)])
        except Exception:
            pass
        self.hide()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            event.accept()
        else:
            super().keyPressEvent(event)


# Backward-compatible alias
VitreRecorderSettingsPopover = VitreRecorderSettingsDialog


class VitreRecorderBar(VitreSurface):
    """
    Fixed Horizontal Floating Top-Center Island for Screen Recorder.
    Provides instant screenshot capture (full or area) and video recording controls.
    Maintains a stable fixed width to eliminate layout jitter and horizontal sliding.
    """

    MODE_SCREENSHOT = MODE_SCREENSHOT
    MODE_RECORD = MODE_RECORD

    def __init__(self, mode: str = MODE_SCREENSHOT, parent: Optional[QWidget] = None):
        super().__init__(radius=BAR_RADIUS, parent=parent)
        self.setObjectName("vitre_recorder_bar")
        self.mode = mode
        self.selected_area: Optional[QRect] = None
        self.is_recording = False
        self.is_paused = False
        self.delay_seconds = 0
        self.include_audio = False
        self.include_cursor = True

        self._arvit_token: Optional[str] = None
        self._backdrop_origin: Optional[QPoint] = None

        self.setWindowTitle(f"[Vitre System Dialog] {APP_TITLE} screcorder-hud")
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        if parent is None:
            flags |= Qt.WindowType.Window
        else:
            flags |= Qt.WindowType.SubWindow
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(BAR_WIDTH, BAR_HEIGHT)

        self.settings_popover: Optional[VitreRecorderSettingsPopover] = None
        self.overlay: Optional[VitreAreaOverlay] = None

        # Freeze frame desktop capture for instant screenshot mode
        self._frozen_pixmap: Optional[QPixmap] = None
        if self.mode == self.MODE_SCREENSHOT:
            self._frozen_pixmap = self._capture_screen_freeze()
            self.overlay = VitreAreaOverlay(mode="screenshot", source_pixmap=self._frozen_pixmap)
            self.overlay.screenshot_taken.connect(self._on_screenshot_taken)
            self.overlay.selection_cancelled.connect(self._close_hud)
            self.overlay.set_bar_geometry(self.geometry())

        # Connect recording engine tickers
        recording_engine.tick.connect(self._on_record_tick)
        recording_engine.recording_stopped.connect(self._on_recording_stopped)

        # Theme synchronization
        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_theme_changed)
        except Exception:
            pass

        self._init_ui()
        self.reposition_top_center()

    def _on_theme_changed(self, *_args):
        self.update()

    def _init_ui(self):
        """Constructs permanent widget hierarchy once. Never destroys layouts on mode switch."""
        root = VitreLayout.horizontal(self, spacing=8, margins=(14, 6, 14, 6))
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # ===================================================================
        # SECTION 1: Action Controls Stack (Switches without layout recreation)
        # ===================================================================
        self.action_stack = QStackedWidget(self)

        # --- Page 0: Screenshot Mode ---
        self.page_screenshot = QWidget(self.action_stack)
        page_sc_layout = VitreLayout.horizontal(self.page_screenshot, spacing=8, margins=(0, 0, 0, 0))

        self.btn_area = VitreButton(
            _("Select Area"),
            icon="crop",
            variant="primary",
            size="sm",
            parent=self.page_screenshot,
        )
        self.btn_area.clicked.connect(self._trigger_area_selection)
        page_sc_layout.addWidget(self.btn_area)

        self.btn_full = VitreButton(
            _("Full Screen"),
            icon="camera",
            variant="secondary",
            size="sm",
            parent=self.page_screenshot,
        )
        self.btn_full.clicked.connect(self._trigger_full_screen)
        page_sc_layout.addWidget(self.btn_full)
        self.action_stack.addWidget(self.page_screenshot)

        # --- Page 1: Video Record Mode (Idle) ---
        self.page_rec_idle = QWidget(self.action_stack)
        page_rec_layout = VitreLayout.horizontal(self.page_rec_idle, spacing=8, margins=(0, 0, 0, 0))

        self.btn_rec = VitreButton(
            _("Start Recording"),
            icon="record",
            variant="danger",
            size="sm",
            parent=self.page_rec_idle,
        )
        self.btn_rec.clicked.connect(self._start_recording)
        page_rec_layout.addWidget(self.btn_rec)

        self.btn_rec_area = VitreButton(
            _("Select Area"),
            icon="crop",
            variant="secondary",
            size="sm",
            parent=self.page_rec_idle,
        )
        self.btn_rec_area.clicked.connect(self._trigger_record_area_selection)
        page_rec_layout.addWidget(self.btn_rec_area)

        self.badge_area = VitreBadge("", variant="info", parent=self.page_rec_idle)
        self.badge_area.setVisible(False)
        page_rec_layout.addWidget(self.badge_area)
        self.action_stack.addWidget(self.page_rec_idle)

        # --- Page 2: Live Recording (Active) ---
        self.page_rec_active = QWidget(self.action_stack)
        page_active_layout = VitreLayout.horizontal(self.page_rec_active, spacing=8, margins=(0, 0, 0, 0))

        self.badge_timer = VitreBadge("REC 00:00", variant="danger", parent=self.page_rec_active)
        page_active_layout.addWidget(self.badge_timer)

        self.btn_pause = VitreButton(
            _("Pause"),
            icon="pause",
            variant="secondary",
            size="sm",
            parent=self.page_rec_active,
        )
        self.btn_pause.clicked.connect(self._toggle_pause)
        page_active_layout.addWidget(self.btn_pause)

        self.btn_stop = VitreButton(
            _("Stop & Save"),
            icon="stop",
            variant="danger",
            size="sm",
            parent=self.page_rec_active,
        )
        self.btn_stop.clicked.connect(self._stop_recording)
        page_active_layout.addWidget(self.btn_stop)
        self.action_stack.addWidget(self.page_rec_active)

        root.addWidget(self.action_stack)

        # ===================================================================
        # DIVIDER 1
        # ===================================================================
        root.addWidget(_VerticalDivider(self))

        # ===================================================================
        # SECTION 2: Mode Selector
        # ===================================================================
        self.btn_mode_screenshot = VitreButton(
            _("Screenshot"),
            icon="camera",
            variant="secondary",
            size="sm",
            parent=self,
        )
        self.btn_mode_screenshot.clicked.connect(lambda: self.switch_mode(self.MODE_SCREENSHOT))
        root.addWidget(self.btn_mode_screenshot)

        self.btn_mode_record = VitreButton(
            _("Screen Recording"),
            icon="video",
            variant="ghost",
            size="sm",
            parent=self,
        )
        self.btn_mode_record.clicked.connect(lambda: self.switch_mode(self.MODE_RECORD))
        root.addWidget(self.btn_mode_record)

        # ===================================================================
        # DIVIDER 2
        # ===================================================================
        root.addWidget(_VerticalDivider(self))

        # ===================================================================
        # SECTION 3: Settings & Close
        # ===================================================================
        self.btn_settings = VitreButton(
            icon="settings",
            variant="ghost",
            size="icon",
            parent=self,
        )
        self.btn_settings.setFixedSize(32, 32)
        self.btn_settings.clicked.connect(self._toggle_settings_popover)
        root.addWidget(self.btn_settings)

        self.btn_close = VitreButton(
            icon="close",
            variant="ghost",
            size="icon",
            parent=self,
        )
        self.btn_close.setFixedSize(32, 32)
        self.btn_close.clicked.connect(self._close_hud)
        root.addWidget(self.btn_close)

        self._update_ui_state()

    def _update_ui_state(self):
        """Refreshes visible buttons without recreating layouts or altering window dimensions."""
        is_sc = (self.mode == self.MODE_SCREENSHOT)
        self.btn_mode_screenshot.set_variant("secondary" if is_sc else "ghost")
        self.btn_mode_record.set_variant("secondary" if not is_sc else "ghost")

        if is_sc:
            self.action_stack.setCurrentIndex(0)
        else:
            if self.is_recording:
                self.action_stack.setCurrentIndex(2)
                pause_text = _("Resume") if self.is_paused else _("Pause")
                pause_icon = "play" if self.is_paused else "pause"
                self.btn_pause.setText(pause_text)
                self.btn_pause.setIcon(pause_icon)
            else:
                self.action_stack.setCurrentIndex(1)
                if self.selected_area:
                    w = self.selected_area.width()
                    h = self.selected_area.height()
                    self.badge_area.setText(f"{w}×{h}")
                    self.badge_area.setVisible(True)
                else:
                    self.badge_area.setVisible(False)

        self.update()

    def _format_seconds(self, total_secs: int) -> str:
        mins = total_secs // 60
        secs = total_secs % 60
        return f"{mins:02d}:{secs:02d}"

    def reposition_top_center(self):
        """
        Places the bar centered horizontally on the active screen, positioned comfortably
        below the top panel (panel height + top spacing). Position remains strictly invariant.
        """
        screen = None
        if self.parentWidget():
            try:
                screen = self.parentWidget().screen()
            except Exception:
                pass
        if not screen:
            screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()

        if not screen:
            return

        geo = screen.geometry()
        panel_height = 44
        try:
            from src.vitre_shell.core.config import config
            panel_height = int(config.get("panel.height", 44))
        except Exception:
            panel_height = 44

        # Place bar comfortably below the top panel (panel height + spacing)
        top_offset = panel_height + 16

        bar_w = BAR_WIDTH
        bar_h = BAR_HEIGHT
        self.setFixedSize(bar_w, bar_h)

        cx = geo.x() + (geo.width() - bar_w) // 2
        cy = geo.y() + top_offset

        self._backdrop_origin = QPoint(cx, cy)
        self.move(cx, cy)

        if self.overlay:
            self.overlay.set_bar_geometry(QRect(cx, cy, bar_w, bar_h))

        wh = self.windowHandle()
        if wh:
            try:
                wh.setPosition(QPoint(cx, cy))
            except Exception:
                pass

        self._sync_compositor_position(cx, cy)
        self.update()

    def _sync_compositor_position(self, cx: int, cy: int):
        """Positions window on Arvit Wayland compositor using control socket."""
        tok = getattr(self, "_arvit_token", None) or os.environ.get("VITRE_WINDOW_TOKEN")
        try:
            from src.vitre_shell.core.window_move import _send
        except Exception:
            return

        # 1. If we already have a bound token, set position immediately
        if tok:
            res = _send(f"SETPOS:{tok}:{cx}:{cy}\n", timeout=0.08)
            if res == "OK":
                self._arvit_token = tok
                return

        # 2. Query arvit windows to bind token and set position
        try:
            raw = _send("WINDOWS\n", timeout=0.15)
            if not raw or not raw.startswith("["):
                return
            import json, uuid
            items = json.loads(raw)
            if not items:
                return

            bar_w = self.width()
            bar_h = self.height()
            title = (self.windowTitle() or "").strip()

            best_item = None
            best_score = -1

            for it in items:
                it_w = int(it.get("width", 0))
                it_h = int(it.get("height", 0))
                it_title = (it.get("title") or "").strip()
                it_app = (it.get("app_id") or "").lower()

                score = 0
                if "recorder" in it_app or "screen" in it_app:
                    score += 50
                if title and (it_title == title or title in it_title):
                    score += 40
                if abs(it_w - bar_w) <= 28 and abs(it_h - bar_h) <= 24:
                    score += 30
                elif abs(it_h - bar_h) <= 16:
                    score += 15

                if score > best_score:
                    best_score = score
                    best_item = it

            if best_item and best_score >= 35:
                win_id = best_item.get("id")
                if win_id:
                    if not tok:
                        tok = f"rec_{uuid.uuid4().hex[:10]}"
                    _send(f"BIND:{tok}:{win_id}\n", timeout=0.08)
                    _send(f"SETPOS:{tok}:{cx}:{cy}\n", timeout=0.08)
                    _send(f"BLUR:{tok}:1\n", timeout=0.08)
                    _send(f"FOCUS:{tok}\n", timeout=0.08)
                    self._arvit_token = tok
        except Exception:
            pass

    def paintEvent(self, event):
        """Paints authentic Vitre acrylic frosted glass backdrop with noise grain and hairline border."""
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

        # Dynamic frosted tint and specular outline
        tint = QColor(15, 23, 42, 210)
        border = QColor(255, 255, 255, 45)
        try:
            from src.vitre_ui.core.theme import VitreTheme
            if VitreTheme.is_light():
                tint = QColor(248, 250, 252, 215)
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
                corner_radius=BAR_RADIUS,
                blur_enabled=blur_on,
            )
        else:
            super().paintEvent(event)

    def _capture_screen_freeze(self) -> QPixmap:
        """Grabs the current desktop screen before showing HUD to ensure a pristine freeze frame."""
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        return screen.grabWindow(0) if screen else QPixmap()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            from src.vitre_shell.core.blur import enable_window_blur
            enable_window_blur(self, APP_ID)
        except Exception:
            pass
        if self.mode == self.MODE_SCREENSHOT and self.overlay and not self.overlay.isVisible():
            self.overlay.show()
            self.overlay.raise_()
        self.reposition_top_center()
        QTimer.singleShot(30, self.reposition_top_center)
        QTimer.singleShot(80, self.reposition_top_center)
        QTimer.singleShot(250, self.reposition_top_center)
        self.raise_()
        self.activateWindow()

    def _ensure_bar_front(self):
        """Brings the HUD island above any fullscreen overlay and requests compositor focus."""
        self.raise_()
        self.activateWindow()
        tok = getattr(self, "_arvit_token", None)
        if tok:
            try:
                from src.vitre_shell.core.window_move import _send
                _send(f"FOCUS:{tok}\n", timeout=0.08)
            except Exception:
                pass

    def switch_mode(self, new_mode: str):
        """Switches between screenshot and video recording modes without altering geometry."""
        if self.is_recording:
            return  # Prevent switching while actively recording
        self.mode = new_mode

        if new_mode == self.MODE_RECORD:
            # Video mode: hide frozen overlay so the desktop continues LIVE
            if self.overlay:
                self.overlay.hide()
        elif new_mode == self.MODE_SCREENSHOT:
            # Screenshot mode: freeze desktop frame at this moment and show dimmed backdrop emphasis
            self._frozen_pixmap = self._capture_screen_freeze()
            if not self.overlay:
                self.overlay = VitreAreaOverlay(mode="screenshot", source_pixmap=self._frozen_pixmap)
                self.overlay.screenshot_taken.connect(self._on_screenshot_taken)
                self.overlay.selection_cancelled.connect(self._close_hud)
            else:
                self.overlay.update_source_pixmap(self._frozen_pixmap, mode="screenshot")
            self.overlay.set_bar_geometry(self.geometry())
            self.overlay.show()
            self.reposition_top_center()
            self.show()
            self.raise_()
            self.activateWindow()
            QTimer.singleShot(30, self._ensure_bar_front)
            QTimer.singleShot(90, self._ensure_bar_front)

        self._update_ui_state()

    def show_hud(self):
        """Ensures HUD is positioned and visible."""
        if self.isMinimized():
            self.showNormal()
        if self.mode == self.MODE_SCREENSHOT:
            if not self.overlay:
                self._frozen_pixmap = self._capture_screen_freeze()
                self.overlay = VitreAreaOverlay(mode="screenshot", source_pixmap=self._frozen_pixmap)
                self.overlay.screenshot_taken.connect(self._on_screenshot_taken)
                self.overlay.selection_cancelled.connect(self._close_hud)
            self.overlay.set_bar_geometry(self.geometry())
            self.overlay.show()
            self.overlay.raise_()
        elif self.overlay and self.overlay.isVisible():
            self.overlay.hide()

        self.reposition_top_center()
        self.show()
        self.raise_()
        self.activateWindow()
        QTimer.singleShot(40, self.reposition_top_center)
        QTimer.singleShot(150, self.reposition_top_center)
        QTimer.singleShot(80, self._ensure_bar_front)

    # ---------------------------------------------------------------------------
    # Screenshot Actions
    # ---------------------------------------------------------------------------
    def _trigger_full_screen(self):
        """Captures full screen after delay or instantly from the frozen frame."""
        self._hide_popover()

        if self.delay_seconds > 0:
            if self.overlay:
                self.overlay.hide()
            self.hide()
            delay_ms = self.delay_seconds * 1000
            QTimer.singleShot(delay_ms, self._do_full_screen_capture)
        else:
            pm = getattr(self, "_frozen_pixmap", None)
            screenshot_engine.capture_full_screen(source_pixmap=pm)
            self._close_hud()

    def _do_full_screen_capture(self):
        screenshot_engine.capture_full_screen()
        self._close_hud()

    def _trigger_area_selection(self):
        """Focuses or resets area selection overlay for screenshot mode."""
        self._hide_popover()
        if not self.overlay or not self.overlay.isVisible():
            self._frozen_pixmap = self._capture_screen_freeze()
            if not self.overlay:
                self.overlay = VitreAreaOverlay(mode="screenshot", source_pixmap=self._frozen_pixmap)
                self.overlay.screenshot_taken.connect(self._on_screenshot_taken)
                self.overlay.selection_cancelled.connect(self._close_hud)
            else:
                self.overlay.update_source_pixmap(self._frozen_pixmap, mode="screenshot")
            self.overlay.set_bar_geometry(self.geometry())
            self.overlay.show()
            self.overlay.raise_()
        self.raise_()
        self.activateWindow()

    def _on_screenshot_taken(self, path: str):
        self._close_hud()

    # ---------------------------------------------------------------------------
    # Recording Actions
    # ---------------------------------------------------------------------------
    def _trigger_record_area_selection(self):
        """Opens area selection specifically to define a bounding box for recording."""
        self._hide_popover()
        pm = self._capture_screen_freeze()
        if not self.overlay:
            self.overlay = VitreAreaOverlay(mode="record", source_pixmap=pm)
        else:
            self.overlay.update_source_pixmap(pm, mode="record")

        try:
            self.overlay.area_selected.disconnect()
        except Exception:
            pass
        try:
            self.overlay.selection_cancelled.disconnect()
        except Exception:
            pass

        self.overlay.area_selected.connect(self._on_record_area_selected)
        self.overlay.selection_cancelled.connect(self.show_hud)
        self.overlay.show()
        self.overlay.raise_()

    def _on_record_area_selected(self, rect: QRect):
        self.selected_area = rect
        if self.overlay:
            self.overlay.hide()
        self.show_hud()
        self._update_ui_state()

    def _start_recording(self):
        self._hide_popover()
        if self.overlay:
            self.overlay.hide()
        recording_engine.start_recording(
            area=self.selected_area,
            include_audio=self.include_audio,
        )
        self.is_recording = True
        self.is_paused = False
        self._update_ui_state()

    def _toggle_pause(self):
        if not self.is_recording:
            return
        if self.is_paused:
            recording_engine.resume_recording()
            self.is_paused = False
        else:
            recording_engine.pause_recording()
            self.is_paused = True
        self._update_ui_state()

    def _stop_recording(self):
        recording_engine.stop_recording()
        self.is_recording = False
        self.is_paused = False
        self._close_hud()

    def _on_record_tick(self, total_seconds: int):
        if hasattr(self, "badge_timer") and self.badge_timer:
            self.badge_timer.setText(f"REC {self._format_seconds(total_seconds)}")

    def _on_recording_stopped(self, output_path: str):
        self.is_recording = False
        self.is_paused = False
        self._close_hud()

    # ---------------------------------------------------------------------------
    # Settings & Utilities
    # ---------------------------------------------------------------------------
    def _toggle_settings_popover(self):
        if not self.settings_popover:
            self.settings_popover = VitreRecorderSettingsDialog(self)

        if self.settings_popover.isVisible():
            self.settings_popover.hide()
        else:
            self.settings_popover.show_centered()

    _toggle_settings_dialog = _toggle_settings_popover

    def _hide_popover(self):
        if self.settings_popover and self.settings_popover.isVisible():
            self.settings_popover.hide()

    def _close_hud(self):
        self._hide_popover()
        if self.overlay:
            self.overlay.hide()
            self.overlay.close()
            self.overlay.deleteLater()
            self.overlay = None
        if self.is_recording:
            recording_engine.stop_recording()
        self.hide()
        self.deleteLater()

        app = QApplication.instance()
        if app and getattr(app, "applicationName", lambda: "")() in ("vitre-screcorder", "vitre-scsaver"):
            app.quit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._close_hud()
        else:
            super().keyPressEvent(event)


__all__ = [
    "VitreRecorderBar",
    "VitreRecorderSettingsDialog",
    "VitreRecorderSettingsPopover",
    "BAR_WIDTH",
]
