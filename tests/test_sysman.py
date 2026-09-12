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

    def test_container_integration(self):
        """Verify embedding SysmanContentWidget inside VitreWindowContainer."""
        dummy_parent = QWidget()
        container = VitreWindowContainer("vitra-sysman", "Sistem Yöneticisi", "cpu", dummy_parent)
        content = create_sysman_widget()
        container.set_content_widget(content)

        self.assertEqual(container.app_id, "vitra-sysman")
        self.assertEqual(container.title, "Sistem Yöneticisi")
        self.assertIsNotNone(container.content_widget)

        content.collector.stop()


if __name__ == "__main__":
    unittest.main()
