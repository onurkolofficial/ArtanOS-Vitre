# -*- coding: utf-8 -*-
"""
Vitre Demo App - Controls & Widgets Showcase (view_controls.py)
Showcases interactive buttons, toggles, switches, checkboxes, radios, sliders, and badges.
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout,
    QScrollArea, QFrame, QButtonGroup
)

from src.vitre_ui import (
    VitreCard, VitreButton, VitreSwitch, VitreCheckbox,
    VitreRadioButton, VitreSlider, VitreBadge, SvgIconHelper
)


class ControlsView(QWidget):
    """Gallery demonstrating basic controls & widgets."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(16)

        # =====================================================================
        # Section 1: Buttons
        # =====================================================================
        card_buttons = VitreCard(self)
        layout_btn = VitreCard.card_layout(card_buttons)

        lbl_btn_title = QLabel("Buton Çeşitleri (VitreButton)", self)
        lbl_btn_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_btn.addWidget(lbl_btn_title)

        row_btn_1 = QHBoxLayout()
        row_btn_1.setSpacing(12)

        btn_accent = VitreButton("Vurgulu Buton (Accent)", variant="accent", parent=self)
        btn_default = VitreButton("Standart Buton", variant="default", parent=self)
        btn_danger = VitreButton("Tehlike / Sil (Danger)", variant="danger", parent=self)
        btn_ghost = VitreButton("Hayalet Buton (Ghost)", variant="ghost", parent=self)

        row_btn_1.addWidget(btn_accent)
        row_btn_1.addWidget(btn_default)
        row_btn_1.addWidget(btn_danger)
        row_btn_1.addWidget(btn_ghost)
        row_btn_1.addStretch()
        layout_btn.addLayout(row_btn_1)

        row_btn_2 = QHBoxLayout()
        row_btn_2.setSpacing(12)

        btn_small = VitreButton("Küçük (Small)", variant="default", size="small", parent=self)
        btn_normal = VitreButton("Normal", variant="accent", size="normal", parent=self)
        btn_large = VitreButton("Büyük (Large)", variant="default", size="large", parent=self)

        row_btn_2.addWidget(btn_small)
        row_btn_2.addWidget(btn_normal)
        row_btn_2.addWidget(btn_large)
        row_btn_2.addStretch()
        layout_btn.addLayout(row_btn_2)

        main_layout.addWidget(card_buttons)

        # =====================================================================
        # Section 2: Switches, Checkboxes & Radio Buttons
        # =====================================================================
        card_toggles = VitreCard(self)
        layout_tog = VitreCard.card_layout(card_toggles)

        lbl_tog_title = QLabel("Seçim Kontrolleri (Switch, Checkbox, Radio)", self)
        lbl_tog_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_tog.addWidget(lbl_tog_title)

        grid_tog = QGridLayout()
        grid_tog.setHorizontalSpacing(32)
        grid_tog.setVerticalSpacing(12)

        # Switches
        sw_1 = VitreSwitch("Karanlık Mod Entegrasyonu", checked=True, parent=self)
        sw_2 = VitreSwitch("Masaüstü Bildirimleri", checked=False, parent=self)
        grid_tog.addWidget(sw_1, 0, 0)
        grid_tog.addWidget(sw_2, 1, 0)

        # Checkboxes
        chk_1 = VitreCheckbox("Otomatik Güncellemeleri Denetle", checked=True, parent=self)
        chk_2 = VitreCheckbox("Geliştirici İstatistiklerini Gönder", checked=False, parent=self)
        grid_tog.addWidget(chk_1, 0, 1)
        grid_tog.addWidget(chk_2, 1, 1)

        # Radios
        radio_group = QButtonGroup(self)
        r_1 = VitreRadioButton("Performans Modu", parent=self)
        r_2 = VitreRadioButton("Dengeli Mod", parent=self)
        r_1.setChecked(True)
        radio_group.addButton(r_1)
        radio_group.addButton(r_2)
        grid_tog.addWidget(r_1, 0, 2)
        grid_tog.addWidget(r_2, 1, 2)

        layout_tog.addLayout(grid_tog)
        main_layout.addWidget(card_toggles)

        # =====================================================================
        # Section 3: Sliders & Badges
        # =====================================================================
        card_sliders = VitreCard(self)
        layout_sli = VitreCard.card_layout(card_sliders)

        lbl_sli_title = QLabel("Kaydırıcılar (VitreSlider) ve Rozetler (VitreBadge)", self)
        lbl_sli_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_sli.addWidget(lbl_sli_title)

        row_sli = QHBoxLayout()
        row_sli.setSpacing(24)

        slider_box = QVBoxLayout()
        self.lbl_slider_val = QLabel("Bulanıklık Yoğunluğu: %75", self)
        self.lbl_slider_val.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        slider_box.addWidget(self.lbl_slider_val)

        slider = VitreSlider(Qt.Horizontal, parent=self)
        slider.setRange(0, 100)
        slider.setValue(75)
        slider.valueChanged.connect(lambda v: self.lbl_slider_val.setText(f"Bulanıklık Yoğunluğu: %{v}"))
        slider_box.addWidget(slider)
        row_sli.addLayout(slider_box, 2)

        # Badges box
        badges_box = QVBoxLayout()
        lbl_badge_title = QLabel("Durum Rozetleri:", self)
        lbl_badge_title.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        badges_box.addWidget(lbl_badge_title)

        row_badges = QHBoxLayout()
        b_info = VitreBadge("Sürüm 1.0", variant="info", parent=self)
        b_success = VitreBadge("Aktif", variant="success", parent=self)
        b_warning = VitreBadge("Beta", variant="warning", parent=self)
        b_danger = VitreBadge("Kritik", variant="danger", parent=self)

        row_badges.addWidget(b_info)
        row_badges.addWidget(b_success)
        row_badges.addWidget(b_warning)
        row_badges.addWidget(b_danger)
        row_badges.addStretch()
        badges_box.addLayout(row_badges)

        row_sli.addLayout(badges_box, 1)
        layout_sli.addLayout(row_sli)

        main_layout.addWidget(card_sliders)
        main_layout.addStretch()

        scroll.setWidget(container)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)
