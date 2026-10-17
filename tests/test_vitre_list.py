# -*- coding: utf-8 -*-
"""
Unit Tests for QVitreList & QVitreListItem (Vitre UI List Component)
Verifies:
- Android ListView-style data management (set_items, add_item, remove, clear)
- Custom item builder delegate (view factory)
- Click events and signal emission
- Empty state view behavior (text, icon, custom empty widget)
- Theme changes & palette propagation
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QLabel, QWidget
from PySide6.QtCore import Qt, QPoint, QEvent
from PySide6.QtGui import QMouseEvent

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    QVitreList, VitreList, QVitreListItem, VitreListItem,
    QVitreCard, VitreTheme, ThemeMode
)


class TestVitreList(unittest.TestCase):
    """Test suite for QVitreList."""

    def test_empty_list_state(self):
        lst = QVitreList(empty_text="Henüz öğe yok", empty_icon="history")
        lst.resize(250, 400)
        lst.show()
        app.processEvents()

        self.assertEqual(lst.count(), 0)
        self.assertEqual(len(lst), 0)
        self.assertFalse(lst.empty_widget.isHidden())
        self.assertTrue(lst.empty_widget.isVisible())
        self.assertEqual(lst._empty_text_lbl.text(), "Henüz öğe yok")
        lst.close()

    def test_default_item_rendering_and_data_extraction(self):
        lst = QVitreList()
        items = [
            "Plain String Item",
            {"title": "Card Title", "subtitle": "Details here", "badge": "Active", "meta": "12:00"},
            {"expression": "42 * 2", "result": "84"}
        ]
        lst.set_items(items)
        self.assertEqual(lst.count(), 3)
        self.assertTrue(lst.empty_widget.isHidden())

        # Check widget 0 (plain string)
        w0 = lst.widget_at(0)
        self.assertIsInstance(w0, QVitreListItem)
        self.assertEqual(w0.title_lbl.text(), "Plain String Item")

        # Check widget 1 (dict with metadata)
        w1 = lst.widget_at(1)
        self.assertEqual(w1.title_lbl.text(), "Card Title")
        self.assertEqual(w1.subtitle_lbl.text(), "Details here")
        self.assertIsNotNone(w1.badge)
        self.assertEqual(w1.badge.text(), "Active")
        self.assertEqual(w1.meta_lbl.text(), "12:00")

        # Check widget 2 (expression / result)
        w2 = lst.widget_at(2)
        self.assertEqual(w2.title_lbl.text(), "42 * 2")
        self.assertEqual(w2.subtitle_lbl.text(), "84")
        lst.close()

    def test_custom_item_builder(self):
        """Tests Android ListView-style custom item view factory."""
        def my_builder(item, index, parent):
            card = QVitreCard(parent=parent, hoverable=True)
            card.setObjectName(f"customCard_{index}")
            lbl = QLabel(f"Row {index}: {item}", card)
            lbl.setObjectName("customLbl")
            return card

        lst = QVitreList(item_builder=my_builder)
        lst.set_items(["Apple", "Banana", "Cherry"])
        self.assertEqual(lst.count(), 3)

        w0 = lst.widget_at(0)
        self.assertEqual(w0.objectName(), "customCard_0")
        lbl0 = w0.findChild(QLabel, "customLbl")
        self.assertIsNotNone(lbl0)
        self.assertEqual(lbl0.text(), "Row 0: Apple")
        lst.close()

    def test_item_click_signal(self):
        """Verifies item_clicked(item, index) emission."""
        clicked_records = []
        lst = QVitreList()
        lst.item_clicked.connect(lambda it, idx: clicked_records.append((it, idx)))

        lst.set_items(["Item A", "Item B"])
        lst.resize(250, 400)
        lst.show()
        app.processEvents()

        # Trigger click on first widget (inherits QVitreCard)
        w0 = lst.widget_at(0)
        w0.clicked.emit()
        app.processEvents()

        self.assertEqual(len(clicked_records), 1)
        self.assertEqual(clicked_records[0], ("Item A", 0))

        # Trigger click on second widget
        w1 = lst.widget_at(1)
        w1.clicked.emit()
        app.processEvents()

        self.assertEqual(len(clicked_records), 2)
        self.assertEqual(clicked_records[1], ("Item B", 1))
        lst.close()

    def test_custom_widget_click_event_filter(self):
        """Verifies click detection for widgets without a native clicked signal."""
        def plain_builder(item, index, parent):
            lbl = QLabel(f"Plain {item}", parent)
            return lbl

        clicked_records = []
        lst = QVitreList(item_builder=plain_builder)
        lst.item_clicked.connect(lambda it, idx: clicked_records.append((it, idx)))
        lst.set_items(["First", "Second"])
        lst.resize(250, 400)
        lst.show()
        app.processEvents()

        w0 = lst.widget_at(0)
        # Simulate click through mouse events
        press_ev = QMouseEvent(QEvent.MouseButtonPress, QPoint(5, 5), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        release_ev = QMouseEvent(QEvent.MouseButtonRelease, QPoint(5, 5), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        app.sendEvent(w0, press_ev)
        app.sendEvent(w0, release_ev)
        app.processEvents()

        self.assertEqual(len(clicked_records), 1)
        self.assertEqual(clicked_records[0], ("First", 0))
        lst.close()

    def test_dynamic_data_mutations(self):
        """Verifies add_item, insert_item, remove_item, remove_at, clear."""
        lst = QVitreList()
        lst.add_item("Alpha")
        lst.add_item("Gamma")
        self.assertEqual(lst.get_items(), ["Alpha", "Gamma"])

        # Insert
        lst.insert_item(1, "Beta")
        self.assertEqual(lst.get_items(), ["Alpha", "Beta", "Gamma"])

        # Remove at
        removed = lst.remove_at(1)
        self.assertEqual(removed, "Beta")
        self.assertEqual(lst.get_items(), ["Alpha", "Gamma"])

        # Remove item
        found = lst.remove_item("Alpha")
        self.assertTrue(found)
        self.assertEqual(lst.get_items(), ["Gamma"])

        # Clear
        lst.clear()
        self.assertEqual(lst.count(), 0)
        self.assertTrue(lst.empty_widget.isVisible() or not lst.empty_widget.isHidden())
        lst.close()

    def test_custom_empty_widget(self):
        """Verifies set_empty_widget support."""
        lst = QVitreList()
        custom_empty = QLabel("Custom Empty Screen")
        custom_empty.setObjectName("myCustomEmpty")
        lst.set_empty_widget(custom_empty)

        self.assertEqual(lst.empty_widget, custom_empty)
        self.assertFalse(custom_empty.isHidden())

        lst.add_item("Something")
        self.assertTrue(custom_empty.isHidden())
        lst.close()

    def test_theme_propagation(self):
        """Verifies set_theme propagates to child cards."""
        lst = QVitreList()
        lst.set_items([{"title": "Item 1"}, {"title": "Item 2"}])

        lst.set_theme(False)  # Light theme
        self.assertFalse(lst._is_dark)
        w0 = lst.widget_at(0)
        self.assertFalse(w0._is_dark)

        lst.set_theme(True)   # Dark theme
        self.assertTrue(lst._is_dark)
        self.assertTrue(w0._is_dark)
        lst.close()

    def test_list_items_aligned_top_across_updates(self):
        """Verifies that items stay packed at the top and do not center vertically upon sequential updates."""
        lst = QVitreList()
        lst.resize(250, 480)
        lst.show()

        # Update 1
        lst.set_items(["Item 1"])
        app.processEvents()
        self.assertEqual(lst.widget_at(0).y(), 4)

        # Update 2
        lst.set_items(["New Item 0", "Item 1"])
        app.processEvents()
        self.assertEqual(lst.widget_at(0).y(), 4)
        self.assertGreater(lst.widget_at(1).y(), 4)

        # Update 3
        lst.set_items(["New Item 0", "Item 1", "Item 2"])
        app.processEvents()
        self.assertEqual(lst.widget_at(0).y(), 4)
        lst.close()

    def test_scrollbar_thickness_and_component(self):
        """Verifies default 8px scrollbar thickness in QVitreList."""
        from src.vitre_ui.scrollbar import QVitreScrollBar
        lst = QVitreList(scrollbar_thickness=8)
        self.assertIsInstance(lst._v_scrollbar, QVitreScrollBar)
        self.assertEqual(lst._v_scrollbar._thickness, 8)
        self.assertIn("width: 8px", lst._v_scrollbar.styleSheet())
        lst.close()


if __name__ == "__main__":
    unittest.main()
