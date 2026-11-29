# -*- coding: utf-8 -*-
"""
Step 5 View: Disk & Partitioning (Powered by src/vitre_diskman/core)
Built 100% with Vitre UI components (VitreCard, VitreLayout.horizontal / vertical,
VitreIcon, VitreText, VitreSelectBox, VitreButton, VitreRadioButton, VitreCheckbox,
VitreAllocationBar, VitreTableWidget, VitreViewStack).
"""

from typing import List, Optional, Tuple
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget, QTableWidgetItem, QAbstractItemView

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreViewStack,
    VitreIcon,
    VitreText,
    VitreSelectBox,
    VitreButton,
    VitreCheckbox,
    VitreRadioButton,
    VitreAllocationBar,
    VitreAllocationSegment,
    VitreTableWidget,
)
from src.vitre_diskman.core.models import DiskDrive, format_bytes
from src.vitre_installer.core.models import InstallConfig
from src.vitre_installer.core.engine import InstallerBackend


class DiskStep(QWidget):
    """Step 5: Target Disk, Filesystem (Btrfs / ext4) and Partitioning Strategy."""
    validity_changed = Signal(bool, str)

    def __init__(self, config: InstallConfig, backend: InstallerBackend, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self.backend = backend
        self._drives: List[DiskDrive] = []
        self._init_ui()
        self.refresh_disks()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=10, margins=(24, 14, 24, 10))

        # 1. Target Disk Selector Bar
        disk_card = VitreCard(
            parent=self,
            orientation="horizontal",
            padding=(14, 10, 14, 10),
            spacing=10,
            id="installer_disk_selector_card",
        )
        disk_card.add_widget(VitreIcon(icon="harddrive", size=20, variant="accent", parent=disk_card))

        self.disk_lbl = VitreText(
            _("Target Disk:"),
            size="body",
            weight="semibold",
            variant="primary",
            parent=disk_card,
        )
        disk_card.add_widget(self.disk_lbl, 0)

        self.disk_combo = VitreSelectBox(parent=disk_card, id="installer_disk_combo")
        self.disk_combo.setFixedHeight(32)
        self.disk_combo.currentIndexChanged.connect(self._on_disk_selected)
        disk_card.add_widget(self.disk_combo, 1)

        self.refresh_btn = VitreButton(
            _("Refresh"),
            icon="refresh",
            variant="secondary",
            parent=disk_card,
            id="installer_disk_refresh_btn",
        )
        self.refresh_btn.setFixedHeight(32)
        self.refresh_btn.clicked.connect(lambda: self.refresh_disks(force=True))
        disk_card.add_widget(self.refresh_btn, 0)

        root.add_widget(disk_card, 0)

        # 2. Partitioning Mode Switcher (Automatic vs Manual)
        mode_card = VitreCard(
            parent=self,
            orientation="horizontal",
            padding=(14, 10, 14, 10),
            spacing=18,
            id="installer_disk_mode_card",
        )
        self.rb_auto = VitreRadioButton(
            _("Automatic Installation (Erase Disk & Install ArtanOS)"),
            checked=(self.cfg.partition_mode == "auto"),
            parent=mode_card,
            id="installer_rb_auto",
        )
        self.rb_manual = VitreRadioButton(
            _("Manual Partitioning (Advanced)"),
            checked=(self.cfg.partition_mode == "manual"),
            parent=mode_card,
            id="installer_rb_manual",
        )
        self.rb_auto.toggled.connect(self._on_mode_toggled)
        mode_card.add_widget(self.rb_auto, 1)
        mode_card.add_widget(self.rb_manual, 1)
        root.add_widget(mode_card, 0)

        # 3. Stacked Content for Automatic vs Manual Mode
        self.mode_stack = VitreViewStack(self, id="installer_disk_mode_stack")
        self._init_auto_page()
        self._init_manual_page()
        root.add_widget(self.mode_stack, 1)

    def _init_auto_page(self):
        page = QWidget(self.mode_stack)
        lay = VitreLayout.vertical(page, spacing=10, margins=0)

        # Filesystem Choice Card (Btrfs Recommended vs ext4)
        fs_card = VitreCard(
            parent=page,
            orientation="vertical",
            padding=(14, 12, 14, 12),
            spacing=8,
            id="installer_fs_choice_card",
        )
        self.fs_hdr_lbl = VitreText(
            _("File System & Snapshot Recovery Architecture"),
            size="body",
            weight="semibold",
            variant="primary",
            parent=fs_card,
        )
        fs_card.add_widget(self.fs_hdr_lbl)

        self.rb_btrfs = VitreRadioButton(
            _("Btrfs (@, @home, @snapshots) — Recommended (Enables GRUB Backup Snapshot Recovery)"),
            checked=(self.cfg.filesystem == "btrfs"),
            parent=fs_card,
            id="installer_rb_btrfs",
        )
        self.rb_ext4 = VitreRadioButton(
            _("ext4 — Classic Linux Journaling File System (No GRUB Snapshot Menu)"),
            checked=(self.cfg.filesystem == "ext4"),
            parent=fs_card,
            id="installer_rb_ext4",
        )
        self.rb_btrfs.toggled.connect(self._on_fs_toggled)
        fs_card.add_widget(self.rb_btrfs)
        fs_card.add_widget(self.rb_ext4)

        self.chk_init_snap = VitreCheckbox(
            _("Automatically create an initial factory snapshot in GRUB 'Backup Snapshot' after install"),
            checked=self.cfg.create_initial_snapshot,
            parent=fs_card,
            id="installer_chk_init_snap",
        )
        self.chk_init_snap.toggled.connect(self._on_snap_toggled)
        fs_card.add_widget(self.chk_init_snap)
        lay.add_widget(fs_card, 0)

        # Planned Partition Preview Card (using VitreAllocationBar)
        prev_card = VitreCard(
            parent=page,
            orientation="vertical",
            padding=(14, 10, 14, 10),
            spacing=6,
            id="installer_partition_preview_card",
        )
        self.prev_title_lbl = VitreText(
            _("Planned Disk Layout:"),
            size="caption",
            weight="semibold",
            variant="secondary",
            parent=prev_card,
        )
        prev_card.add_widget(self.prev_title_lbl)

        self.preview_bar = VitreAllocationBar(parent=prev_card, id="installer_allocation_bar")
        prev_card.add_widget(self.preview_bar)

        lay.add_widget(prev_card, 0)
        lay.add_stretch(1)
        self.mode_stack.add_page(page)

    def _init_manual_page(self):
        page = QWidget(self.mode_stack)
        lay = VitreLayout.vertical(page, spacing=8, margins=0)

        man_card = VitreCard(
            parent=page,
            orientation="vertical",
            padding=(14, 10, 14, 10),
            spacing=8,
            id="installer_manual_partition_card",
        )

        # VitreTableWidget for partition list
        self.part_table = VitreTableWidget(
            headers=[_("Partition"), _("File System"), _("Size"), _("Current Mount / Label")],
            parent=man_card,
            id="installer_manual_table",
        )
        self.part_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        man_card.add_widget(self.part_table, 1)

        # Assignments Row (Root / & EFI /boot/efi & Filesystem & Disk Manager Button)
        assign_row = VitreLayout.horizontal(spacing=10)

        self.lbl_man_root = VitreText(_("Root (/):"), size="caption", weight="semibold", parent=man_card)
        assign_row.add_widget(self.lbl_man_root)

        self.combo_man_root = VitreSelectBox(parent=man_card, id="installer_combo_man_root")
        self.combo_man_root.setFixedHeight(30)
        self.combo_man_root.currentIndexChanged.connect(self._on_manual_selection_changed)
        assign_row.add_widget(self.combo_man_root, 1)

        self.lbl_man_efi = VitreText(_("EFI (/boot/efi):"), size="caption", weight="semibold", parent=man_card)
        assign_row.add_widget(self.lbl_man_efi)

        self.combo_man_efi = VitreSelectBox(parent=man_card, id="installer_combo_man_efi")
        self.combo_man_efi.setFixedHeight(30)
        self.combo_man_efi.currentIndexChanged.connect(self._on_manual_selection_changed)
        assign_row.add_widget(self.combo_man_efi, 1)

        self.lbl_man_fs = VitreText(_("Format as:"), size="caption", weight="semibold", parent=man_card)
        assign_row.add_widget(self.lbl_man_fs)

        self.combo_man_fs = VitreSelectBox(parent=man_card, id="installer_combo_man_fs")
        self.combo_man_fs.setFixedHeight(30)
        self.combo_man_fs.addItem("Btrfs (@, @home, @snapshots)", "btrfs")
        self.combo_man_fs.addItem("ext4", "ext4")
        self.combo_man_fs.currentIndexChanged.connect(self._on_manual_selection_changed)
        assign_row.add_widget(self.combo_man_fs, 0)

        self.btn_open_diskman = VitreButton(
            _("Disk Manager"),
            icon="harddrive",
            variant="secondary",
            parent=man_card,
            id="installer_btn_diskman",
        )
        self.btn_open_diskman.setFixedHeight(30)
        self.btn_open_diskman.clicked.connect(self._open_embedded_disk_manager)
        assign_row.add_widget(self.btn_open_diskman, 0)

        man_card.add_layout(assign_row)
        lay.add_widget(man_card, 1)
        self.mode_stack.add_page(page)

    def _update_allocation_preview(self):
        disk_size = max(self.cfg.target_disk_size_bytes, 8 * 1024 * 1024 * 1024)
        root_size_str = format_bytes(disk_size - 512 * 1024 * 1024)
        boot_label = "EFI 512M" if self.cfg.is_uefi else "BIOS 2M"

        if self.cfg.filesystem == "btrfs":
            root_label = f"ArtanOS Root — Btrfs (@, @home, @snapshots) • {root_size_str}"
            root_var = "accent"
        else:
            root_label = f"ArtanOS Root — ext4 (/) • {root_size_str}"
            root_var = "indigo"

        segments = [
            VitreAllocationSegment(boot_label, weight=0.15, variant="success"),
            VitreAllocationSegment(root_label, weight=0.85, variant=root_var),
        ]
        legend = (
            f"GPT • /boot/efi (FAT32) + / ({self.cfg.filesystem.upper()})"
            if self.cfg.is_uefi
            else f"GPT (BIOS Boot) + / ({self.cfg.filesystem.upper()})"
        )
        self.preview_bar.set_segments(segments, legend=legend)

    def refresh_disks(self, force: bool = False):
        self._drives = self.backend.get_candidate_disks(force_refresh=force)
        self.disk_combo.blockSignals(True)
        self.disk_combo.clear()
        for d in self._drives:
            tag = " [USB]" if d.is_removable else ""
            label = f"{d.model} — {d.path} ({format_bytes(d.size_bytes)}, {d.drive_type}){tag}"
            self.disk_combo.addItem(label, d.path)
        self.disk_combo.blockSignals(False)
        if self._drives:
            self.disk_combo.setCurrentIndex(0)
            self._on_disk_selected(0)
        else:
            self._emit_validity()

    def _on_disk_selected(self, idx: int):
        if idx < 0 or idx >= len(self._drives):
            return
        d = self._drives[idx]
        self.cfg.target_disk_path = d.path
        self.cfg.target_disk_model = d.model
        self.cfg.target_disk_size_bytes = d.size_bytes
        self._update_allocation_preview()
        self._populate_manual_partitions(d)
        self._emit_validity()

    def _populate_manual_partitions(self, drive: DiskDrive):
        self.part_table.clear_rows()
        self.combo_man_root.blockSignals(True)
        self.combo_man_efi.blockSignals(True)
        self.combo_man_root.clear()
        self.combo_man_efi.clear()
        self.combo_man_efi.addItem(_("(Auto / None)"), "")

        default_root_idx = 0
        default_efi_idx = 0

        for idx, p in enumerate(drive.partitions):
            r = self.part_table.rowCount()
            self.part_table.insertRow(r)
            self.part_table.setItem(r, 0, QTableWidgetItem(p.path))
            self.part_table.setItem(r, 1, QTableWidgetItem(p.filesystem.upper()))
            self.part_table.setItem(r, 2, QTableWidgetItem(format_bytes(p.size_bytes)))
            info = f"{p.label or '-'} ({p.mount_point or 'unmounted'})"
            self.part_table.setItem(r, 3, QTableWidgetItem(info))

            self.combo_man_root.addItem(f"{p.path} ({format_bytes(p.size_bytes)}, {p.filesystem})", p.path)
            self.combo_man_efi.addItem(f"{p.path} ({format_bytes(p.size_bytes)}, {p.filesystem})", p.path)

            if p.filesystem in ("vfat", "fat32") or p.is_boot:
                default_efi_idx = idx + 1
            elif p.size_bytes >= 8 * 1024 * 1024 * 1024 and default_root_idx == 0:
                default_root_idx = idx

        if self.combo_man_root.count() > 0:
            self.combo_man_root.setCurrentIndex(default_root_idx)
        self.combo_man_efi.setCurrentIndex(default_efi_idx)
        self.combo_man_root.blockSignals(False)
        self.combo_man_efi.blockSignals(False)
        self._on_manual_selection_changed()

    def _on_mode_toggled(self, checked: bool):
        is_auto = self.rb_auto.isChecked()
        self.cfg.partition_mode = "auto" if is_auto else "manual"
        self.mode_stack.set_current_index(0 if is_auto else 1)
        if not is_auto:
            self._on_manual_selection_changed()
        else:
            self.cfg.filesystem = "btrfs" if self.rb_btrfs.isChecked() else "ext4"
        self._emit_validity()

    def _on_fs_toggled(self, checked: bool):
        is_btrfs = self.rb_btrfs.isChecked()
        self.cfg.filesystem = "btrfs" if is_btrfs else "ext4"
        self.chk_init_snap.setEnabled(is_btrfs)
        self._update_allocation_preview()
        self._emit_validity()

    def _on_snap_toggled(self, checked: bool):
        self.cfg.create_initial_snapshot = bool(checked)

    def _on_manual_selection_changed(self):
        if self.cfg.partition_mode != "manual":
            return
        self.cfg.manual_root_part = self.combo_man_root.currentData() or ""
        self.cfg.manual_efi_part = self.combo_man_efi.currentData() or ""
        self.cfg.filesystem = self.combo_man_fs.currentData() or "btrfs"
        self._emit_validity()

    def _open_embedded_disk_manager(self):
        """Opens Vitre Disk Manager in a modal dialog for custom partition operations."""
        try:
            from PySide6.QtWidgets import QDialog
            from src.vitre_diskman import create_diskman_widget

            dlg = QDialog(self.window())
            dlg.setWindowTitle(f"{_('Disk Manager')} - ArtanOS")
            dlg.resize(980, 620)
            d_lay = VitreLayout.vertical(dlg, margins=0)
            w = create_diskman_widget()
            d_lay.add_widget(w, 1)
            dlg.exec()
            self.refresh_disks(force=True)
        except Exception:
            pass

    def is_valid(self) -> Tuple[bool, str]:
        if not self._drives or not self.cfg.target_disk_path:
            return False, _("No target disk found for installation.")
        if self.cfg.partition_mode == "manual":
            if not self.cfg.manual_root_part:
                return False, _("Please select a root (/) partition in manual mode.")
            if self.cfg.is_uefi and self.cfg.manual_efi_part == self.cfg.manual_root_part:
                return False, _("Root (/) and EFI (/boot/efi) partitions cannot be the same.")
            return True, f"{_('Manual')}: / -> {self.cfg.manual_root_part} ({self.cfg.filesystem.upper()})"
        fs_desc = "Btrfs (@, @home, @snapshots)" if self.cfg.filesystem == "btrfs" else "ext4"
        return True, f"{_('Target')}: {self.cfg.target_disk_path} • {fs_desc}"

    def _emit_validity(self):
        ok, msg = self.is_valid()
        self.validity_changed.emit(ok, msg)

    def retranslate_ui(self):
        self.disk_lbl.setText(_("Target Disk:"))
        self.refresh_btn.setText(_("Refresh"))
        self.rb_auto.setText(_("Automatic Installation (Erase Disk & Install ArtanOS)"))
        self.rb_manual.setText(_("Manual Partitioning (Advanced)"))
        self.fs_hdr_lbl.setText(_("File System & Snapshot Recovery Architecture"))
        self.rb_btrfs.setText(
            _("Btrfs (@, @home, @snapshots) — Recommended (Enables GRUB Backup Snapshot Recovery)")
        )
        self.rb_ext4.setText(
            _("ext4 — Classic Linux Journaling File System (No GRUB Snapshot Menu)")
        )
        self.chk_init_snap.setText(
            _("Automatically create an initial factory snapshot in GRUB 'Backup Snapshot' after install")
        )
        self.prev_title_lbl.setText(_("Planned Disk Layout:"))
        self.lbl_man_root.setText(_("Root (/):"))
        self.lbl_man_efi.setText(_("EFI (/boot/efi):"))
        self.lbl_man_fs.setText(_("Format as:"))
        self.btn_open_diskman.setText(_("Disk Manager"))
        self.part_table.set_headers([
            _("Partition"), _("File System"), _("Size"), _("Current Mount / Label")
        ])
        self._update_allocation_preview()
        self._emit_validity()


__all__ = ["DiskStep"]
