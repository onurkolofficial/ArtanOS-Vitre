# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Fixed Top-Center Floating Horizontal Panel (views/bar_view.py)
Native Vitre UI acrylic floating island built with VitreRow, VitreViewStack,
VitreButton, VitreBadge, and RecorderController.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QRect, QPoint, QTimer
from PySide6.QtGui import QCursor, QColor, QPixmap, QPainter
from PySide6.QtWidgets import QWidget, QApplication

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreSurface,
    VitreRow,
    VitreViewStack,
    VitreButton,
    VitreTheme,
    is_widget_valid,
)
from src.vitre_screcorder.core.constants import (
    APP_ID,
    APP_TITLE,
    MODE_SCREENSHOT,
    MODE_RECORD,
    BAR_HEIGHT,
    BAR_RADIUS,
)
from src.vitre_screcorder.controllers.recorder_controller import RecorderController
from src.vitre_screcorder.data.models import RecorderConfig
from src.vitre_screcorder.widgets.hud_panels import (
    HudDivider,
    ScreenshotActionPanel,
    RecordIdlePanel,
    RecordActivePanel,
)
from src.vitre_screcorder.dialogs.settings_dialog import VitreRecorderSettingsDialog
from src.vitre_screcorder.views.overlay_view import VitreAreaOverlay

# Fixed stable dimensions for floating HUD island (prevents shifting/sliding on mode changes)
BAR_WIDTH = 680


class VitreRecorderBar(VitreSurface):
    """
    Fixed Horizontal Floating Top-Center Island for Screen Recorder.
    Provides instant screenshot capture (full or area) and video recording controls.
    """

    MODE_SCREENSHOT = MODE_SCREENSHOT
    MODE_RECORD = MODE_RECORD

    def __init__(
        self,
        mode: str = MODE_SCREENSHOT,
        parent: Optional[QWidget] = None,
        controller: Optional[RecorderController] = None,
    ):
        super().__init__(radius=BAR_RADIUS, parent=parent, id="vitre_recorder_bar")
        self.setObjectName("vitre_recorder_bar")

        self.controller = controller or RecorderController(parent=self)
        self.config: RecorderConfig = self.controller.config
        self.mode = mode
        self.selected_area: Optional[QRect] = None
        self.is_recording = False
        self.is_paused = False

        self._arvit_token: Optional[str] = None
        self._backdrop_origin: Optional[QPoint] = None

        self.setWindowTitle(f"[Vitre System Dialog] {APP_TITLE} screcorder-hud")
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        flags |= Qt.WindowType.Window if parent is None else Qt.WindowType.SubWindow
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(BAR_WIDTH, BAR_HEIGHT)

        self.settings_dialog: Optional[VitreRecorderSettingsDialog] = None
        self.overlay: Optional[VitreAreaOverlay] = None
        self._frozen_pixmap: Optional[QPixmap] = None

        if self.mode == self.MODE_SCREENSHOT:
            self._frozen_pixmap = self._capture_screen_freeze()
            self._ensure_overlay(mode="screenshot", source_pixmap=self._frozen_pixmap)

        # Connect controller signals
        self.controller.recording_tick.connect(self._on_record_tick)
        self.controller.recording_stopped.connect(self._on_recording_stopped)
        self.controller.recording_failed.connect(self._on_recording_failed)

        # Theme synchronization
        try:
            VitreTheme.subscribe(self._on_theme_changed)
        except Exception:
            pass

        self._init_ui()
        self.reposition_top_center()

    # ------------------------------------------------------------------
    # Config properties (synced with RecorderConfig for persistence)
    # ------------------------------------------------------------------
    @property
    def delay_seconds(self) -> int:
        return self.config.delay_seconds

    @delay_seconds.setter
    def delay_seconds(self, value: int) -> None:
        self.config.delay_seconds = int(value)
        self.controller.save_config()

    @property
    def include_audio(self) -> bool:
        return self.config.include_audio

    @include_audio.setter
    def include_audio(self, value: bool) -> None:
        self.config.include_audio = bool(value)
        self.controller.save_config()

    @property
    def include_cursor(self) -> bool:
        return self.config.include_cursor

    @include_cursor.setter
    def include_cursor(self, value: bool) -> None:
        self.config.include_cursor = bool(value)
        self.controller.save_config()

    # ------------------------------------------------------------------
    # UI Construction (Vitre UI primitives)
    # ------------------------------------------------------------------
    def _on_theme_changed(self, *_args) -> None:
        if is_widget_valid(self):
            self.update()

    def _init_ui(self) -> None:
        """Constructs permanent widget hierarchy once using VitreRow and VitreViewStack."""
        root = VitreRow(self, spacing=8, margins=(14, 6, 14, 6), id="screc_hud_root")
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Section 1: Action Controls Stack
        self.action_stack = VitreViewStack(self, id="screc_action_stack")

        self.page_screenshot = ScreenshotActionPanel(self.action_stack)
        self.btn_area = self.page_screenshot.btn_area
        self.btn_full = self.page_screenshot.btn_full
        self.btn_area.clicked.connect(self._trigger_area_selection)
        self.btn_full.clicked.connect(self._trigger_full_screen)
        self.action_stack.add_page(self.page_screenshot)

        self.page_rec_idle = RecordIdlePanel(self.action_stack)
        self.btn_rec = self.page_rec_idle.btn_rec
        self.btn_rec_area = self.page_rec_idle.btn_rec_area
        self.badge_area = self.page_rec_idle.badge_area
        self.btn_rec.clicked.connect(self._start_recording)
        self.btn_rec_area.clicked.connect(self._trigger_record_area_selection)
        self.action_stack.add_page(self.page_rec_idle)

        self.page_rec_active = RecordActivePanel(self.action_stack)
        self.badge_timer = self.page_rec_active.badge_timer
        self.btn_pause = self.page_rec_active.btn_pause
        self.btn_stop = self.page_rec_active.btn_stop
        self.btn_pause.clicked.connect(self._toggle_pause)
        self.btn_stop.clicked.connect(self._stop_recording)
        self.action_stack.add_page(self.page_rec_active)

        root.add_widget(self.action_stack)
        root.add_widget(HudDivider(self, id="screc_div_1"))

        # Section 2: Mode Selector
        self.btn_mode_screenshot = VitreButton(
            _("Screenshot"),
            icon="camera",
            variant="secondary",
            size="sm",
            parent=self,
            id="screc_mode_screenshot",
        )
        self.btn_mode_screenshot.clicked.connect(lambda: self.switch_mode(self.MODE_SCREENSHOT))
        root.add_widget(self.btn_mode_screenshot)

        self.btn_mode_record = VitreButton(
            _("Screen Recording"),
            icon="video",
            variant="ghost",
            size="sm",
            parent=self,
            id="screc_mode_record",
        )
        self.btn_mode_record.clicked.connect(lambda: self.switch_mode(self.MODE_RECORD))
        root.add_widget(self.btn_mode_record)

        root.add_widget(HudDivider(self, id="screc_div_2"))

        # Section 3: Settings & Close
        self.btn_settings = VitreButton(
            icon="settings",
            variant="ghost",
            size="icon",
            parent=self,
            id="screc_btn_settings",
        )
        self.btn_settings.setFixedSize(32, 32)
        self.btn_settings.clicked.connect(self._toggle_settings_dialog)
        root.add_widget(self.btn_settings)

        self.btn_close = VitreButton(
            icon="close",
            variant="ghost",
            size="icon",
            parent=self,
            id="screc_btn_close",
        )
        self.btn_close.setFixedSize(32, 32)
        self.btn_close.clicked.connect(self._close_hud)
        root.add_widget(self.btn_close)

        self._update_ui_state()

    def _update_ui_state(self) -> None:
        """Refreshes visible buttons without recreating layouts or altering window dimensions."""
        is_sc = self.mode == self.MODE_SCREENSHOT
        self.btn_mode_screenshot.set_variant("secondary" if is_sc else "ghost")
        self.btn_mode_record.set_variant("secondary" if not is_sc else "ghost")

        if is_sc:
            self.action_stack.set_current_index(0)
        elif self.is_recording:
            self.action_stack.set_current_index(2)
            pause_text = _("Resume") if self.is_paused else _("Pause")
            pause_icon = "play" if self.is_paused else "pause"
            self.btn_pause.setText(pause_text)
            self.btn_pause.setIcon(pause_icon)
        else:
            self.action_stack.set_current_index(1)
            if self.selected_area:
                w = self.selected_area.width()
                h = self.selected_area.height()
                self.badge_area.setText(f"{w}×{h}")
                self.badge_area.setVisible(True)
            else:
                self.badge_area.setVisible(False)

        self.update()

    @staticmethod
    def _format_seconds(total_secs: int) -> str:
        mins = total_secs // 60
        secs = total_secs % 60
        return f"{mins:02d}:{secs:02d}"

    # ------------------------------------------------------------------
    # Positioning & Compositor Integration
    # ------------------------------------------------------------------
    def reposition_top_center(self) -> None:
        """Places the bar centered horizontally below the top panel."""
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

        self.controller.sync_compositor_window(self, cx, cy)
        self.update()

    def paintEvent(self, event) -> None:
        """Paints Vitre acrylic frosted glass backdrop with noise grain and hairline border."""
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

        tint = QColor(15, 23, 42, 210)
        border = QColor(255, 255, 255, 45)
        try:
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
        """Grabs a pristine desktop frame via the Wayland/Qt capture backend."""
        return self.controller.capture_freeze_frame()

    def _ensure_overlay(self, mode: str, source_pixmap: Optional[QPixmap]) -> None:
        if not self.overlay:
            self.overlay = VitreAreaOverlay(mode=mode, source_pixmap=source_pixmap)
            self.overlay.screenshot_taken.connect(self._on_screenshot_taken)
            self.overlay.selection_cancelled.connect(self._close_hud)
        else:
            self.overlay.update_source_pixmap(source_pixmap, mode=mode)
        self.overlay.set_bar_geometry(self.geometry())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.controller.enable_blur(self)
        if self.mode == self.MODE_SCREENSHOT and self.overlay and not self.overlay.isVisible():
            self.overlay.show()
            self.overlay.raise_()
        self.reposition_top_center()
        QTimer.singleShot(30, self.reposition_top_center)
        QTimer.singleShot(80, self.reposition_top_center)
        QTimer.singleShot(250, self.reposition_top_center)
        self.raise_()
        self.activateWindow()

    def _ensure_bar_front(self) -> None:
        """Brings the HUD island above any fullscreen overlay and requests compositor focus."""
        self.raise_()
        self.activateWindow()
        self.controller.focus_compositor_token(getattr(self, "_arvit_token", None))

    # ------------------------------------------------------------------
    # Mode Switching & Visibility
    # ------------------------------------------------------------------
    def switch_mode(self, new_mode: str) -> None:
        """Switches between screenshot and video recording modes without altering geometry."""
        if self.is_recording:
            return
        self.mode = new_mode

        if new_mode == self.MODE_RECORD:
            if self.overlay:
                self.overlay.hide()
        elif new_mode == self.MODE_SCREENSHOT:
            if self.overlay and self.overlay.isVisible():
                self.overlay.hide()
                QApplication.processEvents()
            self._frozen_pixmap = self._capture_screen_freeze()
            self._ensure_overlay(mode="screenshot", source_pixmap=self._frozen_pixmap)
            self.overlay.show()
            self.reposition_top_center()
            self.show()
            self.raise_()
            self.activateWindow()
            QTimer.singleShot(30, self._ensure_bar_front)
            QTimer.singleShot(90, self._ensure_bar_front)

        self._update_ui_state()

    def show_hud(self) -> None:
        """Ensures HUD is positioned and visible."""
        if self.isMinimized():
            self.showNormal()
        if self.mode == self.MODE_SCREENSHOT:
            if not self.overlay:
                self._frozen_pixmap = self._capture_screen_freeze()
                self._ensure_overlay(mode="screenshot", source_pixmap=self._frozen_pixmap)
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

    # ------------------------------------------------------------------
    # Screenshot Actions
    # ------------------------------------------------------------------
    def _trigger_full_screen(self) -> None:
        """Captures full screen after delay or instantly from the frozen frame."""
        self._hide_settings_dialog()

        if self.delay_seconds > 0:
            if self.overlay:
                self.overlay.hide()
            self.hide()
            delay_ms = self.delay_seconds * 1000
            self.controller.schedule_delayed(delay_ms, self._do_full_screen_capture)
        else:
            pm = getattr(self, "_frozen_pixmap", None)
            if pm is None or pm.isNull():
                if self.overlay:
                    self.overlay.hide()
                self.hide()
                QApplication.processEvents()
            self.controller.capture_full_screen(source_pixmap=pm)
            self._close_hud()

    def _do_full_screen_capture(self) -> None:
        self.controller.capture_full_screen()
        self._close_hud()

    def _trigger_area_selection(self) -> None:
        """Focuses or resets area selection overlay for screenshot mode."""
        self._hide_settings_dialog()
        if not self.overlay or not self.overlay.isVisible():
            self._frozen_pixmap = self._capture_screen_freeze()
            self._ensure_overlay(mode="screenshot", source_pixmap=self._frozen_pixmap)
            self.overlay.show()
            self.overlay.raise_()
        self.raise_()
        self.activateWindow()
        QTimer.singleShot(40, self._ensure_bar_front)

    def _on_screenshot_taken(self, _path: str) -> None:
        self._close_hud()

    # ------------------------------------------------------------------
    # Recording Actions
    # ------------------------------------------------------------------
    def _trigger_record_area_selection(self) -> None:
        """Opens area selection specifically to define a bounding box for recording."""
        self._hide_settings_dialog()
        if self.overlay and self.overlay.isVisible():
            self.overlay.hide()
            QApplication.processEvents()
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
        self.overlay.set_bar_geometry(self.geometry())
        self.overlay.show()
        self.overlay.raise_()
        QTimer.singleShot(40, self._ensure_bar_front)

    def _on_record_area_selected(self, rect: QRect) -> None:
        self.selected_area = rect
        if self.overlay:
            self.overlay.hide()
        self.show_hud()
        self._update_ui_state()

    def _start_recording(self) -> None:
        self._hide_settings_dialog()
        if self.overlay:
            self.overlay.hide()
        self.badge_timer.setText("REC 00:00")
        started_path = self.controller.start_recording(area=self.selected_area)
        if started_path is not None:
            self.is_recording = True
            self.is_paused = False
        else:
            self.is_recording = False
            self.is_paused = False
        self._update_ui_state()

    def _toggle_pause(self) -> None:
        if not self.is_recording:
            return
        self.is_paused = self.controller.toggle_pause()
        self._update_ui_state()

    def _stop_recording(self) -> None:
        self.controller.stop_recording()
        self.is_recording = False
        self.is_paused = False
        self._close_hud()

    def _on_record_tick(self, total_seconds: int) -> None:
        if hasattr(self, "badge_timer") and self.badge_timer:
            self.badge_timer.setText(f"REC {self._format_seconds(total_seconds)}")

    def _on_recording_stopped(self, _output_path: str) -> None:
        self.is_recording = False
        self.is_paused = False
        self._close_hud()

    def _on_recording_failed(self, _reason: str) -> None:
        self.is_recording = False
        self.is_paused = False
        self._update_ui_state()

    # ------------------------------------------------------------------
    # Settings & Lifecycle
    # ------------------------------------------------------------------
    def _toggle_settings_dialog(self) -> None:
        if not self.settings_dialog:
            self.settings_dialog = VitreRecorderSettingsDialog(self)

        if self.settings_dialog.isVisible():
            self.settings_dialog.hide()
        else:
            self.settings_dialog.show_centered()

    def _hide_settings_dialog(self) -> None:
        if self.settings_dialog and self.settings_dialog.isVisible():
            self.settings_dialog.hide()

    def _close_hud(self) -> None:
        self._hide_settings_dialog()
        if self.overlay:
            self.overlay.hide()
            self.overlay.close()
            self.overlay.deleteLater()
            self.overlay = None
        if self.is_recording:
            self.controller.stop_recording()
            self.is_recording = False
        self.hide()
        self.deleteLater()

        app = QApplication.instance()
        if app:
            app_name = getattr(app, "applicationName", lambda: "")()
            is_standalone = app_name == APP_ID
            if not is_standalone:
                try:
                    from src.vitre_ui.core.application import VitreApplication
                    singleton = getattr(VitreApplication, "_singleton_instance", None)
                    if singleton and getattr(singleton, "app_id", "") == APP_ID:
                        is_standalone = True
                except Exception:
                    pass
            if is_standalone:
                app.quit()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._close_hud()
        else:
            super().keyPressEvent(event)


__all__ = [
    "VitreRecorderBar",
    "BAR_WIDTH",
]
