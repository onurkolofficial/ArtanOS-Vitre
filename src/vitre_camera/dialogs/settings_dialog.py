# -*- coding: utf-8 -*-
"""
Vitre Camera - Settings Dialog
Acrylic modal dialog for selecting active camera hardware (USB/Wireless/Integrated),
audio device configuration, photo/video preferences, and save paths.
"""

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QWidget, QButtonGroup, QComboBox, QScrollArea
)
from PySide6.QtGui import QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreDialog, VitreCard, VitreButton, VitreCheckbox, VitreRadioButton,
    VitreText, VitreLayout, VitreTheme, VitrePalette, apply_vitre_scrollbar_style
)
from src.vitre_camera.core.models import CameraConfig, CameraDeviceItem
from src.vitre_camera.controllers.camera_controller import CameraController


class CameraSettingsDialog(VitreDialog):
    """
    Modern frosted glass modal dialog for comprehensive camera configuration.
    """
    def __init__(self, config: CameraConfig, controller: CameraController, theme=None, parent: Optional[QWidget] = None):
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
        scroll.setFrameShape(scroll.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        scroll.viewport().setAutoFillBackground(False)
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        apply_vitre_scrollbar_style(scroll)

        container = QWidget()
        container.setObjectName("cameraSettingsContainer")
        container.setAttribute(Qt.WA_TranslucentBackground, True)
        container.setStyleSheet("QWidget#cameraSettingsContainer { background: transparent; }")
        layout = VitreLayout.vertical(container, spacing=16, margins=(4, 2, 8, 4))

        # -------------------------------------------------------------
        # Section 1: Camera Hardware Devices (USB / Wireless / Built-in)
        # -------------------------------------------------------------
        sec_dev_hdr = VitreLayout.horizontal()
        lbl_dev_title = VitreText(_("Camera Device"), parent=container, variant="accent", size="subtitle", weight="extrabold")
        sec_dev_hdr.addWidget(lbl_dev_title)
        sec_dev_hdr.addStretch(1)

        btn_refresh_devs = VitreButton(" " + _("Refresh Devices"), parent=container, variant="secondary", size="sm")
        btn_refresh_devs.set_icon_name("refresh", 12)
        btn_refresh_devs.clicked.connect(self._refresh_device_cards)
        sec_dev_hdr.addWidget(btn_refresh_devs)
        layout.addLayout(sec_dev_hdr)

        self.devs_container = VitreCard(parent=container, radius=10.0)
        self.devs_container.setObjectName("devsContainerCard")
        self.devs_layout = VitreLayout.vertical(self.devs_container, spacing=6, margins=6)
        self.dev_btn_group = QButtonGroup(self)

        layout.addWidget(self.devs_container)
        self._refresh_device_cards()

        # -------------------------------------------------------------
        # Section 2: Audio & Microphone Selection
        # -------------------------------------------------------------
        lbl_audio_title = VitreText(_("Audio & Microphone"), parent=container, variant="accent", size="subtitle", weight="extrabold")
        layout.addWidget(lbl_audio_title)

        audio_box = VitreCard(parent=container, radius=10.0)
        audio_layout = VitreLayout.vertical(audio_box, spacing=8, margins=8)

        self.chk_audio = VitreCheckbox(_("Record Audio in Videos"), checked=self.config.audio_enabled, parent=audio_box)
        self.chk_audio.toggled.connect(self._on_audio_toggled)
        audio_layout.addWidget(self.chk_audio)

        mic_row = VitreLayout.horizontal(spacing=8)
        lbl_mic = VitreText(_("Microphone") + ":", parent=audio_box, variant="secondary", size="caption")
        mic_row.addWidget(lbl_mic)

        self.combo_mic = QComboBox(audio_box)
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
        lbl_pref_title = VitreText(_("Preferences"), parent=container, variant="accent", size="subtitle", weight="extrabold")
        layout.addWidget(lbl_pref_title)

        pref_box = VitreCard(parent=container, radius=10.0)
        pref_layout = VitreLayout.vertical(pref_box, spacing=8, margins=8)

        self.chk_sound = VitreCheckbox(_("Camera Shutter Sound"), checked=self.config.sound_enabled, parent=pref_box)
        self.chk_sound.toggled.connect(self._on_sound_toggled)
        pref_layout.addWidget(self.chk_sound)

        self.chk_mirror = VitreCheckbox(_("Mirror Front Camera Preview"), checked=self.config.mirror_enabled, parent=pref_box)
        self.chk_mirror.toggled.connect(self._on_mirror_toggled)
        pref_layout.addWidget(self.chk_mirror)

        self.chk_grid = VitreCheckbox(_("Rule of Thirds Grid Lines (3x3)"), checked=self.config.grid_enabled, parent=pref_box)
        self.chk_grid.toggled.connect(self._on_grid_toggled)
        pref_layout.addWidget(self.chk_grid)

        layout.addWidget(pref_box)

        # -------------------------------------------------------------
        # Section 4: Storage Paths
        # -------------------------------------------------------------
        lbl_stor_title = VitreText(_("Save Locations"), parent=container, variant="accent", size="subtitle", weight="extrabold")
        layout.addWidget(lbl_stor_title)

        stor_box = VitreCard(parent=container, radius=10.0)
        stor_layout = VitreLayout.vertical(stor_box, spacing=6, margins=8)

        # Photos row
        photo_row = VitreLayout.horizontal()
        lbl_p_desc = VitreText(_("Photos") + f": {self.config.photo_dir}", parent=stor_box, variant="secondary", size="caption")
        photo_row.addWidget(lbl_p_desc, 1)

        btn_open_p = VitreButton(_("Open Folder"), parent=stor_box, variant="secondary", size="sm")
        btn_open_p.clicked.connect(lambda: self._open_dir(self.config.photo_dir))
        photo_row.addWidget(btn_open_p)
        stor_layout.addLayout(photo_row)

        # Videos row
        vid_row = VitreLayout.horizontal()
        lbl_v_desc = VitreText(_("Videos") + f": {self.config.video_dir}", parent=stor_box, variant="secondary", size="caption")
        vid_row.addWidget(lbl_v_desc, 1)

        btn_open_v = VitreButton(_("Open Folder"), parent=stor_box, variant="secondary", size="sm")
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
        btn_row = VitreLayout.horizontal()
        btn_row.addStretch(1)
        btn_done = VitreButton(_("Done"), parent=self, variant="primary", size="md")
        btn_done.clicked.connect(self.accept)
        btn_row.addWidget(btn_done)
        self.content_layout.addLayout(btn_row)

    def _refresh_device_cards(self):
        """Populates radio card choices for all detected camera devices."""
        while self.devs_layout.count():
            item = self.devs_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        for b in self.dev_btn_group.buttons():
            self.dev_btn_group.removeButton(b)

        devices: List[CameraDeviceItem] = self.controller.get_available_devices()

        if not devices:
            lbl_none = VitreText(_("No camera hardware detected. Running in simulation mode."), parent=self.devs_container, variant="secondary", size="caption")
            lbl_none.setStyleSheet("color: #94a3b8; font-size: 12px; padding: 10px; background: transparent; border: none;")
            self.devs_layout.addWidget(lbl_none)
            return

        active_id = self.controller._active_device_item.device_id if self.controller._active_device_item else ""

        for i, dev in enumerate(devices):
            card = VitreCard(parent=self.devs_container, radius=8.0)
            card_layout = VitreLayout.horizontal(card, spacing=10, margins=(8, 6, 8, 6))

            radio = VitreRadioButton(parent=card)
            is_selected = (dev.device_id == active_id) or (not active_id and dev.is_default)
            radio.setChecked(is_selected)
            radio.toggled.connect(lambda checked, d=dev: self._on_device_radio_toggled(checked, d))
            self.dev_btn_group.addButton(radio)
            card_layout.addWidget(radio)

            info_box = VitreLayout.vertical(spacing=2)

            name_row = VitreLayout.horizontal(spacing=6)
            lbl_name = VitreText(dev.description, parent=card, variant="primary", size="body", weight="bold")
            name_row.addWidget(lbl_name)

            # Badges
            if dev.is_default:
                b_def = VitreText(_("Default"), parent=card, variant="accent", size="small", weight="bold")
                b_def.setStyleSheet("background: rgba(56, 189, 248, 0.15); border-radius: 4px; padding: 1px 6px;")
                name_row.addWidget(b_def)

            if dev.is_usb:
                b_usb = VitreText("USB", parent=card, variant="accent", size="small", weight="bold")
                b_usb.setStyleSheet("color: #a78bfa; background: rgba(167, 139, 250, 0.15); border-radius: 4px; padding: 1px 6px;")
                name_row.addWidget(b_usb)

            if dev.is_wireless:
                b_wl = VitreText(_("Wireless"), parent=card, variant="accent", size="small", weight="bold")
                b_wl.setStyleSheet("color: #34d399; background: rgba(52, 211, 153, 0.15); border-radius: 4px; padding: 1px 6px;")
                name_row.addWidget(b_wl)

            name_row.addStretch(1)
            info_box.addLayout(name_row)

            # Formats summary
            fmt_str = dev.formats[0] if dev.formats else _("Standard resolution")
            lbl_fmt = VitreText(fmt_str, parent=card, variant="muted", size="caption")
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


__all__ = ["CameraSettingsDialog"]
