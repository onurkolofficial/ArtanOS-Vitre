# -*- coding: utf-8 -*-
"""
Vitre UI - VitreLayout, VitreSpacer & Dynamic Element ID Test Suite.
Verifies that:
- VitreLayout and its subclasses (VitreRow, VitreColumn, VitreGrid, VitreStack)
  operate seamlessly with native Qt layout mechanisms and fluid margin/spacing helpers.
- VitreSpacer creates clean visual gaps, fixed spacers, expanding stretchers, and hairline dividers.
- Vitre<ELEMENT>.getId(id) provides type-safe, dynamic widget lookup across all UI controls and surfaces.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import Qt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    VitreLayout,
    VitreRow,
    VitreColumn,
    VitreGrid,
    VitreStack,
    VitreGridLayout,
    VitreStackedLayout,
    VitreSpacer,
    VitreElement,
    VitreRegistry,
    VitreButton,
    VitreInput,
    VitreText,
    VitreCheckbox,
    VitreCard,
    VitreSurface,
)


class TestVitreElementIdSystem(unittest.TestCase):
    """Verifies the dynamic element ID registration and type-safe query system."""

    def setUp(self):
        VitreRegistry.clear()
        self.parent = QWidget()

    def tearDown(self):
        self.parent.deleteLater()
        VitreRegistry.clear()

    def test_id_registration_via_constructor(self):
        """Elements initialized with an ID must be queryable via Vitre<ELEMENT>.getId."""
        btn = VitreButton("Save", id="btn_save", parent=self.parent)
        self.assertEqual(btn.id, "btn_save")
        self.assertEqual(btn.objectName(), "btn_save")

        # Class lookup
        found = VitreButton.getId("btn_save")
        self.assertIs(found, btn)

        # Base element lookup
        found_base = VitreElement.getId("btn_save")
        self.assertIs(found_base, btn)

    def test_type_filtering_on_get_id(self):
        """Vitre<ELEMENT>.getId must return None if the registered ID belongs to another type."""
        btn = VitreButton("Action", id="action_elem", parent=self.parent)

        # VitreButton matches
        self.assertIs(VitreButton.getId("action_elem"), btn)

        # VitreInput query must reject button
        self.assertIsNone(VitreInput.getId("action_elem"))

        # VitreText query must reject button
        self.assertIsNone(VitreText.getId("action_elem"))

    def test_id_mutation_updates_registry(self):
        """Mutating element.id updates the registry key and synchronizes Qt objectName."""
        inp = VitreInput(id="search_box", parent=self.parent)
        self.assertIs(VitreInput.getId("search_box"), inp)

        # Rename ID
        inp.id = "global_search"
        self.assertEqual(inp.id, "global_search")
        self.assertEqual(inp.objectName(), "global_search")
        self.assertIsNone(VitreInput.getId("search_box"))
        self.assertIs(VitreInput.getId("global_search"), inp)

        # Clear ID
        inp.id = None
        self.assertIsNone(inp.id)
        self.assertIsNone(VitreInput.getId("global_search"))

    def test_instance_get_id_behavior(self):
        """Calling widget.getId() returns its own ID, while widget.getId('target') queries registry."""
        btn = VitreButton("Click", id="main_btn", parent=self.parent)
        inp = VitreInput(id="main_input", parent=self.parent)

        # Zero-arg returns own id
        self.assertEqual(btn.getId(), "main_btn")
        self.assertEqual(inp.getId(), "main_input")

        # 1-arg queries registry with type check
        self.assertIs(btn.getId("main_btn"), btn)
        self.assertIsNone(btn.getId("main_input"))  # Expected VitreButton, found VitreInput

    def test_multiple_distinct_elements(self):
        """Multiple distinct elements can be queried reliably."""
        btn = VitreButton("Submit", id="form_submit", parent=self.parent)
        txt = VitreText("Status", id="form_status", parent=self.parent)
        chk = VitreCheckbox("Agree", id="form_agree", parent=self.parent)
        card = VitreCard(id="profile_card", parent=self.parent)

        self.assertIs(VitreButton.getId("form_submit"), btn)
        self.assertIs(VitreText.getId("form_status"), txt)
        self.assertIs(VitreCheckbox.getId("form_agree"), chk)
        self.assertIs(VitreCard.getId("profile_card"), card)

        self.assertTrue(VitreRegistry.has("form_submit"))
        self.assertTrue(VitreRegistry.has("form_status"))
        self.assertTrue(VitreRegistry.has("form_agree"))
        self.assertTrue(VitreRegistry.has("profile_card"))

    def test_widget_destruction_auto_unregisters(self):
        """When a Qt widget is destroyed, it should automatically be removed from the registry."""
        import shiboken6

        temp_widget = VitreButton("Temporary", id="temp_btn", parent=self.parent)
        self.assertIs(VitreButton.getId("temp_btn"), temp_widget)

        # Trigger Qt C++ destruction
        shiboken6.delete(temp_widget)
        QApplication.processEvents()

        # The element should no longer be returned
        self.assertIsNone(VitreButton.getId("temp_btn"))


class TestVitreSpacer(unittest.TestCase):
    """Verifies VitreSpacer behaviors and factory constructors."""

    def setUp(self):
        VitreRegistry.clear()
        self.parent = QWidget()

    def tearDown(self):
        self.parent.deleteLater()
        VitreRegistry.clear()

    def test_default_expanding_spacer(self):
        """Default VitreSpacer acts as an expanding layout stretch."""
        sp = VitreSpacer(parent=self.parent)
        self.assertEqual(sp.stretch_factor, 1)
        self.assertEqual(sp.sizePolicy().horizontalPolicy(), QWidget.sizePolicy(sp).Policy.Expanding)
        self.assertEqual(sp.sizePolicy().verticalPolicy(), QWidget.sizePolicy(sp).Policy.Expanding)

    def test_horizontal_fixed_spacer(self):
        """VitreSpacer.horizontal creates a fixed-width horizontal spacer."""
        sp = VitreSpacer.horizontal(24, id="h_spacer", parent=self.parent)
        self.assertEqual(sp.width_val, 24)
        self.assertEqual(sp.width(), 24)
        self.assertEqual(sp.sizePolicy().horizontalPolicy(), QWidget.sizePolicy(sp).Policy.Fixed)
        self.assertIs(VitreSpacer.getId("h_spacer"), sp)

    def test_vertical_fixed_spacer(self):
        """VitreSpacer.vertical creates a fixed-height vertical spacer."""
        sp = VitreSpacer.vertical(36, id="v_spacer", parent=self.parent)
        self.assertEqual(sp.height_val, 36)
        self.assertEqual(sp.height(), 36)
        self.assertEqual(sp.sizePolicy().verticalPolicy(), QWidget.sizePolicy(sp).Policy.Fixed)
        self.assertIs(VitreSpacer.getId("v_spacer"), sp)

    def test_fixed_2d_spacer(self):
        """VitreSpacer.fixed creates a fixed 2D spacing block."""
        sp = VitreSpacer.fixed(16, 20, parent=self.parent)
        self.assertEqual(sp.width_val, 16)
        self.assertEqual(sp.height_val, 20)
        self.assertEqual(sp.sizeHint().width(), 16)
        self.assertEqual(sp.sizeHint().height(), 20)

    def test_spacer_with_divider_line(self):
        """VitreSpacer with line=True enables divider mode."""
        sp = VitreSpacer.horizontal(20, line=True, parent=self.parent)
        self.assertTrue(sp.has_line)


class TestVitreLayout(unittest.TestCase):
    """Verifies VitreLayout container and subclass functionalities."""

    def setUp(self):
        VitreRegistry.clear()
        self.container = QWidget()

    def tearDown(self):
        self.container.deleteLater()
        VitreRegistry.clear()

    def test_layout_factories_and_orientation(self):
        """VitreLayout factory constructors produce appropriate box layout subclasses."""
        h_lay = VitreLayout.horizontal(self.container, spacing=10, id="main_row")
        self.assertIsInstance(h_lay, VitreRow)
        self.assertEqual(h_lay.spacing(), 10)
        self.assertIs(VitreLayout.getId("main_row"), h_lay)
        self.assertIs(VitreRow.getId("main_row"), h_lay)

        v_container = QWidget()
        v_lay = VitreLayout.vertical(v_container, spacing=14, id="main_col")
        self.assertIsInstance(v_lay, VitreColumn)
        self.assertEqual(v_lay.spacing(), 14)
        self.assertIs(VitreLayout.getId("main_col"), v_lay)
        self.assertIs(VitreColumn.getId("main_col"), v_lay)
        v_container.deleteLater()

        # Direct instantiation of VitreRow and VitreColumn
        direct_row = VitreRow(id="direct_row", spacing=8)
        self.assertIsInstance(direct_row, VitreLayout)
        self.assertIs(VitreRow.getId("direct_row"), direct_row)
        self.assertIs(VitreLayout.getId("direct_row"), direct_row)

        direct_col = VitreColumn(id="direct_col", spacing=12)
        self.assertIsInstance(direct_col, VitreLayout)
        self.assertIs(VitreColumn.getId("direct_col"), direct_col)
        self.assertIs(VitreLayout.getId("direct_col"), direct_col)

    def test_fluent_margins(self):
        """VitreLayout.set_margins must support all common forms."""
        lay = VitreRow(self.container)

        # Single integer (all 4 sides)
        lay.set_margins(12)
        m = lay.contentsMargins()
        self.assertEqual((m.left(), m.top(), m.right(), m.bottom()), (12, 12, 12, 12))

        # Horizontal, Vertical
        lay.set_margins(16, 8)
        m = lay.contentsMargins()
        self.assertEqual((m.left(), m.top(), m.right(), m.bottom()), (16, 8, 16, 8))

        # 4 integers (left, top, right, bottom)
        lay.set_margins(1, 2, 3, 4)
        m = lay.contentsMargins()
        self.assertEqual((m.left(), m.top(), m.right(), m.bottom()), (1, 2, 3, 4))

        # 4-tuple
        lay.set_margins((5, 6, 7, 8))
        m = lay.contentsMargins()
        self.assertEqual((m.left(), m.top(), m.right(), m.bottom()), (5, 6, 7, 8))

    def test_layout_element_composition_with_spacers(self):
        """Verifies [ELEMENT_1] [ELEMENT_2] ------[SPACER]------ [ELEMENT_3] workflow."""
        lay = VitreRow(self.container)

        elem1 = VitreButton("Elem 1", id="elem_1")
        elem2 = VitreButton("Elem 2", id="elem_2")
        elem3 = VitreButton("Elem 3", id="elem_3")

        lay.add_widget(elem1)
        lay.add_widget(elem2)
        spacer = lay.add_spacer(stretch=1, id="nav_spacer")
        lay.add_widget(elem3)

        self.assertIs(VitreButton.getId("elem_1"), elem1)
        self.assertIs(VitreButton.getId("elem_2"), elem2)
        self.assertIs(VitreSpacer.getId("nav_spacer"), spacer)
        self.assertIs(VitreButton.getId("elem_3"), elem3)

        # Check widgets property
        widgets = lay.widgets
        self.assertEqual(len(widgets), 4)
        self.assertIn(elem1, widgets)
        self.assertIn(elem2, widgets)
        self.assertIn(spacer, widgets)
        self.assertIn(elem3, widgets)

    def test_grid_and_stacked_layout(self):
        """VitreGrid and VitreStack integrate properly."""
        grid_container = QWidget()
        grid = VitreGrid(grid_container, spacing=8, id="grid_lay")
        self.assertIsInstance(grid, VitreGridLayout)
        self.assertIs(VitreGrid.getId("grid_lay"), grid)
        self.assertIs(VitreLayout.getId("grid_lay"), grid)
        self.assertEqual(grid.spacing(), 8)

        b1 = VitreButton("0,0")
        b2 = VitreButton("0,1")
        grid.addWidget(b1, 0, 0)
        grid.addWidget(b2, 0, 1)
        self.assertEqual(len(grid.widgets), 2)
        grid_container.deleteLater()

        stacked_container = QWidget()
        stacked = VitreStack(stacked_container, id="stacked_lay")
        self.assertIsInstance(stacked, VitreStackedLayout)
        self.assertIs(VitreStack.getId("stacked_lay"), stacked)
        self.assertIs(VitreLayout.getId("stacked_lay"), stacked)
        c1 = VitreCard()
        c2 = VitreCard()
        stacked.addWidget(c1)
        stacked.addWidget(c2)
        self.assertEqual(len(stacked.widgets), 2)
        stacked_container.deleteLater()

    def test_clear_widgets(self):
        """clear_widgets removes child widgets from layout."""
        lay = VitreColumn(self.container)
        b1 = VitreButton("B1")
        b2 = VitreButton("B2")
        lay.add_widget(b1)
        lay.add_widget(b2)
        self.assertEqual(len(lay.widgets), 2)

        lay.clear_widgets()
        self.assertEqual(len(lay.widgets), 0)


if __name__ == "__main__":
    unittest.main()
