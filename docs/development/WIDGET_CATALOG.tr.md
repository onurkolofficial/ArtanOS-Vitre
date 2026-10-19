# Vitre UI Bileşen Kataloğu ve Tasarım Sistemi

**Vitre UI (`src.vitre_ui`)** kütüphanesi, **Artan Linux** yerel uygulamaları için özel olarak geliştirilmiş akrilik ve buzlu cam estetiğine sahip modern bileşenlerden oluşur.

---

## 1. Tasarım Sistemi ve Tema Belirteçleri (Tokens)

Vitre UI, akrilik cam saydamlığı ve modern tipografi üzerine kurulu tutarlı bir cam (glassmorphism) estetiği sunar.

### Temel Tasarım Kuralları:
- **Kılcal Kenarlıklar (Hairline Borders)**: Koyu yüzeylerde `1px solid rgba(255, 255, 255, 0.10)`.
- **Yarı Saydam Akrilik**: Arvit bileştiricisinin donanım hızlandırmalı Gauss bulanıklığı ile desteklenen yarı saydam cam dolguları.
- **Canlı Aksan Renkleri**: Varsayılan gök mavisi (`#0ea5e9` / `#38bdf8`), kullanıcı tercihlerine göre anlık değiştirilebilir.
- **Mikro Animasyonlar**: Switch'ler, sekmeler ve hover durumlarında 180ms pürüzsüz geçişler.

```python
from src.vitre_ui import theme, Colors, VitreTheme

# Aktif tema belirteçlerine doğrudan erişim
primary_text = theme.text_primary
card_bg = theme.bg_card
accent = theme.accent

# Tema durum kontrolleri (özellik veya fonksiyon olarak)
if theme.is_dark:
    print("Koyu tema aktif")

# Colors renk motoru araçları
glow = theme.rgba(theme.accent, 0.40)
qcolor_obj = theme.to_qcolor(theme.accent)

# Canlı tema değişikliklerine abone olma
theme.subscribe(lambda palette: print(f"Yeni aksan rengi: {palette.accent}"))
```

---

## 2. Pencereler ve İskelet Yapıları

### `VitreWindow`
Arvit Wayland bileştiricisi ile uyumlu, canlı akrilik bulanıklık arka planına sahip, başlık çubuğu (`VitreHeaderBar`) ve pencere kontrollerini içeren standart üst düzey pencere:
```python
from src.vitre_ui import VitreWindow

window = VitreWindow(
    title="Belge Düzenleyici",
    app_id="vitre-notepad",
    icon="document-edit",
    width=900,
    height=600,
    min_width=400,
    min_height=300
)
window.show()
```

### `VitreTabWidget` & `VitreTabBar`
Pencere başlık çubuğuna doğrudan kenetlenen, sekmeli belge arayüzünü tek satırda aktif eder:
```python
# Pencereyi sekmeli arayüze dönüştürün
tab_widget = window.enable_tabs(show_new_button=True)
tab_widget.add_tab(icerik_widgeti, "Sekme 1", icon_name="file")
```

---

## 3. Etkileşimli Kontroller ve Tipografi

### `VitreText` / `VitreText`
Standartlaştırılmış tipografi ölçeklerine ve anlamsal tema renklerine sahip metin görüntüleme bileşeni:
```python
from src.vitre_ui import VitreText

# Başlıklar ve açıklamalar
title = VitreText("Uygulama Başlığı", size="title", weight="bold")
subtitle = VitreText("İkincil açıklama metni", variant="secondary", size="caption")
code_text = VitreText("sin(45) * 2", variant="accent", size="code")

# Otomatik kaydırma ve ortalama
empty_msg = VitreText("Kayıt bulunamadı", variant="muted", align="center", wrap=True)
```

### `VitreButton` / `VitreButton`
Modern akrilik buton; standart varyantları ve boyutları destekler:
```python
from src.vitre_ui import VitreButton

btn_primary = VitreButton("Değişiklikleri Kaydet", variant="accent")
btn_default = VitreButton("İptal Et", variant="default")
btn_danger  = VitreButton("Sil", variant="danger")
btn_ghost   = VitreButton("Seçenekler", variant="ghost")

# Boyutlar: "small", "normal", "large"
btn_small = VitreButton("Kompakt", size="small")
```

### `VitreSwitch` / `VitreSwitch`
Pürüzsüz animasyonlu, tıklanabilir etiket destekli modern toggle anahtarı:
```python
from src.vitre_ui import VitreSwitch

switch = VitreSwitch("Karanlık Mod Entegrasyonu", checked=True)
switch.toggled.connect(lambda is_on: print(f"Switch durumu: {is_on}"))
```

### `VitreCheckbox` & `VitreRadioButton`
Vektör onay işaretine sahip akrilik onay kutusu ve grup radyo butonları:
```python
from src.vitre_ui import VitreCheckbox, VitreRadioButton

checkbox = VitreCheckbox("Donanım Hızlandırmasını Etkinleştir", checked=True)
radio_1 = VitreRadioButton("Seçenek A")
radio_2 = VitreRadioButton("Seçenek B")
```

### `VitreSlider` / `VitreSlider`
Akrilik kanal ve tutamaç tasarımına sahip yatay kaydırıcı:
```python
from src.vitre_ui import VitreSlider
from PySide6.QtCore import Qt

slider = VitreSlider(Qt.Horizontal)
slider.setRange(0, 100)
slider.setValue(75)
```

### `VitreSegmentedControl` / `VitreSegmentedControl`
Görünümler, filtreler veya modlar arasında geçiş yapmak için modern kapsül tarzı parçalı seçim kontrolü:
```python
from src.vitre_ui import VitreSegmentedControl

segmented = VitreSegmentedControl(
    segments=[
        ("normal", "Standart"),
        ("advanced", "Bilimsel")
    ],
    default_key="normal",
    radius=8.0
)
segmented.current_changed.connect(lambda key: print(f"Aktif mod: {key}"))
```

### `VitreBadge` / `VitreBadge`
Statik durum rozetleri ve tıklanabilir etkileşimli hap (pill) etiketler:
```python
from src.vitre_ui import VitreBadge

badge_info    = VitreBadge("v1.0.0", variant="secondary")
badge_success = VitreBadge("Aktif", variant="success")
badge_warning = VitreBadge("Beta", variant="warning")
badge_danger  = VitreBadge("Kritik", variant="danger")

# Tıklanabilir interaktif rozet (örneğin açı/birim değiştirici veya filtre etiketi)
badge_clickable = VitreBadge("DEG", variant="primary", clickable=True)
badge_clickable.clicked.connect(lambda: print("Rozete tıklandı!"))
```

---

## 4. Yüzeyler ve Konteynerler

### `VitreCard` / `VitreCard`
İçerikleri gruplamak için kullanılan, isteğe bağlı hover ve tıklama efektine sahip akrilik cam kart:
```python
from src.vitre_ui import VitreCard
from PySide6.QtWidgets import QLabel

card = VitreCard(hoverable=True, radius=12.0)
layout = VitreCard.card_layout(card, margin=14, spacing=10)
layout.addWidget(QLabel("Kart İçeriği"))
```

---

## 5. Metin Girişleri ve Açılır Kutular

### `VitreInput` & `VitreSearchInput`
Net odaklama halkası, temizleme butonu ve canlı arama filtre sinyaline sahip giriş alanları:
```python
from src.vitre_ui import VitreInput, VitreSearchInput

metin_kutusu = VitreInput(placeholder="Kullanıcı adı giriniz...")
arama_kutusu = VitreSearchInput(placeholder="Uygulama ara...")
arama_kutusu.textChanged.connect(arama_sorgusu_degisti)
```

### `VitreSelectBox` / `VitreSelectBox`
Akrilik açılır seçim menüsü:
```python
from src.vitre_ui import VitreSelectBox

secim = VitreSelectBox()
secim.addItem("Wayland Native GPU")
secim.addItem("Yazılımsal Geri Çekilme (Fallback)")
```

---

## 6. İletişim Kutuları ve Bildirimler

### `VitreAlert`
Kullanıcıya bilgi vermek veya onay almak için kullanılan akrilik modal diyaloglar:
```python
from src.vitre_ui import VitreAlert

# Bilgi Bildirimi
VitreAlert.show_alert(pencere, "Bilgi", "İşlem başarıyla tamamlandı.")

# Evet / Hayır Onay Kutusu
onay = VitreAlert.ask_yes_no(pencere, "Onayla", "Değişiklikleri kaydetmek istiyor musunuz?")
```

### `VitreNotification`
Kullanıcının ekranının köşesinde beliren, iş akışını bölmeyen toast bildirimleri:
```python
from src.vitre_ui import VitreNotification

toast = VitreNotification(
    title="İndirme Tamamlandı",
    message="Güncelleme paketi başarıyla indirildi.",
    duration_ms=4000,
    parent=pencere
)
toast.show_toast()
```

### Sistem Seçicileri (`VitreFileDialog`, `VitreColorDialog`, `VitreFontDialog`)
Eski Qt diyalogları yerine geçen akrilik dosya, renk ve font seçicileri.

---

## 7. Vektör İkonlar (`SvgIconHelper`)

Önbellekli, SVG ayrıştırıcılı ve tema duyarlı evrensel vektör ikon motoru:
```python
from src.vitre_ui import SvgIconHelper

# QPixmap veya QIcon döndürür
pixmap = SvgIconHelper.pixmap("settings", color="#38bdf8", size=24)
icon   = SvgIconHelper.icon("document-save", color="#ffffff", size=16)
```

---

## 8. Duyarlı (Responsive) Düzen Mimarisi

Vitre UI, farklı ekran çözünürlükleri, pencere boyutları ve döşemeli (tiling) pencere durumları için yerleşik bir duyarlı tasarım (responsive) ve kırılma noktası (breakpoint) sistemi sunar.

### Standart Kırılma Noktaları (`Breakpoint`)
- **`Breakpoint.COMPACT`**: Genişlik `< 480px` (dar pencere, tek sütun, çekmece/overlay menüler)
- **`Breakpoint.MEDIUM`**: `480px <= Genişlik < 768px` (standart masaüstü penceresi)
- **`Breakpoint.EXPANDED`**: `768px <= Genişlik < 1024px` (geniş pencere, açık kenar çubukları)
- **`Breakpoint.LARGE`**: Genişlik `>= 1024px` (tam genişlik, çoklu panel görünümü)

### `VitreResponsiveMixin` ve `VitreWindow`
`VitreWindow`, pencere yeniden boyutlandırmalarını otomatik olarak izler ve kırılma noktası aşıldığında `breakpoint_changed(old_bp, new_bp)` sinyalini tetikler. Uygulamalar `on_breakpoint_changed` kancasını ezebilir:

```python
from src.vitre_ui import VitreWindow, Breakpoint

class MyAppWindow(VitreWindow):
    def on_breakpoint_changed(self, old_bp: Breakpoint, new_bp: Breakpoint):
        if new_bp == Breakpoint.COMPACT:
            self.sidebar.hide()
        else:
            self.sidebar.show()
```

### `VitreAdaptiveContainer`
Genişliğe göre alt bileşenlerin görünürlüğünü otomatik açıp kapatan ve yatay/dikey yönelim (orientation) arasında otomatik geçiş yapan duyarlı konteyner bileşeni:

```python
from src.vitre_ui import VitreAdaptiveContainer, Breakpoint

container = VitreAdaptiveContainer(auto_orientation=True, threshold_breakpoint=Breakpoint.MEDIUM)

# Her zaman görünür
container.add_widget(ana_icerik, stretch=1)

# Yalnızca EXPANDED ve üzeri genişlikte gösterilir, küçük pencerelerde otomatik gizlenir
container.add_widget(kenar_cubugu, stretch=0, min_breakpoint=Breakpoint.EXPANDED)
```
