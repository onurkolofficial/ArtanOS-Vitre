# -*- coding: utf-8 -*-
"""
Vitre UI Core & Migration Verification Test Suite.
Verifies that:
- The legacy 'src/qvitre' and 'src/vitre_shell/qvitre' directories no longer exist.
- All components in 'src.vitre_ui' are cleanly importable and functional.
- Standard theming (dark & light palettes, accent colors) operates properly.
- VitreWindow scaffold, HeaderBar, TabBar, and WindowControls work seamlessly with backward-compatibility aliases.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QMouseEvent

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    VitreWindow,
    VitreHeaderBar,
    VitreTabBar,
    VitreTabWidget,
    VitreWindowControls,
    VitreTheme,
    VitrePalette,
    VitreButton,
    VitreSlider,
    VitreDialog,
    VitreFileDialog,
    VitrePanel,
    VitreAlert,
    VitrePopup,
    VitreMenu,
    VitreSettingCard,
    VitreSettingRow,
    VitreColorButton,
)


class TestVitreUIMigration(unittest.TestCase):
    """Verifies that deprecated folders have been removed from the repository."""

    def test_legacy_folders_do_not_exist(self):
        legacy_src_qvitre = PROJECT_ROOT / "src" / "qvitre"
        legacy_shell_qvitre = PROJECT_ROOT / "src" / "vitre_shell" / "qvitre"

        self.assertFalse(legacy_src_qvitre.exists(), "src/qvitre should be completely removed")
        self.assertFalse(legacy_shell_qvitre.exists(), "src/vitre_shell/qvitre should be completely removed")

    def test_vitre_ui_exists_and_is_package(self):
        vitre_ui_dir = PROJECT_ROOT / "src" / "vitre_ui"
        init_file = vitre_ui_dir / "__init__.py"
        self.assertTrue(vitre_ui_dir.is_dir(), "src/vitre_ui must exist as a directory")
        self.assertTrue(init_file.is_file(), "src/vitre_ui must contain __init__.py")


class TestVitreUITheming(unittest.TestCase):
    """Verifies VitreTheme palettes and subscription behavior."""

    def setUp(self):
        VitreTheme.set_mode("dark")

    def tearDown(self):
        VitreTheme.set_mode("dark")

    def test_palette_colors_dark_and_light(self):
        dark_pal = VitreTheme.palette(is_dark=True)
        self.assertTrue(dark_pal.is_dark)
        self.assertTrue(dark_pal.bg_acrylic.startswith("rgba"))
        self.assertEqual(dark_pal.accent, "#38bdf8")

        light_pal = VitreTheme.palette(is_dark=False)
        self.assertFalse(light_pal.is_dark)
        self.assertEqual(light_pal.accent, "#0284c7")

    def test_theme_mode_switch_and_subscription(self):
        events = []

        def on_theme_change(pal: VitrePalette):
            events.append(pal.is_dark)

        VitreTheme.subscribe(on_theme_change)
        try:
            VitreTheme.set_mode("light")
            self.assertFalse(VitreTheme.is_dark())
            self.assertIn(False, events)

            VitreTheme.set_mode("dark")
            self.assertTrue(VitreTheme.is_dark())
            self.assertIn(True, events)
        finally:
            VitreTheme.unsubscribe(on_theme_change)


class TestVitreUIWindowScaffold(unittest.TestCase):
    """Verifies VitreWindow, VitreHeaderBar, and compatibility aliases."""

    def test_window_scaffold_and_aliases(self):
        win = VitreWindow(
            title="Test App",
            app_id="vitre-test",
            icon="terminal",
            width=600,
            height=400
        )

        self.assertIsNotNone(win.header_bar)
        self.assertEqual(win.titlebar, win.header_bar)
        self.assertIsNotNone(win.min_btn)
        self.assertIsNotNone(win.max_btn)
        self.assertIsNotNone(win.close_btn)

        # Titlebar lay proxy indexOf
        dummy = QWidget()
        win.header_bar.setup_tabbed_header(dummy)
        self.assertEqual(win.titlebar.lay.indexOf(dummy), 1)

        win.close()
        win.deleteLater()

    def test_window_content_and_tabs(self):
        win = VitreWindow(title="Tabbed Test", app_id="vitre-tabs", width=800, height=500)
        tabs = win.enable_tabs(show_new_button=True)

        self.assertIsNotNone(tabs)
        self.assertEqual(win.tab_widget, tabs)

        page1 = QLabel("Sayfa 1")
        idx1 = tabs.add_tab("Tab 1", page1, icon_name="file_text")
        self.assertEqual(idx1, 0)
        self.assertEqual(tabs.count(), 1)

        win.close()
        win.deleteLater()

    def test_title_visibility_toggle(self):
        """Verifies that window title label can be hidden for tabbed apps (terminal/files)."""
        win = VitreWindow(title="Terminal", app_id="vitre-terminal", show_title=False)
        self.assertFalse(win.is_title_visible())
        self.assertFalse(win.header_bar.is_title_visible())
        self.assertTrue(win.header_bar.title_lbl.isHidden())

        win.set_title_visible(True)
        self.assertTrue(win.is_title_visible())
        self.assertTrue(win.header_bar.is_title_visible())
        self.assertFalse(win.header_bar.title_lbl.isHidden())

        win.close()
        win.deleteLater()

    def test_headerbar_drag_delegation(self):
        """Verifies header bar provides drag delegation hooks for tab bars and empty spaces."""
        win = VitreWindow(title="Drag Test", app_id="vitre-drag")
        hb = win.header_bar
        self.assertTrue(hasattr(hb, "handle_titlebar_mouse_press"))
        self.assertTrue(hasattr(hb, "handle_titlebar_mouse_move"))
        self.assertTrue(hasattr(hb, "handle_titlebar_mouse_release"))
        self.assertTrue(hasattr(hb, "handle_titlebar_double_click"))
        win.close()
        win.deleteLater()

    def test_frosted_resize_cursor_reset(self):
        """Verifies that resize cursor is cleanly reset and never stuck."""
        win = VitreWindow(title="Cursor Test", app_id="vitre-cursor")
        dummy = QWidget(win)
        win._frosted_edge_cursor_widget = dummy

        # Simulate resize cursor set
        win._update_resize_cursor(1, target_widget=dummy)
        self.assertIsNotNone(win._frosted_edge_cursor_widget)

        # Reset resize cursor
        win._reset_resize_cursor()
        self.assertIsNone(win._frosted_edge_cursor_widget)
        self.assertIsNone(win.property("_vitre_cursor_name"))
        self.assertIsNone(dummy.property("_vitre_cursor_name"))

        dummy.deleteLater()
        win.close()
        win.deleteLater()

    def test_cursor_service_ignores_transient_resize_shapes(self):
        """Verifies that VitreCursorFilter never stamps permanent _vitre_cursor_name for resize cursors."""
        from src.vitre_shell.services.cursor_service import VitreCursorFilter, cursor_service, _RESIZE_CURSOR_NAMES
        filt = VitreCursorFilter(cursor_service)
        w = QWidget()

        w.setProperty("_vitre_cursor_name", "size_ver")
        # Simulating Enter event
        ev = QEvent(QEvent.Type.Enter)
        filt.eventFilter(w, ev)

        self.assertNotIn(w.property("_vitre_cursor_name"), _RESIZE_CURSOR_NAMES)
        w.deleteLater()

    def test_is_resize_cursor_and_child_sweep(self):
        """Verifies that cursor_service.is_resize_cursor correctly detects themed cursors and _reset_resize_cursor sweeps children."""
        from src.vitre_shell.services.cursor_service import cursor_service
        win = VitreWindow(title="TestSweepWindow")
        child = QWidget(win)
        win.show()

        size_ver_cur = cursor_service.cursor("size_ver")
        self.assertTrue(cursor_service.is_resize_cursor(size_ver_cur))
        self.assertFalse(cursor_service.is_resize_cursor(cursor_service.cursor("arrow")))
        self.assertFalse(cursor_service.is_resize_cursor(cursor_service.cursor("ibeam")))

        # Simulate stuck resize cursor on child
        child.setCursor(size_ver_cur)
        self.assertTrue(cursor_service.is_resize_cursor(child.cursor()))

        # Reset should sweep and unset the child cursor
        win._reset_resize_cursor()
        self.assertFalse(cursor_service.is_resize_cursor(child.cursor()))

        child.deleteLater()
        win.close()
        win.deleteLater()

    def test_terminal_window_resize_cursor_restored(self):
        """Verifies that resizing a TerminalWindow never leaves a stuck resize cursor on terminal widgets."""
        from src.vitre_terminal.window import VitreTerminalWindow
        from src.vitre_terminal.widgets.terminal_widget import TerminalWidget
        from src.vitre_shell.services.cursor_service import cursor_service, install_global_cursor_filter

        install_global_cursor_filter(app)
        win = VitreTerminalWindow()
        win.show()

        term = win.findChild(TerminalWidget)
        self.assertIsNotNone(term)

        # 1. Hover on bottom resize grip
        edge = 2
        win._update_resize_cursor(edge, term)
        self.assertTrue(cursor_service.is_resize_cursor(term.cursor()))

        # 2. Release / Move back into central terminal area
        win._reset_resize_cursor()
        self.assertFalse(cursor_service.is_resize_cursor(term.cursor()))
        self.assertFalse(cursor_service.is_resize_cursor(win.cursor()))

        # 3. Simulate mouse move over terminal
        me = QMouseEvent(QEvent.Type.MouseMove, term.rect().center(), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        app.sendEvent(term, me)
        self.assertFalse(cursor_service.is_resize_cursor(term.cursor()))

        win.close()
        win.deleteLater()


class TestVitreUISettingsComponents(unittest.TestCase):
    """Verifies VitreSettingCard, VitreSettingRow, and VitreColorButton."""

    def test_setting_row_and_card(self):
        btn = VitreButton("Action")
        row = VitreSettingRow(
            title="Appearance Theme",
            description="Select color palette and acrylic style",
            icon="palette",
            control=btn
        )
        self.assertEqual(row.title_label.text(), "Appearance Theme")
        self.assertEqual(row.desc_label.text(), "Select color palette and acrylic style")
        self.assertEqual(row.control, btn)

        card = VitreSettingCard("General Settings")
        self.assertEqual(card.title, "General Settings")
        card.add_setting(row)
        self.assertEqual(len(card.rows), 1)

        # Add second row to test separator creation
        row2 = VitreSettingRow(title="Row 2")
        card.add_setting(row2)
        self.assertEqual(len(card.rows), 2)
        self.assertEqual(len(card._separators), 1)

        # Apply palette without error
        card.apply_palette(VitreTheme.palette(is_dark=True))
        card.apply_palette(VitreTheme.palette(is_dark=False))

    def test_color_button(self):
        cb = VitreColorButton(initial_color="#ff0000", show_label=True)
        self.assertEqual(cb.color, "#ff0000")
        self.assertIn("#FF0000", cb.label.text())

        changed_colors = []
        cb.color_changed.connect(lambda c: changed_colors.append(c))
        cb.set_color("#00ff00")
        self.assertEqual(cb.color, "#00ff00")
        self.assertEqual(len(changed_colors), 1)
        self.assertEqual(changed_colors[0], "#00ff00")


if __name__ == "__main__":
    unittest.main()
