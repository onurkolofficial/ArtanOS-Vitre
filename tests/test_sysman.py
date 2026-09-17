# -*- coding: utf-8 -*-
"""
Unit tests for Vitre System Manager (vitra-sysman):
- Metrics Collector (CPU, RAM, GPU, Disk, Processes, Applications, Services)
- Update interval settings (1s, 3s, 5s, 10s)
- Sidebar navigation and view switching
- Search filters across tabs
- Metric graph sparkline buffer
- VitreWindowContainer embedding
"""

import os
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import QSize

import src.vitre_locales as vl
from src.vitre_locales import _
from src.vitre_sysman.collector import SystemMetricsCollector
from src.vitre_sysman.window import SysmanContentWidget, create_sysman_widget
from src.vitre_sysman.widgets.sparkline import MetricGraphWidget
from src.vitre_shell.window_manager.container import VitreWindowContainer


class TestSystemManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.collector = SystemMetricsCollector(interval_sec=1.0)

    def tearDown(self):
        if self.collector and self.collector.isRunning():
            self.collector.stop()

    def test_collector_hardware_metrics(self):
        """Verify collector samples valid CPU, RAM, GPU, and Disk metrics."""
        hw = self.collector.sample_hardware_metrics()
        self.assertIn("cpu", hw)
        self.assertIn("ram", hw)
        self.assertIn("gpu", hw)
        self.assertIn("disk", hw)

        cpu = hw["cpu"]
        self.assertGreaterEqual(cpu["cores"], 1)
        self.assertGreaterEqual(cpu["percent"], 0.0)
        self.assertLessEqual(cpu["percent"], 100.0)

        ram = hw["ram"]
        self.assertGreater(ram["total_gb"], 0.0)
        self.assertGreaterEqual(ram["used_gb"], 0.0)
        self.assertGreaterEqual(ram["percent"], 0.0)

        gpu = hw["gpu"]
        self.assertTrue(len(gpu["model"]) > 0)
        self.assertTrue(len(gpu["driver"]) > 0)

        disk = hw["disk"]
        self.assertGreater(disk["total_gb"], 0.0)
        self.assertGreaterEqual(disk["percent"], 0.0)

    def test_collector_processes_and_apps(self):
        """Verify collector finds system processes and active applications."""
        procs = self.collector.sample_processes()
        self.assertGreater(len(procs), 0)
        first_proc = procs[0]
        self.assertIn("pid", first_proc)
        self.assertIn("name", first_proc)
        self.assertIn("mem_mb", first_proc)

        apps = self.collector._filter_active_applications(procs)
        self.assertIsInstance(apps, list)

    def test_collector_services(self):
        """Verify collector returns system services with status."""
        services = self.collector.sample_services()
        self.assertGreater(len(services), 0)
        s0 = services[0]
        self.assertIn("name", s0)
        self.assertIn("status", s0)
        self.assertIn("description", s0)

    def test_interval_change(self):
        """Verify that collector interval can be set to 1, 3, 5, 10 seconds."""
        for sec in [1.0, 3.0, 5.0, 10.0]:
            self.collector.set_interval(sec)
            self.assertEqual(self.collector.get_interval(), sec)

    def test_sparkline_rolling_buffer(self):
        """Verify MetricGraphWidget rolling history buffer respects max_points."""
        spark = MetricGraphWidget(max_points=20)
        for i in range(30):
            spark.push_value(float(i * 2))
        self.assertEqual(len(spark._history), 20)
        self.assertEqual(spark._current_val, 58.0)
        self.assertEqual(spark._peak_val, 58.0)

    def test_sysman_widget_and_sidebar_navigation(self):
        """Verify SysmanContentWidget instantiates and sidebar switches views."""
        widget = create_sysman_widget()
        self.assertIsNotNone(widget)

        # Default is Apps (index 0)
        self.assertEqual(widget.stack.currentIndex(), 0)

        # Switch to Processes (index 1)
        widget.sidebar.select_tab("processes")
        self.assertEqual(widget.stack.currentIndex(), 1)

        # Switch to System (index 2)
        widget.sidebar.select_tab("system")
        self.assertEqual(widget.stack.currentIndex(), 2)

        # Switch to Services (index 3)
        widget.sidebar.select_tab("services")
        self.assertEqual(widget.stack.currentIndex(), 3)

        # Switch back to Apps (index 0)
        widget.sidebar.select_tab("apps")
        self.assertEqual(widget.stack.currentIndex(), 0)

        widget.collector.stop()

    def test_sysman_search_filtering(self):
        """Verify search inputs filter applications and processes."""
        widget = create_sysman_widget()
        test_apps = [
            {"pid": 101, "name": "vitre-terminal", "mem_mb": 50, "cpu_percent": 1.2, "status": "Running", "icon": "terminal"},
            {"pid": 102, "name": "firefox", "mem_mb": 400, "cpu_percent": 3.4, "status": "Running", "icon": "globe"},
            {"pid": 103, "name": "vitre-store", "mem_mb": 120, "cpu_percent": 0.8, "status": "Running", "icon": "store"},
        ]
        widget.view_apps.set_applications(test_apps)
        self.assertEqual(widget.view_apps.table.rowCount(), 3)

        # Filter "terminal"
        widget.view_apps.search_input.setText("terminal")
        self.assertEqual(widget.view_apps.table.rowCount(), 1)

        # Clear filter
        widget.view_apps.search_input.setText("")
        self.assertEqual(widget.view_apps.table.rowCount(), 3)

        widget.collector.stop()

    def test_native_apps_visible_with_friendly_names(self):
        """Verify native embedded apps appear first with application names, OS rows keep process names."""
        self.collector.set_native_app_provider(lambda: [
            {"pid": 99999, "name": "Vitre Terminal", "app_id": "vitre-terminal", "icon": "terminal"},
            {"pid": 99999, "name": "Vitre Terminal", "app_id": "vitre-terminal", "icon": "terminal"},
        ])
        procs = [
            {"pid": 100, "name": "firefox", "user": "u", "cpu_percent": 1.0, "mem_mb": 10.0, "status": "Running"},
            {"pid": 101, "name": "vitre-terminal", "user": "u", "cpu_percent": 1.0, "mem_mb": 10.0, "status": "Running"},
        ]
        apps = self.collector._filter_active_applications(procs)
        self.assertEqual(apps[0]["name"], "Vitre Terminal")
        self.assertTrue(apps[0].get("native"))
        self.assertEqual(apps[0]["icon"], "terminal")
        self.assertEqual(sum(1 for a in apps if a["name"] == "Vitre Terminal"), 1)
        self.assertTrue(any(a["name"] == "firefox" and not a.get("native") for a in apps))
        self.assertFalse(any(a["name"] == "vitre-terminal" and not a.get("native") for a in apps))

    def test_kill_process_refuses_own_pid_and_refreshes_instantly(self):
        """Verify suicide kill is refused and refresh_now emits synchronously."""
        self.assertFalse(self.collector.kill_process(os.getpid()))
        self.assertFalse(self.collector.kill_process(-5))
        received = {}
        self.collector.processes_updated.connect(lambda p: received.setdefault("procs", p))
        self.collector.applications_updated.connect(lambda a: received.setdefault("apps", a))
        self.collector.refresh_now()
        self.assertIn("procs", received)
        self.assertIn("apps", received)

    def test_native_provider_finds_desktop_window_manager(self):
        """Verify provider works in `make preview` topology (desktop exposes window_manager)."""
        from src.vitre_sysman.window import SysmanContentWidget

        class FakeContainer:
            def __init__(self, app_id, title, icon):
                self.app_id = app_id
                self.title = title
                self.icon_name = icon

        class FakeWM:
            def __init__(self):
                self.containers = [FakeContainer("vitre-files", "Dosyalar", "folder")]

        desktop = QWidget()
        desktop.window_manager = FakeWM()
        widget = SysmanContentWidget(theme=None)
        widget.setParent(desktop)

        try:
            entries = widget._native_apps_provider()
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["app_id"], "vitre-files")
            self.assertEqual(entries[0]["icon"], "folder")
        finally:
            widget.collector.stop()
            widget.cleanup()

    def test_container_integration(self):
        """Verify embedding SysmanContentWidget inside VitreWindowContainer."""
        dummy_parent = QWidget()
        container = VitreWindowContainer("vitre-sysman", "Sistem Yöneticisi", "sysman", dummy_parent)
        content = create_sysman_widget()
        container.set_content_widget(content)

        self.assertEqual(container.app_id, "vitre-sysman")
        self.assertEqual(container.title, "Sistem Yöneticisi")
        self.assertIsNotNone(container.content_widget)
        content.collector.stop()

    def test_desktop_execs_and_autostart(self):
        """Verify collector samples autostart entries and desktop execs."""
        import tempfile
        from pathlib import Path
        from src.vitre_sysman.autostart import USER_DIR_ENV

        with tempfile.TemporaryDirectory() as tmp_dir:
            test_desktop = Path(tmp_dir) / "test_app.desktop"
            test_desktop.write_text(
                "[Desktop Entry]\nType=Application\nName=Test App\nExec=/usr/bin/test-app\nComment=Test description\nHidden=false\n",
                encoding="utf-8"
            )
            old_env = os.environ.get(USER_DIR_ENV)
            os.environ[USER_DIR_ENV] = tmp_dir
            try:
                entries = self.collector.sample_autostart()
                self.assertTrue(any(e["name"] == "Test App" and e["enabled"] is True for e in entries))

                # Test toggle disable
                ok = self.collector.set_autostart_enabled("test_app.desktop", False)
                self.assertTrue(ok)
                entries_after = self.collector.sample_autostart()
                self.assertTrue(any(e["name"] == "Test App" and e["enabled"] is False for e in entries_after))
            finally:
                if old_env:
                    os.environ[USER_DIR_ENV] = old_env
                else:
                    os.environ.pop(USER_DIR_ENV, None)


if __name__ == "__main__":
    unittest.main()
