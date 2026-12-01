# -*- coding: utf-8 -*-
"""
Vitre Camera - Viewfinder and Overlay HUD
Embeds QVideoWidget with rule-of-thirds grid, countdown timer HUD,
capture flash animation, recording status, and simulated viewfinder pattern.
"""

from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, Property, QRectF
from PySide6.QtWidgets import QWidget, QStackedLayout
from PySide6.QtGui import QPainter, QPen, QColor, QFont, QImage
try:
    from PySide6.QtMultimediaWidgets import QVideoWidget
    HAS_VIDEO_WIDGET = True
except ImportError:
    QVideoWidget = None
    HAS_VIDEO_WIDGET = False

try:
    from PySide6.QtMultimedia import QVideoSink, QVideoFrame
    HAS_VIDEO_SINK = True
except ImportError:
    QVideoSink = None
    QVideoFrame = None
    HAS_VIDEO_SINK = False

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreCard, VitreLayout, VitreText


class GridOverlay(QWidget):
    """Draws 3x3 rule-of-thirds photography composition grid lines."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setVisible(False)

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()

        pen = QPen(QColor(255, 255, 255, 55), 1.2, Qt.DashLine)
        painter.setPen(pen)

        # Vertical thirds
        painter.drawLine(w / 3, 0, w / 3, h)
        painter.drawLine(2 * w / 3, 0, 2 * w / 3, h)

        # Horizontal thirds
        painter.drawLine(0, h / 3, w, h / 3)
        painter.drawLine(0, 2 * h / 3, w, 2 * h / 3)


class FlashOverlay(QWidget):
    """Simulates a camera shutter flash with animated fade out."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._alpha = 0.0
        self.setVisible(False)

        self._anim = QPropertyAnimation(self, b"flash_alpha", self)
        self._anim.setDuration(320)
        self._anim.setEasingCurve(QEasingCurve.OutQuad)
        self._anim.finished.connect(self._on_anim_finished)

    def get_flash_alpha(self) -> float:
        return self._alpha

    def set_flash_alpha(self, val: float):
        self._alpha = val
        self.update()

    flash_alpha = Property(float, get_flash_alpha, set_flash_alpha)

    def trigger_flash(self):
        self.setVisible(True)
        self._anim.stop()
        self._anim.setStartValue(0.85)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _on_anim_finished(self):
        self.setVisible(False)

    def paintEvent(self, event):
        if self._alpha <= 0.001:
            return
        painter = QPainter(self)
        color = QColor(255, 255, 255, int(self._alpha * 255))
        painter.fillRect(self.rect(), color)


class SimulatedCanvas(QWidget):
    """Rendered when no hardware webcam is connected, showing an interactive graphic."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._angle = 0.0
        self._title = _("Simulation Mode / Camera Searching")
        self._subtitle = _("Connect a USB/Wireless camera or click shutter to simulate captures")
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._rotate)
        self._timer.start()

    def _rotate(self):
        self._angle = (self._angle + 2.0) % 360.0
        self.update()

    def set_message(self, title: str, subtitle: str = ""):
        """Overrides the status text, e.g. to report a camera failure."""
        self._title = title or _("Simulation Mode / Camera Searching")
        self._subtitle = subtitle or _(
            "Connect a USB/Wireless camera or click shutter to simulate captures"
        )
        self.update()

    def reset_message(self):
        """Restores the default camera-searching status text."""
        self.set_message(
            _("Simulation Mode / Camera Searching"),
            _("Connect a USB/Wireless camera or click shutter to simulate captures"),
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2

        # Dark sleek background
        painter.fillRect(self.rect(), QColor("#090d16"))

        # Radar / viewfinder circles
        r1 = min(w, h) * 0.28
        r2 = min(w, h) * 0.40

        pen = QPen(QColor(56, 189, 248, 40), 1.5)
        painter.setPen(pen)
        painter.drawEllipse(QRectF(cx - r1, cy - r1, r1 * 2, r1 * 2))
        painter.drawEllipse(QRectF(cx - r2, cy - r2, r2 * 2, r2 * 2))

        # Target crosshairs
        painter.drawLine(cx - r2 - 20, cy, cx + r2 + 20, cy)
        painter.drawLine(cx, cy - r2 - 20, cx, cy + r2 + 20)

        # Scanning line
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._angle)
        scan_pen = QPen(QColor(56, 189, 248, 120), 2)
        painter.setPen(scan_pen)
        painter.drawLine(0, 0, r2, 0)
        painter.restore()

        # Center camera icon and text
        font = QFont("Inter", 16, QFont.Bold)
        painter.setFont(font)
        painter.setPen(QColor("#f8fafc"))
        painter.drawText(QRectF(0, cy + r1 + 10, w, 30), Qt.AlignCenter, self._title)

        font_sub = QFont("Inter", 11)
        painter.setFont(font_sub)
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(0, cy + r1 + 42, w, 24), Qt.AlignCenter, self._subtitle)


class VideoCanvasWidget(QWidget):
    """
    Direct QVideoSink frame rendering surface for platforms where
    PySide6.QtMultimediaWidgets is not installed (e.g. Debian/Ubuntu minimal / WSL).
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sink = QVideoSink(self) if HAS_VIDEO_SINK else None
        if self.sink:
            self.sink.videoFrameChanged.connect(self._on_video_frame_changed)
        self._current_frame = None
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setStyleSheet("background: #000000; border-radius: 12px;")

    def _on_video_frame_changed(self, frame):
        if frame and frame.isValid():
            self._current_frame = frame.toImage()
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.black)
        if self._current_frame and not self._current_frame.isNull():
            scaled = self._current_frame.scaled(
                self.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawImage(x, y, scaled)


class CameraViewfinder(QWidget):
    """
    Main viewfinder container hosting the QVideoWidget (or QVideoSink canvas),
    overlays, timer countdown banner, grid lines, and status pill.
    """
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller

        self.setStyleSheet("background: #020617; border-radius: 12px;")

        # Layered Stack Layout
        self._stack = QStackedLayout(self)
        self._stack.setStackingMode(QStackedLayout.StackAll)

        # Layer 1: Hardware Video Output.
        # Prefer the QVideoSink canvas: QVideoWidget wraps a native QWindow
        # container, which is unreliable inside a frameless translucent
        # Wayland toplevel and can end up hidden behind the window surface.
        # The sink canvas is a plain QWidget, so it also stacks predictably
        # below the grid/HUD overlays.
        self.video_sink = None
        if HAS_VIDEO_SINK and QVideoSink is not None:
            self.video_widget = VideoCanvasWidget(self)
            self.video_sink = self.video_widget.sink
            self._stack.addWidget(self.video_widget)
            self.controller.set_video_output(self.video_sink)
        elif HAS_VIDEO_WIDGET and QVideoWidget is not None:
            self.video_widget = QVideoWidget(self)
            self.video_widget.setStyleSheet("background: #000000; border-radius: 12px;")
            self._stack.addWidget(self.video_widget)
            self.controller.set_video_output(self.video_widget)
        else:
            self.video_widget = None

        # Layer 2: Simulated Viewfinder (shown if no camera is active)
        self.simulated_widget = SimulatedCanvas(self)
        self._stack.addWidget(self.simulated_widget)

        # Layer 3: Grid Overlay
        self.grid_overlay = GridOverlay(self)
        self._stack.addWidget(self.grid_overlay)

        # Layer 4: HUD & Status Layer (Flash, Timer HUD, Recording Pill)
        self.hud_container = QWidget(self)
        self.hud_container.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._setup_hud()
        self._stack.addWidget(self.hud_container)

        # Layer 5: Flash Overlay
        self.flash_overlay = FlashOverlay(self)
        self._stack.addWidget(self.flash_overlay)

        self.controller.camera_status_changed.connect(self._on_camera_status_changed)
        try:
            self.controller.error_occurred.connect(self._on_camera_error)
        except AttributeError:
            pass

        # Check the controller's current state. The controller emitted its
        # initial status before this view existed, so this is the only way
        # the first frame is shown correctly.
        has_cam = False
        try:
            has_cam = bool(self.controller.is_camera_active())
        except (AttributeError, RuntimeError):
            cam = getattr(self.controller, "camera", None)
            has_cam = bool(cam is not None and cam.isActive())
        self._on_camera_status_changed(has_cam)

    def _setup_hud(self):
        hud_layout = VitreLayout.vertical(self.hud_container, margins=16)

        # Top HUD Row (Recording Pill)
        self.top_hud_row = QWidget()
        top_layout = VitreLayout.vertical(self.top_hud_row, margins=0)

        self.rec_pill = VitreCard(parent=self.top_hud_row, radius=14.0)
        self.rec_pill.setStyleSheet("""
            VitreCard {
                background: rgba(220, 38, 38, 0.90);
                border: 1px solid #ef4444;
                border-radius: 14px;
                padding: 4px 12px;
            }
        """)
        rec_layout = VitreLayout.vertical(self.rec_pill, margins=(8, 2, 8, 2))
        self.lbl_rec_status = VitreText("● REC 00:00", parent=self.rec_pill, variant="primary", size="caption", weight="bold")
        self.lbl_rec_status.setStyleSheet("font-size: 12px; font-weight: 800; color: #ffffff; background: transparent;")
        rec_layout.addWidget(self.lbl_rec_status)
        self.rec_pill.hide()

        top_layout.addWidget(self.rec_pill, 0, Qt.AlignLeft | Qt.AlignTop)
        hud_layout.addWidget(self.top_hud_row)

        hud_layout.addStretch(1)

        # Center Countdown Timer Banner
        self.lbl_countdown = VitreText("", parent=self.hud_container, variant="primary")
        self.lbl_countdown.setAlignment(Qt.AlignCenter)
        self.lbl_countdown.setStyleSheet("""
            QLabel {
                font-size: 84px;
                font-weight: 900;
                font-family: 'Inter', sans-serif;
                color: #ffffff;
                background: rgba(0, 0, 0, 0.45);
                border-radius: 40px;
                padding: 10px 30px;
            }
        """)
        self.lbl_countdown.hide()
        hud_layout.addWidget(self.lbl_countdown, 0, Qt.AlignCenter)

        hud_layout.addStretch(1)

    def _on_camera_status_changed(self, is_active: bool):
        if is_active and self.video_widget is not None:
            self.simulated_widget.reset_message()
            self.simulated_widget.hide()
            self.video_widget.show()
        else:
            if self.video_widget is not None:
                self.video_widget.hide()
            self.simulated_widget.show()

    def _on_camera_error(self, message: str):
        """Shows the underlying error instead of a silent black preview."""
        if self.video_widget is not None:
            self.video_widget.hide()
        self.simulated_widget.set_message(
            _("No camera / Simulation"),
            str(message) if message else _(
                "No camera hardware detected. Running in simulation mode."
            ),
        )
        self.simulated_widget.show()

    def set_grid_enabled(self, enabled: bool):
        self.grid_overlay.setVisible(enabled)

    def trigger_flash(self):
        self.flash_overlay.trigger_flash()

    def show_countdown(self, seconds: int):
        if seconds > 0:
            self.lbl_countdown.setText(str(seconds))
            self.lbl_countdown.show()
        else:
            self.lbl_countdown.hide()

    def set_recording_status(self, is_recording: bool, elapsed_sec: int = 0):
        if is_recording:
            mins = elapsed_sec // 60
            secs = elapsed_sec % 60
            self.lbl_rec_status.setText(f"● REC  {mins:02d}:{secs:02d}")
            self.rec_pill.show()
        else:
            self.rec_pill.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        self.grid_overlay.resize(w, h)
        self.flash_overlay.resize(w, h)
        self.hud_container.resize(w, h)


__all__ = ["GridOverlay", "FlashOverlay", "SimulatedCanvas", "VideoCanvasWidget", "CameraViewfinder"]

