# Artan Linux ve Vitre DE Uluslararasılaştırma (i18n) ve Diller Kılavuzu

Artan Linux ve Vitre Masaüstü Ortamı, endüstri standardı olan **GNU gettext** mimarisi üzerine kurulu küresel ve kapsamlı bir çoklu dil desteğine sahiptir.

---

## 1. Desteklenen Diller (36 Dil Kataloğu)

Sistem `po/` dizini altında eksiksiz 36 dil çeviri dosyasıyla birlikte gelir ve bu dosyalar `src/vitre_locales/` altına ikili kataloglar halinde derlenir:

| Dil Kodu | Dil (Yerel Adı) | Dil (İngilizce Adı) |
| :--- | :--- | :--- |
| **`tr`** | Türkçe | Turkish (Birincil / Ana Dil) |
| **`en`** | English | English (Evrensel Temel) |
| **`ar`** | العربية | Arabic |
| **`az`** | Azərbaycan dili | Azerbaijani |
| **`bs`** | Bosanski | Bosnian |
| **`cs`** | Čeština | Czech |
| **`da`** | Dansk | Danish |
| **`de`** | Deutsch | German |
| **`el`** | Ελληνικά | Greek |
| **`es`** | Español | Spanish |
| **`fa`** | فارسی | Persian |
| **`fil`**| Filipino | Filipino |
| **`fr`** | Français | French |
| **`hi`** | हिन्दी | Hindi |
| **`hr`** | Hrvatski | Croatian |
| **`hu`** | Magyar | Hungarian |
| **`id`** | Bahasa Indonesia | Indonesian |
| **`ja`** | 日本語 | Japanese |
| **`ko`** | 한국어 | Korean |
| **`ky`** | Кыргызча | Kyrgyz |
| **`la`** | Latina | Latin |
| **`nl`** | Nederlands | Dutch |
| **`no`** | Norsk | Norwegian |
| **`pl`** | Polski | Polish |
| **`pt`** | Português | Portuguese |
| **`ro`** | Română | Romanian |
| **`ru`** | Русский | Russian |
| **`sk`** | Slovenčina | Slovak |
| **`sl`** | Slovenščina | Slovenian |
| **`sq`** | Shqip | Albanian |
| **`sr`** | Српски | Serbian |
| **`sv`** | Svenska | Swedish |
| **`th`** | ไทย | Thai |
| **`ur`** | اردو | Urdu |
| **`uz`** | Oʻzbekcha | Uzbek |
| **`zh`** | 简体中文 | Simplified Chinese |

---

## 2. Yerelleştirme Mimarisi

```
Python Kaynak Kodları
    |
    v (xgettext ayıklama)
po/vitre.pot (Ana Çeviri Şablonu)
    |
    +---> po/tr.po  (Türkçe çeviriler)
    +---> po/de.po  (Almanca çeviriler)
    +---> po/fr.po  (Fransızca çeviriler)
    |
    v (python3 scripts/compile_locales.py / msgfmt)
src/vitre_locales/languages/<dil>.mo
    |
    v (Çalışma anı gettext sorgusu)
Vitre Kabuğu ve Uygulama Arayüzleri
```

1. **`po/vitre.pot`**: Tüm Vitre uygulamalarındaki ve masaüstü kabuğundaki çevrilebilir metinleri içeren şablon dosyasıdır.
2. **`po/<dil>.po`**: Her dil için metinlerin `msgid` (özgün İngilizce) ve `msgstr` (çeviri) eşleşmelerini içeren düzenlenebilir kataloglardır.
3. **`src/vitre_locales/languages/<dil>.mo`**: Çalışma anında anlık okuma performansı sağlayan ikili (binary) gettext dosyalarıdır.

---

## 3. Geliştirici Kılavuzu: Kod İçinde Çeviri Kullanımı

### Python Kodunda `_()` Kullanımı:
```python
from src.vitre_shell.core.i18n import _

# Sabit arayüz metinleri:
title = _("Settings")
status = _("Ready")

# Değişken içeren metinler (her zaman adlandırılmış parametre kullanın):
message = _("Found {count} files in '{folder}'").format(count=dosya_sayisi, folder=dizin_adi)
```

> [!IMPORTANT]
> `_()` çağrısının içine asla doğrudan `%` veya `.format()` yerleştirmeyin (`_("Dosya %d" % n)` yanlıştır). gettext aracı yalnızca sabit metin dizgisini şablona çıkarabilmelidir.

---

## 4. Çevirilerin Güncellenmesi ve Derlenmesi

### Çeviri Düzenleme:
Çevirmenler **POEdit**, **Lokalize** gibi grafiksel araçlarla veya herhangi bir metin düzenleyiciyle `po/<dil>.po` dosyasını açıp düzenleyebilir:

```po
msgid "Cancel"
msgstr "İptal"

msgid "Save As..."
msgstr "Farklı Kaydet..."
```

### İkili Katalogların Derlenmesi:
Düzenlenen `.po` dosyalarını sisteme aktarmak için derleyici betiği çalıştırın:

```bash
# Python ile:
python3 scripts/compile_locales.py

# veya Makefile ile:
make locales
```

---

## 5. Çalışma Anında Dil Değiştirme

- **Masaüstü Genelinde Dil Değişimi**: `vitre_settings` uygulamasındaki **Dil ve Bölge** ekranından dil seçildiğinde ayar `~/.config/artan/settings.json` dosyasına yazılır ve tüm açık pencerelere anında dil yenileme sinyali gönderilir.
- **Komut Satırından Geçici Dil ile Başlatma**:
  ```bash
  vitre-files --locale de
  vitre-calculator --locale ja
  ```
