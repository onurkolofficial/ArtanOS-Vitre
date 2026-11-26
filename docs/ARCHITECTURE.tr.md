# Artan OS ve Vitre Masaüstü Mimari Belirtimi

Bu belge, **Artan OS** işletim sisteminin ve yerel masaüstü ortamı olan **Vitre DE**'nin eksiksiz mimari modelini açıklamaktadır.

---

## 1. Üst Düzey Mimari Katmanlar

Artan OS, birbirinden bağımsız modüller halinde çalışan dört sağlam mimari katmandan oluşur:

```
+==========================================================================+
|                           KATMAN 4: YEREL UYGULAMALAR                    |
|  Dosyalar | Terminal | Ayarlar | Mağaza | Hesap Makinesi | Fotoğraflar...|
+==========================================================================+
|                           KATMAN 3: VITRE UI BİLEŞEN SETİ                |
|  - Core: VitreRegistry, VitreElementMixin (ID Sorgusu), Tema, Duyarlı    |
|  - Controls: Buton, Giriş, Metin, Spacer, Anahtar, Kaydırıcı, Liste vb.  |
|  - Surfaces: VitreLayout (Yatay/Dikey/Grid), Kart, Pencere, Başlık Barı  |
|  - Dialogs: Uyarı, Bildirim, Modal Diyalog, Dosya Seçici                 |
+==========================================================================+
|                           KATMAN 2: VITRE MASAÜSTÜ KABUĞU                |
|  - Üst Panel ve Evrensel Dock (Tek / Çift Panel Yerleşim Modları)        |
|  - Uygulama Başlatıcı ve Pencere Değiştirici (Alt+Tab)                   |
|  - Bildirim Merkezi, Takvim, Hızlı Ayarlar, Ses/Parlaklık OSD            |
|  - Oturum Koruması ve Kilit Ekranı (ext-session-lock-v1)                 |
+==========================================================================+
|                     KATMAN 1: EKRAN SUNUCUSU VE ÇEKİRDEK                 |
|  - Arvit Wayland Kompozitörü (C / wlroots 0.18 / Çok Geçişli GPU Blur)   |
|  - Linux Çekirdeği 6.x + DRM/KMS + Mesa GLES2 + Libinput + Wayland       |
+==========================================================================+
```

---

## 2. Katman Ayrıntıları ve Sorumluluklar

### Katman 1: Çekirdek ve Ekran Sunucusu (Arvit)
- **Linux Çekirdeği**: Donanım soyutlama, aygıt sürücüleri, evdev giriş yönetimi, DRM/KMS grafik arayüzü.
- **Arvit Wayland Kompozitörü**:
  - wlroots 0.18 üzerinden doğrudan donanım erişimi.
  - Yarı saydam akrilik yüzeylerin altında donanımsal Gauss bulanıklığı üreten gölgelendirici hattı (`blur.c`).
  - Panel ve pencerelerin masaüstü çalışma alanlarını belirleyen Wayland layer-shell protokolü (`zwlr_layer_shell_v1`).
  - Donanım senkronlu kübik geçişli pencere animasyonları.
  - Sanal makine ve monitör tak-çıkar ekran çözünürlüğü yönetimi.

### Katman 2: Vitre Masaüstü Kabuğu (`src/vitre_shell`)
- **Panel Sistemi (`src/vitre_shell/components/panels/`)**: **Tek Panel** (sistem tepsisiyle entegre modern dock görünümü) ve **Çift Panel** (üst durum çubuğu + alt yüzen dock) arasında anında geçiş desteği.
- **Dock Çubuğu (`src/vitre_shell/components/dock.py`)**: Çalışan uygulama göstergeleri, sabitlenmiş uygulamalar, bildirim rozetleri, pencere odaklama ve simgelerin sağa-sola serbest sürüklenerek yeniden sıralanması.
- **Uygulama Başlatıcı (`src/vitre_shell/components/launcher.py`)**: `.desktop` dosyalarından derlenen aranabilir uygulama ızgarası.
- **Pencere Değiştirici (`scripts/preview_switcher.py`)**: Canlı pencere küçük resimleriyle `Alt+Tab` arayüzü.
- **Oturum Köprüsü (`src/vitre_shell/core/bridge.py`)**: Sistem olaylarını (güç durumu, ağ, pil, ses seviyeleri) D-Bus üzerinden arayüze aktaran arka plan servisi.

### Katman 3: Vitre UI Bileşen Altyapısı (`src/vitre_ui`)
- **`core`**:
  - `element.py`: Benzersiz string kimliği ile tip korumalı eleman bulma (`VitreButton.getId("btn_save")`) ve zayıf referanslı `VitreRegistry`.
  - `theme.py`: Açık/koyu tema yönetimi, akrilik malzeme parametreleri ve dinamik vurgu rengi (accent color).
  - `colors.py`: Semantik renk paleti ve HSL/RGB/Hex dönüşüm motoru.
  - `responsive.py`: Otomatik genişlik duyarlı kırılma noktaları (`COMPACT`, `MEDIUM`, `EXPANDED`, `LARGE`) ve yön değiştirebilen `VitreAdaptiveContainer`.
- **`surfaces`**:
  - `layout.py`: Esnek yerleşim yöneticileri (`VitreLayout`, `VitreRow`, `VitreColumn`, `VitreGrid`, `VitreStack`) ve akıcı `set_margins()` / `set_spacing()` metotları.
  - `window.py`: Donanımsal akrilik arka plan, standart başlık çubuğu ve pencere kontrollerini içeren ana pencere çatısı.
- **`controls`**:
  - `spacer.py`: Öğeler arasında gerici veya sabit boşluk oluşturan `VitreSpacer`.
  - `button.py`, `input.py`, `text.py`, `card.py`, `checkbox.py`, `switch.py`, `slider.py`, `segmented.py`, `list.py`.
- **`dialogs`**:
  - `dialog.py`, `alert.py`, `notification.py`, `popup.py`, `tooltip.py`.

### Katman 4: Yerel Uygulama Paketi
Her uygulama kendi bağımsız Wayland istemci sürecinde çalışır:
- `vitre_files`: Sekmeli, çift panelli, canlı önizlemeli yerel dosya yöneticisi.
- `vitre_terminal`: Akrilik şeffaflıklı, sekmeli, GPU hızlandırmalı terminal emülatörü.
- `vitre_settings`: Masaüstü, ekran, ses, güç, ağ ve uygulama ayarları merkezi.
- `vitre_store`: Debian paket ve Flatpak destekli grafiksel yazılım mağazası.
- `vitre_calculator`: Akrilik geçmiş çekmeceli standart ve bilimsel hesap makinesi.
- `vitre_notepad`: Canlı Markdown önizlemeli ve sözdizimi vurgulamalı metin düzenleyici.
- `vitre_photos`: Görsel görüntüleyici, filtreleme ve düzenleme aracı.
- `vitre_videos`: Minimal HUD kontrollü video oynatıcı.
- `vitre_mail`: Çoklu hesap destekli akrilik e-posta istemcisi.
- `vitre_debinstaller`: `.deb` dosyalarını tek tıkla kuran paket yükleyici.
- `vitre_diskman`: Disk bölümleme, biçimlendirme ve SMART izleme aracı.
- `vitre_drivers`: Ekran kartı ve donanım sürücüsü yapılandırma aracı.
- `vitre_screcorder`: Ekranın üst ortasında sabit yatay akrilik ada paneli tipi ekran görüntüsü (tam ekran/alan seçimi) ve video kayıt aracı.
- `vitre_sysman`: Canlı CPU/RAM/Disk performans grafikli görev yöneticisi.
- `vitre_clock`: Dünya saati, kronometre, zamanlayıcı ve alarmlar.
- `vitre_installer`: `artan.mode=install` kurulum modunda çalışan, sabit boyutlu (`880x600`), ortalanmış ve taşınamaz buzlu cam (`VitreWindow`) ArtanOS sistem kurulum sihirbazı (Btrfs `@, @home, @snapshots` / `ext4`, `unsquashfs`, `chroot`, GRUB2 `10_artan_linux` ve `artan-snapshot` entegrasyonu).

---

## 3. Süreçler Arası İletişim (IPC)

```
+------------------+           Yerel Unix Soketi             +------------------+
| İkinci Başlatma  | ---------------------------------------> | Birincil Süreç   |
| (Terminal / CLI) |                                          | (Açık Pencere)   |
+------------------+                                          +------------------+
                                                                       |
                                                                       v
                                                              Pencereyi öne getir /
                                                              İlgili sekmeyi aç
```

1. **`SingleInstanceGuard`**: Uygulama kimliği (`app_id`) bazında yalnızca tek bir sürecin çalışmasını güvenceye alır. Yönetici kipinde (`--as-admin`) soket adı `_admin` son ekiyle izole edilerek kısıtlı kullanıcı oturumlarıyla karışması engellenir.
2. **Soket İletişimi**: Uygulama tekrar çalıştırıldığında argümanlar yerel domain soketleri üzerinden birincil pencereye aktarılır.
3. **Masaüstü Olay Yayını**: Tema, dil veya ekran modu değişiklikleri Vitre Shell tarafından anında tüm açık pencerelere iletilir.

---

## 4. Sistem Işık Kutusu (Lightbox) ve Yönetici Yetkilendirmesi

1. **`VitreSystemDialog`**: Tüm sistem seviyesi modal etkileşimler (dosya silme, yönetici kimlik doğrulama, uygulama eşleştirme) çerçevesiz, tam ekran GPU karartmalı ışık kutuları (lightbox) olarak sunulur.
2. **Kompozitör Hizalaması (`arvit/xdg.c`)**: Tam ekran sistem diyalogları kompozitör düzeyinde doğrudan `(0, 0)` koordinatına yerleştirilerek panel veya pencere kenar boşlukları önlenir.
3. **Güvenli Yönetici Yetki Yükseltme**: Kullanıcı şifresi `ctypes` üzerinden doğrudan Linux PAM (`libpam.so.0`) ile yerel olarak doğrulanır. Başarılı doğrulamanın ardından süreç `--as-admin` ve `VITRE_ADMIN=1` bayraklarıyla grafiksel Wayland oturumunda başlatılır.
