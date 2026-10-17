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

### `VitreText` / `QVitreText`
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

### `VitreButton` / `QVitreButton`
Modern akrilik buton; standart varyantları ve boyutları destekler:
```python
from src.vitre_ui import VitreButton

btn_primary = QVitreButton("Değişiklikleri Kaydet", variant="accent")
btn_default = QVitreButton("İptal Et", variant="default")
btn_danger  = QVitreButton("Sil", variant="danger")
btn_ghost   = QVitreButton("Seçenekler", variant="ghost")

# Boyutlar: "small", "normal", "large"
btn_small = QVitreButton("Kompakt", size="small")
```

### `QVitreSwitch` / `VitreSwitch`
Pürüzsüz animasyonlu, tıklanabilir etiket destekli modern toggle anahtarı:
```python
from src.vitre_ui import QVitreSwitch

switch = QVitreSwitch("Karanlık Mod Entegrasyonu", checked=True)
switch.toggled.connect(lambda is_on: print(f"Switch durumu: {is_on}"))
```

### `QVitreCheckbox` & `QVitreRadioButton`
Vektör onay işaretine sahip akrilik onay kutusu ve grup radyo butonları:
```python
from src.vitre_ui import QVitreCheckbox, QVitreRadioButton

checkbox = QVitreCheckbox("Donanım Hızlandırmasını Etkinleştir", checked=True)
radio_1 = QVitreRadioButton("Seçenek A")
radio_2 = QVitreRadioButton("Seçenek B")
```

### `QVitreSlider` / `VitreSlider`
Akrilik kanal ve tutamaç tasarımına sahip yatay kaydırıcı:
```python
from src.vitre_ui import QVitreSlider
from PySide6.QtCore import Qt

slider = QVitreSlider(Qt.Horizontal)
slider.setRange(0, 100)
slider.setValue(75)
```

### `QVitreSegmentedControl` / `VitreSegmentedControl`
Görünümler, filtreler veya modlar arasında geçiş yapmak için modern kapsül tarzı parçalı seçim kontrolü:
```python
from src.vitre_ui import QVitreSegmentedControl

segmented = QVitreSegmentedControl(
    segments=[
        ("normal", "Standart"),
        ("advanced", "Bilimsel")
    ],
    default_key="normal",
    radius=8.0
)
segmented.current_changed.connect(lambda key: print(f"Aktif mod: {key}"))
```

### `QVitreBadge` / `VitreBadge`
Statik durum rozetleri ve tıklanabilir etkileşimli hap (pill) etiketler:
```python
from src.vitre_ui import QVitreBadge

badge_info    = QVitreBadge("v1.0.0", variant="secondary")
badge_success = QVitreBadge("Aktif", variant="success")
badge_warning = QVitreBadge("Beta", variant="warning")
badge_danger  = QVitreBadge("Kritik", variant="danger")

# Tıklanabilir interaktif rozet (örneğin açı/birim değiştirici veya filtre etiketi)
badge_clickable = QVitreBadge("DEG", variant="primary", clickable=True)
badge_clickable.clicked.connect(lambda: print("Rozete tıklandı!"))
```

---

## 4. Yüzeyler ve Konteynerler

### `QVitreCard` / `VitreCard`
İçerikleri gruplamak için kullanılan, isteğe bağlı hover ve tıklama efektine sahip akrilik cam kart:
```python
from src.vitre_ui import QVitreCard
from PySide6.QtWidgets import QLabel

card = QVitreCard(hoverable=True, radius=12.0)
layout = QVitreCard.card_layout(card, margin=14, spacing=10)
layout.addWidget(QLabel("Kart İçeriği"))
```

---

## 5. Metin Girişleri ve Açılır Kutular

### `QVitreInput` & `QVitreSearchInput`
Net odaklama halkası, temizleme butonu ve canlı arama filtre sinyaline sahip giriş alanları:
```python
from src.vitre_ui import QVitreInput, QVitreSearchInput

metin_kutusu = QVitreInput(placeholder="Kullanıcı adı giriniz...")
arama_kutusu = QVitreSearchInput(placeholder="Uygulama ara...")
arama_kutusu.textChanged.connect(arama_sorgusu_degisti)
```

### `QVitreSelectBox` / `VitreSelectBox`
Akrilik açılır seçim menüsü:
```python
from src.vitre_ui import QVitreSelectBox

secim = QVitreSelectBox()
secim.addItem("Wayland Native GPU")
secim.addItem("Yazılımsal Geri Çekilme (Fallback)")
```

---

## 6. İletişim Kutuları ve Bildirimler

### `QVitreAlert`
Kullanıcıya bilgi vermek veya onay almak için kullanılan akrilik modal diyaloglar:
```python
from src.vitre_ui import QVitreAlert

# Bilgi Bildirimi
QVitreAlert.show_alert(pencere, "Bilgi", "İşlem başarıyla tamamlandı.")

# Evet / Hayır Onay Kutusu
onay = QVitreAlert.ask_yes_no(pencere, "Onayla", "Değişiklikleri kaydetmek istiyor musunuz?")
```

### `QVitreNotification`
Kullanıcının ekranının köşesinde beliren, iş akışını bölmeyen toast bildirimleri:
```python
from src.vitre_ui import QVitreNotification

toast = QVitreNotification(
    title="İndirme Tamamlandı",
    message="Güncelleme paketi başarıyla indirildi.",
    duration_ms=4000,
    parent=pencere
)
toast.show_toast()
```

### Sistem Seçicileri (`QVitreFileDialog`, `QVitreColorDialog`, `QVitreFontDialog`)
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
