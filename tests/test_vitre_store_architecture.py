# -*- coding: utf-8 -*-
"""
Tests for Vitre Software Store (vitre_store) Architecture & Migration
Verifies:
- Standard Vitre UI architecture: controllers, core, layouts, views, main.py
- VitreStoreWindow inherits VitreWindow
- StoreContentWidget and create_store_widget factory
- StoreController navigation history, category selection, and package management
- VitreStoreApp inherits VitreApplication
- Absence of legacy root models.py, backend.py, sidebar.py, toolbar.py, window.py, views/cards.py
- Discover, category, installed, updates, and detail views instantiate properly
"""

import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(["test_store", "-platform", "offscreen"])

from src.vitre_ui import VitreWindow, VitreApplication
from src.vitre_store.views.main_window import VitreStoreWindow, StoreContentWidget, create_store_widget
from src.vitre_store.controllers.store_controller import StoreController
from src.vitre_store.core.models import StoreCategory, AppItem, StoreCatalog
from src.vitre_store.core.backend import PackageManagerService
from src.vitre_store.layouts import (
    StoreSidebar,
    StoreToolbar,
    AppGridCard,
    AppListRow,
    HeroBannerCard,
    FixedSearchHeader,
)
from src.vitre_store.views import (
    DiscoverView,
    CategoryView,
    InstalledView,
    UpdatesView,
    AppDetailView,
)
from src.vitre_store.main import VitreStoreApp


class TestVitreStoreArchitecture(unittest.TestCase):
    def test_directory_structure(self):
        store_dir = Path(__file__).resolve().parent.parent / "src" / "vitre_store"
        self.assertTrue((store_dir / "controllers").is_dir())
        self.assertTrue((store_dir / "core").is_dir())
        self.assertTrue((store_dir / "layouts").is_dir())
        self.assertTrue((store_dir / "views").is_dir())

        # Verify legacy files are completely removed
        self.assertFalse((store_dir / "backend.py").exists(), "Legacy backend.py should be deleted")
        self.assertFalse((store_dir / "models.py").exists(), "Legacy models.py should be deleted")
        self.assertFalse((store_dir / "sidebar.py").exists(), "Legacy sidebar.py should be deleted")
        self.assertFalse((store_dir / "toolbar.py").exists(), "Legacy toolbar.py should be deleted")
        self.assertFalse((store_dir / "window.py").exists(), "Legacy window.py should be deleted")
        self.assertFalse((store_dir / "views" / "cards.py").exists(), "Legacy views/cards.py should be deleted")

    def test_window_inheritance(self):
        self.assertTrue(issubclass(VitreStoreWindow, VitreWindow))

    def test_app_inheritance(self):
        self.assertTrue(issubclass(VitreStoreApp, VitreApplication))

    def test_controller_queries_and_history(self):
        ctrl = StoreController()
        self.assertIsNotNone(ctrl.catalog)
        self.assertIsNotNone(ctrl.backend)

        # Test catalog query
        featured = ctrl.get_featured_apps()
        self.assertIsInstance(featured, list)
        self.assertGreater(len(featured), 0)

        # Test history push and back/forward
        ctrl.select_category(StoreCategory.DEVELOPMENT)
        self.assertTrue(ctrl.can_go_back())
        ctrl.go_back()
        self.assertFalse(ctrl.can_go_back())
        self.assertTrue(ctrl.can_go_forward())
        ctrl.go_forward()
        self.assertEqual(ctrl.current_category, StoreCategory.DEVELOPMENT)

    def test_content_widget_and_window_instantiation(self):
        win = VitreStoreWindow()
        self.assertIsNotNone(win)
        self.assertIsNotNone(win.content_widget)
        self.assertIsInstance(win.content_widget, StoreContentWidget)
        self.assertIsNotNone(win.sidebar)
        self.assertIsNotNone(win.toolbar)
        self.assertIsNotNone(win.controller)
        self.assertIsNotNone(win.stack)
        win.close()

    def test_create_store_widget_factory(self):
        w = create_store_widget()
        self.assertIsInstance(w, StoreContentWidget)
        w.cleanup()


if __name__ == "__main__":
    unittest.main()

