# -*- coding: utf-8 -*-
"""
Unit and integration tests for vitre-archive (Arşiv Yöneticisi).
Covers:
- Format detection (zip, rar, tar ailesi, 7z, gz/bz2/xz, iso)
- ZIP roundtrip (create -> list -> extract) with UTF-8 names
- TAR.GZ / TAR roundtrip (PAX format, 7Zip/WinRAR compatible)
- Single-file gzip roundtrip
- Zip-slip protection on extract
- 7Zip/WinRAR compatibility markers (ZIP_DEFLATED, allowZip64)
- Context-menu integration helpers
- QVitre widget factory (offscreen)
"""

import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_archive.models import (
    detect_format,
    is_archive_path,
    format_label,
    suggest_archive_name,
)
from src.vitre_archive.engine import (
    ArchiveError,
    list_archive,
    extract_archive,
    extract_here,
    extract_to_folder,
    create_archive,
)
from src.vitre_archive import integration


class TestArchiveModels(unittest.TestCase):
    def test_detect_format(self):
        self.assertEqual(detect_format("a.zip"), "zip")
        self.assertEqual(detect_format("a.RAR"), "rar")
        self.assertEqual(detect_format("a.tar"), "tar")
        self.assertEqual(detect_format("a.tar.gz"), "tar.gz")
        self.assertEqual(detect_format("a.tgz"), "tar.gz")
        self.assertEqual(detect_format("a.tar.bz2"), "tar.bz2")
        self.assertEqual(detect_format("a.tbz2"), "tar.bz2")
        self.assertEqual(detect_format("a.tar.xz"), "tar.xz")
        self.assertEqual(detect_format("a.txz"), "tar.xz")
        self.assertEqual(detect_format("a.7z"), "7z")
        self.assertEqual(detect_format("a.gz"), "gz")
        self.assertEqual(detect_format("a.iso"), "iso")
        self.assertIsNone(detect_format("a.txt"))
        self.assertIsNone(detect_format("noext"))

    def test_is_archive_path(self):
        self.assertTrue(is_archive_path("x.zip"))
        self.assertTrue(is_archive_path("x.rar"))
        self.assertTrue(is_archive_path("x.tar.gz"))
        self.assertTrue(is_archive_path("x.iso"))
        self.assertTrue(is_archive_path("x.7z"))
        self.assertFalse(is_archive_path("x.txt"))
        self.assertFalse(is_archive_path("x.pdf"))

    def test_format_label(self):
        self.assertEqual(format_label("zip"), "ZIP")
        self.assertEqual(format_label("tar.gz"), "TAR.GZ")

    def test_suggest_name(self):
        name = suggest_archive_name([Path("belge.txt")], "zip")
        self.assertTrue(name.endswith(".zip"))
        self.assertIn("belge", name)


class TestArchiveEngine(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vitre-archive-test-"))
        (self.tmp / "hello.txt").write_text("Merhaba Artan Linux!", encoding="utf-8")
        (self.tmp / "Türkçe dosya adı.txt").write_text("utf-8 ad", encoding="utf-8")
        sub = self.tmp / "alt"
        sub.mkdir()
        (sub / "nested.txt").write_text("nested", encoding="utf-8")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_zip_roundtrip(self):
        dest = self.tmp / "out.zip"
        create_archive(dest, [self.tmp / "hello.txt", self.tmp / "alt"], fmt="zip")
        self.assertTrue(dest.is_file())

        info = list_archive(dest)
        self.assertEqual(info.format, "zip")
        names = [e.name for e in info.entries]
        self.assertIn("hello.txt", names)
        self.assertTrue(any(n.startswith("alt/") for n in names))

        out = self.tmp / "extracted"
        extract_archive(dest, out)
        self.assertEqual((out / "hello.txt").read_text(encoding="utf-8"),
                         "Merhaba Artan Linux!")
        self.assertEqual((out / "alt" / "nested.txt").read_text(encoding="utf-8"),
                         "nested")

    def test_zip_uses_deflated_compatible_settings(self):
        """7Zip/WinRAR uyumu: DEFLATED + Zip64 kaydı okunabilir olmalı."""
        dest = self.tmp / "compat.zip"
        create_archive(dest, [self.tmp / "hello.txt"], fmt="zip")
        with zipfile.ZipFile(dest, "r") as zf:
            infos = zf.infolist()
            self.assertTrue(infos)
            for i in infos:
                if not i.is_dir():
                    self.assertEqual(i.compress_type, zipfile.ZIP_DEFLATED)

    def test_zip_utf8_names(self):
        dest = self.tmp / "utf8.zip"
        create_archive(dest, [self.tmp / "Türkçe dosya adı.txt"], fmt="zip")
        with zipfile.ZipFile(dest, "r") as zf:
            self.assertIn("Türkçe dosya adı.txt", zf.namelist())

    def test_targz_roundtrip(self):
        dest = self.tmp / "out.tar.gz"
        create_archive(dest, [self.tmp / "hello.txt", self.tmp / "alt"], fmt="tar.gz")
        info = list_archive(dest)
        self.assertEqual(info.format, "tar.gz")
        out = self.tmp / "t-extracted"
        extract_archive(dest, out)
        self.assertEqual((out / "hello.txt").read_text(encoding="utf-8"),
                         "Merhaba Artan Linux!")
        self.assertEqual((out / "alt" / "nested.txt").read_text(encoding="utf-8"),
                         "nested")

    def test_tar_roundtrip(self):
        dest = self.tmp / "out.tar"
        create_archive(dest, [self.tmp / "hello.txt"], fmt="tar")
        info = list_archive(dest)
        self.assertEqual(info.format, "tar")
        out = self.tmp / "tar-out"
        extract_archive(dest, out)
        self.assertEqual((out / "hello.txt").read_text(encoding="utf-8"),
                         "Merhaba Artan Linux!")

    def test_gzip_single_roundtrip(self):
        dest = self.tmp / "hello.txt.gz"
        create_archive(dest, [self.tmp / "hello.txt"], fmt="gz")
        info = list_archive(dest)
        self.assertEqual(info.format, "gz")
        out = self.tmp / "gz-out"
        out.mkdir()
        extract_archive(dest, out)
        self.assertEqual((out / "hello.txt").read_text(encoding="utf-8"),
                         "Merhaba Artan Linux!")

    def test_zipslip_blocked(self):
        evil = self.tmp / "evil.zip"
        with zipfile.ZipFile(evil, "w") as zf:
            zf.writestr("../../evil.txt", "x")
            zf.writestr("/tmp/absolute.txt", "x")
            zf.writestr("ok.txt", "ok")
        out = self.tmp / "evil-out"
        extract_archive(evil, out)
        self.assertTrue((out / "ok.txt").is_file())
        self.assertFalse((self.tmp / "evil.txt").exists())

    def test_extract_here_and_to_folder(self):
        dest = self.tmp / "pack.zip"
        create_archive(dest, [self.tmp / "hello.txt"], fmt="zip")
        here = extract_here(dest)
        self.assertTrue(Path(here).is_dir())
        folder = extract_to_folder(dest)
        self.assertTrue(Path(folder).is_dir())
        self.assertTrue(any(Path(folder).rglob("hello.txt")))

    def test_zip_directory_attributes_7zip_compatible(self):
        """7-Zip / WinRAR uyumu: Dizin girişleri MS-DOS (0x10) ve Unix (0o40755) özniteliklerine sahip olmalı."""
        dest = self.tmp / "compat_attrs.zip"
        create_archive(dest, [self.tmp / "alt"], fmt="zip")
        with zipfile.ZipFile(dest, "r") as zf:
            for zi in zf.infolist():
                if zi.is_dir():
                    self.assertTrue(zi.external_attr & 0x10, "MS-DOS directory bit (0x10) must be set")
                    self.assertEqual(zi.external_attr >> 16, 0o40755, "Unix directory mode must be 0o40755")

    def test_7z_roundtrip(self):
        """7Z oluşturma, listeleme ve çıkarma testi."""
        dest = self.tmp / "out.7z"
        create_archive(dest, [self.tmp / "hello.txt", self.tmp / "alt"], fmt="7z")
        self.assertTrue(dest.is_file())
        info = list_archive(dest)
        self.assertEqual(info.format, "7z")
        names = [e.name for e in info.entries]
        self.assertTrue(any("hello.txt" in n for n in names))
        # Geçici dizin kalıntısının arşive girmediğini doğrula
        self.assertFalse(any("vitre-archive" in n.lower() or "temp" in n.lower() for n in names))
        out = self.tmp / "7z-extracted"
        extract_archive(dest, out)
        self.assertTrue(any((out).rglob("hello.txt")))

    def test_iso_roundtrip(self):
        """ISO oluşturma, listeleme ve çıkarma testi."""
        dest = self.tmp / "out.iso"
        create_archive(dest, [self.tmp / "hello.txt", self.tmp / "alt"], fmt="iso")
        self.assertTrue(dest.is_file())
        info = list_archive(dest)
        self.assertEqual(info.format, "iso")
        names = [e.name for e in info.entries]
        self.assertTrue(any("hello.txt" in n for n in names))
        out = self.tmp / "iso-extracted"
        extract_archive(dest, out)
        self.assertTrue(any((out).rglob("hello.txt")))

    def test_zip_encrypted_roundtrip(self):
        """AES şifreli ZIP oluşturma ve çıkarma testi."""
        dest = self.tmp / "secret.zip"
        create_archive(dest, [self.tmp / "hello.txt"], fmt="zip", password="testpassword123")
        info = list_archive(dest)
        self.assertTrue(info.password_protected)
        out = self.tmp / "secret-extracted"
        extract_archive(dest, out, password="testpassword123")
        self.assertEqual((out / "hello.txt").read_text(encoding="utf-8"), "Merhaba Artan Linux!")

    def test_missing_source_raises(self):
        with self.assertRaises(ArchiveError):
            create_archive(self.tmp / "x.zip", [self.tmp / "yok.txt"], fmt="zip")

    def test_unsupported_format_raises(self):
        txt = self.tmp / "hello.txt"
        with self.assertRaises(ArchiveError):
            list_archive(txt)

    def test_rar_without_tool_gives_friendly_error(self):
        # Ortamda unrar/7z yoksa anlaşılır hata; varsa gerçek listeleme denenir.
        # Bu test yalnızca hata tipinin ArchiveError olduğunu garanti eder.
        fake = self.tmp / "a.rar"
        fake.write_bytes(b"Rar!\x1a\x07\x00")
        try:
            list_archive(fake)
        except ArchiveError:
            pass  # beklenen: araç yok ya da bozuk arşiv
        except Exception as e:
            self.fail(f"Beklenmeyen hata tipi: {type(e)}: {e}")


class TestArchiveIntegration(unittest.TestCase):
    def test_helpers(self):
        self.assertTrue(integration.is_archive_file("x.zip"))
        self.assertTrue(integration.is_archive_file("x.tar.gz"))
        self.assertFalse(integration.is_archive_file("x.txt"))

    def test_quick_compress_and_extract(self):
        tmp = Path(tempfile.mkdtemp(prefix="vitre-archive-int-"))
        try:
            src = tmp / "a.txt"
            src.write_text("data", encoding="utf-8")
            dest = integration.quick_compress([src], fmt="zip")
            self.assertTrue(dest and dest.is_file())
            out = integration.quick_extract_to_folder(dest)
            self.assertTrue(out and out.is_dir())
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


class TestArchiveDialogs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_dialogs_instantiation(self):
        from src.vitre_archive.dialogs import (
            QVitreArchiveMessageBox, QVitrePasswordDialog,
            NewArchiveDialog, ArchiveProgressDialog,
        )
        # Message box
        msg = QVitreArchiveMessageBox(title="Test", message="Uyarı mesajı", msg_type="warning")
        self.assertIsNotNone(msg)
        msg.close()

        # Password dialog
        pw = QVitrePasswordDialog(title="Parola", message="Parola girin")
        self.assertIsNotNone(pw)
        pw.close()

        # New archive dialog
        tmp = Path(tempfile.mkdtemp(prefix="vitre-test-dlg-"))
        try:
            f = tmp / "sample.txt"
            f.write_text("ok")
            dlg = NewArchiveDialog([f])
            self.assertIsNotNone(dlg)
            vals = dlg.values()
            self.assertEqual(len(vals), 4)
            dlg.close()
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)

        # Progress dialog
        prog = ArchiveProgressDialog(title="Arşivleniyor...", action_text="İşleniyor...")
        self.assertIsNotNone(prog)
        prog.on_progress(10, 50, "belge.pdf")
        self.assertEqual(prog.progress_bar.value(), 20)
        self.assertEqual(prog.pct_label.text(), "20%")
        self.assertIn("belge.pdf", prog.file_label.text())
        prog._on_cancel()
        self.assertTrue(prog.is_cancelled)
        prog.close()

    def test_new_archive_dialog_includes_rar(self):
        from src.vitre_archive.dialogs import NewArchiveDialog
        tmp = Path(tempfile.mkdtemp(prefix="vitre-test-rar-dlg-"))
        try:
            f = tmp / "item.txt"
            f.write_text("content")
            dlg = NewArchiveDialog([f])
            formats = [dlg.fmt_combo.itemData(i) for i in range(dlg.fmt_combo.count())]
            self.assertIn("rar", formats)
            dlg.close()
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


class TestArchiveContextMenuIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vitre-test-menu-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rar_format_metadata(self):
        from src.vitre_archive.models import PRIMARY_CREATE_FORMATS, FORMAT_META
        self.assertIn("rar", PRIMARY_CREATE_FORMATS)
        self.assertTrue(FORMAT_META["rar"][2])

    def test_desktop_shortcut_has_compress_rar(self):
        from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutItem
        shortcut = self.tmp / "app.desktop"
        shortcut.write_text("[Desktop Entry]\nName=App\nExec=app\n", encoding="utf-8")
        btn = DesktopShortcutItem(name="App", icon_name="app", exec_cmd="app", file_path=shortcut)
        menu = btn.create_context_menu()
        submenus = [a.menu() for a in menu.actions() if a.menu()]
        self.assertTrue(any("Compress" in a.text() or "Sıkıştır" in a.text() for a in menu.actions() if a.menu()))
        compress_menu = next(a.menu() for a in menu.actions() if a.menu() and ("Compress" in a.text() or "Sıkıştır" in a.text()))
        sub_texts = [a.text() for a in compress_menu.actions()]
        self.assertTrue(any("RAR" in t for t in sub_texts))
        self.assertTrue(any("ZIP" in t for t in sub_texts))
        self.assertTrue(any("TAR.GZ" in t for t in sub_texts))

    def test_desktop_file_and_folder_have_compress_rar(self):
        from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutItem
        # Test regular file
        doc = self.tmp / "doc.txt"
        doc.write_text("doc")
        btn_doc = DesktopShortcutItem(name="doc.txt", icon_name="text", exec_cmd=str(doc), file_path=doc)
        menu_doc = btn_doc.create_context_menu()
        compress_doc = next(a.menu() for a in menu_doc.actions() if a.menu() and ("Compress" in a.text() or "Sıkıştır" in a.text()))
        self.assertTrue(any("RAR" in t for t in [a.text() for a in compress_doc.actions()]))

        # Test folder
        folder = self.tmp / "subfolder"
        folder.mkdir()
        btn_dir = DesktopShortcutItem(name="subfolder", icon_name="folder", exec_cmd=str(folder), file_path=folder)
        menu_dir = btn_dir.create_context_menu()
        compress_dir = next(a.menu() for a in menu_dir.actions() if a.menu() and ("Compress" in a.text() or "Sıkıştır" in a.text()))
        self.assertTrue(any("RAR" in t for t in [a.text() for a in compress_dir.actions()]))

    def test_desktop_archive_file_actions(self):
        from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutItem
        arch = self.tmp / "sample.rar"
        arch.write_bytes(b"Rar!\x1a\x07\x00")
        btn_arch = DesktopShortcutItem(name="sample.rar", icon_name="package", exec_cmd=str(arch), file_path=arch)
        menu_arch = btn_arch.create_context_menu()
        texts = [a.text() for a in menu_arch.actions()]
        self.assertTrue(any("Archive Manager" in t or "Arşiv Yöneticisi" in t for t in texts))
        self.assertTrue(any("Extract Here" in t or "Buraya Çıkar" in t for t in texts))
        self.assertTrue(any("Extract to Folder" in t or "Klasöre Çıkar" in t for t in texts))

    def test_files_window_compress_rar(self):
        from src.vitre_files.window import FilesContentWidget
        from src.vitre_files.file_model import FileInfo
        widget = FilesContentWidget()
        sample = self.tmp / "data.csv"
        sample.write_text("1,2,3")
        widget.grid_view._selected_items = [FileInfo(sample)]
        menu = widget.create_context_menu()
        compress_menu = next(a.menu() for a in menu.actions() if a.menu() and ("Compress" in a.text() or "Sıkıştır" in a.text()))
        sub_texts = [a.text() for a in compress_menu.actions()]
        self.assertTrue(any("RAR" in t for t in sub_texts))

    def test_password_error_detection_and_helpers(self):
        from src.vitre_archive.engine import ArchivePasswordError, is_password_error
        err1 = ArchivePasswordError("Bu arşiv parolalıdır.")
        self.assertTrue(is_password_error(err1))
        self.assertTrue(is_password_error("Password is required for extraction"))
        self.assertTrue(is_password_error("Hatalı parola veya arşiv şifreli."))
        self.assertTrue(is_password_error("Corrupt input data"))
        self.assertTrue(is_password_error("Failed the read enough data"))
        self.assertFalse(is_password_error("Disk full"))

    def test_encrypted_zip_detection_and_extraction(self):
        import pyzipper
        from src.vitre_archive.engine import (
            extract_archive, is_archive_password_protected, ArchivePasswordError
        )
        zpath = self.tmp / "protected.zip"
        with pyzipper.AESZipFile(zpath, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as zf:
            zf.setpassword(b"secret123")
            zf.writestr("secret.txt", "classified info")

        self.assertTrue(is_archive_password_protected(zpath))

        out_fail = self.tmp / "out_fail_zip"
        with self.assertRaises(Exception) as ctx:
            extract_archive(zpath, out_fail)
        from src.vitre_archive.engine import is_password_error
        self.assertTrue(is_password_error(ctx.exception))

        out_ok = self.tmp / "out_ok_zip"
        extract_archive(zpath, out_ok, password="secret123")
        self.assertTrue((out_ok / "secret.txt").is_file())
        self.assertEqual((out_ok / "secret.txt").read_text(), "classified info")

    def test_encrypted_7z_detection_and_extraction(self):
        import py7zr
        from src.vitre_archive.engine import (
            extract_archive, is_archive_password_protected, is_password_error
        )
        zpath = self.tmp / "protected.7z"
        with py7zr.SevenZipFile(zpath, "w", password="my_7z_password") as z:
            z.writestr("confidential 7z", "7z_data.txt")


        self.assertTrue(is_archive_password_protected(zpath))

        out_fail = self.tmp / "out_fail_7z"
        with self.assertRaises(Exception) as ctx:
            extract_archive(zpath, out_fail)
        self.assertTrue(is_password_error(ctx.exception))

        out_ok = self.tmp / "out_ok_7z"
        extract_archive(zpath, out_ok, password="my_7z_password")
        self.assertTrue((out_ok / "7z_data.txt").is_file())
        self.assertEqual((out_ok / "7z_data.txt").read_text(), "confidential 7z")

    def test_new_archive_dialog_qvitre_selectbox_and_no_hint(self):
        from src.vitre_archive.dialogs import NewArchiveDialog
        from src.vitre_shell.qvitre.selectbox import QVitreSelectBox
        from PySide6.QtWidgets import QLabel

        dlg = NewArchiveDialog([self.tmp / "hello.txt"])
        # 1. Format combo uses QVitreSelectBox
        self.assertIsInstance(dlg.fmt_combo, QVitreSelectBox)
        # 2. Compression level combo uses QVitreSelectBox
        self.assertIsInstance(dlg.level_combo, QVitreSelectBox)
        # 3. Hint card ("ZIP and TAR.GZ open directly...") is removed
        self.assertFalse(hasattr(dlg, "hint"))
        all_labels = dlg.findChildren(QLabel)
        self.assertFalse(any("open directly in 7Zip" in l.text() for l in all_labels))
        # 4. Values test
        name, fmt, level, pwd = dlg.values()
        self.assertTrue(name.endswith(".zip"))
        self.assertEqual(fmt, "zip")
        self.assertEqual(level, 6)
        self.assertIsNone(pwd)



if __name__ == "__main__":
    unittest.main()
