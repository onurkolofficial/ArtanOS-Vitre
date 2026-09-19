# -*- coding: utf-8 -*-
"""
Vitre Drivers - GPU Live View
Vendor header (logo + name), live metrics cards, sparkline, and action bar.
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QSlider, QProgressBar
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QPixmap

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from ..backend.gpu_info import GpuVendor


def _vendor_icon_name(vendor: GpuVendor) -> str:
    if vendor == GpuVendor.NVIDIA:
        return "gpu_nvidia"
    if vendor == GpuVendor.INTEL:
        return "gpu_intel"
    if vendor == GpuVendor.AMD:
        return "gpu_amd"
    return "gpu"


def _vendor_color(vendor: GpuVendor) -> str:
    if vendor == GpuVendor.NVIDIA:
        return "#76B900"
    if vendor == GpuVendor.INTEL:
        return "#0071C5"
    if vendor == GpuVendor.AMD:
        return "#ED1C24"
    return "#38bdf8"


class _MetricCard(QFrame):
    def __init__(self, title: str, icon: str, theme, parent=None):
        super().__init__(parent)
        self.setObjectName("metricCard")
        self.setFixedHeight(74)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)
        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        ic = QLabel(self)
        ic.setFixedSize(16, 16)
        ic.setPixmap(SvgIconHelper.pixmap(icon, "#38bdf8", 14))
        self.ic = ic
        hdr.addWidget(ic)
        self.lbl_title = QLabel(title, self)
        self.lbl_title.setStyleSheet("font-size: 10.5px; font-weight: 600; color: #94a3b8;")
        hdr.addWidget(self.lbl_title, 1)
        lay.addLayout(hdr)

        self.lbl_value = QLabel("—", self)
        self.lbl_value.setStyleSheet("font-size: 16px; font-weight: 800;")
        lay.addWidget(self.lbl_value)

        self.bar = QProgressBar(self)
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        lay.addWidget(self.bar)
        self.theme = theme
        self.update_theme(theme)

    def set_value(self, text: str, percent: int = 0, color: str = "#38bdf8"):
        self.lbl_value.setText(text)
        self.bar.setValue(max(0, min(100, int(percent))))
        self.bar.setStyleSheet(f"""
            QProgressBar {{ background: rgba(100,116,139,0.18); border-radius: 3px; }}
            QProgressBar::chunk {{ background: {color}; border-radius: 3px; }}
        """)

    def update_theme(self, theme):
        self.theme = theme
        if not theme:
            return
        mode = getattr(theme, "mode", "dark")
        is_light = (mode == "light")
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.10)"
        self.setStyleSheet(f"QFrame#metricCard {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}")
        self.lbl_value.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {theme.text};")
        self.lbl_title.setStyleSheet(f"font-size: 10.5px; font-weight: 600; color: {theme.text_muted};")


class GpuView(QWidget):
    open_settings_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._vendor = GpuVendor.UNKNOWN
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.update_theme(theme)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # Vendor header card
        self.header = QFrame(self)
        self.header.setObjectName("gpuHeader")
        h = QHBoxLayout(self.header)
        h.setContentsMargins(14, 12, 14, 12)
        h.setSpacing(12)
        self.vendor_ic = QLabel(self.header)
        self.vendor_ic.setFixedSize(42, 42)
        self.vendor_ic.setPixmap(SvgIconHelper.pixmap("gpu", "#38bdf8", 36))
        h.addWidget(self.vendor_ic)

        v = QVBoxLayout()
        v.setSpacing(2)
        self.lbl_gpu_name = QLabel(_("Graphics Card"), self.header)
        self.lbl_gpu_name.setStyleSheet("font-size: 15px; font-weight: 800;")
        v.addWidget(self.lbl_gpu_name)
        self.lbl_gpu_driver = QLabel("—", self.header)
        self.lbl_gpu_driver.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        v.addWidget(self.lbl_gpu_driver)
        h.addLayout(v, 1)

        self.btn_settings = QPushButton(_("Open Settings"), self.header)
        self.btn_settings.setFixedHeight(32)
        self.btn_settings.setIcon(SvgIconHelper.icon("wrench", "#ffffff", 14))
        self.btn_settings.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
        self.btn_settings.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_settings.clicked.connect(lambda: self.open_settings_requested.emit())
        h.addWidget(self.btn_settings)

        root.addWidget(self.header)

        # Metrics grid
        grid = QHBoxLayout()
        grid.setSpacing(8)
        self.card_util = _MetricCard(_("Usage"), "activity", self.theme, self)
        self.card_temp = _MetricCard(_("Temperature"), "flame", self.theme, self)
        self.card_vram = _MetricCard("VRAM", "harddrive", self.theme, self)
        self.card_clock = _MetricCard(_("Frequency"), "zap", self.theme, self)
        for c in (self.card_util, self.card_temp, self.card_vram, self.card_clock):
            grid.addWidget(c, 1)
        root.addLayout(grid)

        # Second row: power / fan
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.card_power = _MetricCard(_("Power"), "zap", self.theme, self)
        self.card_fan = _MetricCard(_("Fan"), "refresh", self.theme, self)
        # Placeholder spare
        self.card_extra = _MetricCard(_("Driver"), "driver", self.theme, self)
        for c in (self.card_power, self.card_fan, self.card_extra):
            row2.addWidget(c, 1)
        root.addLayout(row2)

        # Live hint
        self.lbl_live = QLabel(_("Live data refreshes every second"), self)
        self.lbl_live.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lbl_live.setAlignment(Qt.AlignCenter)
        root.addWidget(self.lbl_live)

        root.addStretch(1)

    def set_live_info(self, info):
        # info: GpuLiveInfo
        self._vendor = info.vendor
        color = _vendor_color(info.vendor)
        # header
        self.lbl_gpu_name.setText(info.name)
        self.lbl_gpu_driver.setText(f"{info.driver}  •  {info.driver_version}  •  {info.extra.get('backend','') if info.extra else ''}")
        try:
            icon_name = _vendor_icon_name(info.vendor)
            # vendor icons use fixed colors, ignore theme color
            self.vendor_ic.setPixmap(SvgIconHelper.pixmap(icon_name, color, 36))
        except Exception:
            pass
        # metrics
        self.card_util.set_value(f"%{info.utilization:.1f}", int(info.utilization), color)
        # temp color ramp
        temp_color = "#10b981" if info.temperature < 65 else ("#f59e0b" if info.temperature < 80 else "#ef4444")
        self.card_temp.set_value(f"{info.temperature:.1f} °C", int(min(100, info.temperature)), temp_color)
        self.card_vram.set_value(f"{info.vram_used_mb} / {info.vram_total_mb} MB  ({info.vram_percent}%)", int(info.vram_percent), "#8b5cf6")
        self.card_clock.set_value(f"{info.clock_mhz} MHz", int(min(100, info.clock_mhz / 25)), "#06b6d4")
        self.card_power.set_value(f"{info.power_w:.1f} W", int(min(100, info.power_w)), "#f97316")
        self.card_fan.set_value(f"%{info.fan_percent:.0f}", int(info.fan_percent), "#38bdf8")
        self.card_extra.set_value(info.driver_version or "—", 0, "#64748b")

        # header border tint per vendor
        try:
            self.header.setStyleSheet(f"QFrame#gpuHeader {{ background: {color}14; border: 1px solid {color}30; border-radius: 12px; }}")
        except Exception:
            pass

    def update_theme(self, theme):
        self.theme = theme
        if not theme:
            return
        mode = getattr(theme, "mode", "dark")
        is_light = (mode == "light")
        self.lbl_gpu_name.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {theme.text};")
        self.lbl_gpu_driver.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        self.lbl_live.setStyleSheet(f"font-size: 11px; color: {theme.text_muted};")
        for c in (self.card_util, self.card_temp, self.card_vram, self.card_clock, self.card_power, self.card_fan, self.card_extra):
            c.update_theme(theme)
        # header default if no vendor yet
        if getattr(self, "_vendor", GpuVendor.UNKNOWN) == GpuVendor.UNKNOWN:
            bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
            border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.10)"
            self.header.setStyleSheet(f"QFrame#gpuHeader {{ background: {bg}; border: 1px solid {border}; border-radius: 12px; }}")

    def retranslate_ui(self):
        self.lbl_gpu_name.setText(_("Graphics Card"))
        self.card_util.lbl_title.setText(_("Usage"))
        self.card_temp.lbl_title.setText(_("Temperature"))
        self.card_vram.lbl_title.setText("VRAM")
        self.card_clock.lbl_title.setText(_("Frequency"))
        self.card_power.lbl_title.setText(_("Power"))
        self.card_fan.lbl_title.setText(_("Fan"))
        self.card_extra.lbl_title.setText(_("Driver"))
        self.btn_settings.setText(_("Open Settings"))
        self.lbl_live.setText(_("Live data refreshes every second"))
