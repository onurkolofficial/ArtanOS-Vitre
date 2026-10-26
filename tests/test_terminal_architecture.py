# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Terminal Clean Architecture Verification.
Verifies the new modular architecture:
- core/constants (Enums, metrics, configuration defaults)
- core/vt_parser & core/themes (Escape sequences, buffer management, color palettes)
- data/models (TerminalTabModel, QuickCommandItem serialization/deserialization)
- data/storage (TerminalStorage atomic JSON operations & subscriber notification)
- controllers/terminal_controller (Tab lifecycle, orchestration, session persistence)
"""

import os
import sys
import unittest
import tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_terminal.core import (
    APP_ID, APP_TITLE, APP_VERSION,
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT,
    CursorShape, BellMode, WorkingDirMode,
    DEFAULT_CONFIG, DEFAULT_QUICK_COMMANDS, SHORTCUTS_MAP,
    VtParser, TerminalBuffer, ThemeResolver, BUILTIN_THEMES
)
from src.vitre_terminal.data import (
    TerminalTabModel, QuickCommandItem, TerminalStorage
)
from src.vitre_terminal.controllers import TerminalController


class TestTerminalCore(unittest.TestCase):
    """Verifies core constants, VT parser, and theme resolver."""

    def test_constants_and_enums(self):
        self.assertEqual(APP_ID, "vitre-terminal")
        self.assertIn("Terminal", APP_TITLE)
        self.assertGreater(DEFAULT_WIDTH, MIN_WIDTH)
        self.assertGreater(DEFAULT_HEIGHT, MIN_HEIGHT)

        self.assertEqual(CursorShape.BEAM.value, "beam")
        self.assertEqual(CursorShape.BLOCK.value, "block")
        self.assertEqual(BellMode.VISUAL.value, "visual")
        self.assertEqual(WorkingDirMode.HOME.value, "home")

        self.assertIn("font_family", DEFAULT_CONFIG)
        self.assertIn("theme", DEFAULT_CONFIG)
        self.assertIn("cursor_shape", DEFAULT_CONFIG)
        self.assertGreaterEqual(len(DEFAULT_QUICK_COMMANDS), 4)
        self.assertGreaterEqual(len(SHORTCUTS_MAP), 10)

    def test_vt_parser_and_buffer(self):
        buf = TerminalBuffer(cols=80, rows=24)
        parser = VtParser(buf)

        # Feed regular text
        parser.feed_text("Hello Vitre Terminal!\r\nSecond line.\r\n")
        full_text = buf.get_full_plain_text()
        self.assertIn("Hello Vitre Terminal!", full_text)
        self.assertIn("Second line.", full_text)

        # Feed ANSI color escape sequence: Red text \033[31m
        parser.feed_text("\033[31mRed Text\033[0m")
        full_text2 = buf.get_full_plain_text()
        self.assertIn("Red Text", full_text2)

    def test_theme_resolver(self):
        self.assertIn("vitre-dark", BUILTIN_THEMES)
        self.assertIn("monokai", BUILTIN_THEMES)
        self.assertIn("dracula", BUILTIN_THEMES)

        resolver = ThemeResolver()
        dark_theme = resolver.get_theme("vitre-dark")
        self.assertIsNotNone(dark_theme)
        self.assertIn("background", dark_theme)
        self.assertIn("foreground", dark_theme)
        self.assertIn("cursor", dark_theme)


class TestTerminalData(unittest.TestCase):
    """Verifies tab/command data models and atomic storage persistence."""

    def test_tab_model(self):
        tab = TerminalTabModel(
            tab_id="tab-123",
            title="My Bash",
            working_dir="/home/artan",
            command="bash",
            is_active=True,
            pid=4200
        )
        self.assertEqual(tab.tab_id, "tab-123")
        self.assertEqual(tab.title, "My Bash")
        self.assertEqual(tab.pid, 4200)

        data = tab.to_dict()
        self.assertEqual(data["tab_id"], "tab-123")
        self.assertEqual(data["working_dir"], "/home/artan")

        restored = TerminalTabModel.from_dict(data)
        self.assertEqual(restored.tab_id, tab.tab_id)
        self.assertEqual(restored.title, tab.title)
        self.assertEqual(restored.working_dir, tab.working_dir)
        self.assertEqual(restored.command, tab.command)
        self.assertEqual(restored.pid, tab.pid)

    def test_command_model(self):
        cmd = QuickCommandItem(
            id="htop",
            title="System Monitor",
            command="htop\n",
            icon_name="sliders"
        )
        d = cmd.to_dict()
        self.assertEqual(d["id"], "htop")
        self.assertEqual(d["command"], "htop\n")

        restored = QuickCommandItem.from_dict(d)
        self.assertEqual(restored.id, "htop")
        self.assertEqual(restored.title, "System Monitor")

    def test_storage_atomic_persistence_and_events(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_file = Path(tmp_dir) / "test_terminal.json"
            storage = TerminalStorage(config_path=cfg_file)

            # Check defaults
            self.assertEqual(storage.font_size, 13)
            self.assertEqual(storage.cursor_shape, "beam")

            # Update settings and verify auto-save
            storage.font_size = 15
            storage.theme = "dracula"
            self.assertTrue(cfg_file.exists())

            # Load into fresh storage instance to verify disk persistence
            storage2 = TerminalStorage(config_path=cfg_file)
            self.assertEqual(storage2.font_size, 15)
            self.assertEqual(storage2.theme, "dracula")

            # Test subscription event notification
            notifications = []
            storage.subscribe(lambda k, v: notifications.append((k, v)))
            storage.set("cursor_shape", "underline")

            self.assertEqual(len(notifications), 1)
            self.assertEqual(notifications[0], ("cursor_shape", "underline"))


class TestTerminalController(unittest.TestCase):
    """Verifies TerminalController orchestration and tab lifecycle."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.storage = TerminalStorage(config_path=Path(self.temp_dir.name) / "ctrl_test.json")
        self.controller = TerminalController(storage=self.storage)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_tab_creation_and_switching(self):
        tab1 = self.controller.create_tab(title="Tab 1")
        self.assertEqual(self.controller.tab_count(), 1)
        self.assertEqual(self.controller.active_tab_id, tab1.tab_id)

        tab2 = self.controller.create_tab(title="Tab 2")
        self.assertEqual(self.controller.tab_count(), 2)
        self.assertEqual(self.controller.active_tab_id, tab2.tab_id)

        # Switch back to Tab 1
        success = self.controller.switch_tab(tab1.tab_id)
        self.assertTrue(success)
        self.assertEqual(self.controller.active_tab_id, tab1.tab_id)

        # Next / Prev switching
        next_id = self.controller.switch_next()
        self.assertEqual(next_id, tab2.tab_id)
        prev_id = self.controller.switch_prev()
        self.assertEqual(prev_id, tab1.tab_id)

    def test_tab_closing_and_batch_operations(self):
        t1 = self.controller.create_tab(title="T1")
        t2 = self.controller.create_tab(title="T2")
        t3 = self.controller.create_tab(title="T3")
        self.assertEqual(self.controller.tab_count(), 3)

        # Close right tabs of T1
        self.controller.close_right_tabs(t1.tab_id)
        self.assertEqual(self.controller.tab_count(), 1)
        self.assertEqual(self.controller.active_tab_id, t1.tab_id)

        # Add tabs again and test close_other_tabs
        t4 = self.controller.create_tab(title="T4")
        t5 = self.controller.create_tab(title="T5")
        self.assertEqual(self.controller.tab_count(), 3)

        self.controller.close_other_tabs(t4.tab_id)
        self.assertEqual(self.controller.tab_count(), 1)
        self.assertEqual(self.controller.active_tab_id, t4.tab_id)

        # Close last tab
        all_closed = []
        self.controller.all_tabs_closed.connect(lambda: all_closed.append(True))
        self.controller.close_tab(t4.tab_id)
        self.assertEqual(self.controller.tab_count(), 0)
        self.assertEqual(len(all_closed), 1)

    def test_session_state_save_and_restore(self):
        self.controller.create_tab(title="Session 1", working_dir="/tmp")
        self.controller.create_tab(title="Session 2", working_dir="/home")
        self.assertEqual(self.controller.tab_count(), 2)

        state = self.controller.save_session_state()
        self.assertIn("tabs", state)
        self.assertEqual(len(state["tabs"]), 2)

        # Fresh controller
        ctrl2 = TerminalController(storage=self.storage)
        ctrl2.restore_session_state(state)
        self.assertEqual(ctrl2.tab_count(), 2)
        titles = [t.title for t in ctrl2.tabs]
        self.assertIn("Session 1", titles)
        self.assertIn("Session 2", titles)


if __name__ == "__main__":
    unittest.main()
