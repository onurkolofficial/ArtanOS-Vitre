# -*- coding: utf-8 -*-
"""
Vitre Demo App - Surfaces, Panels & Acrylic Glass Showcase (view_surfaces.py)
Showcases frosted glass layers, acrylic cards, custom header bar extensions, and elevation surfaces.
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QGridLayout
)

from src.vitre_ui import (
    QVitreCard, QVitreButton, QVitreBadge,
    SvgIconHelper
)


class SurfacesView(QWidget):
    """Showcases material surfaces, card containers, and acrylic effects."""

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
        # Section 1: Frosted Glass Cards with Hover Glow
        # =====================================================================
        lbl_sec1 = QLabel("Akrilik Cam Kartlar (QVitreCard)", self)
        lbl_sec1.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        main_layout.addWidget(lbl_sec1)

        row_cards = QHBoxLayout()
        row_cards.setSpacing(16)

        # Card A
        card_a = QVitreCard(self)
        layout_a = QVitreCard.card_layout(card_a)

        badge_a = QVitreBadge("Sistem Çekirdeği", variant="info", parent=self)
        layout_a.addWidget(badge_a)

        title_a = QLabel("Wayland Compositor", self)
        title_a.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: 700;")
        layout_a.addWidget(title_a)

        desc_a = QLabel("Artan OS Vitre Masaüstü, doğrudan GPU üzerinde donanım hızlandırmalı Wayland protokolüyle çalışır.", self)
        desc_a.setWordWrap(True)
        desc_a.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout_a.addWidget(desc_a)

        btn_a = QVitreButton("İncele", variant="accent", size="small", parent=self)
        layout_a.addWidget(btn_a)
        row_cards.addWidget(card_a)

        # Card B
        card_b = QVitreCard(self)
        layout_b = QVitreCard.card_layout(card_b)

        badge_b = QVitreBadge("Performans", variant="success", parent=self)
        layout_b.addWidget(badge_b)

        title_b = QLabel("Akrilik Blur Shaders", self)
        title_b.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: 700;")
        layout_b.addWidget(title_b)

        desc_b = QLabel("Pencereler arka plan içeriğini çift geçişli Gauss bulanıklığı ve gürültü katmanı ile işler.", self)
        desc_b.setWordWrap(True)
        desc_b.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout_b.addWidget(desc_b)

        btn_b = QVitreButton("Ayarları Aç", variant="default", size="small", parent=self)
        layout_b.addWidget(btn_b)
        row_cards.addWidget(card_b)

        # Card C
        card_c = QVitreCard(self)
        layout_c = QVitreCard.card_layout(card_c)

        badge_c = QVitreBadge("Geliştirici SDK", variant="warning", parent=self)
        layout_c.addWidget(badge_c)

        title_c = QLabel("Vitre App Framework", self)
        title_c.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: 700;")
        layout_c.addWidget(title_c)

        desc_c = QLabel("VitreApplication temel sınıfı, tüm pencereler için tekil oturum ve yaşam döngüsü sağlar.", self)
        desc_c.setWordWrap(True)
        desc_c.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout_c.addWidget(desc_c)

        btn_c = QVitreButton("Belgeleri Oku", variant="ghost", size="small", parent=self)
        layout_c.addWidget(btn_c)
        row_cards.addWidget(card_c)

        main_layout.addLayout(row_cards)

        # =====================================================================
        # Section 2: Layered Glass Surfaces
        # =====================================================================
        card_panel = QVitreCard(self)
        layout_panel = QVitreCard.card_layout(card_panel)

        lbl_panel_title = QLabel("Katmanlı Cam Yüzeyler (Layered Glass Surfaces)", self)
        lbl_panel_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_panel.addWidget(lbl_panel_title)

        panel_demo = QVitreCard(parent=self, hoverable=True, radius=8.0)
        panel_layout = QVitreCard.card_layout(panel_demo, margin=16, spacing=10)

        lbl_p_info = QLabel("Bu alan, birleşik içerikleri ve grup kontrollerini birbirinden ayırmak için kullanılan iç içe geçmiş yarı saydam bir akrilik yüzey örneğidir.", self)
        lbl_p_info.setWordWrap(True)
        lbl_p_info.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        panel_layout.addWidget(lbl_p_info)

        row_p_btns = QHBoxLayout()
        row_p_btns.addWidget(QVitreButton("Yüzey Eylemi 1", variant="default", size="small", parent=self))
        row_p_btns.addWidget(QVitreButton("Yüzey Eylemi 2", variant="ghost", size="small", parent=self))
        row_p_btns.addStretch()
        panel_layout.addLayout(row_p_btns)

        layout_panel.addWidget(panel_demo)
        main_layout.addWidget(card_panel)

        main_layout.addStretch()
        scroll.setWidget(container)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)
