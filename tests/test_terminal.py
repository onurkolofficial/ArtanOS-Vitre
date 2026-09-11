"""
Vitre Terminal - Comprehensive Unit Test Suite
Tests configuration, themes, PTY sessions, VT100 parser, tab view, settings dialog, and main window.
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon

from src.vitre_terminal.config import TerminalConfig, terminal_config, DEFAULT_CONFIG
from src.vitre_terminal.themes import BUILTIN_THEMES, ThemeResolver
from src.vitre_terminal.vt_parser import TerminalBuffer, VtParser, TerminalChar, TerminalLine
from src.vitre_terminal.terminal_widget import TerminalWidget, TerminalSearchBar
from src.vitre_terminal.tab_bar import VitreTabBar, TabItemWidget
from src.vitre_terminal.tab_view import VitreTabView, TerminalPaneContainer
from src.vitre_terminal.settings_dialog import TerminalSettingsDialog
from src.vitre_terminal.window import TerminalWindow


class TestVitreTerminal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if not cls.app:
            cls.app = QApplication(sys.argv)

    def test_terminal_config(self):
        """Tests configuration loading, setting, and subscriber notification."""
        cfg = TerminalConfig()
        initial_font_size = cfg.font_size
        
        # Test property access
        self.assertIsInstance(cfg.font_family, str)
        self.assertIsInstance(cfg.font_size, int)
        self.assertIsInstance(cfg.theme_name, str)
        self.assertIsInstance(cfg.opacity, float)
        self.assertIsInstance(cfg.cursor_shape, str)

        # Test subscriber notification
        notified = []
        def on_change(k, v):
            notified.append((k, v))

        cfg.subscribe(on_change)
        cfg.set("font_size", 18, auto_save=False)
        self.assertEqual(cfg.font_size, 18)
        self.assertIn(("font_size", 18), notified)

        # Test shell & dir resolution
        shell = cfg.get_resolved_shell()
        self.assertTrue(len(shell) > 0)
        wdir = cfg.get_resolved_working_dir()
        self.assertTrue(len(wdir) > 0)

        # Reset to initial
        cfg.set("font_size", initial_font_size, auto_save=False)

    def test_themes_and_resolver(self):
        """Tests built-in themes, ANSI 16 palette generation, and TrueColor parsing."""
        self.assertIn("vitre-dark", BUILTIN_THEMES)
        self.assertIn("vitre-cyberpunk", BUILTIN_THEMES)
        self.assertIn("dracula", BUILTIN_THEMES)
        self.assertIn("nord", BUILTIN_THEMES)
        self.assertIn("monokai", BUILTIN_THEMES)
        self.assertIn("matrix-green", BUILTIN_THEMES)

        theme = ThemeResolver.get_theme("vitre-dark")
        self.assertEqual(theme["id"], "vitre-dark")

        ansi_colors = ThemeResolver.get_ansi_colors(theme)
        self.assertEqual(len(ansi_colors), 16)
        for col in ansi_colors:
            self.assertIsInstance(col, QColor)
            self.assertTrue(col.isValid())

        pal = ThemeResolver.get_palette_qcolors(theme)
        self.assertIn("background", pal)
        self.assertIn("foreground", pal)
        self.assertIn("cursor", pal)
        self.assertIn("selection", pal)

    def test_terminal_buffer_and_vt_parser(self):
        """Tests ANSI parser, cursor positioning, SGR formatting, and buffer scrolling."""
        buf = TerminalBuffer(cols=80, rows=24)
        parser = VtParser(buf)
        
        bell_called = [False]
        buf.on_bell = lambda: bell_called.__setitem__(0, True)

        title_called = []
        buf.on_title_changed = lambda t: title_called.append(t)

        # 1. Plain text feed
        parser.feed_text("Hello Vitre Terminal!\r\n")
        self.assertIn("Hello Vitre Terminal!", buf.get_full_plain_text())

        # 2. ANSI Bold & Color SGR
        # \x1b[1;32m -> Bold Green
        parser.feed_text("\x1b[1;32mSUCCESS\x1b[0m\r\n")
        full_text = buf.get_full_plain_text()
        self.assertIn("SUCCESS", full_text)

        # 3. 24-bit TrueColor RGB
        # \x1b[38;2;56;189;248m -> Artan Linux Cyan
        parser.feed_text("\x1b[38;2;56;189;248mCYAN_TEXT\x1b[0m\r\n")
        self.assertIn("CYAN_TEXT", buf.get_full_plain_text())

        # 4. Cursor movement & Clear Screen
        parser.feed_text("\x1b[2J")  # Clear screen
        self.assertEqual(buf.cursor_x, 0)
        self.assertEqual(buf.cursor_y, 0)

        # 5. Bell character
        parser.feed_text("\a")
        self.assertTrue(bell_called[0])

        # 6. OSC Title sequence
        parser.feed_text("\x1b]0;Artan Linux Workspace\x07")
        self.assertIn("Artan Linux Workspace", title_called)

    def test_tab_bar_and_tab_view(self):
        """Tests VitreTabBar and VitreTabView creation, switching, and splitting."""
        tab_view = VitreTabView()
        
        # Create tabs
        t1 = tab_view.create_tab(title="Tab 1")
        t2 = tab_view.create_tab(title="Tab 2")
        self.assertEqual(tab_view.tab_bar.get_tab_count(), 2)

        # Switch tab
        tab_view.switch_to_tab(t1)
        self.assertEqual(tab_view.tab_bar.active_tab_id, t1)

        # Next / Prev tab
        tab_view.switch_next_tab()
        self.assertEqual(tab_view.tab_bar.active_tab_id, t2)
        tab_view.switch_prev_tab()
        self.assertEqual(tab_view.tab_bar.active_tab_id, t1)

        # Split feature removed — container should stay single terminal
        container = tab_view.tab_containers[t1]
        self.assertEqual(len(container.terminals), 1)

        # Close tab
        tab_view.close_tab(t2)
        self.assertEqual(tab_view.tab_bar.get_tab_count(), 1)

    def test_settings_dialog(self):
        """Tests TerminalSettingsDialog instantiation and controls."""
        dlg = TerminalSettingsDialog()
        self.assertEqual(dlg.tabs.count(), 4)
        
        # Verify Typography controls
        self.assertGreater(dlg.size_spin.value(), 0)
        dlg.size_spin.setValue(16)
        self.assertEqual(terminal_config.font_size, 16)

        # Verify Theme cards
        self.assertTrue("vitre-dark" in dlg.theme_cards or "linos-dark" in dlg.theme_cards)
        self.assertTrue("vitre-cyberpunk" in dlg.theme_cards or "linos-cyberpunk" in dlg.theme_cards)

        # Verify Opacity slider
        dlg.opacity_slider.setValue(90)
        self.assertEqual(terminal_config.opacity, 0.90)

    def test_multimodal_icon_helper(self):
        """Tests IconHelper with SVG names, Emojis, and vector fallbacks."""
        from src.vitre_terminal.icon_helper import IconHelper

        # 1. Standard SVGs
        pm_term = IconHelper.pixmap("terminal", "#38bdf8", 16)
        self.assertFalse(pm_term.isNull())
        self.assertEqual(pm_term.width(), 16)

        pm_settings = IconHelper.pixmap("settings", "#ffffff", 24)
        self.assertFalse(pm_settings.isNull())

        # 2. Emoji rendering
        pm_emoji = IconHelper.pixmap("💻", "#38bdf8", 20)
        self.assertFalse(pm_emoji.isNull())
        self.assertEqual(pm_emoji.width(), 20)

        pm_gear = IconHelper.pixmap("⚙️", "#e2e8f0", 18)
        self.assertFalse(pm_gear.isNull())

        # 3. QIcon wrappers
        ic = IconHelper.icon("terminal")
        self.assertIsInstance(ic, QIcon)
        self.assertFalse(ic.isNull())

    def test_terminal_window_creation(self):
        """Tests TerminalWindow instantiation, header buttons, and shortcuts."""
        win = TerminalWindow()
        self.assertIsNotNone(win.titlebar)
        self.assertIsNotNone(win.tab_view)
        self.assertIsNotNone(win.settings_btn)
        # Split buttons removed per new spec
        self.assertIsNone(win.split_h_btn)
        self.assertIsNone(win.split_v_btn)
        self.assertIsNotNone(win.search_btn)
        self.assertIsNotNone(win.quick_cmd_btn)

        # Verify buttons have icons
        self.assertFalse(win.settings_btn.icon().isNull())
        self.assertFalse(win.search_btn.icon().isNull())
        self.assertFalse(win.quick_cmd_btn.icon().isNull())

        # Verify initial tab exists
        self.assertGreaterEqual(win.tab_view.tab_bar.get_tab_count(), 1)
        win.close()

    def test_create_terminal_widget_and_buttons(self):
        """Tests embeddable create_terminal_widget, action buttons and grid resizing."""
        from src.vitre_terminal.window import create_terminal_widget

        w = create_terminal_widget()
        self.assertIsInstance(w, VitreTabView)
        self.assertIsNotNone(w.tab_bar.settings_btn)
        self.assertIsNone(w.tab_bar.split_h_btn)
        self.assertIsNone(w.tab_bar.split_v_btn)
        self.assertIsNotNone(w.tab_bar.search_btn)
        self.assertIsNotNone(w.tab_bar.quick_cmd_btn)

        # Verify buttons have valid icons
        self.assertFalse(w.tab_bar.settings_btn.icon().isNull())
        self.assertFalse(w.tab_bar.search_btn.icon().isNull())
        self.assertFalse(w.tab_bar.quick_cmd_btn.icon().isNull())

        # Test terminal resize and grid recalculation
        term = w.get_active_terminal()
        self.assertIsNotNone(term)
        w.resize(1000, 600)
        w.show()
        QApplication.processEvents()

        initial_cols = term.buffer.cols
        initial_rows = term.buffer.rows
        self.assertGreater(initial_cols, 20)
        self.assertGreater(initial_rows, 10)

        # Resize to larger dimensions
        w.resize(1200, 800)
        QApplication.processEvents()
        term.resizeEvent(None)
        self.assertGreaterEqual(term.buffer.cols, initial_cols)
        self.assertGreaterEqual(term.buffer.rows, initial_rows)

        w.close()

    def test_terminal_search_highlight_lifecycle(self):
        """Tests search bar activation, highlight detection, clearing on close and after clear screen."""
        term = TerminalWidget()
        term.resize(800, 600)
        term.show()
        # Feed text
        term.parser.feed_text("echo 'hello vitre world'\r\nwelcome to vitre terminal\r\n")

        # Open search bar and search for "vitre"
        term.search_bar.show_and_focus()
        term.search_bar.input_edit.setText("vitre")
        term._perform_search("vitre", False)

        self.assertTrue(term.search_bar.isVisible())
        self.assertGreater(len(term.search_matches), 0)
        # Matches should register in _is_cell_search_match
        first_match_line, s_col, e_col = term.search_matches[0]
        self.assertTrue(term._is_cell_search_match(first_match_line, s_col))

        # Close search bar
        term.search_bar._on_close()
        self.assertFalse(term.search_bar.isVisible())
        self.assertEqual(len(term.search_matches), 0)
        self.assertEqual(term.search_query, "")
        self.assertFalse(term._is_cell_search_match(first_match_line, s_col))

        # Test screen clear command: \x1b[2J\x1b[H
        term.parser.feed_text("\x1b[2J\x1b[H")
        self.assertFalse(term._is_cell_search_match(0, 0))
        self.assertEqual(len(term.search_matches), 0)

        term.close()


if __name__ == "__main__":
    unittest.main()
