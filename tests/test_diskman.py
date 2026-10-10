# -*- coding: utf-8 -*-
"""
Unit tests for Vitre Disk Manager (vitre-diskman).
Covers models, backend operations, interactive widgets, dialogs,
standalone window, and desktop shell integration.
"""

import sys
import unittest
from pathlib import Path

# Ensure root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint

from src.vitre_diskman.models import (
    DiskDrive, Partition, format_bytes,
    detect_iso_info, IsoImageInfo, WindowsCustomizationOptions
)
from src.vitre_diskman.backend import DiskManagerBackend, FlashIsoWorker
from src.vitre_diskman.widgets import (
    PartitionMapWidget, DiskmanSidebar, DriveOverviewCard,
    PartitionDetailsCard, PartitionTableView,
    CreatePartitionDialog, FormatPartitionDialog,
    ResizePartitionDialog, FlashIsoDialog
)
from src.vitre_diskman.window import (
    DiskmanContentWidget, VitreDiskmanWindow, create_diskman_widget
)
from src.vitre_shell.window_manager.manager import SINGLE_INSTANCE_APPS
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


app = QApplication.instance() or QApplication(sys.argv)


class TestDiskmanModels(unittest.TestCase):
    """Tests data models and formatting."""

    def test_format_bytes(self):
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(1024), "1.00 KB")
        self.assertEqual(format_bytes(10 * 1024 * 1024), "10.00 MB")
        self.assertEqual(format_bytes(100 * 1024 * 1024), "100.0 MB")
        self.assertEqual(format_bytes(500 * 1024 * 1024 * 1024), "500.0 GB")

    def test_partition_attributes(self):
        p = Partition(
            name="nvme0n1p2",
            path="/dev/nvme0n1p2",
            label="Root",
            filesystem="ext4",
            size_bytes=100 * 1024 * 1024 * 1024,
            used_bytes=40 * 1024 * 1024 * 1024,
            mount_point="/",
            is_system=True
        )
        self.assertEqual(p.free_bytes, 60 * 1024 * 1024 * 1024)
        self.assertTrue(p.is_mounted)
        self.assertAlmostEqual(p.usage_percent, 40.0)
        self.assertEqual(p.filesystem_display, "ext4")

    def test_unallocated_partition(self):
        p = Partition(
            name="free-1",
            path="",
            filesystem="unallocated",
            size_bytes=50 * 1024 * 1024 * 1024,
            is_unallocated=True
        )
        self.assertEqual(p.free_bytes, p.size_bytes)
        self.assertFalse(p.is_mounted)
        self.assertEqual(p.usage_percent, 0.0)
        self.assertIn("Ayrılmamış", p.filesystem_display)

    def test_disk_drive_slices(self):
        p1 = Partition(name="sda1", path="/dev/sda1", size_bytes=100 * 1024 * 1024 * 1024)
        drive = DiskDrive(
            name="sda",
            path="/dev/sda",
            model="Test SSD",
            size_bytes=250 * 1024 * 1024 * 1024,
            partitions=[p1]
        )
        self.assertEqual(drive.total_allocated_bytes, 100 * 1024 * 1024 * 1024)
        self.assertEqual(drive.unallocated_bytes, 150 * 1024 * 1024 * 1024)
        slices = drive.get_layout_slices()
        self.assertEqual(len(slices), 2)
        self.assertTrue(slices[1].is_unallocated)
        self.assertEqual(slices[1].size_bytes, 150 * 1024 * 1024 * 1024)


class TestDiskmanBackend(unittest.TestCase):
    """Tests storage controller operations."""

    def setUp(self):
        self.backend = DiskManagerBackend()

    def test_default_drives_discovery(self):
        drives = self.backend.get_drives()
        self.assertTrue(len(drives) >= 1)
        system_drives = [d for d in drives if d.is_system]
        self.assertTrue(len(system_drives) >= 1)

    def test_create_and_delete_partition(self):
        drives = self.backend.get_drives()
        # Find secondary drive with unallocated space
        sec = next((d for d in drives if not d.is_system), drives[0])
        initial_part_count = len(sec.partitions)

        # Create partition
        ok, msg = self.backend.create_partition(sec.name, 1024, "ext4", "TestPart")
        self.assertTrue(ok, f"Failed: {msg}")
        self.assertEqual(len(sec.partitions), initial_part_count + 1)
        new_part = sec.partitions[-1]
        self.assertEqual(new_part.label, "TestPart")
        self.assertEqual(new_part.filesystem, "ext4")

        # Delete partition
        ok_del, msg_del = self.backend.delete_partition(new_part.path)
        self.assertTrue(ok_del, f"Delete failed: {msg_del}")
        self.assertEqual(len(sec.partitions), initial_part_count)

    def test_system_root_protection(self):
        # Must refuse deleting root partition
        ok, msg = self.backend.delete_partition("/dev/nvme0n1p2")
        self.assertFalse(ok)
        self.assertIn("silinemez", msg)

        # Must refuse formatting root partition
        ok_fmt, msg_fmt = self.backend.format_partition("/dev/nvme0n1p2", "ntfs", "Hack")
        self.assertFalse(ok_fmt)
        self.assertIn("biçimlendirilemez", msg_fmt)

    def test_format_partition(self):
        drives = self.backend.get_drives()
        sec = next((d for d in drives if not d.is_system), None)
        self.assertIsNotNone(sec)
        p = sec.partitions[0]

        ok, msg = self.backend.format_partition(p.path, "ext4", "FormattedLabel")
        self.assertTrue(ok)
        self.assertEqual(p.filesystem, "ext4")
        self.assertEqual(p.label, "FormattedLabel")

    def test_resize_partition(self):
        drives = self.backend.get_drives()
        sec = next((d for d in drives if not d.is_system), None)
        p = sec.partitions[0]

        # Valid resize
        old_size_mb = int(p.size_bytes / (1024 * 1024))
        target_mb = old_size_mb + 1024
        ok, msg = self.backend.resize_partition(p.path, target_mb)
        self.assertTrue(ok)
        self.assertEqual(p.size_bytes, target_mb * 1024 * 1024)

        # Invalid resize: smaller than used bytes
        fail_mb = max(1, int(p.used_bytes / (1024 * 1024)) - 100)
        ok_f, msg_f = self.backend.resize_partition(p.path, fail_mb)
        self.assertFalse(ok_f)

    def test_mount_unmount(self):
        drives = self.backend.get_drives()
        sec = next((d for d in drives if not d.is_system), None)
        p = sec.partitions[0]

        # Ensure mounted
        self.backend.mount_partition(p.path)
        self.assertTrue(p.is_mounted)

        # Unmount
        ok, msg = self.backend.unmount_partition(p.path)
        self.assertTrue(ok)
        self.assertFalse(p.is_mounted)

        # Mount again
        ok_m, msg_m = self.backend.mount_partition(p.path)
        self.assertTrue(ok_m)
        self.assertTrue(p.is_mounted)


class TestDiskmanUI(unittest.TestCase):
    """Tests interactive widgets and main window."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_partition_map_widget(self):
        backend = DiskManagerBackend()
        drives = backend.get_drives()
        drive = drives[0]

        map_w = PartitionMapWidget()
        map_w.resize(600, 54)
        map_w.set_drive(drive)

        received_parts = []
        map_w.partition_selected.connect(received_parts.append)

        # Simulate click
        if map_w._slice_rects:
            rect, p = map_w._slice_rects[0]
            map_w.mousePressEvent(type("Event", (), {
                "button": lambda: Qt.LeftButton,
                "position": lambda: rect.center(),
                "pos": lambda: rect.center().toPoint()
            })())
            self.assertEqual(len(received_parts), 1)

    def test_sidebar_widget(self):
        backend = DiskManagerBackend()
        drives = backend.get_drives()

        sidebar = DiskmanSidebar()
        selected = []
        sidebar.drive_selected.connect(selected.append)
        sidebar.set_drives(drives)

        self.assertTrue(len(selected) >= 1)
        self.assertEqual(len(sidebar._items), len(drives))

    def test_cards_and_table(self):
        backend = DiskManagerBackend()
        drive = backend.get_drives()[0]
        part = drive.partitions[0]

        d_card = DriveOverviewCard()
        d_card.set_drive(drive)
        self.assertEqual(d_card.title_lbl.text(), drive.model)

        p_card = PartitionDetailsCard()
        p_card.set_partition(part)
        self.assertIn(part.filesystem_display, p_card.fs_badge.text())

        table = PartitionTableView()
        table.set_drive(drive)
        self.assertEqual(table.rowCount(), len(drive.get_layout_slices()))

    def test_content_widget_and_window(self):
        content = create_diskman_widget()
        self.assertIsNotNone(content)
        self.assertIsNotNone(content._current_drive)

        win = VitreDiskmanWindow()
        self.assertIn("Artan Linux", win.windowTitle())
        self.assertTrue("Disk" in win.windowTitle())
        win.show()
        self.assertTrue(win.isVisible())
        win.close()

    def test_retranslate_ui(self):
        from src.vitre_shell.i18n import set_language

        # Start with TR
        set_language("tr")
        win = VitreDiskmanWindow()
        self.assertEqual(win.content_widget.btn_new.text(), "Yeni Bölüm")
        self.assertEqual(win.content_widget.btn_format.text(), "Biçimlendir")
        self.assertEqual(win.content_widget.map_hdr_lbl.text(), "Bölüm Haritası")
        self.assertEqual(win.content_widget.sidebar.hdr_lbl.text(), "Sürücüler")

        # Switch to EN
        set_language("en")
        win.retranslate_ui()
        self.assertEqual(win.content_widget.btn_new.text(), "New Partition")
        self.assertEqual(win.content_widget.btn_format.text(), "Format")
        self.assertEqual(win.content_widget.map_hdr_lbl.text(), "Partition Map")
        self.assertEqual(win.content_widget.sidebar.hdr_lbl.text(), "Drives")

        # Switch to DE
        set_language("de")
        win.retranslate_ui()
        self.assertEqual(win.content_widget.btn_new.text(), "Neue Partition")
        self.assertEqual(win.content_widget.btn_format.text(), "Formatieren")
        self.assertEqual(win.content_widget.map_hdr_lbl.text(), "Partitionskarte")
        self.assertEqual(win.content_widget.sidebar.hdr_lbl.text(), "Laufwerke")

        # Restore to TR
        set_language("tr")
        win.retranslate_ui()
        self.assertEqual(win.content_widget.btn_new.text(), "Yeni Bölüm")
        win.close()

    def test_dialogs(self):
        backend = DiskManagerBackend()
        drives = backend.get_drives()
        drive = drives[0]
        part = drive.partitions[0]

        # CreatePartitionDialog
        dlg_c = CreatePartitionDialog(drive, 5000)
        self.assertIsNotNone(dlg_c)
        vals_c = dlg_c.get_values()
        self.assertIn("size_mb", vals_c)
        dlg_c.close()

        # FormatPartitionDialog
        dlg_f = FormatPartitionDialog(part)
        self.assertIsNotNone(dlg_f)
        vals_f = dlg_f.get_values()
        self.assertIn("filesystem", vals_f)
        dlg_f.close()

        # ResizePartitionDialog
        dlg_r = ResizePartitionDialog(part, 10000)
        self.assertIsNotNone(dlg_r)
        self.assertGreater(dlg_r.get_new_size_mb(), 0)
        dlg_r.close()

        # FlashIsoDialog
        dlg_iso = FlashIsoDialog(drives, preselected_drive=drives[-1])
        self.assertIsNotNone(dlg_iso)
        dlg_iso.close()


class TestDiskmanShellIntegration(unittest.TestCase):
    """Tests shell ecosystem registration and icons."""

    def test_single_instance_app(self):
        self.assertIn("vitre-diskman", SINGLE_INSTANCE_APPS)

    def test_apps_manager_includes_diskman(self):
        default_apps = apps_manager._get_default_artan_apps()
        ids = [a.get("id") for a in default_apps]
        self.assertIn("vitre-diskman", ids)

    def test_icons(self):
        for icon_key in ("harddrive", "usb", "burn", "partition", "vitre-diskman", "windows", "linux"):
            pix = SvgIconHelper.pixmap(icon_key, "#38bdf8", 24)
            self.assertFalse(pix.isNull(), f"Icon {icon_key} should render valid pixmap")


class TestIsoFeaturesAndUsbFiltering(unittest.TestCase):
    """Tests ISO analysis, USB-only drive filtering, and Windows Rufus customization."""

    def setUp(self):
        import tempfile
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_detect_windows_iso(self):
        win_iso = self.temp_path / "Win11_24H2_Turkish_x64.iso"
        # Write dummy ISO with CD001 and Windows volume descriptor
        data = bytearray(0x9000)
        data[0x8000:0x8006] = b"\x01CD001"
        data[0x8028:0x8048] = b"CCCOMA_X64FRE_TR-TR_DV9".ljust(32, b" ")
        win_iso.write_bytes(data)

        info = detect_iso_info(str(win_iso))
        self.assertTrue(info.is_windows)
        self.assertFalse(info.is_linux)
        self.assertEqual(info.os_type, "windows")
        self.assertIn("Windows", info.display_name)
        self.assertEqual(info.recommended_scheme, "GPT")

    def test_detect_linux_iso(self):
        linux_iso = self.temp_path / "ArtanOS-2026-x86_64.iso"
        data = bytearray(0x9000)
        data[0x8000:0x8006] = b"\x01CD001"
        data[0x8028:0x8048] = b"ARTANOS_LIVE_X86_64".ljust(32, b" ")
        linux_iso.write_bytes(data)

        info = detect_iso_info(str(linux_iso))
        self.assertTrue(info.is_linux)
        self.assertFalse(info.is_windows)
        self.assertEqual(info.os_type, "linux")
        self.assertIn("Linux", info.display_name)
        self.assertEqual(info.recommended_scheme, "MBR")

    def test_usb_only_filtering_in_dialog(self):
        backend = DiskManagerBackend()
        all_drives = backend.get_drives()
        # Verify backend provides both internal and USB drives
        has_internal = any(not d.is_removable for d in all_drives)
        has_usb = any(d.is_removable for d in all_drives)
        self.assertTrue(has_internal)
        self.assertTrue(has_usb)

        dialog = FlashIsoDialog(all_drives)
        # Verify dialog combo box contains ONLY USB drives
        self.assertGreater(dialog.combo_drives.count(), 0)
        for i in range(dialog.combo_drives.count()):
            drive_path = dialog.combo_drives.itemData(i)
            matching_drive = next((d for d in all_drives if d.path == drive_path), None)
            self.assertIsNotNone(matching_drive)
            self.assertTrue(
                matching_drive.is_removable or "usb" in matching_drive.drive_type.lower(),
                f"Non-USB drive found in combo: {matching_drive.name}"
            )
        dialog.close()

    def test_windows_customization_toggle(self):
        backend = DiskManagerBackend()
        drives = backend.get_drives()
        dialog = FlashIsoDialog(drives)
        dialog.show()

        # Initially no ISO selected -> card and customization hidden
        self.assertFalse(dialog.iso_card.isVisible())
        self.assertFalse(dialog.win_custom_box.isVisible())


        # Create temporary dummy Windows ISO
        win_iso = self.temp_path / "Windows_11_Setup_x64.iso"
        data = bytearray(0x9000)
        data[0x8000:0x8006] = b"\x01CD001"
        data[0x8028:0x8048] = b"CCCOMA_X64FRE_TR-TR_DV9".ljust(32, b" ")
        win_iso.write_bytes(data)

        dialog._load_iso(str(win_iso))

        self.assertTrue(dialog.iso_card.isVisible())
        self.assertTrue(dialog.win_custom_box.isVisible())
        self.assertFalse(dialog.linux_box.isVisible())
        self.assertIn("Windows", dialog.iso_title_lbl.text())

        # Check customization values
        win_opts = dialog.get_windows_options()
        self.assertIsNotNone(win_opts)
        self.assertTrue(win_opts.bypass_tpm_secureboot)
        self.assertTrue(win_opts.bypass_online_account)
        self.assertEqual(win_opts.partition_scheme, "GPT")

        # Now load Linux ISO -> Rufus box must be hidden and Linux info shown
        linux_iso = self.temp_path / "artan-linux-2026.iso"
        data_linux = bytearray(0x9000)
        data_linux[0x8000:0x8006] = b"\x01CD001"
        data_linux[0x8028:0x8048] = b"ARTANOS_LIVE".ljust(32, b" ")
        linux_iso.write_bytes(data_linux)

        dialog._load_iso(str(linux_iso))

        self.assertTrue(dialog.iso_card.isVisible())
        self.assertFalse(dialog.win_custom_box.isVisible())
        self.assertTrue(dialog.linux_box.isVisible())
        self.assertIn("Linux", dialog.iso_title_lbl.text())
        dialog.close()


if __name__ == "__main__":
    unittest.main()

