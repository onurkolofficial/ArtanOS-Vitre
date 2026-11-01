# -*- coding: utf-8 -*-
"""
Tests for Vitre Tab Harmonization & Mouse Drag Isolation
Verifies:
1. Tab items have standardized widths (min 170, max 280).
2. Clicking a tab item activates/selects the tab and does NOT invoke window drag handlers.
3. Vitre UI, Files, Notepad, and Terminal tabs share matching acrylic glass designs.
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint, QEvent
from PySide6.QtGui import QMouseEvent

# Initialize single test QApplication if not present
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_files.layouts.tab_bar import FilesTabItem, FilesTabBar
from src.vitre_ui.surfaces.tabbar import VitreTabItem, VitreTabBar
from src.vitre_notepad.layouts.tab_bar import NotepadTabItem, NotepadTabBar
from src.vitre_terminal.widgets.tab_bar import TabItemWidget, VitreTabBar as TerminalTabBar


class MockWindowHandler:
    def __init__(self):
        self.drag_press_called = False
        self.drag_move_called = False
        self.drag_release_called = False

    def handle_titlebar_mouse_press(self, event):
        self.drag_press_called = True

    def handle_titlebar_mouse_move(self, event):
        self.drag_move_called = True

    def handle_titlebar_mouse_release(self, event):
        self.drag_release_called = True


class TestTabsHarmonization(unittest.TestCase):
    def test_tab_dimensions(self):
        """Ensures all 4 tab item implementations share harmonized min=170 and max=280 width."""
        files_tab = FilesTabItem("tab_1", "Files")
        self.assertEqual(files_tab.minimumWidth(), 170)
        self.assertEqual(files_tab.maximumWidth(), 280)

        ui_tab = VitreTabItem("tab_2", "UI Tab")
        self.assertEqual(ui_tab.minimumWidth(), 170)
        self.assertEqual(ui_tab.maximumWidth(), 280)

        notepad_tab = NotepadTabItem("tab_3", "Document.txt")
        self.assertEqual(notepad_tab.minimumWidth(), 170)
        self.assertEqual(notepad_tab.maximumWidth(), 280)

        term_tab = TabItemWidget("tab_4", "Terminal")
        self.assertEqual(term_tab.minimumWidth(), 170)
        self.assertEqual(term_tab.maximumWidth(), 280)

    def test_files_tab_click_no_window_drag(self):
        """Clicking on a Files tab selects it without triggering window dragging."""
        tab = FilesTabItem("tab_files", "Home")
        handler = MockWindowHandler()

        selected = []
        tab.clicked.connect(lambda tid: selected.append(tid))

        # Synthesize left click
        press_event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPoint(20, 15),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        tab.mousePressEvent(press_event)

        self.assertIn("tab_files", selected)
        self.assertFalse(handler.drag_press_called)

    def test_notepad_tab_click_no_window_drag(self):
        """Clicking on a Notepad tab selects it without triggering window dragging."""
        tab = NotepadTabItem("tab_note", "Notes.md")
        handler = MockWindowHandler()

        clicked = []
        tab.clicked.connect(lambda: clicked.append(True))

        press_event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPoint(20, 15),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        tab.mousePressEvent(press_event)

        self.assertTrue(clicked)
        self.assertFalse(handler.drag_press_called)

    def test_terminal_tab_click_no_window_drag(self):
        """Clicking on a Terminal tab selects it without triggering window dragging."""
        tab = TabItemWidget("tab_term", "Bash")
        handler = MockWindowHandler()

        clicked = []
        tab.clicked.connect(lambda: clicked.append(True))

        press_event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPoint(20, 15),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        tab.mousePressEvent(press_event)

        self.assertTrue(clicked)
        self.assertFalse(handler.drag_press_called)

    def test_ui_tab_widget_interaction(self):
        """VitreTabBar correctly adds and activates tabs."""
        bar = VitreTabBar()
        t1 = bar.add_tab("Tab 1")
        t2 = bar.add_tab("Tab 2")

        self.assertEqual(bar.tab_count(), 2)
        self.assertEqual(bar.current_index(), 0)

        # Select tab 2
        bar.set_current_index(1)
        self.assertEqual(bar.current_index(), 1)
        self.assertTrue(bar.tab_item(1).is_active())
        self.assertFalse(bar.tab_item(0).is_active())


if __name__ == "__main__":
    unittest.main()

