# 🌐 Artan Linux ve Vitre DE Çoklu Dil, Çeviri ve Derleme Kılavuzu

Bu kılavuz, Vitre Masaüstü Ortamı'ndaki çoklu dil (i18n) ve yerelleştirme (l10n) altyapısının mimarisini, katalog yapısını, çeviri iş akışını, derleme sistemini ve arayüz geliştirirken dikkat edilmesi gereken en iyi uygulamaları açıklar.

[🇬🇧 English version](LANGUAGES.md)

---

## İçindekiler

- [1. Mimari ve Genel Bakış](#1-mimari-ve-genel-bakış)
- [2. Katalog Yapısı ve Desteklenen Diller](#2-katalog-yapısı-ve-desteklenen-diller)
- [3. Kanonik İngilizce Anahtar Standardı ve Anahtar Eşitliği](#3-kanonik-i̇ngilizce-anahtar-standardı-ve-anahtar-eşitliği)
- [4. Çeviri Ekleme ve Güncelleme İş Akışı](#4-çeviri-ekleme-ve-güncelleme-i̇ş-akışı)
- [5. Yeni Bir Dil Ekleme](#5-yeni-bir-dil-ekleme)
- [6. Dil Derleme Altyapısı (`compile_locales.py`)](#6-dil-derleme-altyapısı-compile_localespy)
- [7. Arayüz Geliştirme İpuçları ve Kritik Hatalar](#7-arayüz-geliştirme-i̇puçları-ve-kritik-hatalar)
- [8. Testler ve Kalite Güvencesi](#8-testler-ve-kalite-güvencesi)

---

## 1. Mimari ve Genel Bakış

Vitre DE, `src/vitre_locales` altında konumlandırılmış birleşik, çok katmanlı bir yerelleştirme motoru kullanır. Bu sistem; standart GNU gettext ikili kataloglarını (`.mo`), saf Python sözlük yedeğini (fallback), Debian sistem yerel ayarı algılamasını, sağdan sola (RTL) dinamik arayüz yönlendirmesini ve çalışma anında canlı arayüz yeniden çevirisini bir arada sunar.

```
┌─────────────────────────────────────────────────────────────┐
│                   Vitre Arayüz Bileşenleri                  │
│       _("Settings"), _("Wi-Fi: {ssid}", ssid=x), vb.        │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                  src/vitre_locales Motoru                   │
│   1. GNU gettext .mo ara (/usr/share/locale, po/)           │
│   2. Python Katalog Yedeği (CATALOG[lang][key])             │
│   3. İngilizce Katalog Yedeği (CATALOG["en"][key])          │
│   4. Orijinal msgid Anahtarı                                │
└──────────────────────────────┬──────────────────────────────┘
                               │
          ┌────────────────────┴────────────────────┐
          ▼                                         ▼
┌───────────────────────┐                 ┌───────────────────┐
│ Sistem Tespiti        │                 │ Dinamik Qt Motoru │
│ - /etc/default/locale │                 │ - RTL Yönlendirme │
│ - LC_ALL / LANG       │                 │ - Abone Olayları  │
└───────────────────────┘                 └───────────────────┘
```

### Arama ve Geri Dönüş (Fallback) Sıralaması

Kod içerisinde `_("Metin")` çağrıldığında çeviri çözünürlüğü şu öncelik sırasıyla işletilir:

1. **GNU gettext İkili Dosyası (`.mo`)**:
   - `/usr/share/locale/<lang>/LC_MESSAGES/vitre.mo` (Debian sistem kurulumu)
   - `<repo_root>/usr/share/locale/<lang>/LC_MESSAGES/vitre.mo` (Yerel geliştirme)
   - `<repo_root>/po/<lang>.mo` (Düz dosya önizleme)
2. **Modüler Python Kataloğu**: `src/vitre_locales/languages/<lang>.py`
3. **İngilizce Yedek Katalog**: `src/vitre_locales/languages/en.py`
4. **Anahtarın Kendisi**: Orijinal İngilizce metin.

### Sağdan Sola (RTL) Dil Desteği

Arapça (`ar`), Farsça (`fa`) ve Urduca (`ur`) gibi diller otomatik olarak RTL olarak işaretlenir. `core.py` içindeki `RTL_LANGUAGES` kümesi, ileride İbranice kataloğu eklendiğinde başka bir değişiklik gerekmesin diye `he` kodunu da içerir. `set_language("ar")` fonksiyonu çağrıldığında Qt'nin yerleşim yönü otomatik olarak güncellenir:

```python
app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
```

---

## 2. Katalog Yapısı ve Desteklenen Diller

Çeviriler `src/vitre_locales/languages/` altında modüler bir mimaride saklanır. Eski monolitik `catalogs.py` dosyası her dil için bağımsız modüllere ayrılmış, geriye dönük tam uyumluluk sağlamak adına `catalogs.py` bir köprü (shim) olarak korunmuştur.

```
src/vitre_locales/
├── __init__.py           # Genel API: _, ngettext, set_language vb.
├── core.py               # LocaleManager, gettext yükleyici ve fallback motoru
├── detector.py           # Debian sistem dili algılayıcı ve normalleştirici
├── catalogs.py           # Geriye dönük uyumluluk katmanı (CATALOG'u dışa aktarır)
└── languages/
    ├── __init__.py       # Tüm 36 dil modülünü birleştirip CATALOG sözlüğünü üretir
    ├── en.py             # Kanonik İngilizce temel katalog
    ├── tr.py             # Türkçe çeviriler
    ├── de.py             # Almanca çeviriler
    ├── fr.py             # Fransızca çeviriler
    ├── es.py             # İspanyolca çeviriler
    ├── ru.py             # Rusça çeviriler
    ├── az.py             # Azerbaycan Türkçesi çevirileri
    └── ... (toplam 36 bağımsız dil dosyası)
```

### Desteklenen 36 Dil Listesi

| Kod | Dil | Orijinal Adı | Metin Yönü |
| :--- | :--- | :--- | :--- |
| `ar` | Arapça | العربية | RTL |
| `az` | Azerbaycan Türkçesi | Azərbaycan dili | LTR |
| `bs` | Boşnakça | Bosanski | LTR |
| `cs` | Çekçe | Čeština | LTR |
| `da` | Danca | Dansk | LTR |
| `de` | Almanca | Deutsch | LTR |
| `el` | Yunanca | Ελληνικά | LTR |
| `en` | İngilizce (Kaynak) | English | LTR |
| `es` | İspanyolca | Español | LTR |
| `fa` | Farsça | فارسی | RTL |
| `fil` | Filipince | Filipino | LTR |
| `fr` | Fransızca | Français | LTR |
| `hi` | Hintçe | हिन्दी | LTR |
| `hr` | Hırvatça | Hrvatski | LTR |
| `hu` | Macarca | Magyar | LTR |
| `id` | Endonezce | Bahasa Indonesia | LTR |
| `ja` | Japonca | 日本語 | LTR |
| `ko` | Korece | 한국어 | LTR |
| `ky` | Kırgızca | Кыргызча | LTR |
| `la` | Latince | Latina | LTR |
| `nl` | Felemenkçe | Nederlands | LTR |
| `no` | Norveççe | Norsk | LTR |
| `pl` | Lehçe (Polonyaca) | Polski | LTR |
| `pt` | Portekizce | Português | LTR |
| `ro` | Romence | Română | LTR |
| `ru` | Rusça | Русский | LTR |
| `sk` | Slovakça | Slovenčina | LTR |
| `sl` | Slovence | Slovenščina | LTR |
| `sq` | Arnavutça | Shqip | LTR |
| `sr` | Sırpça | Српски / Srpski | LTR |
| `sv` | İsveççe | Svenska | LTR |
| `th` | Tayca | ไทย | LTR |
| `tr` | Türkçe | Türkçe | LTR |
| `ur` | Urduca | اردو | RTL |
| `uz` | Özbekçe | Oʻzbekcha | LTR |
| `zh` | Basitleştirilmiş Çince | 简体中文 | LTR |

---

## 3. Kanonik İngilizce Anahtar Standardı ve Anahtar Eşitliği

### Kanonik Anahtar Kuralları

1. **Yalnızca İngilizce**: Tüm çeviri anahtarları (`msgid`) **KESİNLİKLE** standart İngilizce olmalıdır. Kod içine gömülü Türkçe veya farklı dilde anahtarlar yasaktır.
2. **Doğru Büyük/Küçük Harf Kullanımı**: Arayüz bağlamına uygun olarak Title Case veya Cümle düzeni kullanılmalıdır (örn. `"Appearance & Theme"`, `"Select File"`, `"This folder is empty"`).
3. **Temiz Boşluklar**: Anahtarın başında veya sonunda gereksiz boşluk bırakılmamalıdır.

```python
# ❌ YANLIŞ (İngilizce olmayan veya kod değişkeni şeklindeki anahtarlar)
_("Ayarlar")
_("Görünüm ve Tema")
_("open_file_btn")

# ✅ DOĞRU (Kanonik İngilizce anahtarlar)
_("Settings")
_("Appearance & Theme")
_("Open")
```

### Kesin %100 Anahtar Eşitliği Kuralı

`src/vitre_locales/languages/<lang>.py` altındaki **her dil dosyası**, `en.py` dosyasındaki anahtarların tamamına eksiksiz olarak sahip olmak zorundadır.

- Yeni bir anahtar eklendiğinde 36 dosyanın tamamına eklenmelidir.
- O dilde yerel bir çeviri henüz hazır değilse, geçici olarak İngilizce metin verilir.
- Bu eşitlik otomatik birim testlerinde garanti altına alınmıştır:

```python
en_keys = set(CATALOG["en"].keys())
for lang, table in CATALOG.items():
    assert len(table) == len(en_keys)
    assert set(table.keys()) == en_keys
```

---

## 4. Çeviri Ekleme ve Güncelleme İş Akışı

### 1. Adım: Arayüz Kodunda Metinleri Sarmalama

`src.vitre_locales` paketinden `_` fonksiyonunu içe aktarın:

```python
from src.vitre_locales import _

label = QLabel(_("Display Settings"))
button = QPushButton(_("Save Changes"))
```

Dinamik değerler için isimlendirilmiş parametreler (`kwargs`) kullanın:

```python
status_text = _("Connected to {network}", network=ssid)
battery_text = _("Battery: {level}%", level=percent)
```

Çoğul ifadeler için `ngettext` kullanın:

```python
from src.vitre_locales import ngettext

msg = ngettext("{n} item selected", "{n} items selected", count)
```

### 2. Adım: Anahtarları Kataloglara Ekleme

1. Anahtarı ve varsayılan metni `src/vitre_locales/languages/en.py` dosyasına ekleyin:
   ```python
   "Display Settings": "Display Settings",
   ```
2. Türkçe çevirisini `src/vitre_locales/languages/tr.py` dosyasına ekleyin:
   ```python
   "Display Settings": "Ekran Ayarları",
   ```
3. Anahtarı `src/vitre_locales/languages/*.py` altındaki diğer 34 dil dosyasına eşit şekilde yayın.

### 3. Adım: Dilleri Derleme

Saf Python derleyici betiğini çalıştırın:

```bash
python3 scripts/compile_locales.py
# veya Makefile ile:
make locales
```

---

## 5. Yeni Bir Dil Ekleme

Sisteme yeni bir dil eklemek için (örneğin İbranice `he` — `core.py` içinde RTL olarak ilan edilmiş ancak kataloğu henüz yok):

1. **Katalog Modülünü Oluşturun**:
   `src/vitre_locales/languages/he.py` dosyasını açın:
   ```python
   from typing import Dict

   CATALOG: Dict[str, str] = {
       "Settings": "הגדרות",
       # ... tüm kanonik anahtarları kopyalayıp çevirilerini yazın
   }
   ```

2. **Toplayıcıya Kaydedin**:
   `src/vitre_locales/languages/__init__.py` dosyasına ekleyin:
   ```python
   from . import (
       ar, az, bs, cs, da, de, el, en, es, ...
   )

   CATALOG: Dict[str, Dict[str, str]] = {
       # ...
       "he": he.CATALOG,
   }
   ```

3. **RTL Durumunu Belirleyin**:
   Eğer eklenen dil sağdan sola yazılıyorsa `src/vitre_locales/core.py` içindeki `RTL_LANGUAGES` kümesine ekleyin.

4. **Derleyin ve Test Edin**:
   ```bash
   python3 scripts/compile_locales.py
   python3 -m unittest tests.test_vitre_locales -v
   ```

---

## 6. Dil Derleme Altyapısı (`compile_locales.py`)

Vitre ekosistemi, GNU gettext araçlarına gereksinim duymayan, saf Python ile yazılmış bir `.po` ve ikili `.mo` derleyiciye (`scripts/compile_locales.py`) sahiptir.

### Sıfır Dış Bağımlılık

Klasik Linux sistemlerinde gettext derlemesi için `gettext` ve `msgfmt` ikili paketlerinin kurulu olması gerekir. Vitre derleyicisi ise gettext `.mo` dosya yapısını doğrudan Python `struct.pack` kütüphanesiyle üretir. Bu sayede:
- Debian / Ubuntu sunucularında,
- Windows geliştirme ortamlarında,
- macOS sistemlerinde,
- Ekstra paket yöneticisine ihtiyaç duymadan doğrudan çalışır.

### Üretilen Çıktılar

`python3 scripts/compile_locales.py` komutu şu dosyaları otomatik olarak üretir:

| Dizin / Dosya | Amaç | Format |
| :--- | :--- | :--- |
| `po/vitre.pot` | Ana çeviri şablonu | Standart GNU gettext POT |
| `po/<lang>.po` | Okunabilir PO çeviri dosyaları | Standart GNU gettext PO |
| `po/<lang>.mo` | Hızlı geliştirme için düz ikili dosyalar | Standart GNU gettext MO |
| `usr/share/locale/<lang>/LC_MESSAGES/vitre.mo` | Debian (.deb) paketine girecek sistem hiyerarşisi | Standart GNU gettext MO |

---

## 7. Arayüz Geliştirme İpuçları ve Kritik Hatalar

### ⚠️ Python Değişken Gölgeleme Hatası (`UnboundLocalError`)

Python'da bir fonksiyon içerisinde herhangi bir değişkene atama yapıldığında, o değişken fonksiyonun tamamında yerel değişken kabul edilir. `_("...")` çağrısı yapılan bir fonksiyonda `_` değişkenine bir değer atanırsa (örneğin demet açma işleminde), Python `_` fonksiyonunu yerel tanımsız değişken sanarak şu hatayı verir:

```text
UnboundLocalError: cannot access local variable '_' where it is not associated with a value
```

#### Hatalı Kod Örneği
```python
# ❌ TEHLİKELİ: _ değişkenine atama yapmak gettext _ fonksiyonunu gölgeler!
file_path, _ = QVitreFileDialog.getOpenFileName(self, _("Open File"))

for _, item in enumerate(items):
    print(_("Item: {x}", x=item))
```

#### Güvenli ve Doğru Kullanım
```python
# ✅ GÜVENLİ: _ yerine _filter, _unused, _btn veya _idx kullanın
file_path, _filter = QVitreFileDialog.getOpenFileName(self, _("Open File"))

for _idx, item in enumerate(items):
    print(_("Item: {x}", x=item))
```

---

### ⚠️ Qt Kısayol Tuşu İşareti (`&`) ve Karakter Kaçırma

Qt bileşenleri (`QPushButton`, `QLabel`, `QAction`, `QCheckBox` vb.), metin içindeki tekli ve yalın `&` karakterini klavye kısayolu (mnemonic accelerator) olarak yorumlar. Bu durum, `&` işaretinden sonra gelen harfin altını çizer ve `&` simgesini gizler:

- **Sorun**: `"Devices & Printers"` metninin `"Aygıtlar & Yazıcılar"` olarak çevrilmesi durumunda Qt bunu `"Aygıtlar _Yazıcılar"` biçiminde gösterir veya `&` işaretini tamamen yutar.
- **Çeviri Kuralı**: Katalog çevirilerinde `&` karakterini hedef dilin doğal bağlacına dönüştürün (örneğin Türkçe için `"ve"`, Almanca için `"und"`, Fransızca için `"et"`).
- **Sabit Karakter Kuralı**: Bir arayüz butonunda veya menüde mutlaka gerçek `&` karakterinin görünmesi gerekiyorsa karakteri çift olarak (`&&`) kaçırın.

---

### Çalışma Anında Canlı Yeniden Çeviri (`retranslate_ui`)

Kullanıcı Vitre Ayarlar'dan dili değiştirdiğinde pencerelerin kapatılıp açılmasına gerek kalmadan arayüzün anında güncellenmesi gerekir.

Bunun için görünümlerde `retranslate_ui(self)` fonksiyonunu uygulayın ve `vitre_locales` dil değişikliği olayına abone olun:

```python
import src.vitre_locales as vl

class MySettingsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        vl.subscribe(self._on_language_changed)

    def _on_language_changed(self, lang_code: str):
        self.retranslate_ui()

    def retranslate_ui(self):
        self.title_label.setText(vl._("My View Title"))
        self.save_btn.setText(vl._("Save"))
```

---

### Türkçe Çevirilerde Fiil ve Sıfat Ayrımı

İngilizce'de aynı kelime hem eylem (buton) hem de durum (sıfat) olabilmektedir. Buton ve menü eylemlerinde mutlaka emir/fiil kipi kullanılmalıdır:

| İngilizce Anahtar | Bağlam | Doğru Türkçe | Hatalı Türkçe |
| :--- | :--- | :--- | :--- |
| `"Open"` | Buton / Eylem | `"Aç"` | `"Açık"` (Sıfat) |
| `"Close"` | Buton / Eylem | `"Kapat"` | `"Kapalı"` (Sıfat) |
| `"Cancel"` | Buton / Eylem | `"İptal"` | `"Vazgeç"` / `"İptal Et"` |
| `"Save"` | Buton / Eylem | `"Kaydet"` | `"Kayıt"` |

---

### Yerelleştirilmiş Linux Kullanıcı Dizinleri (XDG User Dirs)

Linux işletim sistemlerinde kullanıcının ev dizinindeki alt klasörler sistem diline göre adlandırılır (örneğin Türkçe kurulumda `Masaüstü`, `İndirilenler`, `Belgeler`).

Dosya seçici pencerelerinde (`QVitreFileDialog`) klasör yollarını İngilizce olarak sabitlemeyin (`Desktop` gibi). İki dilli dinamik kontrol mekanizmasını kullanın:

```python
home = Path.home()
candidates = [
    home / "Desktop",
    home / "Masaüstü",
]
for p in candidates:
    if p.exists() and p.is_dir():
        # Konumlar kenar çubuğuna ekle
        break
```

---

## 8. Testler ve Kalite Güvencesi

Vitre DE, çeviri bütünlüğünü korumak için otomatik test paketleri içerir:

- **`tests/test_vitre_locales.py`**:
  - 36 dil arasında %100 anahtar eşitliği ve simetrik kontrol
  - İngilizce kaynak ve Türkçe çeviri doğrulukları
  - Almanca `kwargs` ile biçimlendirme
  - İngilizce geri dönüş (fallback) hiyerarşisi
  - `ngettext` tekil/çoğul biçimleri
  - RTL dil algılaması
  - Dinamik yerleşim yönü geçişi (`Qt.LayoutDirection`)
  - Debian `/etc/default/locale` algılama ve normalleştirme
- **`tests/test_file_dialog_i18n.py`**:
  - `QVitreFileDialog` çevirileri ve çift dilli dizin tespiti
- **`tests/test_icons_view.py`**:
  - `IconsView` dinamik `retranslate_ui` ve çoklu dil doğrulaması

### Dil Testlerini Çalıştırma

```bash
# Sadece dil testlerini çalıştırın:
python3 -m unittest tests.test_vitre_locales -v

# Dosya seçici testlerini çalıştırın:
python3 -m unittest tests.test_file_dialog_i18n -v

# Tüm test paketini çalıştırın:
make test
# veya:
python3 -m unittest discover -s tests -v
```
