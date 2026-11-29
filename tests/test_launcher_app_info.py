# -*- coding: utf-8 -*-
"""Tests for the launcher's App Info deep-link into Vitre Settings."""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.vitre_shell.main import Desktop
from src.vitre_shell.components.common import _show_app_launcher_menu
from src.vitre_shell.core.i18n import _


class _FakeAction:
    def __init__(self, text, callback):
        self.text = text
        self.callback = callback


class _FakeMenu:
    instances = []

    def __init__(self, theme=None, parent=None):
        self.actions = []
        _FakeMenu.instances.append(self)

    def setAttribute(self, *args, **kwargs):
        pass

    def add_action(self, text, callback=None, **kwargs):
        action = _FakeAction(text, callback)
        self.actions.append(action)
        return action

    def addSeparator(self, *args, **kwargs):
        return None

    def exec(self, *args, **kwargs):
        return None


class _FakeWidget:
    def __init__(self, parent, window):
        self._parent = parent
        self._window = window

    def parent(self):
        return self._parent

    def window(self):
        return self._window


class Launcher:
    """Named exactly like the real Launcher for _get_launcher() discovery."""

    def __init__(self):
        self.close_immediate = Mock()


class _FakeContent:
    def __init__(self):
        self.opened = []

    def open_app_detail(self, app_id):
        self.opened.append(app_id)
        return True


class TestLauncherAppInfo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def _fake_desktop(self, existing=(), external=()):
        content = _FakeContent()
        container = SimpleNamespace(
            workspace=0,
            window_state=None,
            content_widget=content,
            show=Mock(),
            restore=Mock(),
        )
        wm = Mock()
        wm.active_workspace = 0
        wm.get_windows_for_app.return_value = list(existing)
        wm.open_app.return_value = container
        desktop = SimpleNamespace(
            window_manager=wm,
            _external_windows_for=Mock(return_value=list(external)),
        )
        return desktop, wm, container, content

    def test_opens_embedded_settings_app_detail(self):
        desktop, wm, container, content = self._fake_desktop()
        with patch("src.vitre_shell.main.QApplication.topLevelWidgets", return_value=[]):
            Desktop.open_settings_app_info(desktop, "firefox.desktop")

        wm.open_app.assert_called_once()
        self.assertEqual(content.opened, ["firefox"])
        self.assertIsNotNone(container)

    def test_reuses_existing_embedded_settings_window(self):
        content = _FakeContent()
        container = SimpleNamespace(
            workspace=0,
            window_state=None,
            content_widget=content,
            show=Mock(),
            restore=Mock(),
        )
        desktop, wm, _, _ = self._fake_desktop(existing=[container])
        with patch("src.vitre_shell.main.QApplication.topLevelWidgets", return_value=[]):
            Desktop.open_settings_app_info(desktop, "org.gnome.Nautilus.desktop")

        wm.activate_window.assert_called_once_with(container)
        self.assertEqual(content.opened, ["org.gnome.Nautilus"])

    def test_forwards_deep_link_to_external_settings_process(self):
        desktop, wm, _, _ = self._fake_desktop(external=[object()])
        with patch(
            "src.vitre_shell.services.apps_manager.apps_manager.launch",
            return_value=True,
        ) as launch:
            Desktop.open_settings_app_info(desktop, "firefox.desktop")

        launch.assert_called_once_with("vitre-settings -t apps --app firefox")
        wm.open_app.assert_not_called()

    def test_app_info_action_closes_launcher_immediately(self):
        launcher = Launcher()
        desktop = SimpleNamespace(
            launcher=launcher,
            open_settings_app_info=Mock(),
        )
        widget = _FakeWidget(launcher, desktop)
        _FakeMenu.instances.clear()

        with patch("src.vitre_ui.VitreMenu", _FakeMenu), \
                patch("src.vitre_shell.components.common.QApplication.topLevelWidgets", return_value=[desktop]):
            _show_app_launcher_menu(
                widget,
                {"id": "firefox", "name": "Firefox", "exec": "firefox"},
                "dark",
                None,
            )
            action = next(a for a in _FakeMenu.instances[0].actions if a.text == _("App Info"))
            action.callback()

        launcher.close_immediate.assert_called_once()
        desktop.open_settings_app_info.assert_called_once_with("firefox")


class TestAppActionDialogTheme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_dark_theme_uses_dark_acrylic_card_tint(self):
        from src.vitre_ui.dialogs.dialog_auth import AppActionConfirmDialog

        dialog = AppActionConfirmDialog(
            {"id": "firefox", "name": "Firefox"},
            "uninstall",
            theme=SimpleNamespace(mode="dark"),
        )
        self.assertFalse(dialog._tokens.get("is_light"))
        r, g, b, _a = dialog._card_tint_color().getRgb()
        self.assertLess(r + g + b, 200)
        dialog.deleteLater()

    def test_light_theme_keeps_light_acrylic_card_tint(self):
        from src.vitre_ui.dialogs.dialog_auth import AppActionConfirmDialog

        dialog = AppActionConfirmDialog(
            {"id": "firefox", "name": "Firefox"},
            "uninstall",
            theme=SimpleNamespace(mode="light"),
        )
        self.assertTrue(dialog._tokens.get("is_light"))
        r, g, b, _a = dialog._card_tint_color().getRgb()
        self.assertGreater(r + g + b, 600)
        dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()
