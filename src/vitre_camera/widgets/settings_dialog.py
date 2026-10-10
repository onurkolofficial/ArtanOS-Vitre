# -*- coding: utf-8 -*-
"""
Vitre Camera - In-App Camera Settings Dialog
Implements QVitreDialog system window for multi-device camera selection (USB, wireless, integrated),
video resolution, microphone choice, mirror mode, shutter sound, and storage paths.
"""

from pathlib import Path
from typing import List

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QRadioButton, QButtonGroup, QComboBox, QCheckBox, QScrollArea
)
from PySide6.QtGui import QCursor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.dialog import QVitreDialog
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_camera.models import CameraDeviceItem


class CameraSettingsDialog(QVitreDialog):
    """
    Acrylic system dialog for selecting camera devices, microphone,
    photo/video resolutions, and camera preferences.
    """
    def __init__(self, config, controller, theme=None, parent=None):
        self.config = config
        self.controller = controller

        super().__init__(
            title=_("Camera Settings"),
            icon_name="camera",
            theme=theme,
            parent=parent,
            modal=True
        )
        self.setFixedSize(460, 580)

        # Scroll Area for clean presentation with transparent acrylic background
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        scroll.viewport().setAutoFillBackground(False)
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 6px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.20);
                border-radius: 3px;
                min-height: 24px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(255, 255, 255, 0.35);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                background: transparent;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
            }
        """)

        container = QWidget()
        container.setObjectName("cameraSettingsContainer")
        container.setAttribute(Qt.WA_TranslucentBackground, True)
        container.setStyleSheet("QWidget#cameraSettingsContainer { background: transparent; }")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(4, 2, 8, 4)
        layout.setSpacing(16)

        # -------------------------------------------------------------
        # Section 1: Camera Hardware Devices (USB / Wireless / Built-in)
        # -------------------------------------------------------------
        sec_dev_hdr = QHBoxLayout()
        lbl_dev_title = QLabel(_("Camera Device"))
        lbl_dev_title.setStyleSheet("font-size: 13px; font-weight: 800; color: #38bdf8;")
        sec_dev_hdr.addWidget(lbl_dev_title)
        sec_dev_hdr.addStretch(1)

        btn_refresh_devs = QPushButton(" " + _("Refresh Devices"))
        btn_refresh_devs.setCursor(QCursor(Qt.PointingHandCursor))
        btn_refresh_devs.setIcon(SvgIconHelper.icon("refresh", "#94a3b8", 12))
        btn_refresh_devs.setIconSize(QSize(12, 12))
        btn_refresh_devs.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 3px 8px;
                color: #94a3b8;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.15);
                border-color: #38bdf8;
                color: #ffffff;
            }
        """)
        btn_refresh_devs.clicked.connect(self._refresh_device_cards)
        sec_dev_hdr.addWidget(btn_refresh_devs)
        layout.addLayout(sec_dev_hdr)

        self.devs_container = QFrame()
        self.devs_container.setObjectName("devsContainerCard")
        self.devs_container.setStyleSheet("""
            QFrame#devsContainerCard {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 10px;
                padding: 4px;
            }
        """)
        self.devs_layout = QVBoxLayout(self.devs_container)
        self.devs_layout.setContentsMargins(6, 6, 6, 6)
        self.devs_layout.setSpacing(6)
        self.dev_btn_group = QButtonGroup(self)

        layout.addWidget(self.devs_container)
        self._refresh_device_cards()

        # -------------------------------------------------------------
        # -------------------------------------------------------------
        # Section 2: Audio & Microphone Selection
        # -------------------------------------------------------------
        lbl_audio_title = QLabel(_("Audio & Microphone"))
        lbl_audio_title.setStyleSheet("font-size: 13px; font-weight: 800; color: #38bdf8; background: transparent; border: none;")
        layout.addWidget(lbl_audio_title)

        audio_box = QFrame()
        audio_box.setObjectName("audioCard")
        audio_box.setStyleSheet("""
            QFrame#audioCard {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 10px;
                padding: 8px;
            }
        """)
        audio_layout = QVBoxLayout(audio_box)
        audio_layout.setSpacing(8)

        self.chk_audio = QCheckBox(_("Record Audio in Videos"))
        self.chk_audio.setChecked(self.config.audio_enabled)
        self.chk_audio.setCursor(QCursor(Qt.PointingHandCursor))
        self.chk_audio.setStyleSheet("""
            QCheckBox { color: #f1f5f9; font-size: 12.5px; font-weight: 600; background: transparent; }
            QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid rgba(255, 255, 255, 0.25); background: rgba(255, 255, 255, 0.08); }
            QCheckBox::indicator:checked { background: #0284c7; border-color: #38bdf8; }
        """)
        self.chk_audio.toggled.connect(self._on_audio_toggled)
        audio_layout.addWidget(self.chk_audio)

        mic_row = QHBoxLayout()
        mic_row.setSpacing(8)
        lbl_mic = QLabel(_("Microphone") + ":")
        lbl_mic.setStyleSheet("font-size: 12px; color: #94a3b8; background: transparent; border: none;")
        mic_row.addWidget(lbl_mic)

        self.combo_mic = QComboBox()
        self.combo_mic.setCursor(QCursor(Qt.PointingHandCursor))
        self.combo_mic.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                padding: 4px 10px;
                color: #f1f5f9;
                font-size: 11.5px;
            }
            QComboBox QAbstractItemView {
                background: #0f172a;
                color: #f1f5f9;
                selection-background-color: #0284c7;
            }
        """)
        self._populate_microphones()
        self.combo_mic.currentIndexChanged.connect(self._on_mic_selected)
        mic_row.addWidget(self.combo_mic, 1)
        audio_layout.addLayout(mic_row)

        layout.addWidget(audio_box)

        # -------------------------------------------------------------
        # Section 3: Preferences (Mirroring, Shutter Sound, Grid)
        # -------------------------------------------------------------
        lbl_pref_title = QLabel(_("Preferences"))
        lbl_pref_title.setStyleSheet("font-size: 13px; font-weight: 800; color: #38bdf8; background: transparent; border: none;")
        layout.addWidget(lbl_pref_title)

        pref_box = QFrame()
        pref_box.setObjectName("prefCard")
        pref_box.setStyleSheet("""
            QFrame#prefCard {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 10px;
                padding: 8px;
            }
        """)
        pref_layout = QVBoxLayout(pref_box)
        pref_layout.setSpacing(8)

        check_style = """
            QCheckBox { color: #f1f5f9; font-size: 12.5px; font-weight: 600; background: transparent; }
            QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid rgba(255, 255, 255, 0.25); background: rgba(255, 255, 255, 0.08); }
            QCheckBox::indicator:checked { background: #0284c7; border-color: #38bdf8; }
        """

        self.chk_sound = QCheckBox(_("Camera Shutter Sound"))
        self.chk_sound.setChecked(self.config.sound_enabled)
        self.chk_sound.setCursor(QCursor(Qt.PointingHandCursor))
        self.chk_sound.setStyleSheet(check_style)
        self.chk_sound.toggled.connect(self._on_sound_toggled)
        pref_layout.addWidget(self.chk_sound)

        self.chk_mirror = QCheckBox(_("Mirror Front Camera Preview"))
        self.chk_mirror.setChecked(self.config.mirror_enabled)
        self.chk_mirror.setCursor(QCursor(Qt.PointingHandCursor))
        self.chk_mirror.setStyleSheet(check_style)
        self.chk_mirror.toggled.connect(self._on_mirror_toggled)
        pref_layout.addWidget(self.chk_mirror)

        self.chk_grid = QCheckBox(_("Rule of Thirds Grid Lines (3x3)"))
        self.chk_grid.setChecked(self.config.grid_enabled)
        self.chk_grid.setCursor(QCursor(Qt.PointingHandCursor))
        self.chk_grid.setStyleSheet(check_style)
        self.chk_grid.toggled.connect(self._on_grid_toggled)
        pref_layout.addWidget(self.chk_grid)

        layout.addWidget(pref_box)

        # -------------------------------------------------------------
        # Section 4: Storage Paths
        # -------------------------------------------------------------
        lbl_stor_title = QLabel(_("Save Locations"))
        lbl_stor_title.setStyleSheet("font-size: 13px; font-weight: 800; color: #38bdf8; background: transparent; border: none;")
        layout.addWidget(lbl_stor_title)

        stor_box = QFrame()
        stor_box.setObjectName("storCard")
        stor_box.setStyleSheet("""
            QFrame#storCard {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 10px;
                padding: 8px;
            }
        """)
        stor_layout = QVBoxLayout(stor_box)
        stor_layout.setSpacing(6)

        # Photos row
        photo_row = QHBoxLayout()
        lbl_p_desc = QLabel(_("Photos") + f": {self.config.photo_dir}")
        lbl_p_desc.setStyleSheet("font-size: 11.5px; color: #94a3b8; background: transparent; border: none;")
        photo_row.addWidget(lbl_p_desc, 1)

        btn_open_p = QPushButton(_("Open Folder"))
        btn_open_p.setCursor(QCursor(Qt.PointingHandCursor))
        btn_open_p.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 5px;
                padding: 3px 8px;
                color: #38bdf8;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover { background: rgba(56, 189, 248, 0.15); }
        """)
        btn_open_p.clicked.connect(lambda: self._open_dir(self.config.photo_dir))
        photo_row.addWidget(btn_open_p)
        stor_layout.addLayout(photo_row)

        # Videos row
        vid_row = QHBoxLayout()
        lbl_v_desc = QLabel(_("Videos") + f": {self.config.video_dir}")
        lbl_v_desc.setStyleSheet("font-size: 11.5px; color: #94a3b8; background: transparent; border: none;")
        vid_row.addWidget(lbl_v_desc, 1)

        btn_open_v = QPushButton(_("Open Folder"))
        btn_open_v.setCursor(QCursor(Qt.PointingHandCursor))
        btn_open_v.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 5px;
                padding: 3px 8px;
                color: #38bdf8;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover { background: rgba(56, 189, 248, 0.15); }
        """)
        btn_open_v.clicked.connect(lambda: self._open_dir(self.config.video_dir))
        vid_row.addWidget(btn_open_v)
        stor_layout.addLayout(vid_row)

        layout.addWidget(stor_box)

        layout.addStretch(1)

        scroll.setWidget(container)
        container.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        self.content_layout.addWidget(scroll, 1)

        # Bottom Close Button
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_done = QPushButton(_("Done"))
        btn_done.setCursor(QCursor(Qt.PointingHandCursor))
        btn_done.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                border: none;
                border-radius: 7px;
                padding: 6px 20px;
                color: #ffffff;
                font-weight: 700;
                font-size: 12px;
            }
            QPushButton:hover { background: #0369a1; }
        """)
        btn_done.clicked.connect(self.accept)
        btn_row.addWidget(btn_done)
        self.content_layout.addLayout(btn_row)

    def _refresh_device_cards(self):
        """Populates radio card choices for all detected camera devices."""
        # Clear existing
        while self.devs_layout.count():
            item = self.devs_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        for b in self.dev_btn_group.buttons():
            self.dev_btn_group.removeButton(b)

        devices: List[CameraDeviceItem] = self.controller.get_available_devices()

        if not devices:
            lbl_none = QLabel(_("No camera hardware detected. Running in simulation mode."))
            lbl_none.setStyleSheet("color: #94a3b8; font-size: 12px; padding: 10px; background: transparent; border: none;")
            self.devs_layout.addWidget(lbl_none)
            return

        active_id = self.controller._active_device_item.device_id if self.controller._active_device_item else ""

        for i, dev in enumerate(devices):
            card = QFrame()
            card_id = f"devCard_{i}"
            card.setObjectName(card_id)
            card.setStyleSheet(f"""
                QFrame#{card_id} {{
                    background: rgba(255, 255, 255, 0.05);
                    border: 1px solid rgba(255, 255, 255, 0.10);
                    border-radius: 8px;
                    padding: 4px;
                }}
                QFrame#{card_id}:hover {{
                    border-color: rgba(56, 189, 248, 0.40);
                    background: rgba(56, 189, 248, 0.08);
                }}
            """)
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(8, 6, 8, 6)
            card_layout.setSpacing(10)

            radio = QRadioButton()
            radio.setCursor(QCursor(Qt.PointingHandCursor))
            is_selected = (dev.device_id == active_id) or (not active_id and dev.is_default)
            radio.setChecked(is_selected)
            radio.toggled.connect(lambda checked, d=dev: self._on_device_radio_toggled(checked, d))
            self.dev_btn_group.addButton(radio)
            card_layout.addWidget(radio)

            info_box = QVBoxLayout()
            info_box.setSpacing(2)

            name_row = QHBoxLayout()
            name_row.setSpacing(6)
            lbl_name = QLabel(dev.description)
            lbl_name.setStyleSheet("font-size: 13px; font-weight: 700; color: #f8fafc; background: transparent; border: none;")
            name_row.addWidget(lbl_name)

            # Badges
            if dev.is_default:
                b_def = QLabel(_("Default"))
                b_def.setStyleSheet("font-size: 10px; font-weight: 700; color: #38bdf8; background: rgba(56, 189, 248, 0.15); border-radius: 4px; padding: 1px 6px; border: none;")
                name_row.addWidget(b_def)

            if dev.is_usb:
                b_usb = QLabel("USB")
                b_usb.setStyleSheet("font-size: 10px; font-weight: 700; color: #a78bfa; background: rgba(167, 139, 250, 0.15); border-radius: 4px; padding: 1px 6px; border: none;")
                name_row.addWidget(b_usb)

            if dev.is_wireless:
                b_wl = QLabel(_("Wireless"))
                b_wl.setStyleSheet("font-size: 10px; font-weight: 700; color: #34d399; background: rgba(52, 211, 153, 0.15); border-radius: 4px; padding: 1px 6px; border: none;")
                name_row.addWidget(b_wl)

            name_row.addStretch(1)
            info_box.addLayout(name_row)

            # Formats summary
            fmt_str = dev.formats[0] if dev.formats else _("Standard resolution")
            lbl_fmt = QLabel(fmt_str)
            lbl_fmt.setStyleSheet("font-size: 11px; color: #94a3b8; background: transparent; border: none;")
            info_box.addWidget(lbl_fmt)

            card_layout.addLayout(info_box, 1)
            self.devs_layout.addWidget(card)

    def _on_device_radio_toggled(self, checked: bool, device: CameraDeviceItem):
        if checked:
            self.controller.set_camera_device(device)

    def _populate_microphones(self):
        self.combo_mic.clear()
        mics = self.controller.get_available_audio_inputs()
        if not mics:
            self.combo_mic.addItem(_("Default System Microphone"), "")
            return

        selected_idx = 0
        for i, m in enumerate(mics):
            desc = m["description"]
            if m["is_default"]:
                desc += " (" + _("Default") + ")"
            self.combo_mic.addItem(desc, m["id"])
            if m["id"] == self.config.audio_device_id:
                selected_idx = i

        self.combo_mic.setCurrentIndex(selected_idx)

    def _on_mic_selected(self, idx: int):
        mic_id = self.combo_mic.currentData()
        if mic_id is not None:
            self.config.audio_device_id = str(mic_id)
            self.config.save()
            self.controller._update_audio_input()

    def _on_audio_toggled(self, checked: bool):
        self.config.audio_enabled = checked
        self.config.save()
        self.controller._update_audio_input()

    def _on_sound_toggled(self, checked: bool):
        self.config.sound_enabled = checked
        self.config.save()

    def _on_mirror_toggled(self, checked: bool):
        self.config.mirror_enabled = checked
        self.config.save()

    def _on_grid_toggled(self, checked: bool):
        self.config.grid_enabled = checked
        self.config.save()

    def _open_dir(self, dir_path: str):
        p = Path(dir_path)
        p.mkdir(parents=True, exist_ok=True)
        try:
            from PySide6.QtGui import QDesktopServices
            from PySide6.QtCore import QUrl
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
        except Exception:
            pass
