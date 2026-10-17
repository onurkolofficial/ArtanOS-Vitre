# Uygulamaya Özel Yerelleştirme ve Çok Dillilik (i18n) Rehberi

Bu kılavuz, **Vitre UI**, `VitreApplication` yaşam döngüsü ve modüler `locales/` dizin standardını kullanarak **Artan Linux** yerel uygulamalarının nasıl yerelleştirileceğini (çok dilli hale getirileceğini) açıklar.

---

## 1. Yerelleştirme Mimarisinin Genel Görünümü

Artan Linux, masaüstünü veya uygulamaları yeniden başlatmaya gerek kalmadan 36 farklı dili anında çalışma zamanında (runtime dynamic) değiştirebilen modern bir altyapıya sahiptir.

```
+--------------------------------------------------------------------------+
|                  Vitre Masaüstü Kabuğu (Dil Ayarları)                    |
|                (Kullanıcı dil değiştirir: Örn: İngilizce -> Türkçe)      |
+--------------------------------------------------------------------------+
                                     │ (Sistem genelinde dil sinyali)
                                     ▼
+--------------------------------------------------------------------------+
|  VitreApplication Çekirdeği (on_locale_changed)                          |
|  - CLI geçersiz kılma: --locale <kod>                                    |
|  - Sistem abonelikleri: VitreTheme ve i18n dinleyicileri                 |
+--------------------------------------------------------------------------+
                                     │
                                     ▼
+--------------------------------------------------------------------------+
|  Yerel Uygulama (VitreWindow / Özel Widget'lar)                          |
|  - Uygulamanın kendi locales/ dizininden çevirileri yükler               |
|  - retranslate_ui() metodunu dinamik olarak tetikler                     |
+--------------------------------------------------------------------------+
```

---

## 2. Uygulama Dizininde `locales/` Klasör Düzeni

Modüler klasör standardımıza göre, her uygulama kendi çevirilerini izole şekilde `locales/` dizininde barındırır:

```
src/vitre_<uygulama_adi>/
├── __init__.py
├── main.py
├── app.py
├── window.py
│
└── locales/
    ├── tr/
    │   ├── LC_MESSAGES/
    │   │   ├── messages.po   # Düzenlenebilir çeviri kaynak dosyası
    │   │   └── messages.mo   # Derlenmiş gettext ikili (binary) dosyası
    │   └── messages.json     # Alternatif hafif JSON formatı
    ├── en/
    │   ├── LC_MESSAGES/
    │   │   ├── messages.po
    │   │   └── messages.mo
    │   └── messages.json
    └── README.md
```

---

## 3. Çevrilebilir Kod Yazımı

### 1. Metinleri İşaretleme: `_("...")`
Arayüzde kullanıcıya görünen tüm metinleri gettext çeviri sarmalayıcısı `_()` içine alın:

```python
from src.vitre_shell.i18n import _

etiket = QLabel(_("Standart Mod"))
buton = QPushButton(_("Hesapla"))
```

### 2. Çoğul İfadelerin Yönetimi: `ngettext(...)`
Adet ve sayıya bağlı değişen cümleler için `ngettext` kullanın:

```python
from src.vitre_shell.i18n import ngettext

mesaj = ngettext(
    "%d dosya seçildi",
    "%d dosya seçildi",
    sayi
) % sayi
```

### 3. Dinamik Dil Yenileme Deseni (`retranslate_ui`)
Uygulama açıkken dil değiştiğinde pencerenin anında yeni dilde güncellenmesi için `retranslate_ui()` metodunu uygulayın:

```python
from src.vitre_ui import VitreWindow
from src.vitre_shell.i18n import _

class BenimPencerem(VitreWindow):
    def __init__(self):
        super().__init__(title=_("Benim Uygulamam"), app_id="benim-uygulama")
        self._init_ui()

    def _init_ui(self):
        self.btn_kaydet = QPushButton(self)
        self.btn_iptal = QPushButton(self)
        self.retranslate_ui()

    def retranslate_ui(self, *args):
        # Pencere başlık çubuğunu yeniden çevirin
        super().retranslate_ui()
        # Alt bileşenlerin metinlerini güncelleyin
        self.btn_kaydet.setText(_("Kaydet"))
        self.btn_iptal.setText(_("İptal"))
        self.btn_kaydet.setToolTip(_("Belgeyi diske kaydet (Ctrl+S)"))
```

---

## 4. Yaşam Döngüsü Entegrasyonu (`on_locale_changed`)

`VitreApplication` sınıfı, sistem dili değiştiğinde otomatik tetiklenen özel bir kancaya sahiptir:

```python
from src.vitre_ui import VitreApplication

class BenimUygulamam(VitreApplication):
    def on_locale_changed(self, locale_code: str) -> None:
        """Sistem dili değiştiğinde (örneğin 'tr', 'en', 'de') tetiklenir."""
        print(f"[Uygulama] Dil değiştirildi: {locale_code}")
        if self.main_window and hasattr(self.main_window, "retranslate_ui"):
            self.main_window.retranslate_ui()
```

---

## 5. Komut Satırından Farklı Dillerde Test Etme

Uygulamanızın çok dilli davranışını test etmek için dahili `--locale` parametresini kullanabilirsiniz:

```bash
# Türkçe başlatma
python src/vitre_calculator/main.py --locale tr

# İngilizce başlatma
python src/vitre_calculator/main.py --locale en

# CLI hesaplama modunda dil testi
python src/vitre_calculator/main.py --locale tr --c "(2x10)/4"
```

---

## 6. Dil Dosyalarını Derleme (`.po` -> `.mo`)

`.po` uzantılı kaynak çeviri dosyalarından `.mo` ikili kataloglarını üretmek için:

```bash
# Standart GNU gettext aracıyla:
msgfmt locales/tr/LC_MESSAGES/messages.po -o locales/tr/LC_MESSAGES/messages.mo

# Veya Vitre derleme betiğiyle:
python scripts/compile_locales.py
```
