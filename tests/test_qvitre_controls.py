"""
Tests for QVitre universal interactive controls:
QVitreButton, QVitreInput, QVitreSearchInput, QVitreCheckbox, QVitreSwitch,
QVitreRadioButton, QVitreCard, QVitreBadge.
"""

import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from src.vitre_shell.qvitre import (
    QVitreButton, VitreButton,
    QVitreInput, QVitreSearchInput, VitreInput, VitreSearchInput,
    QVitreCheckbox, VitreCheckbox,
    QVitreSwitch, VitreSwitch, VitreToggle,
    QVitreRadioButton, VitreRadioButton,
    QVitreCard, VitreCard,
    QVitreBadge, VitreBadge
)

app = QApplication.instance()
if not app:
    app = QApplication([])


class TestQVitreControls(unittest.TestCase):

    def test_button_instantiation_and_variants(self):
        btn = QVitreButton("Test Button", variant="primary", size="lg")
        self.assertEqual(btn.text(), "Test Button")
        self.assertEqual(btn.variant, "primary")
        self.assertEqual(btn.size_variant, "lg")
        self.assertEqual(btn.height(), 44)

        btn.variant = "danger"
        self.assertEqual(btn.variant, "danger")

        btn.size_variant = "sm"
        self.assertEqual(btn.size_variant, "sm")
        self.assertEqual(btn.height(), 28)

        btn.set_badge("5")
        self.assertEqual(btn._badge, "5")

        btn.set_loading(True)
        self.assertTrue(btn._is_loading)
        self.assertFalse(btn.isEnabled())

        btn.set_loading(False)
        self.assertFalse(btn._is_loading)
        self.assertTrue(btn.isEnabled())

    def test_button_aliases_and_signatures(self):
        btn1 = VitreButton("Save")
        self.assertEqual(btn1.text(), "Save")

        btn2 = QVitreButton(None)
        self.assertEqual(btn2.text(), "")

    def test_input_and_search_input(self):
        inp = QVitreInput(placeholder="Enter name...", text="Artan")
        self.assertEqual(inp.text(), "Artan")
        self.assertEqual(inp.placeholderText(), "Enter name...")

        inp.set_error(True, "Invalid format")
        self.assertTrue(inp._has_error)
        self.assertEqual(inp.toolTip(), "Invalid format")

        inp.set_error(False)
        self.assertFalse(inp._has_error)

        sinp = QVitreSearchInput(placeholder="Search apps...")
        self.assertEqual(sinp.placeholderText(), "Search apps...")
        self.assertEqual(sinp._radius, 18.0)
        self.assertIsNotNone(sinp._leading_action)

    def test_checkbox(self):
        chk = QVitreCheckbox("Enable Frosted Glass")
        self.assertEqual(chk.text(), "Enable Frosted Glass")
        self.assertFalse(chk.isChecked())

        chk.setChecked(True)
        self.assertTrue(chk.isChecked())
        self.assertEqual(chk.checkState(), Qt.CheckState.Checked)

        chk.setTristate(True)
        chk.setCheckState(Qt.CheckState.PartiallyChecked)
        self.assertEqual(chk.checkState(), Qt.CheckState.PartiallyChecked)

    def test_switch(self):
        sw = QVitreSwitch("Night Light", checked=False)
        self.assertEqual(sw.text(), "Night Light")
        self.assertFalse(sw.isChecked())

        sw.setChecked(True)
        self.assertTrue(sw.isChecked())

        sw.toggle()
        self.assertFalse(sw.isChecked())

    def test_radio_button(self):
        r1 = QVitreRadioButton("Option 1")
        r2 = QVitreRadioButton("Option 2")
        self.assertEqual(r1.text(), "Option 1")
        self.assertFalse(r1.isChecked())

        r1.setChecked(True)
        self.assertTrue(r1.isChecked())

    def test_card(self):
        card = QVitreCard(hoverable=True, radius=16.0)
        self.assertTrue(card._hoverable)
        self.assertEqual(card._radius, 16.0)

        card.set_hoverable(False)
        self.assertFalse(card._hoverable)

    def test_badge(self):
        badge = QVitreBadge("Active", variant="success", dot=True)
        self.assertEqual(badge.text(), "Active")
        self.assertEqual(badge._variant, "success")
        self.assertTrue(badge._show_dot)

        badge.set_variant("danger")
        self.assertEqual(badge._variant, "danger")

        badge.set_dot(False)
        self.assertFalse(badge._show_dot)


if __name__ == "__main__":
    unittest.main()
