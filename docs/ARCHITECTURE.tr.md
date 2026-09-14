# 🏗️ Artan Linux ve Vitre DE Mimari Tasarım Dokümanı

Bu doküman, **Artan Linux** işletim sistemi ve **Vitre DE** (*Vitre Masaüstü Ortamı*) mimarisi, katman hiyerarşisi, PySide6 bileşenleri, pencere yöneticisi, sistem servisleri ve önyükleme alt sistemleri hakkında kapsamlı teknik bilgi sunar.

[🇬🇧 English version](ARCHITECTURE.md)

---

## İçindekiler

- [1. Genel Bakış](#1-genel-bakış)
- [2. Sistem Mimari Şeması](#2-sistem-mimari-şeması)
- [3. Mimari Katmanlar](#3-mimari-katmanlar)
- [4. Vitre Masaüstü Kabuğu (`vitre-shell`)](#4-vitre-masaüstü-kabuğu-vitre-shell)
- [5. Entegre Pencere Yöneticisi (`VitreWindowManager`)](#5-entegre-pencere-yöneticisi-vitrewindowmanager)
- [6. Tema Motoru ve Dinamik HSL Renk Belirteçleri](#6-tema-motoru-ve-dinamik-hsl-renk-belirteçleri)
- [7. Çekirdek Servisler ve Donanım Entegrasyonu](#7-çekirdek-servisler-ve-donanım-entegrasyonu)
- [8. Modüler Yerel Uygulamalar](#8-modüler-yerel-uygulamalar)
- [9. Önyükleme ve Kimlik Doğrulama Alt Sistemleri](#9-önyükleme-ve-kimlik-doğrulama-alt-sistemleri)
- [10. Wayland Oturumu ve Başlatma Yaşam Döngüsü](#10-wayland-oturumu-ve-başlatma-yaşam-döngüsü)
- [11. Paketleme Mimarisi](#11-paketleme-mimarisi)
- [12. Performans ve Çizim İş Hattı](#12-performans-ve-çizim-iş-hattı)

---

## 1. Genel Bakış

**Artan Linux**, Debian GNU/Linux tabanı üzerinde inşa edilmiş; modern estetik, modülerlik ve yüksek performanslı yerel masaüstü deneyimine odaklanmış bir Linux dağıtımıdır.

**Vitre DE** (*Vitre Desktop Environment*), sistemin varsayılan grafik arayüzüdür ve tamamen **Python 3** ile **PySide6 (Qt6)** kullanılarak geliştirilmiştir. Vitre DE, eski ağır web tabanlı masaüstü sarmalayıcıları yerine donanım hızlandırmalı yerel Qt bileşenleri, GPU destekli bulanıklık efektleri ve yerel bir pencere yöneticisi kullanır.

### Temel Mimari Prensipleri

1. **Saf Yerel Yürütme (Pure Native)** — Web görünümü (WebView) veya Node.js çalışma zamanı maliyeti bulunmaz. Tüm arayüz bileşenleri doğrudan yerel Qt sınıflarından (`QWidget`, `QGraphicsEffect`, `QPainter`) türer.
2. **Dinamik Cam Estetiği (Glassmorphism)** — Linux üzerinde gerçek zamanlı donanım bulanıklığı, Windows üzerinde DWM AccentPolicy ve macOS üzerinde yerel çizim destekleri.
3. **Modüler Dağıtım** — Terminal, Dosya Yöneticisi, Ayarlar ve Yazılım Mağazası bağımsız Debian paketleri olarak paketlenmiştir.
4. **Dayanıklı Donanım Soyutlama** — PipeWire, NetworkManager, UPower, BlueZ ve PAM ile doğrudan D-Bus/sistem entegrasyonu ve geliştirme ortamları için otomatik sahte servis (mock) desteği.

---

## 2. Sistem Mimari Şeması

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            KULLANICI ARAYÜZÜ                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                          Vitre Masaüstü (PySide6)                           │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ VitreWindowManager (Masaüstü İçi Pencere Yöneticisi ve Taşıyıcı)      │  │
│  │  ├── Vitre Ayarlar (src/vitre_settings/)                              │  │
│  │  ├── Vitre Terminal (src/vitre_terminal/)                             │  │
│  │  ├── Vitre Dosyalar (src/vitre_files/)                                │  │
│  │  ├── Vitre Mağaza   (src/vitre_store/)                                │  │
│  │  ├── Vitre Sysman   (src/vitre_sysman/)                               │  │
│  │  └── Vitre Kabuk Bileşenleri (Paneller, Dock, Uçuş Menüleri, Karolar) │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Vitre Tema Motoru (Dinamik HSL Belirteçleri + Vektör İkon Motoru)     │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                       ÇEKİRDEK SERVİSLER VE DONANIM                         │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ ServiceBridge (Merkezi Olay Yayıcısı ve Servis Koordinatörü)          │  │
│  │  ├── AudioService        (PipeWire / WirePlumber / wpctl)             │  │
│  │  ├── NetworkService      (NetworkManager / nmcli / D-Bus)             │  │
│  │  ├── BatteryService      (UPower / sysfs)                             │  │
│  │  ├── BluetoothService    (BlueZ / bluetoothctl)                       │  │
│  │  ├── BrightnessService   (brightnessctl / sysfs)                      │  │
│  │  ├── AuthService         (Linux PAM / Shadow / libpam.so.0)           │  │
│  │  ├── SessionService      (logind / systemd / Oturum Kilidi)           │  │
│  │  ├── AppsManager         (XDG Masaüstü Dosyası Dizini ve Arama)       │  │
│  │  └── PackageManager      (APT / dpkg arka plan işleyicisi)            │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                  WAYLAND BİLEŞTİRİCİSİ / GÖRÜNTÜ SUNUCUSU                   │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ wlroots (Arvit) / Wayfire / X11 Sunucusu                               │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                           DEBIAN SİSTEMİ VE ÇEKİRDEK                        │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Linux Çekirdeği 6.x + systemd + PipeWire + UPower + NetworkManager    │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Mimari Katmanlar

| Katman | Temel Teknolojiler | Sorumluluk |
| :--- | :--- | :--- |
| **Katman 5: Uygulamalar** | PySide6, Qt6, Python 3 | Son kullanıcı uygulamaları (`vitre-settings`, `vitre-terminal`, `vitre-files`, `vitre-store`, `vitre-sysman`) |
| **Katman 4: Masaüstü Kabuğu** | PySide6, `VitreWindowManager`, `qvitre` | Paneller, Dock, Uygulama Menüsü, Çalışma Alanı Çubuğu, Bildirim Merkezi, OSD, Kilit Ekranı |
| **Katman 3: Çekirdek & Servisler** | Python `ctypes`, `dbus`, `asyncio`, PAM | Servis tekilleri, yapılandırma deposu, olay veri yolu ve donanım iletişimi |
| **Katman 2: Bileştirici ve Oturum** | `Arvit`, `wlroots`, `xwayland` | Wayland pencere yönetimi, giriş olayları dağıtımı, sunucu kenarlık baypası |
| **Katman 1: Sistem Tabanı** | Debian GNU/Linux 12/13, systemd, GRUB2 | Linux çekirdeği, aygıt sürücüleri, PipeWire ses yönlendirmesi, Plymouth açılış teması |

---

## 4. Vitre Masaüstü Kabuğu (`vitre-shell`)

Masaüstü kabuğu (`src/vitre_shell/main.py`), masaüstü yaşam döngüsünü ve katmanlarını yönetir:

### Bileşen Hiyerarşisi

```
DesktopWindow (QWidget)
├── WallpaperWidget (En-boy oranını koruyan QPainter arka planı)
├── DesktopMarqueeLayer (Çoklu simge seçimi ve masaüstü kısayol ızgarası)
├── VitreWindowManager (Gömülü uygulama pencerelerini barındıran pencere yöneticisi)
├── TopPanel / BottomPanel (PanelContainer)
│   ├── BrandButton (Cyan elmas ikonlu uygulama başlatıcı tetikleyicisi)
│   ├── WorkspaceBar (1-4 çalışma alanı geçiş çubuğu)
│   ├── TaskbarGroup (Çalışan uygulamalar ve aktif pencere takibi)
│   ├── StatusPill (Wi-Fi, Bluetooth, Ses, Pil ikon göstergesi)
│   ├── ClockWidget (Biçimlendirilmiş tarih/saat ve takvim açıcı)
│   └── NotificationBadgeButton (Okunmamış bildirim sayısı ve uçuş paneli açıcı)
├── VitreDock (Sabitlenmiş uygulamalar ve yakınlaştırma animasyonlu kayan dock)
├── AppLauncherFlyout (Kategorili XDG uygulama menüsü ve canlı arama)
├── QuickSettingsFlyout (Ses/Parlaklık kaydırıcıları ve Wi-Fi/BT hızlı karoları)
├── NotificationFlyout (Kapatılabilir zaman damgalı bildirim kartları)
└── OSDOverlay (Ses, sessize alma ve parlaklık göstergesi ekran üstü katmanı)
```

---

## 5. Entegre Pencere Yöneticisi (`VitreWindowManager`)

`src/vitre_shell/core/window_manager.py` modülü, modüler Qt uygulamalarını tek bir masaüstü penceresi içinde çalıştırmayı sağlayan gelişmiş bir pencere yöneticisidir:

### Pencere Yaşam Döngüsü ve Özellikleri

1. **Kenarlıksız Akrilik Kapsayıcı (`VitreWindowContainer`)**:
   - **Başlık Çubuğu**: Başlık, ikon, simge durumuna küçültme, ekranı kaplama/geri yükleme ve kapatma butonları.
   - **Akrilik Kenarlıklar ve Gölgeler**: Yuvarlatılmış köşeli 9-dilim QPainter çizimi ve dış gölge katmanı (`QGraphicsDropShadowEffect`).
   - **Z-Sıralama Yönetimi**: Pencereler dinamik katmanlama ile yönetilir; tıklanan pencere en üst odak katmanına geçer.
2. **Güvenli Çalışma Alanı Hesaplaması**:
   - Panel yapılandırmasına göre pencere büyütme geometrisini otomatik ayarlar:
     - *Çift Panel Modu*: Üst ve alt paneller hariç tutularak güvenli alanda kaplama yapılır.
     - *Tek Alt Panel Modu*: Üst kenara (`y = 0`) kadar büyütülür, alt panel alanı korunur.
     - *Gizli / Dock Modu*: Tam ekran çalışma alanı.
3. **2D Sürükleyerek Kaydırma ve Boyutlandırma**:
   - 8 yönlü kenar boyutlandırma tutamaçları (K, G, D, B, KD, KB, GD, GB) ve akıllı sürükle-kaydır desteği.
4. **Dock Simge Durumuna Küçültme ve Geri Yükleme**:
   - Küçültme işleminde dock ikonuna doğru animasyon uygulanır. Dock ikonuna tıklandığında pencere geri yüklenir veya odak kazanır.

---

## 6. Tema Motoru ve Dinamik HSL Renk Belirteçleri

`src/vitre_shell/theme.py` ve `src/vitre_shell/qvitre/` modülleri, sistemin görsel kimliğini oluşturur.

### HSL Renk Modeli ve Cam Belirteçleri

| Belirteç Adı | Koyu Mod Değeri | Açık Mod Değeri | Kullanım Alanı |
| :--- | :--- | :--- | :--- |
| `accent` | `#38bdf8` (Camgöbeği 400) | `#0284c7` (Camgöbeği 600) | Ana marka rengi, butonlar, aktif göstergeler |
| `bg_glass` | `rgba(15, 23, 42, 0.72)` | `rgba(255, 255, 255, 0.78)` | Ana paneller, kayan dock, pencere gövdeleri |
| `card_bg` | `rgba(30, 41, 59, 0.65)` | `rgba(241, 245, 249, 0.75)` | Ayar kartları, menüler, mağaza ızgara öğeleri |
| `border_glass` | `rgba(255, 255, 255, 0.12)` | `rgba(0, 0, 0, 0.08)` | Dış akrilik cam kenar çizgileri |
| `text_main` | `#f8fafc` (Açık Gri 50) | `#0f172a` (Koyu Gri 900) | Başlıklar ve ana metinler |
| `text_muted` | `#94a3b8` (Gri 400) | `#64748b` (Gri 500) | Açıklamalar ve ikincil metinler |

### Vektör İkon Motoru (`SvgIconHelper`)

- `src/vitre_shell/qvitre/svgicons.py` modülü, 60'tan fazla sistem ikonu için dinamik vektör SVG çizimi sağlar.
- Renk belirteçlerini anında SVG dolgu ve çizgi renklerine uygulayarak yüksek çözünürlüklü (4K) ekranlarda piksel bozulmasını tamamen önler.
- Çizilen pikseller (kaynak, renk, boyut, tema) anahtarlı 256 girdilik LRU önbellekte tutulur; tema değişiminde önbellek temizlenir.

---

## 7. Çekirdek Servisler ve Donanım Entegrasyonu

Sistem servisleri `src/vitre_shell/services/` altında tekil (singleton) olarak tanımlanır ve `src/vitre_shell/bridge.py` içindeki `ServiceBridge` tarafından koordine edilir. Köprü iki döngüyle çalışır: ucuz işler için hızlı 1 sn döngü (harici yapılandırma kontrolü + sysfs pil) ve subprocess işleri (`wpctl`, `nmcli`) + snapshot yayını için yavaş 3 sn döngü. `SystemInfoService`, statik verileri (`lspci`, dpkg sayımı, cpuinfo, os-release) 5 dakikalık TTL ile önbellekler; sıcak yolda yalnızca bellek/disk/çalışma süresi okunur:

- **AudioService (`audio.py`)**: PipeWire ve WirePlumber (`wpctl`) ile ses seviyesi, sessize alma ve VU-metre verilerini yönetir.
- **NetworkService (`network.py`)**: NetworkManager üzerinden D-Bus / `nmcli` kullanarak Wi-Fi taraması ve Ethernet/VPN bağlantılarını denetler.
- **BatteryService (`battery.py`)**: UPower arayüzü ile pil yüzdesi, şarj durumu ve güç tüketimini okur.
- **BluetoothService (`bluetooth.py`)**: BlueZ servisi üzerinden aygıt eşleştirme ve ses bağlantılarını yönetir.
- **AuthService (`auth_service.py`)**: `libpam.so.0` kütüphanesini Python `ctypes` ile doğrudan çağırarak PAM kimlik doğrulamasını, parola değişimini ve Canlı ISO girişini sağlar.
- **PackageManager (`package_manager.py`)**: APT işlemlerini (`install`, `update`, `remove`) arayüzü kilitlemeden arka planda çalıştırır.

---

## 8. Modüler Yerel Uygulamalar

Artan Linux, hem `VitreWindowManager` içinde gömülü hem de bağımsız çalışabilen 5 yerel masaüstü uygulaması içerir:

```
src/
├── vitre_settings/   # Vitre Ayarlar Kontrol Merkezi (11 Kategori)
├── vitre_terminal/   # Vitre Terminal (Sekmeli ve bölünmüş panelli emülatör)
├── vitre_files/      # Vitre Dosyalar (Yerel dosya yöneticisi)
├── vitre_store/      # Vitre Mağaza (Yazılım merkezi ve paket yöneticisi)
└── vitre_sysman/     # Vitre Sistem Yöneticisi (canlı CPU/RAM, süreç ve servis denetimi)
```

---

## 9. Önyükleme ve Kimlik Doğrulama Alt Sistemleri

### Plymouth Açılış Animasyonu (`config/plymouth/artan`)

- **Tema Dosyaları**: `artan.plymouth` ve `artan.script`.
- **Görseller**: Nefes alan camgöbeği elmas logosu, 36 kareli akıcı döner yükleyici, ilerleme çubuğu ve LUKS şifreli disk açma kutusu.

### Birleşik GRUB2 Teması (`config/grub/themes/artan`)

- **Tema Yapısı**: Yarı saydam akrilik cam kutu (`box_*.png`), yükseltilmiş mavi seçim kapsülü (`select_*.png`) ve dairesel vektör boot ikonları.
- **Önyükleme Yapılandırması**: Hem BIOS (`grub-pc`) hem de UEFI (`grub-efi`) hedefleri için dinamik canlı çekirdek algılayıcılı `grub.cfg` üretir.

---

## 10. Wayland Oturumu ve Başlatma Yaşam Döngüsü

1. **Giriş Yöneticisi**: `vitre-greeter` karşılama penceresini açar; kullanıcı PAM aracılığıyla giriş yapar.
2. **Oturum Başlatma**: `vitre-session` (`config/wayland/vitre-session`) sırayla `Arvit` → `sway` → `wayfire` → `weston` dener, ardından Xvfb+X11 yedeğine düşer. VM'de pixman/yazılım-render korumaları verir (`WLR_RENDERER=pixman`, `LIBGL_ALWAYS_SOFTWARE=1`, `QT_QUICK_BACKEND=software`).
   - `config/wayland/autostart` çıktı modunu asla dayatmaz — bileştirici VM pencere boyutunu DRM üzerinden izler (yalnızca ölçek 1.0'da tutulur). Gerekirse `VITRE_FORCE_RESOLUTION=1920x1080` ile sabitlenir.
3. **Tuş Sahipliği**: Arvit tuş sahipliğini doğrudan yönetir; `config/wayland/wayfire.ini` ise `switcher` / `fast-switcher` eklentilerini çıkarır. Böylece yerel Vitre Alt+Tab katmanı tuşları her zaman alır.
4. **Masaüstü Kabuğu**: `vitre-shell` masaüstü katmanı olarak yüklenir; bölünmüş yoklama (1 sn hafif / 3 sn ağır) ile donanım servisleri bağlanır ve paneller görüntülenir.

> **Yön: Arvit.** Arvit artık tek bileştiricidir — bkz. [COMPOSITOR.tr.md](COMPOSITOR.tr.md).
> labwc kaldırılmıştır.

---

## 11. Paketleme Mimarisi

Artan Linux, `scripts/build_deb.py` aracıyla 7 modüler Debian paketine derlenir:

```
dist/
├── vitre-locales_1.0.0.202609-1_all.deb   # Yerelleştirme ve çeviri katalogları
├── vitre-desktop_1.0.0.202609-1_all.deb   # Masaüstü kabuğu, pencere yöneticisi, kilit ekranı, servisler
├── vitre-settings_1.0.0.202609-1_all.deb  # Vitre Ayarlar Kontrol Merkezi
├── vitre-terminal_1.0.0.202609-1_all.deb  # Vitre Terminal emülatörü
├── vitre-files_1.0.0.202609-1_all.deb     # Vitre Dosyalar dosya yöneticisi
├── vitre-store_1.0.0.202609-1_all.deb     # Vitre Mağaza yazılım merkezi
└── vitre-sysman_1.0.0.202609-1_all.deb    # Vitre Sistem Yöneticisi ve kaynak izleyici
```

---

## 12. Performans ve Çizim İş Hattı

Buzlu cam görünümü korunurken ana iş parçacığı boş tutulur. `python3 scripts/perf_probe.py` (veya `--json`) ile ölçülür:

| Optimizasyon | Konum | Etki |
| :--- | :--- | :--- |
| Bölünmüş yoklama (1 sn hafif / 3 sn ağır) | `bridge.py` (`FAST_POLL_MS` / `SLOW_POLL_MS`) | ~3 kat az `wpctl`/`nmcli` subprocess; `poll_ms` kurucu argümanı geriye uyumlu |
| 5 dakikalık statik sistem bilgisi önbelleği | `services/system_info.py` | Sıcak yolda `lspci` + dpkg taraması yok; sıcak `get_stats()` ≈ 0ms |
| Snapshot farkı | `main.py:on_snapshot`, `widgets.py` (`StatusPill`, `QuickSettingsFlyout`) | Değişmeyen bölümler `update_state` çağrısını atlar (ikon yeniden çizimi ve stylesheet yenileme yok) |
| Kapaklı bulanıklık çalışma çözünürlüğü (960px) | `core/blur.py` (`BLUR_WORKING_MAX_DIM`) | Bulanıklık geçişleri ~¼ pikselde yapılır, sonra büyütülür — görünüm aynı |
| Gecikmeli bulanıklık üretimi (120ms + ±32px tolerans) | `main.py` (`_schedule_blurred_backdrop_update`) | Pencere sürükleme her karede bulanıklık üretmez |
| Önceden döşenmiş gürültü önbelleği | `core/blur.py` (`_get_tiled_noise_pixmap`) | Her boyamada `nx×ny` döşeme döngüsü yerine tek önbellekli çizim |
| Ertelenmiş Alt+Tab küçük resimleri | `window_switcher.py` | Önce önbellek/yer tutucu; seçili karta canlı `grab()`, kalanlar ~16ms adımlarla kuyrukta |
| Yazılım-render uyumlu animasyonlar | `qvitre/animation.py` (`low_end_mode()`) | Pixman/llvmpipe altında `QGraphicsOpacityEffect` geçişi atlanır (kaydırma korunur); gerçek donanımda değişmez. Geçersiz kılma: `VITRE_ANIMATIONS=full\|minimal` |
