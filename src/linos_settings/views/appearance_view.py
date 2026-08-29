"""
LinOS Settings - Appearance & Wallpaper View (Görünüm & Tema)
"""

from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QPushButton, QFileDialog
)
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QPixmap, QCursor
from src.linos_settings.widgets.cards import SettingCard, SettingRow
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_shell.core.config import config
from src.linos_shell.services.wallpaper_service import wallpaper_service
from src.linos_shell.services.battery import battery_service
from src.linos_shell.i18n import _


class WallpaperThumbWidget(QFrame):
    """
    Clickable wallpaper thumbnail box with active border highlight.
    """
    selected = Signal(str)

    def __init__(self, name: str, path: str, is_active: bool = False, parent=None):
        super().__init__(parent)
        self.name = name
        self.path = path
        self.is_active = is_active
        self.setFixedSize(140, 85)
        self.setCursor(Qt.PointingHandCursor)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.img_lbl = QLabel()
        self.img_lbl.setAlignment(Qt.AlignCenter)
        self.img_lbl.setStyleSheet("border-radius: 4px;")

        # Load pixmap
        if Path(self.path).exists():
            pm = QPixmap(self.path).scaled(QSize(136, 81), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            crop_x = max(0, (pm.width() - 136) // 2)
            crop_y = max(0, (pm.height() - 81) // 2)
            self.img_lbl.setPixmap(pm.copy(crop_x, crop_y, 136, 81))
        else:
            self.img_lbl.setText("🖼️")

        layout.addWidget(self.img_lbl)
        self.set_active(self.is_active)

    def set_active(self, active: bool):
        self.is_active = active
        if active:
            self.setStyleSheet("""
                QFrame {
                    border: 2.5px solid #3b82f6;
                    border-radius: 6px;
                    background: transparent;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame {
                    border: 1px solid rgba(255, 255, 255, 0.15);
                    border-radius: 6px;
                    background: transparent;
                }
                QFrame:hover {
                    border: 1.5px solid #60a5fa;
                }
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.path)
        super().mousePressEvent(event)


class AppearanceView(QWidget):
    """
    Appearance configuration: Dark/Light theme, Blur effects, Shadows, and Wallpaper picker.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._thumb_widgets = []
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 1. Blue Header Banner — temiz, ek kartlar olmadan
        # 1. Blue Header Banner — temiz, ek kartlar olmadan
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: rgba(37, 99, 235, 0.20);
                border: 1px solid rgba(59, 130, 246, 0.32);
                border-radius: 12px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setStyleSheet("""
            QLabel {
                background: rgba(255, 255, 255, 0.10);
                border: none;
                border-radius: 10px;
            }
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        icon_lbl.setPixmap(SvgIconHelper.pixmap("palette", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("Appearance & Theme"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

        # 1. Theme Mode
        sec_theme = QLabel("Tema Modu")
        sec_theme.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        layout.addWidget(sec_theme)

        card_theme = SettingCard()
        is_dark = (config.get("theme.mode", "dark") == "dark")
        self.sw_dark = ToggleSwitch(is_dark)
        self.sw_dark.toggled.connect(self._on_toggle_theme)
        row_theme = SettingRow("Karanlık Mod", "Koyu renk teması ve kontrastlı arayüz", self.sw_dark)
        card_theme.add_widget(row_theme)
        layout.addWidget(card_theme)

        # 2. Visual Effects
        sec_fx = QLabel("Görsel Efektler")
        sec_fx.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_fx)

        is_power_saver = (battery_service.power_profile == "power-saver")
        if is_power_saver:
            warn = QFrame()
            warn.setStyleSheet("""
                QFrame {
                    background: rgba(245, 158, 11, 0.12);
                    border: 1px solid rgba(245, 158, 11, 0.3);
                    border-radius: 6px;
                    padding: 8px 14px;
                }
            """)
            w_layout = QHBoxLayout(warn)
            w_layout.setContentsMargins(8, 6, 8, 6)
            w_lbl = QLabel("⚠️ Güç Tasarrufu modunda şeffaflık ve gölge efektleri pil ömrü için kapalıdır.")
            w_lbl.setStyleSheet("font-size: 12.5px; color: #fbbf24;")
            w_layout.addWidget(w_lbl)
            layout.addWidget(warn)

        card_fx = SettingCard()
        is_blur = bool(config.get("theme.blurEnabled", True))
        self.sw_blur = ToggleSwitch(is_blur)
        self.sw_blur.setEnabled(not is_power_saver)
        self.sw_blur.toggled.connect(self._on_toggle_blur)
        row_blur = SettingRow("Şeffaflık ve Bulanıklık (Blur Efekti)", "Pencere ve panellerde gerçek zamanlı arka plan buzlu cam bulanıklaştırması", self.sw_blur)
        card_fx.add_widget(row_blur)
        card_fx.add_separator()

        is_shadows = bool(config.get("theme.shadowsEnabled", True))
        self.sw_shadows = ToggleSwitch(is_shadows)
        self.sw_shadows.setEnabled(not is_power_saver)
        self.sw_shadows.toggled.connect(self._on_toggle_shadows)
        row_shadows = SettingRow("Pencere Gölgeleri", "Pencereler, bildirimler ve açılır menülerde derinlik gölgesi", self.sw_shadows)
        card_fx.add_widget(row_shadows)
        layout.addWidget(card_fx)

        # 3. Wallpaper Section
        sec_wp_row = QHBoxLayout()
        sec_wp = QLabel("Masaüstü Duvar Kağıdı")
        sec_wp.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        sec_wp_row.addWidget(sec_wp)
        sec_wp_row.addStretch(1)

        btn_browse = QPushButton("  Özel Resim Seç...")
        btn_browse.setIcon(SvgIconHelper.icon("image", "#ffffff", 14))
        btn_browse.setIconSize(QSize(14, 14))
        btn_browse.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                color: #ffffff;
                min-height: 32px;
                padding: 8px 14px;
                border-radius: 6px;
                font-size: 12.5px;
            }
            QPushButton:hover {
                background: #3b82f6;
                border-color: #3b82f6;
            }
        """)
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self._on_browse_wallpaper)
        sec_wp_row.addWidget(btn_browse)
        layout.addLayout(sec_wp_row)

        card_wp = SettingCard()
        wp_grid = QGridLayout()
        wp_grid.setSpacing(10)

        wallpapers = wallpaper_service.wallpapers
        curr_wp = wallpaper_service.current_wallpaper
        self._thumb_widgets.clear()

        for idx, wp in enumerate(wallpapers):
            is_active = (wp["path"] == curr_wp or wp["name"] == Path(curr_wp).name)
            thumb = WallpaperThumbWidget(wp["name"], wp["path"], is_active)
            thumb.selected.connect(self._on_select_wallpaper)
            self._thumb_widgets.append(thumb)

            row = idx // 4
            col = idx % 4
            wp_grid.addWidget(thumb, row, col)

        card_wp.add_widget(self._wrap_layout(wp_grid))
        layout.addWidget(card_wp)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _on_toggle_theme(self, checked: bool):
        mode = "dark" if checked else "light"
        config.set("theme.mode", mode)

    def _on_toggle_blur(self, checked: bool):
        config.set("theme.blurEnabled", checked)

    def _on_toggle_shadows(self, checked: bool):
        config.set("theme.shadowsEnabled", checked)

    def _on_select_wallpaper(self, path: str):
        wallpaper_service.set_wallpaper(path)
        for t in self._thumb_widgets:
            t.set_active(t.path == path)

    def _on_browse_wallpaper(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Duvar Kağıdı Seç", "", "Resim Dosyaları (*.jpg *.jpeg *.png *.webp)"
        )
        if file_path:
            wallpaper_service.set_wallpaper(file_path)
            wallpaper_service.rescan()
            self._init_ui()
