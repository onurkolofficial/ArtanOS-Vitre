import os
import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QPoint

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config
from src.vitre_shell.components.dock import WindowPreviewPopup, DockAppButton, is_widget_valid
from src.vitre_shell.theme import Theme

class TestDeletedDockButton(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_popup_with_deleted_anchor(self):
        parent_w = QWidget()
        btn = DockAppButton({"id": "test.desktop", "name": "Test", "exec": "test"}, self.theme, parent=parent_w)
        popup = WindowPreviewPopup(self.theme, parent_w)
        
        # Show preview anchored to btn
        popup.show_previews([], btn)
        self.assertEqual(popup._anchor_widget, btn)
        self.assertTrue(is_widget_valid(btn))
        
        # Simulate button deletion (delete C++ object)
        btn.deleteLater()
        from PySide6.QtCore import QEvent
        self.app.sendPostedEvents(None, int(QEvent.Type.DeferredDelete))
        self.app.processEvents()
        
        # is_widget_valid should now be False
        self.assertFalse(is_widget_valid(btn))
        # popup.anchor_widget property should safely return None without crashing
        self.assertIsNone(popup.anchor_widget)
        
        # Calling hideEvent / _check_hide should NOT raise RuntimeError
        try:
            popup._check_hide()
            popup.hide()
        except RuntimeError as e:
            self.fail(f"popup hide raised RuntimeError: {e}")
            
        # Calling show_previews with another button should NOT crash on old anchor
        btn2 = DockAppButton({"id": "test2.desktop", "name": "Test 2", "exec": "test2"}, self.theme, parent=parent_w)
        try:
            popup.show_previews([], btn2)
        except RuntimeError as e:
            self.fail(f"show_previews raised RuntimeError with deleted previous anchor: {e}")

    def test_pinned_app_click_not_blocked_by_popup(self):
        parent_w = QWidget()
        parent_w.resize(800, 600)
        parent_w.show()
        btn1 = DockAppButton({"id": "transient.desktop", "name": "Transient", "exec": "transient"}, self.theme, parent=parent_w)
        btn1.show()
        btn_pinned = DockAppButton({"id": "pinned.desktop", "name": "Pinned", "exec": "pinned"}, self.theme, parent=parent_w)
        btn_pinned.show()
        popup = WindowPreviewPopup(self.theme, parent_w)
        parent_w._dock_preview_popup = popup

        # Popup was anchored to btn1
        win = QWidget(parent_w)
        popup.show_previews([win], btn1)
        self.assertTrue(popup.isVisible())

        # Now btn1 is deleted while popup was still referencing it
        btn1.deleteLater()
        from PySide6.QtCore import QEvent
        self.app.sendPostedEvents(None, int(QEvent.Type.DeferredDelete))
        self.app.processEvents()
        self.assertFalse(is_widget_valid(btn1))

        # Click on pinned button: mousePressEvent should not raise RuntimeError and should hide popup
        from PySide6.QtGui import QMouseEvent
        press_event = QMouseEvent(QEvent.Type.MouseButtonPress, QPoint(10, 10), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        try:
            btn_pinned.mousePressEvent(press_event)
        except RuntimeError as e:
            self.fail(f"mousePressEvent raised RuntimeError: {e}")
        self.assertFalse(popup.isVisible())


if __name__ == "__main__":
    unittest.main()
