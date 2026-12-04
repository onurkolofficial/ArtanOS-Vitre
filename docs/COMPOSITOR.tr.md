# Arvit Wayland Kompozitör Mimarisi ve Teknik Özellikleri

**Arvit**, **Artan OS** ve **Vitre Masaüstü Ortamı (Vitre DE)** için özel olarak geliştirilmiş yerel Wayland görüntü sunucusu ve kompozitörüdür. **wlroots 0.18** altyapısı üzerine modern C dili ile inşa edilen Arvit; donanım hızlandırmalı grafik işleme, gerçek zamanlı GPU çok-geçişli buzlu cam (acrylic blur) gölgelendiricileri, akıcı pencere animasyonları ve yerel Wayland protokol uzantılarını sunar.

---

## 1. Mimari Genel Bakış

```
+--------------------------------------------------------------------------+
|                        Vitre Masaüstü Uygulamaları                       |
+--------------------------------------------------------------------------+
|  Wayland İstemci Protokolleri: xdg-shell, zwlr_layer_shell_v1, ext-lock  |
+--------------------------------------------------------------------------+
|                 Arvit Wayland Kompozitörü (C / wlroots 0.18)             |
|  +---------------------+  +--------------------+  +--------------------+  |
|  | Çok Geçişli GPU Blur|  | Akıcı Animasyonlar |  | Layer-Shell Yönetic|  |
|  | (FBO Ping-Pong)     |  | (Cubic Easing)     |  | (Panel, Dock, OSD) |  |
|  +---------------------+  +--------------------+  +--------------------+  |
|  | Pencere Taşıma/Boyut|  | Ekran Ölçek & Mod  |  | Yüzey Kare Bütçesi |  |
|  | (Etkileşimli Kanca) |  | (VirtualBox DRM)   |  | (Vblank Senkronu)  |  |
|  +---------------------+  +--------------------+  +--------------------+  |
+--------------------------------------------------------------------------+
|                 DRM / KMS / EGL / GLES2 / Libinput / Xwayland            |
+--------------------------------------------------------------------------+
```

### Temel Tasarım İlkeleri
1. **İstemci Tarafı Pencere Başlıkları (CSD)**: Arvit pencere kenarlıklarını tamamen Vitre UI'ya devreder (`VitreHeaderBar` ve `VitreWindowControls`). Kompozitör gereksiz dış çerçeve veya başlık çubuğu çizmez.
2. **Özel Layer Shell Yüzey Yönetimi**: Masaüstü kabuğunun parçaları (üst panel, alt dock, uygulama başlatıcı, bildirimler, kilit ekranı) `zwlr_layer_shell_v1` protokolüyle katmanlanır (`BACKGROUND`, `BOTTOM`, `TOP`, `OVERLAY`).
3. **Sınırlı Kısayol İletimi**: Kompozitör yalnızca konsol geçiş kısayollarını (`Ctrl+Alt+F1..F6`) ve standart XF86 ses/sessiz/parlaklık tuşlarını tüketir; medya tuşları odaklanan istemciden bağımsız çalışmaları için `vitre-shell.sock` üzerinden kabuğa iletilir. `Alt+Tab` dahil diğer tüm kısayollar doğrudan odaklanmış istemciye iletilir. Böylece Vitre'nin yerel pencere değiştiricisi engellenemez.
4. **Donanım Hızlandırmalı Akrilik Cam**: Buzlu cam görünümü için GLES2 tabanlı, yatay ve dikey ayrıştırılmış çok geçişli Gauss bulanıklık gölgelendiricisi çalışır.
5. **Dinamik Ekran Çözünürlüğü**: Sanal makinelerde (VirtualBox, QEMU, KVM) pencere boyutu değiştikçe DRM konnektörleri çözünürlüğü otomatik günceller.

---

## 2. GPU Buzlu Cam Gölgelendirici Hattı (`blur.c`)

Arvit, Vitre UI'nin akrilik arka planlarını doğrudan GPU üzerinde işleyen özel bir blur motoruna sahiptir:

### Çalışma Mekanizması:
- **Offscreen Framebuffer Nesneleri (FBO)**: Çift doku arabelleği ile ping-pong işleme (`fbo[2]`).
- **Ayrıştırılabilir Çok Geçişli Gauss Blur**: Her adımda önce yatay, sonra dikey işlenerek hesaplama maliyeti $O(R^2)$ seviyesinden $O(2R)$ karmaşıklığına indirilir.
- **İsim Alanı Filtresi (Namespace Filter)**: `wlr_layer_surface_v1` isim alanlarını (`vitre-panel`, `vitre-dock`, `vitre-launcher`, `vitre-osd`, `vitre-notification`) otomatik algılar ve yalnızca yarı saydam akrilik katmanların altına blur uygular.
- **Görünürlük Budama (Occlusion Culling)**: Başka bir opak pencerenin altında kalan bulanık alanları işlemeyerek pil ve GPU tasarrufu sağlar.

### Ortam Değişkenleri ile Yapılandırma:
| Değişken | Varsayılan | Açıklama |
| :--- | :--- | :--- |
| `ARVIT_BLUR` | `on` | Kompozitör blur efektini kapatmak için `off` yapılır. |
| `ARVIT_BLUR_RADIUS` | `8.0` | Bulanıklık yayılma yarıçapı (kayan noktalı, `1.0` - `20.0`). |
| `ARVIT_BLUR_PASSES` | `3` | Ping-pong geçiş sayısı (tamsayı, `1` - `10`). |

---

## 3. Pencere Animasyon Sistemi (`anim.c`)

Pencerelerin açılış ve kapanış geçişleri kompozitör seviyesinde donanımsal olarak çizilir:

- **Pencere Açılışı (Görünme ve Büyüme)**: 150 ms ease-out kübik eğri ($f(t) = 1 - (1-t)^3$) ile şeffaflıktan (`0.0`) opaka (`1.0`) geçiş ve yumuşak boyutlanma.
- **Pencere Kapanışı (Kaybolma)**: 120 ms sönümleme geçişi ile yüzey bellekten atılmadan önce yumuşakça kararır.
- **Merkezi Zamanlayıcı**: Tüm pencerelerin animasyonları tek bir `wl_event_loop` zamanlayıcısı tarafından sürülür, gereksiz işlemci yükü oluşturmaz.
- **Kapatma Seçeneği**: Düşük donanımlarda `ARVIT_ANIMATIONS=off` atanarak animasyonlar devre dışı bırakılabilir.

---

## 4. Katmanlı Masaüstü Yapısı (`layer.c`)

Arvit, Vitre Shell arayüz katmanlarını standart Wayland layer-shell protokolüyle organize eder:

```
+-------------------------------------------------------+
| OVERLAY KATMANI: Kilit Ekranı, Sistem OSD Göstergeleri
+-------------------------------------------------------+
| TOP KATMANI: Bildirimler, Uygulama Başlatıcı, Hızlı Ayarlar
+-------------------------------------------------------+
| BOTTOM KATMANI: Üst Görev Çubuğu, Alt Dock
+-------------------------------------------------------+
| BACKGROUND KATMANI: Masaüstü Duvar Kâğıdı
+-------------------------------------------------------+
```

Paneller gizlendiğinde, taşındığında veya Tek Panel / Çift Panel modları arasında geçiş yapıldığında Arvit pencerelerin çalışma alanını (workspace work-area) anında yeniden hesaplar.

---

## 5. Desteklenen Wayland Protokolleri

- `wayland.xml` (Çekirdek yüzey, imleç, klavye, dokunmatik kontroller)
- `xdg-shell.xml` (Masaüstü pencereleri, açılır menüler, diyaloglar)
- `wlr-layer-shell-unstable-v1.xml` (Panel, dock, masaüstü bileşenleri)
- `ext-session-lock-v1.xml` (Güvenli oturum kilit ekranı)
- `idle-inhibit-unstable-v1.xml` (Medya oynatılırken ekran kararmasını önleme)
- `virtual-keyboard-unstable-v1.xml` & `virtual-pointer-unstable-v1.xml` (Sanal giriş cihazları)
- `xwayland-shell-v1.xml` (Eski X11 uygulamaları için uyumluluk köprüsü)

---

## 6. Derleme ve Çalıştırma

### Bağımlılıkların Kurulumu (Debian 13 Trixie / Ubuntu):
```bash
sudo apt install meson ninja-build gcc pkg-config \
  libwlroots-0.18-dev libwayland-dev wayland-protocols \
  libxkbcommon-dev libxcb1-dev libxcb-icccm4-dev xwayland
```

### Derleme Adımları:
```bash
cd arvit
meson setup build --prefix=/usr
ninja -C build
sudo ninja -C build install
```

### Geliştirme İçin İç İçe (Nested) Başlatma:
```bash
# WSLg veya mevcut X11/Wayland oturumunda:
./scripts/run_wsl_nested.sh
```

---

## 7. Geliştirme Yol Haritası (F1 – F4)

- **F1 (Temel Çekirdek)**: Temel wlroots 0.18 entegrasyonu, DRM ekran yönetimi, temel XDG shell pencere sunumu.
- **F2 (Masaüstü Kabuğu ve Xwayland)**: Layer-shell desteği, çoklu monitör tak-çıkar yönetimi, ekran ölçekleme, Xwayland köprüsü, session lock protokolü.
- **F3 (Görsel Mükemmellik)**: Çok geçişli GPU Gauss blur gölgelendiricileri, ease-out kübik pencere animasyonları, yüzey başına kare bütçelemesi.
- **F4 (Donanımsal Optimizasyon)**: Tam ekran istemciler için doğrudan tarama (direct scanout), düşük gecikmeli oyunlar için tearing protokolü, HDR renk profilleri.

---

## 8. Tam Ekran ve Özel Tam Ekran Politikası

Arvit, bir pencerenin giriş yolu ile çıkış yolu farklı olsa da ayrılmadan önceki geometriye dönmesini sağlayan, paylaşılan bir restore kuralına sahip iki tam ekran modunu destekler.

### 8.1 Normal Tam Ekran (F11, video oynatıcıları, slayt gösterisi)

Normal tam ekran isteği iki kaynaktan gelebilir:
- **İstemci tarafı**: `xdg-shell` `set_fullscreen` protokolü üzerinden (Vitre Photos / videolar içindeki F11), veya
- **Kabuk tarafı**: Arvit kontrol soket komutu `FULLSCREEN:<pid>` (veya `UNFULLSCREEN:<pid>` / `TOGGLE_FS:<pid>`).

Her iki rota da `view_set_fullscreen()` üzerinden yürür:

| Adım | İşlem |
| :--- | :--- |
| Giriş | Pencere geometrisini kaydet (maksimize değilse); SSD başlık çubuğu çerçevesini gizle; görünümü iş alanı dikkate alınmadan çıktı boyutuna doğru boyutlandır. |
| Çıkış | Maksimizeyse iş alanına geri dön; aksi halde kaydedilmiş geometriye dön; başlık çubuğu çerçevesini tekrar etkinleştir. |

Kompozitör yetkili kalır: komut yalnızca durumu ister ve istemcinin kendi configure'i tamamlar. Yüzey tam konumlandırılmış olduğunda (`view->mapped`) protokol üzerinden fullscreen durumu onaylanır; böylece zaten tam ekran açılan bir uygulama (WSL'deki Chrome gibi) "configure is scheduled for an uninitialized xdg_surface" hatasını tetiklemez.

Tam ekran durumu `WINDOWS` JSON çıktısında `"fullscreen":true|false` olarak raporlanır; böylece Vitre Shell tam ekran bir uygulama çıktının sahibi oldukça panelleri ve dock'u gizleyebilir.

### 8.2 Özel (Sistem) Tam Ekran — Oyunlar

Özel tam ekran oyunlar içindir: istemci kompozitör çerçevesi ve iş alanı kısıtlaması olmadan çıktıyı tamamına kaplar. Normal tam ekranla aynı restore kuralını paylaşır.

| Komut | Etki |
| :--- | :--- |
| `EXCLUSIVE_FULLSCREEN:<pid>` | Özel tam ekrana geç |
| `UNEXCLUSIVE_FULLSCREEN:<pid>` | Özel tam ekrandan çık |
| `TOGGLE_EXCLUSIVE_FS:<pid>` | Özel tam ekranı aç/kapat |

Durum `WINDOWS` JSON çıktısında `"exclusive_fullscreen":true|false` olarak raporlanır. Özel tam ekran etkinken maximize/restore işlemleri yalnızca bayrağı günceller, boyutlandırmaya girmez; böylece özel tam ekrandan çıkış pencereyi önceki windowed veya maximized geometrisine döndürür.

Her iki tam ekran modu da panelleri kapatabilmek için kabuk tarafından raporlanan iş alanını dikkate almaz, xdg-shell sözleşmesine uygun olarak.
