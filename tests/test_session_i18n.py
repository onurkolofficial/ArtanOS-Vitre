#!/usr/bin/env python3
"""
Unit tests for Session / Lock Screen / Switch User internationalization (i18n).
Verifies that all session screen texts, buttons, placeholders, tooltips,
and date formatting dynamically update across all supported languages.
"""

import sys
import unittest
from pathlib import Path

# Setup project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_shell.i18n import _, set_language, get_current_language
from src.vitre_shell.lock_screen import LockScreenOverlay, LoginCard, UserListDrawer
from src.vitre_shell.greeter import VitreGreeter
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config


class TestSessionI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_session_screen_dynamic_i18n(self):
        """Tests that LockScreenOverlay, LoginCard and Greeter dynamically update across languages."""
        lock_screen = LockScreenOverlay(theme=self.theme)
        greeter = VitreGreeter()

        # 1. Turkish (tr)
        set_language("tr")
        self.assertEqual(get_current_language(), "tr")
        lock_screen.retranslate_ui()

        self.assertEqual(lock_screen.btn_logout.text(), "Oturumu Kapat")
        self.assertEqual(lock_screen.btn_reboot.text(), "Yeniden Başlat")
        self.assertEqual(lock_screen.btn_shutdown.text(), "Kapat")
        self.assertEqual(lock_screen.btn_logout.toolTip(), "Geçerli oturumu kapat")
        self.assertEqual(lock_screen.btn_reboot.toolTip(), "Bilgisayarı yeniden başlat")
        self.assertEqual(lock_screen.btn_shutdown.toolTip(), "Bilgisayarı kapat")
        self.assertEqual(lock_screen.login_card.txt_password.placeholderText(), "Şifre girin...")
        self.assertEqual(lock_screen.login_card.caps_text.text(), "Caps Lock Açık")
        self.assertEqual(lock_screen.login_card.btn_eye.toolTip(), "Şifreyi Göster / Gizle")
        self.assertEqual(lock_screen.login_card.btn_submit.toolTip(), "Kilidi Aç")
        self.assertEqual(lock_screen.btn_layout.toolTip(), "Klavye Düzeni")
        self.assertEqual(lock_screen.btn_user_switch.toolTip(), "Kullanıcı Değiştir")
        self.assertEqual(greeter.windowTitle(), "Artan Linux - Giriş")

        # 2. English (en)
        set_language("en")
        self.assertEqual(get_current_language(), "en")
        # Language subscriber should auto-call retranslate_ui
        self.assertEqual(lock_screen.btn_logout.text(), "Log Out")
        self.assertEqual(lock_screen.btn_reboot.text(), "Restart")
        self.assertEqual(lock_screen.btn_shutdown.text(), "Shut Down")
        self.assertEqual(lock_screen.btn_logout.toolTip(), "Log out of the current session")
        self.assertEqual(lock_screen.btn_reboot.toolTip(), "Restart the computer")
        self.assertEqual(lock_screen.btn_shutdown.toolTip(), "Shut down the computer")
        self.assertEqual(lock_screen.login_card.txt_password.placeholderText(), "Enter password...")
        self.assertEqual(lock_screen.login_card.caps_text.text(), "Caps Lock is ON")
        self.assertEqual(lock_screen.login_card.btn_eye.toolTip(), "Show / Hide Password")
        self.assertEqual(lock_screen.login_card.btn_submit.toolTip(), "Unlock")
        self.assertEqual(lock_screen.btn_layout.toolTip(), "Keyboard Layout")
        self.assertEqual(lock_screen.btn_user_switch.toolTip(), "Switch User")
        self.assertEqual(greeter.windowTitle(), "Artan Linux - Login")

        # 3. Korean (ko)
        set_language("ko")
        self.assertEqual(get_current_language(), "ko")
        self.assertEqual(lock_screen.btn_logout.text(), "로그아웃")
        self.assertEqual(lock_screen.btn_reboot.text(), "다시 시작")
        self.assertEqual(lock_screen.btn_shutdown.text(), "시스템 종료")
        self.assertEqual(lock_screen.btn_logout.toolTip(), "현재 세션에서 로그아웃")
        self.assertEqual(lock_screen.btn_reboot.toolTip(), "컴퓨터 다시 시작")
        self.assertEqual(lock_screen.btn_shutdown.toolTip(), "컴퓨터 끄기")
        self.assertEqual(lock_screen.login_card.txt_password.placeholderText(), "비밀번호 입력...")
        self.assertEqual(lock_screen.login_card.caps_text.text(), "Caps Lock 켜짐")
        self.assertEqual(lock_screen.login_card.btn_eye.toolTip(), "비밀번호 표시 / 숨기기")
        self.assertEqual(lock_screen.login_card.btn_submit.toolTip(), "잠금 해제")
        self.assertEqual(lock_screen.btn_layout.toolTip(), "키보드 레이아웃")
        self.assertEqual(lock_screen.btn_user_switch.toolTip(), "사용자 전환")
        self.assertEqual(greeter.windowTitle(), "Artan Linux - 로그인")

        # 4. German (de)
        set_language("de")
        self.assertEqual(get_current_language(), "de")
        self.assertEqual(lock_screen.btn_logout.text(), "Abmelden")
        self.assertEqual(lock_screen.btn_reboot.text(), "Neustart")
        self.assertEqual(lock_screen.btn_shutdown.text(), "Herunterfahren")
        self.assertEqual(lock_screen.btn_logout.toolTip(), "Von der aktuellen Sitzung abmelden")
        self.assertEqual(lock_screen.btn_reboot.toolTip(), "Computer neu starten")
        self.assertEqual(lock_screen.btn_shutdown.toolTip(), "Computer herunterfahren")
        self.assertEqual(lock_screen.login_card.txt_password.placeholderText(), "Passwort eingeben...")
        self.assertEqual(lock_screen.login_card.caps_text.text(), "Feststelltaste ist aktiviert")
        self.assertEqual(lock_screen.login_card.btn_eye.toolTip(), "Passwort anzeigen / ausblenden")
        self.assertEqual(lock_screen.login_card.btn_submit.toolTip(), "Entsperren")
        self.assertEqual(lock_screen.btn_layout.toolTip(), "Tastaturlayout")
        self.assertEqual(lock_screen.btn_user_switch.toolTip(), "Benutzer wechseln")
        self.assertEqual(greeter.windowTitle(), "Artan Linux - Anmeldung")

        # 5. Russian (ru)
        set_language("ru")
        self.assertEqual(get_current_language(), "ru")
        self.assertEqual(lock_screen.btn_logout.text(), "Выйти")
        self.assertEqual(lock_screen.btn_reboot.text(), "Перезагрузить")
        self.assertEqual(lock_screen.btn_shutdown.text(), "Выключить")
        self.assertEqual(lock_screen.btn_logout.toolTip(), "Выйти из текущего сеанса")
        self.assertEqual(lock_screen.btn_reboot.toolTip(), "Перезагрузить компьютер")
        self.assertEqual(lock_screen.btn_shutdown.toolTip(), "Выключить компьютер")
        self.assertEqual(lock_screen.login_card.txt_password.placeholderText(), "Введите пароль...")
        self.assertEqual(lock_screen.login_card.caps_text.text(), "Caps Lock включен")
        self.assertEqual(lock_screen.login_card.btn_eye.toolTip(), "Показать / скрыть пароль")
        self.assertEqual(lock_screen.login_card.btn_submit.toolTip(), "Разблокировать")
        self.assertEqual(lock_screen.btn_layout.toolTip(), "Раскладка клавиатуры")
        self.assertEqual(lock_screen.btn_user_switch.toolTip(), "Сменить пользователя")
        self.assertEqual(greeter.windowTitle(), "Artan Linux - Вход")

        # 6. Reset back to Turkish
        set_language("tr")
        self.assertEqual(get_current_language(), "tr")
        self.assertEqual(lock_screen.btn_logout.text(), "Oturumu Kapat")
        self.assertEqual(greeter.windowTitle(), "Artan Linux - Giriş")

    def test_user_list_drawer_tooltips(self):
        """Tests that UserListDrawer correctly formats localized tooltips for each user."""
        set_language("tr")
        drawer = UserListDrawer()
        users = [
            {"username": "artan", "display_name": "Onur", "avatar": None},
            {"username": "guest", "display_name": "Misafir", "avatar": None},
        ]
        drawer.set_users(users, current_idx=0)
        self.assertEqual(drawer.h_layout.count(), 2)
        btn0 = drawer.h_layout.itemAt(0).widget()
        btn1 = drawer.h_layout.itemAt(1).widget()
        self.assertEqual(btn0.toolTip(), "Onur kullanıcısına geç")
        self.assertEqual(btn1.toolTip(), "Misafir kullanıcısına geç")

        set_language("en")
        drawer.set_users(users, current_idx=0)
        btn0 = drawer.h_layout.itemAt(0).widget()
        btn1 = drawer.h_layout.itemAt(1).widget()
        self.assertEqual(btn0.toolTip(), "Switch to Onur")
        self.assertEqual(btn1.toolTip(), "Switch to Misafir")

        # Reset back to Turkish
        set_language("tr")


if __name__ == "__main__":
    unittest.main()
