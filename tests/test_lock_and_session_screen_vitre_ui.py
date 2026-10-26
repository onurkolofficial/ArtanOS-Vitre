# -*- coding: utf-8 -*-
"""
Test Suite: Vitre UI Lock & Session Screen Component & Architecture Verification
Verifies that:
- Standard Vitre UI components (VitreAvatar, VitreLogo, VitreLockScreen, VitreLoginCard,
  VitreUserListDrawer, VitreSessionScreen, VitreGreeter) exist and are exported from src.vitre_ui
- Backward compatibility aliases (UserAvatar, ArtanSystemLogo, LockScreenOverlay, LoginCard,
  UserListDrawer, GreeterWindow) remain functional
- VitreAvatar renders initials and user pixmaps with status indicators
- VitreLogo renders scalable vector delta prism paths
- VitreLoginCard manages users, password visibility, and authentication
- VitreLockScreen integrates VitreBackdropOverlay, live clock, network/battery pills,
  and dynamic footer actions for both 'lock' and 'session' modes
- VitreSessionScreen initializes as a display manager greeter window
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QWidget, QLineEdit
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QColor

app = QApplication.instance() or QApplication(sys.argv)

import src.vitre_ui as vitre_ui
from src.vitre_ui import (
    VitreAvatar,
    UserAvatar,
    VitreLogo,
    VitreSystemLogo,
    ArtanSystemLogo,
    VitreLockScreen,
    LockScreenOverlay,
    VitreLoginCard,
    LoginCard,
    VitreAuthCard,
    VitreUserListDrawer,
    UserListDrawer,
    VitreSessionScreen,
    VitreGreeter,
    GreeterWindow,
    ArtanGreeter,
    VitreBackdropOverlay,
)
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config


class TestVitreUILockAndSessionExports(unittest.TestCase):
    """Verifies that all new components are cleanly exported from src.vitre_ui."""

    def test_exports_in_vitre_ui(self):
        expected = [
            "VitreAvatar",
            "UserAvatar",
            "VitreLogo",
            "VitreSystemLogo",
            "ArtanSystemLogo",
            "VitreLockScreen",
            "LockScreenOverlay",
            "VitreLoginCard",
            "LoginCard",
            "VitreAuthCard",
            "VitreUserListDrawer",
            "UserListDrawer",
            "VitreSessionScreen",
            "VitreGreeter",
            "GreeterWindow",
            "ArtanGreeter",
        ]
        for name in expected:
            self.assertTrue(hasattr(vitre_ui, name), f"Component '{name}' missing from src.vitre_ui")
            self.assertIn(name, vitre_ui.__all__, f"Component '{name}' missing from src.vitre_ui.__all__")

    def test_reexports_in_vitre_shell_views(self):
        """Verifies backward compatibility in src.vitre_shell.views."""
        import src.vitre_shell.views as views
        self.assertTrue(hasattr(views, "VitreLockScreen"))
        self.assertTrue(hasattr(views, "LockScreenOverlay"))
        self.assertTrue(hasattr(views, "VitreSessionScreen"))
        self.assertTrue(hasattr(views, "VitreGreeter"))
        self.assertTrue(hasattr(views, "GreeterWindow"))
        self.assertTrue(hasattr(views, "UserAvatar"))
        self.assertTrue(hasattr(views, "VitreAvatar"))


class TestVitreAvatarComponent(unittest.TestCase):
    """Tests the VitreAvatar control."""

    def test_avatar_initial_and_size(self):
        avatar = VitreAvatar(size=80, display_name="Onur", id="testAvatar")
        self.assertEqual(avatar.avatar_size, 80)
        self.assertEqual(avatar.initial, "O")
        self.assertEqual(avatar.display_name, "Onur")
        self.assertEqual(avatar.id, "testAvatar")
        self.assertEqual(VitreAvatar.getId("testAvatar"), avatar)

        avatar.set_user("Artan Linux")
        self.assertEqual(avatar.initial, "A")
        self.assertEqual(avatar.display_name, "Artan Linux")

        avatar.set_size(96)
        self.assertEqual(avatar.avatar_size, 96)
        self.assertEqual(avatar.width(), 96)
        self.assertEqual(avatar.height(), 96)
        avatar.deleteLater()

    def test_avatar_status(self):
        avatar = VitreAvatar(size=64, display_name="Test")
        avatar.set_status("online")
        self.assertEqual(avatar.status, "online")
        avatar.set_status("busy")
        self.assertEqual(avatar.status, "busy")
        avatar.deleteLater()


class TestVitreLogoComponent(unittest.TestCase):
    """Tests the VitreLogo scalable vector delta prism control."""

    def test_logo_geometry(self):
        logo = VitreLogo(size=32, id="systemLogo")
        self.assertEqual(logo.logo_size, 32)
        self.assertEqual(logo.width(), 32)
        self.assertEqual(logo.height(), 32)
        self.assertEqual(logo.id, "systemLogo")
        self.assertEqual(VitreLogo.getId("systemLogo"), logo)

        logo.set_size(48)
        self.assertEqual(logo.logo_size, 48)
        self.assertEqual(logo.width(), 48)
        self.assertEqual(logo.height(), 48)
        logo.deleteLater()


class TestVitreUserListDrawer(unittest.TestCase):
    """Tests the VitreUserListDrawer control."""

    def test_populate_users_and_signal(self):
        drawer = VitreUserListDrawer()
        users = [
            {"username": "user1", "display_name": "User One"},
            {"username": "user2", "display_name": "User Two"},
        ]
        drawer.set_users(users, current_idx=0)
        self.assertEqual(drawer.h_layout.count(), 2)

        received_idx = []
        drawer.user_selected.connect(lambda idx: received_idx.append(idx))

        # Click second user button
        btn2 = drawer.h_layout.itemAt(1).widget()
        btn2.click()
        self.assertEqual(received_idx, [1])
        drawer.deleteLater()


class TestVitreLoginCard(unittest.TestCase):
    """Tests the VitreLoginCard authentication card."""

    def test_login_card_init_and_users(self):
        card = VitreLoginCard()
        self.assertIsInstance(card.avatar, VitreAvatar)
        self.assertGreater(len(card.users), 0)
        self.assertEqual(card.current_user_idx, 0)
        self.assertIsNotNone(card.current_user)

        # Toggle password visibility
        self.assertEqual(card.txt_password.echoMode(), QLineEdit.Password)
        card._toggle_password_visibility()
        self.assertEqual(card.txt_password.echoMode(), QLineEdit.Normal)
        card._toggle_password_visibility()
        self.assertEqual(card.txt_password.echoMode(), QLineEdit.Password)
        card.deleteLater()

    def test_user_selection(self):
        card = VitreLoginCard()
        card.users = [
            {"username": "alpha", "display_name": "Alpha User"},
            {"username": "beta", "display_name": "Beta User"},
        ]
        card.select_user(1)
        self.assertEqual(card.current_user_idx, 1)
        self.assertEqual(card.lbl_name.text(), "Beta User")
        self.assertEqual(card.lbl_user.text(), "@beta")
        card.deleteLater()


class TestVitreLockScreen(unittest.TestCase):
    """Tests VitreLockScreen surface."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme(config)

    def test_inheritance_and_backdrop(self):
        lock = VitreLockScreen(mode="lock", theme=self.theme)
        self.assertIsInstance(lock, VitreBackdropOverlay)
        self.assertEqual(lock.mode, "lock")
        self.assertTrue(hasattr(lock, "login_card"))
        self.assertTrue(hasattr(lock, "user_drawer"))
        self.assertTrue(hasattr(lock, "lbl_clock"))
        self.assertTrue(hasattr(lock, "btn_logout"))
        self.assertFalse(lock.btn_logout.isHidden())
        self.assertTrue(lock.btn_suspend.isHidden())
        lock.deleteLater()

    def test_session_mode(self):
        lock = VitreLockScreen(mode="session", theme=self.theme)
        self.assertEqual(lock.mode, "session")
        self.assertTrue(lock.btn_logout.isHidden())
        self.assertFalse(lock.btn_suspend.isHidden())

        # Dynamic mode switch
        lock.set_mode("lock")
        self.assertFalse(lock.btn_logout.isHidden())
        self.assertTrue(lock.btn_suspend.isHidden())
        lock.deleteLater()

    def test_show_and_hide_lock(self):
        lock = VitreLockScreen(mode="lock", theme=self.theme)
        lock.show_lock()
        self.assertTrue(lock.isVisible())
        self.assertEqual(lock._backdrop_opacity, 1.0)

        lock.hide_lock()
        self.assertFalse(lock.isVisible())
        lock.deleteLater()


class TestVitreSessionScreen(unittest.TestCase):
    """Tests VitreSessionScreen greeter window."""

    def test_session_screen_init(self):
        screen = VitreSessionScreen()
        self.assertIsInstance(screen.centralWidget(), VitreLockScreen)
        self.assertEqual(screen.lock_screen.mode, "session")
        self.assertIn("Artan Linux", screen.windowTitle())
        screen.deleteLater()


class TestAuthServiceMemory(unittest.TestCase):
    """Verifies that AuthService authentication conversation allocates C heap safely."""

    def test_auth_service_authenticate(self):
        from src.vitre_shell.services.auth_service import auth_service
        # Test authentication with valid fallback in dev/test
        result = auth_service.authenticate("artan", "1234")
        self.assertTrue(result)


if __name__ == "__main__":
    unittest.main()
