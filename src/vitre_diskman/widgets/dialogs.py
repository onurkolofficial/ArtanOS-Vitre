# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Interactive Dialogs & Wizards
Contains dialogs for creating partitions, formatting file systems, resizing,
partition table initialization, and the Flash ISO / Bootable USB writer wizard.
"""

from pathlib import Path
from typing import List, Optional
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QSpinBox, QSlider, QCheckBox, QFrame,
    QFileDialog, QProgressBar
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.dialog import QVitreDialog
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_diskman.models import DiskDrive, Partition, format_bytes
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
QLineEdit, QComboBox, QSpinBox {
    background: rgba(30, 41, 59, 0.7);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 8px;
    padding: 6px 10px;
    color: #ffffff;
    font-size: 13px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #38bdf8;
}
QComboBox::drop-down {
    border: none;
    padding-right: 8px;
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
        self.setWindowTitle(_("Yeni Birim Oluştur"))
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
        lbl = QLabel(_("Yeni Birim Oluştur"), self)
        lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #f8fafc;")
        title_box.addWidget(lbl)
        title_box.addStretch(1)
        layout.addLayout(title_box)

        sub = QLabel(f"Sürücü: {self.drive.model} (Kullanılabilir: {format_bytes(self.max_size_mb * 1024 * 1024)})", self)
        sub.setStyleSheet("font-size: 12px; color: #94a3b8;")
        layout.addWidget(sub)

        # Size Input (MB)
        lbl_size = QLabel(_("Birim Boyutu (MB):"), self)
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
        lbl_fs = QLabel(_("Dosya Sistemi:"), self)
        lbl_fs.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_fs)

        self.combo_fs = QComboBox(self)
        self.combo_fs.addItems(["ext4", "ntfs", "vfat", "btrfs", "exfat", "swap"])
        layout.addWidget(self.combo_fs)

        # Volume Label
        lbl_label = QLabel(_("Birim Etiketi:"), self)
        lbl_label.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_label)

        self.edit_label = QLineEdit(self)
        self.edit_label.setPlaceholderText(_("Örn: Yeni Depo, Data, Sistem"))
        layout.addWidget(self.edit_label)

        layout.addStretch(1)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        self.btn_cancel = QPushButton(_("İptal"), self)
        self.btn_cancel.setStyleSheet("background: rgba(255,255,255,0.08); color: #cbd5e1; border-radius: 8px; padding: 7px 16px;")
        self.btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(self.btn_cancel)

        self.btn_ok = QPushButton(_("Oluştur"), self)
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
        self.setWindowTitle(_("Birimi Biçimlendir"))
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
        lbl = QLabel(_("Birimi Biçimlendir"), self)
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
        lbl_fs = QLabel(_("Yeni Dosya Sistemi:"), self)
        lbl_fs.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_fs)

        self.combo_fs = QComboBox(self)
        self.combo_fs.addItems(["ext4", "ntfs", "vfat", "btrfs", "exfat"])
        idx = self.combo_fs.findText(self.partition.filesystem.lower())
        if idx >= 0:
            self.combo_fs.setCurrentIndex(idx)
        layout.addWidget(self.combo_fs)

        # Label
        lbl_label = QLabel(_("Yeni Birim Etiketi:"), self)
        lbl_label.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_label)

        self.edit_label = QLineEdit(self)
        self.edit_label.setText(self.partition.label or "")
        layout.addWidget(self.edit_label)

        layout.addStretch(1)

        # Buttons
        btns = QHBoxLayout()
        btns.addStretch(1)

        self.btn_cancel = QPushButton(_("İptal"), self)
        self.btn_cancel.setStyleSheet("background: rgba(255,255,255,0.08); color: #cbd5e1; border-radius: 8px; padding: 7px 16px;")
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_cancel)

        self.btn_format = QPushButton(_("Biçimlendir"), self)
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
        self.setWindowTitle(_("Birimi Boyutlandır"))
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
        lbl = QLabel(_("Birimi Boyutlandır"), self)
        lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #f8fafc;")
        top.addWidget(lbl)
        top.addStretch(1)
        layout.addLayout(top)

        sub = QLabel(f"Birim: {self.partition.path or self.partition.name} (Mevcut: {self.partition.display_size}, Kullanılan: {self.partition.display_used})", self)
        sub.setStyleSheet("font-size: 12px; color: #94a3b8;")
        layout.addWidget(sub)

        # New Size input
        lbl_size = QLabel(_("Yeni Boyut (MB):"), self)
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

        btn_c = QPushButton(_("İptal"), self)
        btn_c.setStyleSheet("background: rgba(255,255,255,0.08); color: #cbd5e1; border-radius: 8px; padding: 7px 16px;")
        btn_c.clicked.connect(self.reject)
        btns.addWidget(btn_c)

        btn_ok = QPushButton(_("Yeniden Boyutlandır"), self)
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
    Selects ISO image, removable USB drive, and burns safely with live progress.
    Conforms to ArtanOS Vitre frosted-glass acrylic system window theme.
    """

    def __init__(self, drives: List[DiskDrive], preselected_drive: Optional[DiskDrive] = None, theme=None, parent=None):
        super().__init__(
            title=_("Önyükleme Diski Oluştur"),
            icon_name="burn",
            theme=theme,
            parent=parent,
            modal=True
        )
        self.resize(540, 480)
        self.setMinimumSize(480, 440)

        self.drives = drives
        self.preselected_drive = preselected_drive
        self._worker: Optional[FlashIsoWorker] = None

        self._init_ui()

    def _init_ui(self):
        self.content_widget.setStyleSheet("""
            QLineEdit, QComboBox {
                background: rgba(30, 41, 59, 0.7);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 6px 10px;
                color: #ffffff;
                font-size: 13px;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #38bdf8;
            }
            QComboBox::drop-down {
                border: none;
                padding-right: 8px;
            }
        """)

        layout = self.content_layout
        layout.setContentsMargins(20, 10, 20, 16)
        layout.setSpacing(12)

        # Subtitle
        sub = QLabel(_("ISO kalıbını USB belleğe yazdırarak canlı veya kurulum diski oluşturun."), self.content_widget)
        sub.setStyleSheet("font-size: 12px; color: #94a3b8; background: transparent; border: none;")
        layout.addWidget(sub)

        # Step 1: Select ISO Image
        lbl_iso = QLabel(_("1. ISO Kalıp Dosyasını Seçin:"), self.content_widget)
        lbl_iso.setStyleSheet("font-size: 12px; font-weight: 700; color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(lbl_iso)

        iso_box = QHBoxLayout()
        iso_box.setSpacing(8)
        self.edit_iso = QLineEdit(self.content_widget)
        self.edit_iso.setPlaceholderText(_("Bir .iso veya .img kalıp dosyası seçin..."))
        self.edit_iso.setReadOnly(True)
        iso_box.addWidget(self.edit_iso, 1)

        self.btn_browse = QPushButton(_("Gözat..."), self.content_widget)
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

        self.iso_info_lbl = QLabel("", self.content_widget)
        self.iso_info_lbl.setStyleSheet("font-size: 11px; color: #38bdf8; background: transparent; border: none;")
        self.iso_info_lbl.setVisible(False)
        layout.addWidget(self.iso_info_lbl)

        # Step 2: Target USB Drive
        lbl_target = QLabel(_("2. Hedef USB Bellek:"), self.content_widget)
        lbl_target.setStyleSheet("font-size: 12px; font-weight: 700; color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(lbl_target)

        self.combo_drives = QComboBox(self.content_widget)
        removables = [d for d in self.drives if d.is_removable]
        # If no removable drives, allow other non-system drives for demonstration
        cand_drives = removables if removables else [d for d in self.drives if not d.is_system]

        for d in cand_drives:
            self.combo_drives.addItem(f"{d.model} ({d.path}, {d.display_size})", d.path)

        if self.preselected_drive and self.preselected_drive.is_removable:
            idx = self.combo_drives.findData(self.preselected_drive.path)
            if idx >= 0:
                self.combo_drives.setCurrentIndex(idx)

        layout.addWidget(self.combo_drives)

        # Warning (borderless modern card matching Vitre styling)
        warn_box = QFrame(self.content_widget)
        warn_box.setStyleSheet("background: rgba(239, 68, 68, 0.12); border: none; border-radius: 8px;")
        wb_lay = QHBoxLayout(warn_box)
        wb_lay.setContentsMargins(12, 10, 12, 10)
        w_text = QLabel(_("<b>Uyarı:</b> Hedef USB bellekteki tüm dosyalar ve bölümler tamamen silinecektir. Lütfen doğru sürücüyü seçtiğinizden emin olun."), warn_box)
        w_text.setStyleSheet("color: #fca5a5; font-size: 11px; background: transparent; border: none;")
        w_text.setWordWrap(True)
        wb_lay.addWidget(w_text)
        layout.addWidget(warn_box)

        # Progress elements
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
        layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("", self.content_widget)
        self.status_lbl.setStyleSheet("font-size: 12px; color: #94a3b8; background: transparent; border: none;")
        self.status_lbl.setVisible(False)
        layout.addWidget(self.status_lbl)

        layout.addStretch(1)

        # Buttons
        btns = QHBoxLayout()
        btns.setSpacing(10)
        btns.addStretch(1)

        self.btn_cancel = QPushButton(_("Kapat"), self.content_widget)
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

        self.btn_start = QPushButton(_("Yazdırmayı Başlat"), self.content_widget)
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

        layout.addLayout(btns)

    def _browse_iso(self):
        path, _filter = QFileDialog.getOpenFileName(
            self, _("ISO Kalıp Dosyası Seçin"), "", "Disk İmajları (*.iso *.img);;Tüm Dosyalar (*)"
        )
        if path:
            self.edit_iso.setText(path)
            p = Path(path)
            try:
                sz = p.stat().st_size
                name = p.name
                self.iso_info_lbl.setText(f"Kalıp: {name} • Boyut: {format_bytes(sz)}")
                self.iso_info_lbl.setVisible(True)
                self.btn_start.setEnabled(True)
            except Exception:
                self.btn_start.setEnabled(True)

    def _start_flashing(self):
        iso = self.edit_iso.text()
        dev = self.combo_drives.currentData()
        if not iso or not dev:
            return

        self.btn_start.setEnabled(False)
        self.btn_browse.setEnabled(False)
        self.combo_drives.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_lbl.setVisible(True)
        self.status_lbl.setText("Yazma işlemi başlatılıyor...")

        self._worker = FlashIsoWorker(iso, dev, parent=self)
        self._worker.progress.connect(self._on_progress)
        self._worker.status.connect(self.status_lbl.setText)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, pct, speed, written, total):
        self.progress_bar.setValue(int(pct))
        self.status_lbl.setText(f"Yazılıyor: {format_bytes(written)} / {format_bytes(total)} ({pct:.1f}%) • {speed:.1f} MB/s")

    def _on_finished(self, success, message):
        self.status_lbl.setText(message)
        if success:
            self.progress_bar.setValue(100)
            self.status_lbl.setStyleSheet("color: #10b981; font-weight: 600;")
        else:
            self.status_lbl.setStyleSheet("color: #ef4444; font-weight: 600;")

        self.btn_cancel.setText(_("Kapat"))
        self.btn_start.setEnabled(True)
        self.btn_start.setText(_("Tamamlandı" if success else "Yeniden Dene"))

    def _on_cancel(self):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(1000)
        self.reject()
