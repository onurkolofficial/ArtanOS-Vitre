"""
Vitre Settings - Display & Multi-Monitor View (Ekran & Çözünürlük)
"""

import json
import shutil
import subprocess

from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame
)
from PySide6.QtCore import Qt, Signal, QSize, QTimer
from PySide6.QtGui import QGuiApplication, QShortcut, QKeySequence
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


def _query_wlr_output_state() -> dict:
    """
    Returns per-output state from wlr-randr:
    {name: {"modes": [(w, h, hz), ...], "current": (w, h, hz) | None,
            "orientation": "landscape" | ..., "scale": float}}
    """
    exe = shutil.which("wlr-randr")
    if not exe:
        return {}
    try:
        raw = subprocess.check_output([exe, "--json"], text=True, timeout=2.0)
        data = json.loads(raw)
    except Exception:
        return {}

    if isinstance(data, dict):
        data = data.get("outputs", []) or data.get("output", [])
    if not isinstance(data, list):
        return {}

    transform_map = {
        "normal": "landscape",
        "90": "portrait",
        "180": "landscape-flipped",
        "270": "portrait-flipped",
        "flipped": "landscape-flipped",
        "flipped-90": "portrait-flipped",
        "flipped-180": "landscape",
        "flipped-270": "portrait",
    }

    result = {}
    for output in data:
        if not isinstance(output, dict):
            continue
        name = str(output.get("name", "") or "")
        modes = output.get("modes", [])
        if not name or not isinstance(modes, list):
            continue
        entries = []
        current = None
        for mode in modes:
            if not isinstance(mode, dict):
                continue
            try:
                w = int(mode.get("width", 0))
                h = int(mode.get("height", 0))
                refresh = float(mode.get("refresh", 0) or 0)
            except Exception:
                continue
            if w <= 0 or h <= 0:
                continue
            hz = round(refresh / 1000.0, 2) if refresh > 500 else round(refresh, 2)
            if hz <= 0:
                continue
            entries.append((w, h, hz))
            if mode.get("current"):
                current = (w, h, hz)

        if current is None:
            cm = output.get("current_mode")
            if isinstance(cm, dict):
                try:
                    cw = int(cm.get("width", 0))
                    ch = int(cm.get("height", 0))
                    refresh = float(cm.get("refresh", 0) or 0)
                    if cw > 0 and ch > 0 and refresh > 0:
                        chz = round(refresh / 1000.0, 2) if refresh > 500 else round(refresh, 2)
                        current = (cw, ch, chz)
                except Exception:
                    pass

        # De-duplicate while keeping the highest quality ordering.
        seen = set()
        uniq = []
        for item in sorted(entries, key=lambda m: (m[0] * m[1], m[2]), reverse=True):
            if item not in seen:
                seen.add(item)
                uniq.append(item)
        if uniq:
            try:
                scale = float(output.get("scale", 1.0) or 1.0)
            except Exception:
                scale = 1.0
            transform = str(output.get("transform", "normal") or "normal").lower()
            result[name] = {
                "modes": uniq,
                "current": current,
                "orientation": transform_map.get(transform, "landscape"),
                "scale": max(0.5, min(4.0, scale)),
            }
    return result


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
        self._updating_display_form = False
        self._updating_mode_combo = False
        self._revert_snapshot = None
        self._last_undo_state = None
        self._revert_dialog = None
        self._revert_seconds = 10
        self._revert_timer = QTimer(self)
        self._revert_timer.setInterval(1000)
        self._revert_timer.timeout.connect(self._on_revert_tick)
        nl_temp_k = int(config.get("display.nightLightTemp", brightness_service.night_light_temp))
        self.night_light_temp = max(20, min(90, (nl_temp_k - 2500) // 50))
        self._init_ui()
        self._undo_shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        self._undo_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self._undo_shortcut.activated.connect(self._undo_last_display_change)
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
        temp_k = int(data.get("temperature", brightness_service.night_light_temp))

        if hasattr(self, "sw_night") and self.sw_night:
            if self.sw_night.isChecked() != nl_on:
                self.sw_night.blockSignals(True)
                self.sw_night.setChecked(nl_on)
                self.sw_night.blockSignals(False)

        if hasattr(self, "temp_slider") and self.temp_slider:
            val = max(20, min(90, (temp_k - 2500) // 50))
            self.night_light_temp = val
            if self.temp_slider.value() != val:
                self.temp_slider.blockSignals(True)
                self.temp_slider.setValue(val)
                self.temp_slider.blockSignals(False)
            if hasattr(self, "temp_badge") and self.temp_badge:
                self.temp_badge.setText(f"{temp_k}K")

        curr = self._get_current_display()
        curr["nightLight"] = nl_on
        curr["nightLightTemp"] = temp_k
        self._set_temp_row_visible(nl_on)

    @staticmethod
    def _notify_shell_night_light(enabled: bool, temperature: int):
        """Applies Night Light immediately in the shell process over IPC."""
        try:
            from src.vitre_shell.services.theme_sync import request_shell_night_light
            request_shell_night_light(enabled, temperature)
        except Exception:
            pass

    def _set_temp_row_visible(self, visible: bool):
        """Shows/hides the color temperature row and recomputes the card height."""
        if not hasattr(self, "row_temp") or not self.row_temp:
            return
        self.row_temp.setVisible(bool(visible))
        # Hiding a child does not always invalidate the custom card layout while
        # the settings page is inside a scroll area, so force a re-layout.
        card = getattr(self, "card_color", None)
        if card is not None:
            card.updateGeometry()
            layout = card.layout()
            if layout is not None:
                layout.activate()
            card.update()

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
            self._revert_timer.stop()
            self._dismiss_revert_dialog(accepted=True)
            self._revert_snapshot = None
        except Exception:
            pass
        try:
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.off("night_light_changed", self._on_external_night_light_changed)
            bus.off("brightness_changed", self._on_external_brightness_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui(lang_code)

    @staticmethod
    def _resolution_value(label: str) -> str:
        return str(label or "").split(" (", 1)[0].strip()

    @staticmethod
    def _refresh_value(label: str) -> float:
        try:
            return round(float(str(label or "").replace("Hz", "").strip()), 2)
        except Exception:
            return 0.0

    @staticmethod
    def _scale_value(label: str) -> int:
        try:
            return int(str(label or "").split("%", 1)[1].split()[0])
        except Exception:
            return 100

    def _detect_displays_list(self):
        screens = QGuiApplication.screens()
        cur_bright = int(config.get("display.brightness", brightness_service.brightness))
        nl_active = bool(config.get("display.nightLight", brightness_service.night_light_enabled))
        hdr_active = bool(config.get("display.hdr", False))
        if not screens:
            return [{
                "id": "display-1",
                "port": "—",
                "name": _("No display detected"),
                "num": 1,
                "isPrimary": True,
                "x": 50,
                "y": 40,
                "w": 280,
                "h": 160,
                "resolution": "—",
                "refreshRate": "—",
                "scale": "%100",
                "orientation": "landscape",
                "brightness": cur_bright,
                "nightLight": nl_active,
                "hdr": hdr_active,
                "colorProfile": "sRGB IEC61966-2.1",
                "availableResolutions": [],
                "availableRefreshRates": [],
                "availableScales": [f"%100 ({_('Default')})"],
                "modes": [],
            }]

        mode_map = _query_wlr_output_state()
        res = []
        for idx, scr in enumerate(screens):
            geom = scr.geometry()
            port = scr.name() or f"Display-{idx + 1}"
            state = mode_map.get(port, {})
            modes = state.get("modes", [])
            current_mode = state.get("current")

            if current_mode:
                cw, ch, current_hz = current_mode
                current_res = f"{cw}x{ch}"
            else:
                current_res = f"{geom.width()}x{geom.height()}"
                current_hz = round(scr.refreshRate(), 2) if scr.refreshRate() > 0 else 0

            # Show only modes the output actually reports. The current mode is
            # placed first so the combo boxes open on the active values.
            res_values = [current_res]
            rate_values = [current_hz] if current_hz else []
            for mw, mh, hz in modes:
                mode_res = f"{mw}x{mh}"
                if mode_res not in res_values:
                    res_values.append(mode_res)
                if hz and hz not in rate_values:
                    rate_values.append(hz)

            available_resolutions = []
            for mode_res in res_values:
                if mode_res == current_res:
                    available_resolutions.append(f"{mode_res} ({_('Current')})")
                else:
                    available_resolutions.append(mode_res)

            available_rates = [f"{hz:g} Hz" for hz in rate_values]

            current_scale = int(round(state.get("scale", scr.devicePixelRatio()) * 100))
            if current_scale <= 0:
                current_scale = 100
            scale_values = [current_scale] + [
                p for p in (100, 125, 150, 175, 200) if p != current_scale
            ]
            available_scales = [
                f"%{p} ({_('Current')})" if p == current_scale else f"%{p}"
                for p in scale_values
            ]

            res.append({
                "id": f"display-{idx+1}",
                "port": port,
                "name": scr.name() or (_("Internal Display") if idx == 0 else f"{_('External Display')} {idx}"),
                "num": idx + 1,
                "isPrimary": (idx == 0),
                "x": 50 + idx * 180,
                "y": 55,
                "width": 160,
                "height": 95,
                "resolution": current_res,
                "refreshRate": f"{current_hz:g} Hz" if current_hz else "—",
                "scale": f"%{current_scale}",
                "orientation": state.get("orientation", "landscape"),
                "brightness": cur_bright,
                "hdr": False,
                "nightLight": nl_active,
                "colorProfile": "sRGB IEC61966-2.1",
                "availableResolutions": available_resolutions,
                "availableRefreshRates": available_rates,
                "availableScales": available_scales,
                "modes": modes,
            })
        return res

    def _get_current_display(self):
        return next((d for d in self.displays if d["id"] == self.selected_disp_id), self.displays[0])

    def _update_selected_display_header(self):
        if hasattr(self, "sec_selected"):
            curr = self._get_current_display()
            prefix = _("Selected Display Settings")
            self.sec_selected.setText(f"{prefix}: {curr.get('name')} ({curr.get('port')})")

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
        self.combo_mode.currentIndexChanged.connect(self._on_display_mode_changed)
        self._rebuild_mode_combo()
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
        self._sync_primary_switch()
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
            self.combo_res.addItem(r, self._resolution_value(r))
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
            self.combo_hz.addItem(hz, self._refresh_value(hz))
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
            self.combo_scale.addItem(sc, self._scale_value(sc))
        self.row_scale = SettingRow(
            _("Scale (DPI)"),
            _("Size of text and interface elements"),
            self.combo_scale,
            theme=self.theme
        )
        self.card_disp.add_widget(self.row_scale)
        self.combo_orient.currentIndexChanged.connect(self._on_orientation_changed)
        self.combo_res.currentIndexChanged.connect(self._on_resolution_changed)
        self.combo_hz.currentIndexChanged.connect(self._on_refresh_rate_changed)
        self.combo_scale.currentIndexChanged.connect(self._on_scale_changed)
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
        self._set_temp_row_visible(is_nl_on)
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
            self._rebuild_mode_combo()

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
        self._updating_display_form = True
        curr = self._get_current_display()
        self._update_selected_display_header()

        if hasattr(self, "sw_primary"):
            self._sync_primary_switch()

        if hasattr(self, "combo_orient"):
            orient_map = {"landscape": 0, "portrait": 1, "landscape-flipped": 2, "portrait-flipped": 3}
            self.combo_orient.setCurrentIndex(orient_map.get(curr.get("orientation", "landscape"), 0))

        if hasattr(self, "combo_res"):
            self.combo_res.blockSignals(True)
            self.combo_res.clear()
            for r in curr.get("availableResolutions", []):
                self.combo_res.addItem(r, self._resolution_value(r))
            self.combo_res.blockSignals(False)

        if hasattr(self, "combo_hz"):
            self.combo_hz.blockSignals(True)
            self.combo_hz.clear()
            for hz in curr.get("availableRefreshRates", []):
                self.combo_hz.addItem(hz, self._refresh_value(hz))
            self.combo_hz.blockSignals(False)

        if hasattr(self, "combo_scale"):
            self.combo_scale.blockSignals(True)
            self.combo_scale.clear()
            for sc in curr.get("availableScales", []):
                self.combo_scale.addItem(sc, self._scale_value(sc))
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
            self._set_temp_row_visible(nl)

        if hasattr(self, "temp_slider"):
            self.temp_slider.blockSignals(True)
            temp_k = curr.get("nightLightTemp", int(config.get("display.nightLightTemp", brightness_service.night_light_temp)))
            val = max(20, min(90, (temp_k - 2500) // 50))
            self.night_light_temp = val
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

        self._updating_display_form = False

    def _sync_primary_switch(self):
        """Keeps the primary switch disabled and on for single-monitor systems."""
        if not hasattr(self, "sw_primary") or not self.sw_primary:
            return
        single = len(self.displays) <= 1
        curr = self._get_current_display()
        if single:
            for disp in self.displays:
                disp["isPrimary"] = True

        self.sw_primary.blockSignals(True)
        self.sw_primary.setChecked(bool(curr.get("isPrimary", single)))
        self.sw_primary.blockSignals(False)
        self.sw_primary.setEnabled(not single)
        self.sw_primary.setToolTip(
            _("Only one display is connected") if single else ""
        )

    # ------------------------------------------------------------------
    # Live output configuration (orientation / scale / resolution / Hz)
    # ------------------------------------------------------------------
    def _on_orientation_changed(self, idx: int):
        if getattr(self, "_updating_display_form", False):
            return
        curr = self._get_current_display()
        orientation = self.combo_orient.itemData(idx) or "landscape"
        self._commit_display_values({"orientation": orientation}, include_refresh=False)

    def _on_resolution_changed(self, idx: int):
        if getattr(self, "_updating_display_form", False):
            return
        curr = self._get_current_display()
        resolution = self.combo_res.itemData(idx) or self._resolution_value(self.combo_res.currentText())
        if resolution:
            applied = self._commit_display_values(
                {"resolution": resolution}, include_refresh=False
            )
            if applied:
                matching_rates = sorted({
                    hz for mw, mh, hz in (curr.get("modes") or [])
                    if f"{mw}x{mh}" == resolution
                }, reverse=True)
                if matching_rates:
                    curr["availableRefreshRates"] = [f"{hz:g} Hz" for hz in matching_rates]
                    curr["refreshRate"] = f"{matching_rates[0]:g} Hz"
                    self._updating_display_form = True
                    self.combo_hz.clear()
                    for hz in matching_rates:
                        self.combo_hz.addItem(f"{hz:g} Hz", hz)
                    self._updating_display_form = False

    def _on_refresh_rate_changed(self, idx: int):
        if getattr(self, "_updating_display_form", False):
            return
        hz = self.combo_hz.itemData(idx) or self._refresh_value(self.combo_hz.currentText())
        if hz:
            self._commit_display_values(
                {"refreshRate": f"{hz:g} Hz"}, include_refresh=True
            )

    def _on_scale_changed(self, idx: int):
        if getattr(self, "_updating_display_form", False):
            return
        pct = self.combo_scale.itemData(idx) or self._scale_value(self.combo_scale.currentText())
        self._commit_display_values({"scale": f"%{pct}"}, include_refresh=False)

    def _snapshot_display(self, curr: dict) -> dict:
        return {
            "resolution": curr.get("resolution"),
            "refreshRate": curr.get("refreshRate"),
            "orientation": curr.get("orientation", "landscape"),
            "scale": curr.get("scale", "%100"),
        }

    def _commit_display_values(self, changes: dict, include_refresh: bool = True) -> bool:
        """Applies a display change and offers a 10-second confirmation/undo window."""
        curr = self._get_current_display()
        previous = self._snapshot_display(curr)
        curr.update(changes)

        if not self._apply_current_display(include_refresh=include_refresh):
            curr.update(previous)
            self._update_selected_display_form()
            return False

        if self._revert_snapshot is None:
            self._revert_snapshot = previous
            self._last_undo_state = previous
        self._show_revert_dialog()
        return True

    def _show_revert_dialog(self):
        self._revert_seconds = 10
        if self._revert_dialog is None:
            try:
                from src.vitre_ui.dialogs.alert import VitreAlert
                dlg = VitreAlert(
                    theme=self.theme,
                    title=_("Keep Display Settings?"),
                    message="",
                    parent=self.window(),
                )
                dlg.btn_cancel.setText(_("Revert"))
                dlg.btn_ok.setText(_("Keep Changes"))
                dlg.accepted.connect(self._keep_display_change)
                dlg.rejected.connect(self._revert_display_change)
                self._revert_dialog = dlg
                dlg.show_centered()
            except Exception:
                # If the alert cannot be shown, do not leave a dangling revert.
                self._revert_snapshot = None
                return
        else:
            try:
                self._revert_dialog.raise_()
            except Exception:
                pass

        self._update_revert_message()
        self._revert_timer.start()

    def _update_revert_message(self):
        if not self._revert_dialog:
            return
        try:
            self._revert_dialog.lbl_msg.setText(
                _("Display settings will revert in {seconds} seconds. Press Ctrl+Z to undo.").format(
                    seconds=self._revert_seconds
                )
            )
        except Exception:
            pass

    def _on_revert_tick(self):
        self._revert_seconds -= 1
        if self._revert_seconds <= 0:
            self._revert_display_change()
        else:
            self._update_revert_message()

    def _dismiss_revert_dialog(self, accepted: bool = False):
        self._revert_timer.stop()
        dlg = self._revert_dialog
        self._revert_dialog = None
        if not dlg:
            return
        try:
            dlg.accepted.disconnect(self._keep_display_change)
        except Exception:
            pass
        try:
            dlg.rejected.disconnect(self._revert_display_change)
        except Exception:
            pass
        try:
            if accepted:
                dlg._on_accept()
            else:
                dlg._on_reject()
        except Exception:
            try:
                dlg.hide()
                dlg.deleteLater()
            except Exception:
                pass

    def _keep_display_change(self):
        self._revert_snapshot = None
        self._dismiss_revert_dialog(accepted=True)

    def _revert_display_change(self):
        snapshot = self._revert_snapshot
        self._revert_snapshot = None
        self._last_undo_state = None
        self._dismiss_revert_dialog(accepted=False)
        if snapshot:
            self._restore_display_snapshot(snapshot)

    def _undo_last_display_change(self):
        snapshot = self._revert_snapshot or self._last_undo_state
        if not snapshot:
            return
        self._revert_snapshot = None
        self._last_undo_state = None
        self._dismiss_revert_dialog(accepted=False)
        self._restore_display_snapshot(snapshot)

    def _restore_display_snapshot(self, snapshot: dict):
        curr = self._get_current_display()
        curr.update(snapshot)
        self._update_selected_display_form()
        self._apply_current_display(include_refresh=True)

    def _apply_current_display(self, include_refresh: bool = True) -> bool:
        """Applies the selected output mode, rotation and scale to the compositor."""
        curr = self._get_current_display()
        port = str(curr.get("port", "") or "").strip()
        if not port or port == "—":
            return False

        resolution = str(curr.get("resolution", "") or "").strip()
        if resolution == "—":
            resolution = ""
        hz = self._refresh_value(curr.get("refreshRate", ""))
        scale_pct = self._scale_value(curr.get("scale", "%100"))
        scale = max(0.5, min(4.0, scale_pct / 100.0))
        orientation = curr.get("orientation", "landscape")
        transform_map = {
            "landscape": "normal",
            "portrait": "90",
            "landscape-flipped": "180",
            "portrait-flipped": "270",
        }
        transform = transform_map.get(orientation, "normal")

        wlr_randr = shutil.which("wlr-randr")
        if wlr_randr:
            cmd = [wlr_randr, "--output", port]
            if resolution:
                mode = resolution + (f"@{hz:g}Hz" if hz and include_refresh else "")
                cmd += ["--mode", mode]
            cmd += ["--transform", transform, "--scale", f"{scale:g}"]
            try:
                result = subprocess.run(
                    cmd,
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5.0,
                )
                return result.returncode == 0
            except Exception:
                return False

        xrandr = shutil.which("xrandr")
        if xrandr:
            rotate_map = {
                "landscape": "normal",
                "portrait": "left",
                "landscape-flipped": "inverted",
                "portrait-flipped": "right",
            }
            cmd = [xrandr, "--output", port, "--rotate", rotate_map.get(orientation, "normal")]
            if resolution:
                cmd += ["--mode", resolution]
            if abs(scale - 1.0) > 0.01:
                cmd += ["--scale", f"{scale:g}x{scale:g}"]
            try:
                result = subprocess.run(
                    cmd,
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5.0,
                )
                return result.returncode == 0
            except Exception:
                return False

        return False

    def _rebuild_mode_combo(self):
        """Rebuilds display-mode options using the number of connected outputs."""
        combo = getattr(self, "combo_mode", None)
        if combo is None:
            return
        previous = combo.currentData() or self.display_mode or "extend"
        self._updating_mode_combo = True
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(_("Extend desktop across these displays (Recommended)"), "extend")
        combo.addItem(_("Duplicate these displays (Mirror)"), "duplicate")
        show_base = _("Show only on display 1")
        for idx, disp in enumerate(self.displays, 1):
            label = show_base.replace("1", str(idx), 1)
            combo.addItem(label, f"only:{disp['id']}")
        target = next(
            (i for i in range(combo.count()) if combo.itemData(i) == previous),
            0,
        )
        combo.setCurrentIndex(target)
        combo.blockSignals(False)
        self._updating_mode_combo = False

    def _output_transform(self, disp: dict) -> str:
        return {
            "landscape": "normal",
            "portrait": "90",
            "landscape-flipped": "180",
            "portrait-flipped": "270",
        }.get(disp.get("orientation", "landscape"), "normal")

    def _mode_string(self, disp: dict) -> str:
        res = str(disp.get("resolution", "") or "").strip()
        if res == "—":
            return ""
        hz = self._refresh_value(disp.get("refreshRate", ""))
        return res + (f"@{hz:g}Hz" if hz else "")

    def _apply_display_mode(self, mode: str) -> bool:
        """Applies extend/duplicate/only-display modes through wlr-randr or xrandr."""
        displays = list(self.displays)
        if not displays:
            return False

        wlr_randr = shutil.which("wlr-randr")
        if wlr_randr:
            def run(cmd):
                try:
                    result = subprocess.run(
                        cmd, check=False, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, timeout=5.0
                    )
                    return result.returncode == 0
                except Exception:
                    return False

            if mode.startswith("only:"):
                target_id = mode.split(":", 1)[1]
                target = next((d for d in displays if d["id"] == target_id), displays[0])
                ok = True
                for disp in displays:
                    cmd = [wlr_randr, "--output", disp["port"]]
                    if disp["id"] == target["id"]:
                        mode_str = self._mode_string(disp)
                        cmd += ["--on"]
                        if mode_str:
                            cmd += ["--mode", mode_str]
                        cmd += ["--transform", self._output_transform(disp),
                                "--scale", f"{self._scale_value(disp.get('scale', '%100')) / 100.0:g}",
                                "--pos", "0,0"]
                    else:
                        cmd += ["--off"]
                    ok = run(cmd) and ok
                if ok:
                    for disp in displays:
                        disp["isPrimary"] = (disp["id"] == target["id"])
                    self.selected_disp_id = target["id"]
                    self.display_mode = mode
                    self.canvas.set_displays(self.displays, self.selected_disp_id)
                    self._update_selected_display_form()
                return ok

            if mode == "duplicate":
                source = next((d for d in displays if d.get("isPrimary")), displays[0])
                mode_str = self._mode_string(source)
                ok = True
                for disp in displays:
                    cmd = [wlr_randr, "--output", disp["port"], "--on"]
                    if mode_str:
                        cmd += ["--mode", mode_str]
                    cmd += ["--transform", self._output_transform(source),
                            "--scale", f"{self._scale_value(source.get('scale', '%100')) / 100.0:g}",
                            "--pos", "0,0"]
                    ok = run(cmd) and ok
                if ok:
                    self.display_mode = "duplicate"
                return ok

            ok = True
            x_offset = 0
            ordered = sorted(
                displays,
                key=lambda d: (d.get("y", 0), d.get("x", 0)),
            )
            for disp in ordered:
                cmd = [wlr_randr, "--output", disp["port"], "--on"]
                mode_str = self._mode_string(disp)
                if mode_str:
                    cmd += ["--mode", mode_str]
                cmd += ["--transform", self._output_transform(disp),
                        "--scale", f"{self._scale_value(disp.get('scale', '%100')) / 100.0:g}",
                        "--pos", f"{x_offset},0"]
                ok = run(cmd) and ok
                mw, mh = 1920, 1080
                try:
                    parts = str(disp.get("resolution", "")).split("x")
                    mw, mh = int(parts[0]), int(parts[1])
                except Exception:
                    pass
                x_offset += mw
            if ok:
                self.display_mode = "extend"
            return ok

        xrandr = shutil.which("xrandr")
        if not xrandr:
            return False
        try:
            if mode.startswith("only:"):
                target_id = mode.split(":", 1)[1]
                target = next((d for d in displays if d["id"] == target_id), displays[0])
                for disp in displays:
                    if disp["id"] == target["id"]:
                        cmd = [xrandr, "--output", disp["port"], "--auto"]
                    else:
                        cmd = [xrandr, "--output", disp["port"], "--off"]
                    subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=5.0)
                for disp in displays:
                    disp["isPrimary"] = (disp["id"] == target["id"])
                self.selected_disp_id = target["id"]
                self.display_mode = mode
                self.canvas.set_displays(self.displays, self.selected_disp_id)
                self._update_selected_display_form()
                return True
            if mode == "duplicate":
                source = next((d for d in displays if d.get("isPrimary")), displays[0])
                for disp in displays:
                    cmd = [xrandr, "--output", disp["port"], "--auto"]
                    if disp["id"] != source["id"]:
                        cmd += ["--same-as", source["port"]]
                    subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=5.0)
                self.display_mode = "duplicate"
                return True
            for disp in displays:
                subprocess.run(
                    [xrandr, "--output", disp["port"], "--auto"],
                    check=False, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, timeout=5.0
                )
            self.display_mode = "extend"
            return True
        except Exception:
            return False

    def _on_display_mode_changed(self, idx: int):
        if getattr(self, "_updating_mode_combo", False):
            return
        mode = self.combo_mode.itemData(idx) or "extend"
        previous = self.display_mode
        if mode == previous:
            return
        if not self._apply_display_mode(mode):
            self._updating_mode_combo = True
            self.combo_mode.blockSignals(True)
            target = next(
                (i for i in range(self.combo_mode.count())
                 if self.combo_mode.itemData(i) == previous),
                0,
            )
            self.combo_mode.setCurrentIndex(target)
            self.combo_mode.blockSignals(False)
            self._updating_mode_combo = False
        else:
            self.display_mode = mode
            self.canvas.update()

    def _on_display_selected(self, disp_id: str):
        self.selected_disp_id = disp_id
        self._update_selected_display_form()

    def _on_detect_displays(self):
        self.displays = self._detect_displays_list()
        self.selected_disp_id = self.displays[0]["id"] if self.displays else "display-1"
        self.canvas.set_displays(self.displays, self.selected_disp_id)
        self._rebuild_mode_combo()
        self._update_selected_display_form()

    def _on_apply_displays(self):
        self.canvas.update()
        self._apply_display_mode(self.combo_mode.currentData() or self.display_mode)

    def _on_toggle_primary(self, checked: bool):
        """Keeps exactly one primary display whenever multiple outputs exist."""
        if not self.displays:
            return

        if len(self.displays) <= 1:
            self.displays[0]["isPrimary"] = True
            self._sync_primary_switch()
            self.canvas.update()
            return

        selected_idx = next(
            (i for i, d in enumerate(self.displays) if d["id"] == self.selected_disp_id),
            0,
        )

        if checked:
            for disp in self.displays:
                disp["isPrimary"] = (disp["id"] == self.selected_disp_id)
        else:
            current = self.displays[selected_idx]
            if current.get("isPrimary", False):
                # Turning off the active primary promotes the next monitor;
                # there must always be one primary output.
                fallback = self.displays[(selected_idx + 1) % len(self.displays)]
                for disp in self.displays:
                    disp["isPrimary"] = (disp["id"] == fallback["id"])
            elif not any(d.get("isPrimary") for d in self.displays):
                self.displays[selected_idx]["isPrimary"] = True

        self._sync_primary_switch()
        self.canvas.update()

    def _on_toggle_night_light(self, checked: bool):
        temp_k = self.night_light_temp * 50 + 2500
        brightness_service.set_night_light(checked, temp_k)
        self._notify_shell_night_light(checked, temp_k)
        curr = self._get_current_display()
        curr["nightLight"] = checked
        curr["nightLightTemp"] = temp_k
        # config.set çağrıları brightness_service.set_night_light içinde zaten
        # yapıldığı için burada tekrar edilmiyor (çift tetikleme / config save
        # çakışması önleniyor).
        self._set_temp_row_visible(checked)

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
        # brightness_service.set_night_light zaten config.set("display.nightLightTemp", ...)
        # çağrısını içeriyor; burada tekrar etmemek çift disk yazımını ve
        # _merge_external_disk_changes üzerinden spurious locale bildirimini önler.
        if hasattr(self, "sw_night"):
            brightness_service.set_night_light(self.sw_night.isChecked(), temp_k)
        # Anlık canlı güncelleme: Gece ışığı açıkken kaydırıcı hareket ettiği anda ekran güncellenir
        self._set_temp_row_visible(self.sw_night.isChecked())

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
