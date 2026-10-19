# Artan Linux ve Vitre DE Lisansları ve Üçüncü Taraf Bildirimleri

Bu belge, **Artan Linux** ve **Vitre Masaüstü Ortamı (Vitre DE)** projesini oluşturan yazılımların lisans anlaşmalarını, telif hakkı bildirimlerini ve üçüncü taraf açık kaynak bileşenlerini açıklamaktadır.

---

## 1. Birincil Proje Lisansı

**Vitre Masaüstü Ortamı** (`vitre_shell`, `vitre_ui` ve yerel Vitre uygulama ailesi), **GNU Genel Kamu Lisansı Sürüm 3 (GPL-3.0)** koşulları altında özgür ve açık kaynaklı bir yazılım olarak dağıtılmaktadır.

> Bu yazılımı Özgür Yazılım Vakfı tarafından yayımlanan GNU Genel Kamu Lisansı'nın 3. sürümü veya (tercihinize bağlı olarak) daha sonraki herhangi bir sürümü uyarınca yeniden dağıtabilir ve/veya değiştirebilirsiniz.

GPL-3.0 lisans metninin tamamı kök dizindeki [LICENSE](file:///c:/Onur/_ArtanOS_Vitre/LICENSE) dosyasında mevcuttur.

---

## 2. Bileşen Lisans Dağılım Tablosu

| Bileşen | Dizin | Lisans | Geliştirici / Kaynak |
| :--- | :--- | :--- | :--- |
| **Vitre Shell** | `src/vitre_shell` | GPL-3.0 | Artan Linux Çekirdek Ekibi |
| **Vitre UI Kütüphanesi** | `src/vitre_ui` | GPL-3.0 | Artan Linux Çekirdek Ekibi |
| **Yerel Uygulamalar** | `src/vitre_*` | GPL-3.0 | Artan Linux Çekirdek Ekibi |
| **Arvit Kompozitörü** | `arvit/` | MIT / GPL-3.0 | Artan Linux ve wlroots Katkıcıları |
| **Paketleme Araçları** | `scripts/`, `build-iso/`| GPL-3.0 | Artan Linux Çekirdek Ekibi |
| **Yerelleştirme (i18n)** | `po/`, `src/vitre_locales`| GPL-3.0 | Artan Linux Çeviri Ekibi |

---

## 3. Üçüncü Taraf Kütüphaneler ve Altyapı

Artan Linux, küresel açık kaynak ekosisteminin güçlü temelleri üzerinde inşa edilmiştir:

### 1. wlroots (0.18)
- **Lisans**: MIT Lisansı
- **Telif Hakkı**: Telif Hakkı (c) 2017-2024 Drew DeVault ve wlroots katkıcıları
- **Özet**: Kütüphanenin bağlanmasına, değiştirilmesine ve dağıtılmasına izin veren esnek lisans.

### 2. PySide6 ve Qt 6 Çatısı
- **Lisans**: GNU Kısıtlı Genel Kamu Lisansı v3 (LGPL-3.0) / GPL-3.0
- **Telif Hakkı**: Telif Hakkı (C) 2024 The Qt Company Ltd. ve diğer katkıcılar
- **Özet**: LGPL-3.0 şartlarına uygun dinamik çalışma zamanı kütüphane bağlantısı (dynamic linking).

### 3. Wayland ve Wayland Protokolleri
- **Lisans**: MIT Lisansı
- **Telif Hakkı**: Telif Hakkı (c) 2008-2024 Kristian Høgsberg ve Wayland katkıcıları.

### 4. Linux Çekirdeği
- **Lisans**: GNU Genel Kamu Lisansı Sürüm 2 (GPL-2.0 ve Linux sistem çağrısı istisnası).

---

## 4. Tipografi ve Yazı Tipi Lisansları

| Yazı Tipi Ailesi | Kullanım Alanı | Lisans | Kaynak / Tasarımcı |
| :--- | :--- | :--- | :--- |
| **Inter** | Masaüstü ve Genel Sistem Tipografisi | SIL Open Font License 1.1 (OFL) | Rasmus Andersson |
| **Outfit** | Pencere Başlıkları ve Öne Çıkan Başlıklar | SIL Open Font License 1.1 (OFL) | Rodrigo Fuenzalida |
| **JetBrains Mono**| Terminal ve Kod Düzenleyiciler | Apache License 2.0 | JetBrains s.r.o. |

OFL ve Apache lisansları, fontların özgürce kullanılmasına, gömülmesine ve dağıtım paketleriyle birlikte sunulmasına izin verir.

---

## 5. Görsel Varlıklar ve Duvar Kâğıtları

- **Duvar Kâğıtları (`wallpapers/`)**: Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0) veya Artan Linux özel görsel lisansı ile sunulur.
- **Vitre İmleç Temaları (`config/cursors/`)**: MIT Lisansı / GPL-3.0 ile lisanslanmıştır.
- **SVG Sistem Simgeleri (`src/vitre_ui/core/svgicons.py`)**: CC BY 4.0 veya GPL-3.0 kapsamında dağıtılır.

---

## 6. Lisans Uyumluluğu

Artan Linux tabanlı türev çalışmalar yaparken veya dağıtırken:
1. Kaynak dosyalardaki telif hakkı ve lisans üst bilgilerini koruyun.
2. GPL-3.0 lisans dosyasını dağıtımınıza dahil edin.
3. Değiştirilmiş kaynak kodları GPL-3.0 şartları gereğince talep eden kullanıcılara sunun.
