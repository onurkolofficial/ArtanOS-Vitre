# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Interactive Dialogs & Wizards
Contains dialogs for creating partitions, formatting file systems, resizing,
partition table initialization, and the Flash ISO / Bootable USB writer wizard.
"""

from pathlib import Path
from typing import List, Optional
from PySide6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QSpinBox, QSlider, QCheckBox, QFrame,
    QFileDialog, QProgressBar, QScrollArea, QGridLayout
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.dialog import QVitreDialog, QVitreFileDialog
from src.vitre_shell.qvitre.selectbox import QVitreSelectBox
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_diskman.models import (
    DiskDrive, Partition, format_bytes,
    IsoImageInfo, WindowsCustomizationOptions, detect_iso_info
)
from src.vitre_diskman.backend import FlashIsoWorker


DIALOG_STYLESHEET = """
QDialog {
    background: #0f172a;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 12px;
}
QLabel {
    color: #e2e8f0;
}
QLineEdit, QSpinBox {
    background: rgba(30, 41, 59, 0.7);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 8px;
    padding: 6px 10px;
    color: #ffffff;
    font-size: 13px;
}
QLineEdit:focus, QSpinBox:focus {
    border: 1px solid #38bdf8;
}
QSlider::groove:horizontal {
    height: 6px;
    background: rgba(255, 255, 255, 0.12);
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #38bdf8;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #ffffff;
    border: 2px solid #0284c7;
    width: 16px;
    margin: -5px 0;
    border-radius: 8px;
}
"""


class CreatePartitionDialog(QDialog):
    """Dialog for creating a new partition in unallocated space."""

    def __init__(self, drive: DiskDrive, max_size_mb: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Create New Partition"))
        self.setFixedSize(440, 360)
        self.setStyleSheet(DIALOG_STYLESHEET)
        self.drive = drive
        self.max_size_mb = max(10, max_size_mb)

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Title
        title_box = QHBoxLayout()
        icon = QLabel(self)
        icon.setPixmap(SvgIconHelper.pixmap("folder_plus", "#38bdf8", 22))
        title_box.addWidget(icon)
        lbl = QLabel(_("Create New Partition"), self)
        lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #f8fafc;")
        title_box.addWidget(lbl)
        title_box.addStretch(1)
        layout.addLayout(title_box)

        sub = QLabel(f"Sürücü: {self.drive.model} (Kullanılabilir: {format_bytes(self.max_size_mb * 1024 * 1024)})", self)
        sub.setStyleSheet("font-size: 12px; color: #94a3b8;")
        layout.addWidget(sub)

        # Size Input (MB)
        lbl_size = QLabel(_("Partition Size (MB):"), self)
        lbl_size.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_size)

        size_row = QHBoxLayout()
        self.spin_size = QSpinBox(self)
        self.spin_size.setRange(10, self.max_size_mb)
        self.spin_size.setValue(min(self.max_size_mb, 50000))
        self.spin_size.setSingleStep(1024)
        size_row.addWidget(self.spin_size, 1)

        self.size_preview_lbl = QLabel(format_bytes(self.spin_size.value() * 1024 * 1024), self)
        self.size_preview_lbl.setStyleSheet("color: #38bdf8; font-weight: 600; min-width: 70px;")
        size_row.addWidget(self.size_preview_lbl)
        layout.addLayout(size_row)

        self.slider_size = QSlider(Qt.Horizontal, self)
        self.slider_size.setRange(10, self.max_size_mb)
        self.slider_size.setValue(self.spin_size.value())
        layout.addWidget(self.slider_size)

        self.slider_size.valueChanged.connect(self._on_slider_changed)
        self.spin_size.valueChanged.connect(self._on_spin_changed)

        # Filesystem
        lbl_fs = QLabel(_("File System:"), self)
        lbl_fs.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_fs)

        self.combo_fs = QVitreSelectBox(parent=self)
        self.combo_fs.setFixedHeight(34)
        self.combo_fs.addItems(["ext4", "ntfs", "vfat", "btrfs", "exfat", "swap"])
        layout.addWidget(self.combo_fs)

        # Volume Label
        lbl_label = QLabel(_("Volume Label:"), self)
        lbl_label.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_label)

        self.edit_label = QLineEdit(self)
        self.edit_label.setPlaceholderText(_("e.g.: Storage, Data, Backup"))
        layout.addWidget(self.edit_label)

        layout.addStretch(1)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self)
        self.btn_cancel.setStyleSheet("background: rgba(255,255,255,0.08); color: #cbd5e1; border-radius: 8px; padding: 7px 16px;")
        self.btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(self.btn_cancel)

        self.btn_ok = QPushButton(_("Create"), self)
        self.btn_ok.setStyleSheet("background: #0284c7; color: white; font-weight: 600; border-radius: 8px; padding: 7px 18px;")
        self.btn_ok.clicked.connect(self.accept)
        btn_box.addWidget(self.btn_ok)

        layout.addLayout(btn_box)

    def _on_slider_changed(self, val):
        self.spin_size.blockSignals(True)
        self.spin_size.setValue(val)
        self.spin_size.blockSignals(False)
        self.size_preview_lbl.setText(format_bytes(val * 1024 * 1024))

    def _on_spin_changed(self, val):
        self.slider_size.blockSignals(True)
        self.slider_size.setValue(val)
        self.slider_size.blockSignals(False)
        self.size_preview_lbl.setText(format_bytes(val * 1024 * 1024))

    def get_values(self):
        return {
            "size_mb": self.spin_size.value(),
            "filesystem": self.combo_fs.currentText(),
            "label": self.edit_label.text().strip()
        }


class FormatPartitionDialog(QDialog):
    """Dialog for formatting a partition with file system selection."""

    def __init__(self, partition: Partition, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Format Partition"))
        self.setFixedSize(420, 310)
        self.setStyleSheet(DIALOG_STYLESHEET)
        self.partition = partition

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        # Title
        top = QHBoxLayout()
        ic = QLabel(self)
        ic.setPixmap(SvgIconHelper.pixmap("refresh", "#ef4444", 22))
        top.addWidget(ic)
        lbl = QLabel(_("Format Partition"), self)
        lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #f8fafc;")
        top.addWidget(lbl)
        top.addStretch(1)
        layout.addLayout(top)

        # Warning Banner
        warn = QFrame(self)
        warn.setStyleSheet("background: rgba(239, 68, 68, 0.15); border: 1px solid rgba(239, 68, 68, 0.35); border-radius: 8px;")
        w_lay = QHBoxLayout(warn)
        w_lay.setContentsMargins(10, 8, 10, 8)
        w_lbl = QLabel(f"<b>DİKKAT:</b> {self.partition.path or self.partition.name} üzerindeki tüm veriler kalıcı olarak silinecektir!", self)
        w_lbl.setStyleSheet("color: #fca5a5; font-size: 11px;")
        w_lbl.setWordWrap(True)
        w_lay.addWidget(w_lbl)
        layout.addWidget(warn)

        # Filesystem
        lbl_fs = QLabel(_("New File System:"), self)
        lbl_fs.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_fs)

        self.combo_fs = QVitreSelectBox(parent=self)
        self.combo_fs.setFixedHeight(34)
        self.combo_fs.addItems(["ext4", "ntfs", "vfat", "btrfs", "exfat"])
        idx = self.combo_fs.findText(self.partition.filesystem.lower())
        if idx >= 0:
            self.combo_fs.setCurrentIndex(idx)
        layout.addWidget(self.combo_fs)

        # Label
        lbl_label = QLabel(_("New Volume Label:"), self)
        lbl_label.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_label)

        self.edit_label = QLineEdit(self)
        self.edit_label.setText(self.partition.label or "")
        layout.addWidget(self.edit_label)

        layout.addStretch(1)

        # Buttons
        btns = QHBoxLayout()
        btns.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self)
        self.btn_cancel.setStyleSheet("background: rgba(255,255,255,0.08); color: #cbd5e1; border-radius: 8px; padding: 7px 16px;")
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_cancel)

        self.btn_format = QPushButton(_("Format"), self)
        self.btn_format.setStyleSheet("background: #dc2626; color: white; font-weight: 600; border-radius: 8px; padding: 7px 18px;")
        self.btn_format.clicked.connect(self.accept)
        btns.addWidget(self.btn_format)

        layout.addLayout(btns)

    def get_values(self):
        return {
            "filesystem": self.combo_fs.currentText(),
            "label": self.edit_label.text().strip()
        }


class ResizePartitionDialog(QDialog):
    """Dialog for resizing an existing partition."""

    def __init__(self, partition: Partition, max_size_mb: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Resize Partition"))
        self.setFixedSize(440, 310)
        self.setStyleSheet(DIALOG_STYLESHEET)
        self.partition = partition

        curr_mb = max(10, int(partition.size_bytes / (1024 * 1024)))
        min_mb = max(10, int(partition.used_bytes / (1024 * 1024)))
        self.min_size_mb = min_mb
        self.max_size_mb = max(curr_mb, max_size_mb)
        self.current_mb = curr_mb

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        top = QHBoxLayout()
        ic = QLabel(self)
        ic.setPixmap(SvgIconHelper.pixmap("sliders", "#38bdf8", 22))
        top.addWidget(ic)
        lbl = QLabel(_("Resize Partition"), self)
        lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #f8fafc;")
        top.addWidget(lbl)
        top.addStretch(1)
        layout.addLayout(top)

        sub = QLabel(f"Birim: {self.partition.path or self.partition.name} (Mevcut: {self.partition.display_size}, Kullanılan: {self.partition.display_used})", self)
        sub.setStyleSheet("font-size: 12px; color: #94a3b8;")
        layout.addWidget(sub)

        # New Size input
        lbl_size = QLabel(_("New Size (MB):"), self)
        lbl_size.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_size)

        size_row = QHBoxLayout()
        self.spin_size = QSpinBox(self)
        self.spin_size.setRange(self.min_size_mb, self.max_size_mb)
        self.spin_size.setValue(self.current_mb)
        self.spin_size.setSingleStep(1024)
        size_row.addWidget(self.spin_size, 1)

        self.size_preview = QLabel(format_bytes(self.spin_size.value() * 1024 * 1024), self)
        self.size_preview.setStyleSheet("color: #38bdf8; font-weight: 600; min-width: 70px;")
        size_row.addWidget(self.size_preview)
        layout.addLayout(size_row)

        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setRange(self.min_size_mb, self.max_size_mb)
        self.slider.setValue(self.current_mb)
        layout.addWidget(self.slider)

        self.slider.valueChanged.connect(self._on_slider)
        self.spin_size.valueChanged.connect(self._on_spin)

        layout.addStretch(1)

        btns = QHBoxLayout()
        btns.addStretch(1)

        btn_c = QPushButton(_("Cancel"), self)
        btn_c.setStyleSheet("background: rgba(255,255,255,0.08); color: #cbd5e1; border-radius: 8px; padding: 7px 16px;")
        btn_c.clicked.connect(self.reject)
        btns.addWidget(btn_c)

        btn_ok = QPushButton(_("Apply Resize"), self)
        btn_ok.setStyleSheet("background: #0284c7; color: white; font-weight: 600; border-radius: 8px; padding: 7px 18px;")
        btn_ok.clicked.connect(self.accept)
        btns.addWidget(btn_ok)

        layout.addLayout(btns)

    def _on_slider(self, val):
        self.spin_size.blockSignals(True)
        self.spin_size.setValue(val)
        self.spin_size.blockSignals(False)
        self.size_preview.setText(format_bytes(val * 1024 * 1024))

    def _on_spin(self, val):
        self.slider.blockSignals(True)
        self.slider.setValue(val)
        self.slider.blockSignals(False)
        self.size_preview.setText(format_bytes(val * 1024 * 1024))

    def get_new_size_mb(self) -> int:
        return self.spin_size.value()


class FlashIsoDialog(QVitreDialog):
    """
    Advanced Bootable USB Creator & ISO Flasher Wizard.
    Features:
      - Strict USB-only drive filtering with live refresh.
      - Intelligent ISO OS detection (Windows vs Linux vs Generic).
      - Rufus-style Windows installation customizer (GPT/MBR, NTFS, TPM/SecureBoot bypass,
        MSA online account bypass, local account creation, and autounattend.xml injection).
      - Modern ArtanOS Vitre frosted-glass acrylic theme & smooth scrolling form.
    """

    def __init__(self, drives: List[DiskDrive], preselected_drive: Optional[DiskDrive] = None, theme=None, parent=None):
        super().__init__(
            title=_("Create Bootable USB"),
            icon_name="burn",
            theme=theme,
            parent=parent,
            modal=True
        )
        self.resize(600, 720)
        self.setMinimumSize(540, 560)

        self.drives = drives
        self.preselected_drive = preselected_drive
        self._current_iso_info: Optional[IsoImageInfo] = None
        self._worker: Optional[FlashIsoWorker] = None

        self._init_ui()
        self._populate_usb_drives()

    def _init_ui(self):
        self.content_widget.setStyleSheet("""
            QLineEdit {
                background: rgba(30, 41, 59, 0.7);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 6px 10px;
                color: #ffffff;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 1px solid #38bdf8;
            }
            QCheckBox {
                color: #e2e8f0;
                font-size: 12px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid rgba(255, 255, 255, 0.2);
                background: rgba(15, 23, 42, 0.6);
            }
            QCheckBox::indicator:checked {
                background: #0284c7;
                border-color: #38bdf8;
            }
            QScrollBar:vertical {
                border: none;
                background: rgba(15, 23, 42, 0.3);
                width: 6px;
                border-radius: 3px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: rgba(148, 163, 184, 0.35);
                min-height: 24px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(56, 189, 248, 0.7);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        root_layout = self.content_layout
        root_layout.setContentsMargins(18, 10, 18, 16)
        root_layout.setSpacing(10)


        # Scrollable form container
        scroll = QScrollArea(self.content_widget)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")

        form_widget = QWidget(scroll)
        form_widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(form_widget)
        layout.setContentsMargins(4, 2, 4, 10)
        layout.setSpacing(12)
        scroll.setWidget(form_widget)
        root_layout.addWidget(scroll, 1)

        # Subtitle
        sub = QLabel(_("Write ISO image to a USB flash drive to create a live or installation disk."), form_widget)
        sub.setStyleSheet("font-size: 12px; color: #94a3b8; background: transparent; border: none;")
        layout.addWidget(sub)

        # -------------------------------------------------------------
        # Step 1: Select ISO Image
        # -------------------------------------------------------------
        lbl_iso = QLabel(_("1. Select ISO Image File:"), form_widget)
        lbl_iso.setStyleSheet("font-size: 12px; font-weight: 700; color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(lbl_iso)

        iso_box = QHBoxLayout()
        iso_box.setSpacing(8)
        self.edit_iso = QLineEdit(form_widget)
        self.edit_iso.setPlaceholderText(_("Select a .iso or .img image file..."))
        self.edit_iso.setReadOnly(True)
        iso_box.addWidget(self.edit_iso, 1)

        self.btn_browse = QPushButton(_("Browse..."), form_widget)
        self.btn_browse.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 6px 14px;
                font-size: 12px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.15);
            }
        """)
        self.btn_browse.clicked.connect(self._browse_iso)
        iso_box.addWidget(self.btn_browse)
        layout.addLayout(iso_box)

        # ISO Detection Card (OS info, logo, architecture)
        self.iso_card = QFrame(form_widget)
        self.iso_card.setStyleSheet("""
            QFrame {
                background: rgba(30, 41, 59, 0.55);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 10px;
            }
        """)
        ic_lay = QHBoxLayout(self.iso_card)
        ic_lay.setContentsMargins(12, 10, 12, 10)
        ic_lay.setSpacing(12)

        self.iso_icon_lbl = QLabel(self.iso_card)
        self.iso_icon_lbl.setFixedSize(30, 30)
        self.iso_icon_lbl.setScaledContents(True)
        ic_lay.addWidget(self.iso_icon_lbl)

        v_iso = QVBoxLayout()
        v_iso.setSpacing(2)
        self.iso_title_lbl = QLabel("-", self.iso_card)
        self.iso_title_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #f8fafc;")
        v_iso.addWidget(self.iso_title_lbl)

        self.iso_details_lbl = QLabel("-", self.iso_card)
        self.iso_details_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        v_iso.addWidget(self.iso_details_lbl)
        ic_lay.addLayout(v_iso, 1)

        self.iso_badge_lbl = QLabel("-", self.iso_card)
        self.iso_badge_lbl.setStyleSheet("""
            background: rgba(56, 189, 248, 0.18);
            color: #38bdf8;
            border: 1px solid rgba(56, 189, 248, 0.4);
            border-radius: 6px;
            padding: 3px 8px;
            font-size: 11px;
            font-weight: 600;
        """)
        ic_lay.addWidget(self.iso_badge_lbl)
        self.iso_card.setVisible(False)
        layout.addWidget(self.iso_card)

        # -------------------------------------------------------------
        # Step 2: Target USB Drive (STRICT USB ONLY)
        # -------------------------------------------------------------
        lbl_target = QLabel(_("2. Target USB Flash Drive (Removable Only):"), form_widget)
        lbl_target.setStyleSheet("font-size: 12px; font-weight: 700; color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(lbl_target)

        d_box = QHBoxLayout()
        d_box.setSpacing(8)
        self.combo_drives = QVitreSelectBox(theme=self.theme, parent=form_widget)
        self.combo_drives.setFixedHeight(36)
        self.combo_drives.currentIndexChanged.connect(self._on_drive_selection_changed)
        d_box.addWidget(self.combo_drives, 1)

        self.btn_refresh = QPushButton(form_widget)
        self.btn_refresh.setFixedSize(36, 36)
        self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", "#38bdf8", 16))
        self.btn_refresh.setToolTip(_("Rescan connected USB drives"))
        self.btn_refresh.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.15);
            }
        """)
        self.btn_refresh.clicked.connect(self._refresh_usb_drives)
        d_box.addWidget(self.btn_refresh)
        layout.addLayout(d_box)

        self.lbl_no_usb = QLabel(_("No USB flash drive connected to your computer. Please insert a USB drive and refresh."), form_widget)
        self.lbl_no_usb.setStyleSheet("font-size: 11px; color: #f59e0b; margin-top: 2px;")
        self.lbl_no_usb.setVisible(False)
        layout.addWidget(self.lbl_no_usb)

        # -------------------------------------------------------------
        # Step 3: Rufus-Style Windows Customization Box (Windows ONLY)
        # -------------------------------------------------------------
        self.win_custom_box = QFrame(form_widget)
        self.win_custom_box.setObjectName("winCustomBox")
        self.win_custom_box.setStyleSheet("""
            QFrame#winCustomBox {
                background: rgba(30, 41, 59, 0.45);
                border: 1px solid rgba(56, 189, 248, 0.25);
                border-radius: 10px;
            }
        """)
        win_lay = QVBoxLayout(self.win_custom_box)
        win_lay.setContentsMargins(14, 12, 14, 14)
        win_lay.setSpacing(10)

        # Header with Rufus badge
        win_hdr = QHBoxLayout()
        win_hdr_icon = QLabel(self.win_custom_box)
        win_hdr_icon.setPixmap(SvgIconHelper.pixmap("windows", "#38bdf8", 18))
        win_hdr.addWidget(win_hdr_icon)

        win_hdr_title = QLabel(_("Windows Setup Tweaks (Rufus Mode)"), self.win_custom_box)
        win_hdr_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #f8fafc;")
        win_hdr.addWidget(win_hdr_title)
        win_hdr.addStretch(1)

        rufus_badge = QLabel("Rufus OOBE", self.win_custom_box)
        rufus_badge.setStyleSheet("background: rgba(56, 189, 248, 0.15); color: #38bdf8; border-radius: 4px; padding: 2px 6px; font-size: 10px; font-weight: 600;")
        win_hdr.addWidget(rufus_badge)
        win_lay.addLayout(win_hdr)

        win_desc = QLabel(_("Configure partition scheme and Rufus-style bypasses for Windows 11 / 10 setup:"), self.win_custom_box)
        win_desc.setStyleSheet("font-size: 11px; color: #94a3b8;")
        win_desc.setWordWrap(True)
        win_lay.addWidget(win_desc)

        # Scheme & Target System Grid
        grid_win = QGridLayout()
        grid_win.setContentsMargins(0, 4, 0, 4)
        grid_win.setHorizontalSpacing(12)
        grid_win.setVerticalSpacing(4)

        lbl_scheme = QLabel(_("Partition Scheme:"), self.win_custom_box)
        lbl_scheme.setStyleSheet("font-size: 11px; color: #cbd5e1; font-weight: 600;")
        grid_win.addWidget(lbl_scheme, 0, 0)

        lbl_target_sys = QLabel(_("Target System:"), self.win_custom_box)
        lbl_target_sys.setStyleSheet("font-size: 11px; color: #cbd5e1; font-weight: 600;")
        grid_win.addWidget(lbl_target_sys, 0, 1)

        self.combo_scheme = QVitreSelectBox(theme=self.theme, parent=self.win_custom_box)
        self.combo_scheme.setFixedHeight(32)
        self.combo_scheme.addItem(_("GPT (Modern UEFI - Recommended)"))
        self.combo_scheme.addItem(_("MBR (Legacy BIOS or UEFI)"))
        grid_win.addWidget(self.combo_scheme, 1, 0)

        self.combo_target_sys = QVitreSelectBox(theme=self.theme, parent=self.win_custom_box)
        self.combo_target_sys.setFixedHeight(32)
        self.combo_target_sys.addItem(_("UEFI (non CSM)"))
        self.combo_target_sys.addItem(_("BIOS or UEFI"))
        grid_win.addWidget(self.combo_target_sys, 1, 1)

        lbl_fs = QLabel(_("File System:"), self.win_custom_box)
        lbl_fs.setStyleSheet("font-size: 11px; color: #cbd5e1; font-weight: 600; margin-top: 4px;")
        grid_win.addWidget(lbl_fs, 2, 0)

        lbl_label = QLabel(_("Volume Label:"), self.win_custom_box)
        lbl_label.setStyleSheet("font-size: 11px; color: #cbd5e1; font-weight: 600; margin-top: 4px;")
        grid_win.addWidget(lbl_label, 2, 1)

        self.combo_win_fs = QVitreSelectBox(theme=self.theme, parent=self.win_custom_box)
        self.combo_win_fs.setFixedHeight(32)
        self.combo_win_fs.addItem(_("NTFS (4GB+ WIM Supported)"))
        grid_win.addWidget(self.combo_win_fs, 3, 0)

        self.edit_win_label = QLineEdit(self.win_custom_box)
        self.edit_win_label.setFixedHeight(32)
        self.edit_win_label.setText("WIN_INSTALL")
        grid_win.addWidget(self.edit_win_label, 3, 1)

        win_lay.addLayout(grid_win)

        # Rufus Bypass Checkboxes
        lbl_tweaks = QLabel(_("Rufus Setup Tweaks (Bypass Options):"), self.win_custom_box)
        lbl_tweaks.setStyleSheet("font-size: 11px; font-weight: 700; color: #38bdf8; margin-top: 6px;")
        win_lay.addWidget(lbl_tweaks)

        self.chk_tpm = QCheckBox(_("Remove TPM 2.0 and Secure Boot requirement"), self.win_custom_box)
        self.chk_tpm.setChecked(True)
        self.chk_tpm.setToolTip(_("Allows Windows 11 installation on unsupported hardware."))
        win_lay.addWidget(self.chk_tpm)

        self.chk_online = QCheckBox(_("Remove online Microsoft Account (MSA) requirement"), self.win_custom_box)
        self.chk_online.setChecked(True)
        self.chk_online.setToolTip(_("Enables Windows installation with a local account without internet."))
        win_lay.addWidget(self.chk_online)

        self.chk_ram = QCheckBox(_("Bypass 4 GB RAM and processor (CPU) hardware restrictions"), self.win_custom_box)
        self.chk_ram.setChecked(True)
        win_lay.addWidget(self.chk_ram)

        self.chk_telemetry = QCheckBox(_("Disable privacy questions and data collection by default"), self.win_custom_box)
        self.chk_telemetry.setChecked(True)
        win_lay.addWidget(self.chk_telemetry)

        # Local User
        user_row = QHBoxLayout()
        user_row.setSpacing(8)
        self.chk_local_user = QCheckBox(_("Create local user account automatically:"), self.win_custom_box)
        self.chk_local_user.setChecked(True)
        user_row.addWidget(self.chk_local_user)

        self.edit_username = QLineEdit(self.win_custom_box)
        self.edit_username.setFixedHeight(28)
        self.edit_username.setText("ArtanUser")
        user_row.addWidget(self.edit_username, 1)
        win_lay.addLayout(user_row)

        self.win_custom_box.setVisible(False)
        layout.addWidget(self.win_custom_box)

        # Linux Info Card
        self.linux_box = QFrame(form_widget)
        self.linux_box.setStyleSheet("background: rgba(16, 185, 129, 0.12); border: none; border-radius: 8px;")
        lb_lay = QHBoxLayout(self.linux_box)
        lb_lay.setContentsMargins(12, 10, 12, 10)
        lb_text = QLabel(_("🐧 <b>Linux Hybrid Image Mode:</b> Image will be written directly using DD / block streaming."), self.linux_box)
        lb_text.setStyleSheet("color: #6ee7b7; font-size: 11px; background: transparent; border: none;")
        lb_text.setWordWrap(True)
        lb_lay.addWidget(lb_text)
        self.linux_box.setVisible(False)
        layout.addWidget(self.linux_box)

        # Warning
        warn_box = QFrame(form_widget)
        warn_box.setStyleSheet("background: rgba(239, 68, 68, 0.12); border: none; border-radius: 8px;")
        wb_lay = QHBoxLayout(warn_box)
        wb_lay.setContentsMargins(12, 10, 12, 10)
        w_text = QLabel(_("<b>Warning:</b> All files and partitions on the target USB drive will be permanently erased. Please make sure to select the correct drive."), warn_box)
        w_text.setStyleSheet("color: #fca5a5; font-size: 11px; background: transparent; border: none;")
        w_text.setWordWrap(True)
        wb_lay.addWidget(w_text)
        layout.addWidget(warn_box)

        layout.addStretch(1)

        # -------------------------------------------------------------
        # Progress & Status (Bottom)
        # -------------------------------------------------------------
        self.progress_bar = QProgressBar(self.content_widget)
        self.progress_bar.setFixedHeight(10)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background: rgba(255, 255, 255, 0.1);
                border-radius: 5px;
                border: none;
                text-align: center;
                color: transparent;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                border-radius: 5px;
            }
        """)
        self.progress_bar.setVisible(False)
        root_layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("", self.content_widget)
        self.status_lbl.setStyleSheet("font-size: 12px; color: #94a3b8; background: transparent; border: none;")
        self.status_lbl.setVisible(False)
        root_layout.addWidget(self.status_lbl)

        # Bottom Buttons
        btns = QHBoxLayout()
        btns.setSpacing(10)
        btns.addStretch(1)

        self.btn_cancel = QPushButton(_("Close"), self.content_widget)
        self.btn_cancel.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                color: #cbd5e1;
                border-radius: 8px;
                padding: 7px 18px;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """)
        self.btn_cancel.clicked.connect(self._on_cancel)
        btns.addWidget(self.btn_cancel)

        self.btn_start = QPushButton(_("Start Flashing"), self.content_widget)
        self.btn_start.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                border: 1px solid rgba(56, 189, 248, 0.5);
                color: white;
                font-weight: 600;
                border-radius: 8px;
                padding: 7px 20px;
                font-size: 12px;
            }
            QPushButton:hover {
                background: #0369a1;
            }
            QPushButton:disabled {
                background: rgba(255, 255, 255, 0.06);
                border-color: rgba(255, 255, 255, 0.08);
                color: #64748b;
            }
        """)
        self.btn_start.setEnabled(False)
        self.btn_start.clicked.connect(self._start_flashing)
        btns.addWidget(self.btn_start)

        root_layout.addLayout(btns)

    def _populate_usb_drives(self):
        """Populates the drive dropdown with STRICTLY removable USB drives only."""
        self.combo_drives.clear()
        usb_icon = SvgIconHelper.icon("usb", "#38bdf8", 16)

        # Filter strictly USB / Removable block devices
        removables = [d for d in self.drives if d.is_removable or "usb" in d.drive_type.lower()]

        if not removables:
            self.combo_drives.addItem(SvgIconHelper.icon("info", "#94a3b8", 16), _("No USB flash drive found"), "")
            self.combo_drives.setEnabled(False)
            self.lbl_no_usb.setVisible(True)
        else:
            self.combo_drives.setEnabled(True)
            self.lbl_no_usb.setVisible(False)
            for d in removables:
                self.combo_drives.addItem(usb_icon, f"{d.model} ({d.path}, {d.display_size})", d.path)

            if self.preselected_drive and (self.preselected_drive.is_removable or "usb" in self.preselected_drive.drive_type.lower()):
                idx = self.combo_drives.findData(self.preselected_drive.path)
                if idx >= 0:
                    self.combo_drives.setCurrentIndex(idx)

        self._update_start_button_state()

    def _refresh_usb_drives(self):
        """Re-scans physical block devices to detect newly inserted USB flash drives."""
        try:
            from src.vitre_diskman.backend import DiskManagerBackend
            backend = DiskManagerBackend()
            self.drives = backend.get_drives(force_refresh=True)
        except Exception:
            pass
        self._populate_usb_drives()

    def _on_drive_selection_changed(self):
        self._update_start_button_state()

    def _update_start_button_state(self):
        has_iso = bool(self.edit_iso.text().strip())
        has_target = bool(self.combo_drives.currentData())
        self.btn_start.setEnabled(has_iso and has_target)

    def _browse_iso(self):
        path, _filter = QVitreFileDialog.getOpenFileName(
            self, _("Select ISO Image File"), "", "Disk İmajları (*.iso *.img);;Tüm Dosyalar (*)"
        )
        if path:
            self._load_iso(path)

    def _load_iso(self, path: str):
        """Loads and inspects the specified ISO image and updates UI cards accordingly."""
        self.edit_iso.setText(path)
        info = detect_iso_info(path)
        self._current_iso_info = info

        # Render detection card
        self.iso_card.setVisible(True)
        self.iso_title_lbl.setText(info.display_name)
        self.iso_details_lbl.setText(f"{_('File')}: {info.file_name} • {_('Size')}: {info.display_size} • {_('Architecture')}: {info.arch}")

        if info.is_windows:
            self.iso_icon_lbl.setPixmap(SvgIconHelper.pixmap("windows", "#38bdf8", 26))
            self.iso_badge_lbl.setText(_("🪟 Windows ISO"))
            self.iso_badge_lbl.setStyleSheet("""
                background: rgba(56, 189, 248, 0.2);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.4);
                border-radius: 6px;
                padding: 3px 8px;
                font-size: 11px;
                font-weight: 600;
            """)
            # Show Rufus Windows customization box
            self.win_custom_box.setVisible(True)
            self.linux_box.setVisible(False)
            clean_name = info.file_name.upper().replace(".ISO", "").replace(".IMG", "")
            label_cand = "WIN11_INSTALL" if "11" in clean_name else ("WIN10_INSTALL" if "10" in clean_name else "WIN_INSTALL")
            self.edit_win_label.setText(label_cand)

            # Set recommended scheme
            idx_scheme = 0 if info.partition_scheme_recommended == "GPT" else 1
            self.combo_scheme.setCurrentIndex(idx_scheme)

        elif info.is_linux:
            self.iso_icon_lbl.setPixmap(SvgIconHelper.pixmap("linux", "#10b981", 26))
            self.iso_badge_lbl.setText(_("🐧 Linux ISO"))
            self.iso_badge_lbl.setStyleSheet("""
                background: rgba(16, 185, 129, 0.2);
                color: #10b981;
                border: 1px solid rgba(16, 185, 129, 0.4);
                border-radius: 6px;
                padding: 3px 8px;
                font-size: 11px;
                font-weight: 600;
            """)
            self.win_custom_box.setVisible(False)
            self.linux_box.setVisible(True)

        else:
            self.iso_icon_lbl.setPixmap(SvgIconHelper.pixmap("disc", "#94a3b8", 26))
            self.iso_badge_lbl.setText(_("Disk Image"))
            self.iso_badge_lbl.setStyleSheet("""
                background: rgba(148, 163, 184, 0.2);
                color: #94a3b8;
                border: 1px solid rgba(148, 163, 184, 0.3);
                border-radius: 6px;
                padding: 3px 8px;
                font-size: 11px;
                font-weight: 600;
            """)
            self.win_custom_box.setVisible(False)
            self.linux_box.setVisible(False)

        self._update_start_button_state()

    def get_windows_options(self) -> Optional[WindowsCustomizationOptions]:
        """Returns the Rufus-style Windows setup customization options if active."""
        if not (self._current_iso_info and self._current_iso_info.is_windows):
            return None
        scheme = "GPT" if "GPT" in self.combo_scheme.currentText() else "MBR"
        target_sys = "UEFI" if "UEFI" in self.combo_target_sys.currentText() else "BIOS/UEFI"
        return WindowsCustomizationOptions(
            partition_scheme=scheme,
            target_system=target_sys,
            file_system="NTFS",
            volume_label=self.edit_win_label.text().strip() or "WIN_INSTALL",
            bypass_tpm_secureboot=self.chk_tpm.isChecked(),
            bypass_online_account=self.chk_online.isChecked(),
            bypass_ram_cpu=self.chk_ram.isChecked(),
            disable_telemetry=self.chk_telemetry.isChecked(),
            create_local_account=self.chk_local_user.isChecked(),
            local_username=self.edit_username.text().strip() or "ArtanUser"
        )


    def _start_flashing(self):
        iso = self.edit_iso.text()
        dev = self.combo_drives.currentData()
        if not iso or not dev:
            return

        self.btn_start.setEnabled(False)
        self.btn_browse.setEnabled(False)
        self.combo_drives.setEnabled(False)
        self.btn_refresh.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_lbl.setVisible(True)
        self.status_lbl.setText(_("Starting flash process..."))

        win_opts = None
        if self._current_iso_info and self._current_iso_info.is_windows:
            scheme = "GPT" if "GPT" in self.combo_scheme.currentText() else "MBR"
            target_sys = "UEFI" if "UEFI" in self.combo_target_sys.currentText() else "BIOS/UEFI"
            win_opts = WindowsCustomizationOptions(
                partition_scheme=scheme,
                target_system=target_sys,
                file_system="NTFS",
                volume_label=self.edit_win_label.text().strip() or "WIN_INSTALL",
                bypass_tpm_secureboot=self.chk_tpm.isChecked(),
                bypass_online_account=self.chk_online.isChecked(),
                bypass_ram_cpu=self.chk_ram.isChecked(),
                disable_telemetry=self.chk_telemetry.isChecked(),
                create_local_account=self.chk_local_user.isChecked(),
                local_username=self.edit_username.text().strip() or "ArtanUser"
            )

        self._worker = FlashIsoWorker(
            iso_path=iso,
            target_dev=dev,
            iso_info=self._current_iso_info,
            win_options=win_opts,
            parent=self
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.status.connect(self.status_lbl.setText)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, pct, speed, written, total):
        self.progress_bar.setValue(int(pct))
        self.status_lbl.setText(f"{_('Writing')}: {format_bytes(written)} / {format_bytes(total)} ({pct:.1f}%) • {speed:.1f} MB/s")

    def _on_finished(self, success, message):
        self.status_lbl.setText(message)
        if success:
            self.progress_bar.setValue(100)
            self.status_lbl.setStyleSheet("color: #10b981; font-weight: 600;")
        else:
            self.status_lbl.setStyleSheet("color: #ef4444; font-weight: 600;")

        self.btn_cancel.setText(_("Close"))
        self.btn_start.setEnabled(True)
        self.btn_browse.setEnabled(True)
        self.combo_drives.setEnabled(True)
        self.btn_refresh.setEnabled(True)
        self.btn_start.setText(_("Completed") if success else _("Retry"))



    def _on_cancel(self):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(1000)
        self.reject()

