# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Package Installer Architecture Verification
Verifies the modular decoupled architecture:
- core/constants (Application metadata, geometric bounds, status enums)
- core/extractor (Debian ar/tar pure python extraction, RFC822 parser, version comparison)
- core/installer (InstallWorker simulation execution & signal lifecycle)
- data/models (DebPackage serialization, deserialization, formatting)
- data/storage (DebInstallerStorage atomic persistence, recent items, subscriptions)
- controllers/deb_controller (Orchestration, event forwarding, package lifecycle)
"""

import os
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_debinstaller.core import (
    APP_ID, APP_TITLE, APP_VERSION,
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT,
    DebStatus, InstallAction, DEFAULT_CONFIG,
    DebExtractor, InstallWorker
)
from src.vitre_debinstaller.data import (
    DebPackage, DebInstallerStorage
)
from src.vitre_debinstaller.controllers import DebInstallerController


def create_mock_deb(dest_path: Path, pkg_name="mock-pkg", version="1.2.3") -> Path:
    """Helper creating a minimal valid Debian package archive in pure Python."""
    # 1. Create control.tar.gz
    ctrl_bio = io.BytesIO()
    control_content = (
        f"Package: {pkg_name}\n"
        f"Version: {version}\n"
        f"Architecture: amd64\n"
        f"Maintainer: Artan Team <info@artanos.org>\n"
        f"Installed-Size: 1024\n"
        f"Depends: libc6 (>= 2.34), libssl3\n"
        f"Section: utils\n"
        f"Priority: optional\n"
        f"Description: A mock test package\n"
        f" Extended multiline description\n"
        f" for Vitre DebInstaller architecture testing.\n"
    ).encode("utf-8")

    with tarfile.open(fileobj=ctrl_bio, mode="w:gz") as tf:
        ti = tarfile.TarInfo("control")
        ti.size = len(control_content)
        tf.addfile(ti, io.BytesIO(control_content))
    ctrl_bytes = ctrl_bio.getvalue()

    # 2. Create data.tar.gz
    data_bio = io.BytesIO()
    dummy_bin = b"#!/bin/sh\necho 'hello world'\n"
    with tarfile.open(fileobj=data_bio, mode="w:gz") as tf:
        ti_bin = tarfile.TarInfo("usr/bin/mock-app")
        ti_bin.size = len(dummy_bin)
        tf.addfile(ti_bin, io.BytesIO(dummy_bin))
        desktop_entry = b"[Desktop Entry]\nType=Application\nName=Mock App\nExec=mock-app\n"
        ti_desk = tarfile.TarInfo("usr/share/applications/mock-app.desktop")
        ti_desk.size = len(desktop_entry)
        tf.addfile(ti_desk, io.BytesIO(desktop_entry))
    data_bytes = data_bio.getvalue()

    # 3. Assemble Debian ar format
    # Magic header: !<arch>\n (8 bytes)
    # File format: 16 char name, 12 char mtime, 6 char uid, 6 char gid, 8 char mode, 10 char size, 2 char `\n
    def build_ar_header(name: str, size: int) -> bytes:
        fname = name.ljust(16)[:16]
        mtime = "0".ljust(12)
        uid = "0".ljust(6)
        gid = "0".ljust(6)
        mode = "100644".ljust(8)
        size_str = str(size).ljust(10)
        return (fname + mtime + uid + gid + mode + size_str + "`\n").encode("ascii")

    debian_binary = b"2.0\n"
    out = bytearray()
    out.extend(b"!<arch>\n")

    # Member 1: debian-binary
    out.extend(build_ar_header("debian-binary", len(debian_binary)))
    out.extend(debian_binary)

    # Member 2: control.tar.gz
    out.extend(build_ar_header("control.tar.gz", len(ctrl_bytes)))
    out.extend(ctrl_bytes)
    if len(ctrl_bytes) % 2 != 0:
        out.extend(b"\n")

    # Member 3: data.tar.gz
    out.extend(build_ar_header("data.tar.gz", len(data_bytes)))
    out.extend(data_bytes)
    if len(data_bytes) % 2 != 0:
        out.extend(b"\n")

    dest_path.write_bytes(bytes(out))
    return dest_path


class TestDebInstallerCore(unittest.TestCase):
    """Verifies core constants, Debian package parser, and install worker."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.deb_path = Path(self.temp_dir.name) / "test-pkg_1.2.3_amd64.deb"
        create_mock_deb(self.deb_path, pkg_name="test-pkg", version="1.2.3")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_constants_and_enums(self):
        self.assertEqual(APP_ID, "vitre-debinstaller")
        self.assertIn("Paket", APP_TITLE)
        self.assertEqual(APP_VERSION, "1.0.0.202611")
        self.assertGreater(DEFAULT_WIDTH, MIN_WIDTH)
        self.assertGreater(DEFAULT_HEIGHT, MIN_HEIGHT)

        self.assertEqual(DebStatus.NOT_INSTALLED.value, "not_installed")
        self.assertEqual(DebStatus.INSTALLED_SAME.value, "installed_same")
        self.assertEqual(DebStatus.INSTALLED_OLDER.value, "installed_older")
        self.assertEqual(DebStatus.INSTALLED_NEWER.value, "installed_newer")

        self.assertEqual(InstallAction.INSTALL, "install")
        self.assertEqual(InstallAction.REINSTALL, "reinstall")
        self.assertEqual(InstallAction.REMOVE, "remove")

        self.assertIn("simulate_mode", DEFAULT_CONFIG)
        self.assertIn("auto_close_on_success", DEFAULT_CONFIG)

    def test_extractor_pure_python_parsing(self):
        pkg = DebExtractor.parse_deb(self.deb_path)
        self.assertEqual(pkg.package_name, "test-pkg")
        self.assertEqual(pkg.version, "1.2.3")
        self.assertEqual(pkg.architecture, "amd64")
        self.assertIn("libc6 (>= 2.34)", pkg.depends)
        self.assertIn("libssl3", pkg.depends)
        self.assertIn("A mock test package", pkg.short_description)
        self.assertIsNotNone(pkg.desktop_entry)
        self.assertIn("mock-app.desktop", pkg.desktop_entry)
        self.assertTrue(any("usr/bin/mock-app" in f for f in pkg.file_list))

    def test_version_comparison(self):
        # 1.3 > 1.2
        self.assertEqual(DebExtractor.compare_versions("1.3", "1.2"), 1)
        # 1.0 < 2.0
        self.assertEqual(DebExtractor.compare_versions("1.0", "2.0"), -1)
        # equal
        self.assertEqual(DebExtractor.compare_versions("1.2.3-1", "1.2.3-1"), 0)
        # epoch comparison 1:1.0 > 2.0
        self.assertEqual(DebExtractor.compare_versions("1:1.0", "2.0"), 1)

    def test_install_worker_simulation(self):
        pkg = DebExtractor.parse_deb(self.deb_path)
        worker = InstallWorker(pkg, action=InstallAction.INSTALL, simulate=True)

        events = []
        worker.started_signal.connect(lambda: events.append("started"))
        worker.progress_signal.connect(lambda pct, msg: events.append(f"progress:{pct}"))
        worker.finished_signal.connect(lambda ok, msg: events.append(f"finished:{ok}"))

        worker.run()

        self.assertIn("started", events)
        self.assertIn("progress:100", events)
        self.assertIn("finished:True", events)


class TestDebInstallerData(unittest.TestCase):
    """Verifies data model serialization and atomic preference storage."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_path = Path(self.temp_dir.name) / "test_debinstaller.json"
        self.storage = DebInstallerStorage(config_path=self.config_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_deb_package_formatting_and_dict(self):
        pkg = DebPackage(
            file_path=Path("/tmp/example.deb"),
            file_size_bytes=2048 * 1024,
            package_name="example",
            version="2.0.0",
            installed_size_bytes=10 * 1024 * 1024,
            short_description="Short summary",
            depends=["liba", "libb"]
        )
        self.assertEqual(pkg.formatted_file_size, "2.0 MB")
        self.assertEqual(pkg.formatted_installed_size, "10.0 MB")

        data = pkg.to_dict()
        self.assertEqual(data["package_name"], "example")
        self.assertEqual(data["version"], "2.0.0")

        reconstructed = DebPackage.from_dict(data)
        self.assertEqual(reconstructed.package_name, pkg.package_name)
        self.assertEqual(reconstructed.file_size_bytes, pkg.file_size_bytes)
        self.assertEqual(reconstructed.depends, pkg.depends)

    def test_storage_atomic_persistence(self):
        self.storage.set("simulate_mode", True)
        self.storage.set("auto_close_on_success", True)

        self.assertTrue(self.config_path.exists())

        # Load fresh storage instance from disk
        storage2 = DebInstallerStorage(config_path=self.config_path)
        self.assertTrue(storage2.get("simulate_mode"))
        self.assertTrue(storage2.get("auto_close_on_success"))

    def test_storage_recent_packages(self):
        pkg_file = Path(self.temp_dir.name) / "test.deb"
        pkg_file.write_text("dummy")

        self.storage.add_recent_package(pkg_file)
        recent = self.storage.get("recent_packages")
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0], str(pkg_file.resolve()))

        # Clear
        self.storage.clear_recent_packages()
        self.assertEqual(len(self.storage.get("recent_packages")), 0)

    def test_storage_subscriber(self):
        notified = []
        def listener(k, v):
            notified.append((k, v))

        self.storage.subscribe(listener)
        self.storage.set("confirm_removal", False)
        self.assertEqual(len(notified), 1)
        self.assertEqual(notified[0], ("confirm_removal", False))

        self.storage.unsubscribe(listener)
        self.storage.set("confirm_removal", True)
        self.assertEqual(len(notified), 1)


class TestDebInstallerController(unittest.TestCase):
    """Verifies controller state handling, parsing, and worker binding."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.deb_path = Path(self.temp_dir.name) / "controller-test_0.1.0_all.deb"
        create_mock_deb(self.deb_path, pkg_name="controller-test", version="0.1.0")

        self.config_path = Path(self.temp_dir.name) / "ctrl_config.json"
        self.storage = DebInstallerStorage(config_path=self.config_path)
        self.controller = DebInstallerController(storage=self.storage)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_controller_load_package_success(self):
        loaded_events = []
        self.controller.package_loaded.connect(lambda pkg: loaded_events.append(pkg))

        pkg = self.controller.load_package(self.deb_path)
        self.assertIsNotNone(pkg)
        self.assertEqual(len(loaded_events), 1)
        self.assertEqual(self.controller.current_package.package_name, "controller-test")

    def test_controller_load_package_not_found(self):
        error_events = []
        self.controller.error_occurred.connect(lambda err: error_events.append(err))

        res = self.controller.load_package("/path/to/non_existent.deb")
        self.assertIsNone(res)
        self.assertEqual(len(error_events), 1)

    def test_controller_clear_package(self):
        self.controller.load_package(self.deb_path)
        self.assertIsNotNone(self.controller.current_package)

        cleared_events = []
        self.controller.package_cleared.connect(lambda: cleared_events.append(True))
        self.controller.clear_package()

        self.assertIsNone(self.controller.current_package)
        self.assertEqual(len(cleared_events), 1)

    def test_controller_start_install_simulation(self):
        self.controller.load_package(self.deb_path)

        finished_events = []
        self.controller.operation_finished.connect(lambda ok, msg: finished_events.append((ok, msg)))

        # Run simulated install synchronously for test
        ok = self.controller.start_install(simulate_override=True)
        self.assertTrue(ok)

        # Wait for thread to finish
        if self.controller._current_worker:
            self.controller._current_worker.wait(2000)
        QApplication.processEvents()

        self.assertEqual(len(finished_events), 1)
        self.assertTrue(finished_events[0][0])
        self.assertEqual(self.controller.current_package.status, DebStatus.INSTALLED_SAME)


if __name__ == "__main__":
    unittest.main()
