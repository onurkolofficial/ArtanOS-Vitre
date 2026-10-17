# Artan OS Vitre ile Geliştirmeye Başlarken

Bu hızlı başlangıç kılavuzu, geliştirme ortamınızı kurmanızı ve **Vitre UI** ile **VitreApplication** yaşam döngüsü mimarisini kullanarak **Artan Linux** için ilk yerel masaüstü uygulamanızı oluşturmanızı sağlar.

---

## 1. Ön Koşullar ve Ortam Kurulumu

Yerel Vitre uygulamaları Python 3.10+ ve PySide6 (Qt 6) üzerinde çalışır.

### Bağımlılıkların Kurulumu (Debian / Ubuntu / Artan OS):
```bash
sudo apt update
sudo apt install python3 python3-pip python3-pyside6 python3-pyside6.qtsvg
```

---

## 2. İlk Vitre Uygulamanız (Merhaba Dünya)

`merhaba_vitre.py` adında yeni bir dosya oluşturun:

```python
# -*- coding: utf-8 -*-
import sys
from pathlib import Path
from PySide6.QtWidgets import QLabel, QVBoxLayout

# Vitre çekirdek modüllerini içe aktarın
from src.vitre_ui import (
    VitreApplication, VitreWindow, VitreButton, VitreCard, VitreTheme
)

class MerhabaVitreApp(VitreApplication):
    def __init__(self):
        super().__init__(
            app_id="com.artan.merhaba_vitre",
            app_title="Merhaba Vitre",
            icon="app",
            version="1.0.0",
            single_instance=True,
            default_settings={"tiklama_sayisi": 0}
        )

    def on_init(self):
        print(f"[Uygulama] on_init: Başlatıldı. Kayıtlı tıklama: {self.settings.get('tiklama_sayisi')}")

    def create_main_window(self):
        win = VitreWindow(title=self.app_title, app_id=self.app_id, width=640, height=420)

        # Merkezi Akrilik Kart
        card = VitreCard(win)
        layout = VitreCard.card_layout(card, margin=20, spacing=14)

        lbl_greeting = QLabel("Artan Linux Yerel Masaüstüne Hoş Geldiniz!", win)
        lbl_greeting.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 700;")
        layout.addWidget(lbl_greeting)

        self.lbl_counter = QLabel(f"Buton tıklaması: {self.settings.get('tiklama_sayisi')}", win)
        self.lbl_counter.setStyleSheet("color: #38bdf8; font-size: 13px;")
        layout.addWidget(self.lbl_counter)

        btn = VitreButton("Bana Tıkla!", variant="accent", parent=win)
        btn.clicked.connect(self._on_button_clicked)
        layout.addWidget(btn)

        layout.addStretch()
        win.set_content_widget(card)
        return win

    def _on_button_clicked(self):
        sayi = self.settings.get("tiklama_sayisi", 0) + 1
        self.settings.set("tiklama_sayisi", sayi)
        self.lbl_counter.setText(f"Buton tıklaması: {sayi}")

    def on_start(self):
        print("[Uygulama] on_start: Ana pencere gösterildi, olay döngüsü devrede.")

if __name__ == "__main__":
    sys.exit(MerhabaVitreApp().run())
```

### Uygulamanızı Çalıştırma:
```bash
python merhaba_vitre.py
```

Uygulamanız açıkken terminalden aynı komutu ikinci kez çalıştırın. `SingleInstanceGuard` sayesinde ikinci komut anında ilk pencereyi öne getirecektir!

---

## 3. Vitre Demo Uygulamasını (`vitre_demoapp`) İnceleme

Tüm UI bileşenlerini ve yaşam döngüsü kancalarını içeren eksiksiz bir referans uygulaması sunuyoruz:

```bash
# Vitrin uygulamasını başlatın
python src/vitre_demoapp/main.py

# Komut satırı argümanları testi
python src/vitre_demoapp/main.py --help
python src/vitre_demoapp/main.py --theme light
```

Sekmelerin, alert kutularının, bildirimlerin, arama alanlarının ve kalıcı ayarların nasıl bağlandığını görmek için `src/vitre_demoapp/` klasörünü inceleyin.

---

## 4. Testleri Çalıştırma

Geliştirdiğiniz uygulamaları doğrulamak için otomatik test paketlerini çalıştırın:

```bash
# Yaşam döngüsü test paketini çalıştırın
python -m unittest tests/test_vitre_app_lifecycle.py

# Vitre UI çekirdek bileşen test paketini çalıştırın
python -m unittest tests/test_vitre_ui_core.py
```

---

## 5. Masaüstü Kısayolu ve Entegrasyon (.desktop dosyası)

Uygulamanızı Vitre Shell uygulama menüsüne eklemek için `/usr/share/applications/<app_id>.desktop` dosyası oluşturun:

```ini
[Desktop Entry]
Name=Merhaba Vitre
Comment=İlk Yerel Artan Linux Uygulamam
Exec=python3 /opt/uygulamam/main.py %F
Icon=app
Terminal=false
Type=Application
Categories=Utility;
StartupWMClass=com.artan.merhaba_vitre
```
