"""
Floating HUD Bar for Vitre Screen Recorder & Saver.
Positioned at top center of screen (just beneath the top panel).
Features:
- Video mode: Rec | Pause | Stop | Close + pulsing timer.
- Screenshot mode: Alan Seçimi (Area) | Tam Ekran Görüntü (Full Screen) | Kapat (Close).
- Integrates with DimmingScrimOverlay to dim the background on open and remove dimming on start.
"""

from typing import Optional
from pathlib import Path

from PySide6.QtCore import Qt, QRect, QPoint, QTimer, Signal
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QPainterPath, QLinearGradient, QFont, QIcon, QPixmap
)
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QPushButton, QFrame, QApplication
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_scsaver.capturer import screenshot_engine
from src.vitre_scsaver.recorder import recording_engine
from src.vitre_scsaver.overlay import DimmingScrimOverlay, AreaSelectionOverlay


class HudButton(QPushButton):
    """Modern translucent glass button for HUD bar with icon & hover glow."""
    def __init__(self, text: str, icon_name: str, parent=None, is_primary: bool = False, is_danger: bool = False):
        super().__init__(text, parent)
        self.icon_name = icon_name
        self.is_primary = is_primary
        self.is_danger = is_danger
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        
        # Apply style
        self._apply_style()

    def _apply_style(self):
        if self.is_danger:
            # Red accent for Rec / Stop
            bg = "rgba(239, 68, 68, 0.22)"
            hover_bg = "rgba(239, 68, 68, 0.38)"
            border = "rgba(239, 68, 68, 0.65)"
            color = "#fca5a5"
        elif self.is_primary:
            # Vitre Cyan accent
            bg = "rgba(56, 189, 248, 0.22)"
            hover_bg = "rgba(56, 189, 248, 0.38)"
            border = "rgba(56, 189, 248, 0.65)"
            color = "#38bdf8"
        else:
            # Frosted white/translucent
            bg = "rgba(255, 255, 255, 0.08)"
            hover_bg = "rgba(255, 255, 255, 0.16)"
            border = "rgba(255, 255, 255, 0.20)"
            color = "#f1f5f9"

        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {color};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 4px 12px;
                font-family: 'Inter', sans-serif;
                font-size: 12.5px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
                border-color: rgba(56, 189, 248, 0.9);
                color: #ffffff;
            }}
            QPushButton:pressed {{
                background-color: rgba(56, 189, 248, 0.45);
            }}
            QPushButton:disabled {{
                background-color: rgba(255, 255, 255, 0.04);
                color: rgba(255, 255, 255, 0.3);
                border-color: rgba(255, 255, 255, 0.1);
            }}
        """)
        if self.icon_name:
            col = "#f87171" if self.is_danger else ("#38bdf8" if self.is_primary else "#e2e8f0")
            self.setIcon(QIcon(SvgIconHelper.pixmap(self.icon_name, col, 16)))


class ScsaverHudBar(QWidget):
    """
    Top floating HUD pill bar for video recording & screenshot capturing.
    Positioned slightly below the top panel.
    """
    MODE_RECORD = "record"
    MODE_SCREENSHOT = "screenshot"

    def __init__(self, mode: str = "record", parent=None):
        super().__init__(parent)
        self.mode = mode
        self.scrim: Optional[DimmingScrimOverlay] = None
        self.area_overlay: Optional[AreaSelectionOverlay] = None

        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedHeight(52)

        # Pulse timer for red recording dot
        self._pulse_alpha = 255
        self._pulse_direction = -15
        self.pulse_timer = QTimer(self)
        self.pulse_timer.setInterval(80)
        self.pulse_timer.timeout.connect(self._on_pulse)

        # Connect recording engine tick
        recording_engine.tick.connect(self._on_record_tick)
        recording_engine.recording_stopped.connect(self._on_recording_stopped)

        self._init_ui()
        self._position_top_center()

    def _init_ui(self):
        self.root_layout = QHBoxLayout(self)
        self.root_layout.setContentsMargins(16, 6, 16, 6)
        self.root_layout.setSpacing(10)

        if self.mode == self.MODE_RECORD:
            self._build_record_ui()
        else:
            self._build_screenshot_ui()

    def _build_record_ui(self):
        # 1. Timer / status label
        self.lbl_timer = QLabel("00:00")
        self.lbl_timer.setStyleSheet("""
            QLabel {
                color: #f87171;
                font-family: 'Inter', sans-serif;
                font-size: 13.5px;
                font-weight: 700;
                padding-left: 4px;
                padding-right: 4px;
            }
        """)

        # 2. Buttons: Rec, Pause, Stop, Close (as explicitly requested)
        self.btn_rec = HudButton("Rec", "record", self, is_danger=True)
        self.btn_rec.clicked.connect(self._start_recording)

        self.btn_pause = HudButton("Pause", "pause", self)
        self.btn_pause.clicked.connect(self._toggle_pause)
        self.btn_pause.setEnabled(False)

        self.btn_stop = HudButton("Stop", "stop", self, is_primary=True)
        self.btn_stop.clicked.connect(self._stop_recording)
        self.btn_stop.setEnabled(False)

        self.btn_close = HudButton("Close", "close", self)
        self.btn_close.clicked.connect(self._close_hud)

        self.root_layout.addWidget(self.lbl_timer)
        self.root_layout.addWidget(self.btn_rec)
        self.root_layout.addWidget(self.btn_pause)
        self.root_layout.addWidget(self.btn_stop)
        self.root_layout.addWidget(self.btn_close)

        self.setFixedWidth(460)

    def _build_screenshot_ui(self):
        # Header Icon
        self.lbl_icon = QLabel()
        self.lbl_icon.setPixmap(SvgIconHelper.pixmap("camera", "#38bdf8", 18))

        # Buttons: Alan Seçimi | Tam Ekran Görüntü | Kapat
        self.btn_area = HudButton(_("Alan Seçimi"), "crop", self, is_primary=True)
        self.btn_area.clicked.connect(self._trigger_area_selection)

        self.btn_full = HudButton(_("Tam Ekran Görüntü"), "camera", self)
        self.btn_full.clicked.connect(self._trigger_full_screen)

        self.btn_close = HudButton(_("Kapat"), "close", self)
        self.btn_close.clicked.connect(self._close_hud)

        self.root_layout.addWidget(self.lbl_icon)
        self.root_layout.addWidget(self.btn_area)
        self.root_layout.addWidget(self.btn_full)
        self.root_layout.addWidget(self.btn_close)

        self.setFixedWidth(460)

    def _position_top_center(self):
        screen = QApplication.primaryScreen()
        if screen:
            screen_geo = screen.geometry()
            x = screen_geo.x() + (screen_geo.width() - self.width()) // 2
            # Position slightly below top panel (e.g. 44px)
            y = screen_geo.y() + 44
            self.move(x, y)

    def show_hud(self):
        """Displays dimming background scrim and raises HUD bar."""
        # Requirement: "Kayıt için çubuk açıldığında arkaplanı şeffaf olmayan düz katmanla koyulaştırabiliriz"
        if not self.scrim:
            self.scrim = DimmingScrimOverlay()
        self.scrim.show()
        self.show()
        self.raise_()
        self.activateWindow()

    def _hide_scrim(self):
        """Requirement: 'kayıt/alan seçimi başladığında koyuluk gidecek'"""
        if self.scrim:
            self.scrim.hide()

    def _start_recording(self):
        self._hide_scrim()
        self.btn_rec.setEnabled(False)
        self.btn_pause.setEnabled(True)
        self.btn_stop.setEnabled(True)
        self.pulse_timer.start()

        recording_engine.start_recording()

    def _toggle_pause(self):
        recording_engine.pause_recording()
        if recording_engine.is_paused:
            self.btn_pause.setText(_("Resume"))
            self.btn_pause.setIcon(QIcon(SvgIconHelper.pixmap("record", "#38bdf8", 16)))
            self.pulse_timer.stop()
        else:
            self.btn_pause.setText(_("Pause"))
            self.btn_pause.setIcon(QIcon(SvgIconHelper.pixmap("pause", "#e2e8f0", 16)))
            self.pulse_timer.start()

    def _stop_recording(self):
        self.pulse_timer.stop()
        recording_engine.stop_recording()

    def _on_record_tick(self, total_seconds: int):
        mins = total_seconds // 60
        secs = total_seconds % 60
        self.lbl_timer.setText(f"{mins:02d}:{secs:02d}")

    def _on_recording_stopped(self, output_path: str):
        self._close_hud()

    def _trigger_area_selection(self):
        self._hide_scrim()
        self.hide()

        # Open area selection overlay
        self.area_overlay = AreaSelectionOverlay()
        self.area_overlay.area_selected.connect(self._on_area_selected)
        self.area_overlay.selection_cancelled.connect(self._close_hud)
        self.area_overlay.show()
        self.area_overlay.raise_()
        self.area_overlay.activateWindow()

    def _on_area_selected(self, rect: QRect):
        # Capture area
        screenshot_engine.capture_area(rect)
        self._close_hud()

    def _trigger_full_screen(self):
        self._hide_scrim()
        self.hide()
        # Small delay to ensure HUD is completely hidden from the grab
        QTimer.singleShot(120, self._do_full_screen_capture)

    def _do_full_screen_capture(self):
        screenshot_engine.capture_full_screen()
        self._close_hud()

    def _on_pulse(self):
        self._pulse_alpha += self._pulse_direction
        if self._pulse_alpha <= 50:
            self._pulse_alpha = 50
            self._pulse_direction = 15
        elif self._pulse_alpha >= 255:
            self._pulse_alpha = 255
            self._pulse_direction = -15
        self.update()

    def _close_hud(self):
        self.pulse_timer.stop()
        if self.scrim:
            self.scrim.close()
            self.scrim = None
        if self.area_overlay:
            self.area_overlay.close()
            self.area_overlay = None
        self.close()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        rect = self.rect()
        radius = 16.0

        # Background acrylic dark pill
        path = QPainterPath()
        path.addRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)
        painter.fillPath(path, QBrush(QColor(12, 18, 30, 235)))

        # Top specular reflection highlight
        spec_grad = QLinearGradient(0, 0, 0, 20)
        spec_grad.setColorAt(0.0, QColor(255, 255, 255, 45))
        spec_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(QRect(0, 0, self.width(), 20), QBrush(spec_grad))
        painter.restore()

        # Cyan Vitre Glass Border (1.5px)
        border_pen = QPen(QColor(56, 189, 248, 175), 1.5)
        painter.setPen(border_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)

        # Draw red pulsing recording dot if recording
        if recording_engine.is_recording:
            dot_color = QColor(239, 68, 68, self._pulse_alpha)
            painter.setBrush(QBrush(dot_color))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPoint(24, self.height() // 2), 5, 5)

        painter.end()
