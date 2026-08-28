"""
LinOS Settings - Sound & PipeWire View (Ses & PipeWire)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QSlider, QComboBox
)
from PySide6.QtCore import Qt
from src.linos_settings.widgets.cards import SettingCard, SettingRow
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_settings.widgets.vu_meter import LiveVuMeter
from src.linos_shell.services.audio import audio_service
from src.linos_shell.services.apps_manager import apps_manager
from src.linos_shell.core.config import config
from src.linos_shell.i18n import _


class SoundView(QWidget):
    """
    Audio management: Output/Input devices, Master volume, VU-Meter, System sounds, and PipeWire engine.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        vol = audio_service.volume
        is_muted = audio_service.is_muted

        # 1. Output Section
        sec_out = QLabel(_("Output Device") + " & " + _("Master Volume"))
        sec_out.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        layout.addWidget(sec_out)

        card_out = SettingCard()

        # Output Device
        combo_out = QComboBox()
        combo_out.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 4px 8px; color: #ffffff; font-size: 12px; min-width: 240px;")
        combo_out.addItem("🔊 Hoparlör (Realtek ALC294 HD Audio)", "speakers")
        combo_out.addItem("🎧 Kulaklık (Bluetooth / Analog)", "headphones")
        combo_out.addItem("🖥️ HDMI / DisplayPort Audio", "hdmi")
        row_out = SettingRow(_("Output Device"), _("Sound & PipeWire"), combo_out)
        card_out.add_widget(row_out)
        card_out.add_separator()

        # Master Volume Slider & Test Button
        vol_header = QHBoxLayout()
        vol_info = QVBoxLayout()
        vol_info.setSpacing(2)
        v_title = QLabel(_("Master Volume"))
        v_title.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        v_desc = QLabel(_("Sound & PipeWire"))
        v_desc.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        vol_info.addWidget(v_title)
        vol_info.addWidget(v_desc)
        vol_header.addLayout(vol_info, 1)

        btn_mute = QPushButton(_("Unmute") if is_muted else _("Mute"))
        btn_mute.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 4px 10px; border-radius: 4px; font-size: 11px;")
        btn_mute.setCursor(Qt.PointingHandCursor)
        btn_mute.clicked.connect(self._on_toggle_mute)
        vol_header.addWidget(btn_mute)

        btn_test = QPushButton("▶ " + _("Test"))
        btn_test.setStyleSheet("background: #3b82f6; border: 1px solid #2563eb; color: #ffffff; padding: 4px 10px; border-radius: 4px; font-size: 11px; font-weight: 600;")
        btn_test.setCursor(Qt.PointingHandCursor)
        btn_test.clicked.connect(self._on_test_sound)
        vol_header.addWidget(btn_test)
        card_out.add_widget(self._wrap_layout(vol_header))

        # Slider bar
        vol_slider_box = QHBoxLayout()
        vol_slider_box.setSpacing(10)
        icon_spk = QLabel("🔇" if is_muted else ("🔊" if vol > 50 else "🔉"))
        icon_spk.setStyleSheet("font-size: 16px;")
        vol_slider_box.addWidget(icon_spk)

        self.slider_master = QSlider(Qt.Horizontal)
        self.slider_master.setRange(0, 100)
        self.slider_master.setValue(0 if is_muted else vol)
        self.slider_master.valueChanged.connect(self._on_slider_vol_changed)
        vol_slider_box.addWidget(self.slider_master, 1)

        self.lbl_master_val = QLabel(f"%{0 if is_muted else vol}")
        self.lbl_master_val.setStyleSheet("font-size: 12px; font-weight: bold; color: #ffffff; min-width: 38px;")
        vol_slider_box.addWidget(self.lbl_master_val)
        card_out.add_widget(self._wrap_layout(vol_slider_box))
        card_out.add_separator()

        # Balance Slider
        bal_box = QHBoxLayout()
        bal_box.addWidget(QLabel("L"))
        slider_bal = QSlider(Qt.Horizontal)
        slider_bal.setRange(0, 100)
        slider_bal.setValue(50)
        bal_box.addWidget(slider_bal, 1)
        bal_box.addWidget(QLabel("R"))
        row_bal = SettingRow("Balance", "L / R", self._wrap_layout(bal_box))
        card_out.add_widget(row_bal)

        layout.addWidget(card_out)

        # 2. Input / Microphone Section
        sec_in = QLabel(_("Input Device"))
        sec_in.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_in)

        card_in = SettingCard()

        # Input device
        combo_in = QComboBox()
        combo_in.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 4px 8px; color: #ffffff; font-size: 12px; min-width: 240px;")
        combo_in.addItem("🎙️ Dahili Mikrofon Dizisi (HD Audio)", "internal")
        combo_in.addItem("🎧 Headset Mikrofon", "bt-mic")
        combo_in.addItem("🎤 USB Studio Microphone", "usb-mic")
        row_in = SettingRow(_("Input Device"), "PipeWire Audio Capture", combo_in)
        card_in.add_widget(row_in)
        card_in.add_separator()

        # Mic Slider & Test
        mic_header = QHBoxLayout()
        mic_info = QVBoxLayout()
        mic_info.setSpacing(2)
        m_title = QLabel(_("Microphone Input Level"))
        m_title.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        m_desc = QLabel(_("Input Device"))
        m_desc.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        mic_info.addWidget(m_title)
        mic_info.addWidget(m_desc)
        mic_header.addLayout(mic_info, 1)

        btn_test_mic = QPushButton("🎙️ " + _("Test"))
        btn_test_mic.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 4px 10px; border-radius: 4px; font-size: 11px;")
        btn_test_mic.setCursor(Qt.PointingHandCursor)
        btn_test_mic.clicked.connect(self._on_test_mic)
        mic_header.addWidget(btn_test_mic)
        card_in.add_widget(self._wrap_layout(mic_header))

        # Mic slider bar
        mic_box = QHBoxLayout()
        mic_box.addWidget(QLabel("🎙️"))
        slider_mic = QSlider(Qt.Horizontal)
        slider_mic.setRange(0, 100)
        slider_mic.setValue(80)
        lbl_mic_val = QLabel("%80")
        lbl_mic_val.setStyleSheet("font-size: 12px; font-weight: bold; color: #ffffff; min-width: 38px;")
        slider_mic.valueChanged.connect(lambda v: lbl_mic_val.setText(f"%{v}"))
        mic_box.addWidget(slider_mic, 1)
        mic_box.addWidget(lbl_mic_val)
        card_in.add_widget(self._wrap_layout(mic_box))
        card_in.add_separator()

        # Live VU-Meter
        vu_header = QHBoxLayout()
        vu_title = QLabel("VU-Meter (Peak Level):")
        vu_title.setStyleSheet("font-size: 11.5px; font-weight: 600; color: #94a3b8;")
        vu_db = QLabel("-48 dB ... 0 dB (Peak)")
        vu_db.setStyleSheet("font-size: 10.5px; color: #71717a;")
        vu_header.addWidget(vu_title)
        vu_header.addStretch(1)
        vu_header.addWidget(vu_db)
        card_in.add_widget(self._wrap_layout(vu_header))

        self.vu_meter = LiveVuMeter(24)
        card_in.add_widget(self.vu_meter)

        layout.addWidget(card_in)

        # 3. System Sounds
        sec_sys = QLabel(_("System Sounds"))
        sec_sys.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_sys)

        card_sys = SettingCard()
        sounds = [
            ("🚀", "LinOS Login / Startup Sound", True),
            ("🔔", "Notification & Alert Sound", True),
            ("🖱️", "Window & Button Feedback", True),
            ("⚠️", "Critical System Warning", True),
        ]
        for icon, s_name, default_on in sounds:
            s_row = QHBoxLayout()
            s_icon = QLabel(icon)
            s_icon.setStyleSheet("font-size: 16px;")
            s_row.addWidget(s_icon)

            s_info = QVBoxLayout()
            s_info.setSpacing(1)
            st_lbl = QLabel(s_name)
            st_lbl.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #ffffff;")
            s_info.addWidget(st_lbl)
            s_row.addLayout(s_info, 1)

            btn_s_test = QPushButton("▶ " + _("Test"))
            btn_s_test.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 2px 8px; border-radius: 4px; font-size: 10.5px;")
            btn_s_test.setCursor(Qt.PointingHandCursor)
            s_row.addWidget(btn_s_test)

            sw_s = ToggleSwitch(default_on)
            s_row.addWidget(sw_s)

            card_sys.add_widget(self._wrap_layout(s_row))

        layout.addWidget(card_sys)

        # 4. App Volume Mixer (Dynamic installed applications)
        sec_mixer = QLabel(_("App Volume Mixer"))
        sec_mixer.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_mixer)

        card_mixer = SettingCard()
        installed_apps = apps_manager.apps
        # Select up to 4 real apps from the system
        mixer_targets = []
        for app in installed_apps:
            if any(k in app["name"].lower() for k in ("browser", "firefox", "chrome", "edge", "vlc", "player", "media", "code", "terminal")):
                mixer_targets.append(app)
            if len(mixer_targets) >= 4:
                break

        if not mixer_targets and installed_apps:
            mixer_targets = installed_apps[:3]

        for idx, app in enumerate(mixer_targets):
            a_frame = QFrame()
            a_frame.setStyleSheet("background: rgba(255, 255, 255, 0.02); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 8px 10px;")
            af_l = QVBoxLayout(a_frame)
            af_l.setSpacing(6)

            top_row = QHBoxLayout()
            ai_lbl = QLabel("🎵" if idx == 0 else "💻")
            ai_lbl.setStyleSheet("font-size: 18px;")
            top_row.addWidget(ai_lbl)

            ainfo = QVBoxLayout()
            ainfo.setSpacing(1)
            at_lbl = QLabel(app.get("name", "App"))
            at_lbl.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #ffffff;")
            as_lbl = QLabel(app.get("comment", ""))
            as_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
            ainfo.addWidget(at_lbl)
            ainfo.addWidget(as_lbl)
            top_row.addLayout(ainfo, 1)

            if idx == 0:
                badge = QLabel("🎵 Audio Active")
                badge.setStyleSheet("background: rgba(16, 185, 129, 0.18); color: #34d399; font-size: 10px; font-weight: bold; border-radius: 4px; padding: 2px 6px;")
                top_row.addWidget(badge)

            af_l.addLayout(top_row)

            # Volume slider
            sl_row = QHBoxLayout()
            sl_row.addWidget(QLabel("🔊"))
            app_slider = QSlider(Qt.Horizontal)
            app_slider.setRange(0, 100)
            app_slider.setValue(80 - idx * 10)
            val_lbl = QLabel(f"%{80 - idx * 10}")
            val_lbl.setStyleSheet("font-size: 11.5px; font-weight: bold; color: #ffffff; min-width: 38px;")
            app_slider.valueChanged.connect(lambda v, l=val_lbl: l.setText(f"%{v}"))
            sl_row.addWidget(app_slider, 1)
            sl_row.addWidget(val_lbl)

            btn_amute = QPushButton(_("Mute"))
            btn_amute.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 3px 8px; border-radius: 4px; font-size: 11px;")
            sl_row.addWidget(btn_amute)
            af_l.addLayout(sl_row)

            card_mixer.add_widget(a_frame)

        layout.addWidget(card_mixer)

        # 5. PipeWire Engine Section
        sec_pw = QLabel("PipeWire & WirePlumber")
        sec_pw.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_pw)

        card_pw = SettingCard()

        # Spatial 3D Audio
        sw_spatial = ToggleSwitch(True)
        row_spatial = SettingRow(_("Spatial Audio"), "PipeWire 3D Spatial Engine", sw_spatial)
        card_pw.add_widget(row_spatial)
        card_pw.add_separator()

        # Restart PipeWire
        pw_status_row = QHBoxLayout()
        lbl_pws = QLabel("PipeWire: <b style='color:#34d399;'>● pipewire.service (Active / Running)</b>")
        lbl_pws.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        pw_status_row.addWidget(lbl_pws)
        pw_status_row.addStretch(1)

        btn_restart_pw = QPushButton("🔄 " + _("Restart PipeWire"))
        btn_restart_pw.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 4px 10px; border-radius: 4px; font-size: 11px;")
        btn_restart_pw.setCursor(Qt.PointingHandCursor)
        pw_status_row.addWidget(btn_restart_pw)
        card_pw.add_widget(self._wrap_layout(pw_status_row))

        layout.addWidget(card_pw)
        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _on_slider_vol_changed(self, val: int):
        audio_service.set_volume(val, show_osd=False)
        self.lbl_master_val.setText(f"%{val}")

    def _on_toggle_mute(self):
        audio_service.toggle_mute(show_osd=False)
        self._init_ui()

    def _on_test_sound(self):
        pass

    def _on_test_mic(self):
        self.vu_meter.start_test_animation(2500)
