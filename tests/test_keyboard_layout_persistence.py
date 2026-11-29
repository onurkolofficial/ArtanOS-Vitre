# -*- coding: utf-8 -*-
"""Tests for keyboard layout persistence and Wayland/X11 application order."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.vitre_shell.services import keyboard


class TestKeyboardLayoutService(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_layout_id_mapping(self):
        self.assertEqual(keyboard.xkb_names("tr-q"), ("tr", ""))
        self.assertEqual(keyboard.xkb_names("tr-f"), ("tr", "f"))
        self.assertEqual(keyboard.xkb_names("ko"), ("kr", "kr104"))
        self.assertEqual(keyboard.xkb_names("unknown"), ("us", ""))

    def test_wayland_prefers_arvit_compositor(self):
        with patch.object(keyboard, "is_wayland_session", return_value=True), \
                patch.object(keyboard, "_arvit_socket_path", return_value="/tmp/arvit.sock"), \
                patch.object(keyboard, "apply_via_arvit", return_value=True) as arvit, \
                patch.object(keyboard, "apply_via_setxkbmap") as x11:
            self.assertTrue(keyboard.apply_keyboard_layout("de-de"))
        arvit.assert_called_once_with("de-de")
        x11.assert_not_called()

    def test_wayland_without_arvit_falls_back_to_x11(self):
        with patch.object(keyboard, "is_wayland_session", return_value=True), \
                patch.object(keyboard, "_arvit_socket_path", return_value=""), \
                patch.object(keyboard, "apply_via_arvit") as arvit, \
                patch.object(keyboard, "apply_via_setxkbmap", return_value=True) as x11:
            self.assertTrue(keyboard.apply_keyboard_layout("fr"))
        x11.assert_called_once_with("fr")
        arvit.assert_not_called()

    def test_x11_session_uses_setxkbmap_first(self):
        with patch.object(keyboard, "is_wayland_session", return_value=False), \
                patch.object(keyboard, "apply_via_setxkbmap", return_value=True) as x11, \
                patch.object(keyboard, "apply_via_arvit") as arvit:
            self.assertTrue(keyboard.apply_keyboard_layout("es"))
        x11.assert_called_once_with("es")
        arvit.assert_not_called()

    def test_persist_uses_localectl(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            class Result:
                returncode = 0
            return Result()

        with patch.object(keyboard.shutil, "which", return_value="/usr/bin/localectl"), \
                patch.object(keyboard.subprocess, "run", side_effect=fake_run):
            self.assertTrue(keyboard.persist_keyboard_layout("ko"))

        self.assertIn(["/usr/bin/localectl", "set-keymap", "kr"], calls)
        self.assertIn(["/usr/bin/localectl", "set-x11-keymap", "kr", "", "kr104"], calls)


class TestShellKeyboardRestore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_shell_restores_saved_layout_on_start(self):
        from unittest.mock import Mock
        from src.vitre_shell import main as shell_main

        fake_desktop = Mock()
        fake_desktop._apply_system_keyboard.return_value = True

        with patch.object(shell_main.config, "get", return_value="de-de"):
            shell_main.Desktop._restore_saved_keyboard_layout(fake_desktop, 0)

        fake_desktop._apply_system_keyboard.assert_called_once_with("de-de")


class TestLanguageViewKeyboardPersistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        from src.vitre_settings.views import language_view
        self.language_view = language_view

    def test_view_loads_saved_layout_instead_of_language_default(self):
        from src.vitre_settings.views.language_view import LanguageView

        original_get = self.language_view.config.get

        def fake_get(key, default=None):
            if key == "keyboard.layout":
                return "de-de"
            return original_get(key, default)

        with patch.object(self.language_view.config, "get", side_effect=fake_get):
            view = LanguageView()

        self.assertEqual(view.active_kb_id, "de-de")
        selected = view.combo_kb.currentData()
        self.assertEqual(selected, "de-de")
        view.deleteLater()

    def test_changing_layout_saves_config_and_applies_it(self):
        from src.vitre_settings.views.language_view import LanguageView

        view = LanguageView()
        index = next(
            i for i in range(view.combo_kb.count())
            if view.combo_kb.itemData(i) == "fr"
        )
        with patch.object(self.language_view.config, "set") as config_set, \
                patch.object(self.language_view, "_apply_system_keyboard") as apply_kb:
            view._on_kb_combo_activated(index)

        config_set.assert_called_with("keyboard.layout", "fr")
        apply_kb.assert_called_once_with("fr")
        view.deleteLater()


if __name__ == "__main__":
    unittest.main()
