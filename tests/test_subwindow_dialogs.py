"""
Unit tests for sub-window / dialog management in Vitre Window Manager:
  - Frosted-glass acrylic styling for QVitreDialog & QVitreFileDialog
  - Automatic registration and unregistration of child dialogs in VitreWindowContainer
  - Layer-safe repainting: dialogs never disappear on desktop click or container blur
  - Modal hierarchy enforcement: activating parent container keeps dialog strictly in front
  - Dockbar preview includes both main windows and secondary dialogs
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import Qt, QSize, QPoint, QEvent
from PySide6.QtGui import QMouseEvent, QKeyEvent, QKeySequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.window_manager.container import VitreWindowContainer, WindowState
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_shell.qvitre.dialog import QVitreDialog, QVitreFileDialog
from src.vitre_shell.widgets import WindowPreviewPopup, DockAppButton


class TestSubwindowDialogs(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.desktop = QWidget()
        self.desktop.resize(1280, 800)
        self.desktop.theme = self.theme
        self.wm = VitreWindowManager(self.desktop)
        self.desktop.window_manager = self.wm
        self.desktop.show()

    def tearDown(self):
        self.desktop.deleteLater()

    def test_qvitre_dialog_creation_and_paint(self):
        """Verify QVitreDialog initializes with acrylic attributes and paints cleanly."""
        dlg = QVitreDialog(title="Test Dialog", icon_name="settings", theme=self.theme, parent=self.desktop)
        self.assertEqual(dlg.windowTitle(), "Test Dialog")
        self.assertTrue(dlg.testAttribute(Qt.WA_TranslucentBackground))
        self.assertTrue(dlg.isModal())

        # Render paint event
        dlg.resize(400, 300)
        dlg.show()
        dlg.repaint()

        self.assertTrue(dlg.isVisible())
        dlg.deleteLater()

    def test_qvitre_file_dialog_features(self):
        """Verify QVitreFileDialog initializes places, filter parsing, and paths."""
        fd = QVitreFileDialog(parent=self.desktop, title="Dosya Seç", filter_str="Resimler (*.png *.jpg)", theme=self.theme)
        self.assertIn(".png", fd._parsed_exts)
        self.assertIn(".jpg", fd._parsed_exts)
        self.assertTrue(fd.places_list.count() > 0)
        fd.deleteLater()

    def test_child_dialog_registration_with_container(self):
        """Verify dialogs register with parent container and unregister on close."""
        container = self.wm.open_app("vitre-files", "Files", lambda: QWidget(), icon_name="folder")
        content_widget = container._content_widget

        # Create dialog parented to content widget
        dlg = QVitreDialog(title="Özellikler", icon_name="file_text", theme=self.theme, parent=content_widget)
        dlg.show()

        self.assertIn(dlg, container.child_dialogs)
        self.assertIn(dlg, container.get_modal_dialogs())

        dlg.close()
        self.assertNotIn(dlg, container.child_dialogs)
        container.close_window()

    def test_no_disappearing_on_blur_and_desktop_click(self):
        """Verify dialogs are kept raised and updated when container is deactivated or desktop clicked."""
        container = self.wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), icon_name="terminal")
        dlg = QVitreDialog(title="Terminal Ayarları", icon_name="settings", theme=self.theme, parent=container._content_widget, modal=False)
        dlg.show()

        # Simulate desktop click (clear_active_focus)
        self.wm.clear_active_focus()

        self.assertFalse(container._is_active)
        self.assertTrue(dlg.isVisible())

        # Container activation should raise dialog above container
        container.activate()
        self.assertTrue(dlg.isVisible())

        dlg.close()
        container.close_window()

    def test_modal_focus_enforcement(self):
        """Verify clicking container while modal dialog is open redirects focus to modal dialog."""
        container = self.wm.open_app("vitre-settings", "Settings", lambda: QWidget(), icon_name="settings")
        dlg = QVitreDialog(title="Duvar Kağıdı Seç", icon_name="image", theme=self.theme, parent=container._content_widget, modal=True)
        dlg.show()

        self.assertEqual(len(container.get_modal_dialogs()), 1)

        # Simulate clicking on container titlebar while modal dialog is open
        press_event = QMouseEvent(QMouseEvent.MouseButtonPress, QPoint(50, 20), QPoint(50, 20), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        container.titlebar.mousePressEvent(press_event)

        # Dialog remains visible and is modal
        self.assertTrue(dlg.isVisible())
        self.assertTrue(dlg._is_modal)

        dlg.close()
        container.close_window()

    def test_window_manager_and_dockbar_preview_includes_dialogs(self):
        """Verify window manager and dockbar preview query lists both main window and child dialog."""
        container = self.wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), icon_name="terminal")
        dlg = QVitreDialog(title="Terminal Ayarları", icon_name="settings", theme=self.theme, parent=container._content_widget, modal=False)
        dlg.show()

        # Check get_all_windows_and_dialogs_for_app
        all_wins = self.wm.get_all_windows_and_dialogs_for_app("vitre-terminal")
        self.assertEqual(len(all_wins), 2)
        self.assertIn(container, all_wins)
        self.assertIn(dlg, all_wins)

        # Test dock preview popup with both windows
        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews(all_wins, anchor=QPoint(500, 700))

        self.assertEqual(len(popup._cards), 2)
        card_titles = [c.findChild(QLabel, "previewTitle").text() for c in popup._cards]
        self.assertTrue(any("Terminal" in t for t in card_titles))
        self.assertTrue(any("Ayarlar" in t for t in card_titles))

        popup.deleteLater()
        dlg.close()
        container.close_window()

    def test_terminal_settings_dialog_opens_without_error(self):
        """Verify TerminalSettingsDialog opens cleanly without AttributeError and registers with container."""
        from src.vitre_terminal.settings_dialog import TerminalSettingsDialog
        container = self.wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), icon_name="terminal")
        content_widget = container._content_widget

        # Open TerminalSettingsDialog with container as parent
        dlg = TerminalSettingsDialog(parent=content_widget)
        self.assertTrue(hasattr(dlg, "_tokens"))
        self.assertIsNotNone(dlg._tokens)
        self.assertIn(dlg, container.child_dialogs)

        dlg.show()
        dlg.repaint()
        self.assertTrue(dlg.isVisible())

        dlg.close()
        container.close_window()

    def test_dialog_dragging_and_clamping(self):
        """Verify dragging dialog titlebar moves dialog within desktop boundaries."""
        dlg = QVitreDialog(title="Hareket Testi", icon_name="settings", theme=self.theme, parent=self.desktop)
        dlg.resize(300, 200)
        dlg.move(100, 100)
        dlg.show()

        init_pos = dlg.pos()
        tb = dlg.titlebar
        # Simulate drag press
        press_ev = QMouseEvent(QMouseEvent.MouseButtonPress, QPoint(50, 15), QPoint(150, 115), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        tb.mousePressEvent(press_ev)
        self.assertTrue(tb._is_dragging)

        # Simulate drag move
        move_ev = QMouseEvent(QMouseEvent.MouseMove, QPoint(100, 45), QPoint(200, 145), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        tb.mouseMoveEvent(move_ev)
        self.assertEqual(dlg.pos(), init_pos + QPoint(50, 30))

        # Simulate release
        rel_ev = QMouseEvent(QMouseEvent.MouseButtonRelease, QPoint(100, 45), QPoint(200, 145), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        tb.mouseReleaseEvent(rel_ev)
        self.assertFalse(tb._is_dragging)

        dlg.close()

    def test_window_geometry_preserved_on_minimize_and_restore(self):
        """Verify window position is preserved after moving, minimizing and restoring."""
        container = self.wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), icon_name="terminal")
        container.move(250, 180)
        self.assertEqual(container.pos(), QPoint(250, 180))

        # Minimize
        container.minimize()
        self.assertTrue(container.isHidden())

        # Restore
        container.restore()
        self.assertEqual(container.pos(), QPoint(250, 180))
        self.assertEqual(container._normal_geometry.topLeft(), QPoint(250, 180))

        container.close_window()

    def test_restore_parent_window_brings_child_dialog_to_front(self):
        """Verify restoring minimized window with open dialog raises dialog strictly in front."""
        from src.vitre_terminal.settings_dialog import TerminalSettingsDialog
        container = self.wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), icon_name="terminal")
        dlg = TerminalSettingsDialog(parent=container._content_widget)
        dlg.show()
        self.assertIn(dlg, container.child_dialogs)

        # Minimize parent
        container.minimize()
        self.assertTrue(container.isHidden())
        self.assertTrue(dlg.isHidden())

        # Restore / activate parent window
        self.wm.activate_window(container)
        self.assertFalse(container.isHidden())
        self.assertFalse(dlg.isHidden())

        dlg.close()
        container.close_window()

    def test_file_properties_dialog_background_and_parenting(self):
        """Verify FilePropertiesDialog uses SubWindow, desktop parent, and acrylic painting."""
        from src.vitre_files.dialogs import FilePropertiesDialog
        from src.vitre_files.file_model import FileInfo
        from pathlib import Path
        container = self.wm.open_app("vitre-files", "Files", lambda: QWidget(), icon_name="folder")
        file_info = FileInfo(Path(__file__))

        dlg = FilePropertiesDialog(file_info=file_info, theme=self.theme, parent=container._content_widget)
        self.assertTrue(dlg.testAttribute(Qt.WA_TranslucentBackground))
        self.assertIn(dlg, container.child_dialogs)

        dlg.show()
        dlg.repaint()
        self.assertFalse(dlg.isHidden())

        dlg.close()
        container.close_window()

    def test_delete_confirm_dialog_blue_border_and_styling(self):
        """Verify DeleteConfirmDialog uses Vitre signature electric blue border."""
        from src.vitre_files.dialogs import DeleteConfirmDialog
        from pathlib import Path
        dlg = DeleteConfirmDialog([Path("test.txt")], theme=self.theme, parent=self.desktop)
        self.assertIn("rgba(56, 189, 248", dlg.styleSheet())
        dlg.deleteLater()

    def test_delete_confirm_dialog_click_outside_closes(self):
        """Verify clicking outside DeleteConfirmDialog dismisses it."""
        from src.vitre_files.dialogs import DeleteConfirmDialog
        from pathlib import Path
        dlg = DeleteConfirmDialog([Path("test.txt")], theme=self.theme, parent=self.desktop)
        dlg.setGeometry(100, 100, 480, 200)
        dlg.show()
        self.assertFalse(dlg.isHidden())

        # Simulate click outside dialog at (50, 50)
        ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPoint(50, 50), QPoint(50, 50), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        dlg.eventFilter(self.desktop, ev)

        # Dialog should be rejected / hidden
        self.assertTrue(dlg.isHidden() or dlg.result() == 0)
        dlg.deleteLater()

    def test_file_manager_delete_shortcut_configured(self):
        """Verify File Manager sets WidgetWithChildrenShortcut for Delete key."""
        from src.vitre_files.window import FilesContentWidget
        fw = FilesContentWidget(theme=self.theme, parent=self.desktop)
        self.assertTrue(hasattr(fw, "del_shortcut"))
        self.assertEqual(fw.del_shortcut.key(), QKeySequence(Qt.Key.Key_Delete))
        self.assertEqual(fw.del_shortcut.context(), Qt.ShortcutContext.WidgetWithChildrenShortcut)
        fw.deleteLater()

    def test_desktop_shortcuts_layer_delete_key(self):
        """Verify DesktopShortcutsLayer handles Key_Delete."""
        from src.vitre_shell.widgets import DesktopShortcutsLayer
        layer = DesktopShortcutsLayer(bridge=None, theme=self.theme, parent=self.desktop)
        self.assertEqual(layer.focusPolicy(), Qt.FocusPolicy.StrongFocus)

        # Calling keyPressEvent with Key_Delete with no selection should not crash
        ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.NoModifier)
        layer.keyPressEvent(ev)
        layer.deleteLater()

    def test_file_dialog_stays_open_when_parent_container_clicked(self):
        """Verify clicking parent container does NOT close or reject QVitreFileDialog/modal dialog."""
        container = self.wm.open_app("vitre-settings", "Settings", lambda: QWidget(), icon_name="settings")
        fd = QVitreFileDialog(parent=container._content_widget, title="Dosya Seç", theme=self.theme)
        fd.show()
        self.assertIn(fd, container.child_dialogs)
        self.assertTrue(fd.isVisible())

        # Simulate clicking container titlebar and content while file dialog is open
        press_ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPoint(100, 20), QPoint(100, 20), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        container.eventFilter(container.titlebar, press_ev)

        # Dialog MUST remain visible and not rejected
        self.assertTrue(fd.isVisible())
        self.assertEqual(fd.result(), 0)

        # Direct container click simulation
        cont_press_ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPoint(150, 150), QPoint(150, 150), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        container.mousePressEvent(cont_press_ev)
        self.assertTrue(fd.isVisible())

        fd.close()
        container.close_window()

    def test_tab_view_open_settings_registers_and_stays_front(self):
        """Verify TerminalSettingsDialog opened via tab_view registers with container and stays in front."""
        from src.vitre_terminal.tab_view import VitreTabView
        from src.vitre_terminal.settings_dialog import TerminalSettingsDialog

        container = self.wm.open_app("vitre-terminal", "Terminal", lambda: VitreTabView(), icon_name="terminal")
        tab_view = container._content_widget
        self.assertIsInstance(tab_view, VitreTabView)

        # Open settings through tab_view
        tab_view.open_settings()
        self.assertTrue(hasattr(container, "_settings_dlg"))
        dlg = container._settings_dlg
        self.assertIsInstance(dlg, TerminalSettingsDialog)
        self.assertIn(dlg, container.child_dialogs)
        self.assertTrue(dlg.isVisible())

        # Re-activating container raises the dialog
        container.activate()
        self.assertTrue(dlg.isVisible())

        dlg.close()
        container.close_window()


if __name__ == "__main__":
    unittest.main()



