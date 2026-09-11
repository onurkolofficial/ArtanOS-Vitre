import unittest
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QFrame, QHBoxLayout
from PySide6.QtCore import Qt, QPoint, QRect, QSize, QEvent
from PySide6.QtGui import QHelpEvent, QPalette
from src.vitre_shell.theme import Theme
from src.vitre_shell.qvitre.tooltip import (
    QVitreToolTip, VitreToolTipManager, VitreToolTipFilter,
    detect_panel_placement, calculate_tooltip_geometry,
    install_vitre_tooltip_filter
)

class TestVitreTooltips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        install_vitre_tooltip_filter(cls.app)

    def tearDown(self):
        VitreToolTipManager.hide_tooltip(immediate=True)

    def test_detect_panel_placement_top_panel(self):
        """Top panel widgets must be detected with orientation 'top'."""
        top_panel = QFrame()
        top_panel.setObjectName("topPanel")
        top_panel.setGeometry(0, 0, 1920, 44)

        clock_btn = QPushButton("12:00", top_panel)
        clock_btn.setObjectName("clockWidget")
        clock_btn.setGeometry(900, 4, 120, 36)

        is_panel, orientation = detect_panel_placement(clock_btn)
        self.assertTrue(is_panel)
        self.assertEqual(orientation, "top")

    def test_detect_panel_placement_bottom_panel_and_dock(self):
        """Bottom panel and dock widgets must be detected with orientation 'bottom'."""
        screen = QApplication.primaryScreen()
        s_geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        bottom_panel = QFrame()
        bottom_panel.setObjectName("singleBottomPanel")
        bottom_panel.setGeometry(0, s_geo.bottom() - 50, s_geo.width(), 50)

        app_btn = QPushButton(bottom_panel)
        app_btn.setObjectName("dockAppBtn")
        app_btn.setGeometry(500, 5, 40, 40)

        is_panel, orientation = detect_panel_placement(app_btn)
        self.assertTrue(is_panel)
        self.assertEqual(orientation, "bottom")

        # Also test floating dock
        dock = QFrame()
        dock.setObjectName("bottomDock")
        dock.setGeometry(700, 1020, 520, 56)
        dock_btn = QPushButton(dock)
        dock_btn.setObjectName("dockAppBtn")

        is_panel_dock, orient_dock = detect_panel_placement(dock_btn)
        self.assertTrue(is_panel_dock)
        self.assertEqual(orient_dock, "bottom")

    def test_detect_panel_placement_normal_widget(self):
        """Normal window widgets must not be classified as panel widgets."""
        win = QWidget()
        win.setObjectName("someRegularWindow")
        win.setGeometry(100, 100, 600, 400)
        btn = QPushButton("Save", win)
        btn.setGeometry(20, 20, 80, 30)

        is_panel, orientation = detect_panel_placement(btn)
        self.assertFalse(is_panel)
        self.assertEqual(orientation, "cursor")

    def test_calculate_tooltip_geometry_anchoring_and_centering(self):
        """Panel tooltips must be strictly horizontally centered and have floating separation."""
        # 1. Top panel button
        top_panel = QFrame()
        top_panel.setObjectName("topPanel")
        top_panel.setGeometry(0, 0, 1920, 44)
        top_panel.show()

        clock_btn = QPushButton("12:00", top_panel)
        clock_btn.setObjectName("clockWidget")
        clock_btn.setGeometry(900, 4, 120, 36)
        clock_btn.show()

        tip_size = QSize(100, 34)
        target_pos, start_pos, orient = calculate_tooltip_geometry(clock_btn, tip_size)
        self.assertEqual(orient, "top")

        btn_gpos = clock_btn.mapToGlobal(QPoint(0, 0))
        # Floating gap: exactly 12px below button
        self.assertEqual(target_pos.y(), btn_gpos.y() + clock_btn.height() + 12)
        # Start Y for slide animation must be above target Y (sliding down into place)
        self.assertLess(start_pos.y(), target_pos.y())
        # Precise horizontal centering
        tip_center_x = target_pos.x() + tip_size.width() / 2.0
        btn_center_x = btn_gpos.x() + clock_btn.width() / 2.0
        self.assertAlmostEqual(tip_center_x, btn_center_x, delta=1.0)

        # 2. Bottom panel / dock button
        screen = QApplication.primaryScreen()
        s_geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        bottom_panel = QFrame()
        bottom_panel.setObjectName("singleBottomPanel")
        bottom_panel.setGeometry(0, s_geo.bottom() - 50, s_geo.width(), 50)
        bottom_panel.show()

        app_btn = QPushButton(bottom_panel)
        app_btn.setObjectName("dockAppBtn")
        app_btn.setGeometry(600, 5, 42, 42)
        app_btn.show()

        b_target, b_start, b_orient = calculate_tooltip_geometry(app_btn, tip_size)
        self.assertEqual(b_orient, "bottom")

        b_btn_gpos = app_btn.mapToGlobal(QPoint(0, 0))
        # Floating gap: exactly 12px above button
        self.assertEqual(b_target.y(), b_btn_gpos.y() - tip_size.height() - 12)
        # Start Y for slide animation must be below target Y (sliding up into place)
        self.assertGreater(b_start.y(), b_target.y())
        # Precise horizontal centering
        b_tip_center_x = b_target.x() + tip_size.width() / 2.0
        b_btn_center_x = b_btn_gpos.x() + app_btn.width() / 2.0
        self.assertAlmostEqual(b_tip_center_x, b_btn_center_x, delta=1.0)

        top_panel.deleteLater()
        bottom_panel.deleteLater()

    def test_tooltip_modern_compact_dimensions(self):
        """Tooltip height must provide comfortable padding with base height strictly 38px."""
        tip = QVitreToolTip()
        sz = tip.calculate_size("Short")
        self.assertEqual(sz.height(), 38)
        self.assertGreaterEqual(sz.width(), 58)

        sz_multi = tip.calculate_size("Line 1\nLine 2")
        self.assertGreater(sz_multi.height(), 38)
        tip.deleteLater()

    def test_tooltip_switching_moves_position_immediately(self):
        """When switching between widgets, the tooltip must immediately relocate to the new position."""
        btn1 = QPushButton("Button 1")
        btn1.setToolTip("Tip One")
        btn1.setGeometry(100, 100, 80, 32)
        btn1.show()

        btn2 = QPushButton("Button 2")
        btn2.setToolTip("Tip Two")
        btn2.setGeometry(300, 100, 80, 32)
        btn2.show()

        flt = getattr(self.app, "_vitre_tooltip_filter")

        # 1. Trigger tooltip on btn1
        ev1 = QHelpEvent(QEvent.Type.ToolTip, QPoint(10, 10), btn1.mapToGlobal(QPoint(10, 10)))
        flt.eventFilter(btn1, ev1)
        tip = VitreToolTipManager.get_tooltip()
        self.assertTrue(tip.isVisible())
        self.assertEqual(tip._text, "Tip One")
        pos1 = tip.pos()

        # 2. Trigger tooltip on btn2 directly while tip1 is active
        ev2 = QHelpEvent(QEvent.Type.ToolTip, QPoint(10, 10), btn2.mapToGlobal(QPoint(10, 10)))
        flt.eventFilter(btn2, ev2)

        # Must have updated text AND position immediately (never stuck at pos1)
        self.assertTrue(tip.isVisible())
        self.assertEqual(tip._text, "Tip Two")
        self.assertNotEqual(tip.pos(), pos1)
        self.assertGreater(tip.pos().x(), pos1.x() + 100)

        btn1.deleteLater()
        btn2.deleteLater()

    def test_qvitre_tooltip_rendering_and_blur_toggle(self):
        """Tests that QVitreToolTip paints correctly in blur and solid modes without error."""
        tip = QVitreToolTip()
        tip.theme = Theme({"theme": {"mode": "dark", "blurEnabled": True}})
        tip._text = "Calendar & Clock"
        tip.resize(tip.calculate_size(tip._text))

        # Test paint with blur enabled
        tip.repaint()

        # Test paint with blur disabled
        tip.theme = Theme({"theme": {"mode": "light", "blurEnabled": False}})
        tip.repaint()

        # Test show and hide animations
        tip.show_tooltip("Quick Settings", QPoint(200, 200), QPoint(200, 196), immediate=True)
        self.assertTrue(tip.isVisible())
        self.assertEqual(tip.windowOpacity(), 1.0)
        self.assertEqual(tip._text, "Quick Settings")

        tip.hide_tooltip(immediate=True)
        self.assertFalse(tip.isVisible())
        tip.deleteLater()

    def test_event_filter_intercepts_tooltip_event(self):
        """Ensures QEvent.ToolTip is intercepted and handled by VitreToolTipManager."""
        btn = QPushButton("Hover Target")
        btn.setToolTip("Custom Tooltip Content")
        btn.setGeometry(100, 100, 120, 36)
        btn.show()

        # Create QHelpEvent / ToolTip event
        help_ev = QHelpEvent(QEvent.Type.ToolTip, QPoint(10, 10), btn.mapToGlobal(QPoint(10, 10)))
        flt = getattr(self.app, "_vitre_tooltip_filter", None)
        self.assertIsNotNone(flt)

        handled = flt.eventFilter(btn, help_ev)
        self.assertTrue(handled)
        self.assertTrue(VitreToolTipManager.is_visible())

        active_tip = VitreToolTipManager.get_tooltip()
        self.assertEqual(active_tip._text, "Custom Tooltip Content")

        # Test that mouse click event immediately dismisses tooltip
        click_ev = QEvent(QEvent.Type.MouseButtonPress)
        flt.eventFilter(btn, click_ev)
        self.assertFalse(VitreToolTipManager.is_visible())

        btn.deleteLater()

    def test_inner_child_anchor_resolution_and_centering(self):
        """Hovering on a child label/icon inside a panel button centers tooltip on the parent button."""
        top_panel = QFrame()
        top_panel.setObjectName("topPanel")
        top_panel.setGeometry(0, 0, 1920, 44)
        top_panel.show()

        status_pill = QFrame(top_panel)
        status_pill.setObjectName("statusPill")
        status_pill.setGeometry(800, 4, 140, 36)
        status_pill.setToolTip("Quick Settings")
        status_pill.show()

        from PySide6.QtWidgets import QLabel
        inner_icon = QLabel("icon", status_pill)
        inner_icon.setGeometry(10, 4, 24, 24)
        inner_icon.show()

        tip_size = QSize(100, 34)
        target_pos, start_pos, orient = calculate_tooltip_geometry(inner_icon, tip_size)
        self.assertEqual(orient, "top")

        # Must center on status_pill (width 140), NOT on inner_icon (width 24)
        pill_gpos = status_pill.mapToGlobal(QPoint(0, 0))
        pill_center_x = pill_gpos.x() + status_pill.width() / 2.0
        tip_center_x = target_pos.x() + tip_size.width() / 2.0
        self.assertAlmostEqual(tip_center_x, pill_center_x, delta=1.0)

        top_panel.deleteLater()

    def test_content_opacity_property_and_qpa_safety(self):
        """Tests that QVitreToolTip uses contentOpacity property instead of platform window opacity."""
        tip = QVitreToolTip()
        tip.contentOpacity = 0.5
        self.assertEqual(tip.contentOpacity, 0.5)
        self.assertEqual(tip.windowOpacity(), 0.5)

        tip.setWindowOpacity(0.8)
        self.assertAlmostEqual(tip.contentOpacity, 0.8, places=2)
        self.assertAlmostEqual(tip.windowOpacity(), 0.8, places=2)

        # When contentOpacity is 0, paintEvent returns cleanly without painting
        tip.contentOpacity = 0.0
        tip.repaint()
        tip.deleteLater()

    def test_unmapped_startup_dock_geometry_guard(self):
        """When the desktop launches and dock widgets are unmapped (0, 0), tooltip must stay in bottom area."""
        screen = QApplication.primaryScreen()
        s_geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        dock = QFrame()
        dock.setObjectName("bottomDock")
        dock_btn = QPushButton(dock)
        dock_btn.setObjectName("dockAppBtn")

        # Simulate unmapped widget with cursor at bottom dock position
        cpos = QPoint(s_geo.center().x(), s_geo.bottom() - 30)
        tip_size = QSize(80, 38)
        target_pos, start_pos, orient = calculate_tooltip_geometry(dock_btn, tip_size, cursor_pos=cpos)

        self.assertEqual(orient, "bottom")
        # Must strictly be in the bottom half of the screen, never flashing at y <= top + 65
        self.assertGreater(target_pos.y(), s_geo.center().y())

        dock.deleteLater()

    def test_enter_another_widget_dismisses_stuck_tooltip(self):
        """When the mouse enters another widget in files/windows, previous tooltip is immediately dismissed."""
        win = QWidget()
        win.setGeometry(100, 100, 400, 200)
        win.show()

        btn_a = QPushButton("Button A", win)
        btn_a.setToolTip("Tooltip A")
        btn_a.setGeometry(10, 10, 80, 30)
        btn_a.show()

        btn_b = QPushButton("Button B", win)
        btn_b.setGeometry(120, 10, 80, 30)
        btn_b.show()

        flt = getattr(self.app, "_vitre_tooltip_filter")

        # 1. Show tooltip for Button A
        ev_tip = QHelpEvent(QEvent.Type.ToolTip, QPoint(5, 5), btn_a.mapToGlobal(QPoint(5, 5)))
        flt.eventFilter(btn_a, ev_tip)
        self.assertTrue(VitreToolTipManager.is_visible())
        self.assertEqual(VitreToolTipManager.current_widget(), btn_a)

        # 2. Enter event on Button B
        ev_enter = QEvent(QEvent.Type.Enter)
        flt.eventFilter(btn_b, ev_enter)

        # Must immediately dismiss Button A's tooltip
        self.assertFalse(VitreToolTipManager.is_visible())

        win.deleteLater()

    def test_mouse_move_far_away_dismisses_tooltip(self):
        """Moving cursor > 15px outside active widget dismisses tooltip immediately."""
        win = QWidget()
        win.setGeometry(100, 100, 400, 200)
        win.show()

        btn = QPushButton("Target", win)
        btn.setToolTip("Target Tip")
        btn.setGeometry(10, 10, 80, 30)
        btn.show()

        flt = getattr(self.app, "_vitre_tooltip_filter")
        ev_tip = QHelpEvent(QEvent.Type.ToolTip, QPoint(5, 5), btn.mapToGlobal(QPoint(5, 5)))
        flt.eventFilter(btn, ev_tip)
        self.assertTrue(VitreToolTipManager.is_visible())

        # Move cursor far away
        from PySide6.QtGui import QCursor
        QCursor.setPos(btn.mapToGlobal(QPoint(200, 200)))
        ev_move = QEvent(QEvent.Type.MouseMove)
        flt.eventFilter(win, ev_move)

        self.assertFalse(VitreToolTipManager.is_visible())
        win.deleteLater()

    def test_dock_button_inactive_shows_tooltip(self):
        """Inactive dock apps (instance_count == 0, preview closed) must still display tooltip normally."""
        from src.vitre_shell.widgets import DockAppButton
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config

        desktop = QWidget()
        desktop.setGeometry(0, 0, 1920, 1080)
        desktop.show()

        theme = Theme(config)
        btn = DockAppButton(
            app={"id": "vitre-files", "name": "Files", "exec": "vitre-files", "icon": "folder"},
            theme=theme,
            parent=desktop
        )
        btn.setGeometry(500, 1020, 42, 42)
        btn.show()

        self.assertEqual(btn.instance_count, 0)
        self.assertFalse(getattr(btn, "_preview_visible", False))

        flt = getattr(self.app, "_vitre_tooltip_filter")
        ev_tip = QHelpEvent(QEvent.Type.ToolTip, QPoint(10, 10), btn.mapToGlobal(QPoint(10, 10)))
        handled = flt.eventFilter(btn, ev_tip)

        self.assertTrue(handled)
        self.assertTrue(VitreToolTipManager.is_visible())
        self.assertEqual(VitreToolTipManager.get_tooltip()._text, "Files")

        desktop.deleteLater()

    def test_dock_button_active_suppresses_tooltip_when_preview_open(self):
        """Active dock apps (instance_count > 0 or _preview_visible) must suppress the tooltip."""
        from src.vitre_shell.widgets import DockAppButton
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config

        desktop = QWidget()
        desktop.setGeometry(0, 0, 1920, 1080)
        desktop.show()

        theme = Theme(config)
        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=theme,
            parent=desktop
        )
        btn.setGeometry(500, 1020, 42, 42)
        btn.show()

        # Simulate running application
        btn.set_running(1)
        self.assertEqual(btn.instance_count, 1)

        flt = getattr(self.app, "_vitre_tooltip_filter")
        ev_tip = QHelpEvent(QEvent.Type.ToolTip, QPoint(10, 10), btn.mapToGlobal(QPoint(10, 10)))
        handled = flt.eventFilter(btn, ev_tip)

        # Must be handled/accepted by filter but NOT show tooltip
        self.assertTrue(handled)
        self.assertFalse(VitreToolTipManager.is_visible())

        desktop.deleteLater()

    def test_dock_preview_popup_suppresses_dock_button_tooltip(self):
        """When WindowPreviewPopup is visible, dock button tooltip must be suppressed, and reappear when closed."""
        from src.vitre_shell.widgets import DockAppButton, WindowPreviewPopup
        from src.vitre_shell.window_manager.container import VitreWindowContainer
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config

        desktop = QWidget()
        desktop.setGeometry(0, 0, 1920, 1080)
        desktop.show()

        theme = Theme(config)
        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=theme,
            parent=desktop
        )
        btn.setGeometry(900, 1020, 42, 42)
        btn.show()

        win = VitreWindowContainer(
            app_id="vitre-terminal",
            title="Terminal",
            icon_name="terminal",
            parent=desktop,
            initial_size=QSize(400, 300),
            theme=theme
        )
        win.show()

        popup = WindowPreviewPopup(theme, desktop)
        desktop._dock_preview_popup = popup
        popup.show_previews([win], btn)

        self.assertTrue(popup.isVisible())
        self.assertTrue(getattr(btn, "_preview_visible", False))

        flt = getattr(self.app, "_vitre_tooltip_filter")
        ev_tip = QHelpEvent(QEvent.Type.ToolTip, QPoint(10, 10), btn.mapToGlobal(QPoint(10, 10)))
        handled = flt.eventFilter(btn, ev_tip)

        self.assertTrue(handled)
        self.assertFalse(VitreToolTipManager.is_visible())

        # Hide popup and set running to 0 (inactive app)
        popup.hide()
        btn.set_running(0)
        self.assertFalse(getattr(btn, "_preview_visible", False))

        # Now hovering the inactive button should display the tooltip
        flt.eventFilter(btn, ev_tip)
        self.assertTrue(VitreToolTipManager.is_visible())
        self.assertEqual(VitreToolTipManager.get_tooltip()._text, "Terminal")

        popup.deleteLater()
        win.deleteLater()
        desktop.deleteLater()


if __name__ == "__main__":
    unittest.main()
