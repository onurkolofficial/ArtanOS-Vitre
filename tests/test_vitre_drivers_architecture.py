# -*- coding: utf-8 -*-
"""
Tests for Vitre Drivers Architecture & Migration
Verifies:
- Standard Vitre UI architecture: controllers, core, layouts, views, main.py
- VitreDriversWindow inherits VitreWindow
- DriversController signals and data handling
- VitreDriversApp inherits VitreApplication
- Absence of legacy widgets/ and backend/ directories
"""

import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(["test_drivers", "-platform", "offscreen"])

from src.vitre_ui import VitreWindow, VitreApplication
from src.vitre_drivers.views.main_window import VitreDriversWindow
from src.vitre_drivers.controllers.drivers_controller import DriversController
from src.vitre_drivers.core import DriverDetector, GpuInfoProvider, CATEGORIES
from src.vitre_drivers.main import VitreDriversApp


class TestVitreDriversArchitecture(unittest.TestCase):
    def test_directory_structure(self):
        drivers_dir = Path(__file__).resolve().parent.parent / "src" / "vitre_drivers"
        self.assertTrue((drivers_dir / "controllers").is_dir())
        self.assertTrue((drivers_dir / "core").is_dir())
        self.assertTrue((drivers_dir / "layouts").is_dir())
        self.assertTrue((drivers_dir / "views").is_dir())

        # Verify legacy directories are completely gone
        self.assertFalse((drivers_dir / "widgets").exists())
        self.assertFalse((drivers_dir / "backend").exists())
        self.assertFalse((drivers_dir / "window.py").exists())

    def test_window_inheritance(self):
        self.assertTrue(issubclass(VitreDriversWindow, VitreWindow))

    def test_app_inheritance(self):
        self.assertTrue(issubclass(VitreDriversApp, VitreApplication))

    def test_controller_functionality(self):
        ctrl = DriversController()
        stats = ctrl.get_stats()
        self.assertIn("total", stats)
        self.assertIn("active", stats)
        self.assertIn("updates", stats)
        self.assertIn("missing", stats)
        self.assertIn("vendors", stats)

    def test_window_instantiation(self):
        win = VitreDriversWindow()
        self.assertIsNotNone(win)
        self.assertIsNotNone(win.sidebar)
        self.assertIsNotNone(win.stack)
        self.assertIsNotNone(win.controller)
        win.close()


if __name__ == "__main__":
    unittest.main()

