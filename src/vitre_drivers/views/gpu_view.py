# -*- coding: utf-8 -*-
"""
Vitre Drivers - GPU Live Telemetry View
Interactive graphics monitoring dashboard featuring Vitre UI cards and progress indicators.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, Signal

from src.vitre_ui import (
    VitreLayout,
    VitreText,
    VitreLabel,
    VitreButton,
    VitreCard,
    VitreProgressBar,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.core.gpu_info import GpuLiveInfo, GpuVendor


class GpuMetricCard(VitreCard):
    """Card presenting single sensor reading with dynamic progress bar."""
    def __init__(self, title: str, icon_name: str, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.setFixedHeight(82)

        lay = VitreLayout.vertical(parent=self, spacing=4, margins=(12, 10, 12, 10))

        h = VitreLayout.horizontal(spacing=6)
        self.ic = VitreLabel(parent=self)
        self.ic.setFixedSize(16, 16)
        self.ic.setPixmap(SvgIconHelper.pixmap(icon_name, "#38bdf8", 14))
        h.addWidget(self.ic)

        self.lbl_title = VitreText(title, parent=self)
        self.lbl_title.setStyleSheet("font-size: 11px; font-weight: 600; opacity: 0.7;")
        h.addWidget(self.lbl_title, 1)
        lay.addLayout(h)

        self.lbl_val = VitreText("—", parent=self)
        self.lbl_val.setStyleSheet("font-size: 16px; font-weight: 800;")
        lay.addWidget(self.lbl_val)

        self.bar = VitreProgressBar(parent=self)
        self.bar.setFixedHeight(5)
        self.bar.set_range(0, 100)
        self.bar.set_value(0)
        lay.addWidget(self.bar)

    def set_data(self, text: str, percent: int = 0):
        self.lbl_val.setText(text)
        self.bar.set_value(max(0, min(100, int(percent))))


class GpuView(QWidget):
    """
    Dedicated graphics telemetry surface rendering vendor banners and real-time statistics.
    """
    open_settings_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self._vendor = GpuVendor.UNKNOWN
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=14, margins=(18, 18, 18, 18))

        # Vendor Hero Card
        self.hero_card = VitreCard(parent=self)
        hero_lay = VitreLayout.horizontal(parent=self.hero_card, spacing=16, margins=(18, 16, 18, 16))

        self.vendor_icon = VitreLabel(parent=self.hero_card)
        self.vendor_icon.setFixedSize(48, 48)
        self.vendor_icon.setAlignment(Qt.AlignCenter)
        self.vendor_icon.setPixmap(SvgIconHelper.pixmap("gpu", "#38bdf8", 32))
        hero_lay.addWidget(self.vendor_icon)

        v_box = VitreLayout.vertical(spacing=2)
        self.lbl_gpu_name = VitreText(_("Graphics Card"), parent=self.hero_card)
        self.lbl_gpu_name.setStyleSheet("font-size: 17px; font-weight: 800;")
        v_box.addWidget(self.lbl_gpu_name)

        self.lbl_driver_info = VitreText(_("Detecting driver..."), parent=self.hero_card)
        self.lbl_driver_info.setStyleSheet("font-size: 12px; opacity: 0.75;")
        v_box.addWidget(self.lbl_driver_info)
        hero_lay.addLayout(v_box, 1)

        self.btn_settings = VitreButton(text=_("Graphics Settings"), icon="settings", variant="primary", parent=self.hero_card)
        self.btn_settings.setFixedHeight(36)
        self.btn_settings.clicked.connect(self.open_settings_requested.emit)
        hero_lay.addWidget(self.btn_settings)

        root.addWidget(self.hero_card)

        # 4 Metric Cards in Grid
        grid = VitreLayout.grid(spacing=10)
        self.card_util = GpuMetricCard(_("GPU Utilization"), "activity", parent=self)
        self.card_temp = GpuMetricCard(_("Temperature"), "battery", parent=self)
        self.card_vram = GpuMetricCard(_("VRAM Usage"), "harddrive", parent=self)
        self.card_power = GpuMetricCard(_("Power Draw"), "power", parent=self)

        grid.addWidget(self.card_util, 0, 0)
        grid.addWidget(self.card_temp, 0, 1)
        grid.addWidget(self.card_vram, 1, 0)
        grid.addWidget(self.card_power, 1, 1)
        root.addLayout(grid)

        root.addStretch(1)

    def set_gpu_info(self, info: GpuLiveInfo):
        if not info:
            return
        self._vendor = info.vendor
        self.lbl_gpu_name.setText(info.name)
        self.lbl_driver_info.setText(f"{info.driver} {info.driver_version}")

        # Metrics
        self.card_util.set_data(f"{info.utilization:.0f}%", int(info.utilization))
        self.card_temp.set_data(f"{info.temperature:.0f} °C", int(info.temperature))
        vram_txt = f"{info.vram_used_mb} / {info.vram_total_mb} MB"
        self.card_vram.set_data(vram_txt, int(info.vram_percent))
        self.card_power.set_data(f"{info.power_w:.1f} W", int(min(100, info.power_w / 2.5)))

        # Vendor icon
        icon_name = "gpu_nvidia" if info.vendor == GpuVendor.NVIDIA else ("gpu_amd" if info.vendor == GpuVendor.AMD else "gpu_intel")
        color = "#10b981" if info.vendor == GpuVendor.NVIDIA else ("#ef4444" if info.vendor == GpuVendor.AMD else "#38bdf8")
        try:
            self.vendor_icon.setPixmap(SvgIconHelper.pixmap(icon_name, color, 32))
        except Exception:
            pass

    def retranslate_ui(self):
        self.btn_settings.setText(_("Graphics Settings"))
        self.card_util.lbl_title.setText(_("GPU Utilization"))
        self.card_temp.lbl_title.setText(_("Temperature"))
        self.card_vram.lbl_title.setText(_("VRAM Usage"))
        self.card_power.lbl_title.setText(_("Power Draw"))

