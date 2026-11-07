"""
Unit tests for Bottom Panel DockBar behavior with unpinned running applications.
Verifies:
- VitrePanel / VitrePanel supports transient running app buttons in single_bottom mode.
- ensure_running_button creates and registers button with transient flag.
- Calling ensure_running_button on already existing app returns existing button without duplicates.
- prune_idle_transient_buttons prunes unpinned apps when window count reaches 0, but retains pinned apps.
- _owning_dock properly identifies VitrePanel / VitrePanel for context menu operations.
- Pinning / unpinning dynamically updates transient state and persistent configuration.
- update_active_app properly updates active state across dock buttons.
"""

import sys
import os
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QMouseEvent

from src.vitre_ui import VitrePanel
from src.vitre_shell.components.panels import ShellBottomPanel
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.widgets import DockAppButton

# Ensure single shared QApplication
app = QApplication.instance()
if app is None:
    app = QApplication(sys.argv)


class TestBottomPanelDock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = Theme(config)
        cls.bridge = ServiceBridge()

    def setUp(self):
        # Configure test pinned apps
        config.set("dock.pinnedApps", ["terminal", "files", "settings"])
        self.panel = VitrePanel(self.bridge, self.theme, variant="single_bottom")

    def tearDown(self):
        if self.panel:
            self.panel.deleteLater()
            self.panel = None

    def test_panel_instance(self):
        """VitrePanel properly initializes with single_bottom dock variant."""
        self.assertIsInstance(self.panel, VitrePanel)
        self.assertTrue(hasattr(self.panel, "dock_container"))

    def test_pinned_apps_initialized(self):
        """Pinned apps are initially loaded into app_buttons without transient flag."""
        self.assertTrue(len(self.panel.app_buttons) >= 3)
        for aid in ["terminal", "files", "settings"]:
            btn = self.panel._find_button(aid)
            self.assertIsNotNone(btn, f"Pinned app {aid} should have button")
            self.assertFalse(getattr(btn, "_transient", False), f"{aid} is pinned and should not be transient")

    def test_ensure_running_button_for_unpinned_app(self):
        """Unpinned running apps (e.g., calculator) dynamically get a transient button."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        # Before: Calculator not present
        self.assertIsNone(self.panel._find_button("vitre-calculator"))

        # Add running button
        btn = self.panel.ensure_running_button(calc_app)
        self.assertIsNotNone(btn)
        self.assertIsInstance(btn, DockAppButton)
        self.assertTrue(getattr(btn, "_transient", False), "Dynamically added running app must be marked transient")
        self.assertIn("vitre-calculator", self.panel.app_buttons)

        # Idempotence: calling again returns the same button
        btn2 = self.panel.ensure_running_button(calc_app)
        self.assertIs(btn, btn2)

    def test_prune_idle_transient_buttons(self):
        """Transient buttons are pruned when idle (instance_count == 0), pinned buttons are kept."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        btn.set_running(1)

        # While running, pruning must NOT remove it
        self.panel.prune_idle_transient_buttons()
        self.assertIsNotNone(self.panel._find_button("vitre-calculator"))

        # When closed (instance_count = 0), pruning must remove it
        btn.set_running(0)
        self.panel.prune_idle_transient_buttons()
        self.assertIsNone(self.panel._find_button("vitre-calculator"))
        self.assertNotIn("vitre-calculator", self.panel.app_buttons)

        # Pinned buttons are not pruned even when instance_count == 0
        term_btn = self.panel._find_button("terminal")
        self.assertIsNotNone(term_btn)
        term_btn.set_running(0)
        self.panel.prune_idle_transient_buttons()
        self.assertIsNotNone(self.panel._find_button("terminal"))

    def test_owning_dock_recognition(self):
        """DockAppButton correctly resolves VitrePanel / VitrePanel as its owning dock."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        owner = btn._owning_dock()
        self.assertIsNotNone(owner)
        self.assertIs(owner, self.panel)

    def test_owning_dock_recognition_shell_bottom_panel(self):
        """DockAppButton correctly resolves ShellBottomPanel as its owning dock."""
        sb_panel = ShellBottomPanel(self.bridge, self.theme)
        try:
            calc_app = {
                "id": "vitre-calculator",
                "name": "Calculator",
                "exec": "vitre-calculator",
                "icon": "calculator",
            }
            btn = sb_panel.ensure_running_button(calc_app)
            owner = btn._owning_dock()
            self.assertIsNotNone(owner)
            self.assertIs(owner, sb_panel)
        finally:
            sb_panel.deleteLater()

    def test_dock_button_horizontal_drag_reorder(self):
        """Simulates clicking and dragging a dock button left/right, verifying slot movement and config save."""
        sb_panel = ShellBottomPanel(self.bridge, self.theme)
        try:
            sb_panel.resize(800, 52)
            sb_panel.show()
            btn_term = sb_panel._find_button("terminal")
            self.assertIsNotNone(btn_term)

            # Confirm initial slot is 0
            self.assertEqual(sb_panel.dock_layout.indexOf(btn_term), 0)

            # 1. Drag terminal right towards slot 2
            press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(23, 23), QPointF(btn_term.mapToGlobal(QPoint(23, 23))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            btn_term.mousePressEvent(press_ev)

            move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(130, 23), QPointF(btn_term.mapToGlobal(QPoint(130, 23))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            btn_term.mouseMoveEvent(move_ev)

            release_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPointF(130, 23), QPointF(btn_term.mapToGlobal(QPoint(130, 23))), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
            btn_term.mouseReleaseEvent(release_ev)

            # Must have moved right
            new_idx = sb_panel.dock_layout.indexOf(btn_term)
            self.assertGreater(new_idx, 0, "Button should have moved to the right")

            # 2. Drag terminal back to the left
            press_ev2 = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(23, 23), QPointF(btn_term.mapToGlobal(QPoint(23, 23))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            btn_term.mousePressEvent(press_ev2)

            move_ev2 = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(-80, 23), QPointF(btn_term.mapToGlobal(QPoint(-80, 23))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            btn_term.mouseMoveEvent(move_ev2)

            release_ev2 = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPointF(-80, 23), QPointF(btn_term.mapToGlobal(QPoint(-80, 23))), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
            btn_term.mouseReleaseEvent(release_ev2)

            final_idx = sb_panel.dock_layout.indexOf(btn_term)
            self.assertEqual(final_idx, 0, "Button should have moved back to the left (slot 0)")
        finally:
            sb_panel.deleteLater()

    def test_pin_and_unpin_transient_app(self):
        """Pinning a transient app clears its transient state and persists it in pinnedApps."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        self.assertTrue(btn._transient)
        self.assertFalse(self.panel.is_pinned("vitre-calculator"))

        # Pin it
        self.panel.set_pinned("vitre-calculator", True)
        self.assertTrue(self.panel.is_pinned("vitre-calculator"))
        self.assertFalse(btn._transient)

        # It should survive pruning when instance_count is 0
        btn.set_running(0)
        self.panel.prune_idle_transient_buttons()
        self.assertIsNotNone(self.panel._find_button("vitre-calculator"))

        # Unpin it while not running -> should be removed
        self.panel.set_pinned("vitre-calculator", False)
        self.assertFalse(self.panel.is_pinned("vitre-calculator"))
        self.assertIsNone(self.panel._find_button("vitre-calculator"))

    def test_update_active_app(self):
        """Active window state properly activates the corresponding button in the panel."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        self.panel.update_active_app("vitre-calculator")
        self.assertTrue(getattr(btn, "_is_active", False))

        # Clear active app
        self.panel.update_active_app(None)
        self.assertFalse(getattr(btn, "_is_active", False))

    def test_dock_scroll_area_and_dynamic_expansion(self):
        """Panel has DockScrollArea and preferred_fit_width expands when apps are added."""
        self.assertTrue(hasattr(self.panel, "dock_scroll"))
        from src.vitre_ui.surfaces.panel import DockScrollArea
        self.assertIsInstance(self.panel.dock_scroll, DockScrollArea)

        w_initial = self.panel.preferred_fit_width()
        self.assertGreater(w_initial, 500)
        self.assertEqual(self.panel.sizeHint().width(), w_initial)

        # Add an app
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        self.panel.ensure_running_button(calc_app)
        w_expanded = self.panel.preferred_fit_width()
        self.assertGreater(w_expanded, w_initial)

        # Add another app
        note_app = {
            "id": "vitre-notepad",
            "name": "Notepad",
            "exec": "vitre-notepad",
            "icon": "notepad",
        }
        self.panel.ensure_running_button(note_app)
        w_expanded2 = self.panel.preferred_fit_width()
        self.assertGreater(w_expanded2, w_expanded)

        # Remove an app
        self.panel._remove_button("vitre-notepad")
        w_after_remove = self.panel.preferred_fit_width()
        self.assertLess(w_after_remove, w_expanded2)
        self.assertEqual(w_after_remove, w_expanded)

    def test_dock_scroll_wheel_event(self):
        """Mouse wheel over DockScrollArea moves horizontal scrollbar when scrollable."""
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtCore import QPointF
        scroll = self.panel.dock_scroll
        h_bar = scroll.horizontalScrollBar()

        # Simulate range where scrolling is enabled
        h_bar.setRange(0, 200)
        h_bar.setValue(100)

        # Wheel down / forward delta
        we = QWheelEvent(
            QPointF(10, 10), QPointF(10, 10), QPoint(0, 0),
            QPoint(0, -120), Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False
        )
        scroll.wheelEvent(we)
        self.assertGreater(h_bar.value(), 100)

        # Wheel up / backward delta
        we_up = QWheelEvent(
            QPointF(10, 10), QPointF(10, 10), QPoint(0, 0),
            QPoint(0, 120), Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False
        )
        scroll.wheelEvent(we_up)
        self.assertEqual(h_bar.value(), 100)

    def test_dock_app_button_hover_attributes_and_events(self):
        """DockAppButton has WA_Hover enabled and correctly toggles _hovered flag on enter/leave."""
        from PySide6.QtGui import QEnterEvent
        from PySide6.QtCore import QEvent
        btn = self.panel._find_button("terminal")
        self.assertIsNotNone(btn)
        self.assertTrue(btn.testAttribute(Qt.WA_Hover), "WA_Hover must be set on DockAppButton")
        self.assertFalse(getattr(btn, "_hovered", False))

        # Simulate enter
        ee = QEnterEvent(QPointF(10, 10), QPointF(10, 10), QPoint(10, 10))
        btn.enterEvent(ee)
        self.assertTrue(getattr(btn, "_hovered", False), "_hovered must be True after enterEvent")

        # Simulate leave
        le = QEvent(QEvent.Type.Leave)
        btn.leaveEvent(le)
        self.assertFalse(getattr(btn, "_hovered", False), "_hovered must be False after leaveEvent")

    def test_dock_reorder_hysteresis_no_oscillation(self):
        """Reordering apps uses hysteresis deadband so near-border drags do not oscillate or jump."""
        container = self.panel.dock_container
        lay = container.dock_layout
        # Ensure we have terminal, files, settings
        btn_term = self.panel._find_button("terminal")
        btn_files = self.panel._find_button("files")
        btn_sett = self.panel._find_button("settings")
        self.assertIsNotNone(btn_term)
        self.assertIsNotNone(btn_files)
        self.assertIsNotNone(btn_sett)

        # Confirm initial order: 0=terminal, 1=files, 2=settings
        self.assertEqual(lay.indexOf(btn_term), 0)
        self.assertEqual(lay.indexOf(btn_files), 1)
        self.assertEqual(lay.indexOf(btn_sett), 2)

        files_id = btn_files.app.get("id", "")
        btn_w = btn_files.width() if btn_files.width() > 0 else 46
        spacing = lay.spacing() if lay.spacing() >= 0 else 6
        slot_w = btn_w + spacing

        # Center of slot 1 is roughly slot_w * 1 + btn_w / 2 = 52 + 23 = 75
        slot1_center = slot_w + (btn_w // 2)

        # Drag 'files' slightly right, but well within the deadband (not exceeding 65% threshold of next slot)
        container.reorder_app_button(files_id, slot1_center + 5)
        self.assertEqual(lay.indexOf(btn_files), 1, "Must remain at index 1 within deadband")

        # Drag 'files' past the 65% threshold towards slot 2
        thresh_slot2 = int((1 + 0.65) * slot_w + (btn_w / 2)) + 5
        container.reorder_app_button(files_id, thresh_slot2)
        self.assertEqual(lay.indexOf(btn_files), 2, "Must advance to index 2 when crossing threshold")

        # Drag 'files' slightly left towards slot 1, but still above the return threshold
        # Return threshold requires dropping below (2 - 0.65) * slot_w + (btn_w / 2)
        above_return_thresh = int((2 - 0.65) * slot_w + (btn_w / 2)) + 5
        container.reorder_app_button(files_id, above_return_thresh)
        self.assertEqual(lay.indexOf(btn_files), 2, "Must stay at index 2 due to hysteresis deadband (no jumping)")

    def test_preferred_fit_width_compactness(self):
        """Fit content mode calculates a compact, snug width without excessive gaps on sides."""
        w_fit = self.panel.preferred_fit_width()
        w_brand = max(self.panel.brand_btn.sizeHint().width(), 76)
        w_dock = self.panel.dock_container.sizeHint().width()
        w_right = 0
        for attr in ("gpu_pill", "mail_pill", "tray_btn", "status_pill", "notif_btn", "clock"):
            w = getattr(self.panel, attr, None)
            if w is not None and not w.isHidden():
                if w.maximumWidth() == w.minimumWidth() and w.width() > 0:
                    w_right += w.width()
                elif w.sizeHint().isValid() and w.sizeHint().width() > 0:
                    w_right += w.sizeHint().width()
                else:
                    w_right += w.width()

        lay = self.panel.layout()
        m_total = (lay.contentsMargins().left() + lay.contentsMargins().right()) if lay else 20
        # The slack (spacers between 5 right widgets + section spacers + 14px breathing room = 62px)
        # Previously it was > 104px!
        slack = w_fit - (w_brand + w_dock + w_right + m_total)
        self.assertLessEqual(slack, 65)
        self.assertGreaterEqual(slack, 14)


    def test_dock_button_smooth_sliding_and_settle(self):
        """Dragged dock button tracks mouse horizontally in real-time, neighbor glides smoothly, and settles cleanly on release."""
        self.panel.resize(800, 52)
        self.panel.show()
        QApplication.processEvents()

        container = self.panel.dock_container
        lay = container.dock_layout
        btn_term = self.panel._find_button("terminal")
        btn_files = self.panel._find_button("files")
        self.assertIsNotNone(btn_term)
        self.assertIsNotNone(btn_files)

        orig_term_pos = btn_term.pos()
        orig_files_pos = btn_files.pos()
        self.assertEqual(lay.indexOf(btn_term), 0)
        self.assertEqual(lay.indexOf(btn_files), 1)

        # 1. Start drag on terminal button
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(20, 20), QPointF(container.mapToGlobal(QPoint(20, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn_term.mousePressEvent(press_ev)

        # Move mouse partially to the right (x=45 in container, within deadband)
        move_ev1 = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(45, 20), QPointF(container.mapToGlobal(QPoint(45, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn_term.mouseMoveEvent(move_ev1)

        # Terminal button physically moved along X axis, Y stays locked
        self.assertGreater(btn_term.pos().x(), orig_term_pos.x())
        self.assertEqual(btn_term.pos().y(), orig_term_pos.y())

        # Move mouse to slot 1 (x=75 in container)
        move_ev2 = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(75, 20), QPointF(container.mapToGlobal(QPoint(75, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn_term.mouseMoveEvent(move_ev2)

        # Coordinator must be active with animation targeting slot 0 for files button
        coord = getattr(container, "drag_coordinator", None)
        self.assertIsNotNone(coord)
        self.assertTrue(coord.is_dragging())
        self.assertEqual(coord._drag_state["target_idx"], 1)
        self.assertIn(btn_files, coord._drag_state["anims"])
        anim = coord._drag_state["anims"][btn_files]
        self.assertEqual(anim.endValue().x(), orig_term_pos.x(), "Neighbor files button must animate towards slot 0")

        # 3. Release mouse to commit new order
        release_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPointF(75, 20), QPointF(container.mapToGlobal(QPoint(75, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        btn_term.mouseReleaseEvent(release_ev)

        self.assertFalse(coord.is_dragging())
        self.assertEqual(lay.indexOf(btn_files), 0, "Files should now occupy slot 0")
        self.assertEqual(lay.indexOf(btn_term), 1, "Terminal should now occupy slot 1")

    def test_dock_button_drag_cancel_escape(self):
        """Pressing Escape cancels sliding and returns all buttons to original slot positions."""
        from PySide6.QtGui import QKeyEvent
        container = self.panel.dock_container
        lay = container.dock_layout
        btn_0 = lay.itemAt(0).widget()
        orig_p0 = btn_0.pos()

        # Start sliding
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(20, 20), QPointF(btn_0.mapToGlobal(QPoint(20, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn_0.mousePressEvent(press_ev)
        move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(60, 20), QPointF(btn_0.mapToGlobal(QPoint(60, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn_0.mouseMoveEvent(move_ev)
        self.assertTrue(getattr(btn_0, "_is_sliding", False))

        # Press Escape
        esc_ev = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        btn_0.keyPressEvent(esc_ev)

        self.assertFalse(getattr(btn_0, "_is_sliding", False))
        self.assertFalse(getattr(container.drag_coordinator, "is_dragging", lambda: False)())
        self.assertEqual(btn_0.pos(), orig_p0, "Button 0 should return to original slot position on Escape")

    def test_dock_button_no_stuck_highlight_after_drag(self):
        """Verifies buttons never retain stuck hover or sliding state after drag release."""
        container = self.panel.dock_container
        lay = container.dock_layout
        btn_0 = lay.itemAt(0).widget()
        btn_1 = lay.itemAt(1).widget()

        # Simulate enter and drag
        btn_0._hovered = True
        btn_1._hovered = True

        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(20, 20), QPointF(btn_0.mapToGlobal(QPoint(20, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn_0.mousePressEvent(press_ev)

        move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(80, 20), QPointF(btn_0.mapToGlobal(QPoint(80, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn_0.mouseMoveEvent(move_ev)

        release_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPointF(80, 20), QPointF(btn_0.mapToGlobal(QPoint(80, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        btn_0.mouseReleaseEvent(release_ev)

        # After drag release, all dock buttons must have hover/sliding/pressed cleared
        for i in range(lay.count()):
            b = lay.itemAt(i).widget()
            if b is not None:
                self.assertFalse(getattr(b, "_is_sliding", False), f"Button {i} should not be sliding")
                self.assertFalse(getattr(b, "_is_dragging", False), f"Button {i} should not be dragging")
                self.assertFalse(getattr(b, "_pressed", False), f"Button {i} should not be pressed")
                self.assertFalse(getattr(b, "_hovered", False), f"Button {i} should not be hovered")
                self.assertFalse(b.hasFocus(), f"Button {i} should not have keyboard focus")
                from PySide6.QtGui import QImage
                img = QImage(b.size(), QImage.Format_ARGB32)
                img.fill(Qt.transparent)
                b.render(img)
                self.assertEqual(img.pixelColor(20, 2).alpha(), 0, f"Button {i} should have no stuck highlight")

    def test_active_app_highlight_behavior(self):
        """Verifies active app state properly targets the focused application and clears cleanly."""
        btn_term = self.panel._find_button("terminal")
        btn_files = self.panel._find_button("files")
        self.assertIsNotNone(btn_term)
        self.assertIsNotNone(btn_files)

        # Activate terminal window
        self.panel.update_active_app("terminal")
        self.assertTrue(getattr(btn_term, "_is_active", False), "Terminal must be marked active")
        self.assertFalse(getattr(btn_files, "_is_active", False), "Files must not be marked active")

        # Switch focus to files window
        self.panel.update_active_app("vitre-files")
        self.assertFalse(getattr(btn_term, "_is_active", False), "Terminal must no longer be active")
        self.assertTrue(getattr(btn_files, "_is_active", False), "Files must now be active")

        # Minimize/clear all active windows
        self.panel.update_active_app(None)
        self.assertFalse(getattr(btn_term, "_is_active", False), "Terminal must not be active")
        self.assertFalse(getattr(btn_files, "_is_active", False), "Files must not be active")

    def test_standalone_dock_drag_no_stuck_highlight(self):
        """Tests Dock component directly to guarantee no stuck highlight after dragging icons."""
        from src.vitre_shell.components.dock import Dock, DockAppButton
        from PySide6.QtGui import QImage

        dock = Dock(bridge=None, theme=self.theme)
        dock.show()

        buttons = list(dock.app_buttons.values())
        self.assertGreaterEqual(len(buttons), 2)
        btn0 = buttons[0]
        btn1 = buttons[1]

        # Drag btn0
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(20, 20), QPointF(btn0.mapToGlobal(QPoint(20, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn0.mousePressEvent(press_ev)
        move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(80, 20), QPointF(btn0.mapToGlobal(QPoint(80, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn0.mouseMoveEvent(move_ev)
        release_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPointF(80, 20), QPointF(btn0.mapToGlobal(QPoint(80, 20))), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        btn0.mouseReleaseEvent(release_ev)

        for i, b in enumerate(dock.app_buttons.values()):
            self.assertFalse(getattr(b, "_is_sliding", False), f"Dock button {i} should not be sliding")
            self.assertFalse(getattr(b, "_is_dragging", False), f"Dock button {i} should not be dragging")
            self.assertFalse(getattr(b, "_pressed", False), f"Dock button {i} should not be pressed")
            self.assertFalse(getattr(b, "_hovered", False), f"Dock button {i} should not be hovered")
            self.assertFalse(b.hasFocus(), f"Dock button {i} should not have focus")

            img = QImage(b.size(), QImage.Format_ARGB32)
            img.fill(Qt.transparent)
            b.render(img)
            self.assertEqual(img.pixelColor(20, 2).alpha(), 0, f"Dock button {i} should have 0 alpha at corner/border")


if __name__ == "__main__":
    unittest.main()

