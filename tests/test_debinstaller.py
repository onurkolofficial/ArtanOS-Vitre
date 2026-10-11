# -*- coding: utf-8 -*-
"""
Tests for vitre-debinstaller - Models, Extractor, Worker, and UI Components.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Run Qt offscreen for headless testing
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication

from src.vitre_debinstaller.models import DebPackage, DebStatus
from src.vitre_debinstaller.extractor import DebExtractor
from src.vitre_debinstaller.installer import InstallWorker
from src.vitre_debinstaller.widgets.drop_zone import DebDropZone
from src.vitre_debinstaller.widgets.package_view import PackageDetailsWidget
from src.vitre_debinstaller.window import DebInstallerWindow
from src.vitre_files.operations import FileOperations


class TestDebModels(unittest.TestCase):
    def test_format_bytes(self):
        self.assertEqual(DebPackage.format_bytes(500), "500 B")
        self.assertEqual(DebPackage.format_bytes(1024), "1.0 KB")
        self.assertEqual(DebPackage.format_bytes(1536), "1.5 KB")
        self.assertEqual(DebPackage.format_bytes(1048576), "1.0 MB")
        self.assertEqual(DebPackage.format_bytes(1073741824), "1.00 GB")

    def test_status_property(self):
        pkg = DebPackage(
            file_path=Path("dummy.deb"),
            file_size_bytes=512000,
            package_name="test-app",
            version="2.0.0",
            architecture="amd64",
            maintainer="Test Dev <dev@example.com>",
            short_description="Test Application",
            installed_size_bytes=2048 * 1024,
        )

        # 1. Not installed
        self.assertEqual(DebExtractor.resolve_status(pkg.version, None), DebStatus.NOT_INSTALLED)

        # 2. Same version
        self.assertEqual(DebExtractor.resolve_status(pkg.version, "2.0.0"), DebStatus.INSTALLED_SAME)

        # 3. Update available (installed version is older)
        self.assertEqual(DebExtractor.resolve_status(pkg.version, "1.9.0"), DebStatus.INSTALLED_OLDER)

        # 4. Newer version installed on host
        self.assertEqual(DebExtractor.resolve_status(pkg.version, "2.1.0"), DebStatus.INSTALLED_NEWER)


class TestDebExtractor(unittest.TestCase):
    def setUp(self):
        self.real_deb = PROJECT_ROOT / "dist" / "vitre-calculator_1.0.0.202610-1_all.deb"

    def test_parse_real_deb(self):
        if not self.real_deb.exists():
            self.skipTest(f"Real deb not found at {self.real_deb}")

        pkg = DebExtractor.parse_deb(self.real_deb)
        self.assertEqual(pkg.package_name, "vitre-calculator")
        self.assertEqual(pkg.version, "1.0.0.202610-1")
        self.assertEqual(pkg.architecture, "all")
        self.assertIn("Artan", pkg.maintainer)
        self.assertIn("calculator", pkg.description.lower())
        self.assertGreater(pkg.installed_size_bytes, 0)
        self.assertGreater(pkg.file_size_bytes, 0)
        self.assertTrue(len(pkg.file_list) > 0)
        self.assertTrue(any("vitre-calculator" in f for f in pkg.file_list))

    def test_version_comparison(self):
        # Same
        self.assertEqual(DebExtractor.compare_versions("1.0.0", "1.0.0"), 0)
        self.assertEqual(DebExtractor.compare_versions("2.1-1", "2.1-1"), 0)

        # Older vs Newer
        self.assertEqual(DebExtractor.compare_versions("1.0.0", "1.0.1"), -1)
        self.assertEqual(DebExtractor.compare_versions("1.0.1", "1.0.0"), 1)
        self.assertEqual(DebExtractor.compare_versions("1.2.0-1", "1.2.0-2"), -1)

        # Epochs
        self.assertEqual(DebExtractor.compare_versions("1:1.0", "2.0"), 1)
        self.assertEqual(DebExtractor.compare_versions("1:1.0", "1:1.1"), -1)

        # Tildes (prereleases are older)
        self.assertEqual(DebExtractor.compare_versions("1.0~beta1", "1.0"), -1)
        self.assertEqual(DebExtractor.compare_versions("1.0", "1.0~beta1"), 1)

    def test_non_existent_file(self):
        with self.assertRaises(FileNotFoundError):
            DebExtractor.parse_deb(Path("non_existent_package_12345.deb"))

    def test_invalid_deb_magic(self):
        with tempfile.NamedTemporaryFile(suffix=".deb", delete=False) as tmp:
            tmp.write(b"NOT_A_VALID_DEB_ARCHIVE_HEADER")
            tmp_path = Path(tmp.name)

        try:
            with self.assertRaises(ValueError):
                DebExtractor.parse_deb(tmp_path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink()


class TestInstallWorker(unittest.TestCase):
    def setUp(self):
        self.pkg = DebPackage(
            file_path=Path("dummy.deb"),
            file_size_bytes=50000,
            package_name="vitre-test-pkg",
            version="1.0.0",
            architecture="amd64",
            maintainer="Artan Dev <dev@artanlinux.org>",
            short_description="Test Package",
            installed_size_bytes=1024 * 1024,
        )

    def test_worker_simulation_install(self):
        messages = []
        logs = []
        results = []

        worker = InstallWorker(self.pkg, action="install", is_simulation=True)
        worker.progress_signal.connect(lambda pct, msg: messages.append((pct, msg)))
        worker.log_signal.connect(logs.append)
        worker.finished_signal.connect(lambda s, m: results.append((s, m)))

        # Run synchronously via run() instead of starting OS thread
        worker.run()

        self.assertTrue(len(messages) > 0)
        self.assertTrue(len(logs) > 0)
        self.assertEqual(len(results), 1)
        success, final_msg = results[0]
        self.assertTrue(success)
        self.assertIn("vitre-test-pkg", final_msg)

    def test_worker_simulation_remove(self):
        results = []
        worker = InstallWorker(self.pkg, action="remove", is_simulation=True)
        worker.finished_signal.connect(lambda s, m: results.append((s, m)))

        worker.run()

        self.assertEqual(len(results), 1)
        success, final_msg = results[0]
        self.assertTrue(success)
        self.assertIn("vitre-test-pkg", final_msg)


class TestDebInstallerUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from src.vitre_shell.i18n import set_language
        set_language("en")
        cls.app = QApplication.instance()
        if not cls.app:
            cls.app = QApplication([])

    def test_drop_zone_widget(self):
        drop_zone = DebDropZone()
        self.assertIsNotNone(drop_zone)
        self.assertIsNotNone(drop_zone.browse_btn)

    def test_package_details_widget(self):
        widget = PackageDetailsWidget()
        pkg = DebPackage(
            file_path=Path("sample.deb"),
            file_size_bytes=1048576,
            package_name="demo-pkg",
            version="3.1.4",
            architecture="amd64",
            maintainer="Maintainer <dev@test.org>",
            short_description="Demo application package",
            installed_size_bytes=4096 * 1024,
            depends=["python3", "libc6 (>= 2.34)"],
            file_list=["/usr/bin/demo-pkg", "/usr/share/demo/icon.png"],
        )
        widget.set_package(pkg)
        self.assertEqual(widget.name_lbl.text(), "demo-pkg")
        self.assertIn("3.1.4", widget.version_pill.text())
        self.assertEqual(widget.primary_btn.text(), "Install Package")

    def test_window_loading_flow(self):
        real_deb = PROJECT_ROOT / "dist" / "vitre-calculator_1.0.0.202610-1_all.deb"
        if not real_deb.exists():
            self.skipTest("Calculator deb missing in dist/")

        win = DebInstallerWindow(initial_deb_path=real_deb)
        self.assertEqual(win.stack.currentIndex(), 1)
        self.assertEqual(win.current_package.package_name, "vitre-calculator")
        win.close()

    def test_content_widget_and_factory(self):
        from src.vitre_debinstaller.window import DebInstallerContentWidget, create_debinstaller_widget
        from unittest.mock import MagicMock

        widget = create_debinstaller_widget()
        self.assertIsInstance(widget, DebInstallerContentWidget)
        self.assertEqual(widget.stack.currentIndex(), 0)
        self.assertTrue(widget.btn_back_dropzone.isHidden())

        mock_container = MagicMock()
        widget.attach_to_container(mock_container)
        mock_container.set_title.assert_called_with("Package Installer")

        real_deb = PROJECT_ROOT / "dist" / "vitre-calculator_1.0.0.202610-1_all.deb"
        if real_deb.exists():
            widget.load_package(real_deb)
            self.assertEqual(widget.stack.currentIndex(), 1)
            self.assertFalse(widget.btn_back_dropzone.isHidden())
            self.assertIn("vitre-calculator", widget.current_package.package_name)
            mock_container.set_title.assert_called_with("vitre-calculator - Package Installer")

            widget._reset_to_drop_zone()
            self.assertEqual(widget.stack.currentIndex(), 0)
            self.assertTrue(widget.btn_back_dropzone.isHidden())
            mock_container.set_title.assert_called_with("Package Installer")

        widget.close()

    def test_qvitre_file_dialog_integration(self):
        from unittest.mock import patch
        from src.vitre_debinstaller.window import DebInstallerContentWidget

        widget = DebInstallerContentWidget()
        with patch("src.vitre_shell.qvitre.dialog.QVitreFileDialog.getOpenFileName", return_value=("/tmp/test.deb", "*.deb")) as mock_dlg:
            with patch.object(widget, "load_package") as mock_load:
                widget._on_browse_file()
                mock_dlg.assert_called_once()
                mock_load.assert_called_once()

        drop_zone = DebDropZone()
        selected_paths = []
        drop_zone.package_selected.connect(lambda p: selected_paths.append(p))
        with patch("src.vitre_shell.qvitre.dialog.QVitreFileDialog.getOpenFileName", return_value=("/tmp/sample.deb", "*.deb")) as mock_dlg:
            drop_zone._on_browse_clicked()
            mock_dlg.assert_called_once()
            self.assertEqual(len(selected_paths), 1)
            self.assertEqual(Path(selected_paths[0]), Path("/tmp/sample.deb"))

        widget.close()
        drop_zone.close()


class TestFileAssociation(unittest.TestCase):
    def test_deb_file_association(self):
        self.assertEqual(FileOperations.get_file_association("deb"), "vitre-debinstaller")
        self.assertEqual(FileOperations.get_file_association(".deb"), "vitre-debinstaller")
        self.assertEqual(FileOperations.get_file_association(Path("/home/artan/sample.deb")), "vitre-debinstaller")


class TestShellIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if not cls.app:
            cls.app = QApplication([])

    def test_open_embedded_debinstaller(self):
        from unittest.mock import MagicMock
        from src.vitre_shell.main import Desktop
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_debinstaller.window import DebInstallerContentWidget

        mock_bridge = MagicMock()
        theme = Theme(config)
        desktop = Desktop(mock_bridge, theme)

        try:
            res = desktop.open_embedded_app("vitre-debinstaller")
            self.assertTrue(res)
            self.assertIn("vitre-debinstaller", desktop.window_manager.windows)
            cont = desktop.window_manager.windows["vitre-debinstaller"]
            self.assertIsInstance(cont.content_widget, DebInstallerContentWidget)
        finally:
            desktop.close()


class TestDebInstallerI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if not cls.app:
            cls.app = QApplication([])

    def setUp(self):
        from src.vitre_shell.i18n import set_language
        set_language("tr")

    def tearDown(self):
        from src.vitre_shell.i18n import set_language
        set_language("tr")

    def test_all_57_keys_present_in_all_36_languages(self):
        from src.vitre_locales.catalogs import CATALOG
        from src.vitre_locales import available_languages
        import re

        root = PROJECT_ROOT / "src" / "vitre_debinstaller"
        deb_keys = set()
        for f in root.rglob("*.py"):
            c = f.read_text(encoding="utf-8")
            for m in re.finditer(r'_\(\s*\"([^\"]+)\"', c):
                deb_keys.add(m.group(1))
            for m in re.finditer(r'_\(\s*\'([^\']+)\'', c):
                deb_keys.add(m.group(1))

        self.assertGreaterEqual(len(deb_keys), 57)
        self.assertIn("Choose Another Package", deb_keys)
        self.assertIn("Choose .deb File", deb_keys)
        self.assertIn("Package Installer", deb_keys)

        langs = available_languages()
        self.assertEqual(len(langs), 36)
        for code in langs:
            cat = CATALOG.get(code, {})
            missing = [k for k in deb_keys if k not in cat]
            self.assertEqual(missing, [], f"Language '{code}' missing keys: {missing}")

    def test_turkish_and_english_translations(self):
        from src.vitre_shell.i18n import _, set_language

        set_language("tr")
        self.assertEqual(_("Choose Another Package"), "Başka Bir Paket Seç")
        self.assertEqual(_("Choose .deb File"), ".deb Dosyası Seç")
        self.assertEqual(_("Package Installer"), "Paket Yükleyici")
        self.assertEqual(_("Install Package"), "Paketi Yükle")
        self.assertEqual(_("Remove Package"), "Paketi Kaldır")
        self.assertEqual(_("Reinstall"), "Yeniden Yükle")
        self.assertEqual(_("Drop a .deb package here"), "Buraya bir .deb paketi sürükleyip bırakın")
        self.assertEqual(_("{n} files").format(n=5), "5 dosya")

        set_language("en")
        self.assertEqual(_("Choose Another Package"), "Choose Another Package")
        self.assertEqual(_("Choose .deb File"), "Choose .deb File")
        self.assertEqual(_("Package Installer"), "Package Installer")
        self.assertEqual(_("Install Package"), "Install Package")
        self.assertEqual(_("Remove Package"), "Remove Package")
        self.assertEqual(_("Reinstall"), "Reinstall")
        self.assertEqual(_("Drop a .deb package here"), "Drop a .deb package here")
        self.assertEqual(_("{n} files").format(n=5), "5 files")

    def test_drop_zone_live_retranslation(self):
        from src.vitre_shell.i18n import set_language
        from src.vitre_debinstaller.widgets.drop_zone import DebDropZone

        set_language("tr")
        dz = DebDropZone()
        try:
            self.assertEqual(dz.title_lbl.text(), "Buraya bir .deb paketi sürükleyip bırakın")
            self.assertEqual(dz.browse_btn.text(), ".deb Dosyası Seç")

            set_language("en")
            dz.retranslate_ui()
            self.assertEqual(dz.title_lbl.text(), "Drop a .deb package here")
            self.assertEqual(dz.browse_btn.text(), "Choose .deb File")

            set_language("tr")
            dz.retranslate_ui()
            self.assertEqual(dz.title_lbl.text(), "Buraya bir .deb paketi sürükleyip bırakın")
            self.assertEqual(dz.browse_btn.text(), ".deb Dosyası Seç")
        finally:
            dz.close()

    def test_package_view_live_retranslation(self):
        from src.vitre_shell.i18n import set_language
        from src.vitre_debinstaller.widgets.package_view import PackageDetailsWidget

        set_language("tr")
        pv = PackageDetailsWidget()
        try:
            self.assertEqual(pv.remove_btn.text(), "Paketi Kaldır")
            self.assertEqual(pv.launch_btn.text(), "Uygulamayı Başlat")
            self.assertEqual(pv.done_btn.text(), "Bitti")
            self.assertEqual(pv.tabs.tabText(0), "Genel Bakış")
            self.assertEqual(pv.tabs.tabText(1), "Yüklü Dosyalar")
            self.assertEqual(pv.file_count_lbl.text(), "0 dosya")

            set_language("en")
            pv.retranslate_ui()
            self.assertEqual(pv.remove_btn.text(), "Remove Package")
            self.assertEqual(pv.launch_btn.text(), "Launch Application")
            self.assertEqual(pv.done_btn.text(), "Done")
            self.assertEqual(pv.tabs.tabText(0), "Overview")
            self.assertEqual(pv.tabs.tabText(1), "Installed Files")
            self.assertEqual(pv.file_count_lbl.text(), "0 files")
        finally:
            pv.close()

    def test_window_and_content_widget_live_subscription(self):
        from src.vitre_shell.i18n import set_language
        from src.vitre_debinstaller.window import VitreDebInstallerWindow, DebInstallerContentWidget

        set_language("tr")
        win = VitreDebInstallerWindow()
        try:
            self.assertIn("Paket Yükleyici", win.title_bar.title_lbl.text())
            self.assertEqual(win.content_widget.btn_back_dropzone.text(), "Başka Bir Paket Seç")
            self.assertEqual(win.content_widget.btn_open_file.text(), "Paket Aç...")

            # Change language to EN -> live subscription must automatically update UI
            set_language("en")
            self.assertIn("Package Installer", win.title_bar.title_lbl.text())
            self.assertEqual(win.content_widget.btn_back_dropzone.text(), "Choose Another Package")
            self.assertEqual(win.content_widget.btn_open_file.text(), "Open Package...")

            # Change language back to TR -> live subscription must automatically update UI
            set_language("tr")
            self.assertIn("Paket Yükleyici", win.title_bar.title_lbl.text())
            self.assertEqual(win.content_widget.btn_back_dropzone.text(), "Başka Bir Paket Seç")
            self.assertEqual(win.content_widget.btn_open_file.text(), "Paket Aç...")
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
