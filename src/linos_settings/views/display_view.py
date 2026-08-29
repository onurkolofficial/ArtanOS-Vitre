"""
LinOS Settings - Display & Multi-Monitor View (Ekran & Çözünürlük)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QSlider, QGridLayout
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QGuiApplication
from src.linos_settings.widgets.cards import SettingCard, SettingRow
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_settings.widgets.display_canvas import DisplayArrangementCanvas
from src.linos_shell.services.brightness import brightness_service
from src.linos_shell.i18n import _


class DisplayView(QWidget):
    """
    Display configuration: Multi-monitor arrangement, resolution, refresh rate (Hz), scale, night light, HDR.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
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
        icon_lbl.setPixmap(SvgIconHelper.pixmap("display", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("Display & Resolution"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

        curr_disp = self._get_current_display()

        # 1. Header & Multi-Monitor Canvas
        sec_canvas = QLabel("Monitör Düzeni ve Yerleşimi")
        sec_canvas.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        layout.addWidget(sec_canvas)

        sub_canvas = QLabel("Monitörlerin masaüstündeki gerçek yerleşimini değiştirmek için kutuları serbestçe sürükleyin.")
        sub_canvas.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
        layout.addWidget(sub_canvas)

        # Canvas Wrapper Card
        canvas_card = SettingCard()
        self.canvas = DisplayArrangementCanvas(self.displays)
        self.canvas.set_selected(self.selected_disp_id)
        self.canvas.display_selected.connect(self._on_display_selected)
        canvas_card.add_widget(self.canvas)

        # Canvas Actions Bar
        actions_bar = QHBoxLayout()
        tip_lbl = QLabel("💡 İpucu: Monitörleri kenarlara yaklaştırarak manyetik olarak yapıştırabilirsiniz.")
        tip_lbl.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
        actions_bar.addWidget(tip_lbl)
        actions_bar.addStretch(1)

        btn_detect = QPushButton("🔍 Algıla")
        btn_detect.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                color: #ffffff;
                min-height: 28px;
                    padding: 6px 12px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #3b82f6;
            }
        """)
        btn_detect.setCursor(Qt.PointingHandCursor)
        btn_detect.setIcon(SvgIconHelper.icon("search", "#ffffff", 14))
        btn_detect.setIconSize(QSize(14, 14))
        btn_detect.clicked.connect(self._on_detect_displays)
        actions_bar.addWidget(btn_detect)

        btn_apply = QPushButton("✓ Uygula")
        btn_apply.setStyleSheet("""
            QPushButton {
                background: #3b82f6;
                border: 1px solid #2563eb;
                color: #ffffff;
                min-height: 28px;
                    padding: 6px 12px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #2563eb;
            }
        """)
        btn_apply.setCursor(Qt.PointingHandCursor)
        btn_apply.setIcon(SvgIconHelper.icon("check", "#ffffff", 14))
        btn_apply.setIconSize(QSize(14, 14))
        btn_apply.clicked.connect(self._on_apply_displays)
        actions_bar.addWidget(btn_apply)

        canvas_card.add_widget(self._wrap_layout(actions_bar))
        layout.addWidget(canvas_card)

        # 2. Multi-Display Mode
        sec_mode = QLabel("Çoklu Ekran Modu")
        sec_mode.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_mode)

        card_mode = SettingCard()
        combo_mode = QComboBox()
        combo_mode.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 9px 14px;
                color: #ffffff;
                font-size: 12.5px;
                min-height: 22px;
                min-width: 240px;
            }
            QComboBox:hover {
                border-color: rgba(59, 130, 246, 0.40);
                background: rgba(255, 255, 255, 0.08);
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background: rgba(24, 24, 28, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: #3b82f6;
                selection-color: #ffffff;
                color: #e2e8f0;
                padding: 4px;
                border-radius: 6px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 28px;
                padding: 6px 10px;
                border-radius: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background: #3b82f6;
                color: #ffffff;
            }
        """)
        combo_mode.addItem("🖥️ Masaüstünü bu ekranlara genişlet (Önerilen)", "extend")
        combo_mode.addItem("👥 Ekranları yinele (Ayna / Duplicate)", "duplicate")
        combo_mode.addItem("1️⃣ Yalnızca 1 üzerinde göster", "only1")
        combo_mode.addItem("2️⃣ Yalnızca 2 üzerinde göster", "only2")
        row_mode = SettingRow("Ekranları Yönetme Biçimi", "Masaüstünün bağlı ekranlardaki çalışma şekli", combo_mode)
        card_mode.add_widget(row_mode)
        layout.addWidget(card_mode)

        # 3. Selected Display Settings
        sec_selected = QLabel(f"Seçili Monitör Ayarları: [{curr_disp.get('num', 1)}] {curr_disp.get('name')} ({curr_disp.get('port')})")
        sec_selected.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #60a5fa; margin-top: 4px;")
        layout.addWidget(sec_selected)

        card_disp = SettingCard()

        # Primary Display
        self.sw_primary = ToggleSwitch(curr_disp.get("isPrimary", False))
        self.sw_primary.toggled.connect(self._on_toggle_primary)
        row_pri = SettingRow("Birincil (Ana) Ekran Yap", "Masaüstü paneli ve varsayılan pencereler bu ekranda açılır", self.sw_primary)
        card_disp.add_widget(row_pri)
        card_disp.add_separator()

        # Orientation
        combo_orient = QComboBox()
        combo_orient.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 9px 14px;
                color: #ffffff;
                font-size: 12.5px;
                min-height: 22px;
                min-width: 180px;
            }
            QComboBox:hover {
                border-color: rgba(59, 130, 246, 0.40);
                background: rgba(255, 255, 255, 0.08);
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background: rgba(24, 24, 28, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: #3b82f6;
                selection-color: #ffffff;
                color: #e2e8f0;
                padding: 4px;
                border-radius: 6px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 28px;
                padding: 6px 10px;
                border-radius: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background: #3b82f6;
                color: #ffffff;
            }
        """)
        combo_orient.addItem("🔄 Yatay (Varsayılan)", "landscape")
        combo_orient.addItem("🔄 Dikey (90° Döndürülmüş)", "portrait")
        combo_orient.addItem("🔄 Yatay (Ters - 180°)", "landscape-flipped")
        combo_orient.addItem("🔄 Dikey (Ters - 270°)", "portrait-flipped")
        row_orient = SettingRow("Ekran Yönlendirmesi", "Yatay veya dikey ekran kullanım modu", combo_orient)
        card_disp.add_widget(row_orient)
        card_disp.add_separator()

        # Resolution
        combo_res = QComboBox()
        combo_res.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 9px 14px;
                color: #ffffff;
                font-size: 12.5px;
                min-height: 22px;
                min-width: 220px;
            }
            QComboBox:hover {
                border-color: rgba(59, 130, 246, 0.40);
                background: rgba(255, 255, 255, 0.08);
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background: rgba(24, 24, 28, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: #3b82f6;
                selection-color: #ffffff;
                color: #e2e8f0;
                padding: 4px;
                border-radius: 6px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 28px;
                padding: 6px 10px;
                border-radius: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background: #3b82f6;
                color: #ffffff;
            }
        """)
        for r in curr_disp.get("availableResolutions", []):
            combo_res.addItem(r)
        row_res = SettingRow("Ekran Çözünürlüğü", "Görüntü netliği ve piksel yoğunluğu", combo_res)
        card_disp.add_widget(row_res)
        card_disp.add_separator()

        # Refresh Rate
        combo_hz = QComboBox()
        combo_hz.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 9px 14px;
                color: #ffffff;
                font-size: 12.5px;
                min-height: 22px;
                min-width: 120px;
            }
            QComboBox:hover {
                border-color: rgba(59, 130, 246, 0.40);
                background: rgba(255, 255, 255, 0.08);
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background: rgba(24, 24, 28, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: #3b82f6;
                selection-color: #ffffff;
                color: #e2e8f0;
                padding: 4px;
                border-radius: 6px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 28px;
                padding: 6px 10px;
                border-radius: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background: #3b82f6;
                color: #ffffff;
            }
        """)
        for hz in curr_disp.get("availableRefreshRates", []):
            combo_hz.addItem(hz)
        row_hz = SettingRow("Ekran Yenileme Hızı (Frekans)", "Hareket akıcılığı ve kare hızı (Hz) • VRR Destekli", combo_hz)
        card_disp.add_widget(row_hz)
        card_disp.add_separator()

        # Scale DPI
        combo_scale = QComboBox()
        combo_scale.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 9px 14px;
                color: #ffffff;
                font-size: 12.5px;
                min-height: 22px;
                min-width: 140px;
            }
            QComboBox:hover {
                border-color: rgba(59, 130, 246, 0.40);
                background: rgba(255, 255, 255, 0.08);
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background: rgba(24, 24, 28, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: #3b82f6;
                selection-color: #ffffff;
                color: #e2e8f0;
                padding: 4px;
                border-radius: 6px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 28px;
                padding: 6px 10px;
                border-radius: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background: #3b82f6;
                color: #ffffff;
            }
        """)
        for sc in curr_disp.get("availableScales", []):
            combo_scale.addItem(sc)
        row_scale = SettingRow("Ekran Ölçekleme (DPI)", "Metin ve arayüz elemanlarının boyutu", combo_scale)
        card_disp.add_widget(row_scale)

        layout.addWidget(card_disp)

        # 4. Brightness, Night Light and HDR
        sec_color = QLabel("Parlaklık ve Renk Ayarları")
        sec_color.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_color)

        card_color = SettingCard()

        # Brightness Slider
        bright_box = QHBoxLayout()
        bright_slider = QSlider(Qt.Horizontal)
        bright_slider.setRange(10, 100)
        bright_slider.setValue(brightness_service.brightness)
        bright_slider.setStyleSheet("min-width: 200px;")
        bright_badge = QLabel(f"%{bright_slider.value()}")
        bright_badge.setStyleSheet("font-size: 12px; font-weight: bold; color: #ffffff; min-width: 38px;")
        bright_slider.valueChanged.connect(lambda v: (bright_badge.setText(f"%{v}"), brightness_service.set_brightness(v, show_osd=False), curr_disp.update({"brightness": v})))
        bright_box.addWidget(QLabel("☀️"))
        bright_box.addWidget(bright_slider)
        bright_box.addWidget(bright_badge)
        row_bright = SettingRow("Monitör Parlaklığı", "Donanımsal arka aydınlatma seviyesi", self._wrap_layout(bright_box))
        card_color.add_widget(row_bright)
        card_color.add_separator()

        # Night Light Toggle
        is_nl_on = brightness_service.night_light_enabled
        self.sw_night = ToggleSwitch(is_nl_on)
        self.sw_night.toggled.connect(self._on_toggle_night_light)
        row_night = SettingRow("Gece Işığı (Mavi Işık Filtresi)", "Göz yorgunluğunu azaltmak için sıcak renk tonları kullanır", self.sw_night)
        card_color.add_widget(row_night)

        if is_nl_on:
            temp_box = QHBoxLayout()
            temp_slider = QSlider(Qt.Horizontal)
            temp_slider.setRange(20, 90)
            temp_slider.setValue(self.night_light_temp)
            temp_slider.setStyleSheet("min-width: 200px;")
            temp_badge = QLabel(f"{self.night_light_temp * 50 + 2500}K")
            temp_badge.setStyleSheet("font-size: 12.5px; font-weight: bold; color: #fbbf24; min-width: 48px;")
            temp_slider.valueChanged.connect(lambda v: (
                setattr(self, 'night_light_temp', v),
                temp_badge.setText(f"{v * 50 + 2500}K"),
                brightness_service.set_night_light(True, v * 50 + 2500)
            ))
            temp_box.addWidget(QLabel("🌙"))
            temp_box.addWidget(temp_slider)
            temp_box.addWidget(temp_badge)
            row_temp = SettingRow("Renk Sıcaklığı", "Gece ışığı renk tonu sıcaklığı", self._wrap_layout(temp_box))
            card_color.add_widget(row_temp)

        card_color.add_separator()

        # HDR Toggle
        self.sw_hdr = ToggleSwitch(curr_disp.get("hdr", False))
        self.sw_hdr.toggled.connect(lambda c: curr_disp.update({"hdr": c}))
        row_hdr = SettingRow("HDR (Yüksek Dinamik Aralık)", "10-bit derin renk ve yüksek kontrast desteği", self.sw_hdr)
        card_color.add_widget(row_hdr)

        layout.addWidget(card_color)

        # 5. Hardware Info
        sec_hw = QLabel("Donanım Bilgileri & Wayland labwc")
        sec_hw.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_hw)

        card_hw = SettingCard()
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
            lbl.setStyleSheet("font-size: 12px; color: #a1a1aa;")
            v = QLabel(val)
            v.setStyleSheet("font-size: 12px; color: #ffffff;")
            grid.addWidget(lbl, row, col)
            grid.addWidget(v, row, col + 1)
        card_hw.add_widget(self._wrap_layout(grid))
        layout.addWidget(card_hw)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _on_display_selected(self, disp_id: str):
        self.selected_disp_id = disp_id
        self._init_ui()

    def _on_detect_displays(self):
        # Trigger canvas update / highlight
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

