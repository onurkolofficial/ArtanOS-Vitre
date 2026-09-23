# -*- coding: utf-8 -*-
"""
Vitre Drivers - GPU Detail Inline View
Top: back button -> returns to previous stack index
Vendor header + live metrics cards (util/temp/vram/clock/power/fan)
Below: editable settings grouped, unsupported settings hidden/disabled per vendor caps.
"""

import shutil
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QSlider, QComboBox, QCheckBox, QScrollArea, QProgressBar,
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QLineEdit
)
from PySide6.QtCore import Qt, Signal, QSize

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


class GpuDetailView(QWidget):
    back_requested = Signal()
    gpu_update_requested = Signal(str, str)  # package, gpu_name
    gpu_toggle_requested = Signal(str, str, bool)  # package, gpu_name, enable?
    gpu_remove_requested = Signal(str, str)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._vendor = GpuVendor.UNKNOWN
        self._gpu_name = ""
        self._info = None
        self._selected_entry = None
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.update_theme(theme)

    def set_selected_driver(self, entry):
        """Grafik Kartları çift tıklama ile seçili sürücüyü ayarla (vendor/name override)."""
        self._selected_entry = entry
        try:
            v = (getattr(entry, "vendor", "") or "").lower()
            if v == "nvidia": self._vendor = GpuVendor.NVIDIA
            elif v == "intel": self._vendor = GpuVendor.INTEL
            elif v == "amd": self._vendor = GpuVendor.AMD
            else: self._vendor = GpuVendor.UNKNOWN
            self._gpu_name = getattr(entry, "name", "") or self._gpu_name
            self.lbl_gpu_name.setText(self._gpu_name or _("Graphics Card"))
            col = _vendor_color(self._vendor)
            icon_name = _vendor_icon_name(self._vendor)
            try:
                self.vendor_ic.setPixmap(SvgIconHelper.pixmap(icon_name, col, 36))
                self.header.setStyleSheet(f"QFrame#gpuHeader {{ background: {col}14; border: 1px solid {col}30; border-radius: 12px; }}")
            except Exception:
                pass
            # driver text shows selected paket/sürücü
            drv = getattr(entry, "current_driver", "") or getattr(entry, "package", "") or "—"
            ver = getattr(entry, "version_current", "") or ""
            self.lbl_gpu_driver.setText(f"{drv}  •  {ver}")
            self.lbl_gpu_extra.setText(getattr(entry, "pci_addr", "") or getattr(entry, "device_id", "") or "")
            self._apply_capabilities()
            try:
                self._refresh_gpu_props()
            except Exception:
                pass
            # varsayılan sekmeyi Genel'e al
            try:
                if hasattr(self, "tab_widget"):
                    self.tab_widget.setCurrentIndex(0)
            except Exception:
                pass
        except Exception:
            pass

    def clear_selected_driver(self):
        self._selected_entry = None

    def _refresh_gpu_props(self):
        # Özellikler sekmesini seçili sürücü veya canlı bilgi ile doldur
        entry = getattr(self, "_selected_entry", None)
        info = getattr(self, "_info", None)
        rows = getattr(self, "_gpu_prop_rows", [])
        if not rows:
            return
        # 11 rows: Aygıt, Satıcı, Kategori, PCI, Cihaz ID, Sürücü, Paket, Mevcut Sürüm, Uygun Sürüm, Durum, Açıklama
        try:
            if entry is not None:
                vals = [
                    getattr(entry, "name", "—") or "—",
                    getattr(entry, "vendor", "—") or "—",
                    getattr(entry, "category", "—") or "—",
                    getattr(entry, "pci_addr", "—") or "—",
                    getattr(entry, "device_id", "—") or "—",
                    getattr(entry, "current_driver", "—") or "—",
                    getattr(entry, "package", "—") or "—",
                    getattr(entry, "version_current", "—") or "—",
                    getattr(entry, "version_available", "—") or "—",
                    getattr(entry, "status", "—") or "—",
                    getattr(entry, "description", "—") or "—",
                ]
            elif info is not None:
                vals = [
                    getattr(info, "name", "—") or "—",
                    getattr(info, "vendor", "—").value if hasattr(getattr(info, "vendor", ""), "value") else str(getattr(info, "vendor", "—")),
                    "graphics",
                    "—",
                    "—",
                    getattr(info, "driver", "—") or "—",
                    "—",
                    getattr(info, "driver_version", "—") or "—",
                    getattr(info, "driver_version", "—") or "—",
                    "—",
                    "—",
                ]
            else:
                vals = ["—"]*11
            for (_, lv), v in zip(rows, vals):
                lv.setText(str(v))
        except Exception:
            pass

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Top bar with Back
        top = QHBoxLayout()
        top.setSpacing(8)
        self.btn_back = QPushButton(_("Back"), self)
        self.btn_back.setFixedHeight(32)
        self.btn_back.setIcon(SvgIconHelper.icon("arrow_left", "#38bdf8", 14))
        self.btn_back.setIconSize(QSize(14, 14))
        self.btn_back.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_back.setStyleSheet(
            "QPushButton { background: rgba(56,189,248,0.10); color: #38bdf8; border: 1px solid rgba(56,189,248,0.20); border-radius: 8px; padding: 0 14px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(56,189,248,0.18); }"
        )
        self.btn_back.clicked.connect(lambda: self.back_requested.emit())
        top.addWidget(self.btn_back, 0, Qt.AlignLeft)
        self.lbl_top_title = QLabel(_("Graphics Settings"), self)
        self.lbl_top_title.setStyleSheet("font-size: 14px; font-weight: 800;")
        top.addWidget(self.lbl_top_title, 0, Qt.AlignVCenter)
        top.addStretch(1)
        # Quick live badge
        self.lbl_live_badge = QLabel(_("Live"), self)
        self.lbl_live_badge.setFixedHeight(22)
        self.lbl_live_badge.setStyleSheet("background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.25); border-radius: 999px; padding: 1px 8px; font-size: 10px; font-weight: 700;")
        self.lbl_live_badge.setAlignment(Qt.AlignCenter)
        top.addWidget(self.lbl_live_badge, 0, Qt.AlignVCenter)
        root.addLayout(top)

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
        self.lbl_gpu_extra = QLabel("", self.header)
        self.lbl_gpu_extra.setStyleSheet("font-size: 11px; color: #64748b;")
        v.addWidget(self.lbl_gpu_extra)
        h.addLayout(v, 1)
        root.addWidget(self.header)

        # Sekmeli yapı: iç sol panel yerine ekranı küçültmeyen QTabWidget
        self.tab_widget = QTabWidget(self)
        self.tab_widget.setObjectName("gpuTabs")
        self.tab_widget.setDocumentMode(True)
        root.addWidget(self.tab_widget, 1)

        self._group_frames = []
        self._group_titles = []
        self._group_descs = []
        self._metric_frames = []

        def group(parent, title, desc=""):
            f = QFrame(parent)
            f.setObjectName("groupCard")
            lay = QVBoxLayout(f)
            lay.setContentsMargins(12, 10, 12, 10)
            lay.setSpacing(8)
            t = QLabel(title, f)
            t.setStyleSheet("font-size: 12.5px; font-weight: 700;")
            t.setProperty("groupTitle", True)
            lay.addWidget(t)
            self._group_titles.append(t)
            if desc:
                d = QLabel(desc, f)
                d.setWordWrap(True)
                d.setStyleSheet("font-size: 11px; color: #94a3b8;")
                d.setProperty("groupDesc", True)
                lay.addWidget(d)
                self._group_descs.append(d)
            self._group_frames.append(f)
            return f, lay

        def wrap_scroll(widget):
            sc = QScrollArea(self.tab_widget)
            sc.setWidgetResizable(True)
            sc.setFrameShape(QFrame.NoFrame)
            sc.setStyleSheet("QScrollArea { background: transparent; border: none; }")
            sc.setWidget(widget)
            return sc

        # ===== Tab 0: Genel (metrikler) =====
        tab_genel = QWidget()
        tab_genel.setStyleSheet("background: transparent;")
        gl = QVBoxLayout(tab_genel)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(10)
        grid1 = QHBoxLayout()
        grid1.setSpacing(8)
        self.card_util = _MetricCard(_("Usage"), "activity", self.theme, tab_genel)
        self.card_temp = _MetricCard(_("Temperature"), "flame", self.theme, tab_genel)
        self.card_vram = _MetricCard("VRAM", "harddrive", self.theme, tab_genel)
        self.card_clock = _MetricCard(_("Frequency"), "zap", self.theme, tab_genel)
        for c in (self.card_util, self.card_temp, self.card_vram, self.card_clock):
            grid1.addWidget(c, 1)
            self._metric_frames.append(c)
        gl.addLayout(grid1)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.card_power = _MetricCard(_("Power"), "zap", self.theme, tab_genel)
        self.card_fan = _MetricCard(_("Fan"), "refresh", self.theme, tab_genel)
        self.card_extra = _MetricCard(_("Driver"), "driver", self.theme, tab_genel)
        for c in (self.card_power, self.card_fan, self.card_extra):
            row2.addWidget(c, 1)
            self._metric_frames.append(c)
        gl.addLayout(row2)
        self.lbl_live_hint = QLabel(_("Live data refreshes every second"), tab_genel)
        self.lbl_live_hint.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lbl_live_hint.setAlignment(Qt.AlignCenter)
        gl.addWidget(self.lbl_live_hint)
        gl.addStretch(1)
        self.tab_widget.addTab(wrap_scroll(tab_genel), _("General"))

        # ===== Tab: Özellikler (Grafik sürücüsü donanım özellikleri) =====
        tab_ozellik = QWidget()
        tab_ozellik.setStyleSheet("background: transparent;")
        oz = QVBoxLayout(tab_ozellik)
        oz.setContentsMargins(4, 4, 4, 4)
        oz.setSpacing(10)
        self.grp_gpu_props, self.lay_gpu_props = group(tab_ozellik, _("Hardware Properties"), _("Hardware and driver information for the selected graphics device"))
        self._gpu_prop_rows = []
        for key in [_("Device"), _("Vendor"), _("Category"), "PCI", _("Device ID"), _("Driver"), _("Package"), _("Current Version"), _("Available Version"), _("Status"), _("Description")]:
            row = QHBoxLayout()
            row.setSpacing(8)
            lk = QLabel(key, self.grp_gpu_props)
            lk.setFixedWidth(110)
            lk.setStyleSheet("color: #94a3b8; font-size: 11.5px;")
            lk.setProperty("keyLabel", True)
            lv = QLabel("—", self.grp_gpu_props)
            lv.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lv.setWordWrap(True)
            lv.setStyleSheet("font-size: 11.5px;")
            lv.setProperty("valLabel", True)
            row.addWidget(lk)
            row.addWidget(lv, 1)
            self.lay_gpu_props.addLayout(row)
            self._gpu_prop_rows.append((lk, lv))
        oz.addWidget(self.grp_gpu_props)
        oz.addStretch(1)
        self.tab_widget.addTab(wrap_scroll(tab_ozellik), _("Properties"))

        # ===== Tab 1: Görüntü (Ekran, HDR, V-Sync) =====
        tab_goruntu = QWidget()
        tab_goruntu.setStyleSheet("background: transparent;")
        gv = QVBoxLayout(tab_goruntu)
        gv.setContentsMargins(4, 4, 4, 4)
        gv.setSpacing(10)
        self.grp_display, self.lay_display = group(tab_goruntu, _("Display & Resolution"), _("Connected monitors and refresh rate"))
        self.combo_res = QComboBox(self.grp_display)
        self.combo_res.addItems(["1920×1080 @ 60Hz", "2560×1440 @ 144Hz", "3840×2160 @ 60Hz", _("Automatic")])
        self.combo_res.setFixedHeight(30)
        self.lay_display.addWidget(self.combo_res)
        self.chk_vsync = QCheckBox(_("V-Sync enabled"), self.grp_display)
        self.lay_display.addWidget(self.chk_vsync)
        self.chk_compositor = QCheckBox(_("Compositor shadow/blur enabled"), self.grp_display)
        self.chk_compositor.setChecked(True)
        self.lay_display.addWidget(self.chk_compositor)
        # HDR & Renk
        self.chk_hdr = QCheckBox(_("HDR (High Dynamic Range)"), self.grp_display)
        self.lay_display.addWidget(self.chk_hdr)
        row_hdr = QHBoxLayout()
        row_hdr.setSpacing(8)
        lbl_color = QLabel(_("Color Profile"), self.grp_display)
        lbl_color.setFixedWidth(110)
        row_hdr.addWidget(lbl_color)
        self.combo_color_profile = QComboBox(self.grp_display)
        self.combo_color_profile.addItems(["sRGB", "Display-P3", "Rec.2020", _("Automatic")])
        self.combo_color_profile.setFixedHeight(28)
        row_hdr.addWidget(self.combo_color_profile, 1)
        self.lay_display.addLayout(row_hdr)
        row_sharp = QHBoxLayout()
        row_sharp.setSpacing(8)
        lbl_sharp = QLabel(_("Sharpness"), self.grp_display)
        lbl_sharp.setFixedWidth(110)
        row_sharp.addWidget(lbl_sharp)
        self.slider_sharpness = QSlider(Qt.Horizontal, self.grp_display)
        self.slider_sharpness.setRange(0, 100)
        self.slider_sharpness.setValue(50)
        row_sharp.addWidget(self.slider_sharpness, 1)
        self.lbl_sharp_val = QLabel("%50", self.grp_display)
        self.lbl_sharp_val.setFixedWidth(40)
        self.slider_sharpness.valueChanged.connect(lambda v: self.lbl_sharp_val.setText(f"%{v}"))
        row_sharp.addWidget(self.lbl_sharp_val)
        self.lay_display.addLayout(row_sharp)
        gv.addWidget(self.grp_display)
        gv.addStretch(1)
        self.tab_widget.addTab(wrap_scroll(tab_goruntu), _("Display"))

        # ===== Tab 2: Performans (Güç, Fan, Upscaling: DLSS/FSR/XeSS, Kalite) =====
        tab_perf = QWidget()
        tab_perf.setStyleSheet("background: transparent;")
        pv = QVBoxLayout(tab_perf)
        pv.setContentsMargins(4, 4, 4, 4)
        pv.setSpacing(10)
        # Kalite-Denge-Performans preset (ortak)
        self.grp_quality, self.lay_quality = group(tab_perf, _("Quality / Balanced / Performance"), _("Upscaling and processing priority"))
        self.combo_quality = QComboBox(self.grp_quality)
        self.combo_quality.addItems([_("Quality"), _("Balanced"), _("Performance"), _("Ultra Performance")])
        self.combo_quality.setFixedHeight(30)
        self.combo_quality.setCurrentIndex(1)
        self.lay_quality.addWidget(self.combo_quality)
        self.lbl_quality_hint = QLabel(_("Selection affects DLSS / FSR / XeSS quality."), self.grp_quality)
        self.lbl_quality_hint.setWordWrap(True)
        self.lbl_quality_hint.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lay_quality.addWidget(self.lbl_quality_hint)
        pv.addWidget(self.grp_quality)
        # Güç
        self.grp_power, self.lay_power = group(tab_perf, _("Performance & Power"), _("Power profile and clock speed limit"))
        self.combo_power = QComboBox(self.grp_power)
        self.combo_power.addItems([_("Balanced"), _("Performance"), _("Power Saving"), _("Maximum Performance")])
        self.combo_power.setFixedHeight(30)
        self.lay_power.addWidget(self.combo_power)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.lbl_power_title = QLabel(_("Power Limit"), self.grp_power)
        self.lbl_power_title.setFixedWidth(90)
        row.addWidget(self.lbl_power_title)
        self.slider_power = QSlider(Qt.Horizontal, self.grp_power)
        self.slider_power.setRange(50, 100)
        self.slider_power.setValue(100)
        row.addWidget(self.slider_power, 1)
        self.lbl_power_val = QLabel("%100", self.grp_power)
        self.lbl_power_val.setFixedWidth(44)
        self.slider_power.valueChanged.connect(lambda v: self.lbl_power_val.setText(f"%{v}"))
        row.addWidget(self.lbl_power_val)
        self.lay_power.addLayout(row)
        self._power_row = row
        pv.addWidget(self.grp_power)
        # Soğutma
        self.grp_cool, self.lay_cool = group(tab_perf, _("Cooling"), _("Fan curve and temperature target (if supported by driver)"))
        self.combo_fan = QComboBox(self.grp_cool)
        self.combo_fan.addItems([_("Automatic"), _("Silent"), _("Aggressive"), _("Manual")])
        self.combo_fan.setFixedHeight(30)
        self.lay_cool.addWidget(self.combo_fan)
        self.lbl_fan_hint = QLabel(_("Note: nvidia-settings / CoreCtrl may be required for fan control."), self.grp_cool)
        self.lbl_fan_hint.setWordWrap(True)
        self.lbl_fan_hint.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lay_cool.addWidget(self.lbl_fan_hint)
        pv.addWidget(self.grp_cool)
        # Vendor specific gelişmiş
        self.grp_nvidia, self.lay_nvidia = group(tab_perf, "NVIDIA", _("Advanced settings (DLSS, HDR, Low Latency)"))
        self.combo_dlss = QComboBox(self.grp_nvidia)
        self.combo_dlss.addItems([_("Off"), _("DLSS Quality"), _("DLSS Balanced"), _("DLSS Performance"), _("DLSS Ultra Performance")])
        self.combo_dlss.setFixedHeight(28)
        self.lay_nvidia.addWidget(QLabel(_("DLSS"), self.grp_nvidia))
        self.lay_nvidia.addWidget(self.combo_dlss)
        self.chk_gflex = QCheckBox(_("G-Sync / FreeSync Compatible"), self.grp_nvidia)
        self.lay_nvidia.addWidget(self.chk_gflex)
        self.chk_hdr_nvidia = QCheckBox(_("HDR Enabled"), self.grp_nvidia)
        self.lay_nvidia.addWidget(self.chk_hdr_nvidia)
        self.combo_latency = QComboBox(self.grp_nvidia)
        self.combo_latency.addItems([_("Off"), _("On"), _("Ultra Low Latency")])
        self.combo_latency.setFixedHeight(28)
        self.lay_nvidia.addWidget(QLabel(_("Low Latency"), self.grp_nvidia))
        self.lay_nvidia.addWidget(self.combo_latency)
        row_mfr = QHBoxLayout()
        row_mfr.setSpacing(8)
        row_mfr.addWidget(QLabel(_("Max Frame Rate"), self.grp_nvidia))
        self.slider_mfr = QSlider(Qt.Horizontal, self.grp_nvidia)
        self.slider_mfr.setRange(30, 240)
        self.slider_mfr.setValue(144)
        row_mfr.addWidget(self.slider_mfr, 1)
        self.lbl_mfr_val = QLabel("144", self.grp_nvidia)
        self.lbl_mfr_val.setFixedWidth(36)
        self.slider_mfr.valueChanged.connect(lambda v: self.lbl_mfr_val.setText(str(v)))
        row_mfr.addWidget(self.lbl_mfr_val)
        self.lay_nvidia.addLayout(row_mfr)
        self.btn_nvidia = QPushButton(_("Open nvidia-settings"), self.grp_nvidia)
        self.btn_nvidia.setFixedHeight(30)
        try:
            self.btn_nvidia.setIcon(SvgIconHelper.icon("gpu_nvidia", "#76B900", 14))
        except Exception:
            pass
        self.btn_nvidia.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_nvidia.setStyleSheet("QPushButton { background: rgba(118,185,0,0.12); color: #3f6211; border: 1px solid rgba(118,185,0,0.25); border-radius: 8px; padding: 0 12px; font-weight: 600; } QPushButton:hover { background: rgba(118,185,0,0.20); }")
        self.btn_nvidia.clicked.connect(self._open_nvidia_settings)
        self.lay_nvidia.addWidget(self.btn_nvidia)
        pv.addWidget(self.grp_nvidia)
        self.grp_amd, self.lay_amd = group(tab_perf, "AMD", _("Advanced settings (FSR, Anti-Lag, Chill)"))
        self.combo_fsr = QComboBox(self.grp_amd)
        self.combo_fsr.addItems([_("Off"), _("FSR Quality"), _("FSR Balanced"), _("FSR Performance")])
        self.combo_fsr.setFixedHeight(28)
        self.lay_amd.addWidget(QLabel(_("FSR"), self.grp_amd))
        self.lay_amd.addWidget(self.combo_fsr)
        self.chk_freesync = QCheckBox("FreeSync", self.grp_amd)
        self.chk_freesync.setChecked(True)
        self.lay_amd.addWidget(self.chk_freesync)
        self.chk_tearfree = QCheckBox("TearFree", self.grp_amd)
        self.lay_amd.addWidget(self.chk_tearfree)
        self.chk_antilag = QCheckBox(_("Anti-Lag"), self.grp_amd)
        self.lay_amd.addWidget(self.chk_antilag)
        self.chk_chill = QCheckBox(_("Radeon Chill"), self.grp_amd)
        self.lay_amd.addWidget(self.chk_chill)
        self.chk_hdr_amd = QCheckBox(_("HDR Enabled"), self.grp_amd)
        self.lay_amd.addWidget(self.chk_hdr_amd)
        pv.addWidget(self.grp_amd)
        self.grp_intel, self.lay_intel = group(tab_perf, "Intel", _("Advanced settings (XeSS, Adaptive Sync)"))
        self.combo_xess = QComboBox(self.grp_intel)
        self.combo_xess.addItems([_("Off"), _("XeSS Quality"), _("XeSS Balanced"), _("XeSS Performance")])
        self.combo_xess.setFixedHeight(28)
        self.lay_intel.addWidget(QLabel(_("XeSS"), self.grp_intel))
        self.lay_intel.addWidget(self.combo_xess)
        self.chk_vaapi = QCheckBox(_("VA-API Hardware Acceleration"), self.grp_intel)
        self.chk_vaapi.setChecked(True)
        self.lay_intel.addWidget(self.chk_vaapi)
        self.chk_adaptive = QCheckBox(_("Adaptive Sync"), self.grp_intel)
        self.lay_intel.addWidget(self.chk_adaptive)
        self.chk_hdr_intel = QCheckBox(_("HDR Enabled"), self.grp_intel)
        self.lay_intel.addWidget(self.chk_hdr_intel)
        pv.addWidget(self.grp_intel)
        pv.addStretch(1)
        self.tab_widget.addTab(wrap_scroll(tab_perf), _("Performance"))

        # ===== Tab 3: Uygulamalar (hangi GPU ile açılsın) =====
        tab_apps = QWidget()
        tab_apps.setStyleSheet("background: transparent;")
        av = QVBoxLayout(tab_apps)
        av.setContentsMargins(4, 4, 4, 4)
        av.setSpacing(8)
        hdr_apps = QLabel(_("Per-application GPU selection — which driver should the selected application use?"), tab_apps)
        hdr_apps.setWordWrap(True)
        hdr_apps.setStyleSheet("font-size: 11px; color: #94a3b8;")
        av.addWidget(hdr_apps)
        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self.input_app_name = QLineEdit(tab_apps)
        self.input_app_name.setPlaceholderText(_("Application name e.g.: firefox, steam, blender"))
        self.input_app_name.setFixedHeight(30)
        add_row.addWidget(self.input_app_name, 1)
        self.combo_app_gpu = QComboBox(tab_apps)
        self.combo_app_gpu.addItems([_("Automatic"), "NVIDIA", "AMD", "Intel", _("Integrated")])
        self.combo_app_gpu.setFixedHeight(30)
        self.combo_app_gpu.setMinimumWidth(140)
        add_row.addWidget(self.combo_app_gpu)
        self.btn_app_add = QPushButton(_("Add"), tab_apps)
        self.btn_app_add.setFixedHeight(30)
        self.btn_app_add.setIcon(SvgIconHelper.icon("check", "#ffffff", 12))
        self.btn_app_add.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
        self.btn_app_add.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_app_add.clicked.connect(self._app_add)
        add_row.addWidget(self.btn_app_add)
        av.addLayout(add_row)
        self.table_apps = QTableWidget(0, 3, tab_apps)
        self.table_apps.setObjectName("appsTable")
        self.table_apps.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_apps.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table_apps.setShowGrid(False)
        self.table_apps.verticalHeader().setVisible(False)
        self.table_apps.horizontalHeader().setStretchLastSection(True)
        self.table_apps.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.table_apps.setHorizontalHeaderLabels([_("Application"), _("GPU"), _("Operation")])
        self.table_apps.horizontalHeader().setFixedHeight(32)
        self.table_apps.setColumnWidth(0, 240)
        self.table_apps.setColumnWidth(1, 150)
        self.table_apps.setColumnWidth(2, 110)
        av.addWidget(self.table_apps, 1)
        self.lbl_apps_empty = QLabel(_("No application assigned yet. Add one above."), tab_apps)
        self.lbl_apps_empty.setAlignment(Qt.AlignCenter)
        self.lbl_apps_empty.setStyleSheet("color: #94a3b8; padding: 12px; font-size: 11px;")
        av.addWidget(self.lbl_apps_empty)
        av.addStretch(0)
        self.tab_widget.addTab(wrap_scroll(tab_apps), _("Applications"))

        # ===== Tab 4: İşlemler (Güncelleştir | Devre Dışı Bırak/Etkinleştir | Kaldır) =====
        tab_islem = QWidget()
        tab_islem.setStyleSheet("background: transparent;")
        iv_islem = QVBoxLayout(tab_islem)
        iv_islem.setContentsMargins(4, 4, 4, 4)
        iv_islem.setSpacing(10)
        self.grp_gpu_ops, self.lay_gpu_ops = group(tab_islem, _("Driver Operations"), _("Actions for the selected graphics driver"))
        row_ops = QHBoxLayout()
        row_ops.setSpacing(8)
        self.btn_gpu_update = QPushButton(_("Update"), self.grp_gpu_ops)
        self.btn_gpu_update.setFixedHeight(32)
        self.btn_gpu_update.setIcon(SvgIconHelper.icon("download", "#ffffff", 13))
        self.btn_gpu_update.setStyleSheet("QPushButton { background: #f59e0b; color: white; border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: #d97706; }")
        self.btn_gpu_update.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_gpu_update.clicked.connect(self._on_gpu_update)
        row_ops.addWidget(self.btn_gpu_update)
        self.btn_gpu_toggle = QPushButton(_("Disable"), self.grp_gpu_ops)
        self.btn_gpu_toggle.setFixedHeight(32)
        self.btn_gpu_toggle.setIcon(SvgIconHelper.icon("power", "#ffffff", 13))
        self.btn_gpu_toggle.setStyleSheet("QPushButton { background: rgba(100,116,139,0.12); color: #334155; border: 1px solid rgba(100,116,139,0.20); border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: rgba(100,116,139,0.20); }")
        self.btn_gpu_toggle.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_gpu_toggle.clicked.connect(self._on_gpu_toggle)
        self._gpu_enabled = True
        row_ops.addWidget(self.btn_gpu_toggle)
        self.btn_gpu_remove = QPushButton(_("Remove"), self.grp_gpu_ops)
        self.btn_gpu_remove.setFixedHeight(32)
        self.btn_gpu_remove.setIcon(SvgIconHelper.icon("trash", "#ef4444", 13))
        self.btn_gpu_remove.setStyleSheet("QPushButton { background: rgba(239,68,68,0.12); color: #ef4444; border: 1px solid rgba(239,68,68,0.25); border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: rgba(239,68,68,0.20); }")
        self.btn_gpu_remove.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_gpu_remove.clicked.connect(self._on_gpu_remove)
        row_ops.addWidget(self.btn_gpu_remove)
        row_ops.addStretch(1)
        self.lay_gpu_ops.addLayout(row_ops)
        self.lbl_gpu_ops_hint = QLabel(_("Update, disable or removal operations for the selected driver are performed here."), self.grp_gpu_ops)
        self.lbl_gpu_ops_hint.setWordWrap(True)
        self.lbl_gpu_ops_hint.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lay_gpu_ops.addWidget(self.lbl_gpu_ops_hint)
        iv_islem.addWidget(self.grp_gpu_ops)
        iv_islem.addStretch(1)
        self.tab_widget.addTab(wrap_scroll(tab_islem), _("Operations"))

        # Alt bar: Uygula (tüm sekmeler için)
        bar = QHBoxLayout()
        bar.addStretch(1)
        self.btn_apply = QPushButton(_("Apply"), self)
        self.btn_apply.setFixedHeight(32)
        try:
            self.btn_apply.setIcon(SvgIconHelper.icon("check", "#ffffff", 14))
        except Exception:
            pass
        self.btn_apply.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_apply.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 8px; padding: 0 16px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
        self.btn_apply.clicked.connect(self._apply)
        bar.addWidget(self.btn_apply)
        root.addLayout(bar)

        # initial caps
        self._apply_capabilities()
        # bağlantılar: kalite preset vendor'a yansısın, config yükle, uygulamaları yükle
        try:
            self.combo_quality.currentTextChanged.connect(self._sync_quality_to_vendor)
        except Exception:
            pass
        try:
            self._load_initial_config()
        except Exception:
            pass
        try:
            self._refresh_apps_table()
        except Exception:
            pass

    # ------------------------------------------------------------------ Live
    def set_live_info(self, info):
        # seçili sürücü varsa vendor/name'i koru (Grafik Kartları çift tık yönlendirmesi)
        if getattr(self, "_selected_entry", None) is not None:
            # sadece metrikleri güncelle, header seçili sürücüde kalsın
            try:
                color_sel = _vendor_color(self._vendor)
                self.card_util.set_value(f"%{info.utilization:.1f}", int(info.utilization), color_sel)
                temp_color = "#10b981" if info.temperature < 65 else ("#f59e0b" if info.temperature < 80 else "#ef4444")
                self.card_temp.set_value(f"{info.temperature:.1f} °C", int(min(100, info.temperature)), temp_color)
                self.card_vram.set_value(f"{info.vram_used_mb} / {info.vram_total_mb} MB  ({info.vram_percent}%)", int(info.vram_percent), "#8b5cf6")
                self.card_clock.set_value(f"{info.clock_mhz} MHz", int(min(100, info.clock_mhz / 25)), "#06b6d4")
                self.card_power.set_value(f"{info.power_w:.1f} W", int(min(100, info.power_w)), "#f97316")
                self.card_fan.set_value(f"%{info.fan_percent:.0f}", int(info.fan_percent), "#38bdf8")
                self.card_extra.set_value(info.driver_version or "—", 0, "#64748b")
            except Exception:
                pass
            self._apply_capabilities()
            try:
                self._refresh_gpu_props()
            except Exception:
                pass
            return
        self._info = info
        self._vendor = info.vendor if info else GpuVendor.UNKNOWN
        self._gpu_name = info.name if info else ""
        color = _vendor_color(info.vendor) if info else "#38bdf8"
        # header
        try:
            self.lbl_gpu_name.setText(info.name if info else _("Graphics Card"))
            extra = ""
            try:
                extra = info.extra.get('backend','') if info.extra else ''
            except Exception:
                extra = ""
            self.lbl_gpu_driver.setText(f"{info.driver}  •  {info.driver_version}  •  {extra}" if info else "—")
            self.lbl_gpu_extra.setText(f"{info.vram_used_mb}/{info.vram_total_mb} MB  •  {info.clock_mhz} MHz" if info else "")
            icon_name = _vendor_icon_name(info.vendor)
            self.vendor_ic.setPixmap(SvgIconHelper.pixmap(icon_name, color, 36))
        except Exception:
            pass
        # metrics
        try:
            self.card_util.set_value(f"%{info.utilization:.1f}", int(info.utilization), color)
            temp_color = "#10b981" if info.temperature < 65 else ("#f59e0b" if info.temperature < 80 else "#ef4444")
            self.card_temp.set_value(f"{info.temperature:.1f} °C", int(min(100, info.temperature)), temp_color)
            self.card_vram.set_value(f"{info.vram_used_mb} / {info.vram_total_mb} MB  ({info.vram_percent}%)", int(info.vram_percent), "#8b5cf6")
            self.card_clock.set_value(f"{info.clock_mhz} MHz", int(min(100, info.clock_mhz / 25)), "#06b6d4")
            self.card_power.set_value(f"{info.power_w:.1f} W", int(min(100, info.power_w)), "#f97316")
            self.card_fan.set_value(f"%{info.fan_percent:.0f}", int(info.fan_percent), "#38bdf8")
            self.card_extra.set_value(info.driver_version or "—", 0, "#64748b")
        except Exception:
            pass
        try:
            self.header.setStyleSheet(f"QFrame#gpuHeader {{ background: {color}14; border: 1px solid {color}30; border-radius: 12px; }}")
        except Exception:
            pass
        self._apply_capabilities()
        try:
            self._refresh_gpu_props()
        except Exception:
            pass

    # ------------------------------------------------------------------ Capabilities
    def _apply_capabilities(self):
        vendor = getattr(self, "_vendor", GpuVendor.UNKNOWN)
        # Tool probes
        has_nvidia_tools = bool(shutil.which("nvidia-smi") or shutil.which("nvidia-settings"))
        has_xrandr = bool(shutil.which("xrandr"))

        # Vendor specific groups: hide if not matching vendor (or hide for UNKNOWN but show disabled?)
        # Requirement: not supported hidden or disabled. We choose hidden for vendor mismatch.
        try:
            self.grp_nvidia.setVisible(vendor == GpuVendor.NVIDIA)
            self.grp_amd.setVisible(vendor == GpuVendor.AMD)
            self.grp_intel.setVisible(vendor == GpuVendor.INTEL)
        except Exception:
            pass

        # Display: resolution combo enabled only if xrandr or vendor known; otherwise disabled with tooltip
        supports_display = (vendor != GpuVendor.UNKNOWN) or has_xrandr
        for w in (self.combo_res, self.chk_vsync, self.chk_compositor):
            try:
                w.setEnabled(supports_display)
                if not supports_display:
                    w.setToolTip(_("This feature is not supported on the current system."))
                else:
                    w.setToolTip("")
            except Exception:
                pass
        # Power: discrete GPUs only
        supports_power = vendor in (GpuVendor.NVIDIA, GpuVendor.AMD)
        for w in (self.combo_power, self.slider_power):
            try:
                w.setEnabled(supports_power)
                if not supports_power:
                    w.setToolTip(_("Power limit is only supported on external NVIDIA/AMD GPUs."))
                else:
                    w.setToolTip("")
            except Exception:
                pass
        try:
            self.lbl_power_title.setEnabled(supports_power)
            self.lbl_power_val.setEnabled(supports_power)
            if not supports_power:
                self.grp_power.setToolTip(_("Power settings are not supported on this system."))
                # Keep group visible but dim controls; alternatively hide slider row
            else:
                self.grp_power.setToolTip("")
        except Exception:
            pass

        # Cooling
        supports_fan = vendor in (GpuVendor.NVIDIA, GpuVendor.AMD)  # Intel iGPU no fan
        for w in (self.combo_fan,):
            try:
                w.setEnabled(supports_fan)
                if not supports_fan:
                    w.setToolTip(_("Fan control is not supported on this GPU."))
                else:
                    w.setToolTip("")
            except Exception:
                pass

        # NVIDIA button enabled only if tools exist
        try:
            en = (vendor == GpuVendor.NVIDIA) and has_nvidia_tools
            self.btn_nvidia.setEnabled(en if vendor == GpuVendor.NVIDIA else True)
            if vendor == GpuVendor.NVIDIA and not has_nvidia_tools:
                self.btn_nvidia.setToolTip(_("nvidia-settings not found."))
            else:
                self.btn_nvidia.setToolTip("")
        except Exception:
            pass

        # Opacity for disabled groups hint via stylesheet handled in update_theme; also set property
        for grp, enabled in [
            (self.grp_display, supports_display),
            (self.grp_power, supports_power),
            (self.grp_cool, supports_fan),
        ]:
            try:
                # Keep visible but dim if disabled; requirement says disabled is ok
                grp.setEnabled(True)  # don't disable entire frame to keep text readable; controls already disabled
            except Exception:
                pass

    # ------------------------------------------------------------------ Actions
    def _open_nvidia_settings(self):
        import subprocess
        for cmd in [["nvidia-settings"], ["xrandr", "--query"]]:
            if shutil.which(cmd[0]):
                try:
                    subprocess.Popen(cmd)
                    return
                except Exception:
                    pass

    def _on_gpu_update(self):
        pkg = ""
        name = ""
        try:
            if self._selected_entry is not None:
                pkg = getattr(self._selected_entry, "package", "") or ""
                name = getattr(self._selected_entry, "name", "") or ""
            if not pkg:
                # fallback live info
                pkg = getattr(self._info, "driver", "") if self._info else ""
        except Exception:
            pass
        self.gpu_update_requested.emit(pkg or "", name or "")

    def _on_gpu_toggle(self):
        pkg = ""; name = ""
        try:
            if self._selected_entry is not None:
                pkg = getattr(self._selected_entry, "package", "") or ""
                name = getattr(self._selected_entry, "name", "") or ""
        except Exception:
            pass
        # toggle enabled/disabled state locally and emit
        self._gpu_enabled = not getattr(self, "_gpu_enabled", True)
        try:
            self.btn_gpu_toggle.setText(_("Enable") if not self._gpu_enabled else _("Disable"))
            self.btn_gpu_toggle.setIcon(SvgIconHelper.icon("power", "#10b981" if not self._gpu_enabled else "#ffffff", 13))
        except Exception:
            pass
        self.gpu_toggle_requested.emit(pkg or "", name or "", self._gpu_enabled)

    def _on_gpu_remove(self):
        pkg = ""; name = ""
        try:
            if self._selected_entry is not None:
                pkg = getattr(self._selected_entry, "package", "") or ""
                name = getattr(self._selected_entry, "name", "") or ""
        except Exception:
            pass
        self.gpu_remove_requested.emit(pkg or "", name or "")

    # ---------- Uygulamalar: GPU ataması ----------
    def _load_apps(self) -> dict:
        try:
            from src.vitre_shell.core.config import config
            return dict(config.get("gpu.app_assignments", {}) or {})
        except Exception:
            return {}

    def _save_apps(self, mapping: dict):
        try:
            from src.vitre_shell.core.config import config
            config.set("gpu.app_assignments", mapping, auto_save=True)
        except Exception:
            pass

    def _refresh_apps_table(self):
        mapping = self._load_apps()
        self.table_apps.setRowCount(0)
        if not mapping:
            self.table_apps.hide()
            self.lbl_apps_empty.show()
            return
        self.lbl_apps_empty.hide()
        self.table_apps.show()
        self.table_apps.setRowCount(len(mapping))
        for row, (app, gpu) in enumerate(sorted(mapping.items())):
            it0 = QTableWidgetItem(app)
            self.table_apps.setItem(row, 0, it0)
            # GPU selector combo per row
            cell = self.table_apps.cellWidget(row, 1)  # may exist
            combo = QComboBox(self.table_apps)
            combo.addItems([_("Automatic"), "NVIDIA", "AMD", "Intel", _("Integrated")])
            # select current
            cur = str(gpu)
            # normalize display
            idx_map = {"nvidia":"NVIDIA","amd":"AMD","intel":"Intel","auto":_("Automatic"),"integrated":_("Integrated"),"entegre":_("Integrated")}
            disp = idx_map.get(cur.lower(), cur)
            idx = combo.findText(disp)
            if idx >= 0: combo.setCurrentIndex(idx)
            else: combo.setCurrentText(cur)
            try:
                combo.setStyleSheet(self._combo_qss(self.theme) if getattr(self, "theme", None) else "")
            except Exception:
                pass
            def _on_gpu_changed(_, r=row, app_name=app, cb=combo):
                try:
                    val = cb.currentText()
                    # normalize back to storage key
                    rev = {_("Automatic"):"auto", _("Integrated"):"integrated", "NVIDIA":"nvidia", "AMD":"amd", "Intel":"intel"}
                    key = rev.get(val, val.lower())
                    mp = self._load_apps()
                    mp[app_name] = key
                    self._save_apps(mp)
                except Exception:
                    pass
            combo.currentTextChanged.connect(_on_gpu_changed)
            self.table_apps.setCellWidget(row, 1, combo)
            btn = QPushButton(_("Remove"), self.table_apps)
            btn.setFixedHeight(26)
            btn.setMinimumWidth(64)
            btn.setStyleSheet("QPushButton { background: rgba(239,68,68,0.10); color: #ef4444; border: 1px solid rgba(239,68,68,0.20); border-radius: 7px; padding: 0 10px; font-size: 11px; font-weight: 600; } QPushButton:hover { background: rgba(239,68,68,0.18); }")
            from src.vitre_shell.services.cursor_service import cursor_service as _cs
            btn.setCursor(_cs.cursor(Qt.PointingHandCursor))
            def _remove(r2=row, app_name=app):
                try:
                    mp = self._load_apps()
                    mp.pop(app_name, None)
                    self._save_apps(mp)
                    self._refresh_apps_table()
                except Exception:
                    pass
            btn.clicked.connect(_remove)
            cell_w = QWidget(self.table_apps)
            hl = QHBoxLayout(cell_w); hl.setContentsMargins(6,4,6,4); hl.setSpacing(6); hl.addWidget(btn); hl.addStretch(1)
            self.table_apps.setCellWidget(row, 2, cell_w)
            self.table_apps.setRowHeight(row, 38)

    def _app_add(self):
        name = self.input_app_name.text().strip()
        gpu = self.combo_app_gpu.currentText().strip()
        if not name:
            return
        # normalize gpu storage
        rev = {_("Automatic"):"auto", _("Integrated"):"integrated", "NVIDIA":"nvidia", "AMD":"amd", "Intel":"intel"}
        key = rev.get(gpu, gpu.lower())
        mp = self._load_apps()
        mp[name] = key
        self._save_apps(mp)
        self.input_app_name.clear()
        self._refresh_apps_table()

    def _sync_quality_to_vendor(self, preset: str):
        # Kalite/Dengeli/Performans presetini vendor upscaling'e yansıt
        low = preset.lower() if isinstance(preset, str) else ""
        mapping = {
            "kalite": 1, "quality":1,
            "dengeli":2, "balanced":2,
            "performans":3, "performance":3,
            "ultra performans":4, "ultra performance":4
        }
        idx = mapping.get(low, 1)
        try:
            if hasattr(self, "combo_dlss"):
                # 0 Kapalı, 1 Kalite,2 Dengeli,3 Performans,4 Ultra
                self.combo_dlss.setCurrentIndex(idx if idx<=4 else 1)
        except Exception:
            pass
        try:
            if hasattr(self, "combo_fsr"):
                # 0 Kapalı,1 Kalite,2 Dengeli,3 Performans
                self.combo_fsr.setCurrentIndex(min(idx,3))
        except Exception:
            pass
        try:
            if hasattr(self, "combo_xess"):
                self.combo_xess.setCurrentIndex(min(idx,3))
        except Exception:
            pass

    def _load_initial_config(self):
        try:
            from src.vitre_shell.core.config import config
            try:
                v = config.get("gpu.hdr", False)
                if hasattr(self, "chk_hdr"): self.chk_hdr.setChecked(bool(v))
                if hasattr(self, "chk_hdr_nvidia"): self.chk_hdr_nvidia.setChecked(bool(v))
                if hasattr(self, "chk_hdr_amd"): self.chk_hdr_amd.setChecked(bool(v))
                if hasattr(self, "chk_hdr_intel"): self.chk_hdr_intel.setChecked(bool(v))
            except: pass
            try:
                v = config.get("gpu.sharpness", 50)
                if hasattr(self, "slider_sharpness"): self.slider_sharpness.setValue(int(v))
            except: pass
            try:
                v = config.get("gpu.quality_preset", "")
                if v and hasattr(self, "combo_quality"):
                    idx = self.combo_quality.findText(str(v))
                    if idx >= 0: self.combo_quality.setCurrentIndex(idx)
            except: pass
        except Exception:
            pass

    def _apply(self):
        try:
            from src.vitre_shell.core.config import config
            config.set("gpu.power_profile", self.combo_power.currentText(), auto_save=True)
            config.set("gpu.fan_mode", self.combo_fan.currentText(), auto_save=True)
            config.set("gpu.quality_preset", self.combo_quality.currentText(), auto_save=True)
            # görüntü
            try: config.set("gpu.hdr", self.chk_hdr.isChecked(), auto_save=True)
            except: pass
            try: config.set("gpu.color_profile", self.combo_color_profile.currentText(), auto_save=True)
            except: pass
            try: config.set("gpu.sharpness", int(self.slider_sharpness.value()), auto_save=True)
            except: pass
            try: config.set("gpu.vsync", self.chk_vsync.isChecked(), auto_save=True)
            except: pass
            # nvidia gelişmiş
            try: config.set("gpu.nvidia.dlss", self.combo_dlss.currentText(), auto_save=True)
            except: pass
            try: config.set("gpu.nvidia.gsync", self.chk_gflex.isChecked(), auto_save=True)
            except: pass
            try: config.set("gpu.nvidia.hdr", self.chk_hdr_nvidia.isChecked(), auto_save=True)
            except: pass
            try: config.set("gpu.nvidia.latency", self.combo_latency.currentText(), auto_save=True)
            except: pass
            try: config.set("gpu.nvidia.mfr", int(self.slider_mfr.value()), auto_save=True)
            except: pass
            # amd
            try: config.set("gpu.amd.fsr", self.combo_fsr.currentText(), auto_save=True)
            except: pass
            try: config.set("gpu.amd.freesync", self.chk_freesync.isChecked(), auto_save=True)
            except: pass
            try: config.set("gpu.amd.antilag", self.chk_antilag.isChecked(), auto_save=True)
            except: pass
            try: config.set("gpu.amd.chill", self.chk_chill.isChecked(), auto_save=True)
            except: pass
            # intel
            try: config.set("gpu.intel.xess", self.combo_xess.currentText(), auto_save=True)
            except: pass
            try: config.set("gpu.intel.vaapi", self.chk_vaapi.isChecked(), auto_save=True)
            except: pass
        except Exception:
            pass
        # Visual feedback
        try:
            orig = self.btn_apply.text()
            self.btn_apply.setText(_("Saved ✓"))
            from PySide6.QtCore import QTimer
            QTimer.singleShot(1200, lambda: self.btn_apply.setText(_("Apply")))
        except Exception:
            pass

    # ------------------------------------------------------------------ Theme / i18n
    def _combo_qss(self, theme) -> str:
        if not theme:
            return ""
        is_light = getattr(theme, "mode", "dark") == "light"
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.12)"
        menu_bg = getattr(theme, "menu_bg", "#ffffff" if is_light else "rgba(18,22,34,0.96)")
        return f"""
            QComboBox {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 4px 8px 4px 10px;
                color: {theme.text};
                min-height: 22px;
            }}
            QComboBox:hover {{ border-color: rgba(56,189,248,0.35); }}
            QComboBox:focus {{ border-color: #38bdf8; }}
            QComboBox::drop-down {{ border: none; width: 22px; }}
            QComboBox::down-arrow {{ width: 10px; height: 10px; }}
            QComboBox QAbstractItemView {{
                background: {menu_bg};
                border: 1px solid {border};
                border-radius: 8px;
                selection-background-color: #38bdf8;
                selection-color: white;
                outline: none;
                padding: 4px;
            }}
            QComboBox QAbstractItemView::item {{
                min-height: 26px;
                padding: 4px 8px;
                border-radius: 6px;
                color: {theme.text};
            }}
            QComboBox QAbstractItemView::item:selected {{
                background: #38bdf8;
                color: white;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background: {"rgba(0,0,0,0.06)" if is_light else "rgba(255,255,255,0.08)"};
            }}
        """

    def update_theme(self, theme):
        self.theme = theme
        if not theme:
            return
        mode = getattr(theme, "mode", "dark")
        is_light = (mode == "light")
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.10)"
        for f in getattr(self, "_group_frames", []):
            try:
                f.setStyleSheet(f"QFrame#groupCard {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}")
                for lbl in f.findChildren(QLabel):
                    if lbl.property("groupTitle"):
                        lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {theme.text};")
                    elif lbl.property("groupDesc"):
                        lbl.setStyleSheet(f"font-size: 11px; color: {theme.text_secondary};")
            except Exception:
                pass
        self.lbl_top_title.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {theme.text};")
        self.lbl_live_hint.setStyleSheet(f"font-size: 11px; color: {theme.text_muted};")
        self.lbl_gpu_name.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {theme.text};")
        self.lbl_gpu_driver.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        self.lbl_gpu_extra.setStyleSheet(f"font-size: 11px; color: {theme.text_muted};")
        # Özellikler tablosu key/val renkleri
        try:
            for lk, lv in getattr(self, "_gpu_prop_rows", []):
                lk.setStyleSheet(f"color: {theme.text_muted}; font-size: 11.5px;")
                lv.setStyleSheet(f"font-size: 11.5px; color: {theme.text};")
        except Exception:
            pass
        self.lbl_live_badge.setStyleSheet("background: rgba(16,185,129,0.12); color: #10b981; border: 1px solid rgba(16,185,129,0.25); border-radius: 999px; padding: 1px 8px; font-size: 10px; font-weight: 700;")
        for c in getattr(self, "_metric_frames", []):
            try:
                c.update_theme(theme)
            except Exception:
                pass
        if getattr(self, "_info", None) is None:
            try:
                self.header.setStyleSheet(f"QFrame#gpuHeader {{ background: {bg}; border: 1px solid {border}; border-radius: 12px; }}")
            except Exception:
                pass
        # Sekmeler — beyaz çizgi tamamen kaldırıldı, sekme altı mesafe arttırıldı
        try:
            is_light = getattr(theme, "mode", "dark") == "light"
            tab_bg = "rgba(255,255,255,0.06)" if not is_light else "rgba(255,255,255,0.72)"
            tab_border = "rgba(255,255,255,0.10)" if not is_light else "rgba(0,0,0,0.08)"
            self.tab_widget.setStyleSheet(f'''
                QTabWidget::pane {{ border: none; background: transparent; margin-top: 8px; padding-top: 2px; top: 0px; }}
                QTabBar {{ qproperty-drawBase: 0; border: none; background: transparent; }}
                QTabBar::tab {{ background: transparent; color: {theme.text_secondary}; padding: 6px 14px; border: 1px solid transparent; border-bottom: none; border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 4px; margin-bottom: 0px; }}
                QTabBar::tab:selected {{ background: {tab_bg}; color: {theme.text}; border-color: {tab_border}; font-weight: 600; }}
                QTabBar::tab:hover {{ background: {"rgba(0,0,0,0.04)" if is_light else "rgba(255,255,255,0.08)"}; color: {theme.text}; }}
                QTabBar::scroller {{ width: 0px; }}
            ''')
        except Exception:
            pass
        try:
            is_light = getattr(theme, "mode", "dark") == "light"
            bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
            border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.12)"
            if hasattr(self, "input_app_name"):
                self.input_app_name.setStyleSheet(f"QLineEdit {{ background: {bg}; border: 1px solid {border}; border-radius: 8px; padding: 0 10px; color: {theme.text}; }} QLineEdit:focus {{ border-color: #38bdf8; }}")
            if hasattr(self, "table_apps"):
                hdr_bg = "rgba(0,0,0,0.04)" if is_light else "rgba(255,255,255,0.04)"
                self.table_apps.setStyleSheet(f'''
                    QTableWidget#appsTable {{ background: transparent; border: 1px solid {border}; border-radius: 12px; }}
                    QHeaderView::section {{ background: {hdr_bg}; color: {theme.text_secondary}; font-weight: 600; font-size: 11px; border: none; border-bottom: 1px solid {border}; padding: 6px 10px; }}
                    QTableWidget::item {{ padding: 6px 10px; border-bottom: 1px solid {border}; color: {theme.text}; }}
                    QTableWidget::item:selected {{ background: rgba(56,189,248,0.12); color: {theme.text}; }}
                ''')
        except Exception:
            pass
        # SelectBox (QComboBox) düzeltmesi — siyah bozuk popup yerine tema uyumlu cam popup
        cq = self._combo_qss(theme)
        for cb_name in ["combo_res","combo_power","combo_fan","combo_quality","combo_dlss","combo_fsr","combo_xess","combo_hdr","combo_color_profile","combo_app_gpu","combo_latency","combo_color_profile"]:
            try:
                cb = getattr(self, cb_name, None)
                if cb is not None:
                    cb.setStyleSheet(cq)
            except Exception:
                pass
        # uygulamalar tablosundaki dinamik combo'lar
        try:
            for cb in self.findChildren(QComboBox):
                # zaten tek tek yapıldı ama kalanlar için de uygula (ör. tablo içi)
                if not cb.styleSheet() or "QComboBox QAbstractItemView" not in cb.styleSheet():
                    cb.setStyleSheet(cq)
        except Exception:
            pass
        # uygulamalar tablosunu yenile (tema sonrası görünüm)
        try:
            self._refresh_apps_table()
        except Exception:
            pass

    def retranslate_ui(self):
        self.btn_back.setText(_("Back"))
        self.lbl_top_title.setText(_("Graphics Settings"))
        self.lbl_live_badge.setText(_("Live"))
        self.lbl_live_hint.setText(_("Live data refreshes every second"))
        try:
            self.tab_widget.setTabText(0, _("General"))
            self.tab_widget.setTabText(1, _("Properties"))
            self.tab_widget.setTabText(2, _("Display"))
            self.tab_widget.setTabText(3, _("Performance"))
            self.tab_widget.setTabText(4, _("Applications"))
            self.tab_widget.setTabText(5, _("Operations"))
        except Exception:
            pass
        self.lbl_gpu_name.setText(_("Graphics Card"))
        # metric titles
        try:
            self.card_util.lbl_title.setText(_("Usage"))
            self.card_temp.lbl_title.setText(_("Temperature"))
            self.card_vram.lbl_title.setText("VRAM")
            self.card_clock.lbl_title.setText(_("Frequency"))
            self.card_power.lbl_title.setText(_("Power"))
            self.card_fan.lbl_title.setText(_("Fan"))
            self.card_extra.lbl_title.setText(_("Driver"))
        except Exception:
            pass
        # group titles
        titles = [
            (_("Display & Resolution"), _("Connected monitors and refresh rate")),
            (_("Performance & Power"), _("Power profile and clock speed limit")),
            (_("Cooling"), _("Fan curve and temperature target (if supported by driver)")),
        ]
        for idx, (t, d) in enumerate(titles):
            try:
                self._group_titles[idx].setText(t)
                self._group_descs[idx].setText(d)
            except Exception:
                pass
        try:
            self.chk_vsync.setText(_("V-Sync enabled"))
            self.chk_compositor.setText(_("Compositor shadow/blur enabled"))
            self.lbl_power_title.setText(_("Power Limit"))
            self.lbl_fan_hint.setText(_("Note: nvidia-settings / CoreCtrl may be required for fan control."))
            self.btn_nvidia.setText(_("Open nvidia-settings"))
            self.chk_gflex.setText(_("G-Sync / FreeSync Compatible"))
            self.chk_vaapi.setText(_("VA-API Hardware Acceleration"))
            self.btn_apply.setText(_("Apply"))
        except Exception:
            pass
        # re-evaluate tooltips that contain translated text
        try:
            self._apply_capabilities()
        except Exception:
            pass
