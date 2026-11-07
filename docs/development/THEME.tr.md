# Vitre UI - Tema Sistemi ve Renk Motoru Mimarisi

**Vitre UI Tema Mimarisi**, birleştirilmiş tasarım belirteçleri (design tokens), merkezi renk işleme motoru (`Colors`), anlamsal tema paletleri (`VitrePalette`) ve doğrudan değişken erişimi sağlayan `theme.<DEĞİŞKEN>` proxy yapısından oluşur.

Bu mimari sayesinde bileşenler kendi içlerinde renk parçalama, manuel RGBA hesaplamaları veya sabit string hex/rgba tanımlamaları yapmaz.

---

## 1. Mimari Genel Bakış

Sistem birbiriyle entegre üç katmandan oluşur:

```
┌────────────────────────────────────────────────────────┐
│               Renk Motoru (colors.py)                  │
│ Ana belirteçler (Aksanlar, Slate skalası, Durumlar)    │
│ Fonksiyonlar: rgba(), to_qcolor(), lighten(), darken() │
└───────────────────────────┬────────────────────────────┘
                            │ belirteç ve motoru besler
┌───────────────────────────▼────────────────────────────┐
│              Tema Paletleri (theme.py)                 │
│ DARK_PALETTE & LIGHT_PALETTE (VitrePalette)            │
│ Anlamsal belirteçler: bg_card, text_primary, vb.       │
└───────────────────────────┬────────────────────────────┘
                            │ dinamik olarak sunulur
┌───────────────────────────▼────────────────────────────┐
│             Dinamik Proxy: theme.<DEĞİŞKEN>            │
│ Her bileşen ve görünümde doğrudan erişim               │
│ theme.text_primary, theme.is_dark, theme.rgba()        │
└────────────────────────────────────────────────────────┘
```

---

## 2. Renk Motoru (`src.vitre_ui.Colors`)

[src/vitre_ui/colors.py](file:///c:/Onur/_ArtanOS_Vitre/src/vitre_ui/colors.py) dosyasında tanımlanan `Colors`, ArtanOS ana renk paletini ve matematiksel renk dönüştürme fonksiyonlarını barındırır.

### Ana Renk Belirteçleri

| Grup | Belirteç | Değer | Açıklama |
| :--- | :--- | :--- | :--- |
| **Marka Aksanları** | `Colors.VITRE_CYAN` | `#38bdf8` | Vitre Bayrak Mavisi (Sky 400) |
| | `Colors.VITRE_CYAN_HOVER` | `#7dd3fc` | Sky 300 |
| | `Colors.VITRE_CYAN_ACTIVE` | `#0ea5e9` | Sky 500 |
| | `Colors.VITRE_CYAN_DEEP` | `#0284c7` | Sky 600 |
| | `Colors.VITRE_INDIGO` | `#6366f1` | Indigo 500 |
| | `Colors.VITRE_VIOLET` | `#8b5cf6` | Violet 500 |
| **Durum Renkleri** | `Colors.SUCCESS` | `#10b981` | Zümrüt Yeşili (Emerald 500) |
| | `Colors.WARNING` | `#f59e0b` | Kehribar Sarısı (Amber 500) |
| | `Colors.DANGER` | `#ef4444` | Mercan Kırmızısı (Rose 500) |
| | `Colors.INFO` | `#0ea5e9` | Bilgi Mavisi (Sky 500) |
| **Nötr Skala (Slate)** | `Colors.SLATE_950` | `#020617` | Derin Boşluk |
| | `Colors.SLATE_900` | `#0f172a` | Obsidyen Koyu |
| | `Colors.SLATE_800` | `#1e293b` | Kart / Yüzey Dolgusu |
| | `Colors.SLATE_700` | `#334155` | Yükseltilmiş Öğe |
| | `Colors.SLATE_500` | `#64748b` | Muted Metin / Yer Tutucu |
| | `Colors.SLATE_400` | `#94a3b8` | İkincil Metin |
| | `Colors.SLATE_100` | `#f1f5f9` | Açık Yüzey |
| | `Colors.SLATE_50` | `#f8fafc` | Saf Beyaz Tonu |

### Renk İşleme ve Dönüştürme Araçları

```python
from src.vitre_ui import Colors

# 1. Opaklık ve RGBA Çıktısı Üretme
css_rgba = Colors.rgba("#38bdf8", 0.5)         # -> "rgba(56, 189, 248, 0.50)"
css_from_rgb = Colors.rgba(15, 23, 42, a=0.75) # -> "rgba(15, 23, 42, 0.75)"
translucent = Colors.with_alpha("#ffffff", 0.1) # -> "rgba(255, 255, 255, 0.10)"

# 2. Evrensel PySide6 QColor Dönüştürücü (hex, rgb, rgba ve QColor kabul eder)
qcolor_obj = Colors.to_qcolor("#38bdf8")
qcolor_alpha = Colors.to_qcolor("#38bdf8", alpha=0.5)
qcolor_from_rgba = Colors.to_qcolor("rgba(15, 23, 42, 0.65)")

# 3. Hex Dönüşümü
hex_str = Colors.to_hex(qcolor_obj)            # -> "#38bdf8"
hex_with_alpha = Colors.to_hex(qcolor_alpha, with_alpha=True)

# 4. Renk Açma / Koyu Hale Getirme ve Karıştırma
brighter = Colors.lighten("#0f172a", factor=0.2)
darker = Colors.darken("#38bdf8", factor=0.15)
blended = Colors.blend("#000000", "#ffffff", ratio=0.5)

# 5. Algılanan Parlaklık Testi
if Colors.is_dark(arkaplan_rengi):
    ...
```

---

## 3. Anlamsal Tema Paletleri (`VitrePalette`)

Karanlık (`DARK_PALETTE`) ve Aydınlık (`LIGHT_PALETTE`) modları için tanımlanan anlamsal belirteçler:

### Belirteç Grupları

1. **Yüzeyler ve Akrilik Arka Planlar**:
   - `bg_base`: Uygulama ana pencere taban rengi.
   - `bg_surface`: Akrilik yarı saydam zemin rengi (`rgba(...)`).
   - `bg_surface_solid`: Bulanıklık kapalıyken kullanılan katı zemin rengi.
   - `bg_surface_hover` & `bg_surface_active`: Vurgu ve etkileşim yüzeyleri.
   - `bg_card`: Buzlu cam kart kapsayıcı dolgusu.
   - `bg_input`: Metin giriş kutusu dolgusu.

2. **Kenarlıklar (Borders)**:
   - `border`: Standart kılcal cam kenarlık (`rgba(...)`).
   - `border_bright`: Vurgulanan / hover durumundaki cam kenarlık.
   - `border_muted`: Çok ince ayırıcı ve segment kenarlıkları.
   - `border_focus`: Klavye ve odaklama halkası (aksan rengiyle uyumlu).

3. **Tipografi**:
   - `text_primary`: Ana kontrast metin rengi.
   - `text_secondary`: İkincil açıklamalar ve alt başlıklar.
   - `text_muted`: Soluk metinler, ipuçları ve zaman damgaları.
   - `text_inverse`: Zıt zeminler üzerindeki kontrast metin rengi.
   - `text_accent`: Marka mavisi vurgulu metin rengi.

4. **Kaydırma Çubukları (Scrollbars)**:
   - `scrollbar_thumb`: Standart kaydırma tutamaç rengi.
   - `scrollbar_thumb_hover`: Üzerine gelindiğindeki tutamaç rengi.
   - `scrollbar_thumb_pressed`: Sürükleme esnasındaki tutamaç rengi.
   - `scrollbar_track`: Kaydırma çubuğu kanalı (`transparent`).

---

## 4. Dinamik `theme.<DEĞİŞKEN>` Proxy Erişimi

Bileşenler içinde `VitreTheme.current().text_primary` yazmak veya kurucu fonksiyonlara manuel palet taşımak yerine doğrudan tekil `theme` nesnesi kullanılır:

```python
from src.vitre_ui import theme

# 1. Doğrudan belirteç erişimi:
primary_text = theme.text_primary
card_background = theme.bg_card
brand_accent = theme.accent
scroll_handle = theme.scrollbar_thumb

# 2. Tema durum sorgusu (hem özellik hem fonksiyon gibi çalışır):
if theme.is_dark:
    print("Koyu tema aktif")

if theme.is_light():
    print("Açık tema aktif")

# 3. theme üzerinden Colors araçlarına erişim:
card_glow = theme.rgba(theme.bg_card, 0.80)
accent_qcol = theme.to_qcolor(theme.accent)

# 4. Canlı tema olayları ve mod değişimi:
theme.set_mode("light")   # Modu değiştirir ve tüm dinleyicileri uyarır
theme.toggle_mode()       # Açık / koyu arasında geçiş yapar
theme.subscribe(self.apply_palette) # Canlı tema değişimini dinler
```

---

## 5. Özel Bileşenlerde Kullanım Örneği

Özel bir Vitre UI bileşeni geliştirirken:

```python
from PySide6.QtWidgets import QFrame
from PySide6.QtGui import QPainter, QBrush, QPen
from PySide6.QtCore import QRectF
from src.vitre_ui import theme, Colors, VitreTheme, VitrePalette

class OzelKartWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        
        # Colors.to_qcolor ve theme.<DEĞİŞKEN> kullanımı:
        bg = Colors.to_qcolor(theme.bg_card)
        border = Colors.to_qcolor(theme.border)
        
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)
```

---

## 6. Merkezi UI Sabitleri (`src.vitre_ui.constants`)

Tüm tasarım belirteçleri, boyutlandırma metrikleri, animasyon süreleri ve tema varsayılan değerleri `src/vitre_ui/constants/` klasörü altında merkezileştirilmiştir:

```
src/vitre_ui/constants/
├── __init__.py       # Tüm sabitlerin ve belirteçlerin toplu dışa aktarımı
├── colors.py         # Ana renk belirteçleri (Aksanlar, Durumlar, Nötr Slates, Shell)
├── typography.py     # Yazı tipi aileleri, boyutlar (display -> small), ağırlıklar, skala sözlükleri
├── animations.py     # Süreler (instant -> splash), gecikmeler, zamanlayıcılar, yumuşatma eğrileri
└── theme.py          # Köşe yuvarlama (XS -> XL), boşluklar, bileşen ölçüleri, LIGHT_THEME_DEFAULTS ve DARK_THEME_DEFAULTS
```

### Tema Yardımcıları ve Görünümlerde Kullanım

`getattr(pal, "...", "#0f172a")` gibi yerel dosyalarda dağınık ve sabit string'ler tanımlamak yerine:

```python
from src.vitre_ui.constants import LIGHT_THEME_DEFAULTS, DARK_THEME_DEFAULTS

defaults = LIGHT_THEME_DEFAULTS if is_light else DARK_THEME_DEFAULTS
text_primary = getattr(pal, "text_primary", defaults["text_primary"])
card_bg = getattr(pal, "bg_card", defaults["bg_card"])
```

### Sabitlere Doğrudan Erişim

```python
from src.vitre_ui import constants

# Yarıçap ve bileşen ölçüleri
radius = constants.RADIUS_MD          # 10px
dock_btn_sz = constants.DOCK_BUTTON_SIZE  # 42px

# Tipografi
title_sz = constants.TYPOGRAPHY_SIZES["title"] # 20px
font_fam = constants.FONT_FAMILY_DEFAULT       # "Inter"

# Animasyonlar
anim_dur = constants.DURATION_NORMAL  # 130ms
```

