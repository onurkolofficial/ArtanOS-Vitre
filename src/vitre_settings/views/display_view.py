"""
Vitre Settings - Display & Multi-Monitor View (Ekran & Çözünürlük)
"""

from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QGuiApplication
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid, VitreButton, VitreText, VitreDropDown, VitreSlider
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow
from src.vitre_settings.layouts.switches import ToggleSwitch
from src.vitre_settings.layouts.display_canvas import DisplayArrangementCanvas
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.brightness import brightness_service
from src.vitre_shell.core.config import config
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class DisplayView(QWidget):
    """
    Display configuration: Multi-monitor arrangement, resolution, refresh rate (Hz), scale, night light, HDR.
    Supports dynamic in-place retranslation and theme updating without layout recreation.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.displays = self._detect_displays_list()
        self.selected_disp_id = self.displays[0]["id"] if self.displays else "display-1"
        self.display_mode = "extend"
        nl_temp_k = int(config.get("display.nightLightTemp", brightness_service.night_light_temp))
        self.night_light_temp = max(20, min(90, (nl_temp_k - 2500) // 50))
        self._init_ui()
        try:
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("night_light_changed", self._on_external_night_light_changed)
            bus.on("brightness_changed", self._on_external_brightness_changed)
        except Exception:
            pass

    def _on_external_night_light_changed(self, data=None):
        if not isinstance(data, dict):
            return
        nl_on = bool(data.get("enabled", brightness_service.night_light_enabled))
        if hasattr(self, "sw_nl") and self.sw_nl and self.sw_nl.isChecked() != nl_on:
            self.sw_nl.blockSignals(True)
            self.sw_nl.setChecked(nl_on)
            self.sw_nl.blockSignals(False)
            if hasattr(self, "row_temp") and self.row_temp:
                self.row_temp.setVisible(nl_on)

    def _on_external_brightness_changed(self, data=None):
        if not isinstance(data, dict):
            return
        val = int(data.get("brightness", brightness_service.brightness))
        if hasattr(self, "slider_bright") and self.slider_bright and self.slider_bright.value() != val:
            self.slider_bright.blockSignals(True)
            self.slider_bright.setValue(val)
            self.slider_bright.blockSignals(False)
            if hasattr(self, "bright_badge") and self.bright_badge:
                self.bright_badge.setText(f"%{val}")

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui(lang_code)

    def _detect_displays_list(self):
        screens = QGuiApplication.screens()
        cur_bright = int(config.get("display.brightness", brightness_service.brightness))
        nl_active = bool(config.get("display.nightLight", brightness_service.night_light_enabled))
        hdr_active = bool(config.get("display.hdr", False))
        if not screens:
            return [{
                "id": "display-1",
                "port": "eDP-1",
                "name": _("Internal Display (Laptop)"),
                "num": 1,
                "isPrimary": True,
                "x": 50,
                "y": 40,
                "w": 280,
                "h": 160,
                "resolution": "1920x1080",
                "hz": "60 Hz",
                "scale": "%100",
                "orientation": "Landscape",
                "brightness": cur_bright,
                "nightLight": nl_active,
                "hdr": hdr_active,
                "colorProfile": "BT.2020 Wide Color Gamut (HDR10)" if hdr_active else "sRGB IEC61966-2.1",
                "availableResolutions": [f"1920x1080 (16:9 - {_('Recommended')})", "2560x1440 (2K QHD)", "1600x900 (16:9)", "1366x768 (16:9)", "1280x720 (HD)"],
                "availableRefreshRates": ["144 Hz", "120 Hz", "75 Hz", "60 Hz"],
                "availableScales": [f"%100 ({_('Default')})", "%125", "%150", "%175", "%200"]
            }]

        res = []
        for idx, scr in enumerate(screens):
            geom = scr.geometry()
            res_str = f"{geom.width()}x{geom.height()}"
            res.append({
                "id": f"display-{idx+1}",
                "port": f"eDP-{idx+1}" if idx == 0 else f"HDMI-A-{idx}",
                "name": scr.name() or (_("Internal Display") if idx == 0 else f"{_('External Display')} {idx}"),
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
                "availableResolutions": [f"{res_str} ({_('Recommended')})", "1920x1080 (16:9)", "1600x900 (16:9)", "1280x720 (HD)"],
                "availableRefreshRates": ["165 Hz", "144 Hz", "120 Hz", "75 Hz", "60 Hz"],
                "availableScales": [f"%100 ({_('Default')})", "%125", "%150", "%175", "%200"]
            })
        return res

    def _get_current_display(self):
        return next((d for d in self.displays if d["id"] == self.selected_disp_id), self.displays[0])

    def _update_selected_display_header(self):
        if hasattr(self, "sec_selected"):
            curr = self._get_current_display()
            prefix = _("Selected Display Settings")
            self.sec_selected.setText(f"{prefix}: [{curr.get('num', 1)}] {curr.get('name')} ({curr.get('port')})")

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _init_ui(self):
        if self.layout() is not None:
            self.retranslate_ui()
            return

        layout = VitreLayout.vertical(self, spacing=12, margins=(0, 0, 0, 0))

        tokens = get_theme_tokens(self.theme)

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
        b_layout = VitreLayout.horizontal(self.banner, spacing=16, margins=(18, 18, 18, 18))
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
        info_col = VitreLayout.vertical(spacing=2)
        self.title_lbl = QLabel(_("Display & Resolution"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Display resolution, refresh rate, scaling and multi-monitor layout"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Multi-Monitor Canvas Section
        self.sec_canvas = QLabel(_("Multi-Monitor Arrangement"))
        self.sec_canvas.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_canvas)

        self.sub_canvas = QLabel(_("Drag displays freely to match their physical arrangement on your desk."))
        self.sub_canvas.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        layout.addWidget(self.sub_canvas)

        # Canvas Wrapper Card
        self.canvas_card = SettingCard(theme=self.theme)
        self.canvas = DisplayArrangementCanvas(self.displays, theme=self.theme)
        self.canvas.set_selected(self.selected_disp_id)
        self.canvas.display_selected.connect(self._on_display_selected)
        self.canvas_card.add_widget(self.canvas)

        # Canvas Actions Bar
        actions_bar = VitreLayout.horizontal()
        self.tip_lbl = QLabel(_("Tip: Drag displays close to edges to snap them magnetically."))
        self.tip_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        actions_bar.addWidget(self.tip_lbl)
        actions_bar.addStretch(1)

        self.btn_detect = QPushButton()
        self.btn_detect.setText("  " + format_btn_text(_("Detect")))
        self.btn_detect.setStyleSheet(f"""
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
        self.btn_detect.setCursor(Qt.PointingHandCursor)
        self.btn_detect.setIcon(SvgIconHelper.fixed_icon("search", tokens['btn_text'], 13))
        self.btn_detect.setIconSize(QSize(13, 13))
        self.btn_detect.clicked.connect(self._on_detect_displays)
        actions_bar.addWidget(self.btn_detect)

        self.btn_apply = QPushButton()
        self.btn_apply.setText("  " + format_btn_text(_("Apply")))
        self.btn_apply.setStyleSheet(f"""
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
        self.btn_apply.setCursor(Qt.PointingHandCursor)
        self.btn_apply.setIcon(SvgIconHelper.fixed_icon("check", "#ffffff", 13))
        self.btn_apply.setIconSize(QSize(13, 13))
        self.btn_apply.clicked.connect(self._on_apply_displays)
        actions_bar.addWidget(self.btn_apply)

        self.canvas_card.add_widget(self._wrap_layout(actions_bar))
        layout.addWidget(self.canvas_card)

        # 3. Multi-Display Mode Section
        self.sec_mode = QLabel(_("Multi-Display Mode"))
        self.sec_mode.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_mode)

        self.card_mode = SettingCard(theme=self.theme)
        self.combo_mode = VitreDropDown(theme=self.theme)
        self.combo_mode.addItem(_("Extend desktop across these displays (Recommended)"), "extend")
        self.combo_mode.addItem(_("Duplicate these displays (Mirror)"), "duplicate")
        self.combo_mode.addItem(_("Show only on display 1"), "only1")
        self.combo_mode.addItem(_("Show only on display 2"), "only2")
        self.row_mode = SettingRow(
            _("Display Management Mode"),
            _("How the desktop behaves across connected displays"),
            self.combo_mode,
            theme=self.theme
        )
        self.card_mode.add_widget(self.row_mode)
        layout.addWidget(self.card_mode)

        # 4. Selected Display Settings Section
        curr_disp = self._get_current_display()
        self.sec_selected = QLabel()
        self._update_selected_display_header()
        self.sec_selected.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['accent']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_selected)

        self.card_disp = SettingCard(theme=self.theme)

        # Primary Display
        self.sw_primary = ToggleSwitch(curr_disp.get("isPrimary", False), theme=self.theme)
        self.sw_primary.toggled.connect(self._on_toggle_primary)
        self.row_pri = SettingRow(
            _("Make Primary Display"),
            _("Desktop panel and default windows will open on this screen"),
            self.sw_primary,
            theme=self.theme
        )
        self.card_disp.add_widget(self.row_pri)
        self.card_disp.add_separator()

        # Orientation
        self.combo_orient = VitreDropDown(theme=self.theme)
        self.combo_orient.addItem(_("Landscape (Default)"), "landscape")
        self.combo_orient.addItem(_("Portrait (Rotated 90°)"), "portrait")
        self.combo_orient.addItem(_("Landscape (Flipped - 180°)"), "landscape-flipped")
        self.combo_orient.addItem(_("Portrait (Flipped - 270°)"), "portrait-flipped")
        self.row_orient = SettingRow(
            _("Orientation"),
            _("Landscape or portrait display usage mode"),
            self.combo_orient,
            theme=self.theme
        )
        self.card_disp.add_widget(self.row_orient)
        self.card_disp.add_separator()

        # Resolution
        self.combo_res = VitreDropDown(theme=self.theme)
        for r in curr_disp.get("availableResolutions", []):
            self.combo_res.addItem(r)
        self.row_res = SettingRow(
            _("Resolution"),
            _("Visual clarity and pixel density"),
            self.combo_res,
            theme=self.theme
        )
        self.card_disp.add_widget(self.row_res)
        self.card_disp.add_separator()

        # Refresh Rate
        self.combo_hz = VitreDropDown(theme=self.theme)
        for hz in curr_disp.get("availableRefreshRates", []):
            self.combo_hz.addItem(hz)
        self.row_hz = SettingRow(
            _("Refresh Rate"),
            _("Motion smoothness and frame rate (Hz) | VRR Supported"),
            self.combo_hz,
            theme=self.theme
        )
        self.card_disp.add_widget(self.row_hz)
        self.card_disp.add_separator()

        # Scale DPI
        self.combo_scale = VitreDropDown(theme=self.theme)
        for sc in curr_disp.get("availableScales", []):
            self.combo_scale.addItem(sc)
        self.row_scale = SettingRow(
            _("Scale (DPI)"),
            _("Size of text and interface elements"),
            self.combo_scale,
            theme=self.theme
        )
        self.card_disp.add_widget(self.row_scale)
        layout.addWidget(self.card_disp)

        # 5. Brightness, Night Light and HDR Section
        self.sec_color = QLabel(_("Brightness & Color Settings"))
        self.sec_color.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_color)

        self.card_color = SettingCard(theme=self.theme)

        # Brightness Slider
        bright_box = VitreLayout.horizontal()
        self.bright_slider = VitreSlider(Qt.Horizontal, theme=self.theme)
        self.bright_slider.setRange(10, 100)
        self.bright_slider.setValue(brightness_service.brightness)
        self.bright_slider.setStyleSheet("min-width: 200px;")
        self.bright_badge = QLabel(f"%{self.bright_slider.value()}")
        self.bright_badge.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
        self.bright_slider.valueChanged.connect(self._on_brightness_changed)
        self.lbl_sun = QLabel()
        self.lbl_sun.setPixmap(SvgIconHelper.pixmap("sun", tokens['text_secondary'], 16))
        bright_box.addWidget(self.lbl_sun)
        bright_box.addWidget(self.bright_slider)
        bright_box.addWidget(self.bright_badge)
        self.row_bright = SettingRow(
            _("Monitor Brightness"),
            _("Hardware backlight illumination level"),
            self._wrap_layout(bright_box),
            theme=self.theme
        )
        self.card_color.add_widget(self.row_bright)
        self.card_color.add_separator()

        # Night Light Toggle
        is_nl_on = brightness_service.night_light_enabled
        self.sw_night = ToggleSwitch(is_nl_on, theme=self.theme)
        self.sw_night.toggled.connect(self._on_toggle_night_light)
        self.row_night = SettingRow(
            _("Night Light (Blue Light Filter)"),
            _("Uses warmer colors to reduce eye strain"),
            self.sw_night,
            theme=self.theme
        )
        self.card_color.add_widget(self.row_night)

        # Color Temperature Slider
        temp_box = VitreLayout.horizontal()
        self.temp_slider = VitreSlider(Qt.Horizontal, theme=self.theme)
        self.temp_slider.setRange(20, 90)
        self.temp_slider.setValue(self.night_light_temp)
        self.temp_slider.setStyleSheet("min-width: 200px;")
        self.temp_badge = QLabel(f"{self.night_light_temp * 50 + 2500}K")
        self.temp_badge.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['warning']}; min-width: 48px; background: transparent; border: none;")
        self.temp_slider.valueChanged.connect(self._on_temp_changed)
        self.lbl_moon = QLabel()
        self.lbl_moon.setPixmap(SvgIconHelper.pixmap("moon", tokens['text_secondary'], 16))
        temp_box.addWidget(self.lbl_moon)
        temp_box.addWidget(self.temp_slider)
        temp_box.addWidget(self.temp_badge)
        self.row_temp = SettingRow(
            _("Color Temperature"),
            _("Night light warmth and color temperature"),
            self._wrap_layout(temp_box),
            theme=self.theme
        )
        self.card_color.add_widget(self.row_temp)
        self.row_temp.setVisible(is_nl_on)
        self.card_color.add_separator()

        # HDR Toggle
        is_hdr_on = bool(config.get("display.hdr", curr_disp.get("hdr", False)))
        self.sw_hdr = ToggleSwitch(is_hdr_on, theme=self.theme)
        self.sw_hdr.toggled.connect(self._on_toggle_hdr)
        self.row_hdr = SettingRow(
            _("HDR"),
            _("10-bit deep color and high dynamic range support"),
            self.sw_hdr,
            theme=self.theme
        )
        self.card_color.add_widget(self.row_hdr)

        # HDR Intensity / Boost Slider
        hdr_intensity_box = VitreLayout.horizontal()
        self.hdr_slider = VitreSlider(Qt.Horizontal, theme=self.theme)
        self.hdr_slider.setRange(10, 100)
        self.hdr_slider.setValue(brightness_service.hdr_intensity)
        self.hdr_slider.setStyleSheet("min-width: 200px;")
        self.hdr_badge = QLabel(f"%{self.hdr_slider.value()}")
        self.hdr_badge.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['accent']}; min-width: 38px; background: transparent; border: none;")
        self.hdr_slider.valueChanged.connect(self._on_hdr_intensity_changed)
        self.lbl_hdr_icon = QLabel()
        self.lbl_hdr_icon.setPixmap(SvgIconHelper.pixmap("display", tokens['text_secondary'], 16))
        hdr_intensity_box.addWidget(self.lbl_hdr_icon)
        hdr_intensity_box.addWidget(self.hdr_slider)
        hdr_intensity_box.addWidget(self.hdr_badge)
        self.row_hdr_intensity = SettingRow(
            _("HDR Level"),
            _("Adjust dynamic range brightness and color vibrance boost"),
            self._wrap_layout(hdr_intensity_box),
            theme=self.theme
        )
        self.card_color.add_widget(self.row_hdr_intensity)
        self.row_hdr_intensity.setVisible(is_hdr_on)

        layout.addWidget(self.card_color)

        # 6. Hardware Info Section
        self.sec_hw = QLabel(_("Hardware Information & Wayland Arvit"))
        self.sec_hw.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_hw)

        self.card_hw = SettingCard(theme=self.theme)
        grid = VitreLayout.grid(spacing=8)

        self.lbl_hw_server = QLabel(f"<b>{_('Display Server:')}</b>")
        self.lbl_hw_server.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.val_hw_server = QLabel("Wayland (Arvit DRM)")
        self.val_hw_server.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
        grid.addWidget(self.lbl_hw_server, 0, 0)
        grid.addWidget(self.val_hw_server, 0, 1)

        self.lbl_hw_port = QLabel(f"<b>{_('Physical Port:')}</b>")
        self.lbl_hw_port.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.val_hw_port = QLabel(curr_disp.get("port", "eDP-1"))
        self.val_hw_port.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
        grid.addWidget(self.lbl_hw_port, 0, 2)
        grid.addWidget(self.val_hw_port, 0, 3)

        self.lbl_hw_profile = QLabel(f"<b>{_('Color Profile:')}</b>")
        self.lbl_hw_profile.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.val_hw_profile = QLabel(curr_disp.get("colorProfile", "sRGB IEC61966-2.1"))
        self.val_hw_profile.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
        grid.addWidget(self.lbl_hw_profile, 1, 0)
        grid.addWidget(self.val_hw_profile, 1, 1)

        self.lbl_hw_vrr = QLabel(f"<b>{_('VRR / FreeSync:')}</b>")
        self.lbl_hw_vrr.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.val_hw_vrr = QLabel(_("Supported (Active)"))
        self.val_hw_vrr.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
        grid.addWidget(self.lbl_hw_vrr, 1, 2)
        grid.addWidget(self.val_hw_vrr, 1, 3)

        self.card_hw.add_widget(self._wrap_layout(grid))
        layout.addWidget(self.card_hw)

        layout.addStretch(1)

    def retranslate_ui(self, lang_code: str = None):
        """Retranslates all labels, dropdown options and descriptions in-place."""
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Display & Resolution"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Display resolution, refresh rate, scaling and multi-monitor layout"))

        # Canvas Section
        if hasattr(self, "sec_canvas"):
            self.sec_canvas.setText(_("Multi-Monitor Arrangement"))
        if hasattr(self, "sub_canvas"):
            self.sub_canvas.setText(_("Drag displays freely to match their physical arrangement on your desk."))
        if hasattr(self, "tip_lbl"):
            self.tip_lbl.setText(_("Tip: Drag displays close to edges to snap them magnetically."))
        if hasattr(self, "btn_detect"):
            self.btn_detect.setText("  " + format_btn_text(_("Detect")))
        if hasattr(self, "btn_apply"):
            self.btn_apply.setText("  " + format_btn_text(_("Apply")))

        # Multi-Display Mode Section
        if hasattr(self, "sec_mode"):
            self.sec_mode.setText(_("Multi-Display Mode"))
        if hasattr(self, "row_mode"):
            self.row_mode.retranslate_ui(
                _("Display Management Mode"),
                _("How the desktop behaves across connected displays")
            )
        if hasattr(self, "combo_mode"):
            idx = self.combo_mode.currentIndex()
            self.combo_mode.setItemText(0, _("Extend desktop across these displays (Recommended)"))
            self.combo_mode.setItemText(1, _("Duplicate these displays (Mirror)"))
            self.combo_mode.setItemText(2, _("Show only on display 1"))
            self.combo_mode.setItemText(3, _("Show only on display 2"))
            if idx >= 0:
                self.combo_mode.setCurrentIndex(idx)

        # Selected Display Section
        self._update_selected_display_header()
        if hasattr(self, "row_pri"):
            self.row_pri.retranslate_ui(
                _("Make Primary Display"),
                _("Desktop panel and default windows will open on this screen")
            )
        if hasattr(self, "row_orient"):
            self.row_orient.retranslate_ui(
                _("Orientation"),
                _("Landscape or portrait display usage mode")
            )
        if hasattr(self, "combo_orient"):
            idx_o = self.combo_orient.currentIndex()
            self.combo_orient.setItemText(0, _("Landscape (Default)"))
            self.combo_orient.setItemText(1, _("Portrait (Rotated 90°)"))
            self.combo_orient.setItemText(2, _("Landscape (Flipped - 180°)"))
            self.combo_orient.setItemText(3, _("Portrait (Flipped - 270°)"))
            if idx_o >= 0:
                self.combo_orient.setCurrentIndex(idx_o)

        if hasattr(self, "row_res"):
            self.row_res.retranslate_ui(
                _("Resolution"),
                _("Visual clarity and pixel density")
            )
        if hasattr(self, "row_hz"):
            self.row_hz.retranslate_ui(
                _("Refresh Rate"),
                _("Motion smoothness and frame rate (Hz) | VRR Supported")
            )
        if hasattr(self, "row_scale"):
            self.row_scale.retranslate_ui(
                _("Scale (DPI)"),
                _("Size of text and interface elements")
            )

        # Update availableResolutions / availableScales labels in memory
        for d in self.displays:
            res_str = d.get("resolution", "1920x1080")
            d["availableResolutions"] = [
                f"{res_str} ({_('Recommended')})",
                "1920x1080 (16:9)",
                "1600x900 (16:9)",
                "1280x720 (HD)"
            ]
            d["availableScales"] = [
                f"%100 ({_('Default')})",
                "%125",
                "%150",
                "%175",
                "%200"
            ]

        self._update_selected_display_form()

        # Brightness & Color Section
        if hasattr(self, "sec_color"):
            self.sec_color.setText(_("Brightness & Color Settings"))
        if hasattr(self, "row_bright"):
            self.row_bright.retranslate_ui(
                _("Monitor Brightness"),
                _("Hardware backlight illumination level")
            )
        if hasattr(self, "row_night"):
            self.row_night.retranslate_ui(
                _("Night Light (Blue Light Filter)"),
                _("Uses warmer colors to reduce eye strain")
            )
        if hasattr(self, "row_temp"):
            self.row_temp.retranslate_ui(
                _("Color Temperature"),
                _("Night light warmth and color temperature")
            )
        if hasattr(self, "row_hdr"):
            self.row_hdr.retranslate_ui(
                _("HDR"),
                _("10-bit deep color and high dynamic range support")
            )
        if hasattr(self, "row_hdr_intensity"):
            self.row_hdr_intensity.retranslate_ui(
                _("HDR Level"),
                _("Adjust dynamic range brightness and color vibrance boost")
            )

        # Hardware Info Section
        if hasattr(self, "sec_hw"):
            self.sec_hw.setText(_("Hardware Information & Wayland Arvit"))
        if hasattr(self, "lbl_hw_server"):
            self.lbl_hw_server.setText(f"<b>{_('Display Server:')}</b>")
        if hasattr(self, "lbl_hw_port"):
            self.lbl_hw_port.setText(f"<b>{_('Physical Port:')}</b>")
        if hasattr(self, "lbl_hw_profile"):
            self.lbl_hw_profile.setText(f"<b>{_('Color Profile:')}</b>")
        if hasattr(self, "lbl_hw_vrr"):
            self.lbl_hw_vrr.setText(f"<b>{_('VRR / FreeSync:')}</b>")
        if hasattr(self, "val_hw_vrr"):
            self.val_hw_vrr.setText(_("Supported (Active)"))

        if hasattr(self, "canvas"):
            self.canvas.update()

    def update_theme(self, theme=None):
        """Live theme update without destroying the widget layout."""
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#displayBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("display", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "sec_canvas"):
            self.sec_canvas.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        if hasattr(self, "sub_canvas"):
            self.sub_canvas.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        if hasattr(self, "tip_lbl"):
            self.tip_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")

        if hasattr(self, "btn_detect"):
            self.btn_detect.setStyleSheet(f"""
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
            self.btn_detect.setIcon(SvgIconHelper.fixed_icon("search", tokens['btn_text'], 13))

        if hasattr(self, "btn_apply"):
            self.btn_apply.setStyleSheet(f"""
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
            self.btn_apply.setIcon(SvgIconHelper.fixed_icon("check", "#ffffff", 13))

        if hasattr(self, "canvas_card"):
            self.canvas_card.update_theme(self.theme)
        if hasattr(self, "canvas"):
            self.canvas.update_theme(self.theme)

        if hasattr(self, "sec_mode"):
            self.sec_mode.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "card_mode"):
            self.card_mode.update_theme(self.theme)
        if hasattr(self, "combo_mode"):
            self.combo_mode.update_theme(self.theme)

        if hasattr(self, "sec_selected"):
            self.sec_selected.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['accent']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "card_disp"):
            self.card_disp.update_theme(self.theme)
        if hasattr(self, "sw_primary"):
            self.sw_primary.update_theme(self.theme)
        if hasattr(self, "combo_orient"):
            self.combo_orient.update_theme(self.theme)
        if hasattr(self, "combo_res"):
            self.combo_res.update_theme(self.theme)
        if hasattr(self, "combo_hz"):
            self.combo_hz.update_theme(self.theme)
        if hasattr(self, "combo_scale"):
            self.combo_scale.update_theme(self.theme)

        if hasattr(self, "sec_color"):
            self.sec_color.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "card_color"):
            self.card_color.update_theme(self.theme)
        if hasattr(self, "bright_slider"):
            self.bright_slider.update_theme(self.theme)
        if hasattr(self, "bright_badge"):
            self.bright_badge.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
        if hasattr(self, "lbl_sun"):
            self.lbl_sun.setPixmap(SvgIconHelper.pixmap("sun", tokens['text_secondary'], 16))
        if hasattr(self, "sw_night"):
            self.sw_night.update_theme(self.theme)
        if hasattr(self, "temp_slider"):
            self.temp_slider.update_theme(self.theme)
        if hasattr(self, "temp_badge"):
            self.temp_badge.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['warning']}; min-width: 48px; background: transparent; border: none;")
        if hasattr(self, "lbl_moon"):
            self.lbl_moon.setPixmap(SvgIconHelper.pixmap("moon", tokens['text_secondary'], 16))
        if hasattr(self, "sw_hdr"):
            self.sw_hdr.update_theme(self.theme)
        if hasattr(self, "hdr_slider"):
            self.hdr_slider.update_theme(self.theme)

        if hasattr(self, "sec_hw"):
            self.sec_hw.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "card_hw"):
            self.card_hw.update_theme(self.theme)
        for lbl in [getattr(self, "lbl_hw_server", None), getattr(self, "lbl_hw_port", None), getattr(self, "lbl_hw_profile", None), getattr(self, "lbl_hw_vrr", None)]:
            if lbl:
                lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        for val in [getattr(self, "val_hw_server", None), getattr(self, "val_hw_port", None), getattr(self, "val_hw_profile", None), getattr(self, "val_hw_vrr", None)]:
            if val:
                val.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")

    def _update_selected_display_form(self):
        curr = self._get_current_display()
        self._update_selected_display_header()

        if hasattr(self, "sw_primary"):
            self.sw_primary.blockSignals(True)
            self.sw_primary.setChecked(curr.get("isPrimary", False))
            self.sw_primary.blockSignals(False)

        if hasattr(self, "combo_orient"):
            orient_map = {"landscape": 0, "portrait": 1, "landscape-flipped": 2, "portrait-flipped": 3}
            self.combo_orient.setCurrentIndex(orient_map.get(curr.get("orientation", "landscape"), 0))

        if hasattr(self, "combo_res"):
            self.combo_res.blockSignals(True)
            self.combo_res.clear()
            for r in curr.get("availableResolutions", []):
                self.combo_res.addItem(r)
            self.combo_res.blockSignals(False)

        if hasattr(self, "combo_hz"):
            self.combo_hz.blockSignals(True)
            self.combo_hz.clear()
            for hz in curr.get("availableRefreshRates", []):
                self.combo_hz.addItem(hz)
            self.combo_hz.blockSignals(False)

        if hasattr(self, "combo_scale"):
            self.combo_scale.blockSignals(True)
            self.combo_scale.clear()
            for sc in curr.get("availableScales", []):
                self.combo_scale.addItem(sc)
            self.combo_scale.blockSignals(False)

        if hasattr(self, "bright_slider"):
            self.bright_slider.blockSignals(True)
            self.bright_slider.setValue(curr.get("brightness", brightness_service.brightness))
            self.bright_slider.blockSignals(False)
            if hasattr(self, "bright_badge"):
                self.bright_badge.setText(f"%{self.bright_slider.value()}")

        if hasattr(self, "sw_night"):
            self.sw_night.blockSignals(True)
            nl = curr.get("nightLight", bool(config.get("display.nightLight", brightness_service.night_light_enabled)))
            self.sw_night.setChecked(nl)
            self.sw_night.blockSignals(False)
            if hasattr(self, "row_temp"):
                self.row_temp.setVisible(nl)

        if hasattr(self, "temp_slider"):
            self.temp_slider.blockSignals(True)
            temp_k = curr.get("nightLightTemp", int(config.get("display.nightLightTemp", brightness_service.night_light_temp)))
            val = max(20, min(90, (temp_k - 2500) // 50))
            self.temp_slider.setValue(val)
            self.temp_slider.blockSignals(False)
            if hasattr(self, "temp_badge"):
                self.temp_badge.setText(f"{temp_k}K")

        if hasattr(self, "sw_hdr"):
            self.sw_hdr.blockSignals(True)
            hdr_on = curr.get("hdr", bool(config.get("display.hdr", False)))
            self.sw_hdr.setChecked(hdr_on)
            self.sw_hdr.blockSignals(False)
            if hasattr(self, "row_hdr_intensity"):
                self.row_hdr_intensity.setVisible(hdr_on)
            if hasattr(self, "hdr_slider"):
                self.hdr_slider.setValue(brightness_service.hdr_intensity)

        if hasattr(self, "val_hw_port"):
            self.val_hw_port.setText(curr.get("port", "eDP-1"))
        if hasattr(self, "val_hw_profile"):
            hdr_on = curr.get("hdr", bool(config.get("display.hdr", False)))
            default_prof = "BT.2020 Wide Color Gamut (HDR10)" if hdr_on else "sRGB IEC61966-2.1"
            self.val_hw_profile.setText(curr.get("colorProfile", default_prof))

    def _on_display_selected(self, disp_id: str):
        self.selected_disp_id = disp_id
        self._update_selected_display_form()

    def _on_detect_displays(self):
        self.displays = self._detect_displays_list()
        self.canvas.set_displays(self.displays, self.selected_disp_id)
        self._update_selected_display_form()

    def _on_apply_displays(self):
        self.canvas.update()

    def _on_toggle_primary(self, checked: bool):
        for d in self.displays:
            d["isPrimary"] = (d["id"] == self.selected_disp_id) if checked else False
        self.canvas.update()

    def _on_toggle_night_light(self, checked: bool):
        temp_k = self.night_light_temp * 50 + 2500
        brightness_service.set_night_light(checked, temp_k)
        curr = self._get_current_display()
        curr["nightLight"] = checked
        curr["nightLightTemp"] = temp_k
        config.set("display.nightLight", checked)
        config.set("display.nightLightTemp", temp_k)
        if hasattr(self, "row_temp"):
            self.row_temp.setVisible(checked)

    def _on_brightness_changed(self, v: int):
        if hasattr(self, "bright_badge"):
            self.bright_badge.setText(f"%{v}")
        brightness_service.set_brightness(v, show_osd=False)
        self._get_current_display().update({"brightness": v})

    def _on_temp_changed(self, v: int):
        self.night_light_temp = v
        temp_k = v * 50 + 2500
        if hasattr(self, "temp_badge"):
            self.temp_badge.setText(f"{temp_k}K")
        curr = self._get_current_display()
        curr["nightLightTemp"] = temp_k
        config.set("display.nightLightTemp", temp_k)
        # Anlık canlı güncelleme: Gece ışığı açıkken kaydırıcı hareket ettiği anda ekran güncellenir
        if hasattr(self, "sw_night") and self.sw_night.isChecked():
            brightness_service.set_night_light(True, temp_k)

    def _on_toggle_hdr(self, checked: bool):
        brightness_service.set_hdr(checked)
        if hasattr(self, "row_hdr_intensity"):
            self.row_hdr_intensity.setVisible(checked)
        curr = self._get_current_display()
        curr["hdr"] = checked
        prof = "BT.2020 Wide Color Gamut (HDR10)" if checked else "sRGB IEC61966-2.1"
        curr["colorProfile"] = prof
        curr["colorDepth"] = "10-bit (Deep Color)" if checked else "8-bit (Standard Color)"
        if hasattr(self, "val_hw_profile"):
            self.val_hw_profile.setText(prof)
        config.set("display.hdr", checked)

    def _on_hdr_intensity_changed(self, value: int):
        if hasattr(self, "hdr_badge"):
            self.hdr_badge.setText(f"%{value}")
        brightness_service.set_hdr_intensity(value)
