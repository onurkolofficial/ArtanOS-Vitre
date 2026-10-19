# -*- coding: utf-8 -*-
"""
Vitre Camera - Top Navigation Bar
Provides quick access to camera switching, aspect ratio, timer, grid overlay, and in-app settings.
"""

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QLabel, QFrame
from PySide6.QtGui import QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper


class CameraTopBar(QFrame):
    """Frosted glass top toolbar for camera configuration and controls."""
    settings_requested = Signal()
    timer_toggled = Signal(int)  # next timer seconds (0, 3, 5, 10)
    grid_toggled = Signal(bool)
    ratio_changed = Signal(str)  # "16:9", "4:3"
    switch_camera_requested = Signal()
    mirror_toggled = Signal(bool)

    def __init__(self, config, controller, parent=None):
        super().__init__(parent)
        self.config = config
        self.controller = controller

        self.setObjectName("cameraTopBar")
        self.setFixedHeight(50)
        self.setStyleSheet("""
            QFrame#cameraTopBar {
                background: rgba(15, 23, 42, 0.65);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 14, 6)
        layout.setSpacing(10)

        # 1. Device Info Pill (left)
        self.btn_device = QPushButton()
        self.btn_device.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_device.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 14px;
                padding: 4px 12px;
                color: #f1f5f9;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.20);
                border-color: #38bdf8;
                color: #ffffff;
            }
        """)
        self.btn_device.setIcon(SvgIconHelper.icon("camera", "#38bdf8", 14))
        self.btn_device.setIconSize(QSize(14, 14))
        self.btn_device.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.btn_device)

        layout.addStretch(1)

        # 2. Aspect Ratio Toggle Button
        self.btn_ratio = QPushButton(self.config.aspect_ratio)
        self.btn_ratio.setToolTip(_("Aspect Ratio (16:9 / 4:3)"))
        self.btn_ratio.setCursor(QCursor(Qt.PointingHandCursor))
        self._style_tool_button(self.btn_ratio)
        self.btn_ratio.clicked.connect(self._on_cycle_ratio)
        layout.addWidget(self.btn_ratio)

        # 3. Timer Button (Off, 3s, 5s, 10s)
        self.btn_timer = QPushButton()
        self.btn_timer.setCursor(QCursor(Qt.PointingHandCursor))
        self._style_tool_button(self.btn_timer)
        self._update_timer_label()
        self.btn_timer.clicked.connect(self._on_cycle_timer)
        layout.addWidget(self.btn_timer)

        # 4. Grid Lines Toggle Button
        self.btn_grid = QPushButton()
        self.btn_grid.setCheckable(True)
        self.btn_grid.setChecked(self.config.grid_enabled)
        self.btn_grid.setToolTip(_("Rule of Thirds Grid"))
        self.btn_grid.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_grid.setIcon(SvgIconHelper.icon("grid", "#ffffff" if self.config.grid_enabled else "#94a3b8", 16))
        self.btn_grid.setIconSize(QSize(16, 16))
        self._style_tool_button(self.btn_grid)
        self.btn_grid.clicked.connect(self._on_toggle_grid)
        layout.addWidget(self.btn_grid)

        # 5. Quick Switch Camera Button (visible if multiple devices detected)
        self.btn_switch_cam = QPushButton()
        self.btn_switch_cam.setToolTip(_("Switch Camera Device"))
        self.btn_switch_cam.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_switch_cam.setIcon(SvgIconHelper.icon("refresh", "#38bdf8", 16))
        self.btn_switch_cam.setIconSize(QSize(16, 16))
        self._style_tool_button(self.btn_switch_cam)
        self.btn_switch_cam.clicked.connect(self.switch_camera_requested.emit)
        layout.addWidget(self.btn_switch_cam)

        # 6. Settings Dialog Button
        self.btn_settings = QPushButton()
        self.btn_settings.setToolTip(_("Camera Settings"))
        self.btn_settings.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_settings.setIcon(SvgIconHelper.icon("settings", "#f1f5f9", 16))
        self.btn_settings.setIconSize(QSize(16, 16))
        self._style_tool_button(self.btn_settings)
        self.btn_settings.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.btn_settings)

        # Updates
        self.controller.active_device_changed.connect(self.update_active_device_name)
        self.controller.devices_changed.connect(self.update_devices_availability)
        self.update_active_device_name()
        self.update_devices_availability()

    def _style_tool_button(self, btn: QPushButton):
        btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 5px 10px;
                color: #f1f5f9;
                font-size: 11.5px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.16);
                border-color: rgba(255, 255, 255, 0.25);
            }
            QPushButton:checked {
                background: rgba(56, 189, 248, 0.25);
                border-color: #38bdf8;
                color: #38bdf8;
            }
        """)

    def update_active_device_name(self, name: str = ""):
        if not name:
            item = self.controller._active_device_item
            name = item.description if item else _("No camera / Simulation")
        # Shorten if too long
        display_name = name if len(name) <= 24 else name[:22] + "…"
        self.btn_device.setText(display_name)
        self.btn_device.setToolTip(f"{_('Active Camera')}: {name}")

    def update_devices_availability(self):
        devices = self.controller.get_available_devices()
        self.btn_switch_cam.setVisible(len(devices) > 1)

    def _on_cycle_ratio(self):
        ratios = ["16:9", "4:3"]
        idx = ratios.index(self.config.aspect_ratio) if self.config.aspect_ratio in ratios else 0
        new_ratio = ratios[(idx + 1) % len(ratios)]
        self.config.aspect_ratio = new_ratio
        self.config.save()
        self.btn_ratio.setText(new_ratio)
        self.ratio_changed.emit(new_ratio)

    def _on_cycle_timer(self):
        timers = [0, 3, 5, 10]
        curr = self.config.timer_seconds
        idx = timers.index(curr) if curr in timers else 0
        nxt = timers[(idx + 1) % len(timers)]
        self.config.timer_seconds = nxt
        self.config.save()
        self._update_timer_label()
        self.timer_toggled.emit(nxt)

    def _update_timer_label(self):
        t = self.config.timer_seconds
        if t == 0:
            self.btn_timer.setText("⏱️ " + _("Off"))
            self.btn_timer.setToolTip(_("Timer: Off"))
        else:
            self.btn_timer.setText(f"⏱️ {t}s")
            self.btn_timer.setToolTip(f"{_('Timer')}: {t}s")

    def _on_toggle_grid(self):
        checked = self.btn_grid.isChecked()
        self.config.grid_enabled = checked
        self.config.save()
        self.btn_grid.setIcon(SvgIconHelper.icon("grid", "#38bdf8" if checked else "#94a3b8", 16))
        self.grid_toggled.emit(checked)
