"""
Vitre Store - Unit Tests
"""

import sys
import unittest
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

from src.vitre_store.models import (
    StoreCatalog, StoreCategory, AppItem
)
from src.vitre_store.backend import PackageManagerService
from src.vitre_store.sidebar import StoreSidebar
from src.vitre_store.toolbar import StoreToolbar
from src.vitre_store.views.cards import AppGridCard, AppListRow, HeroBannerCard
from src.vitre_store.views.discover_view import DiscoverView
from src.vitre_store.views.category_view import CategoryView
from src.vitre_store.views.installed_view import InstalledView
from src.vitre_store.views.updates_view import UpdatesView
from src.vitre_store.views.detail_view import AppDetailView
from src.vitre_store.window import StoreContentWidget, VitreStoreWindow, create_store_widget


class TestVitreStore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.catalog = StoreCatalog()
        self.backend = PackageManagerService(self.catalog)

    def test_catalog_query_and_search(self):
        """Tests catalog retrieval, category grouping, and search indices."""
        all_apps = self.catalog.get_all_apps()
        self.assertGreater(len(all_apps), 5)

        # Category filter
        dev_apps = self.catalog.get_by_category(StoreCategory.DEVELOPMENT)
        self.assertTrue(any(a.id == "code" for a in dev_apps))

        # Featured and Trending
        featured = self.catalog.get_featured_apps()
        self.assertTrue(len(featured) > 0)

        # Search
        results = self.catalog.search_apps("blender")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, "blender")

        results_code = self.catalog.search_apps("code")
        self.assertTrue(any(a.id == "code" for a in results_code))

    def test_package_manager_service(self):
        """Tests asynchronous installation, update, and removal execution."""
        import time
        app = self.catalog.get_app("blender")
        self.assertIsNotNone(app)
        self.assertFalse(app.is_installed)

        # Install
        ok = self.backend.install_app("blender")
        self.assertTrue(ok)

        # Wait for simulated thread to complete with event loop processing
        start_t = time.time()
        while self.backend.is_busy("blender") and (time.time() - start_t < 3.0):
            self.app.processEvents()
            time.sleep(0.02)
        self.app.processEvents()

        self.assertTrue(app.is_installed)

        # Uninstall
        ok = self.backend.uninstall_app("blender")
        self.assertTrue(ok)
        start_t = time.time()
        while self.backend.is_busy("blender") and (time.time() - start_t < 3.0):
            self.app.processEvents()
            time.sleep(0.02)
        self.app.processEvents()

        self.assertFalse(app.is_installed)

    def test_store_views_instantiation(self):
        """Tests view components, detail page, and cards."""
        sidebar = StoreSidebar(self.catalog)
        self.assertIsNotNone(sidebar)

        toolbar = StoreToolbar()
        self.assertIsNotNone(toolbar)

        discover = DiscoverView(self.catalog)
        self.assertIsNotNone(discover)

        cat_view = CategoryView()
        cat_view.set_apps(self.catalog.get_all_apps())
        self.assertIsNotNone(cat_view)

        inst_view = InstalledView(self.catalog)
        self.assertIsNotNone(inst_view)

        upd_view = UpdatesView(self.catalog)
        self.assertIsNotNone(upd_view)

        detail_view = AppDetailView()
        app = self.catalog.get_app("code")
        detail_view.set_app(app)
        self.assertEqual(detail_view._app, app)

    def test_embedded_store_widget_and_window(self):
        """Tests embedded StoreContentWidget and standalone VitreStoreWindow."""
        widget = create_store_widget(start_category=StoreCategory.DEVELOPMENT)
        self.assertIsInstance(widget, StoreContentWidget)
        self.assertEqual(widget.sidebar._current_category, StoreCategory.DEVELOPMENT)

        # Navigate to detail
        app = widget.catalog.get_app("code")
        widget._navigate_to_detail(app)
        self.assertEqual(widget.stack.currentIndex(), 4)
        self.assertTrue(widget._history_index > 0)

        # Go back
        widget.go_back()
        self.assertEqual(widget.stack.currentIndex(), 1)

        # Live theme adaptability
        class MockTheme:
            mode = "light"
            accent = "#0284c7"
            text = "#0f172a"
        
        widget.update_theme(MockTheme())

        # Standalone window
        win = VitreStoreWindow(start_app_id="blender")
        self.assertIsNotNone(win)
        self.assertTrue("Store" in win.windowTitle() or "Vitre" in win.windowTitle())

    def test_search_header_and_responsive_grid(self):
        """Tests pinned search header, transparency, and responsive fixed-spacing grid."""
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
        widget = create_store_widget()
        widget.resize(1080, 680)
        widget.show()
        self.app.processEvents()

        # 1. Verify pinned top search headers exist
        self.assertTrue(hasattr(widget.view_discover, "search_header"))
        self.assertTrue(hasattr(widget.view_category, "search_header"))
        self.assertFalse(widget.view_discover.search_header.search_input.isReadOnly())

        # 2. Test search trigger from Discover View
        widget.view_discover.search_header.setText("Code")
        self.app.processEvents()
        self.assertEqual(widget.stack.currentIndex(), 1)
        self.assertGreater(len(widget.view_category._cards), 0)

        # 3. Test responsive grid fixed spacing
        widget.resize(900, 600)
        self.app.processEvents()
        widget.stack.setCurrentIndex(0)
        widget.view_discover._relayout_grids()
        card_w_900 = widget.view_discover._trending_cards[0].width()
        cols_900 = widget.view_discover._trending_grid.columnCount()

        widget.resize(1400, 600)
        self.app.processEvents()
        widget.view_discover._relayout_grids()
        card_w_1400 = widget.view_discover._trending_cards[0].width()
        cols_1400 = widget.view_discover._trending_grid.columnCount()

        self.assertGreaterEqual(cols_1400, cols_900)
        self.assertEqual(widget.view_discover._trending_grid.spacing(), 14)

        # 4. Test transparency
        self.assertFalse(widget.view_discover.scroll_area.viewport().autoFillBackground())
        self.assertFalse(widget.view_category.scroll_area.viewport().autoFillBackground())
        self.assertFalse(widget.view_detail.viewport().autoFillBackground())

        # 5. Test icons
        for cat in StoreCategory:
            pm = SvgIconHelper.pixmap(cat.icon_name, "#38bdf8", 24)
            self.assertFalse(pm.isNull(), f"Missing icon for {cat}")


if __name__ == "__main__":
    unittest.main()

