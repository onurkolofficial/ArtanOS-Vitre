"""
Vitre Settings - Sound & PipeWire View (Ses & PipeWire)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QSlider, QComboBox
)
from PySide6.QtCore import Qt, QSize
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets.vu_meter import LiveVuMeter
from src.vitre_settings.widgets.dropdown import QVitreDropDown
from src.vitre_settings.widgets import QVitreSlider
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.audio import audio_service
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.config import config
from src.vitre_shell.i18n import _


class SoundView(QWidget):
    """
    Audio management: Output/Input devices, Master volume, VU-Meter, System sounds, and PipeWire engine.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()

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
        self.banner.setObjectName("soundBanner")
        self.banner.setStyleSheet(f"""
            QFrame#soundBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("volume_high", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Sound & PipeWire"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Ses düzeyleri, giriş/çıkış cihazları, mikrofon denetimi ve PipeWire ses sunucusu"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        vol = audio_service.volume
        is_muted = audio_service.is_muted

        # 1. Output Section
        self.sec_out = QLabel(_("Output Device") + " & " + _("Master Volume"))
        self.sec_out.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_out)

        card_out = SettingCard(theme=self.theme)

        # Output Device Combo
        combo_out = QVitreDropDown(theme=self.theme)
        sinks = audio_service.get_sinks()
        for s in sinks:
            icon_name = s.get("icon", "volume_high")
            ic = SvgIconHelper.fixed_icon(icon_name, "#38bdf8", 16)
            combo_out.addItem(ic, s.get("label", s.get("name")), s.get("id"))
        combo_out.currentIndexChanged.connect(lambda idx: audio_service.set_default_sink(combo_out.itemData(idx)))
        row_out = SettingRow(_("Output Device"), _("Sound & PipeWire"), combo_out, theme=self.theme)
        card_out.add_widget(row_out)
        card_out.add_separator()

        # Master Volume Slider & Test Button
        vol_header = QHBoxLayout()
        vol_info = QVBoxLayout()
        vol_info.setSpacing(2)
        v_title = QLabel(_("Master Volume"))
        v_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        v_desc = QLabel("Ana hoparlör / kulaklık ses seviyesi")
        v_desc.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        vol_info.addWidget(v_title)
        vol_info.addWidget(v_desc)
        vol_header.addLayout(vol_info, 1)

        btn_mute = QPushButton(_("Unmute") if is_muted else _("Mute"))
        btn_mute.setStyleSheet(f"""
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
        """)
        btn_mute.setCursor(Qt.PointingHandCursor)
        btn_mute.setIcon(SvgIconHelper.fixed_icon("volume_mute", tokens['btn_text'], 14))
        btn_mute.setIconSize(QSize(14, 14))
        btn_mute.clicked.connect(self._on_toggle_mute)
        vol_header.addWidget(btn_mute)

        btn_test = QPushButton("  Test Sesi Çal")
        btn_test.setIcon(SvgIconHelper.fixed_icon("volume_high", "#ffffff", 14))
        btn_test.setIconSize(QSize(14, 14))
        btn_test.setStyleSheet(f"""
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
        btn_test.setCursor(Qt.PointingHandCursor)
        btn_test.clicked.connect(self._on_test_speaker)
        vol_header.addWidget(btn_test)
        card_out.add_widget(self._wrap_layout(vol_header))

        # Slider + VU Meter
        vol_slider_row = QHBoxLayout()
        lbl_v_low = QLabel()
        lbl_v_low.setPixmap(SvgIconHelper.pixmap("volume_low", tokens['text_secondary'], 16))
        vol_slider_row.addWidget(lbl_v_low)
        self.slider_master = QVitreSlider(Qt.Horizontal, theme=self.theme)
        self.slider_master.setRange(0, 100)
        self.slider_master.setValue(vol)
        self.slider_master.valueChanged.connect(self._on_master_volume_changed)
        vol_slider_row.addWidget(self.slider_master, 1)

        self.lbl_master_val = QLabel(f"%{vol}")
        self.lbl_master_val.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
        vol_slider_row.addWidget(self.lbl_master_val)
        card_out.add_widget(self._wrap_layout(vol_slider_row))

        self.vu_out = LiveVuMeter(theme=self.theme)
        card_out.add_widget(self.vu_out)
        layout.addWidget(card_out)

        # 2. Input Section
        self.sec_in = QLabel(_("Input Device") + " (" + _("Microphone") + ")")
        self.sec_in.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_in)

        card_in = SettingCard(theme=self.theme)

        # Input Device Combo
        combo_in = QVitreDropDown(theme=self.theme)
        sources = audio_service.get_sources()
        for src in sources:
            icon_name = src.get("icon", "mic")
            ic = SvgIconHelper.fixed_icon(icon_name, "#38bdf8", 16)
            combo_in.addItem(ic, src.get("label", src.get("name")), src.get("id"))
        combo_in.currentIndexChanged.connect(lambda idx: audio_service.set_default_source(combo_in.itemData(idx)))
        row_in = SettingRow(_("Input Device"), "Mikrofon ve giriş kaynakları", combo_in, theme=self.theme)
        card_in.add_widget(row_in)
        card_in.add_separator()

        # Input Level Row
        in_vol_row = QHBoxLayout()
        in_info = QVBoxLayout()
        in_info.setSpacing(2)
        in_title = QLabel("Mikrofon Giriş Seviyesi")
        in_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        in_desc = QLabel("Kayıt ve sesli iletişim hassasiyeti")
        in_desc.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        in_info.addWidget(in_title)
        in_info.addWidget(in_desc)
        in_vol_row.addLayout(in_info, 1)

        btn_in_mute = QPushButton("Mikrofonu Sustur")
        btn_in_mute.setStyleSheet(f"""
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
        """)
        btn_in_mute.setCursor(Qt.PointingHandCursor)
        btn_in_mute.setIcon(SvgIconHelper.fixed_icon("mic_off", tokens['btn_text'], 14))
        btn_in_mute.setIconSize(QSize(14, 14))
        btn_in_mute.clicked.connect(self._on_toggle_input_mute)
        in_vol_row.addWidget(btn_in_mute)
        card_in.add_widget(self._wrap_layout(in_vol_row))

        # Input slider
        in_slider_row = QHBoxLayout()
        lbl_mic = QLabel()
        lbl_mic.setPixmap(SvgIconHelper.pixmap("volume_high", tokens['text_secondary'], 16))
        in_slider_row.addWidget(lbl_mic)
        self.slider_in = QVitreSlider(Qt.Horizontal, theme=self.theme)
        self.slider_in.setRange(0, 100)
        self.slider_in.setValue(audio_service.input_volume)
        self.slider_in.valueChanged.connect(self._on_input_volume_changed)
        in_slider_row.addWidget(self.slider_in, 1)

        self.lbl_in_val = QLabel(f"%{audio_service.input_volume}")
        self.lbl_in_val.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {tokens['text_main']}; min-width: 38px; background: transparent; border: none;")
        in_slider_row.addWidget(self.lbl_in_val)
        card_in.add_widget(self._wrap_layout(in_slider_row))

        # Mic test button & input VU meter
        mic_test_row = QHBoxLayout()
        m_title = QLabel("Mikrofon Canlı Seviyesi")
        m_title.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {tokens['text_secondary']}; background: transparent; border: none;")
        mic_test_row.addWidget(m_title)
        mic_test_row.addStretch(1)

        btn_test_mic = QPushButton("  Canlı Test Başlat")
        btn_test_mic.setIcon(SvgIconHelper.fixed_icon("play", tokens['btn_text'], 13))
        btn_test_mic.setIconSize(QSize(13, 13))
        btn_test_mic.setStyleSheet(f"""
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
        """)
        btn_test_mic.setCursor(Qt.PointingHandCursor)
        btn_test_mic.clicked.connect(self._on_test_microphone)
        mic_test_row.addWidget(btn_test_mic)
        card_in.add_widget(self._wrap_layout(mic_test_row))

        self.vu_in = LiveVuMeter(20, theme=self.theme)
        card_in.add_widget(self.vu_in)
        layout.addWidget(card_in)

        # 3. System Sound Effects
        self.sec_fx = QLabel("Sistem Ses Efektleri")
        self.sec_fx.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_fx)

        card_fx = SettingCard(theme=self.theme)
        sw_events = ToggleSwitch(True, theme=self.theme)
        row_events = SettingRow("Sistem Olay Sesleri", "Bildirim, hata ve takvim uyarı seslerini etkinleştir", sw_events, theme=self.theme)
        card_fx.add_widget(row_events)
        card_fx.add_separator()

        self.sw_feedback = ToggleSwitch(True, theme=self.theme)
        row_feedback = SettingRow("Ses Seviyesi Değişim Geri Bildirimi", "Ses açılıp kısılırken anlık bip sesi çal", self.sw_feedback, theme=self.theme)
        card_fx.add_widget(row_feedback)
        card_fx.add_separator()

        # Sound Theme Picker
        sound_theme_box = QHBoxLayout()
        lbl_st_title = QLabel("Ses Teması")
        lbl_st_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        sound_theme_box.addWidget(lbl_st_title)
        sound_theme_box.addStretch(1)

        combo_st = QVitreDropDown(theme=self.theme)
        combo_st.addItem("Artan Linux Modern Sentezleyici (app.js Dahili)", "linos-synth")
        combo_st.addItem("Freedesktop Standart (.oga)", "freedesktop")
        combo_st.addItem("Sessiz / Minimal", "minimal")
        sound_theme_box.addWidget(combo_st)
        card_fx.add_widget(self._wrap_layout(sound_theme_box))
        card_fx.add_separator()

        # Audio Sound Event Preview list - all 7 app.js sound types
        sound_events = [
            ("Giriş Sesi (Startup)", "startup", "Oturum açıldığında çalınan 5-nota akor melodisi (E4-A5)"),
            ("Bildirim Sesi (Notification)", "notification", "Yeni bildirim ve mesajlar için çift tonlu çan (D5-A5)"),
            ("Zil & Test Melodisi (Chime)", "chime", "C5-E5-G5 3-nota arpej test melodisi"),
            ("Hata ve İkaz Uyarısı (Alert)", "alert", "Sawtooth dalgalı çift tonlu işlem ve hata uyarısı"),
            ("Çöp Kutusu & Silme (Trash)", "trash", "Frekans düşüşlü (pitch-sweep) silme ve çöp efekti"),
            ("Aygıt Bağlantısı (Device)", "device", "A4-C#5-E5 hızlı donanım ve aygıt bağlantı sesi"),
            ("Dokunsal Tıklama (Click)", "click", "Hızlı mikro-klik dokunsal ses geri bildirimi"),
        ]
        for s_idx, (s_title, s_type, s_desc) in enumerate(sound_events):
            if s_idx > 0:
                card_fx.add_separator()
            sd_row = QHBoxLayout()
            sd_info = QVBoxLayout()
            sd_info.setSpacing(1)
            st_lbl = QLabel(s_title)
            st_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
            sd_lbl = QLabel(f"Ton: {s_type} | {s_desc}")
            sd_lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            sd_info.addWidget(st_lbl)
            sd_info.addWidget(sd_lbl)
            sd_row.addLayout(sd_info, 1)

            btn_prev = QPushButton(_("Play"))
            btn_prev.setStyleSheet(f"""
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
            """)
            btn_prev.setIcon(SvgIconHelper.fixed_icon("play", tokens['btn_text'], 12))
            btn_prev.setIconSize(QSize(12, 12))
            btn_prev.setCursor(Qt.PointingHandCursor)
            btn_prev.clicked.connect(lambda _, st=s_type: self._play_preview_sound(st))
            sd_row.addWidget(btn_prev)
            card_fx.add_widget(self._wrap_layout(sd_row))

        layout.addWidget(card_fx)

        # 4. App Volume Mixer
        self.sec_mixer = QLabel("Uygulama Ses Düzeyleri (Mikser)")
        self.sec_mixer.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_mixer)

        card_mixer = SettingCard(theme=self.theme)
        apps = [
            {"name": "Brave Browser", "comment": "YouTube - Artan Linux Tanıtım Videosu", "icon": "brave"},
            {"name": "Spotify", "comment": "Çalıyor: Synthwave Chill Beats", "icon": "spotify"},
            {"name": "VLC Media Player", "comment": "Durduruldu", "icon": "vlc"},
        ]
        for idx, app in enumerate(apps):
            a_frame = QFrame()
            a_frame.setObjectName("appMixerRow")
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
            af_l = QVBoxLayout(a_frame)
            af_l.setContentsMargins(10, 8, 10, 8)
            af_l.setSpacing(6)

            top_row = QHBoxLayout()
            ai_lbl = QLabel()
            ai_lbl.setPixmap(SvgIconHelper.pixmap("volume_high" if idx == 0 else "layout", tokens['accent'], 18))
            ai_lbl.setStyleSheet("background: transparent; border: none;")
            top_row.addWidget(ai_lbl)

            ainfo = QVBoxLayout()
            ainfo.setSpacing(1)
            at_lbl = QLabel(app.get("name", "App"))
            at_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
            as_lbl = QLabel(app.get("comment", ""))
            as_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            ainfo.addWidget(at_lbl)
            ainfo.addWidget(as_lbl)
            top_row.addLayout(ainfo, 1)

            if idx == 0:
                badge = QLabel("Audio Active")
                badge.setStyleSheet(f"background: {tokens['success_bg']}; color: {tokens['success']}; border: 1px solid {tokens['success_border']}; font-size: 10px; font-weight: bold; border-radius: 4px; padding: 2px 6px;")
                top_row.addWidget(badge)

            af_l.addLayout(top_row)

            # Volume slider
            sl_row = QHBoxLayout()
            lbl_app_vol = QLabel()
            lbl_app_vol.setPixmap(SvgIconHelper.pixmap("volume_high", tokens['text_secondary'], 16))
            sl_row.addWidget(lbl_app_vol)
            app_slider = QVitreSlider(Qt.Horizontal, theme=self.theme)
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
            btn_amute.setStyleSheet(f"""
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
            """)
            sl_row.addWidget(btn_amute)
            af_l.addLayout(sl_row)

            card_mixer.add_widget(a_frame)

        layout.addWidget(card_mixer)

        # 5. PipeWire Engine Section
        self.sec_pw = QLabel("PipeWire & WirePlumber")
        self.sec_pw.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_pw)

        card_pw = SettingCard(theme=self.theme)

        # Spatial 3D Audio
        sw_spatial = ToggleSwitch(True, theme=self.theme)
        row_spatial = SettingRow(_("Spatial Audio"), "PipeWire 3D Spatial Engine", sw_spatial, theme=self.theme)
        card_pw.add_widget(row_spatial)
        card_pw.add_separator()

        # Restart PipeWire
        pw_status_row = QHBoxLayout()
        pw_info = QVBoxLayout()
        pw_info.setSpacing(2)
        pw_title = QLabel("PipeWire Ses Sunucusu")
        pw_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        backend_info = audio_service.get_backend_info() if hasattr(audio_service, "get_backend_info") else {"engine": "PipeWire 0.3.65"}
        pw_desc = QLabel(f"Motor: {backend_info.get('engine', 'PipeWire 0.3.65')} | Düşük gecikme")
        pw_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        pw_info.addWidget(pw_title)
        pw_info.addWidget(pw_desc)
        pw_status_row.addLayout(pw_info, 1)

        btn_pw_restart = QPushButton("  Servisi Yeniden Başlat")
        btn_pw_restart.setIcon(SvgIconHelper.fixed_icon("refresh", tokens['btn_text'], 13))
        btn_pw_restart.setIconSize(QSize(13, 13))
        btn_pw_restart.setStyleSheet(f"""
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
        """)
        btn_pw_restart.setCursor(Qt.PointingHandCursor)
        btn_pw_restart.clicked.connect(self._on_restart_pipewire)
        pw_status_row.addWidget(btn_pw_restart)
        card_pw.add_widget(self._wrap_layout(pw_status_row))

        layout.addWidget(card_pw)
        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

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
        self._init_ui()

    def _on_toggle_input_mute(self):
        audio_service.toggle_input_mute()
        self._init_ui()

    def _on_test_speaker(self):
        audio_service.play_sound("test")

    def _on_test_microphone(self):
        audio_service.start_mic_test()

    def _play_preview_sound(self, sound_type: str):
        audio_service.play_sound(sound_type)


    def _on_restart_pipewire(self):
        audio_service.restart_pipewire()
        self._init_ui()
