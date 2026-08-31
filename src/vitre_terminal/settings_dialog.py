"""
Vitre Terminal - Settings Modal & Configuration Center
Provides an intuitive, live-updating interface for typography, themes, shell, and shortcuts.
"""

from typing import Dict, Any
from PySide6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QComboBox, QSlider, QSpinBox, QCheckBox, QRadioButton,
    QButtonGroup, QScrollArea, QFrame, QGridLayout, QColorDialog,
    QLineEdit, QFileDialog, QGroupBox, QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QFont, QPalette

from src.vitre_terminal.config import terminal_config, DEFAULT_CONFIG
from src.vitre_terminal.themes import BUILTIN_THEMES, ThemeResolver
from src.vitre_terminal.icon_helper import IconHelper


class ThemeCardWidget(QFrame):
    """Interactive preview tile for a terminal color theme."""
    def __init__(self, theme_id: str, theme_data: Dict[str, Any], is_selected: bool = False, parent=None):
        super().__init__(parent)
        self.theme_id = theme_id
        self.theme_data = theme_data
        self.is_selected = is_selected
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(150, 80)
        self._init_ui()
        self.update_style()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        # Theme Name
        self.name_lbl = QLabel(self.theme_data.get("name", self.theme_id))
        self.name_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #f8fafc;")
        layout.addWidget(self.name_lbl)

        # Swatch bar
        swatch_layout = QHBoxLayout()
        swatch_layout.setSpacing(2)
        colors = [
            self.theme_data.get("background", "#000"),
            self.theme_data.get("foreground", "#fff"),
            self.theme_data.get("blue", "#38bdf8"),
            self.theme_data.get("green", "#4ade80"),
            self.theme_data.get("red", "#f87171"),
            self.theme_data.get("yellow", "#facc15"),
        ]
        for c in colors:
            box = QFrame()
            box.setFixedHeight(12)
            box.setStyleSheet(f"background-color: {c}; border-radius: 2px;")
            swatch_layout.addWidget(box)
        layout.addLayout(swatch_layout)

        # Prompt Sample
        sample_lbl = QLabel("$ echo 'Artan Linux'")
        sample_lbl.setStyleSheet(f"color: {self.theme_data.get('green', '#4ade80')}; font-family: monospace; font-size: 9px;")
        layout.addWidget(sample_lbl)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.update_style()

    def update_style(self):
        bg = self.theme_data.get("background", "#0f172a")
        if self.is_selected:
            self.setStyleSheet(f"""
                ThemeCardWidget {{
                    background-color: {bg};
                    border: 2px solid #38bdf8;
                    border-radius: 8px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                ThemeCardWidget {{
                    background-color: {bg};
                    border: 1px solid rgba(255, 255, 255, 0.15);
                    border-radius: 8px;
                }}
                ThemeCardWidget:hover {{
                    border: 1px solid rgba(56, 189, 248, 0.6);
                }}
            """)


class TerminalSettingsDialog(QDialog):
    """
    Vitre Terminal Settings Dialog.
    Enables configuring fonts, sizes, themes, acrylic opacity, cursor, shell, and shortcuts.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = terminal_config
        self.setWindowTitle("Vitre Terminal Ayarları")
        self.resize(680, 520)
        self.setModal(True)
        self._init_theme_styling()
        self._init_ui()

    def _init_theme_styling(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #0b0f19;
                color: #e2e8f0;
                font-family: 'Inter', -apple-system, sans-serif;
            }
            QTabWidget::pane {
                border: 1px solid rgba(56, 189, 248, 0.2);
                border-radius: 8px;
                background: rgba(15, 23, 42, 0.85);
                top: -1px;
            }
            QTabBar::tab {
                background: rgba(30, 41, 59, 0.5);
                border: 1px solid rgba(255, 255, 255, 0.05);
                color: #94a3b8;
                padding: 8px 16px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-size: 12px;
                font-weight: 500;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: rgba(15, 23, 42, 0.95);
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-bottom: 2px solid #38bdf8;
                color: #38bdf8;
                font-weight: 600;
            }
            QLabel {
                color: #e2e8f0;
                font-size: 12px;
            }
            QComboBox, QSpinBox, QLineEdit {
                background: rgba(30, 41, 59, 0.9);
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 6px;
                color: #f8fafc;
                padding: 6px 10px;
                font-size: 12px;
            }
            QComboBox:focus, QSpinBox:focus, QLineEdit:focus {
                border: 1px solid #38bdf8;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QSlider::groove:horizontal {
                height: 6px;
                background: rgba(30, 41, 59, 0.9);
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #38bdf8;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #f8fafc;
                border: 1px solid #38bdf8;
                width: 16px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 8px;
            }
            QCheckBox, QRadioButton {
                color: #e2e8f0;
                font-size: 12px;
                spacing: 8px;
            }
            QCheckBox::indicator, QRadioButton::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid rgba(56, 189, 248, 0.4);
                background: rgba(30, 41, 59, 0.8);
            }
            QRadioButton::indicator {
                border-radius: 8px;
            }
            QCheckBox::indicator:checked, QRadioButton::indicator:checked {
                background: #38bdf8;
                border-color: #38bdf8;
            }
            QPushButton {
                background: rgba(30, 41, 59, 0.9);
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 6px;
                color: #e2e8f0;
                padding: 8px 16px;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.2);
                border-color: #38bdf8;
                color: #38bdf8;
            }
            QPushButton#primary_btn {
                background: #0284c7;
                border-color: #38bdf8;
                color: #ffffff;
                font-weight: 600;
            }
            QPushButton#primary_btn:hover {
                background: #0369a1;
            }
        """)

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(12)

        # Header Title Bar
        header_layout = QHBoxLayout()
        self.header_icon = QLabel()
        self.header_icon.setPixmap(IconHelper.pixmap("settings", "#38bdf8", 18))
        self.header_icon.setFixedSize(20, 20)
        self.header_icon.setScaledContents(True)
        header_layout.addWidget(self.header_icon)

        icon_title = QLabel("Vitre Terminal Ayarları")
        icon_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #f8fafc;")
        header_layout.addWidget(icon_title)
        header_layout.addStretch(1)

        main_layout.addLayout(header_layout)

        # Tabs Widget
        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(16, 16))
        self.tabs.addTab(self._create_themes_tab(), IconHelper.icon("palette", "#38bdf8", 16), "Görünüm & Temalar")
        self.tabs.addTab(self._create_typography_tab(), IconHelper.icon("font", "#38bdf8", 16), "Yazı Tipi & Boyut")
        self.tabs.addTab(self._create_shell_tab(), IconHelper.icon("terminal", "#38bdf8", 16), "Kabuk & Davranış")
        self.tabs.addTab(self._create_shortcuts_tab(), IconHelper.icon("keyboard", "#38bdf8", 16), "Kısayollar")
        main_layout.addWidget(self.tabs, 1)

        # Bottom Button Bar
        btn_layout = QHBoxLayout()
        
        self.reset_btn = QPushButton("Varsayılanlara Sıfırla")
        self.reset_btn.setIcon(IconHelper.icon("refresh", "#e2e8f0", 14))
        self.reset_btn.setIconSize(QSize(14, 14))
        self.reset_btn.setToolTip("Tüm ayarları orijinal varsayılanlarına döndür")
        self.reset_btn.clicked.connect(self._reset_defaults)
        btn_layout.addWidget(self.reset_btn)

        btn_layout.addStretch(1)

        self.close_btn = QPushButton("Kapat")
        self.close_btn.setObjectName("primary_btn")
        self.close_btn.setIcon(IconHelper.icon("check", "#ffffff", 14))
        self.close_btn.setIconSize(QSize(14, 14))
        self.close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.close_btn)

        main_layout.addLayout(btn_layout)

    # --------------------------------------------------------------------------- #
    # TAB 1: Themes & Appearance
    # --------------------------------------------------------------------------- #
    def _create_themes_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # 1. Theme Selector Grid
        theme_title = QLabel("Renk Teması Seçin:")
        theme_title.setStyleSheet("font-weight: bold; color: #38bdf8;")
        layout.addWidget(theme_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(190)
        scroll.setStyleSheet("background: transparent; border: none;")

        cards_container = QWidget()
        self.cards_grid = QGridLayout(cards_container)
        self.cards_grid.setSpacing(8)

        self.theme_cards: Dict[str, ThemeCardWidget] = {}
        row, col = 0, 0
        current_theme = self.config.theme_name

        for tid, tdata in BUILTIN_THEMES.items():
            card = ThemeCardWidget(tid, tdata, is_selected=(tid == current_theme))
            card.mousePressEvent = lambda ev, t=tid: self._select_theme(t)
            self.theme_cards[tid] = card
            self.cards_grid.addWidget(card, row, col)
            col += 1
            if col >= 3:
                col = 0
                row += 1

        scroll.setWidget(cards_container)
        layout.addWidget(scroll)

        # 2. Window Opacity & Blur
        opacity_layout = QHBoxLayout()
        opacity_lbl = QLabel("Pencere Saydamlığı (%):")
        opacity_lbl.setFixedWidth(140)
        opacity_layout.addWidget(opacity_lbl)

        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(50, 100)
        self.opacity_slider.setValue(int(self.config.opacity * 100))
        self.opacity_slider.valueChanged.connect(self._on_opacity_slider)
        opacity_layout.addWidget(self.opacity_slider, 1)

        self.opacity_val_lbl = QLabel(f"%{int(self.config.opacity * 100)}")
        self.opacity_val_lbl.setFixedWidth(40)
        opacity_layout.addWidget(self.opacity_val_lbl)
        layout.addLayout(opacity_layout)

        # Frosted glass blur
        self.blur_cb = QCheckBox("Buzlu Cam (Frosted Glass Acrylic) Arka Plan Efekti")
        self.blur_cb.setChecked(self.config.blur_enabled)
        self.blur_cb.toggled.connect(lambda v: self.config.set("blur_enabled", v))
        layout.addWidget(self.blur_cb)

        # 3. Cursor Shape & Blink
        cursor_layout = QHBoxLayout()
        cursor_lbl = QLabel("İmleç Stili:")
        cursor_lbl.setFixedWidth(100)
        cursor_layout.addWidget(cursor_lbl)

        self.cursor_group = QButtonGroup(self)
        self.radio_block = QRadioButton("Blok (█)")
        self.radio_beam = QRadioButton("Dikey Çizgi (|)")
        self.radio_underline = QRadioButton("Alt Çizgi (_)")

        self.cursor_group.addButton(self.radio_block, 0)
        self.cursor_group.addButton(self.radio_beam, 1)
        self.cursor_group.addButton(self.radio_underline, 2)

        shape = self.config.cursor_shape
        if shape == "beam":
            self.radio_beam.setChecked(True)
        elif shape == "underline":
            self.radio_underline.setChecked(True)
        else:
            self.radio_block.setChecked(True)

        self.cursor_group.idClicked.connect(self._on_cursor_shape_changed)

        cursor_layout.addWidget(self.radio_block)
        cursor_layout.addWidget(self.radio_beam)
        cursor_layout.addWidget(self.radio_underline)
        cursor_layout.addStretch(1)
        layout.addLayout(cursor_layout)

        self.blink_cb = QCheckBox("İmleç Yanıp Sönsün")
        self.blink_cb.setChecked(self.config.cursor_blink)
        self.blink_cb.toggled.connect(lambda v: self.config.set("cursor_blink", v))
        layout.addWidget(self.blink_cb)

        layout.addStretch(1)
        return tab

    def _select_theme(self, theme_id: str):
        self.config.set("theme", theme_id)
        for tid, card in self.theme_cards.items():
            card.set_selected(tid == theme_id)

    def _on_opacity_slider(self, val: int):
        self.opacity_val_lbl.setText(f"%{val}")
        self.config.set("opacity", val / 100.0)

    def _on_cursor_shape_changed(self, idx: int):
        shapes = ["block", "beam", "underline"]
        if 0 <= idx < len(shapes):
            self.config.set("cursor_shape", shapes[idx])

    # --------------------------------------------------------------------------- #
    # TAB 2: Typography & Font Sizing
    # --------------------------------------------------------------------------- #
    def _create_typography_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # 1. Font Family
        font_layout = QHBoxLayout()
        font_lbl = QLabel("Yazı Tipi (Font):")
        font_lbl.setFixedWidth(120)
        font_layout.addWidget(font_lbl)

        self.font_combo = QComboBox()
        font_options = [
            "JetBrains Mono, monospace",
            "Fira Code, monospace",
            "Cascadia Code, monospace",
            "DejaVu Sans Mono, monospace",
            "Consolas, monospace",
            "Courier New, monospace",
            "monospace"
        ]
        self.font_combo.addItems(font_options)
        
        # Select current font
        curr_font = self.config.font_family
        for i, opt in enumerate(font_options):
            if opt.split(",")[0].strip().lower() in curr_font.lower():
                self.font_combo.setCurrentIndex(i)
                break

        self.font_combo.currentTextChanged.connect(self._on_font_family_changed)
        font_layout.addWidget(self.font_combo, 1)
        layout.addLayout(font_layout)

        # 2. Font Size
        size_layout = QHBoxLayout()
        size_lbl = QLabel("Yazı Boyutu (pt):")
        size_lbl.setFixedWidth(120)
        size_layout.addWidget(size_lbl)

        self.size_spin = QSpinBox()
        self.size_spin.setRange(8, 36)
        self.size_spin.setValue(self.config.font_size)
        self.size_spin.setSuffix(" pt")
        self.size_spin.valueChanged.connect(self._on_font_size_changed)
        size_layout.addWidget(self.size_spin)

        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(8, 36)
        self.size_slider.setValue(self.config.font_size)
        self.size_slider.valueChanged.connect(self.size_spin.setValue)
        size_layout.addWidget(self.size_slider, 1)

        layout.addLayout(size_layout)

        # 3. Line Height
        line_layout = QHBoxLayout()
        line_lbl = QLabel("Satır Aralığı:")
        line_lbl.setFixedWidth(120)
        line_layout.addWidget(line_lbl)

        self.line_combo = QComboBox()
        self.line_combo.addItem("Sıkı (1.0x)", 1.0)
        self.line_combo.addItem("Normal (1.2x)", 1.2)
        self.line_combo.addItem("Geniş (1.4x)", 1.4)
        self.line_combo.addItem("Çok Geniş (1.6x)", 1.6)

        curr_lh = self.config.line_height
        for i in range(self.line_combo.count()):
            if abs(self.line_combo.itemData(i) - curr_lh) < 0.05:
                self.line_combo.setCurrentIndex(i)
                break

        self.line_combo.currentIndexChanged.connect(self._on_line_height_changed)
        line_layout.addWidget(self.line_combo, 1)
        layout.addLayout(line_layout)

        # 4. Live Preview Box
        preview_title = QLabel("Canlı Yazı Tipi Önizlemesi:")
        preview_title.setStyleSheet("font-weight: bold; color: #38bdf8; margin-top: 8px;")
        layout.addWidget(preview_title)

        self.preview_box = QLabel()
        self.preview_box.setStyleSheet("""
            background: #0f172a;
            border: 1px solid rgba(56, 189, 248, 0.3);
            border-radius: 6px;
            padding: 12px;
            color: #f8fafc;
        """)
        self.preview_box.setFixedHeight(120)
        self._update_preview_text()
        layout.addWidget(self.preview_box)

        layout.addStretch(1)
        return tab

    def _on_font_family_changed(self, font_name: str):
        self.config.set("font_family", font_name)
        self._update_preview_text()

    def _on_font_size_changed(self, size: int):
        self.size_slider.blockSignals(True)
        self.size_slider.setValue(size)
        self.size_slider.blockSignals(False)
        self.config.set("font_size", size)
        self._update_preview_text()

    def _on_line_height_changed(self, idx: int):
        lh = self.line_combo.itemData(idx)
        self.config.set("line_height", lh)
        self._update_preview_text()

    def _update_preview_text(self):
        family = self.config.font_family.split(",")[0].strip()
        size = self.config.font_size
        self.preview_box.setFont(QFont(family, size))
        self.preview_box.setText(
            f"user@linos:~$ sudo apt update && sudo apt upgrade\n"
            f"[OK] Paket listeleri okundu... ({family} {size}pt)\n"
            f"const Artan Linux = {{ version: '1.0.0', status: 'Active' }};"
        )

    # --------------------------------------------------------------------------- #
    # TAB 3: Shell & Behavior
    # --------------------------------------------------------------------------- #
    def _create_shell_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # 1. Default Shell
        shell_layout = QHBoxLayout()
        shell_lbl = QLabel("Varsayılan Kabuk:")
        shell_lbl.setFixedWidth(130)
        shell_layout.addWidget(shell_lbl)

        self.shell_edit = QLineEdit()
        self.shell_edit.setPlaceholderText("Boş bırakılırsa sistem kabuğu otomatik algılanır (/bin/bash, powershell)")
        self.shell_edit.setText(self.config.get("shell", ""))
        self.shell_edit.textChanged.connect(lambda t: self.config.set("shell", t))
        shell_layout.addWidget(self.shell_edit, 1)
        layout.addLayout(shell_layout)

        # 2. Initial Working Directory
        dir_layout = QHBoxLayout()
        dir_lbl = QLabel("Başlangıç Dizini:")
        dir_lbl.setFixedWidth(130)
        dir_layout.addWidget(dir_lbl)

        self.dir_combo = QComboBox()
        self.dir_combo.addItem("Kullanıcı Ev Dizini (~)", "home")
        self.dir_combo.addItem("Son Kullanılan Dizin", "last")
        self.dir_combo.addItem("Özel Belirtilen Dizin", "custom")

        mode = self.config.get("working_dir_mode", "home")
        idx = self.dir_combo.findData(mode)
        if idx >= 0:
            self.dir_combo.setCurrentIndex(idx)

        self.dir_combo.currentIndexChanged.connect(self._on_dir_mode_changed)
        dir_layout.addWidget(self.dir_combo, 1)
        layout.addLayout(dir_layout)

        # Custom dir input
        self.custom_dir_layout = QHBoxLayout()
        self.custom_dir_lbl = QLabel("Özel Dizin Yolu:")
        self.custom_dir_lbl.setFixedWidth(130)
        self.custom_dir_layout.addWidget(self.custom_dir_lbl)

        self.custom_dir_edit = QLineEdit()
        self.custom_dir_edit.setText(self.config.get("custom_working_dir", ""))
        self.custom_dir_edit.textChanged.connect(lambda t: self.config.set("custom_working_dir", t))
        self.custom_dir_layout.addWidget(self.custom_dir_edit, 1)

        self.browse_dir_btn = QPushButton("Gözat...")
        self.browse_dir_btn.clicked.connect(self._browse_custom_dir)
        self.custom_dir_layout.addWidget(self.browse_dir_btn)

        layout.addLayout(self.custom_dir_layout)
        self._toggle_custom_dir_visibility(mode == "custom")

        # 3. Scrollback History Lines
        scroll_layout = QHBoxLayout()
        scroll_lbl = QLabel("Geçmiş Tamponu:")
        scroll_lbl.setFixedWidth(130)
        scroll_layout.addWidget(scroll_lbl)

        self.scroll_spin = QSpinBox()
        self.scroll_spin.setRange(500, 100000)
        self.scroll_spin.setSingleStep(1000)
        self.scroll_spin.setValue(self.config.scrollback_lines)
        self.scroll_spin.setSuffix(" satır")
        self.scroll_spin.valueChanged.connect(lambda v: self.config.set("scrollback_lines", v))
        scroll_layout.addWidget(self.scroll_spin, 1)
        layout.addLayout(scroll_layout)

        # 4. Bell Action
        bell_layout = QHBoxLayout()
        bell_lbl = QLabel("Zil / Uyarı Modu:")
        bell_lbl.setFixedWidth(130)
        bell_layout.addWidget(bell_lbl)

        self.bell_combo = QComboBox()
        self.bell_combo.addItem("Görsel Flaş (Visual Flash)", "visual")
        self.bell_combo.addItem("Sesli Uyarı (Audio Beep)", "sound")
        self.bell_combo.addItem("Kapalı (None)", "none")

        bell_mode = self.config.bell_mode
        b_idx = self.bell_combo.findData(bell_mode)
        if b_idx >= 0:
            self.bell_combo.setCurrentIndex(b_idx)

        self.bell_combo.currentIndexChanged.connect(lambda i: self.config.set("bell_mode", self.bell_combo.itemData(i)))
        bell_layout.addWidget(self.bell_combo, 1)
        layout.addLayout(bell_layout)

        # Checkboxes
        self.copy_sel_cb = QCheckBox("Metin seçildiğinde panoya otomatik kopyala (Copy on Select)")
        self.copy_sel_cb.setChecked(self.config.copy_on_select)
        self.copy_sel_cb.toggled.connect(lambda v: self.config.set("copy_on_select", v))
        layout.addWidget(self.copy_sel_cb)

        self.close_tab_exit_cb = QCheckBox("Kabuk kapandığında sekmeyi otomatik kapat")
        self.close_tab_exit_cb.setChecked(self.config.close_tab_on_exit)
        self.close_tab_exit_cb.toggled.connect(lambda v: self.config.set("close_tab_on_exit", v))
        layout.addWidget(self.close_tab_exit_cb)

        layout.addStretch(1)
        return tab

    def _on_dir_mode_changed(self, idx: int):
        mode = self.dir_combo.itemData(idx)
        self.config.set("working_dir_mode", mode)
        self._toggle_custom_dir_visibility(mode == "custom")

    def _toggle_custom_dir_visibility(self, visible: bool):
        self.custom_dir_lbl.setVisible(visible)
        self.custom_dir_edit.setVisible(visible)
        self.browse_dir_btn.setVisible(visible)

    def _browse_custom_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Başlangıç Dizinini Seç", self.custom_dir_edit.text())
        if d:
            self.custom_dir_edit.setText(d)

    # --------------------------------------------------------------------------- #
    # TAB 4: Shortcuts Reference
    # --------------------------------------------------------------------------- #
    def _create_shortcuts_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)

        desc = QLabel("Vitre Terminal klavye kısayolları ve komutları:")
        desc.setStyleSheet("color: #94a3b8;")
        layout.addWidget(desc)

        table = QTableWidget()
        table.setColumnCount(2)
        table.setHorizontalHeaderLabels(["İşlem / Aksiyon", "Klavye Kısayolu"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setStyleSheet("""
            QTableWidget {
                background: rgba(15, 23, 42, 0.7);
                border: 1px solid rgba(56, 189, 248, 0.2);
                border-radius: 6px;
                color: #f8fafc;
            }
            QHeaderView::section {
                background: rgba(30, 41, 59, 0.9);
                color: #38bdf8;
                font-weight: bold;
                border: none;
                padding: 6px 12px;
            }
            QTableWidget::item {
                padding: 6px 12px;
                border-bottom: 1px solid rgba(255, 255, 255, 0.05);
            }
        """)

        shortcuts = [
            ("Yeni Sekme Aç", "Ctrl + Shift + T"),
            ("Aktif Sekmeyi Kapat", "Ctrl + Shift + W"),
            ("Sonraki Sekmeye Geç", "Ctrl + Tab"),
            ("Önceki Sekmeye Geç", "Ctrl + Shift + Tab"),
            ("Belirli Sekmeye Geç", "Alt + 1 ... 9"),
            ("Panoyu Terminale Yapıştır", "Ctrl + Shift + V"),
            ("Seçili Metni Kopyala", "Ctrl + Shift + C"),
            ("Tüm Çıktıyı Seç", "Ctrl + Shift + A"),
            ("Terminalde Metin Ara / Bul", "Ctrl + Shift + F"),
            ("Yazı Boyutunu Büyüt", "Ctrl + +"),
            ("Yazı Boyutunu Küçült", "Ctrl + -"),
            ("Yazı Boyutunu Sıfırla (13pt)", "Ctrl + 0"),
            ("Yatay Bölünmüş Panel Aç", "Ctrl + Shift + O"),
            ("Dikey Bölünmüş Panel Aç", "Ctrl + Shift + E"),
            ("Ekranı Temizle", "Ctrl + L"),
            ("Çalışan Süreci Durdur (SIGINT)", "Ctrl + C"),
            ("Oturumu Kapat (EOF)", "Ctrl + D"),
        ]

        table.setRowCount(len(shortcuts))
        for r, (action, sc) in enumerate(shortcuts):
            item_act = QTableWidgetItem(action)
            item_sc = QTableWidgetItem(sc)
            item_sc.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_sc.setForeground(QColor("#38bdf8"))
            table.setItem(r, 0, item_act)
            table.setItem(r, 1, item_sc)

        layout.addWidget(table, 1)
        return tab

    # --------------------------------------------------------------------------- #
    # Reset Defaults
    # --------------------------------------------------------------------------- #
    def _reset_defaults(self):
        self.config.reset_to_defaults()
        self.size_spin.setValue(self.config.font_size)
        self.size_slider.setValue(self.config.font_size)
        self.opacity_slider.setValue(int(self.config.opacity * 100))
        self.blur_cb.setChecked(self.config.blur_enabled)
        self.blink_cb.setChecked(self.config.cursor_blink)
        self.radio_block.setChecked(True)
        self._select_theme("linos-dark")
        self._update_preview_text()
