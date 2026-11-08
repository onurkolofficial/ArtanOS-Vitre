# -*- coding: utf-8 -*-
"""
Vitre Drivers - GPU Settings Window
Fine-grained graphics controller window derived from VitreWindow.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget, QScrollArea, QFrame
from PySide6.QtCore import Qt, Signal

from src.vitre_ui import (
    VitreWindow,
    VitreLayout,
    VitreText,
    VitreLabel,
    VitreButton,
    VitreCard,
    VitreSelectBox,
    VitreSwitch,
    VitreSlider,
    apply_vitre_scrollbar_style,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.core.gpu_info import GpuVendor


class GpuSettingsWindow(VitreWindow):
    """
    Dedicated GPU tuning window based on standard VitreWindow surface.
    """
    def __init__(self, vendor: GpuVendor = GpuVendor.UNKNOWN, gpu_name: str = "", theme=None, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Graphics Settings"),
            icon="settings",
            width=580,
            height=640,
            resizable=True,
            parent=parent,
        )
        self.theme = theme
        self.vendor = vendor
        self.gpu_name = gpu_name

        self._init_content()

    def _init_content(self):
        container = QWidget(self)
        container.setAttribute(Qt.WA_TranslucentBackground, True)
        root = VitreLayout.vertical(parent=container, spacing=12, margins=(16, 16, 16, 16))

        # Top Device Banner
        top_card = VitreCard(parent=container)
        t_lay = VitreLayout.horizontal(parent=top_card, spacing=14, margins=(14, 12, 14, 12))

        vendor_icon = "gpu_nvidia" if self.vendor == GpuVendor.NVIDIA else ("gpu_amd" if self.vendor == GpuVendor.AMD else "gpu_intel")
        vendor_col = "#10b981" if self.vendor == GpuVendor.NVIDIA else ("#ef4444" if self.vendor == GpuVendor.AMD else "#38bdf8")

        ic = VitreLabel(parent=top_card)
        ic.setFixedSize(36, 36)
        ic.setPixmap(SvgIconHelper.pixmap(vendor_icon, vendor_col, 26))
        t_lay.addWidget(ic)

        v_box = VitreLayout.vertical(spacing=2)
        lbl_name = VitreText(self.gpu_name or _("Primary Graphics Adapter"), parent=top_card)
        lbl_name.setStyleSheet("font-size: 15px; font-weight: 700;")
        v_box.addWidget(lbl_name)

        lbl_sub = VitreText(f"{_('Vendor')}: {self.vendor.value.upper()}", parent=top_card)
        lbl_sub.setStyleSheet("font-size: 11px; opacity: 0.7;")
        v_box.addWidget(lbl_sub)
        t_lay.addLayout(v_box, 1)

        root.addWidget(top_card)

        # Scrollable Settings Container
        scroll = QScrollArea(container)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        apply_vitre_scrollbar_style(scroll)

        inner = QWidget(scroll)
        inner.setAttribute(Qt.WA_TranslucentBackground, True)
        inner_lay = VitreLayout.vertical(parent=inner, spacing=12, margins=(0, 0, 4, 0))

        # 1. Performance Profile
        card_perf = VitreCard(parent=inner)
        p_lay = VitreLayout.vertical(parent=card_perf, spacing=8, margins=(16, 14, 16, 14))

        lbl_p_title = VitreText(_("Performance & Power Profile"), parent=card_perf)
        lbl_p_title.setStyleSheet("font-size: 13px; font-weight: 700;")
        p_lay.addWidget(lbl_p_title)

        self.combo_profile = VitreSelectBox(parent=card_perf)
        self.combo_profile.addItem(_("Auto (Default)"), "auto")
        self.combo_profile.addItem(_("High Performance"), "perf")
        self.combo_profile.addItem(_("Balanced"), "balanced")
        self.combo_profile.addItem(_("Power Saver"), "powersave")
        p_lay.addWidget(self.combo_profile)

        inner_lay.addWidget(card_perf)

        # 2. Display & Rendering
        card_disp = VitreCard(parent=inner)
        d_lay = VitreLayout.vertical(parent=card_disp, spacing=10, margins=(16, 14, 16, 14))

        lbl_d_title = VitreText(_("Display & Rendering"), parent=card_disp)
        lbl_d_title.setStyleSheet("font-size: 13px; font-weight: 700;")
        d_lay.addWidget(lbl_d_title)

        row_vsync = VitreLayout.horizontal()
        lbl_vsync = VitreText(_("Vertical Sync (V-Sync)"), parent=card_disp)
        row_vsync.addWidget(lbl_vsync)
        row_vsync.addStretch(1)
        self.switch_vsync = VitreSwitch(checked=True, parent=card_disp)
        row_vsync.addWidget(self.switch_vsync)
        d_lay.addLayout(row_vsync)

        row_accel = VitreLayout.horizontal()
        lbl_accel = VitreText(_("Hardware Video Acceleration"), parent=card_disp)
        row_accel.addWidget(lbl_accel)
        row_accel.addStretch(1)
        self.switch_accel = VitreSwitch(checked=True, parent=card_disp)
        row_accel.addWidget(self.switch_accel)
        d_lay.addLayout(row_accel)

        inner_lay.addWidget(card_disp)

        # 3. Cooling & Fan Management
        card_fan = VitreCard(parent=inner)
        f_lay = VitreLayout.vertical(parent=card_fan, spacing=10, margins=(16, 14, 16, 14))

        lbl_f_title = VitreText(_("Cooling & Fan Speed"), parent=card_fan)
        lbl_f_title.setStyleSheet("font-size: 13px; font-weight: 700;")
        f_lay.addWidget(lbl_f_title)

        row_fan_mode = VitreLayout.horizontal()
        lbl_fan_mode = VitreText(_("Automatic Fan Control"), parent=card_fan)
        row_fan_mode.addWidget(lbl_fan_mode)
        row_fan_mode.addStretch(1)
        self.switch_fan_auto = VitreSwitch(checked=True, parent=card_fan)
        row_fan_mode.addWidget(self.switch_fan_auto)
        f_lay.addLayout(row_fan_mode)

        inner_lay.addWidget(card_fan)
        inner_lay.addStretch(1)

        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        # Bottom Button
        btn_close = VitreButton(text=_("Close"), variant="secondary", parent=container)
        btn_close.setFixedHeight(34)
        btn_close.clicked.connect(self.close)
        root.addWidget(btn_close, 0, Qt.AlignRight)

        self.set_content_widget(container)
