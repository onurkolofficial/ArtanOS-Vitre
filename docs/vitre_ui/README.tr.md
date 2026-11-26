# Vitre UI Arayüz Bileşen Seti Başvuru Kılavuzu

**Vitre UI**, **Artan OS** yerel masaüstü uygulamaları için geliştirilmiş, **PySide6 (Qt 6)** tabanlı resmi akrilik tasarım sistemi ve grafiksel kullanıcı arayüzü kütüphanesidir.

---

## 1. Genel Bakış ve Mimari

Vitre UI, ultra modern buzlu cam (frosted glass / acrylic) estetiğini; yüksek performanslı masaüstü ilkelleri, kompozitör düzeyinde GPU blur desteği, dinamik eleman ID sorgulama sistemi ve akıcı yerleşim yöneticileriyle birleştirir.

```
src/vitre_ui/
├── core/                   # Temel çekirdek modüller
│   ├── element.py          # Dinamik ID Kaydı (Vitre<ELEMENT>.getId), Mixin sınıfları
│   ├── theme.py            # VitreTheme, VitrePalette, Açık/Koyu Mod, Vurgu Işıltısı
│   ├── colors.py           # Renk token motoru, HSL/RGB/Hex dönüştürücüler
│   ├── responsive.py       # Kırılma noktaları (Compact, Medium, Expanded, Large), AdaptiveContainer
│   └── svgicons.py         # Vektörel SVG simge yükleme ve renklendirme
│
├── surfaces/               # Yapısal pencereler, yerleşimler ve yüzeyler
│   ├── layout.py           # VitreLayout (.horizontal / .vertical), VitreRow, VitreColumn, VitreGrid, VitreStack, VitreViewStack
│   ├── window.py           # Çerçevesiz akrilik pencere iskeleti (movable, resizable, centered_on_screen), FrostedGlassMixin
│   ├── headerbar.py        # Modern Başlık Çubuğu / Gezinti başlığı
│   ├── tabbar.py           # Sekmeli gezinti çubuğu ve QStackedWidget taşıyıcısı
│   ├── card.py             # Buzlu cam akrilik kart konteynerleri (default, accent, warning, success, danger, subtle varyantları)
│   ├── window_controls.py  # Evrensel pencere butonları (Küçült, Büyüt, Kapat)
│   └── panel.py            # Masaüstü panel taşıyıcısı ve Dock desteği
│
├── controls/               # Etkileşimli giriş ve gösterge bileşenleri
│   ├── spacer.py           # VitreSpacer (gerici, sabit aralık, ince ayırıcı çizgiler)
│   ├── button.py           # VitreButton (birincil, ikincil, hayalet, tehlike, ışıltı)
│   ├── input.py            # VitreInput, VitreSearchInput (arama kutusu)
│   ├── text.py             # VitreText (semantik tipografi, boyut, kalınlık, sarma)
│   ├── icon_badge.py       # VitreIcon, VitreIconBadge (vektörel SVG simge ve dairesel akrilik rozet)
│   ├── stepper.py          # VitreStepper (sihirbaz ve çok adımlı akışlar için yatay adım göstergesi)
│   ├── option_list.py      # VitreOptionList (kinetik kaydırmalı akrilik tekli seçim listesi)
│   ├── log_view.py         # VitreLogView (salt-okunur monospace terminal/günlük izleyicisi)
│   ├── allocation_bar.py   # VitreAllocationBar, VitreAllocationSegment (çok parçalı disk/bellek dağılım çubuğu)
│   ├── timezone_band.py    # VitreWorldClockBand (24 meridyenli görsel dünya saat dilimi ve canlı saat şeridi)
│   ├── progressbar.py      # VitreProgressBar (tema duyarlı akrilik ilerleme çubuğu)
│   ├── table.py            # VitreTableWidget (kinetik kaydırmalı akrilik veri tablosu)
│   ├── banner.py           # VitreBanner (uygulama içi bilgi/uyarı/tehlike şeridi)
│   ├── checkbox.py         # VitreCheckbox (onay kutusu)
│   ├── switch.py           # VitreSwitch (iOS tarzı akıcı açma/kapama anahtarı)
│   ├── slider.py           # VitreSlider (özel akrilik kızak ve sürgü)
│   ├── segmented.py        # VitreSegmentedControl (hap görünümlü sekme anahtarı)
│   ├── selectbox.py        # VitreSelectBox (akrilik açılır liste)
│   ├── badge.py            # VitreBadge (durum ve sayaç rozetleri)
│   ├── list.py             # VitreList, VitreListItem (kinetik sürüklemeli kaydırma)
│   └── menu.py             # VitreMenu (buzlu cam sağ tık menüleri)
│
└── dialogs/                # Modallar, uyarılar ve bildirimler
    ├── system_dialog.py    # VitreSystemDialog, VitreSystemDialogs, DeleteConfirmDialog, ProtectedFolderDialog
    ├── dialog_auth.py      # AdminAuthDialog, AppActionConfirmDialog, PAM doğrulaması
    ├── open_with.py        # OpenWithDialog (Uygulama eşleştirme ve özel komutlar)
    ├── dialog.py           # VitreDialog, VitreFileDialog, VitreColorDialog
    ├── alert.py            # VitreAlert (bilgi, uyarı, hata, onay diyalogları)
    ├── notification.py     # Uygulama içi akrilik toast bildirim şeritleri
    ├── popup.py            # Konumlandırılmış akrilik açılır pencereler
    └── tooltip.py          # Akrilik ipucu balonları
```

---

## 2. Hızlı Kurulum ve İçe Aktarma

Vitre UI doğrudan Artan OS geliştirme ortamında kullanılabilir ya da `.deb` paketi olarak sisteme kurulabilir (`vitre-ui_<sürüm>_all.deb`).

```python
from src.vitre_ui import (
    # Pencereler ve Yüzeyler
    VitreWindow,
    VitreCard,
    VitreLayout,
    VitreRow,
    VitreColumn,
    VitreGrid,
    VitreStack,
    # Kontroller
    VitreButton,
    VitreInput,
    VitreText,
    VitreSpacer,
    # Çekirdek ve Tema
    theme,
    VitreTheme,
    Colors,
    VitreElement,
)
```

---

## 3. İlk Örnek Uygulama (Hello World)

```python
import sys
from PySide6.QtWidgets import QApplication
from src.vitre_ui import (
    VitreWindow,
    VitreColumn,
    VitreText,
    VitreButton,
    VitreSpacer,
)

app = QApplication.instance() or QApplication(sys.argv)

# 1. Akrilik Pencere Oluştur
win = VitreWindow(title="İlk Vitre Uygulamam", width=480, height=360)

# 2. Yerleşim Düzenini Kur
layout = VitreColumn(win.content_area())
layout.set_margins(24)
layout.set_spacing(16)

# 3. Bileşenleri ID ile Tanımlayıp Ekle
header = VitreText("Vitre UI'ya Hoş Geldiniz", size="h1", weight="bold", id="heading_text")
desc = VitreText("Artan OS için yerel buzlu cam kullanıcı arayüzleri.", size="body", variant="secondary")
btn = VitreButton("Başlayın", variant="primary", id="start_btn")

layout.add_widget(header)
layout.add_widget(desc)
layout.add_spacer(stretch=1)  # Butonu en alta iten gerici boşluk
layout.add_widget(btn)

# 4. ID Üzerinden Bileşene Dinamik Olarak Eriş
VitreButton.getId("start_btn").clicked.connect(lambda: print("Başlandı!"))

win.show()
sys.exit(app.exec())
```

---

## 4. Belgeleme Dizini

- [Çekirdek Sistem Belgeleri](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/element.md)
  - [Eleman Kayıt & ID Sistemi (element.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/element.md)
  - [Tema & Açık/Koyu Mod Yönetimi (theme.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/theme.md)
  - [Renk Belirteçleri & Paletler (colors.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/colors.md)
  - [Duyarlı Kırılma Noktaları & Konteyner (responsive.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/responsive.md)
- [Bileşen Başvuru Belgeleri](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/layout.md)
  - [VitreLayout & Kutu Yerleşimleri (layout.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/layout.md)
  - [VitreSpacer (Boşluk Yöneticisi) (spacer.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/spacer.md)
  - [VitreButton (Butonlar) (button.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/button.md)
  - [VitreInput & Arama Kutusu (input.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/input.md)
  - [VitreText (Tipografi) (text.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/text.md)
  - [VitreCard (Akrilik Kart) (card.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/card.md)
  - [Diğer Form & Kontrol Bileşenleri (controls.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/controls.md)
  - [Sistem Diyalogları & Işık Kutusu (dialogs.tr.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/dialogs.tr.md)
