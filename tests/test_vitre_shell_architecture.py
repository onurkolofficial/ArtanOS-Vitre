# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Shell Architecture & Vitre UI Standardization Verification.
Verifies that:
- Standard Vitre UI components (Vitre<ELEMENTS>) exist and are cleanly exported
- Backward-compatible Vitre aliases remain functional
- VitreShellApp inherits from VitreApplication and manages shell lifecycle
- Desktop panels use VitrePanel directly (not legacy Vitre)
- Menus use VitreMenu, sliders use VitreSlider, dialogs use VitreDialog, alerts use VitreAlert
- In-code comments and docstrings in panel.py are in English
- No direct Vitre imports remain in src/vitre_shell
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(sys.argv)

import src.vitre_ui as vitre_ui
from src.vitre_shell.app import VitreShellApp
from src.vitre_ui import (
    VitrePanel, VitreMenu, VitreDialog, VitreFileDialog, VitreColorDialog,
    VitreFontDialog, VitreDialogTitleBar, VitreAlert, VitrePopup,
    VitreNotification, VitreDropDown, VitreComboBox, VitreToolTip,
    VitreSlider, VitreButton, VitreCard, VitreWindow, VitreApplication,
)
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.core.bridge import ServiceBridge


class TestVitreUIStandardComponents(unittest.TestCase):
    """Verifies that the unified Vitre UI toolkit exports Vitre<ELEMENTS> and maintains backwards compatibility."""

    def test_vitre_elements_exported(self):
        """All modern Vitre<ELEMENTS> must be exported from src.vitre_ui."""
        expected_components = [
            "VitrePanel",
            "VitreMenu",
            "VitreDialog",
            "VitreFileDialog",
            "VitreColorDialog",
            "VitreFontDialog",
            "VitreDialogTitleBar",
            "VitreAlert",
            "VitrePopup",
            "VitreNotification",
            "VitreDropDown",
            "VitreComboBox",
            "VitreToolTip",
            "VitreSlider",
            "VitreButton",
            "VitreCard",
            "VitreWindow",
            "VitreApplication",
            "VitreBadge",
            "VitreText",
            "VitreSegmentedControl",
            "VitreList",
            "VitreListItem",
            "VitreScrollBar",
            "VitreInput",
            "VitreSearchInput",
            "VitreCheckbox",
            "VitreSwitch",
            "VitreRadioButton",
        ]
        for name in expected_components:
            self.assertTrue(hasattr(vitre_ui, name), f"Component '{name}' is missing from src.vitre_ui")
            self.assertIn(name, vitre_ui.__all__, f"Component '{name}' is missing from src.vitre_ui.__all__")

    def test_no_qvitre_symbols_remain(self):
        """Zero legacy QVitre<ELEMENTS> aliases or symbols should remain in src.vitre_ui."""
        qvitre_symbols = [attr for attr in dir(vitre_ui) if "QVitre" in attr]
        self.assertEqual(qvitre_symbols, [], f"Legacy QVitre symbols still found in src.vitre_ui: {qvitre_symbols}")


class TestVitreShellAppLifecycle(unittest.TestCase):
    """Verifies VitreShellApp architecture and application lifecycle hooks."""

    def test_app_inheritance_and_properties(self):
        shell_app = VitreShellApp()
        self.assertIsInstance(shell_app, VitreApplication)
        self.assertEqual(shell_app.app_id, "vitre-shell")
        self.assertTrue(shell_app.single_instance_enabled)

    def test_cli_argument_parsing(self):
        shell_app = VitreShellApp()
        args = shell_app.parse_arguments(["vitre-shell", "--windowed"])
        self.assertTrue(args.windowed)

        args_short = shell_app.parse_arguments(["vitre-shell", "-w"])
        self.assertTrue(args_short.windowed)

        args_default = shell_app.parse_arguments(["vitre-shell"])
        self.assertFalse(args_default.windowed)

    def test_app_init_services(self):
        shell_app = VitreShellApp()
        shell_app.on_init()
        self.assertIsNotNone(shell_app.shell_theme)
        self.assertIsNotNone(shell_app.bridge)


class TestVitreShellComponentIntegration(unittest.TestCase):
    """Verifies that shell widgets and flyouts use Vitre elements directly."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme(config)
        cls.bridge = ServiceBridge()

    def test_panel_is_vitre_panel(self):
        """Verifies that top and bottom panels instantiate VitrePanel."""
        top_p = VitrePanel(self.bridge, self.theme, variant="top")
        self.assertIsInstance(top_p, VitrePanel)
        self.assertEqual(top_p.__class__.__name__, "VitrePanel")
        self.assertEqual(top_p.objectName(), "topPanel")
        top_p.deleteLater()

        bottom_p = VitrePanel(self.bridge, self.theme, variant="single_bottom")
        self.assertIsInstance(bottom_p, VitrePanel)
        self.assertEqual(bottom_p.__class__.__name__, "VitrePanel")
        self.assertEqual(bottom_p.objectName(), "singleBottomPanel")
        bottom_p.deleteLater()

    def test_vitre_menu_integration(self):
        """Verifies VitreMenu instantiation with acrylic frosted styling."""
        menu = VitreMenu(theme=self.theme)
        self.assertIsInstance(menu, VitreMenu)
        menu.add_action("Test Action", lambda: None, icon_name="settings")
        self.assertEqual(len(menu.actions()), 1)
        menu.deleteLater()

    def test_quick_settings_uses_vitre_slider(self):
        """Verifies that QuickSettingsFlyout uses VitreSlider for volume and brightness."""
        from src.vitre_shell.components.quick_settings import QuickSettingsFlyout
        qs = QuickSettingsFlyout(self.bridge, self.theme)
        self.assertIsInstance(qs.vol_slider, VitreSlider)
        self.assertIsInstance(qs.bright_slider, VitreSlider)
        qs.deleteLater()

    def test_launcher_app_properties_dialog_inherits_vitre_dialog(self):
        """Verifies that AppPropertiesDialog inherits from VitreDialog."""
        from src.vitre_shell.components.launcher import AppPropertiesDialog
        self.assertTrue(issubclass(AppPropertiesDialog, VitreDialog))

    def test_dock_context_menu_uses_vitre_menu(self):
        """Verifies that dock button context menu instantiates VitreMenu."""
        from src.vitre_shell.components.dock import DockAppButton
        from PySide6.QtGui import QContextMenuEvent
        from PySide6.QtCore import QPoint

        btn = DockAppButton({"id": "test-app", "name": "Test App", "exec": "test"}, self.theme)
        # Verify method exists and imports VitreMenu
        import inspect
        source = inspect.getsource(btn.contextMenuEvent)
        self.assertIn("from src.vitre_ui import VitreMenu", source)
        self.assertNotIn("from src.vitre_ui.controls.menu import VitreMenu", source)
        btn.deleteLater()


class TestVitreShellCodebaseHygiene(unittest.TestCase):
    """Verifies that no legacy QVitre imports remain in src/vitre_shell."""

    def test_no_qvitre_imports_in_vitre_shell(self):
        """Verifies that no legacy QVitre imports remain anywhere in src/vitre_shell."""
        import re
        shell_dir = Path(PROJECT_ROOT) / "src" / "vitre_shell"
        violations = []

        for py_file in shell_dir.rglob("*.py"):
            content = py_file.read_text(encoding="utf-8", errors="ignore")
            # Look for import lines importing legacy QVitre
            for line_no, line in enumerate(content.splitlines(), 1):
                if re.search(r'\bimport\s+.*QVitre\w*', line) or re.search(r'from\s+[\w\.]+\s+import\s+.*QVitre\w*', line):
                    # Exclude comments
                    if not line.strip().startswith("#"):
                        violations.append(f"{py_file.name}:{line_no}: {line.strip()}")

        self.assertEqual(violations, [], f"Found legacy QVitre imports in vitre_shell: {violations}")

    def test_panel_docstrings_in_english(self):
        """Verifies that panel.py in vitre_ui surfaces has English docstrings."""
        panel_file = Path(PROJECT_ROOT) / "src" / "vitre_ui" / "surfaces" / "panel.py"
        if not panel_file.exists():
            panel_file = Path(PROJECT_ROOT) / "src" / "vitre_ui" / "panel.py"
        content = panel_file.read_text(encoding="utf-8")
        self.assertIn("VitrePanel", content)
        self.assertIn("Compact horizontal scroll area for the dock", content)
        self.assertIn("Top or bottom desktop panel", content)

    def test_modular_vitre_ui_subpackages(self):
        """Verifies that vitre_ui modular subpackages (core, surfaces, controls, dialogs, styles) exist and load."""
        import src.vitre_ui.core as ui_core
        import src.vitre_ui.surfaces as ui_surfaces
        import src.vitre_ui.controls as ui_controls
        import src.vitre_ui.dialogs as ui_dialogs
        import src.vitre_ui.styles as ui_styles

        self.assertTrue(hasattr(ui_core, "Colors"))
        self.assertTrue(hasattr(ui_surfaces, "VitreWindow"))
        self.assertTrue(hasattr(ui_surfaces, "VitrePanel"))
        self.assertTrue(hasattr(ui_controls, "VitreButton"))
        self.assertTrue(hasattr(ui_dialogs, "VitreDialog"))
        self.assertTrue(hasattr(ui_styles, "STYLESHEET_PATH"))

    def test_modular_vitre_shell_views(self):
        """Verifies that vitre_shell views (lock, greeter, splash, switcher) are properly organized in views/."""
        import src.vitre_shell.views as shell_views
        self.assertTrue(hasattr(shell_views, "LockScreenOverlay"))
        self.assertTrue(hasattr(shell_views, "BootSplashScreen"))
        self.assertTrue(hasattr(shell_views, "GreeterWindow"))
        self.assertTrue(hasattr(shell_views, "AltTabSwitcherOverlay"))

    def test_modular_vitre_shell_core(self):
        """Verifies that vitre_shell core subsystem exports Theme, ServiceBridge, i18n, config, bus."""
        import src.vitre_shell.core as shell_core
        self.assertTrue(hasattr(shell_core, "Theme"))
        self.assertTrue(hasattr(shell_core, "ServiceBridge"))
        self.assertTrue(hasattr(shell_core, "_"))
        self.assertTrue(hasattr(shell_core, "set_language"))
        self.assertTrue(hasattr(shell_core, "config"))
        self.assertTrue(hasattr(shell_core, "bus"))

    def test_no_obsolete_files_in_vitre_ui_or_vitre_shell(self):
        """Verifies that all obsolete loose files have been deleted."""
        ui_root = Path(PROJECT_ROOT) / "src" / "vitre_ui"
        ui_files = [p.name for p in ui_root.iterdir() if p.is_file()]
        self.assertEqual(ui_files, ["__init__.py"], f"Unexpected loose files found in vitre_ui root: {ui_files}")

        shell_root = Path(PROJECT_ROOT) / "src" / "vitre_shell"
        for obsolete in [
            "boot_splash.py", "greeter.py", "lock_screen.py", "window_switcher.py", "style.css",
            "bridge.py", "i18n.py", "theme.py"
        ]:
            self.assertFalse((shell_root / obsolete).exists(), f"Obsolete file {obsolete} still exists in vitre_shell root!")

    def test_fullscreen_launcher_panels_suppression(self):
        """Verifies that panels and dock strictly stay hidden when launcher is in fullscreen mode, even during app launch relayouts."""
        from src.vitre_shell.main import Desktop
        bridge = ServiceBridge()
        desktop_theme = Theme(config)
        desktop = Desktop(bridge, desktop_theme)
        desktop.show()

        try:
            # Initially panels are visible
            if desktop.top_panel:
                self.assertTrue(desktop.top_panel.isVisible())
            if desktop.dock:
                self.assertTrue(desktop.dock.isVisible())

            # Configure launcher in fullscreen mode and open it
            desktop.launcher._fullscreen = True
            desktop.launcher._is_opening = True
            self.assertTrue(desktop.is_fullscreen_launcher_active())
            desktop._sync_launcher_panels()
            desktop.launcher._is_opening = False
            desktop.launcher.show()

            # Verify panels are hidden
            if desktop.top_panel:
                self.assertFalse(desktop.top_panel.isVisible())
            if desktop.dock:
                self.assertFalse(desktop.dock.isVisible())

            # Simulate an application launching in the background (which calls _layout_floating_widgets)
            desktop._layout_floating_widgets()

            # Panels must strictly remain hidden while launcher is in fullscreen mode!
            if desktop.top_panel:
                self.assertFalse(desktop.top_panel.isVisible(), "Top panel must not become visible during relayout when launcher is fullscreen")
            if desktop.dock:
                self.assertFalse(desktop.dock.isVisible(), "Dock must not become visible during relayout when launcher is fullscreen")

            # Close launcher
            desktop.launcher.hide()
            self.assertFalse(desktop.is_fullscreen_launcher_active())
            desktop._sync_launcher_panels()

            # Panels must now be restored
            if desktop.top_panel:
                self.assertTrue(desktop.top_panel.isVisible())
            if desktop.dock:
                self.assertTrue(desktop.dock.isVisible())
        finally:
            desktop.close()

    def test_fullscreen_app_hides_shell_chrome(self):
        """A focused fullscreen app hides the panels/dock and restores them.

        arvit reports the state in WINDOWS; the shell mirrors it on every
        toplevel poll. This drives the same sync entry point directly, so the
        policy is covered without a live compositor.
        """
        from src.vitre_shell.main import Desktop
        from src.vitre_shell.services.external_windows import (
            ExternalWindowItem, external_windows_service,
        )
        bridge = ServiceBridge()
        desktop = Desktop(bridge, Theme(config))
        desktop.show()

        app_win = ExternalWindowItem("0x1", "Video", app_id="mpv",
                                     focused=True, fullscreen=True)
        original = external_windows_service.focused_fullscreen_window
        external_windows_service.focused_fullscreen_window = (
            lambda max_age=None: app_win
            if (app_win.focused and app_win.fullscreen and not app_win.minimized)
            else None
        )
        try:
            work_area = desktop.window_manager.get_safe_work_area()
            desktop._sync_fullscreen_app_chrome()
            self.assertTrue(desktop._external_fullscreen_active)
            self.assertTrue(desktop._shell_chrome_hidden())
            if desktop.top_panel:
                self.assertFalse(desktop.top_panel.isVisible())
            if desktop.dock:
                self.assertFalse(desktop.dock.isVisible())
            # Hiding the chrome must not hand the maximized windows a bigger
            # work area: the panels are behind the fullscreen app, not gone.
            self.assertEqual(desktop.window_manager.get_safe_work_area(), work_area)

            # A background relayout must not resurrect the chrome.
            desktop._layout_floating_widgets()
            if desktop.top_panel:
                self.assertFalse(desktop.top_panel.isVisible())
            if desktop.dock:
                self.assertFalse(desktop.dock.isVisible())

            # Leaving fullscreen inside the app is picked up by the next sync.
            app_win.fullscreen = False
            desktop._sync_fullscreen_app_chrome()
            self.assertFalse(desktop._external_fullscreen_active)
            self.assertFalse(desktop._shell_chrome_hidden())
            if desktop.top_panel:
                self.assertTrue(desktop.top_panel.isVisible())
            if desktop.dock:
                self.assertTrue(desktop.dock.isVisible())
            self.assertEqual(desktop.window_manager.get_safe_work_area(), work_area)
        finally:
            external_windows_service.focused_fullscreen_window = original
            desktop.close()


if __name__ == "__main__":
    unittest.main()
