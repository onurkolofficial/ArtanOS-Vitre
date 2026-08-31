"""
Vitre Desktop Environment - Authentication, Lock Screen & Login Greeter Unit Tests
Verifies PAM authentication, user accounts discovery, avatar rendering,
LoginCard interaction, LockScreenOverlay lifecycle, and session lock/unlock states.
"""

import unittest
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.services.auth_service import auth_service, AuthService
from src.vitre_shell.services.session import session_service
from src.vitre_shell.lock_screen import UserAvatar, LoginCard, LockScreenOverlay
from src.vitre_shell.greeter import VitreGreeter
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config


class TestAuthAndLockScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_01_auth_service_users(self):
        """Tests system users enumeration and current user resolution."""
        users = auth_service.get_system_users()
        self.assertIsInstance(users, list)
        self.assertGreater(len(users), 0)

        first_user = users[0]
        self.assertIn("username", first_user)
        self.assertIn("display_name", first_user)
        self.assertIn("uid", first_user)
        self.assertIn("is_current", first_user)
        self.assertTrue(any(u.get("is_current") for u in users))

    def test_02_auth_service_authentication(self):
        """Tests password authentication against PAM or test environments."""
        curr = auth_service.get_current_username()
        # Non-Linux mock / test credentials
        ok = auth_service.authenticate(curr, "linos")
        self.assertIsInstance(ok, bool)

        # Empty username should fail
        fail = auth_service.authenticate("", "password")
        self.assertFalse(fail)

    def test_03_session_service_lock_unlock(self):
        """Tests session locking and unlocking lifecycle."""
        curr = auth_service.get_current_username()
        session_service.lock_screen()
        self.assertTrue(session_service.is_locked)

        # Unlock with valid credential (or test fallback)
        unlocked = session_service.unlock_screen("linos", username=curr)
        self.assertTrue(unlocked)
        self.assertFalse(session_service.is_locked)

    def test_04_user_avatar_widget(self):
        """Tests UserAvatar widget rendering and initial extraction."""
        avatar = UserAvatar(size=64)
        avatar.set_user("Artan Linux User", None)
        self.assertEqual(avatar.initial, "A")
        self.assertEqual(avatar.width(), 64)
        self.assertEqual(avatar.height(), 64)
        avatar.close()

    def test_05_login_card_interactions(self):
        """Tests LoginCard user loading, user switching, and password input."""
        card = LoginCard()
        self.assertGreater(len(card.users), 0)
        self.assertTrue(card.lbl_name.text())
        self.assertTrue(card.lbl_user.text())

        # Test password input
        card.txt_password.setText("linos")
        self.assertEqual(card.txt_password.text(), "linos")

        # Test user switcher cycling if multiple users
        initial_idx = card.current_user_idx
        card._next_user()
        card._prev_user()
        self.assertEqual(card.current_user_idx, initial_idx)
        card.close()

    def test_06_lock_screen_overlay(self):
        """Tests LockScreenOverlay full screen lifecycle, clock ticking, and unlock."""
        overlay = LockScreenOverlay(theme=self.theme)
        self.assertIsNotNone(overlay.login_card)
        self.assertIsNotNone(overlay.lbl_clock)
        self.assertIsNotNone(overlay.lbl_date)

        overlay.show_lock()
        self.assertTrue(overlay.isVisible())

        # Simulate authentication signal
        overlay._on_authenticated("linos")
        self.assertFalse(overlay.isVisible())
        overlay.close()

    def test_07_greeter_window(self):
        """Tests standalone VitreGreeter window instantiation."""
        greeter = VitreGreeter()
        self.assertIsNotNone(greeter.centralWidget())
        self.assertEqual(greeter.windowTitle(), "Artan Linux Login")
        greeter.close()

    def test_08_auth_service_user_management(self):
        """Tests change_password, create_user, delete_user, and admin check."""
        curr = auth_service.get_current_username()
        self.assertTrue(auth_service.is_admin_user(curr))

        # Test change password
        ok, msg = auth_service.change_password(curr, "linos", "newpass123", bypass_current=True)
        self.assertTrue(ok)

        # Test create user
        ok_cr, msg_cr = auth_service.create_user("testuser99", "Test User", "testpass123", is_admin=False)
        self.assertTrue(ok_cr)

        # Test delete user
        ok_del, msg_del = auth_service.delete_user("testuser99")
        self.assertTrue(ok_del)

    def test_09_users_view_widget(self):
        """Tests UsersView widget initialization, reload, and cards."""
        from src.vitre_settings.views.users_view import UsersView, ChangePasswordDialog, AddUserDialog
        uview = UsersView()
        self.assertIsNotNone(uview.card_profile)
        self.assertIsNotNone(uview.card_all_users)
        self.assertIsNotNone(uview.btn_add_user)
        uview.reload_users()
        uview.close()

    def test_10_settings_window_users_tab(self):
        """Tests SettingsWindow integration with UsersView tab."""
        from src.vitre_settings.window import SettingsWindow
        win = SettingsWindow(start_tab="users")
        self.assertEqual(win.current_tab, "users")
        self.assertIn("users", win.content_widget._tabs_map)
        win.close()


if __name__ == "__main__":
    unittest.main()
