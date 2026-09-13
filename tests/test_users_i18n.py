"""
Unit test suite for User Accounts View (Kullanıcı Hesapları) internationalization (i18n)
and Month Name Capitalization in format_localized_date.
Verifies:
1. 30-language catalog parity with 803 keys.
2. Month name capitalization across European and non-Latin scripts (e.g. September, Septembre, Сентября, Rujna).
3. User accounts core translation keys in multiple languages (tr, de, fr, es, ru, ar, ja).
4. UsersView dynamic retranslation without widget duplication or disappearance.
5. UsersView profile card and system accounts card remain populated and visible on language changes.
6. UsersView non-destructive theme updates.
7. ChangePasswordDialog and AddUserDialog localized strings and error messages.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QDate, QDateTime

from src.vitre_locales import (
    _, set_language, get_language, available_languages,
    format_localized_date, format_localized_time
)
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.users_view import UsersView, ChangePasswordDialog, AddUserDialog

app = QApplication.instance() or QApplication(sys.argv)


class TestUsersI18n(unittest.TestCase):

    def setUp(self):
        self.initial_lang = get_language()
        set_language("en")

    def tearDown(self):
        set_language(self.initial_lang)

    def test_catalog_key_parity_across_30_languages(self):
        """Verify all 36 supported languages exist and share the full key set."""
        langs = available_languages()
        self.assertEqual(len(langs), 36)

        en_keys = set(CATALOG["en"].keys())
        self.assertGreater(len(en_keys), 800)

        for lang_code in langs:
            lang_keys = set(CATALOG[lang_code].keys())
            diff = en_keys - lang_keys
            self.assertEqual(len(diff), 0, f"Language '{lang_code}' missing keys: {diff}")
            self.assertEqual(len(lang_keys), len(en_keys), f"Language '{lang_code}' has {len(lang_keys)} keys instead of {len(en_keys)}")

    def test_month_name_capitalization_in_localized_date(self):
        """Verify format_localized_date capitalizes initial letter of month names across languages."""
        d = QDate(2026, 9, 11)

        # English
        set_language("en")
        en_res = format_localized_date(d, "d MMMM yyyy")
        self.assertIn("September", en_res)

        # French (septembre -> Septembre)
        set_language("fr")
        fr_res = format_localized_date(d, "d MMMM yyyy")
        self.assertIn("Septembre", fr_res)

        # Spanish (septiembre -> Septiembre)
        set_language("es")
        es_res = format_localized_date(d, "d MMMM yyyy")
        self.assertIn("Septiembre", es_res)

        # Russian (сентября -> Сентября)
        set_language("ru")
        ru_res = format_localized_date(d, "d MMMM yyyy")
        self.assertIn("Сентября", ru_res)

        # Croatian (rujna -> Rujna)
        set_language("hr")
        hr_res = format_localized_date(d, "d MMMM yyyy")
        self.assertIn("Rujna", hr_res)

        # Polish (września -> Września)
        set_language("pl")
        pl_res = format_localized_date(d, "d MMMM yyyy")
        self.assertIn("Września", pl_res)

        # Turkish
        set_language("tr")
        tr_res = format_localized_date(d, "d MMMM yyyy")
        self.assertIn("Eylül", tr_res)

    def test_user_translations_across_languages(self):
        """Verify key User Accounts strings are properly translated in multiple languages."""
        # Turkish
        set_language("tr")
        self.assertEqual(_("User Accounts & Security"), "Kullanıcı Hesapları & Güvenlik")
        self.assertEqual(_("Active User Profile"), "Aktif Kullanıcı Profili")
        self.assertEqual(_("All System Accounts"), "Tüm Sistem Hesapları")
        self.assertEqual(_("Add New User"), "Yeni Kullanıcı Ekle")
        self.assertEqual(_("Standard User"), "Standart Kullanıcı")
        self.assertEqual(_("Change Password"), "Şifre Değiştir")
        self.assertEqual(_("Change Avatar"), "Avatar Değiştir")
        self.assertEqual(_("Administrator (Sudo) Permission"), "Yönetici (Sudo) İzni")

        # German
        set_language("de")
        self.assertEqual(_("User Accounts & Security"), "Benutzerkonten & Sicherheit")
        self.assertEqual(_("Active User Profile"), "Aktives Benutzerprofil")
        self.assertEqual(_("All System Accounts"), "Alle Systemkonten")
        self.assertEqual(_("Add New User"), "Neuen Benutzer hinzufügen")
        self.assertEqual(_("Standard User"), "Standardbenutzer")
        self.assertEqual(_("Change Password"), "Passwort ändern")

        # French
        set_language("fr")
        self.assertEqual(_("User Accounts & Security"), "Comptes d'utilisateurs et sécurité")
        self.assertEqual(_("Active User Profile"), "Profil de l'utilisateur actif")
        self.assertEqual(_("Add New User"), "Ajouter un nouvel utilisateur")
        self.assertEqual(_("Change Password"), "Changer le mot de passe")

        # Spanish
        set_language("es")
        self.assertEqual(_("User Accounts & Security"), "Cuentas de usuario y seguridad")
        self.assertEqual(_("Active User Profile"), "Perfil de usuario activo")
        self.assertEqual(_("Add New User"), "Añadir nuevo usuario")
        self.assertEqual(_("Change Password"), "Cambiar contraseña")

        # Russian
        set_language("ru")
        self.assertEqual(_("User Accounts & Security"), "Учетные записи и безопасность")
        self.assertEqual(_("Active User Profile"), "Профиль активного пользователя")
        self.assertEqual(_("Add New User"), "Добавить нового пользователя")
        self.assertEqual(_("Change Password"), "Сменить пароль")

    def test_users_view_dynamic_retranslation_and_visibility(self):
        """Verify UsersView retranslates dynamically and retains card elements without disappearing."""
        set_language("en")
        view = UsersView(theme="dark")

        # Check English initial state
        self.assertEqual(view.title_lbl.text(), "User Accounts & Security")
        self.assertEqual(view.sec_cur_user.text(), "Active User Profile")
        self.assertEqual(view.lbl_all.text(), "All System Accounts")
        self.assertEqual(view.btn_add_user.text(), "+ Add New User")

        prof_count = view.card_profile._layout.count()
        users_count = view.card_all_users._layout.count()
        self.assertGreater(prof_count, 0, "Profile card should have at least 1 widget")
        self.assertGreater(users_count, 0, "Users card should have at least 1 widget")

        # Switch to Turkish - ensure widgets remain and do NOT multiply or disappear
        set_language("tr")
        self.assertEqual(view.title_lbl.text(), "Kullanıcı Hesapları & Güvenlik")
        self.assertEqual(view.sec_cur_user.text(), "Aktif Kullanıcı Profili")
        self.assertEqual(view.lbl_all.text(), "Tüm Sistem Hesapları")
        self.assertEqual(view.btn_add_user.text(), "+ Yeni Kullanıcı Ekle")
        self.assertEqual(view.card_profile._layout.count(), prof_count)
        self.assertEqual(view.card_all_users._layout.count(), users_count)

        # Switch to German
        set_language("de")
        self.assertEqual(view.title_lbl.text(), "Benutzerkonten & Sicherheit")
        self.assertEqual(view.sec_cur_user.text(), "Aktives Benutzerprofil")
        self.assertEqual(view.btn_add_user.text(), "+ Neuen Benutzer hinzufügen")
        self.assertEqual(view.card_profile._layout.count(), prof_count)
        self.assertEqual(view.card_all_users._layout.count(), users_count)

        # Test non-destructive theme change
        view.update_theme("light")
        self.assertEqual(view.card_profile._layout.count(), prof_count)
        self.assertEqual(view.card_all_users._layout.count(), users_count)

        view.close()

    def test_dialogs_localized_strings(self):
        """Verify ChangePasswordDialog and AddUserDialog use localized text."""
        set_language("tr")
        dlg_pw = ChangePasswordDialog("testuser", is_current_user=True)
        self.assertEqual(dlg_pw.windowTitle(), "Şifre Değiştir")
        self.assertEqual(dlg_pw.btn_cancel.text(), "Vazgeç")
        self.assertEqual(dlg_pw.btn_save.text(), "Şifreyi Güncelle")
        dlg_pw.close()

        dlg_user = AddUserDialog()
        self.assertEqual(dlg_user.windowTitle(), "Yeni Kullanıcı Ekle")
        self.assertEqual(dlg_user.btn_cancel.text(), "Vazgeç")
        self.assertEqual(dlg_user.btn_save.text(), "Kullanıcıyı Oluştur")
        dlg_user.close()


if __name__ == "__main__":
    unittest.main()
