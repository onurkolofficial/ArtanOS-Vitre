# -*- coding: utf-8 -*-
"""
Tests for Vitre Disk Manager (vitre_diskman) Architecture & Migration
Verifies:
- Standard Vitre UI architecture: controllers, core, layouts, views, main.py
- VitreDiskmanWindow inherits VitreWindow
- DiskmanContentWidget and create_diskman_widget factory
- DiskmanController signals and block device handling
- VitreDiskmanApp inherits VitreApplication
- Absence of legacy widgets/, window.py, models.py, backend.py in root
- Layouts and views properly import and instantiate
"""

import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(["test_diskman", "-platform", "offscreen"])

from src.vitre_ui import VitreWindow, VitreApplication
from src.vitre_diskman.views.main_window import VitreDiskmanWindow, DiskmanContentWidget, create_diskman_widget
from src.vitre_diskman.controllers.diskman_controller import DiskmanController
from src.vitre_diskman.core.models import DiskDrive, Partition, format_bytes
from src.vitre_diskman.core.backend import DiskManagerBackend
from src.vitre_diskman.layouts import (
    DiskmanSidebar,
    DriveOverviewCard,
    PartitionDetailsCard,
    PartitionMapWidget,
    PartitionTableView,
)
from src.vitre_diskman.views.dialogs import (
    CreatePartitionDialog,
    FormatPartitionDialog,
    ResizePartitionDialog,
    FlashIsoDialog,
)
from src.vitre_diskman.main import VitreDiskmanApp


class TestVitreDiskmanArchitecture(unittest.TestCase):
    def test_directory_structure(self):
        diskman_dir = Path(__file__).resolve().parent.parent / "src" / "vitre_diskman"
        self.assertTrue((diskman_dir / "controllers").is_dir())
        self.assertTrue((diskman_dir / "core").is_dir())
        self.assertTrue((diskman_dir / "layouts").is_dir())
        self.assertTrue((diskman_dir / "views").is_dir())

        # Verify legacy files and directories are completely removed
        self.assertFalse((diskman_dir / "widgets").exists(), "Legacy widgets/ directory should be deleted")
        self.assertFalse((diskman_dir / "window.py").exists(), "Legacy window.py should be deleted")
        self.assertFalse((diskman_dir / "models.py").exists(), "Legacy root models.py should be deleted")
        self.assertFalse((diskman_dir / "backend.py").exists(), "Legacy root backend.py should be deleted")

    def test_window_inheritance(self):
        self.assertTrue(issubclass(VitreDiskmanWindow, VitreWindow))

    def test_app_inheritance(self):
        self.assertTrue(issubclass(VitreDiskmanApp, VitreApplication))

    def test_controller_signals_and_backend(self):
        ctrl = DiskmanController()
        self.assertIsNotNone(ctrl.backend)
        self.assertIsInstance(ctrl.drives, list)
        ctrl.refresh_drives()
        self.assertIsInstance(ctrl.drives, list)

    def test_content_widget_and_window_instantiation(self):
        win = VitreDiskmanWindow()
        self.assertIsNotNone(win)
        self.assertIsNotNone(win.content_widget)
        self.assertIsInstance(win.content_widget, DiskmanContentWidget)
        self.assertIsNotNone(win.content_widget.sidebar)
        self.assertIsNotNone(win.content_widget.drive_card)
        self.assertIsNotNone(win.content_widget.partition_map)
        self.assertIsNotNone(win.content_widget.table_view)
        self.assertIsNotNone(win.content_widget.part_card)
        self.assertIsNotNone(win.content_widget.controller)
        win.close()

    def test_create_diskman_widget_factory(self):
        w = create_diskman_widget()
        self.assertIsInstance(w, DiskmanContentWidget)
        w.cleanup()


if __name__ == "__main__":
    unittest.main()

