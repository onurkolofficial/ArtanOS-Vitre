# -*- coding: utf-8 -*-
"""
Vitre Demo App - Inputs & Form Controls Showcase (view_inputs.py)
Showcases QVitreInput, QVitreSearchInput, and QVitreSelectBox with live interactive filtering.
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QListWidget, QListWidgetItem
)

from src.vitre_ui import (
    QVitreCard, QVitreInput, QVitreSearchInput,
    QVitreSelectBox, QVitreButton
)


class InputsView(QWidget):
    """Showcases text fields, search boxes, and select dropdowns."""

    SAMPLE_DATA = [
        "Vitre Shell (Wayland Compositor)",
        "Vitre Terminal (GPU Accelerated)",
        "Vitre Files (Acrylic File Manager)",
        "Vitre Calculator (Scientific Engine)",
        "Vitre Notepad (Markdown Editor)",
        "Vitre Settings (Control Center)",
        "Vitre System Monitor (Task Manager)",
        "Vitre Store (App Catalog)"
    ]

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
        # Section 1: Standard Text Inputs
        # =====================================================================
        card_text = QVitreCard(self)
        layout_text = QVitreCard.card_layout(card_text)

        lbl_text_title = QLabel("Metin Giriş Alanları (QVitreInput)", self)
        lbl_text_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_text.addWidget(lbl_text_title)

        row_inputs = QHBoxLayout()
        row_inputs.setSpacing(16)

        # Standard input
        col_1 = QVBoxLayout()
        lbl_std = QLabel("Standart Giriş:", self)
        lbl_std.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        col_1.addWidget(lbl_std)
        inp_std = QVitreInput(placeholder="Uygulama Adı Giriniz...", parent=self)
        col_1.addWidget(inp_std)
        row_inputs.addLayout(col_1)

        # Password input
        col_2 = QVBoxLayout()
        lbl_pwd = QLabel("Parola / Gizli Alan:", self)
        lbl_pwd.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        col_2.addWidget(lbl_pwd)
        inp_pwd = QVitreInput(placeholder="Güvenli Anahtar...", parent=self)
        inp_pwd.setEchoMode(QVitreInput.EchoMode.Password)
        col_2.addWidget(inp_pwd)
        row_inputs.addLayout(col_2)

        layout_text.addLayout(row_inputs)
        main_layout.addWidget(card_text)

        # =====================================================================
        # Section 2: Search Input with Live Filter List
        # =====================================================================
        card_search = QVitreCard(self)
        layout_search = QVitreCard.card_layout(card_search)

        lbl_search_title = QLabel("Canlı Arama & Filtreleme (QVitreSearchInput)", self)
        lbl_search_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_search.addWidget(lbl_search_title)

        self.search_box = QVitreSearchInput(placeholder="Artan OS bileşeni ara...", parent=self)
        self.search_box.textChanged.connect(self._filter_list)
        layout_search.addWidget(self.search_box)

        # Live results list
        self.results_list = QListWidget(self)
        self.results_list.setFixedHeight(140)
        self.results_list.setStyleSheet("""
            QListWidget {
                background: rgba(0, 0, 0, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 4px;
                color: #e2e8f0;
            }
            QListWidget::item {
                padding: 6px 10px;
                border-radius: 4px;
            }
            QListWidget::item:hover {
                background: rgba(14, 165, 233, 0.15);
                color: #38bdf8;
            }
            QListWidget::item:selected {
                background: #0ea5e9;
                color: #ffffff;
            }
        """)
        for item in self.SAMPLE_DATA:
            self.results_list.addItem(item)

        layout_search.addWidget(self.results_list)
        main_layout.addWidget(card_search)

        # =====================================================================
        # Section 3: SelectBox Dropdowns
        # =====================================================================
        card_select = QVitreCard(self)
        layout_select = QVitreCard.card_layout(card_select)

        lbl_select_title = QLabel("Açılır Seçim Kutusu (QVitreSelectBox)", self)
        lbl_select_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        layout_select.addWidget(lbl_select_title)

        row_sel = QHBoxLayout()
        row_sel.setSpacing(16)

        col_s1 = QVBoxLayout()
        lbl_s1 = QLabel("Masaüstü Görsel Teması:", self)
        lbl_s1.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        col_s1.addWidget(lbl_s1)

        sel_theme = QVitreSelectBox(parent=self)
        sel_theme.addItem("Karanlık Akrilik (Dark Acrylic)")
        sel_theme.addItem("Aydınlık Kristal (Light Crystal)")
        sel_theme.addItem("Otomatik Sistem Teması")
        col_s1.addWidget(sel_theme)
        row_sel.addLayout(col_s1)

        col_s2 = QVBoxLayout()
        lbl_s2 = QLabel("Pencere İşleme Modu:", self)
        lbl_s2.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        col_s2.addWidget(lbl_s2)

        sel_render = QVitreSelectBox(parent=self)
        sel_render.addItem("Wayland Native GPU Compositor")
        sel_render.addItem("OpenGL ES 3.0 Donanım Hızlandırma")
        sel_render.addItem("Yazılımsal CPU Geri Çekilme (Fallback)")
        col_s2.addWidget(sel_render)
        row_sel.addLayout(col_s2)

        layout_select.addLayout(row_sel)
        main_layout.addWidget(card_select)

        main_layout.addStretch()
        scroll.setWidget(container)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    def _filter_list(self, query: str):
        q = query.strip().lower()
        self.results_list.clear()
        for item in self.SAMPLE_DATA:
            if not q or q in item.lower():
                self.results_list.addItem(item)
