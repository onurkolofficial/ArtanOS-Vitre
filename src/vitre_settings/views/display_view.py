"""
Vitre Settings - Display & Multi-Monitor View (Ekran & Çözünürlük)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QSlider, QGridLayout
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QGuiApplication
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets.display_canvas import DisplayArrangementCanvas
from src.vitre_settings.widgets.dropdown import QVitreDropDown
from src.vitre_settings.widgets import QVitreSlider
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.brightness import brightness_service
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


class DisplayView(QWidget):
    """
    Display configuration: Multi-monitor arrangement, resolution, refresh rate (Hz), scale, night light, HDR.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.displays = self._detect_displays_list()
        self.selected_disp_id = self.displays[0]["id"] if self.displays else "display-1"
        self.display_mode = "extend"
        self.night_light_temp = 45
        self._init_ui()

    def _detect_displays_list(self):
        screens = QGuiApplication.screens()
        cur_bright = brightness_service.brightness
        nl_active = brightness_service.night_light_enabled
        if not screens:
            return [{
                "id": "display-1",
                "port": "eDP-1",
                "name": "Dahili Ekran (Laptop)",
                "num": 1,
                "isPrimary": True,
                "x": 50,
                "y": 55,
                "width": 160,
                "height": 95,
                "resolution": "1920x1080",
                "refreshRate": "144 Hz",
                "scale": "%100",
                "orientation": "landscape",
                "brightness": cur_bright,
                "hdr": False,
                "nightLight": nl_active,
                "colorProfile": "sRGB IEC61966-2.1",
                "availableResolutions": ["1920x1080 (16:9 - Önerilen)", "2560x1440 (2K QHD)", "1600x900 (16:9)", "1366x768 (16:9)", "1280x720 (HD)"],
                "availableRefreshRates": ["144 Hz", "120 Hz", "75 Hz", "60 Hz"],
                "availableScales": ["%100 (Varsayılan)", "%125", "%150", "%175", "%200"]
            }]
        
        res = []
        for idx, scr in enumerate(screens):
            geom = scr.geometry()
            res_str = f"{geom.width()}x{geom.height()}"
            res.append({
                "id": f"display-{idx+1}",
                "port": f"eDP-{idx+1}" if idx == 0 else f"HDMI-A-{idx}",
                "name": scr.name() or (f"Dahili Ekran" if idx == 0 else f"Harici Ekran {idx}"),
                "num": idx + 1,
                "isPrimary": (idx == 0),
                "x": 50 + idx * 180,
                "y": 55,
                "width": 160,
                "height": 95,
                "resolution": res_str,
                "refreshRate": f"{int(scr.refreshRate())} Hz" if scr.refreshRate() > 0 else "60 Hz",
                "scale": f"%{int(scr.devicePixelRatio() * 100)}",
                "orientation": "landscape",
                "brightness": cur_bright,
                "hdr": False,
                "nightLight": nl_active,
                "colorProfile": "sRGB IEC61966-2.1",
                "availableResolutions": [f"{res_str} (Önerilen)", "1920x1080 (16:9)", "1600x900 (16:9)", "1280x720 (HD)"],
                "availableRefreshRates": ["165 Hz", "144 Hz", "120 Hz", "75 Hz", "60 Hz"],
                "availableScales": ["%100 (Varsayılan)", "%125", "%150", "%175", "%200"]
            })
        return res

    def _get_current_display(self):
        return next((d for d in self.displays if d["id"] == self.selected_disp_id), self.displays[0])

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("displayBanner")
        self.banner.setStyleSheet(f"""
            QFrame#displayBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("display", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Display & Resolution"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Ekran çözünürlüğü, yenileme hızı, ölçekleme ve çoklu monitör yerleşimi"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        curr_disp = self._get_current_display()

        # 1. Header & Multi-Monitor Canvas
        sec_canvas = QLabel("Monitör Düzeni ve Yerleşimi")
        sec_canvas.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(sec_canvas)

        sub_canvas = QLabel("Monitörlerin masaüstündeki gerçek yerleşimini değiştirmek için kutuları serbestçe sürükleyin.")
        sub_canvas.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        layout.addWidget(sub_canvas)

        # Canvas Wrapper Card
        canvas_card = SettingCard(theme=self.theme)
        self.canvas = DisplayArrangementCanvas(self.displays, theme=self.theme)
        self.canvas.set_selected(self.selected_disp_id)
        self.canvas.display_selected.connect(self._on_display_selected)
        canvas_card.add_widget(self.canvas)

        # Canvas Actions Bar
        actions_bar = QHBoxLayout()
        tip_lbl = QLabel("İpucu: Monitörleri kenarlara yaklaştırarak manyetik olarak yapıştırabilirsiniz.")
        tip_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        actions_bar.addWidget(tip_lbl)
        actions_bar.addStretch(1)

        btn_detect = QPushButton("  Algıla")
        btn_detect.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                min-height: 28px;
                padding: 4px 12px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        btn_detect.setCursor(Qt.PointingHandCursor)
        btn_detect.setIcon(SvgIconHelper.fixed_icon("search", tokens['btn_text'], 13))
        btn_detect.setIconSize(QSize(13, 13))
        btn_detect.clicked.connect(self._on_detect_displays)
        actions_bar.addWidget(btn_detect)

        btn_apply = QPushButton("  Uygula")
        btn_apply.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['accent']};
                border: 1px solid {tokens['accent_light']};
                color: #ffffff;
                min-height: 28px;
                padding: 4px 14px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: #2563eb;
            }}
        """)
        btn_apply.setCursor(Qt.PointingHandCursor)
        btn_apply.setIcon(SvgIconHelper.fixed_icon("check", "#ffffff", 13))
        btn_apply.setIconSize(QSize(13, 13))
        btn_apply.clicked.connect(self._on_apply_displays)
        actions_bar.addWidget(btn_apply)

        canvas_card.add_widget(self._wrap_layout(actions_bar))
        layout.addWidget(canvas_card)

        # 2. Multi-Display Mode
        sec_mode = QLabel("Çoklu Ekran Modu")
        sec_mode.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(sec_mode)

        card_mode = SettingCard(theme=self.theme)
        combo_mode = QVitreDropDown(theme=self.theme)
        combo_mode.addItem("Masaüstünü bu ekranlara genişlet (Önerilen)", "extend")
        combo_mode.addItem("Ekranları yinele (Ayna / Duplicate)", "duplicate")
        combo_mode.addItem("Yalnızca 1. Ekran üzerinde göster", "only1")
        combo_mode.addItem("Yalnızca 2. Ekran üzerinde göster", "only2")
        row_mode = SettingRow("Ekranları Yönetme Biçimi", "Masaüstünün bağlı ekranlardaki çalışma şekli", combo_mode, theme=self.theme)
        card_mode.add_widget(row_mode)
        layout.addWidget(card_mode)

        # 3. Selected Display Settings
        sec_selected = QLabel(f"Seçili Monitör Ayarları: [{curr_disp.get('num', 1)}] {curr_disp.get('name')} ({curr_disp.get('port')})")
        sec_selected.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['accent']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(sec_selected)

        card_disp = SettingCard(theme=self.theme)

        # Primary Display
        self.sw_primary = ToggleSwitch(curr_disp.get("isPrimary", False), theme=self.theme)
        self.sw_primary.toggled.connect(self._on_toggle_primary)
        row_pri = SettingRow("Birincil (Ana) Ekran Yap", "Masaüstü paneli ve varsayılan pencereler bu ekranda açılır", self.sw_primary, theme=self.theme)
        card_disp.add_widget(row_pri)
        card_disp.add_separator()

        # Orientation
        combo_orient = QVitreDropDown(theme=self.theme)
        combo_orient.addItem("Yatay (Varsayılan)", "landscape")
        combo_orient.addItem("Dikey (90° Döndürülmüş)", "portrait")
        combo_orient.addItem("Yatay (Ters - 180°)", "landscape-flipped")
        combo_orient.addItem("Dikey (Ters - 270°)", "portrait-flipped")
        row_orient = SettingRow("Ekran Yönlendirmesi", "Yatay veya dikey ekran kullanım modu", combo_orient, theme=self.theme)
        card_disp.add_widget(row_orient)
        card_disp.add_separator()

        # Resolution
        combo_res = QVitreDropDown(theme=self.theme)
        for r in curr_disp.get("availableResolutions", []):
            combo_res.addItem(r)
        row_res = SettingRow("Ekran Çözünürlüğü", "Görüntü netliği ve piksel yoğunluğu", combo_res, theme=self.theme)
        card_disp.add_widget(row_res)
        card_disp.add_separator()

        # Refresh Rate
        combo_hz = QVitreDropDown(theme=self.theme)
        for hz in curr_disp.get("availableRefreshRates", []):
            combo_hz.addItem(hz)
        row_hz = SettingRow("Ekran Yenileme Hızı (Frekans)", "Hareket akıcılığı ve kare hızı (Hz) | VRR Destekli", combo_hz, theme=self.theme)
        card_disp.add_widget(row_hz)
        card_disp.add_separator()

        # Scale DPI
        combo_scale = QVitreDropDown(theme=self.theme)
        for sc in curr_disp.get("availableScales", []):
            combo_scale.addItem(sc)
        row_scale = SettingRow("Ekran Ölçekleme (DPI)", "Metin ve arayüz elemanlarının boyutu", combo_scale, theme=self.theme)
        card_disp.add_widget(row_scale)

        layout.addWidget(card_disp)

        # 4. Brightness, Night Light and HDR
        sec_color = QLabel("Parlaklık ve Renk Ayarları")
        sec_color.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(sec_color)

        card_color = SettingCard(theme=self.theme)

        # Brightness Slider
        bright_box = QHBoxLayout()
        bright_slider = QVitreSlider(Qt.Horizontal, theme=self.theme)
        bright_slider.setRange(10, 100)
        bright_slider.setValue(brightness_service.brightness)
        bright_slider.setStyleSheet("min-width: 200px;")
        bright_badge = QLabel(f"%{bright_slider.value()}")
        bright_badge.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
        bright_slider.valueChanged.connect(lambda v: (bright_badge.setText(f"%{v}"), brightness_service.set_brightness(v, show_osd=False), curr_disp.update({"brightness": v})))
        lbl_sun = QLabel()
        lbl_sun.setPixmap(SvgIconHelper.pixmap("sun", tokens['text_secondary'], 16))
        bright_box.addWidget(lbl_sun)
        bright_box.addWidget(bright_slider)
        bright_box.addWidget(bright_badge)
        row_bright = SettingRow("Monitör Parlaklığı", "Donanımsal arka aydınlatma seviyesi", self._wrap_layout(bright_box), theme=self.theme)
        card_color.add_widget(row_bright)
        card_color.add_separator()

        # Night Light Toggle
        is_nl_on = brightness_service.night_light_enabled
        self.sw_night = ToggleSwitch(is_nl_on, theme=self.theme)
        self.sw_night.toggled.connect(self._on_toggle_night_light)
        row_night = SettingRow("Gece Işığı (Mavi Işık Filtresi)", "Göz yorgunluğunu azaltmak için sıcak renk tonları kullanır", self.sw_night, theme=self.theme)
        card_color.add_widget(row_night)

        if is_nl_on:
            temp_box = QHBoxLayout()
            temp_slider = QVitreSlider(Qt.Horizontal, theme=self.theme)
            temp_slider.setRange(20, 90)
            temp_slider.setValue(self.night_light_temp)
            temp_slider.setStyleSheet("min-width: 200px;")
            temp_badge = QLabel(f"{self.night_light_temp * 50 + 2500}K")
            temp_badge.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['warning']}; min-width: 48px; background: transparent; border: none;")
            temp_slider.valueChanged.connect(lambda v: (
                setattr(self, 'night_light_temp', v),
                temp_badge.setText(f"{v * 50 + 2500}K"),
                brightness_service.set_night_light(True, v * 50 + 2500)
            ))
            lbl_moon = QLabel()
            lbl_moon.setPixmap(SvgIconHelper.pixmap("moon", tokens['text_secondary'], 16))
            temp_box.addWidget(lbl_moon)
            temp_box.addWidget(temp_slider)
            temp_box.addWidget(temp_badge)
            row_temp = SettingRow("Renk Sıcaklığı", "Gece ışığı renk tonu sıcaklığı", self._wrap_layout(temp_box), theme=self.theme)
            card_color.add_widget(row_temp)

        card_color.add_separator()

        # HDR Toggle
        self.sw_hdr = ToggleSwitch(curr_disp.get("hdr", False), theme=self.theme)
        self.sw_hdr.toggled.connect(lambda c: curr_disp.update({"hdr": c}))
        row_hdr = SettingRow("HDR (Yüksek Dinamik Aralık)", "10-bit derin renk ve yüksek kontrast desteği", self.sw_hdr, theme=self.theme)
        card_color.add_widget(row_hdr)

        layout.addWidget(card_color)

        # 5. Hardware Info
        sec_hw = QLabel("Donanım Bilgileri & Wayland labwc")
        sec_hw.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(sec_hw)

        card_hw = SettingCard(theme=self.theme)
        grid = QGridLayout()
        grid.setSpacing(8)
        hw_data = [
            ("Görüntü Sunucusu:", "Wayland (labwc DRM)"),
            ("Fiziksel Port:", curr_disp.get("port", "eDP-1")),
            ("Renk Profili:", curr_disp.get("colorProfile", "sRGB IEC61966-2.1")),
            ("VRR / FreeSync:", "Destekleniyor (Aktif)"),
        ]
        for idx, (label, val) in enumerate(hw_data):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            grid.addWidget(lbl, row, col)
            grid.addWidget(v, row, col + 1)
        card_hw.add_widget(self._wrap_layout(grid))
        layout.addWidget(card_hw)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_display_selected(self, disp_id: str):
        self.selected_disp_id = disp_id
        self._init_ui()

    def _on_detect_displays(self):
        self.canvas.update()

    def _on_apply_displays(self):
        self._init_ui()

    def _on_toggle_primary(self, checked: bool):
        for d in self.displays:
            d["isPrimary"] = (d["id"] == self.selected_disp_id) if checked else False
        self.canvas.update()

    def _on_toggle_night_light(self, checked: bool):
        brightness_service.set_night_light(checked, self.night_light_temp * 50 + 2500)
        self._init_ui()

