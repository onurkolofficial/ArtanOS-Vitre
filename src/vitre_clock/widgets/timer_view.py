# -*- coding: utf-8 -*-
"""
Vitre Clock - Countdown Timer View
Features circular progress ring, quick presets (Pomodoro, 5m, etc.),
custom duration picker, and completion alert sound/notification.
"""

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QSize, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QSpinBox, QStackedWidget
)
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_clock.models import ClockStorage

try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None

try:
    from src.vitre_shell.services.audio import audio_service
except Exception:
    audio_service = None


class TimerRingWidget(QWidget):
    """Circular ring visualizer with remaining time ratio arc and center countdown readout."""

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedSize(220, 220)
        self.total_seconds: int = 300
        self.remaining_seconds: int = 300
        self.is_running: bool = False
        self.is_finished: bool = False

    def set_state(self, remaining: int, total: int, running: bool, finished: bool = False):
        self.remaining_seconds = max(0, remaining)
        self.total_seconds = max(1, total)
        self.is_running = running
        self.is_finished = finished
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        w = self.width()
        h = self.height()
        center = QPointF(w / 2.0, h / 2.0)
        radius = (min(w, h) - 16) / 2.0

        accent_col = QColor(getattr(self.theme, "accent", "#38bdf8"))
        bg_ring = QColor(255, 255, 255, 15)

        # 1. Background full circle track
        painter.setPen(QPen(bg_ring, 6.5, Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(center, radius, radius)

        # 2. Progress Arc (Remaining percentage)
        ratio = self.remaining_seconds / float(self.total_seconds)
        span_angle = int(-ratio * 360 * 16)
        start_angle = 90 * 16

        if self.is_finished:
            arc_col = QColor("#ef4444")
        elif self.is_running:
            arc_col = QColor("#0284c7")
        else:
            arc_col = QColor("#f59e0b")

        painter.setPen(QPen(arc_col, 6.5, Qt.SolidLine, Qt.RoundCap))
        arc_rect = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
        painter.drawArc(arc_rect, start_angle, span_angle)

        # 3. Center Digital Display
        hrs = self.remaining_seconds // 3600
        mins = (self.remaining_seconds % 3600) // 60
        secs = self.remaining_seconds % 60
        if hrs > 0:
            time_str = f"{hrs:02d}:{mins:02d}:{secs:02d}"
        else:
            time_str = f"{mins:02d}:{secs:02d}"

        font_large = QFont("Inter", 30 if hrs == 0 else 24, QFont.Bold)
        painter.setFont(font_large)
        painter.setPen(QColor("#f8fafc"))
        painter.drawText(QRectF(0, center.y() - 20, w, 32), Qt.AlignCenter, time_str)

        font_sub = QFont("Inter", 11, QFont.Medium)
        painter.setFont(font_sub)
        if self.is_finished:
            painter.setPen(QColor("#ef4444"))
            sub_text = _("Timer Finished")
        elif self.is_running:
            painter.setPen(QColor("#38bdf8"))
            sub_text = _("Active")
        else:
            painter.setPen(QColor("#94a3b8"))
            sub_text = _("Paused") if self.remaining_seconds < self.total_seconds else _("Timer")
        painter.drawText(QRectF(0, center.y() + 16, w, 20), Qt.AlignCenter, sub_text)


class TimerViewWidget(QWidget):
    """Main Countdown Timer tab view."""

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("timerViewWidget")

        self.storage_data = ClockStorage.load()
        self.total_seconds = self.storage_data.get("last_timer_seconds", 300)
        self.remaining_seconds = self.total_seconds
        self.is_running = False
        self.is_finished = False

        self._init_ui()

        self._second_timer = QTimer(self)
        self._second_timer.timeout.connect(self._on_second_tick)
        self._second_timer.setInterval(1000)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(12)
        root_layout.setAlignment(Qt.AlignTop)

        # Center Dial
        dial_box = QHBoxLayout()
        dial_box.addStretch(1)
        self.ring_widget = TimerRingWidget(theme=self.theme, parent=self)
        dial_box.addWidget(self.ring_widget)
        dial_box.addStretch(1)
        root_layout.addLayout(dial_box)

        # Finished Alert Banner (Hidden by default)
        self.finish_banner = QFrame()
        self.finish_banner.setObjectName("finishBanner")
        self.finish_banner.setStyleSheet("""
            QFrame#finishBanner {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10b981);
                border: 1px solid #34d399;
                border-radius: 10px;
                padding: 6px;
            }
        """)
        fin_layout = QHBoxLayout(self.finish_banner)
        fin_layout.setContentsMargins(12, 8, 12, 8)
        fin_layout.setSpacing(10)

        lbl_fin_icon = QLabel("⏳")
        lbl_fin_icon.setStyleSheet("font-size: 20px; background: transparent;")
        fin_layout.addWidget(lbl_fin_icon)

        fin_text_box = QVBoxLayout()
        fin_text_box.setSpacing(2)
        self.lbl_fin_title = QLabel(_("Timer Finished"))
        self.lbl_fin_title.setStyleSheet("font-size: 13.5px; font-weight: 800; color: #ffffff; background: transparent;")
        fin_text_box.addWidget(self.lbl_fin_title)

        self.lbl_fin_body = QLabel(_("Your timer has expired!"))
        self.lbl_fin_body.setStyleSheet("font-size: 11px; color: #d1fae5; background: transparent;")
        fin_text_box.addWidget(self.lbl_fin_body)
        fin_layout.addLayout(fin_text_box, 1)

        btn_dismiss_fin = QPushButton(_("Dismiss"))
        btn_dismiss_fin.setCursor(QCursor(Qt.PointingHandCursor))
        btn_dismiss_fin.setStyleSheet("""
            QPushButton {
                background: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 5px 14px;
                color: #065f46;
                font-size: 11.5px;
                font-weight: 800;
            }
            QPushButton:hover { background: #f1f5f9; }
        """)
        btn_dismiss_fin.clicked.connect(self._on_dismiss_finished)
        fin_layout.addWidget(btn_dismiss_fin)

        self.finish_banner.hide()
        root_layout.addWidget(self.finish_banner)

        # Control Buttons Row: [Sıfırla / Reset]  [Başlat/Duraklat]
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.addStretch(1)

        # Reset button
        self.btn_reset = QPushButton(_("Reset"))
        self.btn_reset.setFixedSize(90, 36)
        self.btn_reset.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_reset.setEnabled(False)
        self.btn_reset.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                color: #94a3b8;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover:enabled {
                background: rgba(239, 68, 68, 0.20);
                border-color: #ef4444;
                color: #f87171;
            }
        """)
        self.btn_reset.clicked.connect(self._on_reset)
        btn_row.addWidget(self.btn_reset)

        # Primary Start / Pause button
        self.btn_start = QPushButton(_("Start"))
        self.btn_start.setFixedSize(120, 36)
        self.btn_start.setCursor(QCursor(Qt.PointingHandCursor))
        self._set_start_style(False)
        self.btn_start.clicked.connect(self._toggle_start)
        btn_row.addWidget(self.btn_start)

        btn_row.addStretch(1)
        root_layout.addLayout(btn_row)

        # Setup Section: Quick Presets & Custom Picker Container
        self.setup_container = QWidget()
        setup_layout = QVBoxLayout(self.setup_container)
        setup_layout.setContentsMargins(0, 4, 0, 0)
        setup_layout.setSpacing(8)

        # Quick Presets Header
        lbl_presets = QLabel(_("Quick Presets"))
        lbl_presets.setStyleSheet("font-size: 12.5px; font-weight: 700; color: #f8fafc;")
        setup_layout.addWidget(lbl_presets)

        # Preset Pills Grid / Row
        presets_row1 = QHBoxLayout()
        presets_row1.setSpacing(6)
        pills_data = [
            ("1 dk", 60),
            ("3 dk", 180),
            ("5 dk", 300),
            ("10 dk", 600),
            ("15 dk", 900),
            ("25 dk", 1500),  # Pomodoro
            ("30 dk", 1800),
            ("1 saat", 3600),
        ]
        pill_style = """
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                color: #f1f5f9;
                font-size: 11.5px;
                font-weight: 600;
                padding: 5px 8px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.20);
                border-color: #38bdf8;
                color: #38bdf8;
            }
        """
        for label, secs in pills_data[:4]:
            b = QPushButton(label)
            b.setStyleSheet(pill_style)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.clicked.connect(lambda _, s=secs: self._set_timer_duration(s))
            presets_row1.addWidget(b)
        setup_layout.addLayout(presets_row1)

        presets_row2 = QHBoxLayout()
        presets_row2.setSpacing(6)
        for label, secs in pills_data[4:]:
            b = QPushButton(label)
            b.setStyleSheet(pill_style)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.clicked.connect(lambda _, s=secs: self._set_timer_duration(s))
            presets_row2.addWidget(b)
        setup_layout.addLayout(presets_row2)

        # Custom Time Picker
        lbl_custom = QLabel(_("Custom Time"))
        lbl_custom.setStyleSheet("font-size: 12.5px; font-weight: 700; color: #f8fafc; margin-top: 6px;")
        setup_layout.addWidget(lbl_custom)

        custom_row = QHBoxLayout()
        custom_row.setSpacing(8)
        custom_row.addStretch(1)

        spin_style = """
            QSpinBox {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                color: #38bdf8;
                font-size: 14px;
                font-weight: 700;
                padding: 4px;
                min-width: 50px;
            }
        """

        # Hours
        v_h = QVBoxLayout()
        v_h.setSpacing(2)
        lbl_h = QLabel(_("Hours"))
        lbl_h.setStyleSheet("font-size: 10px; color: #94a3b8;")
        v_h.addWidget(lbl_h, 0, Qt.AlignCenter)
        self.spin_hrs = QSpinBox()
        self.spin_hrs.setRange(0, 23)
        self.spin_hrs.setStyleSheet(spin_style)
        self.spin_hrs.setValue(self.total_seconds // 3600)
        self.spin_hrs.valueChanged.connect(self._on_custom_spin_changed)
        v_h.addWidget(self.spin_hrs)
        custom_row.addLayout(v_h)

        # Minutes
        v_m = QVBoxLayout()
        v_m.setSpacing(2)
        lbl_m = QLabel(_("Minutes"))
        lbl_m.setStyleSheet("font-size: 10px; color: #94a3b8;")
        v_m.addWidget(lbl_m, 0, Qt.AlignCenter)
        self.spin_mins = QSpinBox()
        self.spin_mins.setRange(0, 59)
        self.spin_mins.setStyleSheet(spin_style)
        self.spin_mins.setValue((self.total_seconds % 3600) // 60)
        self.spin_mins.valueChanged.connect(self._on_custom_spin_changed)
        v_m.addWidget(self.spin_mins)
        custom_row.addLayout(v_m)

        # Seconds
        v_s = QVBoxLayout()
        v_s.setSpacing(2)
        lbl_s = QLabel(_("Seconds"))
        lbl_s.setStyleSheet("font-size: 10px; color: #94a3b8;")
        v_s.addWidget(lbl_s, 0, Qt.AlignCenter)
        self.spin_secs = QSpinBox()
        self.spin_secs.setRange(0, 59)
        self.spin_secs.setStyleSheet(spin_style)
        self.spin_secs.setValue(self.total_seconds % 60)
        self.spin_secs.valueChanged.connect(self._on_custom_spin_changed)
        v_s.addWidget(self.spin_secs)
        custom_row.addLayout(v_s)

        custom_row.addStretch(1)
        setup_layout.addLayout(custom_row)

        root_layout.addWidget(self.setup_container)
        root_layout.addStretch(1)

        self._update_display()

    def _set_start_style(self, running: bool):
        if running:
            self.btn_start.setText(_("Pause"))
            self.btn_start.setStyleSheet("""
                QPushButton {
                    background: #f59e0b;
                    border: none;
                    border-radius: 8px;
                    color: #0f172a;
                    font-size: 13px;
                    font-weight: 800;
                }
                QPushButton:hover { background: #d97706; }
            """)
        else:
            self.btn_start.setText(_("Start"))
            self.btn_start.setStyleSheet("""
                QPushButton {
                    background: #0284c7;
                    border: none;
                    border-radius: 8px;
                    color: #ffffff;
                    font-size: 13px;
                    font-weight: 800;
                }
                QPushButton:hover { background: #0369a1; }
            """)

    def _set_timer_duration(self, seconds: int):
        self.total_seconds = max(1, seconds)
        self.remaining_seconds = self.total_seconds
        self.is_running = False
        self.is_finished = False
        self._second_timer.stop()
        self.finish_banner.hide()

        # Update spinboxes
        self.spin_hrs.blockSignals(True)
        self.spin_mins.blockSignals(True)
        self.spin_secs.blockSignals(True)
        self.spin_hrs.setValue(self.total_seconds // 3600)
        self.spin_mins.setValue((self.total_seconds % 3600) // 60)
        self.spin_secs.setValue(self.total_seconds % 60)
        self.spin_hrs.blockSignals(False)
        self.spin_mins.blockSignals(False)
        self.spin_secs.blockSignals(False)

        self._set_start_style(False)
        self.btn_reset.setEnabled(False)
        self._update_display()

        # Save to storage
        self.storage_data["last_timer_seconds"] = self.total_seconds
        ClockStorage.save(self.storage_data)

    def _on_custom_spin_changed(self):
        h = self.spin_hrs.value()
        m = self.spin_mins.value()
        s = self.spin_secs.value()
        total = (h * 3600) + (m * 60) + s
        if total > 0 and not self.is_running:
            self._set_timer_duration(total)

    def _update_display(self):
        self.ring_widget.set_state(
            remaining=self.remaining_seconds,
            total=self.total_seconds,
            running=self.is_running,
            finished=self.is_finished
        )

    def _toggle_start(self):
        if self.is_finished:
            self._on_dismiss_finished()
            return

        if self.is_running:
            # Pause
            self.is_running = False
            self._second_timer.stop()
            self._set_start_style(False)
            self.btn_reset.setEnabled(True)
            self.setup_container.show()
        else:
            # Start / Resume
            if self.remaining_seconds <= 0:
                self.remaining_seconds = self.total_seconds
            self.is_running = True
            self.is_finished = False
            self._second_timer.start()
            self._set_start_style(True)
            self.btn_reset.setEnabled(True)
            self.setup_container.hide()

        self._update_display()

    def _on_reset(self):
        self.is_running = False
        self.is_finished = False
        self._second_timer.stop()
        self.remaining_seconds = self.total_seconds
        self._set_start_style(False)
        self.btn_reset.setEnabled(False)
        self.finish_banner.hide()
        self.setup_container.show()
        self._update_display()

    def _on_second_tick(self):
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
            self._update_display()

            if self.remaining_seconds <= 0:
                self._on_timer_finished()

    def _on_timer_finished(self):
        self.is_running = False
        self.is_finished = True
        self._second_timer.stop()
        self._set_start_style(False)
        self.btn_start.setText(_("Reset"))
        self.finish_banner.show()
        self.setup_container.show()
        self._update_display()

        # Play sound
        if audio_service:
            try:
                audio_service.play_sound("alert")
            except Exception:
                pass

        # Emit desktop notification
        if bus:
            try:
                bus.emit("notification_popup", {
                    "id": 890001,
                    "app_name": _("Clock"),
                    "summary": _("Timer Finished"),
                    "body": _("Your timer has expired!"),
                    "icon": "timer",
                    "timeout_ms": 10000,
                    "urgency": 2,
                })
            except Exception:
                pass

    def _on_dismiss_finished(self):
        self.finish_banner.hide()
        self._on_reset()

    def retranslate_ui(self):
        self._set_start_style(self.is_running)
        self.btn_reset.setText(_("Reset"))
        self.lbl_fin_title.setText(_("Timer Finished"))
        self.lbl_fin_body.setText(_("Your timer has expired!"))
        self._update_display()
