# -*- coding: utf-8 -*-
"""
Vitre Drivers - GPU Settings Window (standalone management window)
Separate window opened from GpuView -> vendor-specific tunables.
Features: resolution/refresh, power profile, fan curve hint, compositor toggles,
and raw xrandr / nvidia-settings shortcuts. Glass frosted window similar to sysman.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QSlider, QComboBox, QCheckBox, QScrollArea
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QRect
from PySide6.QtGui import QPainter, QColor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur
from src.vitre_shell.services.cursor_service import cursor_service
from ..backend.gpu_info import GpuVendor


class GpuSettingsContent(QWidget):
    closed = Signal()

    def __init__(self, vendor: GpuVendor = GpuVendor.UNKNOWN, gpu_name: str = "", theme=None, parent=None):
        super().__init__(parent)
        self.vendor = vendor
        self.gpu_name = gpu_name
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.update_theme(theme)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # Header strip
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        self.ic = QLabel(self)
        self.ic.setFixedSize(28, 28)
        self._refresh_vendor_icon()
        hdr.addWidget(self.ic)
        self.lbl_title = QLabel(_("Graphics Settings"), self)
        self.lbl_title.setStyleSheet("font-size: 14px; font-weight: 800;")
        hdr.addWidget(self.lbl_title, 1)
        self.lbl_vendor = QLabel(self.gpu_name or str(self.vendor.value), self)
        self.lbl_vendor.setStyleSheet("font-size: 11px; color: #94a3b8;")
        hdr.addWidget(self.lbl_vendor)
        root.addLayout(hdr)

        # Scroll area for settings groups
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        inner = QWidget(scroll)
        inner.setStyleSheet("background: transparent;")
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)

        # Group factory
        def group(title, desc=""):
            f = QFrame(inner)
            f.setObjectName("groupCard")
            lay = QVBoxLayout(f)
            lay.setContentsMargins(12, 10, 12, 10)
            lay.setSpacing(8)
            t = QLabel(title, f)
            t.setStyleSheet("font-size: 12.5px; font-weight: 700;")
            t.setProperty("groupTitle", True)
            lay.addWidget(t)
            if desc:
                d = QLabel(desc, f)
                d.setWordWrap(True)
                d.setStyleSheet("font-size: 11px; color: #94a3b8;")
                d.setProperty("groupDesc", True)
                lay.addWidget(d)
            return f, lay

        # 1. Display
        g1, l1 = group(_("Display & Resolution"), _("Connected monitors and refresh rate"))
        self.combo_res = QComboBox(g1)
        self.combo_res.addItems(["1920×1080 @ 60Hz", "2560×1440 @ 144Hz", "3840×2160 @ 60Hz", _("Automatic")])
        self.combo_res.setFixedHeight(30)
        l1.addWidget(self.combo_res)
        self.chk_vsync = QCheckBox(_("V-Sync enabled"), g1)
        l1.addWidget(self.chk_vsync)
        self.chk_compositor = QCheckBox(_("Compositor shadow/blur enabled"), g1)
        self.chk_compositor.setChecked(True)
        l1.addWidget(self.chk_compositor)
        v.addWidget(g1)

        # 2. Performance / Power
        g2, l2 = group(_("Performance & Power"), _("Power profile and clock speed limit"))
        self.combo_power = QComboBox(g2)
        self.combo_power.addItems([_("Balanced"), _("Performance"), _("Power Saving"), _("Maximum Performance")])
        self.combo_power.setFixedHeight(30)
        l2.addWidget(self.combo_power)

        row = QHBoxLayout()
        row.setSpacing(8)
        lbl = QLabel(_("Power Limit"), g2)
        lbl.setFixedWidth(90)
        row.addWidget(lbl)
        self.slider_power = QSlider(Qt.Horizontal, g2)
        self.slider_power.setRange(50, 100)
        self.slider_power.setValue(100)
        row.addWidget(self.slider_power, 1)
        self.lbl_power_val = QLabel("%100", g2)
        self.lbl_power_val.setFixedWidth(44)
        self.slider_power.valueChanged.connect(lambda v: self.lbl_power_val.setText(f"%{v}"))
        row.addWidget(self.lbl_power_val)
        l2.addLayout(row)
        v.addWidget(g2)

        # 3. Fan / Sıcaklık (only hint, real control needs driver)
        g3, l3 = group(_("Cooling"), _("Fan curve and temperature target (if supported by driver)"))
        self.combo_fan = QComboBox(g3)
        self.combo_fan.addItems([_("Automatic"), _("Silent"), _("Aggressive"), _("Manual")])
        self.combo_fan.setFixedHeight(30)
        l3.addWidget(self.combo_fan)
        self.lbl_fan_hint = QLabel(_("Note: nvidia-settings / CoreCtrl may be required for fan control."), g3)
        self.lbl_fan_hint.setWordWrap(True)
        self.lbl_fan_hint.setStyleSheet("font-size: 11px; color: #94a3b8;")
        l3.addWidget(self.lbl_fan_hint)
        v.addWidget(g3)

        # 4. Vendor specific
        if self.vendor == GpuVendor.NVIDIA:
            g4, l4 = group("NVIDIA", _("Custom settings"))
            self.chk_gflex = QCheckBox(_("G-Sync / FreeSync Compatible"), g4)
            l4.addWidget(self.chk_gflex)
            self.btn_nvidia = QPushButton(_("Open nvidia-settings"), g4)
            self.btn_nvidia.setFixedHeight(30)
            self.btn_nvidia.setIcon(SvgIconHelper.icon("gpu_nvidia", "#76B900", 14))
            self.btn_nvidia.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            self.btn_nvidia.setStyleSheet("QPushButton { background: rgba(118,185,0,0.12); color: #3f6211; border: 1px solid rgba(118,185,0,0.25); border-radius: 8px; padding: 0 12px; font-weight: 600; } QPushButton:hover { background: rgba(118,185,0,0.20); }")
            self.btn_nvidia.clicked.connect(self._open_nvidia_settings)
            l4.addWidget(self.btn_nvidia)
            v.addWidget(g4)
        elif self.vendor == GpuVendor.AMD:
            g4, l4 = group("AMD", _("Custom settings"))
            self.chk_freesync = QCheckBox("FreeSync", g4)
            self.chk_freesync.setChecked(True)
            l4.addWidget(self.chk_freesync)
            self.chk_tearfree = QCheckBox("TearFree", g4)
            l4.addWidget(self.chk_tearfree)
            v.addWidget(g4)
        elif self.vendor == GpuVendor.INTEL:
            g4, l4 = group("Intel", _("Custom settings"))
            self.chk_vaapi = QCheckBox(_("VA-API Hardware Acceleration"), g4)
            self.chk_vaapi.setChecked(True)
            l4.addWidget(self.chk_vaapi)
            v.addWidget(g4)

        v.addStretch(1)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        # Bottom bar
        bar = QHBoxLayout()
        bar.addStretch(1)
        self.btn_close = QPushButton(_("Close"), self)
        self.btn_close.setFixedHeight(32)
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("QPushButton { background: rgba(100,116,139,0.12); color: #334155; border: 1px solid rgba(100,116,139,0.20); border-radius: 8px; padding: 0 16px; font-weight: 600; } QPushButton:hover { background: rgba(100,116,139,0.20); }")
        self.btn_close.clicked.connect(lambda: self.closed.emit())
        bar.addWidget(self.btn_close)

        self.btn_apply = QPushButton(_("Apply"), self)
        self.btn_apply.setFixedHeight(32)
        self.btn_apply.setIcon(SvgIconHelper.icon("check", "#ffffff", 14))
        self.btn_apply.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_apply.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 8px; padding: 0 16px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
        self.btn_apply.clicked.connect(self._apply)
        bar.addWidget(self.btn_apply)
        root.addLayout(bar)

        self._group_frames = [g1, g2, g3]

    def _refresh_vendor_icon(self):
        name = "gpu"
        color = "#38bdf8"
        if self.vendor == GpuVendor.NVIDIA:
            name = "gpu_nvidia"; color = "#76B900"
        elif self.vendor == GpuVendor.INTEL:
            name = "gpu_intel"; color = "#0071C5"
        elif self.vendor == GpuVendor.AMD:
            name = "gpu_amd"; color = "#ED1C24"
        try:
            self.ic.setPixmap(SvgIconHelper.pixmap(name, color, 22))
        except Exception:
            pass

    def _open_nvidia_settings(self):
        import shutil, subprocess
        for cmd in [["nvidia-settings"], ["xrandr", "--query"]]:
            if shutil.which(cmd[0]):
                try:
                    subprocess.Popen(cmd)
                    return
                except Exception:
                    pass

    def _apply(self):
        # Persist to config stub
        try:
            from src.vitre_shell.core.config import config
            config.set("gpu.power_profile", self.combo_power.currentText(), auto_save=True)
            config.set("gpu.fan_mode", self.combo_fan.currentText(), auto_save=True)
        except Exception:
            pass
        self.closed.emit()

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
        self.lbl_title.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {theme.text};")
        self.lbl_vendor.setStyleSheet(f"font-size: 11px; color: {theme.text_secondary};")
        self._refresh_vendor_icon()

    def retranslate_ui(self):
        self.lbl_title.setText(_("Graphics Settings"))
        self.btn_close.setText(_("Close"))
        self.btn_apply.setText(_("Apply"))
        if hasattr(self, "chk_gflex"):
            self.chk_gflex.setText(_("G-Sync / FreeSync Compatible"))
        if hasattr(self, "btn_nvidia"):
            self.btn_nvidia.setText(_("Open nvidia-settings"))
        if hasattr(self, "chk_vaapi"):
            self.chk_vaapi.setText(_("VA-API Hardware Acceleration"))


class GpuSettingsWindow(QFrame):
    """Frosted glass standalone window hosting GpuSettingsContent."""
    def __init__(self, vendor: GpuVendor = GpuVendor.UNKNOWN, gpu_name: str = "", theme=None, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMinimumSize(520, 560)
        self.resize(560, 640)
        self.theme = theme
        self._is_max = False
        self._normal_geo = QRect()

        # Titlebar
        from PySide6.QtWidgets import QVBoxLayout
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Simple titlebar
        self.titlebar = QFrame(self)
        self.titlebar.setFixedHeight(48)
        self.titlebar.setStyleSheet("background: transparent; border-bottom: 1px solid rgba(255, 255, 255, 0.08);")
        tl = QHBoxLayout(self.titlebar)
        tl.setContentsMargins(12, 0, 8, 0)
        tl.setSpacing(8)
        self.title_ic = QLabel(self.titlebar)
        self.title_ic.setFixedSize(18, 18)
        try:
            col = "#38bdf8"
            name = "gpu"
            if vendor == GpuVendor.NVIDIA: name = "gpu_nvidia"; col = "#76B900"
            elif vendor == GpuVendor.INTEL: name = "gpu_intel"; col = "#0071C5"
            elif vendor == GpuVendor.AMD: name = "gpu_amd"; col = "#ED1C24"
            self.title_ic.setPixmap(SvgIconHelper.pixmap(name, col, 16))
        except Exception:
            pass
        tl.addWidget(self.title_ic)
        self.title_lbl = QLabel(_("Graphics Settings"), self.titlebar)
        self.title_lbl.setStyleSheet("font-weight: 700; font-size: 13px;")
        tl.addWidget(self.title_lbl)
        tl.addStretch(1)

        btn_ctrl_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.18);
            }
        """
        btn_close_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.88);
            }
        """

        for icon_name, tip, cb in [
            ("window_minimize", _("Minimize"), self.showMinimized),
            ("window_maximize", _("Maximize"), self._toggle_max),
            ("window_close", _("Close"), self.close),
        ]:
            btn = QPushButton(self.titlebar)
            btn.setFixedSize(28, 28)
            btn.setIcon(SvgIconHelper.icon(icon_name, "#ffffff", 12))
            btn.setIconSize(QSize(12, 12))
            btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn.setToolTip(tip)
            btn.setStyleSheet(btn_close_style if icon_name == "window_close" else btn_ctrl_style)
            btn.clicked.connect(cb)
            tl.addWidget(btn, 0, Qt.AlignVCenter)
            if icon_name == "window_maximize":
                self.btn_max = btn
        outer.addWidget(self.titlebar)

        self.content = GpuSettingsContent(vendor=vendor, gpu_name=gpu_name, theme=theme, parent=self)
        self.content.closed.connect(self.close)
        outer.addWidget(self.content, 1)
        self._drag_pos = None

    def _toggle_max(self):
        if self._is_max:
            self.showNormal()
            if not self._normal_geo.isNull():
                self.setGeometry(self._normal_geo)
            self._is_max = False
        else:
            self._normal_geo = self.geometry()
            self.showMaximized()
            self._is_max = True

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.titlebar.geometry().contains(e.pos()):
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.move(self.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        super().mouseReleaseEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        SharedBlurProvider.paint_frosted_glass(p, self.rect(), self.mapToGlobal(QPoint(0, 0)), QColor(15, 23, 42, 230), QColor(56, 189, 248, 80) if not self._is_max else QColor(0,0,0,0), 0 if self._is_max else 12, True)
        p.end()

    def showEvent(self, e):
        super().showEvent(e)
        enable_window_blur(self, "vitre-drivers-gpu")

    def update_theme(self, theme):
        self.theme = theme
        self.content.update_theme(theme)

    def retranslate_ui(self):
        self.title_lbl.setText(_("Graphics Settings"))
        self.content.retranslate_ui()
