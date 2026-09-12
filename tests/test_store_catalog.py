# -*- coding: utf-8 -*-
"""
Tests for Vitre Store catalog, Debian package specifications, and live detection.
"""

import os
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QLabel

import src.vitre_locales as vl
from src.vitre_locales import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_store.models import StoreCategory, StoreCatalog, AppItem
from src.vitre_store.views.detail_view import AppDetailView


class TestStoreCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.catalog = StoreCatalog()

    def test_catalog_size_and_categories(self):
        """Verify the catalog contains all 66 Debian applications distributed across categories."""
        all_apps = self.catalog.get_all_apps()
        self.assertEqual(len(all_apps), 66, f"Expected 66 apps, found {len(all_apps)}")

        dev_apps = self.catalog.get_by_category(StoreCategory.DEVELOPMENT)
        self.assertGreaterEqual(len(dev_apps), 10)

        gfx_apps = self.catalog.get_by_category(StoreCategory.GRAPHICS)
        self.assertGreaterEqual(len(gfx_apps), 10)

        prod_apps = self.catalog.get_by_category(StoreCategory.PRODUCTIVITY)
        self.assertGreaterEqual(len(prod_apps), 9)

        net_apps = self.catalog.get_by_category(StoreCategory.INTERNET)
        self.assertGreaterEqual(len(net_apps), 9)

        av_apps = self.catalog.get_by_category(StoreCategory.AUDIO_VIDEO)
        self.assertGreaterEqual(len(av_apps), 10)

        game_apps = self.catalog.get_by_category(StoreCategory.GAMING)
        self.assertGreaterEqual(len(game_apps), 8)

        util_apps = self.catalog.get_by_category(StoreCategory.UTILITIES)
        self.assertGreaterEqual(len(util_apps), 10)

    def test_all_apps_are_debian_packages(self):
        """Verify that every app is strictly a Debian APT (.deb) package with valid metadata."""
        for app in self.catalog.get_all_apps():
            self.assertEqual(
                app.package_type, "deb",
                f"App '{app.id}' has package_type '{app.package_type}', expected 'deb'"
            )
            self.assertEqual(
                app.source, "Debian APT (.deb)",
                f"App '{app.id}' has source '{app.source}', expected 'Debian APT (.deb)'"
            )
            self.assertTrue(len(app.package_name) > 0, f"App '{app.id}' has empty package_name")
            self.assertTrue(len(app.version) > 0, f"App '{app.id}' has empty version")
            self.assertTrue(len(app.developer) > 0, f"App '{app.id}' has empty developer")
            self.assertTrue(len(app.license) > 0, f"App '{app.id}' has empty license")
            self.assertTrue(len(app.size_str) > 0, f"App '{app.id}' has empty size_str")
            self.assertTrue(app.website.startswith("http"), f"App '{app.id}' invalid website: {app.website}")

    def test_all_app_icons_exist_in_svg_helper(self):
        """Verify that every application has an icon supported by SvgIconHelper."""
        valid_icons = set(SvgIconHelper.SVGS.keys()) | set(SvgIconHelper.ALIASES.keys())
        for app in self.catalog.get_all_apps():
            self.assertIn(
                app.icon, valid_icons,
                f"App '{app.id}' uses icon '{app.icon}' which does not exist in SvgIconHelper"
            )

    def test_showcase_flags(self):
        """Verify featured, trending, and editor's choice applications are configured."""
        featured = self.catalog.get_featured_apps()
        trending = self.catalog.get_trending_apps()
        editors = self.catalog.get_editors_choice()

        self.assertGreaterEqual(len(featured), 5, "Expected at least 5 featured apps")
        self.assertGreaterEqual(len(trending), 10, "Expected at least 10 trending apps")
        self.assertGreaterEqual(len(editors), 10, "Expected at least 10 editor's choice apps")

    def test_search_functionality(self):
        """Verify search finds apps by name, summary, developer, and package_name."""
        # By package name
        gimp_results = self.catalog.search_apps("gimp")
        self.assertTrue(any(a.id == "gimp" for a in gimp_results))

        # By application name
        vlc_results = self.catalog.search_apps("VLC")
        self.assertTrue(any(a.id == "vlc" for a in vlc_results))

        # By developer
        mozilla_results = self.catalog.search_apps("Mozilla")
        self.assertTrue(any(a.id == "firefox" for a in mozilla_results))

        # By category filter
        games_results = self.catalog.search_apps("Tux", category=StoreCategory.GAMING)
        self.assertTrue(any(a.id == "supertuxkart" for a in games_results))

    def test_detail_view_displays_debian_source(self):
        """Verify that AppDetailView displays the Source: Debian APT (.deb) row."""
        app = self.catalog.get_app("gimp")
        self.assertIsNotNone(app)

        # In English
        vl.set_language("en")
        view_en = AppDetailView(app)
        labels_en = [lbl.text() for lbl in view_en.findChildren(QLabel)]
        self.assertIn("Source:", labels_en)
        self.assertIn("Debian APT (.deb)", labels_en)

        # In Turkish
        vl.set_language("tr")
        view_tr = AppDetailView(app)
        labels_tr = [lbl.text() for lbl in view_tr.findChildren(QLabel)]
        self.assertIn("Kaynak:", labels_tr)
        self.assertIn("Debian APT (.deb)", labels_tr)

        # Revert
        vl.set_language("tr")


if __name__ == "__main__":
    unittest.main()
