# Vitre UI - Tipografi Mimarisi ve VitreText Bileşeni

**Vitre UI Tipografi Sistemi**, ArtanOS yerel uygulamaları için standartlaştırılmış, insan ölçeğinde bir tipografi hiyerarşisi sunar. Tutarsız yazı boyutlarını, manuel font-weight ayarlarını ve sabit stil kodlarını ortadan kaldırarak **`VitreText`** bileşeni üzerinden modern ve tutarlı bir metin deneyimi sağlar.

---

## 1. Tipografi Ölçekleri (`size`)

Vitre UI, masaüstü ekranlar için optimize edilmiş (DPI ve yerleşim hesaplamalarıyla tam uyumlu) 7 standart boyut kademesi sunar:

| Boyut Kademesi | Piksel Değeri | Varsayılan Kalınlık | Hedef Kullanım Alanı |
| :--- | :--- | :--- | :--- |
| **`display`** | `28px` | Kalın (`700` - Bold) | Büyük sayaçlar, hesap makinesi ana sonuçları, hero başlıklar |
| **`title`** | `20px` | Kalın (`700` - Bold) | Pencere başlıkları, ana bölüm başlıkları |
| **`subtitle`** | `15px` | Yarı Kalın (`600` - Semibold) | Kart başlıkları, kenar çubuğu grup başlıkları, diyalog başlıkları |
| **`body`** | `13px` | Normal (`400` - Regular) | Standart arayüz metinleri, form etiketleri, liste açıklamaları |
| **`caption`** | `11px` | Normal (`400` - Regular) | İkincil açıklamalar, zaman damgaları, meta veriler |
| **`small`** | `10px` | Normal (`400` - Regular) | Rozetler (badges), dipnotlar, mikro etiketler |
| **`code`** | `12px` | Eş Aralıklı (`500` - Monospace)| Formül ifadeleri, terminal kod parçaları, teknik veriler |

> **Özel Piksel Boyutları**: Standart kademelerin dışında bir boyut gerekirse doğrudan sayı geçilebilir: `VitreText("Özel", size=18)`.

---

## 2. Yazı Kalınlıkları (`weight`)

Yazı tipi kalınlıkları anlamsal string veya standart sayısal değer olarak belirtilebilir:

| Kalınlık Adı | Sayısal Değer | Qt Karşılığı | Kullanım |
| :--- | :--- | :--- | :--- |
| **`normal`** / **`regular`** | `400` | `QFont.Weight.Normal` | Varsayılan gövde metinleri ve açıklamalar |
| **`medium`** | `500` | `QFont.Weight.Medium` | Vurgulu meta veriler, buton metinleri, tablo başlıkları |
| **`semibold`** | `600` | `QFont.Weight.DemiBold` | Alt başlıklar, kart başlıkları, öne çıkan öğeler |
| **`bold`** | `700` | `QFont.Weight.Bold` | Pencere başlıkları, büyük metrikler, ana sonuçlar |

---

## 3. Anlamsal Renk Varyantları (`variant`)

`VitreText`, sabit CSS renkleri yerine `theme.<DEĞİŞKEN>` üzerinden aktif temayla tam senkronize çalışan anlamsal varyantlar kullanır:

| Varyant | Tema Belirteci | Açıklama |
| :--- | :--- | :--- |
| **`primary`** (varsayılan) | `theme.text_primary` | Yüksek kontrastlı ana metin rengi (`#f8fafc` koyu / `#0f172a` açık) |
| **`secondary`** | `theme.text_secondary` | Orta kontrastlı açıklamalar ve etiketler (`#94a3b8` koyu / `#334155` açık) |
| **`muted`** | `theme.text_muted` | Düşük kontrastlı meta veriler, ipuçları ve yer tutucular (`#64748b` koyu / `#94a3b8` açık) |
| **`accent`** / **`brand`**| `theme.text_accent` | Vitre gök mavisi marka aksan rengi (`#38bdf8` koyu / `#0284c7` açık) |
| **`danger`** | `theme.text_danger` | Hata durumları ve kritik uyarılar (`#ef4444`) |
| **`warning`** | `theme.text_warning` | Dikkat ve uyarı notları (`#f59e0b`) |
| **`success`** | `theme.text_success` | Başarı ve onay bildirimleri (`#10b981`) |
| **`info`** | `theme.text_info` | Bilgilendirme ve rehber metinleri (`#0ea5e9`) |
| **`inverse`** | `theme.text_inverse` | Zıt renkli zeminler için ters kontrast metin |

> **Özel Renk Geçersiz Kılma**: `color="#10b981"` veya bir `QColor` nesnesi verilerek varyant rengi anlık ezilebilir: `VitreText("Özel", color="#10b981")`.

---

## 4. `VitreText` API Referansı

[src/vitre_ui/text.py](file:///c:/Onur/_ArtanOS_Vitre/src/vitre_ui/text.py) dosyasında tanımlanmış olup hem `VitreText` hem de `QVitreText` adıyla dışa aktarılmıştır:

```python
from src.vitre_ui import VitreText

etiket = VitreText(
    text="Merhaba Vitre",
    parent=None,
    variant="primary",          # Anlamsal renk varyantı
    size="body",                # Boyut kademesi veya doğrudan piksel tam sayısı
    weight="normal",            # normal, medium, semibold, bold veya sayı
    align=None,                 # "left", "center", "right", "justify" veya Qt bayrağı
    wrap=False,                 # Otomatik kelime kaydırma ve genişleme
    color=None,                 # İsteğe bağlı özel renk (hex, rgba veya QColor)
    is_dark=None                # İsteğe bağlı manuel tema geçersiz kılma
)
```

### Önemli Metotlar

- `etiket.setText("Yeni metin")` / `etiket.set_text("Yeni metin")`
- `etiket.set_variant("secondary")`
- `etiket.set_size("title")` veya `etiket.set_size(18)`
- `etiket.set_weight("bold")` veya `etiket.set_weight(700)`
- `etiket.set_align("center")`
- `etiket.set_wrap(True)`
- `etiket.set_color("#38bdf8")`

---

## 5. Canlı Tema Senkronizasyonu

`VitreText`, oluşturulduğu anda `VitreTheme.subscribe` ile tema yayınlarına otomatik olarak bağlanır. Kullanıcı tema modunu değiştirdiğinde (örneğin ayarlar üzerinden açık/koyu geçişi):
1. Yeni `VitrePalette` otomatik yakalanır.
2. Metin rengi anında yeniden çözümlenir (`theme.text_primary`, `theme.text_secondary`, vb.).
3. Stil sayfası ve yerel `QFont` özellikleri anında güncellenir.
4. Bileşen kapatıldığında veya silindiğinde bellek sızıntısını önlemek için dinleyici aboneliği otomatik kaldırılır.

---

## 6. Pratik Kod Örnekleri

### Kart Başlığı ve Alt Açıklama
```python
from src.vitre_ui import VitreText, VitreCard

kart = VitreCard()
duzen = VitreCard.card_layout(kart)

baslik = VitreText("Depolama Genel Bakış", size="title", weight="bold")
aciklama = VitreText("Birincil NVMe diskinizi ve bölümlerini yönetin", variant="secondary", size="caption")

duzen.addWidget(baslik)
duzen.addWidget(aciklama)
```

### Hesap Makinesi Sonucu ve Monospace Formül
```python
from src.vitre_ui import VitreText

# Büyük ana sonuç etiketi
sonuc_lbl = VitreText("1.024,50", variant="primary", size="display", weight="bold")

# Eş aralıklı matematiksel işlem metni
islem_lbl = VitreText("sin(45) * sqrt(2)", variant="secondary", size="code")
```

### Ortalanmış ve Otomatik Kayan Boş Durum Metni
```python
bos_durum_lbl = VitreText(
    "Henüz hesaplama geçmişi bulunmuyor.\nİşlem yaptıkça geçmiş burada listelenecektir.",
    variant="muted",
    size="body",
    align="center",
    wrap=True
)
```
