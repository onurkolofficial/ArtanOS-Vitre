"""
Vitre Settings - Appearance & Wallpaper View (Görünüm & Tema)
"""

from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QPushButton, QFileDialog, QComboBox
)
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QPixmap, QCursor
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.services.wallpaper_service import wallpaper_service
from src.vitre_shell.services.battery import battery_service
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


_WALLPAPER_THUMB_CACHE = {}


def get_wallpaper_thumbnail(path_str: str) -> QPixmap:
    """Fast wallpaper thumbnail decoding and caching."""
    if path_str in _WALLPAPER_THUMB_CACHE and not _WALLPAPER_THUMB_CACHE[path_str].isNull():
        return _WALLPAPER_THUMB_CACHE[path_str]

    p = Path(path_str)
    if not p.exists():
        return SvgIconHelper.pixmap("image", "#94a3b8", 24)

    try:
        from PySide6.QtGui import QImageReader
        reader = QImageReader(path_str)
        orig_sz = reader.size()
        if orig_sz.isValid() and orig_sz.width() > 0 and orig_sz.height() > 0:
            scale = max(136.0 / orig_sz.width(), 81.0 / orig_sz.height())
            reader.setScaledSize(QSize(max(1, int(orig_sz.width() * scale)), max(1, int(orig_sz.height() * scale))))
            img = reader.read()
            if not img.isNull():
                pm = QPixmap.fromImage(img)
                crop_x = max(0, (pm.width() - 136) // 2)
                crop_y = max(0, (pm.height() - 81) // 2)
                cropped = pm.copy(crop_x, crop_y, 136, 81)
                _WALLPAPER_THUMB_CACHE[path_str] = cropped
                return cropped
    except Exception:
        pass

    try:
        pm = QPixmap(path_str)
        if not pm.isNull():
            pm_scaled = pm.scaled(QSize(136, 81), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            crop_x = max(0, (pm_scaled.width() - 136) // 2)
            crop_y = max(0, (pm_scaled.height() - 81) // 2)
            cropped = pm_scaled.copy(crop_x, crop_y, 136, 81)
            _WALLPAPER_THUMB_CACHE[path_str] = cropped
            return cropped
    except Exception:
        pass

    return SvgIconHelper.pixmap("image", "#94a3b8", 24)


class WallpaperThumbWidget(QFrame):
    """
    Clickable wallpaper thumbnail box with active border highlight.
    """
    selected = Signal(str)

    def __init__(self, name: str, path: str, is_active: bool = False, parent=None, theme=None):
        super().__init__(parent)
        self.name = name
        self.path = path
        self.is_active = is_active
        self.theme = theme
        self.setFixedSize(140, 85)
        self.setCursor(Qt.PointingHandCursor)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.img_lbl = QLabel()
        self.img_lbl.setAlignment(Qt.AlignCenter)
        self.img_lbl.setStyleSheet("border-radius: 4px; background: transparent; border: none;")

        # Load pixmap using high-speed thumbnail cache
        self.img_lbl.setPixmap(get_wallpaper_thumbnail(self.path))

        layout.addWidget(self.img_lbl)
        self.set_active(self.is_active)

    def set_active(self, active: bool):
        self.is_active = active
        tokens = get_theme_tokens(self.theme)
        if active:
            self.setStyleSheet(f"""
                QFrame {{
                    border: 2.5px solid {tokens['accent']};
                    border-radius: 6px;
                    background: transparent;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame {{
                    border: 1px solid {tokens['card_border']};
                    border-radius: 6px;
                    background: transparent;
                }}
                QFrame:hover {{
                    border: 1.5px solid {tokens['accent_light']};
                }}
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.path)
        super().mousePressEvent(event)


class AppearanceView(QWidget):
    """
    Appearance configuration: Dark/Light theme, Blur effects, Shadows, and Wallpaper picker.
    """
    theme_changed = Signal(str)

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._thumb_widgets = []
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)

        # 1. Blue Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("appBanner")
        self.banner.setStyleSheet(f"""
            QFrame#appBanner {{
                background: {tokens['banner_bg']};
                border: 1px solid {tokens['banner_border']};
                border-radius: 12px;
            }}
        """)
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setStyleSheet(f"""
            QLabel {{
                background: {tokens['banner_icon_bg']};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("palette", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        self.title_lbl = QLabel(_("Appearance & Theme"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        b_layout.addWidget(self.title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 1. Theme Mode
        self.sec_theme = QLabel("Tema Modu")
        self.sec_theme.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_theme)

        card_theme = SettingCard(theme=self.theme)
        is_dark = (config.get("theme.mode", "dark") == "dark")
        self.sw_dark = ToggleSwitch(is_dark)
        self.sw_dark.toggled.connect(self._on_toggle_theme)
        row_theme = SettingRow("Karanlık Mod", "Koyu renk teması ve kontrastlı arayüz", self.sw_dark, theme=self.theme)
        card_theme.add_widget(row_theme)
        layout.addWidget(card_theme)

        # 2. Visual Effects
        self.sec_fx = QLabel("Görsel Efektler")
        self.sec_fx.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_fx)

        is_power_saver = (battery_service.power_profile == "power-saver")
        if is_power_saver:
            warn = QFrame()
            warn.setStyleSheet(f"""
                QFrame {{
                    background: {tokens['warning_bg']};
                    border: 1px solid {tokens['warning_border']};
                    border-radius: 6px;
                    padding: 8px 14px;
                }}
            """)
            w_layout = QHBoxLayout(warn)
            w_layout.setContentsMargins(8, 6, 8, 6)
            w_lbl = QLabel("Güç Tasarrufu modunda şeffaflık ve gölge efektleri pil ömrü için kapalıdır.")
            w_lbl.setStyleSheet(f"font-size: 12.5px; color: {tokens['warning']}; background: transparent; border: none;")
            w_layout.addWidget(w_lbl)
            layout.addWidget(warn)

        card_fx = SettingCard(theme=self.theme)
        is_blur = bool(config.get("theme.blurEnabled", True))
        self.sw_blur = ToggleSwitch(is_blur)
        self.sw_blur.setEnabled(not is_power_saver)
        self.sw_blur.toggled.connect(self._on_toggle_blur)
        row_blur = SettingRow("Şeffaflık ve Bulanıklık (Blur Efekti)", "Pencere ve panellerde gerçek zamanlı arka plan buzlu cam bulanıklaştırması", self.sw_blur, theme=self.theme)
        card_fx.add_widget(row_blur)
        card_fx.add_separator()

        intensity_frame = QFrame()
        intensity_frame.setStyleSheet("background: transparent; border: none;")
        int_layout = QHBoxLayout(intensity_frame)
        int_layout.setContentsMargins(0, 0, 0, 0)
        int_layout.setSpacing(10)

        int_desc = QLabel("Bulanıklık Yoğunluğu")
        int_desc.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        int_desc.setMinimumWidth(180)
        int_layout.addWidget(int_desc, 0, Qt.AlignVCenter)

        self.combo_blur_intensity = QComboBox()
        self.combo_blur_intensity.setFixedWidth(220)
        self.combo_blur_intensity.addItems([
            "Hafif (Low)",
            "Orta (Medium)",
            "Güçlü (High)",
            "Çok Güçlü (Very High)",
            "Maksimum (Ultra)"
        ])
        intensity_keys = ["low", "medium", "high", "very_high", "ultra"]
        current_intensity = config.get("wallpaper.blurIntensity", "very_high")
        current_idx = intensity_keys.index(current_intensity) if current_intensity in intensity_keys else 3
        self.combo_blur_intensity.setCurrentIndex(current_idx)
        self.combo_blur_intensity.setEnabled(is_blur and not is_power_saver)
        self.combo_blur_intensity.currentIndexChanged.connect(self._on_change_blur_intensity)
        self.combo_blur_intensity.setStyleSheet(f"""
            QComboBox {{
                background: {tokens['input_bg']};
                border: 1px solid {tokens['input_border']};
                color: {tokens['text_main']};
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 12.5px;
            }}
            QComboBox:hover {{
                border-color: {tokens['accent']};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            QComboBox::down-arrow {{
                image: none;
                border: none;
            }}
            QComboBox QAbstractItemView {{
                background: {tokens['card_bg']};
                border: 1px solid {tokens['card_border']};
                color: {tokens['text_main']};
                selection-background-color: {tokens['accent']};
                border-radius: 6px;
                padding: 4px;
            }}
        """)
        int_layout.addWidget(self.combo_blur_intensity, 0, Qt.AlignVCenter)

        card_fx.add_widget(intensity_frame)

        is_shadows = bool(config.get("theme.shadowsEnabled", True))
        self.sw_shadows = ToggleSwitch(is_shadows)
        self.sw_shadows.setEnabled(not is_power_saver)
        self.sw_shadows.toggled.connect(self._on_toggle_shadows)
        row_shadows = SettingRow("Pencere Gölgeleri", "Pencereler, bildirimler ve açılır menülerde derinlik gölgesi", self.sw_shadows, theme=self.theme)
        card_fx.add_widget(row_shadows)
        layout.addWidget(card_fx)

        # 3. Wallpaper Section
        sec_wp_row = QHBoxLayout()
        self.sec_wp = QLabel("Masaüstü Duvar Kağıdı")
        self.sec_wp.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        sec_wp_row.addWidget(self.sec_wp)
        sec_wp_row.addStretch(1)

        btn_browse = QPushButton("  Özel Resim Seç...")
        btn_browse.setIcon(SvgIconHelper.icon("image", tokens['btn_text'], 14))
        btn_browse.setIconSize(QSize(14, 14))
        btn_browse.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                min-height: 32px;
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12.5px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self._on_browse_wallpaper)
        sec_wp_row.addWidget(btn_browse)
        layout.addLayout(sec_wp_row)

        card_wp = SettingCard(theme=self.theme)
        wp_grid = QGridLayout()
        wp_grid.setSpacing(10)

        wallpapers = wallpaper_service.wallpapers
        curr_wp = wallpaper_service.current_wallpaper
        self._thumb_widgets.clear()

        seen_keys = set()
        unique_wps = []
        for wp in wallpapers:
            key = wp["name"].lower()
            if key not in seen_keys:
                seen_keys.add(key)
                unique_wps.append(wp)

        for idx, wp in enumerate(unique_wps):
            is_active = (wp["path"] == curr_wp or wp["name"] == Path(curr_wp).name)
            thumb = WallpaperThumbWidget(wp["name"], wp["path"], is_active, theme=self.theme)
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

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_toggle_theme(self, checked: bool):
        mode = "dark" if checked else "light"
        config.set("theme.mode", mode)
        self.theme = mode
        self.theme_changed.emit(mode)
        from src.vitre_shell.core.event_bus import bus
        bus.emit("theme_changed", mode)
        self.update_theme(mode)

    def _on_toggle_blur(self, checked: bool):
        config.set("theme.blurEnabled", checked)
        if hasattr(self, "combo_blur_intensity"):
            self.combo_blur_intensity.setEnabled(checked)

    def _on_change_blur_intensity(self, index: int):
        intensity_keys = ["low", "medium", "high", "very_high", "ultra"]
        if 0 <= index < len(intensity_keys):
            config.set("wallpaper.blurIntensity", intensity_keys[index])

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
