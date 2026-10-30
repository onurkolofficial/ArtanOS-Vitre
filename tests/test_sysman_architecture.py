# -*- coding: utf-8 -*-
"""
Test Suite: Vitre System Manager Architecture & Component Migration Verification.
Verifies that:
- VitreMetricGraph and VitreSparkline controls conform to Vitre UI element architecture
- VitreSysmanWindow inherits directly from VitreWindow with VitreHeaderBar action integration
- SysmanContentWidget and child views use native Vitre UI controls:
  - ApplicationsView (VitreSearchInput, VitreBadge, VitreButton, VitreTableWidget)
  - ProcessesView (VitreSearchInput, VitreBadge, VitreButton, VitreTableWidget)
  - ServicesView (VitreSearchInput, VitreButton, VitreTableWidget)
  - StartupView (VitreSearchInput, VitreButton, VitreTableWidget)
  - SystemPerformanceView (VitreCard, VitreMetricGraph)
- Embedded shell compatibility factory (create_sysman_widget) functions properly
- Category selection switches stacked views seamlessly
- Telemetry data updates live titlebar CPU/RAM badges
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    VitreMetricGraph, VitreSparkline, VitreWindow, VitreHeaderBar,
    VitreSearchInput, VitreBadge, VitreButton, VitreTableWidget, VitreCard,
    VitreDialog
)
from src.vitre_sysman import (
    VitreSysmanApp, VitreSysmanWindow, SysmanContentWidget, create_sysman_widget
)
from src.vitre_sysman.views.apps_view import ApplicationsView
from src.vitre_sysman.views.processes_view import ProcessesView
from src.vitre_sysman.views.services_view import ServicesView
from src.vitre_sysman.views.startup_view import StartupView
from src.vitre_sysman.views.system_view import SystemPerformanceView
from src.vitre_sysman.views.settings_view import SysmanSettingsView
from src.vitre_sysman.layouts.sidebar import SysmanSidebar
from src.vitre_sysman.dialogs import SysmanConfirmDialog, SysmanAboutDialog


class TestVitreSysmanArchitecture(unittest.TestCase):
    """Verifies that vitre_sysman is fully migrated to modern Vitre UI architecture."""

    def test_metric_graph_control(self):
        """Verifies VitreMetricGraph and VitreSparkline control functionality."""
        graph = VitreMetricGraph(max_points=30, accent_color="#38bdf8", id="test_cpu_graph")
        self.assertEqual(graph.id, "test_cpu_graph")
        self.assertEqual(VitreMetricGraph.getId("test_cpu_graph"), graph)
        self.assertEqual(graph.max_points, 30)

        # Push values and check peak tracking
        graph.push_value(25.0)
        self.assertEqual(graph.current_value, 25.0)
        self.assertEqual(graph.peak_value, 25.0)

        graph.push_value(88.5)
        self.assertEqual(graph.current_value, 88.5)
        self.assertEqual(graph.peak_value, 88.5)

        graph.push_value(12.0)
        self.assertEqual(graph.current_value, 12.0)
        self.assertEqual(graph.peak_value, 88.5)

        # Clear
        graph.clear()
        self.assertEqual(graph.current_value, 0.0)
        self.assertEqual(graph.peak_value, 0.0)

        # Verify alias
        self.assertIs(VitreSparkline, VitreMetricGraph)

    def test_sysman_window_scaffold(self):
        """Verifies VitreSysmanWindow inherits from VitreWindow and mounts VitreHeaderBar."""
        win = VitreSysmanWindow(start_collector=False)
        self.assertIsInstance(win, VitreWindow)
        self.assertIsInstance(win.header_bar, VitreHeaderBar)
        self.assertEqual(win.app_id, "vitre-sysman")
        self.assertIsInstance(win.content_widget, SysmanContentWidget)

        # Verify titlebar telemetry integration
        cw = win.content_widget
        self.assertIsInstance(cw._tb_cpu_pill, VitreBadge)
        self.assertIsInstance(cw._tb_ram_pill, VitreBadge)
        self.assertIsInstance(cw._tb_menu_btn, VitreButton)

        win.content_widget.cleanup()

    def test_views_use_vitre_ui_components(self):
        """Verifies that all child views use native Vitre UI controls."""
        win = VitreSysmanWindow(start_collector=False)
        cw = win.content_widget

        # 1. ApplicationsView
        apps_view = cw.view_apps
        self.assertIsInstance(apps_view, ApplicationsView)
        self.assertIsInstance(apps_view.search_input, VitreSearchInput)
        self.assertIsInstance(apps_view.count_badge, VitreBadge)
        self.assertIsInstance(apps_view.btn_end_task, VitreButton)
        self.assertIsInstance(apps_view.table, VitreTableWidget)

        # 2. ProcessesView
        procs_view = cw.view_processes
        self.assertIsInstance(procs_view, ProcessesView)
        self.assertIsInstance(procs_view.search_input, VitreSearchInput)
        self.assertIsInstance(procs_view.count_badge, VitreBadge)
        self.assertIsInstance(procs_view.btn_end_proc, VitreButton)
        self.assertIsInstance(procs_view.table, VitreTableWidget)

        # 3. ServicesView
        services_view = cw.view_services
        self.assertIsInstance(services_view, ServicesView)
        self.assertIsInstance(services_view.search_input, VitreSearchInput)
        self.assertIsInstance(services_view.btn_start, VitreButton)
        self.assertIsInstance(services_view.btn_stop, VitreButton)
        self.assertIsInstance(services_view.btn_restart, VitreButton)
        self.assertIsInstance(services_view.table, VitreTableWidget)

        # 4. StartupView
        startup_view = cw.view_startup
        self.assertIsInstance(startup_view, StartupView)
        self.assertIsInstance(startup_view.search_input, VitreSearchInput)
        self.assertIsInstance(startup_view.btn_enable, VitreButton)
        self.assertIsInstance(startup_view.btn_disable, VitreButton)
        self.assertIsInstance(startup_view.table, VitreTableWidget)

        # 5. SystemPerformanceView
        system_view = cw.view_system
        self.assertIsInstance(system_view, SystemPerformanceView)
        self.assertIsInstance(system_view.card_cpu, VitreCard)
        self.assertIsInstance(system_view.graph_cpu, VitreMetricGraph)
        self.assertIsInstance(system_view.card_ram, VitreCard)
        self.assertIsInstance(system_view.graph_ram, VitreMetricGraph)
        self.assertIsInstance(system_view.card_gpu, VitreCard)
        self.assertIsInstance(system_view.graph_gpu, VitreMetricGraph)
        self.assertIsInstance(system_view.card_disk, VitreCard)
        self.assertIsInstance(system_view.graph_disk, VitreMetricGraph)

        win.content_widget.cleanup()

    def test_tab_navigation(self):
        """Verifies switching tabs updates the stacked view."""
        cw = create_sysman_widget(start_collector=False)

        cw.set_active_tab("apps")
        self.assertEqual(cw.stack.currentIndex(), 0)
        self.assertEqual(cw.current_tab, "apps")

        cw.set_active_tab("processes")
        self.assertEqual(cw.stack.currentIndex(), 1)
        self.assertEqual(cw.current_tab, "processes")

        cw.set_active_tab("system")
        self.assertEqual(cw.stack.currentIndex(), 2)
        self.assertEqual(cw.current_tab, "system")

        cw.set_active_tab("services")
        self.assertEqual(cw.stack.currentIndex(), 3)
        self.assertEqual(cw.current_tab, "services")

        cw.set_active_tab("startup")
        self.assertEqual(cw.stack.currentIndex(), 4)
        self.assertEqual(cw.current_tab, "startup")

        cw.set_active_tab("settings")
        self.assertEqual(cw.stack.currentIndex(), 5)
        self.assertEqual(cw.current_tab, "settings")

        cw.cleanup()

    def test_settings_view_and_navigation(self):
        """Verifies inline SysmanSettingsView conforms to ARCHITECTURE.tr.md and toggles cleanly."""
        cw = create_sysman_widget(start_collector=False)
        self.assertIsInstance(cw.view_settings, SysmanSettingsView)

        # Start on apps
        cw.set_active_tab("apps")
        self.assertEqual(cw.current_tab, "apps")

        # Open settings
        cw.open_settings()
        self.assertEqual(cw.current_tab, "settings")
        self.assertEqual(cw.stack.currentWidget(), cw.view_settings)

        # Close settings returns to previous tab (apps)
        cw.close_settings()
        self.assertEqual(cw.current_tab, "apps")

        cw.cleanup()

    def test_sysman_dialogs(self):
        """Verifies SysmanConfirmDialog and SysmanAboutDialog architecture."""
        win = VitreSysmanWindow(start_collector=False)

        # Confirm Dialog
        confirm_dlg = SysmanConfirmDialog(
            title="Görevi Sonlandır",
            entity_name="Hesap Makinesi",
            message="Bu uygulamayı sonlandırmak istediğinizden emin misiniz?",
            action_text="Görevi Sonlandır",
            details="PID: 12345",
            danger=True,
            parent=win
        )
        self.assertIsInstance(confirm_dlg, VitreDialog)
        self.assertEqual(confirm_dlg.windowTitle(), "Görevi Sonlandır")
        self.assertEqual(confirm_dlg.entity_name, "Hesap Makinesi")
        self.assertEqual(confirm_dlg.details, "PID: 12345")
        self.assertEqual(confirm_dlg.message, "Bu uygulamayı sonlandırmak istediğinizden emin misiniz?")
        self.assertTrue(confirm_dlg.danger)
        confirm_dlg.close()

        # About Dialog
        about_dlg = SysmanAboutDialog(parent=win)
        self.assertIsInstance(about_dlg, VitreDialog)
        self.assertTrue(bool(about_dlg.windowTitle()))
        about_dlg.close()

        win.content_widget.cleanup()

    def test_metrics_updated_telemetry(self):
        """Verifies telemetry data stream updates titlebar badges and system cards."""
        win = VitreSysmanWindow(start_collector=False)
        cw = win.content_widget

        mock_data = {
            "cpu": {"percent": 42.5, "model": "Intel Core i7", "cores": 8, "threads": 16, "frequency": "3.2 GHz"},
            "ram": {"percent": 65.0, "used_gb": 10.4, "total_gb": 16.0, "avail_gb": 5.6, "swap_used_gb": 1.2},
            "gpu": {"percent": 30.0, "model": "Iris Xe Graphics", "driver": "i915", "vram_used_mb": 512},
            "disk": {"percent": 55.0, "mount": "/", "used_gb": 120.0, "total_gb": 220.0, "free_gb": 100.0, "fs_type": "ext4"},
        }

        cw._on_metrics_updated(mock_data)

        self.assertIn("42.5%", cw._tb_cpu_pill.text())
        self.assertIn("10.4/16.0 GB", cw._tb_ram_pill.text())
        self.assertEqual(cw.view_system.graph_cpu.current_value, 42.5)
        self.assertEqual(cw.view_system.graph_ram.current_value, 65.0)

        win.content_widget.cleanup()


if __name__ == "__main__":
    unittest.main()

