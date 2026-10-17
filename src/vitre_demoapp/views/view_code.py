# -*- coding: utf-8 -*-
"""
Vitre Demo App - Developer Code Snippets & Architecture Guide (view_code.py)
Provides copy-pasteable boilerplate templates and reference code for developers
creating native Artan OS applications using VitreApplication and Vitre UI.
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit,
    QScrollArea, QFrame, QApplication
)

from src.vitre_ui import (
    QVitreCard, QVitreButton, QVitreSelectBox, QVitreNotification,
    QVitreAlert
)

SNIPPETS = {
    "1. Standart Vitre Uygulaması Başlangıç Şablonu (Boilerplate)": '''# -*- coding: utf-8 -*-
"""
Artan OS Native Application Template
Powered by VitreApplication and Vitre UI
"""
import sys
from pathlib import Path
from src.vitre_ui import (
    VitreApplication, VitreWindow, VitreButton, VitreCard, VitreTheme
)
from PySide6.QtWidgets import QLabel, QVBoxLayout

class MyApplication(VitreApplication):
    def __init__(self):
        super().__init__(
            app_id="com.artan.my_app",
            app_title="My First Artan App",
            icon="app",
            version="1.0.0",
            single_instance=True,
            default_settings={"sidebar_visible": True}
        )

    def on_init(self):
        # Uygulama ve ayarlar hazır olduğunda çalışır
        print("[App] on_init: Servisler başlatıldı.")

    def create_main_window(self):
        # Akrilik arka planlı ana pencere oluşturma
        win = VitreWindow(title=self.app_title, app_id=self.app_id, width=800, height=500)
        
        card = VitreCard(win)
        layout = VitreCard.card_layout(card)
        layout.addWidget(QLabel("Merhaba Artan OS Vitre!"))
        
        btn = VitreButton("Bana Tıkla", variant="accent")
        btn.clicked.connect(lambda: print("Butona tıklandı!"))
        layout.addWidget(btn)
        
        win.set_content_widget(card)
        return win

    def on_start(self):
        print("[App] on_start: Pencere gösterildi, döngü başladı.")

    def on_new_instance(self, args, cwd):
        print(f"[App] İkinci kopya açıldı! Gelen argümanlar: {args}")
        self.activate_main_window()

if __name__ == "__main__":
    sys.exit(MyApplication().run())
''',

    "2. Yaşam Döngüsü Kancaları (Lifecycle Hooks Cheat Sheet)": '''# =============================================================================
# VitreApplication Yaşam Döngüsü Metodları (Lifecycle Hooks)
# =============================================================================

class FullLifecycleApp(VitreApplication):
    def on_init(self):
        # Ayarlar yüklendikten hemen sonra çalışır
        pass

    def on_start(self):
        # Pencere ekrana geldikten ve event loop başladıktan hemen sonra çalışır
        pass

    def on_window_created(self, window):
        # Ana pencere oluşturulduğunda çalışır
        pass

    def on_pause(self):
        # Sistem uykuya geçtiğinde veya tüm pencereler simge durumuna küçüldüğünde
        pass

    def on_resume(self):
        # Pencere tekrar öne geldiğinde veya sistem uyandığında
        pass

    def on_theme_changed(self, theme_mode, palette):
        # Sistem Koyu/Açık teması veya aksan rengi değiştiğinde
        pass

    def on_locale_changed(self, locale_code):
        # Dil değiştiğinde çalışır
        pass

    def on_new_instance(self, args, cwd):
        # Tekil oturum modunda ikinci kez çalıştırıldığında tetiklenir
        pass

    def on_open_file(self, file_path):
        # Çift tıklanan veya komut satırından gelen dosyayı açmak için
        pass

    def on_save_state(self, state_dict):
        # Kapanırken oturumu/açık sekmeleri kalıcı kaydetmek için
        state_dict["open_file"] = "/path/to/last.txt"

    def on_restore_state(self, state_dict):
        # Açılışta önceki durumu geri yüklemek için
        last_file = state_dict.get("open_file")

    def on_terminate(self):
        # Kapanırken en son temizlik adımı
        pass
''',

    "3. Vitre UI Bileşenlerini Kullanma (Component Usage)": '''from src.vitre_ui import (
    QVitreButton, QVitreSwitch, QVitreCheckbox,
    QVitreSlider, QVitreInput, QVitreSearchInput,
    QVitreCard, QVitreAlert, QVitreNotification
)

# Butonlar
btn_save = QVitreButton("Kaydet", variant="accent")
btn_del = QVitreButton("Sil", variant="danger")

# Seçim Kontrolleri
sw_dark = QVitreSwitch("Karanlık Mod", checked=True)
chk_agree = QVitreCheckbox("Koşulları kabul ediyorum")

# Arama Alanı
search = QVitreSearchInput(placeholder="Uygulama ara...")
search.textChanged.connect(filter_items)

# Modal Alert ve Toast Bildirim
QVitreAlert.show_alert(parent, "Bilgi", "İşlem tamamlandı!")
QVitreNotification(title="İndirme Bitti", message="Dosya kaydedildi.").show_toast()
'''
}


class CodeView(QWidget):
    """Developer code reference with interactive snippet switcher and clipboard copy."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        card = QVitreCard(self)
        card_layout = QVitreCard.card_layout(card)

        # Header
        top_row = QHBoxLayout()
        lbl_title = QLabel("Geliştirici SDK & Kod Rehberi", self)
        lbl_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        top_row.addWidget(lbl_title)

        self.btn_copy = QVitreButton("Kodu Kopyala", variant="accent", size="small", parent=self)
        self.btn_copy.clicked.connect(self._copy_code)
        top_row.addWidget(self.btn_copy)
        card_layout.addLayout(top_row)

        lbl_desc = QLabel("Artan OS Vitre için yeni uygulama geliştirirken kullanabileceğiniz hazır şablonlar:", self)
        lbl_desc.setStyleSheet("color: #94a3b8; font-size: 12px;")
        card_layout.addWidget(lbl_desc)

        # Snippet selector
        self.selector = QVitreSelectBox(parent=self)
        for name in SNIPPETS.keys():
            self.selector.addItem(name)
        self.selector.currentTextChanged.connect(self._on_snippet_changed)
        card_layout.addWidget(self.selector)

        # Code display area
        self.code_edit = QTextEdit(self)
        self.code_edit.setReadOnly(True)
        self.code_edit.setStyleSheet("""
            QTextEdit {
                background: rgba(15, 23, 42, 0.85);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                color: #e2e8f0;
                font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
                font-size: 12px;
                line-height: 1.5;
                padding: 12px;
            }
        """)
        first_key = list(SNIPPETS.keys())[0]
        self.code_edit.setPlainText(SNIPPETS[first_key])
        card_layout.addWidget(self.code_edit, 1)

        layout.addWidget(card)

    def _on_snippet_changed(self, snippet_name: str):
        if snippet_name in SNIPPETS:
            self.code_edit.setPlainText(SNIPPETS[snippet_name])

    def _copy_code(self):
        text = self.code_edit.toPlainText()
        clipboard = QApplication.clipboard()
        clipboard.setText(text)
        QVitreAlert.show_alert(
            self,
            title="Kopyalandı",
            message="Kod şablonu panoya kopyalandı! Yeni bir Python dosyasında kullanabilirsiniz.",
            alert_type=QVitreAlert.ALERT_INFO
        )
