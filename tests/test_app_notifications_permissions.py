"""
Unit test suite for Vitre Settings:
- AppNotificationsView (per-app desktop notification toggles)
- AppPermissionsView (master-detail per-app permissions management)
- AppsView (detail page Bildirimler | İzinler navigation buttons and signal routing)
"""

import os
import sys
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
import src.vitre_locales as vl
from src.vitre_settings.window import SettingsWindow, SettingsContentWidget
from src.vitre_settings.views import (
    AppsView, AppNotificationsView, AppPermissionsView
)
from src.vitre_shell.core.config import config
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.services.notifications import notification_service


class TestAppNotificationsAndPermissions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        vl.set_language("tr")

    def setUp(self):
        self.app.processEvents()

    def test_app_notifications_view(self):
        view = AppNotificationsView()
        self.assertIsNotNone(view)
        self.assertGreater(len(view._app_rows), 0)

        # 1. Global toggle
        initial_global = config.get("notifications.enabled", True)
        view.sw_global.setChecked(not initial_global)
        self.assertEqual(config.get("notifications.enabled"), not initial_global)
        view.sw_global.setChecked(initial_global)
        self.assertEqual(config.get("notifications.enabled"), initial_global)

        # 2. Per-app toggle
        first_row = view._app_rows[0]
        app_id = view._get_clean_app_id(first_row.app)
        curr_state = first_row.is_enabled

        first_row.switch.setChecked(not curr_state)
        self.assertEqual(first_row.is_enabled, not curr_state)
        app_cfg = config.get("notifications.apps", {})
        self.assertEqual(app_cfg.get(app_id), not curr_state)

        # 3. Row click (clicking on application name / row area toggles the setting)
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QPointF, QEvent
        curr_state = first_row.is_enabled
        press_event = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(50, 20), QPointF(50, 20), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        first_row.mousePressEvent(press_event)
        self.assertEqual(first_row.is_enabled, not curr_state)
        first_row.mousePressEvent(press_event)
        self.assertEqual(first_row.is_enabled, curr_state)

        # 4. Filter and highlight
        view.highlight_or_filter_app(app_id)
        self.assertIn(app_id, view.search_input.text())

    def test_app_permissions_view_master_detail(self):
        view = AppPermissionsView()
        self.assertIsNotNone(view)
        self.assertEqual(view.stack.currentIndex(), 0)
        self.assertGreater(len(view._app_rows), 0)

        # Select first app
        target_app = view._app_rows[0].app
        target_id = target_app.get("id", "")
        self.assertTrue(view.open_app_by_id(target_id))
        self.assertEqual(view.stack.currentIndex(), 1)
        self.assertEqual(view.current_app["id"], target_id)

        clean_id = view._get_clean_app_id(target_app)

        # Check that hardware rows and system rows exist
        self.assertIn("camera", view._hardware_rows)
        self.assertIn("microphone", view._hardware_rows)
        self.assertIn("notifications", view._system_rows)
        self.assertIn("files", view._system_rows)

        # Toggle camera permission
        cam_row = view._hardware_rows["camera"]
        prev_cam = cam_row.is_checked
        cam_row.switch.setChecked(not prev_cam)
        self.assertEqual(config.get(f"permissions.apps.{clean_id}.camera"), not prev_cam)

        # Revert camera
        cam_row.switch.setChecked(prev_cam)

        # Return back to master list
        view._back_to_list()
        self.assertEqual(view.stack.currentIndex(), 0)

    def test_apps_view_detail_buttons_and_navigation(self):
        window = SettingsWindow(start_tab="apps")
        content = window.content_widget
        apps_view = content.view_apps

        all_apps = apps_manager.get_all_apps()
        self.assertGreater(len(all_apps), 0)
        sample_app = all_apps[0]
        sample_id = sample_app.get("id", "")

        # Open detail page
        opened = apps_view.open_app_by_id(sample_id)
        self.assertTrue(opened)
        self.assertEqual(apps_view.stack.currentIndex(), 1)

        # Verify buttons exist in detail view
        self.assertTrue(hasattr(apps_view, "btn_notif"))
        self.assertTrue(hasattr(apps_view, "btn_perm"))
        self.assertTrue(hasattr(apps_view, "btn_go_notif"))
        self.assertTrue(hasattr(apps_view, "btn_go_perm"))

        # Test direct navigation to notifications
        nav_notif_fired = []
        apps_view.navigate_to_notifications.connect(lambda aid: nav_notif_fired.append(aid))
        apps_view.btn_notif.click()
        self.assertEqual(nav_notif_fired, [sample_id])

        # Test direct navigation to permissions
        nav_perm_fired = []
        apps_view.navigate_to_permissions.connect(lambda aid: nav_perm_fired.append(aid))
        apps_view.btn_perm.click()
        self.assertEqual(nav_perm_fired, [sample_id])

        # Test window level delegation
        content.open_app_notifications(sample_id)
        self.assertEqual(content.current_tab, "app_notifications")
        self.assertEqual(content.stack.currentIndex(), content._TAB_INDEX["app_notifications"])

        content.open_app_permissions(sample_id)
        self.assertEqual(content.current_tab, "app_permissions")
        self.assertEqual(content.stack.currentIndex(), content._TAB_INDEX["app_permissions"])
        perm_view = content.view_app_permissions
        self.assertEqual(perm_view.stack.currentIndex(), 1)
        self.assertEqual(perm_view.current_app["id"], sample_id)

    def test_notification_service_app_suppression(self):
        # Configure app notifications disabled for vitre-mail
        app_cfg = dict(config.get("notifications.apps", {}))
        app_cfg["vitre-mail"] = False
        config.set("notifications.apps", app_cfg)

        initial_active = len(notification_service.active_notifications)
        # Send normal notification (urgency=1)
        nid = notification_service.notify(
            app_name="vitre-mail",
            summary="Yeni E-posta",
            body="Test",
            urgency=1
        )
        # Notification should be silenced/suppressed from active popups
        self.assertEqual(len(notification_service.active_notifications), initial_active)

        # Restore
        app_cfg["vitre-mail"] = True
        config.set("notifications.apps", app_cfg)


if __name__ == "__main__":
    unittest.main()
