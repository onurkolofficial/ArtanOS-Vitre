# -*- coding: utf-8 -*-
"""
Vitre Camera - Top Navigation Bar
Provides quick access to camera switching, aspect ratio, timer, grid overlay, and in-app settings.
"""

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreCard, VitreButton, VitreLayout, VitreTheme, VitrePalette
from src.vitre_camera.core.models import CameraConfig
from src.vitre_camera.controllers.camera_controller import CameraController


class CameraTopBar(VitreCard):
    """Frosted glass top toolbar for camera configuration and controls."""
    settings_requested = Signal()
    timer_toggled = Signal(int)  # next timer seconds (0, 3, 5, 10)
    grid_toggled = Signal(bool)
    ratio_changed = Signal(str)  # "16:9", "4:3"
    switch_camera_requested = Signal()
    mirror_toggled = Signal(bool)

    def __init__(self, config: CameraConfig, controller: CameraController, parent=None):
        super().__init__(parent=parent, radius=0.0)
        self.config = config
        self.controller = controller

        self.setObjectName("cameraTopBar")
        self.setFixedHeight(50)
        self.setStyleSheet("""
            VitreCard#cameraTopBar {
                background: rgba(15, 23, 42, 0.65);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)

        layout = VitreLayout.horizontal(self, spacing=10, margins=(14, 6, 14, 6))

        # 1. Device Info Pill (left)
        self.btn_device = VitreButton(parent=self, variant="secondary", size="sm")
        self.btn_device.set_icon_name("camera", 14)
        self.btn_device.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.btn_device)

        layout.addStretch(1)

        # 2. Aspect Ratio Toggle Button
        self.btn_ratio = VitreButton(self.config.aspect_ratio, parent=self, variant="secondary", size="sm")
        self.btn_ratio.setToolTip(_("Aspect Ratio (16:9 / 4:3)"))
        self.btn_ratio.clicked.connect(self._on_cycle_ratio)
        layout.addWidget(self.btn_ratio)

        # 3. Timer Button (Off, 3s, 5s, 10s)
        self.btn_timer = VitreButton(parent=self, variant="secondary", size="sm")
        self._update_timer_label()
        self.btn_timer.clicked.connect(self._on_cycle_timer)
        layout.addWidget(self.btn_timer)

        # 4. Grid Lines Toggle Button
        self.btn_grid = VitreButton(parent=self, variant="secondary", size="icon")
        self.btn_grid.setCheckable(True)
        self.btn_grid.setChecked(self.config.grid_enabled)
        self.btn_grid.setToolTip(_("Rule of Thirds Grid"))
        self.btn_grid.set_icon_name("grid", 16)
        self.btn_grid.clicked.connect(self._on_toggle_grid)
        layout.addWidget(self.btn_grid)

        # 5. Quick Switch Camera Button (visible if multiple devices detected)
        self.btn_switch_cam = VitreButton(parent=self, variant="secondary", size="icon")
        self.btn_switch_cam.setToolTip(_("Switch Camera Device"))
        self.btn_switch_cam.set_icon_name("refresh", 16)
        self.btn_switch_cam.clicked.connect(self.switch_camera_requested.emit)
        layout.addWidget(self.btn_switch_cam)

        # 6. Settings Dialog Button
        self.btn_settings = VitreButton(parent=self, variant="secondary", size="icon")
        self.btn_settings.setToolTip(_("Camera Settings"))
        self.btn_settings.set_icon_name("settings", 16)
        self.btn_settings.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.btn_settings)

        # Updates
        self.controller.active_device_changed.connect(self.update_active_device_name)
        self.controller.devices_changed.connect(self.update_devices_availability)
        self.update_active_device_name()
        self.update_devices_availability()

    def update_active_device_name(self, name: str = ""):
        if not name:
            item = self.controller._active_device_item
            name = item.description if item else _("No camera / Simulation")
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
        # Use the bundled SVG icon instead of an emoji: the system font may
        # not contain ⏱️, which renders as an empty "[]" box.
        self.btn_timer.set_icon_name("timer", 14)
        t = self.config.timer_seconds
        if t == 0:
            self.btn_timer.setText(_("Off"))
            self.btn_timer.setToolTip(_("Timer: Off"))
        else:
            self.btn_timer.setText(f"{t}s")
            self.btn_timer.setToolTip(f"{_('Timer')}: {t}s")

    def _on_toggle_grid(self):
        checked = self.btn_grid.isChecked()
        self.config.grid_enabled = checked
        self.config.save()
        self.grid_toggled.emit(checked)


__all__ = ["CameraTopBar"]

