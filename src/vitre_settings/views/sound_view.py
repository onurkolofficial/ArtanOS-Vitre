"""
Vitre Settings - Sound & PipeWire View (Ses & PipeWire)
Fully localized across 30 languages with in-place reactive dynamic retranslation.
"""

from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame
)
from PySide6.QtCore import Qt, QSize
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid, VitreButton, VitreText, VitreDropDown, VitreSlider
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow
from src.vitre_settings.layouts.switches import ToggleSwitch
from src.vitre_settings.layouts.vu_meter import LiveVuMeter
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.audio import audio_service
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.config import config
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class SoundView(QWidget):
    """
    Audio management: Output/Input devices, Master volume, VU-Meter, System sounds, and PipeWire engine.
    Supports in-place dynamic retranslation across all 30 supported languages.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.sound_event_widgets = []
        self.mixer_items = []
        self._mixer_frames = []
        self._init_ui()
        vl_subscribe(self.retranslate_ui)
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("audio_changed", self._on_external_audio_changed)
        except Exception:
            pass

    def _on_external_audio_changed(self, data=None):
        if not isinstance(data, dict):
            return
        if "volume" in data and hasattr(self, "slider_master") and self.slider_master:
            v = int(data["volume"])
            if self.slider_master.value() != v:
                self.slider_master.blockSignals(True)
                self.slider_master.setValue(v)
                self.slider_master.blockSignals(False)
                if hasattr(self, "lbl_master_val") and self.lbl_master_val:
                    self.lbl_master_val.setText(f"%{v}")

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        super().closeEvent(event)

    def _get_device_label(self, dev: dict) -> str:
        key = dev.get("label_key")
        if key:
            return _(key)
        raw = dev.get("label") or dev.get("name") or ""
        mapping = {
            "Dahili Mikrofon Dizisi (Realtek Audio)": "Built-in Microphone Array (Realtek Audio)",
            "Dahili Mikrofon": "Built-in Microphone",
            "Kulaklık Mikrofonu": "Headset Microphone",
            "Hoparlör (Realtek ALC294 HD Audio)": "Speakers (Realtek ALC294 HD Audio)",
            "Kulaklık (Bluetooth / Analog)": "Headphones (Bluetooth / Analog)",
            "Built-in Microphone Array (Realtek Audio)": "Built-in Microphone Array (Realtek Audio)",
            "Built-in Microphone": "Built-in Microphone",
            "Headset Microphone": "Headset Microphone",
            "Speakers (Realtek ALC294 HD Audio)": "Speakers (Realtek ALC294 HD Audio)",
            "Headphones (Bluetooth / Analog)": "Headphones (Bluetooth / Analog)",
        }
        if raw in mapping:
            return _(mapping[raw])
        return _(raw)

    def _init_ui(self):
        if self.layout() is not None:
            self.retranslate_ui()
            return

        layout = VitreLayout.vertical(self, spacing=12, margins=(0, 0, 0, 0))

        tokens = get_theme_tokens(self.theme)
        vol = audio_service.volume

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("soundBanner")
        self.banner.setStyleSheet(f"""
            QFrame#soundBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("volume_high", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_col = VitreLayout.vertical(spacing=2)
        self.title_lbl = QLabel(_("Sound & PipeWire"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Volume levels, input/output devices, microphone controls and PipeWire audio server"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 1. Output Section
        self.sec_out = QLabel(_("Output Device & Master Volume"))
        self.sec_out.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_out)

        self.card_out = SettingCard(theme=self.theme)

        # Output Device Combo
        self.combo_out = VitreDropDown(theme=self.theme)
        self._sinks_data = audio_service.get_sinks()
        for s in self._sinks_data:
            icon_name = s.get("icon", "volume_high")
            ic = SvgIconHelper.fixed_icon(icon_name, "#38bdf8", 16)
            self.combo_out.addItem(ic, self._get_device_label(s), s.get("id"))
        self.combo_out.currentIndexChanged.connect(lambda idx: audio_service.set_default_sink(self.combo_out.itemData(idx)))
        self.row_out = SettingRow(_("Output Device"), _("Speakers and playback devices"), self.combo_out, theme=self.theme)
        self.card_out.add_widget(self.row_out)
        self.card_out.add_separator()

        # Master Volume Slider & Test Button
        vol_header = VitreLayout.horizontal()
        vol_info = VitreLayout.vertical(spacing=2)
        self.v_title = QLabel(_("Master Volume"))
        self.v_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.v_desc = QLabel(_("Master speaker and headphone audio volume"))
        self.v_desc.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        vol_info.addWidget(self.v_title)
        vol_info.addWidget(self.v_desc)
        vol_header.addLayout(vol_info, 1)

        self.btn_mute = QPushButton()
        self.btn_mute.setCursor(Qt.PointingHandCursor)
        self.btn_mute.setIconSize(QSize(14, 14))
        self.btn_mute.clicked.connect(self._on_toggle_mute)
        vol_header.addWidget(self.btn_mute)

        self.btn_test = QPushButton("  " + _("Play Test Sound"))
        self.btn_test.setIcon(SvgIconHelper.fixed_icon("volume_high", "#ffffff", 14))
        self.btn_test.setIconSize(QSize(14, 14))
        self.btn_test.setCursor(Qt.PointingHandCursor)
        self.btn_test.clicked.connect(self._on_test_speaker)
        vol_header.addWidget(self.btn_test)
        self.card_out.add_widget(self._wrap_layout(vol_header))

        # Slider + VU Meter
        vol_slider_row = VitreLayout.horizontal()
        lbl_v_low = QLabel()
        lbl_v_low.setPixmap(SvgIconHelper.pixmap("volume_low", tokens['text_secondary'], 16))
        vol_slider_row.addWidget(lbl_v_low)
        self.slider_master = VitreSlider(Qt.Horizontal, theme=self.theme)
        self.slider_master.setRange(0, 100)
        self.slider_master.setValue(vol)
        self.slider_master.valueChanged.connect(self._on_master_volume_changed)
        vol_slider_row.addWidget(self.slider_master, 1)

        self.lbl_master_val = QLabel(f"%{vol}")
        self.lbl_master_val.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
        vol_slider_row.addWidget(self.lbl_master_val)
        self.card_out.add_widget(self._wrap_layout(vol_slider_row))

        self.vu_out = LiveVuMeter(theme=self.theme)
        self.card_out.add_widget(self.vu_out)
        layout.addWidget(self.card_out)

        # 2. Input Section
        self.sec_in = QLabel(_("Input Device (Microphone)"))
        self.sec_in.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_in)

        self.card_in = SettingCard(theme=self.theme)

        # Input Device Combo
        self.combo_in = VitreDropDown(theme=self.theme)
        self._sources_data = audio_service.get_sources()
        for src in self._sources_data:
            icon_name = src.get("icon", "mic")
            ic = SvgIconHelper.fixed_icon(icon_name, "#38bdf8", 16)
            self.combo_in.addItem(ic, self._get_device_label(src), src.get("id"))
        self.combo_in.currentIndexChanged.connect(lambda idx: audio_service.set_default_source(self.combo_in.itemData(idx)))
        self.row_in = SettingRow(_("Input Device"), _("Microphone and input audio sources"), self.combo_in, theme=self.theme)
        self.card_in.add_widget(self.row_in)
        self.card_in.add_separator()

        # Input Level Row
        in_vol_row = VitreLayout.horizontal()
        in_info = VitreLayout.vertical(spacing=2)
        self.in_title = QLabel(_("Microphone Input Level"))
        self.in_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.in_desc = QLabel(_("Recording sensitivity and voice communication"))
        self.in_desc.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        in_info.addWidget(self.in_title)
        in_info.addWidget(self.in_desc)
        in_vol_row.addLayout(in_info, 1)

        self.btn_in_mute = QPushButton()
        self.btn_in_mute.setCursor(Qt.PointingHandCursor)
        self.btn_in_mute.setIcon(SvgIconHelper.fixed_icon("mic_off", tokens['btn_text'], 14))
        self.btn_in_mute.setIconSize(QSize(14, 14))
        self.btn_in_mute.clicked.connect(self._on_toggle_input_mute)
        in_vol_row.addWidget(self.btn_in_mute)
        self.card_in.add_widget(self._wrap_layout(in_vol_row))

        # Input slider
        in_slider_row = VitreLayout.horizontal()
        lbl_mic = QLabel()
        lbl_mic.setPixmap(SvgIconHelper.pixmap("volume_high", tokens['text_secondary'], 16))
        in_slider_row.addWidget(lbl_mic)
        self.slider_in = VitreSlider(Qt.Horizontal, theme=self.theme)
        self.slider_in.setRange(0, 100)
        self.slider_in.setValue(audio_service.input_volume)
        self.slider_in.valueChanged.connect(self._on_input_volume_changed)
        in_slider_row.addWidget(self.slider_in, 1)

        self.lbl_in_val = QLabel(f"%{audio_service.input_volume}")
        self.lbl_in_val.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
        in_slider_row.addWidget(self.lbl_in_val)
        self.card_in.add_widget(self._wrap_layout(in_slider_row))

        # Mic test button & input VU meter
        mic_test_row = VitreLayout.horizontal()
        self.m_title = QLabel(_("Live Microphone Level"))
        self.m_title.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {tokens['text_secondary']}; background: transparent; border: none;")
        mic_test_row.addWidget(self.m_title)
        mic_test_row.addStretch(1)

        self.btn_test_mic = QPushButton("  " + _("Start Live Test"))
        self.btn_test_mic.setIcon(SvgIconHelper.fixed_icon("play", tokens['btn_text'], 13))
        self.btn_test_mic.setIconSize(QSize(13, 13))
        self.btn_test_mic.setCursor(Qt.PointingHandCursor)
        self.btn_test_mic.clicked.connect(self._on_test_microphone)
        mic_test_row.addWidget(self.btn_test_mic)
        self.card_in.add_widget(self._wrap_layout(mic_test_row))

        self.vu_in = LiveVuMeter(20, theme=self.theme)
        self.card_in.add_widget(self.vu_in)
        layout.addWidget(self.card_in)

        # 3. System Sound Effects
        self.sec_fx = QLabel(_("System Sound Effects"))
        self.sec_fx.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_fx)

        self.card_fx = SettingCard(theme=self.theme)
        self.sw_events = ToggleSwitch(True, theme=self.theme)
        self.row_events = SettingRow(_("System Event Sounds"), _("Enable notification, error, and calendar alert sounds"), self.sw_events, theme=self.theme)
        self.card_fx.add_widget(self.row_events)
        self.card_fx.add_separator()

        self.sw_feedback = ToggleSwitch(True, theme=self.theme)
        self.row_feedback = SettingRow(_("Volume Change Feedback"), _("Play audible feedback beep when adjusting volume"), self.sw_feedback, theme=self.theme)
        self.card_fx.add_widget(self.row_feedback)
        self.card_fx.add_separator()

        # Sound Theme Picker
        sound_theme_box = VitreLayout.horizontal()
        self.lbl_st_title = QLabel(_("Sound Theme"))
        self.lbl_st_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        sound_theme_box.addWidget(self.lbl_st_title)
        sound_theme_box.addStretch(1)

        self.combo_st = VitreDropDown(theme=self.theme)
        self.combo_st.addItem(_("Artan Modern Synthesizer (Built-in)"), "artan-synth")
        self.combo_st.addItem(_("Freedesktop Standard (.oga)"), "freedesktop")
        self.combo_st.addItem(_("Silent / Minimal"), "minimal")
        sound_theme_box.addWidget(self.combo_st)
        self.card_fx.add_widget(self._wrap_layout(sound_theme_box))
        self.card_fx.add_separator()

        # Audio Sound Event Preview list - all 7 sound types
        sound_events_data = [
            ("Startup Sound", "startup", "5-note chord melody played on session startup (E4-A5)"),
            ("Notification Sound", "notification", "Dual-tone bell for incoming alerts and messages (D5-A5)"),
            ("Chime & Test Melody", "chime", "3-note arpeggio test melody (C5-E5-G5)"),
            ("Error & Alert Sound", "alert", "Sawtooth dual-tone warning for operations and errors"),
            ("Trash & Delete Effect", "trash", "Pitch-sweep delete and trash disposal sound"),
            ("Device Connection", "device", "Quick hardware connection sound (A4-C#5-E5)"),
            ("Haptic Click", "click", "Fast micro-click tactile audio feedback"),
        ]
        self.sound_event_widgets = []
        for s_idx, (s_title_key, s_type, s_desc_key) in enumerate(sound_events_data):
            if s_idx > 0:
                self.card_fx.add_separator()
            sd_row = VitreLayout.horizontal()
            sd_info = VitreLayout.vertical(spacing=1)
            st_lbl = QLabel(_(s_title_key))
            st_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
            sd_lbl = QLabel(_("Tone: {type} | {desc}", type=s_type, desc=_(s_desc_key)))
            sd_lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            sd_info.addWidget(st_lbl)
            sd_info.addWidget(sd_lbl)
            sd_row.addLayout(sd_info, 1)

            btn_prev = QPushButton(_("Play"))
            btn_prev.setIcon(SvgIconHelper.fixed_icon("play", tokens['btn_text'], 12))
            btn_prev.setIconSize(QSize(12, 12))
            btn_prev.setCursor(Qt.PointingHandCursor)
            btn_prev.clicked.connect(lambda _, st=s_type: self._play_preview_sound(st))
            sd_row.addWidget(btn_prev)
            self.card_fx.add_widget(self._wrap_layout(sd_row))
            self.sound_event_widgets.append((st_lbl, sd_lbl, btn_prev, s_title_key, s_type, s_desc_key))

        layout.addWidget(self.card_fx)

        # 4. App Volume Mixer
        self.sec_mixer = QLabel(_("App Volume Mixer"))
        self.sec_mixer.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_mixer)

        self.card_mixer = SettingCard(theme=self.theme)
        apps_data = audio_service.get_app_streams() if hasattr(audio_service, "get_app_streams") else []
        self.mixer_items = []
        self._mixer_frames = []
        if not apps_data:
            self.lbl_mixer_empty = QLabel(_("No applications are currently playing audio."))
            self.lbl_mixer_empty.setStyleSheet(
                f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none; padding: 6px 2px;"
            )
            self.lbl_mixer_empty.setWordWrap(True)
            self.card_mixer.add_widget(self.lbl_mixer_empty)
        for idx, app in enumerate(apps_data):
            a_frame = QFrame()
            a_frame.setObjectName("appMixerRow")
            self._mixer_frames.append(a_frame)

            af_l = VitreLayout.vertical(a_frame, spacing=6, margins=(10, 8, 10, 8))

            top_row = VitreLayout.horizontal()
            ai_lbl = QLabel()
            ai_lbl.setPixmap(SvgIconHelper.pixmap("volume_high" if idx == 0 else "layout", tokens['accent'], 18))
            ai_lbl.setStyleSheet("background: transparent; border: none;")
            top_row.addWidget(ai_lbl)

            ainfo = VitreLayout.vertical(spacing=1)
            at_lbl = QLabel(app.get("name", "App"))
            at_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
            
            comment_str = app.get("comment") or _(app.get("comment_key", ""))
            as_lbl = QLabel(comment_str)
            as_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            ainfo.addWidget(at_lbl)
            ainfo.addWidget(as_lbl)
            top_row.addLayout(ainfo, 1)

            badge_lbl = None
            if app.get("has_badge"):
                badge_lbl = QLabel(_("Audio Active"))
                badge_lbl.setStyleSheet(f"background: {tokens['success_bg']}; color: {tokens['success']}; border: 1px solid {tokens['success_border']}; font-size: 10px; font-weight: bold; border-radius: 4px; padding: 2px 6px;")
                top_row.addWidget(badge_lbl)

            af_l.addLayout(top_row)

            # Volume slider
            sl_row = VitreLayout.horizontal()
            lbl_app_vol = QLabel()
            lbl_app_vol.setPixmap(SvgIconHelper.pixmap("volume_high", tokens['text_secondary'], 16))
            sl_row.addWidget(lbl_app_vol)
            app_slider = VitreSlider(Qt.Horizontal, theme=self.theme)
            app_slider.setRange(0, 100)
            app_slider.setValue(80 - idx * 10)
            val_lbl = QLabel(f"%{80 - idx * 10}")
            val_lbl.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
            app_slider.valueChanged.connect(lambda v, l=val_lbl: l.setText(f"%{v}"))
            sl_row.addWidget(app_slider, 1)
            sl_row.addWidget(val_lbl)

            btn_amute = QPushButton(_("Mute"))
            btn_amute.setIcon(SvgIconHelper.fixed_icon("volume_mute", tokens['btn_text'], 13))
            btn_amute.setIconSize(QSize(13, 13))
            btn_amute.setCursor(Qt.PointingHandCursor)
            sl_row.addWidget(btn_amute)
            af_l.addLayout(sl_row)

            self.card_mixer.add_widget(a_frame)
            item_entry = {
                "kind": app["kind"],
                "name_lbl": at_lbl,
                "desc_lbl": as_lbl,
                "slider": app_slider,
                "btn_mute": btn_amute,
            }
            if badge_lbl:
                item_entry["badge"] = badge_lbl
            self.mixer_items.append(item_entry)

        layout.addWidget(self.card_mixer)

        # 5. PipeWire Engine Section
        self.sec_pw = QLabel(_("PipeWire & WirePlumber"))
        self.sec_pw.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_pw)

        self.card_pw = SettingCard(theme=self.theme)

        # Spatial 3D Audio
        self.sw_spatial = ToggleSwitch(True, theme=self.theme)
        self.row_spatial = SettingRow(_("Spatial Audio"), _("PipeWire 3D Spatial Engine"), self.sw_spatial, theme=self.theme)
        self.card_pw.add_widget(self.row_spatial)
        self.card_pw.add_separator()

        # Restart PipeWire
        pw_status_row = VitreLayout.horizontal()
        pw_info = VitreLayout.vertical(spacing=2)
        self.pw_title = QLabel(_("PipeWire Audio Server"))
        self.pw_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        backend_info = audio_service.get_backend_info() if hasattr(audio_service, "get_backend_info") else {"engine": "PipeWire 0.3.65"}
        eng_name = backend_info.get("engine", "PipeWire 0.3.65")
        self.pw_desc = QLabel(_("Engine: {engine} | Low Latency", engine=eng_name))
        self.pw_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        pw_info.addWidget(self.pw_title)
        pw_info.addWidget(self.pw_desc)
        pw_status_row.addLayout(pw_info, 1)

        self.btn_pw_restart = QPushButton("  " + _("Restart Service"))
        self.btn_pw_restart.setIcon(SvgIconHelper.fixed_icon("refresh", tokens['btn_text'], 13))
        self.btn_pw_restart.setIconSize(QSize(13, 13))
        self.btn_pw_restart.setCursor(Qt.PointingHandCursor)
        self.btn_pw_restart.clicked.connect(self._on_restart_pipewire)
        pw_status_row.addWidget(self.btn_pw_restart)
        self.card_pw.add_widget(self._wrap_layout(pw_status_row))

        layout.addWidget(self.card_pw)
        layout.addStretch(1)

        # Apply styles and state
        self._apply_button_styles()
        self._update_mute_ui()
        self._update_input_mute_ui()

    def _apply_button_styles(self):
        tokens = get_theme_tokens(self.theme)
        btn_base_style = f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """
        btn_small_style = f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 4px 12px;
                border-radius: 6px;
                font-size: 12px;
                min-height: 20px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """
        if hasattr(self, "btn_mute"):
            self.btn_mute.setStyleSheet(btn_base_style)
        if hasattr(self, "btn_test"):
            self.btn_test.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['accent']};
                    border: 1px solid {tokens['accent_light']};
                    color: #ffffff;
                    padding: 6px 14px;
                    border-radius: 6px;
                    font-size: 12px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: #2563eb;
                }}
            """)
        if hasattr(self, "btn_in_mute"):
            self.btn_in_mute.setStyleSheet(btn_base_style)
        if hasattr(self, "btn_test_mic"):
            self.btn_test_mic.setStyleSheet(btn_base_style)
        if hasattr(self, "btn_pw_restart"):
            self.btn_pw_restart.setStyleSheet(btn_base_style)

        for _, _, btn_prev, _, _, _ in getattr(self, "sound_event_widgets", []):
            btn_prev.setStyleSheet(btn_small_style)

        for item in getattr(self, "mixer_items", []):
            if "btn_mute" in item:
                item["btn_mute"].setStyleSheet(btn_small_style)

        for a_frame in getattr(self, "_mixer_frames", []):
            a_frame.setStyleSheet(f"""
                QFrame#appMixerRow {{
                    background: {tokens['row_bg']};
                    border: 1px solid {tokens['row_border']};
                    border-radius: 8px;
                    padding: 6px 10px;
                }}
                QFrame#appMixerRow > QLabel {{
                    background: transparent;
                    border: none;
                }}
            """)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        # Banner
        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#soundBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
        if hasattr(self, "icon_lbl"):
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("volume_high", tokens['banner_icon_fg'], 26))
        if hasattr(self, "title_lbl"):
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        # Section headers
        for sec_lbl in [getattr(self, "sec_out", None), getattr(self, "sec_in", None), getattr(self, "sec_fx", None), getattr(self, "sec_mixer", None), getattr(self, "sec_pw", None)]:
            if sec_lbl:
                sec_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")

        # Cards
        for card in [getattr(self, "card_out", None), getattr(self, "card_in", None), getattr(self, "card_fx", None), getattr(self, "card_mixer", None), getattr(self, "card_pw", None)]:
            if card:
                card.update_theme(self.theme)

        # Rows
        for row in [getattr(self, "row_out", None), getattr(self, "row_in", None), getattr(self, "row_events", None), getattr(self, "row_feedback", None), getattr(self, "row_spatial", None)]:
            if row:
                row.update_theme(self.theme)

        # Sliders & VU meters
        if hasattr(self, "slider_master"):
            self.slider_master.update_theme(self.theme)
        if hasattr(self, "slider_in"):
            self.slider_in.update_theme(self.theme)
        if hasattr(self, "vu_out"):
            self.vu_out.update_theme(self.theme)
        if hasattr(self, "vu_in"):
            self.vu_in.update_theme(self.theme)

        self._apply_button_styles()

    def _update_mute_ui(self):
        tokens = get_theme_tokens(self.theme)
        is_muted = getattr(audio_service, "is_muted", False)
        if hasattr(self, "btn_mute"):
            self.btn_mute.setText(_("Unmute") if is_muted else _("Mute"))
            self.btn_mute.setIcon(SvgIconHelper.fixed_icon("volume_mute" if is_muted else "volume_high", tokens['btn_text'], 14))

    def _update_input_mute_ui(self):
        tokens = get_theme_tokens(self.theme)
        is_in_muted = getattr(audio_service, "is_input_muted", False)
        if hasattr(self, "btn_in_mute"):
            self.btn_in_mute.setText(_("Unmute Microphone") if is_in_muted else _("Mute Microphone"))
            self.btn_in_mute.setIcon(SvgIconHelper.fixed_icon("mic_off" if is_in_muted else "mic", tokens['btn_text'], 14))

    def retranslate_ui(self, lang_code=None):
        """Retranslates all text across the view in-place without destroying layout."""
        if not hasattr(self, "title_lbl"):
            return

        # 1. Header Banner
        self.title_lbl.setText(_("Sound & PipeWire"))
        self.sub_lbl.setText(_("Volume levels, input/output devices, microphone controls and PipeWire audio server"))

        # 2. Output Section
        self.sec_out.setText(_("Output Device & Master Volume"))
        if hasattr(self, "row_out"):
            self.row_out.retranslate_ui(_("Output Device"), _("Speakers and playback devices"))
        if hasattr(self, "combo_out") and hasattr(self, "_sinks_data"):
            for idx, s in enumerate(self._sinks_data):
                if idx < self.combo_out.count():
                    self.combo_out.setItemText(idx, self._get_device_label(s))
        self.v_title.setText(_("Master Volume"))
        self.v_desc.setText(_("Master speaker and headphone audio volume"))
        self._update_mute_ui()
        self.btn_test.setText("  " + _("Play Test Sound"))

        # 3. Input Section
        self.sec_in.setText(_("Input Device (Microphone)"))
        if hasattr(self, "row_in"):
            self.row_in.retranslate_ui(_("Input Device"), _("Microphone and input audio sources"))
        if hasattr(self, "combo_in") and hasattr(self, "_sources_data"):
            for idx, src in enumerate(self._sources_data):
                if idx < self.combo_in.count():
                    self.combo_in.setItemText(idx, self._get_device_label(src))
        self.in_title.setText(_("Microphone Input Level"))
        self.in_desc.setText(_("Recording sensitivity and voice communication"))
        self._update_input_mute_ui()
        self.m_title.setText(_("Live Microphone Level"))
        self.btn_test_mic.setText("  " + _("Start Live Test"))

        # 4. System Sound Effects
        self.sec_fx.setText(_("System Sound Effects"))
        if hasattr(self, "row_events"):
            self.row_events.retranslate_ui(_("System Event Sounds"), _("Enable notification, error, and calendar alert sounds"))
        if hasattr(self, "row_feedback"):
            self.row_feedback.retranslate_ui(_("Volume Change Feedback"), _("Play audible feedback beep when adjusting volume"))
        self.lbl_st_title.setText(_("Sound Theme"))
        if hasattr(self, "combo_st"):
            self.combo_st.setItemText(0, _("Artan Modern Synthesizer (Built-in)"))
            self.combo_st.setItemText(1, _("Freedesktop Standard (.oga)"))
            self.combo_st.setItemText(2, _("Silent / Minimal"))

        # Preview list
        for st_lbl, sd_lbl, btn_prev, title_k, type_str, desc_k in getattr(self, "sound_event_widgets", []):
            st_lbl.setText(_(title_k))
            sd_lbl.setText(_("Tone: {type} | {desc}", type=type_str, desc=_(desc_k)))
            btn_prev.setText(_("Play"))

        # 5. App Volume Mixer
        self.sec_mixer.setText(_("App Volume Mixer"))
        if hasattr(self, "lbl_mixer_empty") and self.lbl_mixer_empty:
            self.lbl_mixer_empty.setText(_("No applications are currently playing audio."))
        for item in getattr(self, "mixer_items", []):
            if "badge" in item:
                item["badge"].setText(_("Audio Active"))
            if "btn_mute" in item:
                item["btn_mute"].setText(_("Mute"))

        # 6. PipeWire Engine Section
        self.sec_pw.setText(_("PipeWire & WirePlumber"))
        if hasattr(self, "row_spatial"):
            self.row_spatial.retranslate_ui(_("Spatial Audio"), _("PipeWire 3D Spatial Engine"))
        self.pw_title.setText(_("PipeWire Audio Server"))
        backend_info = audio_service.get_backend_info() if hasattr(audio_service, "get_backend_info") else {"engine": "PipeWire 0.3.65"}
        eng_name = backend_info.get("engine", "PipeWire 0.3.65")
        self.pw_desc.setText(_("Engine: {engine} | Low Latency", engine=eng_name))
        self.btn_pw_restart.setText("  " + _("Restart Service"))

    def _on_master_volume_changed(self, val: int):
        self.lbl_master_val.setText(f"%{val}")
        audio_service.set_volume(val)
        if getattr(self, "sw_feedback", None) and self.sw_feedback.isChecked():
            audio_service.play_sound("click")

    def _on_input_volume_changed(self, val: int):
        self.lbl_in_val.setText(f"%{val}")
        audio_service.set_input_volume(val)

    def _on_toggle_mute(self):
        audio_service.toggle_mute()
        self._update_mute_ui()

    def _on_toggle_input_mute(self):
        audio_service.toggle_input_mute()
        self._update_input_mute_ui()

    def _on_test_speaker(self):
        audio_service.play_sound("test")

    def _on_test_microphone(self):
        audio_service.start_mic_test()

    def _play_preview_sound(self, sound_type: str):
        audio_service.play_sound(sound_type)

    def _on_restart_pipewire(self):
        audio_service.restart_pipewire()


__all__ = ["SoundView"]
