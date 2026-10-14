# 🏗️ Artan Linux ve Vitre DE Mimari Tasarım Dokümanı

Bu doküman, **Artan Linux** işletim sistemi ve **Vitre DE** (*Vitre Masaüstü Ortamı*) mimarisi, katman hiyerarşisi, PySide6 bileşenleri, üst düzey uygulama modeli, pencere yönetimi, sistem servisleri ve önyükleme alt sistemleri hakkında kapsamlı teknik bilgi sunar.

[🇬🇧 English version](ARCHITECTURE.md)

---

## İçindekiler

- [1. Genel Bakış](#1-genel-bakış)
- [2. Sistem Mimari Şeması](#2-sistem-mimari-şeması)
- [3. Mimari Katmanlar](#3-mimari-katmanlar)
- [4. Vitre Masaüstü Kabuğu (`vitre-shell`)](#4-vitre-masaüstü-kabuğu-vitre-shell)
- [5. Üst Düzey Uygulama Modeli](#5-üst-düzey-uygulama-modeli)
- [6. Kabuk İçi Pencere Yöneticisi (`VitreWindowManager`)](#6-kabuk-i̇çi-pencere-yöneticisi-vitrewindowmanager)
- [7. Tema Motoru ve Dinamik HSL Renk Belirteçleri](#7-tema-motoru-ve-dinamik-hsl-renk-belirteçleri)
- [8. Çekirdek Servisler ve Donanım Entegrasyonu](#8-çekirdek-servisler-ve-donanım-entegrasyonu)
- [9. Modüler Yerel Uygulamalar](#9-modüler-yerel-uygulamalar)
- [10. Önyükleme ve Kimlik Doğrulama Alt Sistemleri](#10-önyükleme-ve-kimlik-doğrulama-alt-sistemleri)
- [11. Wayland Oturumu ve Başlatma Yaşam Döngüsü](#11-wayland-oturumu-ve-başlatma-yaşam-döngüsü)
- [12. Paketleme Mimarisi](#12-paketleme-mimarisi)
- [13. Performans ve Çizim İş Hattı](#13-performans-ve-çizim-i̇ş-hattı)

---

## 1. Genel Bakış

**Artan Linux**, Debian GNU/Linux tabanı üzerinde inşa edilmiş; modern estetik, modülerlik ve yüksek performanslı yerel masaüstü deneyimine odaklanmış bir Linux dağıtımıdır.

**Vitre DE** (*Vitre Desktop Environment*), sistemin varsayılan grafik arayüzüdür ve tamamen **Python 3** ile **PySide6 (Qt6)** kullanılarak geliştirilmiştir. Vitre DE, eski ağır web tabanlı masaüstü sarmalayıcıları yerine donanım hızlandırmalı yerel Qt bileşenleri ve GPU destekli bulanıklık efektleri kullanır.

Pencere modeli, bir bileştiriciyi yeniden uygulamak yerine Wayland felsefesini izler: **her Vitre uygulaması bağımsız bir üst düzey istemci sürecidir** ve yığılma, odak, çalışma alanları ile boyutlandırma bileştiriciye aittir. Kabuk yalnızca kendi kabuğunu — paneller, dock, uçuş panelleri — `wlr-layer-shell` yüzeyleri olarak çizer. Diyaloglar ve sayfalar gibi kabuk alt pencereleri için ayrı bir kabuk içi pencere yöneticisi (`VitreWindowManager`) korunmuştur.

### Temel Mimari Prensipleri

1. **Saf Yerel Yürütme (Pure Native)** — Web görünümü (WebView) veya Node.js çalışma zamanı maliyeti bulunmaz. Tüm arayüz bileşenleri doğrudan yerel Qt sınıflarından (`QWidget`, `QGraphicsEffect`, `QPainter`) türer.
2. **Pencere Sahipliği Bileştiricide** — Uygulamalar xdg-shell istemcileridir; geometrileri, Z-sıralamaları, odakları ve çalışma alanı atamaları bileştirici tarafından yönetilir. Kabuk orkestre eder, birleştirme yapmaz.
3. **Dinamik Cam Estetiği (Glassmorphism)** — Linux üzerinde gerçek zamanlı donanım bulanıklığı, Windows üzerinde DWM AccentPolicy ve macOS üzerinde yerel çizim destekleri.
4. **Modüler Dağıtım** — Terminal, Dosya Yöneticisi, Ayarlar ve Yazılım Mağazası bağımsız Debian paketleri olarak paketlenmiştir.
5. **Dayanıklı Donanım Soyutlama** — PipeWire, NetworkManager, UPower, BlueZ ve PAM ile doğrudan D-Bus/sistem entegrasyonu ve geliştirme ortamları için otomatik sahte servis (mock) desteği.

---

## 2. Sistem Mimari Şeması

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            KULLANICI ARAYUZU                                │
├─────────────────────────────────────────────────────────────────────────────┤
│               Vitre Uygulamaları (PySide6, Üst Düzey İstemciler)            │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Ayrı OS Süreçleri (xdg-shell üst düzey pencereleri)                   │  │
│  │  ├── Temel Paket: Ayarlar, Terminal, Dosyalar, Mağaza, Sistem Yön.    │  │
│  │  ├── Araçlar: Arşiv, Hızlı Başlangıç, Saat, Hesap Makinesi            │  │
│  │  ├── Medya: Kamera, Fotoğraflar, Videolar, Posta, Not Defteri         │  │
│  │  └── Sistem: Sürücüler, Ekran Kaydedici, Disk Yöneticisi              │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│     ↑ Popen + VITRE_WINDOW_TOKEN     │  arvit.sock (BIND/FOCUS/CLOSE)       │
├─────────────────────────────────────────────────────────────────────────────┤
│     ↓                                       ↓                               │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │  Vitre Masaüstü Kabuğu (PySide6)                                          │
│ │  ┌───────────────────────────────────────────────────────────────────┐  │ │
│ │  │ ToplevelAppService: başlat / odak / küçült / kapat                │  │ │
│ │  └───────────────────────────────────────────────────────────────────┘  │ │
│ │  ┌───────────────────────────────────────────────────────────────────┐  │ │
│ │  │ VitreWindowManager: kabuk alt pencereleri için yerel WM           │  │ │
│ │  │   ve Vitre Kabuk Bileşenleri (Panel, Dock, Uçuş Panelleri)        │  │ │
│ │  └───────────────────────────────────────────────────────────────────┘  │ │
│ │  ┌───────────────────────────────────────────────────────────────────┐  │ │
│ │  │ Vitre Tema Motoru: HSL belirteçleri + SVG vektör ikonlar          │  │ │
│ │  └───────────────────────────────────────────────────────────────────┘  │ │
│ │                                                                           │
│ └─────────────────────────────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│                      ÇEKİRDEK SERVİSLER VE DONANIM                          │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ ServiceBridge (Merkezi Yoklama ve D-Bus Olay Dağıtıcı)                │  │
│  │  ├── AudioService        (PipeWire / WirePlumber / wpctl)             │  │
│  │  ├── NetworkService      (NetworkManager / nmcli / D-Bus)             │  │
│  │  ├── BatteryService      (UPower / sysfs)                             │  │
│  │  ├── BluetoothService    (BlueZ / bluetoothctl)                       │  │
│  │  ├── BrightnessService   (brightnessctl / sysfs)                      │  │
│  │  ├── AuthService         (Linux PAM / Shadow / libpam.so.0)           │  │
│  │  ├── SessionService      (logind / systemd / Oturum Kilidi)           │  │
│  │  ├── AppsManager         (XDG Masaüstü Dosyası Dizini)                │  │
│  │  ├── ExternalWindows     (Arvit kontrol soketi istemcisi)             │  │
│  │  └── PackageManager      (APT / dpkg arka plan işleyicisi)            │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                 WAYLAND BİLEŞTİRİCİSİ / GÖRÜNTÜ SUNUCUSU                    │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Arvit (wlroots 0.18) — yığılma, odak, çalışma alanı, boyut, taşıma    │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                          DEBIAN SİSTEMİ VE ÇEKİRDEK                         │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Linux Çekirdeği 6.x + systemd + PipeWire + UPower + NetworkManager    │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Mimari Katmanlar

| Katman | Temel Teknolojiler | Sorumluluk |
| :--- | :--- | :--- |
| **Katman 5: Uygulamalar** | PySide6, Qt6, Python 3 | 18 modüler yerel uygulama; her biri bağımsız bir üst düzey Wayland istemci sürecidir (Ayarlar, Terminal, Dosyalar, Mağaza, Sistem Yöneticisi, Arşiv, Hızlı Başlangıç, Paket Yükleyici, Kamera, Saat, Hesap Makinesi, Posta, Not Defteri, Fotoğraflar, Videolar, Sürücüler, Ekran Kaydedici, Disk Yöneticisi) |
| **Katman 4: Masaüstü Kabuğu** | PySide6, `VitreWindowManager`, `ToplevelAppService`, `qvitre` | Paneller, Dock, Uygulama Menüsü, Çalışma Alanı Çubuğu, Bildirim Merkezi, OSD, Kilit Ekranı, uygulama süreç yaşam döngüsü |
| **Katman 3: Çekirdek & Servisler** | Python `ctypes`, `dbus`, `asyncio`, PAM | Servis tekilleri, yapılandırma deposu, olay veri yolu ve donanım iletişimi |
| **Katman 2: Bileştirici ve Oturum** | `Arvit`, `wlroots`, `xwayland` | Wayland pencere yönetimi, giriş olayları dağıtımı, sunucu kenarlık baypası |
| **Katman 1: Sistem Tabanı** | Debian GNU/Linux 12/13, systemd, GRUB2 | Linux çekirdeği, aygıt sürücüleri, PipeWire ses yönlendirmesi, Plymouth açılış teması |

---

## 4. Vitre Masaüstü Kabuğu (`vitre-shell`)

Masaüstü kabuğu (`src/vitre_shell/main.py`), oturum orkestrasyonunu yapar: paneller, dock, uçuş panelleri kabuğunu ve her uygulama sürecinin yaşam döngüsünü yönetir.

### Bileşen Hiyerarşisi

```
DesktopWindow (QWidget)
├── WallpaperWidget (En-boy oranını koruyan QPainter arka planı)
├── DesktopMarqueeLayer (Çoklu simge seçimi ve masaüstü kısayol ızgarası)
├── VitreWindowManager (Kabuk alt pencerelerini ve diyalogları barındıran pencere yöneticisi)
├── TopPanel / BottomPanel (PanelContainer)
│   ├── BrandButton (Cyan elmas ikonlu uygulama başlatıcı tetikleyicisi)
│   ├── WorkspaceBar (1-4 çalışma alanı geçiş çubuğu)
│   ├── TaskbarGroup (Çalışan uygulama düğmeleri; gösterge ToplevelAppService yoklamasıyla beslenir)
│   ├── StatusPill (Wi-Fi, Bluetooth, Ses, Pil ikon göstergesi)
│   ├── ClockWidget (Biçimlendirilmiş tarih/saat ve takvim açıcı)
│   └── NotificationBadgeButton (Okunmamış bildirim sayısı ve uçuş paneli açıcı)
├── VitreDock (Sabitlenmiş uygulamalar ve yakınlaştırma animasyonlu kayan dock)
├── AppLauncherFlyout (Kategorili XDG uygulama menüsü ve canlı arama)
├── QuickSettingsFlyout (Ses/Parlaklık kaydırıcıları ve Wi-Fi/BT hızlı karoları)
├── NotificationFlyout (Kapatılabilir zaman damgalı bildirim kartları)
└────────────────────────────────────────────────────────────────────┘
```

---

## 5. Üst Düzey Uygulama Modeli

Vitre uygulamaları kabuk sürecine **gömülü değildir**. Her biri kendi `xdg-shell` üst düzey yüzeyini eşleyen bağımsız bir Wayland istemcisidir — üçüncü parti uygulamalarla birebir aynı şekilde. Kabuğun görevi onları başlatmak, bulmak ve bileştiriciden işlemlerini istemektir.

### Sahiplik Dağılımı

| Sorumluluk | Sahibi | Uygulama |
| :--- | :--- | :--- |
| Pencere yığılma / Z-sıralaması | Arvit | `wlr_scene` katman ataması |
| Odak, küçültme, kapatma | Arvit | `arvit.sock` üzerinde `FOCUS:` / `MINIMIZE:` / `RESTORE:` / `CLOSE:` |
| Pencere geometrisi, taşıma, boyutlandırma | Arvit | Bileştirici tarafı yakalama (Wayland'da istemci kendini taşıyamaz) |
| Çalışma alanı ataması | Arvit | `WORKSPACE:` / `TAG:<id>:<ws>` |
| Panel, dock, uçuş paneli, OSD kabuğu | Vitre kabuğu | `wlr-layer-shell` yüzeyleri |
| Başlatma, sonlandırma, çalışma tespiti | Vitre kabuğu | `services/toplevel_apps.py` |
| Uygulama pencerelerini sayımlama | Vitre kabuğu | `services/external_windows.py` |

### Başlatma Yaşam Döngüsü

1. **İstek** — Bir dock simgesi, menü girdisi, masaüstü kısayolu veya uygulamalar arası "Şununla Aç" eylemi bir uygulama kimliği çözer (örn. `vitre-terminal`). `src/vitre_shell/main.py` içindeki `_smart_launch_app()`, kimliğin Vitre'e ait olup olmadığını `toplevel_apps.is_toplevel_app()` ile sorar.
2. **Doğurma** — `toplevel_apps.launch()` `src/<modül>/main.py` yolunu çözer, proje kökünü `PYTHONPATH` başına ekler ve uygulamayı `subprocess.Popen(..., start_new_session=True)` ile başlatır; böylece uygulama kabuk tarafındaki diyaloglardan bağımsız yaşar.
3. **Jeton** — Her başlatma çocuk ortamında yeni bir `VITRE_WINDOW_TOKEN` alır. Uygulama bunu `src/vitre_shell/core/window_move.py` üzerinden okur; token uygulamanın tamamını değil, o belirli başlatma olayını tanımlar.
4. **Bağlama** — Bir arka plan iş parçacığı 300 ms aralıklarla, en fazla 12 saniye boyunca pencere listesini yoklar, yeni eşlenen `win_id` değerini bulur ve `BIND:<jeton>:<win_id>` gönderir. Böylece bileştirici taşıma isteklerini doğru yüzeye yönlendirebilir.
5. **Yönetme** — Bundan sonra kabuk yalnızca komut gönderir: `FOCUS:`, `CLOSE:`, `MINIMIZE:`, `RESTORE:`, `WORKSPACE:`. Uygulamadaki başlık çubuğu sürüklemeleri `window_move.begin_move()` / `position()` çağırır — Wayland kendi kendine taşınmayı yasakladığı için uygulama *ister* ve bileştirici yüzeyi taşır.

### Çalışma Durumu Tespiti

`AppsManager.get_app_pids()` **çalıştırılabilir dosya adına** göre eşleşme yapar; bu yöntem `python3 .../main.py` olarak çalışan bu uygulamalar için başarısızdır. Bunun yerine `toplevel_apps.running_pids()`, `/proc/<pid>/cmdline` içinde modül yolunu (`src/<modül>/`) arar. Bu ayrım aynı zamanda gömülü bir uygulamanın üst düzey bir uygulamayla karıştırılmasını engeller.

### Dock ve Alt+Tab

Uygulama pencereleri bileştiricide bulunduğu için kabuk pencere listelerini kurarken iki kaynağı birleştirir:

- `ExternalWindowsService.get_windows()` — Arvit'in bildirdiği üst düzey yüzeyler. `ExternalWindowItem` bunları `VitreWindowContainer` ile aynı arayüzü sunacak şekilde sarar (`windowTitle`, `isVisible`, `activate`, `minimize`, `restore`, `close`, `grab`); böylece dock ve Alt+Tab geçiş anahtarı barındırıcıdan bağımsız kalır.
- `VitreWindowManager` — kabuğa ait alt pencereler.

`tests/test_toplevel_apps.py`, ağaçtaki her uygulamanın üst düzey olarak kayıtlı olduğunu doğrular; böylece yeni eklenen bir uygulama sessizce gömülü yola düşemez.

---

## 6. Kabuk İçi Pencere Yöneticisi (`VitreWindowManager`)

`src/vitre_shell/window_manager/manager.py` ve `container.py` yalnızca **kabuğa ait alt pencereleri** barındırır: masaüstünün üzerinde ama uygulama pencerelerinin altında çizilmesi gereken diyaloglar, sayfalar ve menü panelleri.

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

Gömülü yol, Vitre'e ait olmayan yabancı programlar ve uygulama kimlikleri için yedek olarak korunur (`open_embedded_app()` yalnızca `toplevel_apps.launch()` reddettikten sonra buraya düşer).

---

## 7. Tema Motoru ve Dinamik HSL Renk Belirteçleri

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

## 8. Çekirdek Servisler ve Donanım Entegrasyonu

Sistem servisleri `src/vitre_shell/services/` altında tekil (singleton) olarak tanımlanır ve `src/vitre_shell/bridge.py` içindeki `ServiceBridge` tarafından koordine edilir. Köprü iki döngüyle çalışır: ucuz işler için hızlı 1 sn döngü (harici yapılandırma kontrolü + sysfs pil) ve subprocess işleri (`wpctl`, `nmcli`) + snapshot yayını için yavaş 3 sn döngü. `SystemInfoService`, statik verileri (`lspci`, dpkg sayımı, cpuinfo, os-release) 5 dakikalık TTL ile önbellekler; sıcak yolda yalnızca bellek/disk/çalışma süresi okunur:

```
┌────────────────────────────────────────────────────────┐
│                   ServiceBridge                        │
│     (Merkezi Olay Döngüsü ve Servis Koordinatörü)      │
└────────────────────────────────────────────────────────┘
        │              │              │           │
   ┌────▼────┐   ┌─────▼────┐   ┌─────▼────┐ ┌────▼─────┐
   │ Ses     │   │ Ağ       │   │ Pil      │ │ Güç /    │
   │ Servisi │   │ Servisi  │   │ Servisi  │ │ Oturum   │
   └────┬────┘   └─────┬────┘   └─────┬────┘ └────┬─────┘
        │              │              │           │
   PipeWire/     NetworkManager/    UPower/     logind/
     wpctl         nmcli / D-Bus    sysfs      systemd
```

- **AudioService (`audio.py`)**: PipeWire ve WirePlumber (`wpctl`) ile ses seviyesi, sessize alma ve VU-metre verilerini yönetir.
- **NetworkService (`network.py`)**: NetworkManager üzerinden D-Bus / `nmcli` kullanarak Wi-Fi taraması ve Ethernet/VPN bağlantılarını denetler.
- **BatteryService (`battery.py`)**: UPower arayüzü ile pil yüzdesi, şarj durumu ve güç tüketimini okur.
- **BluetoothService (`bluetooth.py`)**: BlueZ servisi üzerinden aygıt eşleştirme ve ses bağlantılarını yönetir.
- **AuthService (`auth_service.py`)**: `libpam.so.0` kütüphanesini Python `ctypes` ile doğrudan çağırarak PAM kimlik doğrulamasını, parola değişimini ve Canlı ISO girişini sağlar.
- **PackageManager (`package_manager.py`)**: APT işlemlerini (`install`, `update`, `remove`) arayüzü kilitlemeden arka planda çalıştırır.
- **ToplevelAppService (`toplevel_apps.py`)**: [§5'te](#5-üst-düzey-uygulama-modeli) anlatılan uygulama süreç yaşam döngüsünü yönetir — Vitre'e ait uygulama kimlikleri kaydı, `Popen` ile başlatma, `/proc` üzerinden çalışma tespiti ve odak/küçültme/kapatma yönlendirmesi.
- **ExternalWindows (`external_windows.py`)**: `arvit.sock` kontrol soketinin tipli istemcisi. Üst düzey yüzeyleri sayımlar ve `ExternalWindowItem` içine sarar; bu sarmalayıcı `VitreWindowContainer` ile aynı arayüzü sunduğu için dock ve geçiş anahtarı kodunda dallanma gerekmez. X11'de `wmctrl` uygulamasına düşer.
- **WorkspaceService (`workspace_service.py`)**: Uygulama pencerelerinde bileştirici yetkili kalırken kabuk alt pencereleri için etkin çalışma alanını yansıtır; çalışma alanı geometrisini `WORKAREA:` ile iletir.

---

## 9. Modüler Yerel Uygulamalar

Artan Linux, her biri bağımsız bir üst düzey süreç olan ([§5](#5-üst-düzey-uygulama-modeli) bkz.), kendi `.deb` paketiyle kurulan ve kendi CLI sarmalayıcısından (`/usr/bin/vitre-*`) erişilen **18 yerel PySide6/Qt6 uygulamasından** oluşan zengin bir ekosistem sunar:

```
src/
├── vitre_settings/      # Sistem Ayarlar Kontrol Merkezi (11 kategori, ses, ekran, kullanıcılar, tema)
├── vitre_terminal/      # Terminal Emülatörü (sekmeli, bölünmüş paneller, ANSI VT100/xterm, 8 tema)
├── vitre_files/         # Yerel Dosya Yöneticisi (Konumlar kenar çubuğu, kırıntı gezinme, ızgara/liste)
├── vitre_store/         # Yazılım Merkezi (7 kategori kataloğu, arama dizini, arka plan APT yöneticisi)
├── vitre_sysman/        # Sistem Yöneticisi (canlı CPU/RAM grafikleri, süreç tabloları, servisler)
├── vitre_archive/       # Arşiv Yöneticisi (ZIP, TAR, 7Z, RAR çıkarma, ISO, AES parola şifreleme)
├── vitre_quickstart/    # Hızlı Başlangıç & Sistem Rehberi (hoş geldiniz sihirbazı, 16 uygulama başlatıcı)
├── vitre_debinstaller/  # Debian Paket (.deb) Yükleyici (sürükle-bırak, metaveri, bağımlılık denetimi)
├── vitre_camera/        # Kamera Paketi (canlı vizör, foto yakalama, video kaydı, kompozisyon ızgarası)
├── vitre_clock/         # Saat Paketi (Dünya Saati, zaman dilimi araması, alarmlar, kronometre, sayaç)
├── vitre_calculator/    # Hesap Makinesi (Standart ve Bilimsel modlar, işlem geçmişi, trigonometri)
├── vitre_mail/          # E-Posta İstemcisi (Outlook, Gmail, Exchange/IMAP, .edu öğrenci hesapları, SMTP)
├── vitre_notepad/       # Zengin Metin & Markdown Düzenleyici (canlı Markdown önizleme, istatistikler)
├── vitre_photos/        # Fotoğraf Görüntüleyici ve Düzenleyici (alt-piksel yakınlaştırma, EXIF, kırpma)
├── vitre_videos/        # Medya Oynatıcısı (donanım hızlandırmalı oynatım, altyazı, ses kanalları)
├── vitre_drivers/       # Sürücü Yöneticisi (GPU/Ağ/Ses sürücüleri, canlı GPU telemetrisi, üretici paneli)
├── vitre_screcorder/    # Ekran Kaydedici (üst HUD çubuğu, alan seçimi, video kaydı ve ekran görüntüsü)
├── vitre_diskman/       # Disk Yöneticisi (bölümleme, ext4/NTFS/FAT32/Btrfs formatlama, USB kalıp yazıcı)
└├── vitre_locales/       # 36 Dilli Yerelleştirme Katalogları (kütüphane, uygulama değildir)
```

İki uygulama kimliği aynı ikili dosyayı paylaşır: `vitre-screcorder` (kayıt) ve eski `vitre-scsaver` (yalnızca ekran görüntüsü) ikisi de `src/vitre_screcorder/main.py` dosyasını başlatır.

### Yeni Uygulama Ekleme

1. `main()` giriş noktası sunan `src/vitre_<ad>/main.py` oluşturun.
2. `config/xdg/` altına bir `.desktop` dosyası ve `config/bin/` altına bir başlatıcı sarmalayıcısı ekleyin.
3. Kimliği `src/vitre_shell/services/toplevel_apps.py` içindeki `TOPLEVEL_APPS` sözlüğüne kaydedin.
4. Uygulamanın başlık çubuğu varsa, pencerenin taşınabilmesi için `window_move.install_titlebar_drag(widget)` çağırın.
5. 3. adım atlanırsa `tests/test_toplevel_apps.py` başarısız olur.

---

## 10. Önyükleme ve Kimlik Doğrulama Alt Sistemleri

### Plymouth Açılış Animasyonu (`config/plymouth/artan`)

- **Tema Dosyaları**: `artan.plymouth` ve `artan.script`.
- **Görseller**: Nefes alan camgöbeği elmas logosu, 36 kareli akıcı döner yükleyici, ilerleme çubuğu ve LUKS şifreli disk açma kutusu.

### Birleşik GRUB2 Teması (`config/grub/themes/artan`)

- **Tema Yapısı**: Yarı saydam akrilik cam kutu (`box_*.png`), yükseltilmiş mavi seçim kapsülü (`select_*.png`) ve dairesel vektör boot ikonları.
- **Önyükleme Yapılandırması**: Hem BIOS (`grub-pc`) hem de UEFI (`grub-efi`) hedefleri için dinamik canlı çekirdek algılayıcılı `grub.cfg` üretir.

---

## 11. Wayland Oturumu ve Başlatma Yaşam Döngüsü

1. **Giriş Yöneticisi**: `vitre-greeter` karşılama penceresini açar; kullanıcı PAM aracılığıyla giriş yapar.
2. **Oturum Başlatma**: `vitre-session` (`config/wayland/vitre-session`) **yalnızca Arvit'i** başlatır (`CANDIDATES="arvit"`) ve Wayland hiç başlamazsa Xvfb + X11 yedeğine düşer. Yazılım-render korumaları verir (`WLR_NO_HARDWARE_CURSORS=1`, `WLR_RENDERER_ALLOW_SOFTWARE=1`, `QT_QUICK_BACKEND=software`); `WLR_RENDERER=pixman` / `LIBGL_ALWAYS_SOFTWARE=1` zorlaması elle geçersiz kılma olarak kullanılabilir.
   - `config/wayland/autostart` çıktı modunu asla dayatmaz — bileştirici VM pencere boyutunu DRM üzerinden izler (yalnızca ölçek 1.0'da tutulur). Gerekirse `VITRE_FORCE_RESOLUTION=1920x1080` ile sabitlenir.
3. **Tuş Sahipliği**: Arvit tuş sahipliğini doğrudan yönetir. `switcher` / `fast-switcher` eklentilerini devre dışı bırakan eski `config/wayland/wayfire.ini` geçersiz kılmasına gerek kalmadı (wayfire oturum zincirinde değil) ve `vitre-session` yalnızca Arvit'i başlatır. Böylece yerel Vitre Alt+Tab katmanı tuşları her zaman alır.
4. **Kabuk Başlatma**:
   - `vitre-shell` masaüstü katmanı (`layer="bottom"`) olarak yüklenir; sunucu süslemeleri atlanır.
   - `ServiceBridge` bölünmüş arka plan yoklamasını (1 sn hafif / 3 sn ağır) başlatır ve donanım sinyallerini arayüz öğelerine bağlar.
   - Kabuk ayaklandıktan sonra Arvit `arvit.sock` soketini sunar; `ExternalWindows` bu sokete bağlanır ve dock üst düzey uygulama yüzeylerini sayımlamaya başlar.

> **Yön: Arvit.** Arvit artık tek bileştiricidir — bkz. [COMPOSITOR.tr.md](COMPOSITOR.tr.md).
> labwc kaldırılmıştır.

---

## 12. Paketleme Mimarisi

Artan Linux, `scripts/build_deb.py` aracıyla **21 modüler Debian paketine** derlenir:

```
dist/
├── arvit_1.0.0.202610-1_amd64.deb         # Arvit Wayland Bileştiricisi ve görüntü sunucusu
├── vitre-locales_1.0.0.202610-1_all.deb   # 36 dilli yerelleştirme ve çeviri katalogları
├── vitre-desktop_1.0.0.202610-1_all.deb   # Çekirdek masaüstü kabuğu, pencere yöneticisi, servisler
├── vitre-settings_1.0.0.202610-1_all.deb  # Vitre Ayarlar Kontrol Merkezi
├── vitre-terminal_1.0.0.202610-1_all.deb  # Vitre Terminal emülatörü
├── vitre-files_1.0.0.202610-1_all.deb     # Vitre Dosyalar dosya yöneticisi
├── vitre-store_1.0.0.202610-1_all.deb     # Vitre Mağaza yazılım merkezi
├── vitre-sysman_1.0.0.202610-1_all.deb    # Vitre Sistem Yöneticisi ve kaynak izleyici
├── vitre-archive_1.0.0.202610-1_all.deb   # Vitre Arşiv Yöneticisi (ZIP, TAR, 7Z, RAR, ISO)
├── vitre-quickstart_1.0.0.202610-1_all.deb # Vitre Hızlı Başlangıç ve Sistem Rehberi
├── vitre-debinstaller_1.0.0.202610-1_all.deb # Vitre Paket Yükleyici (.deb)
├── vitre-camera_1.0.0.202610-1_all.deb    # Vitre Kamera ve video kayıt paketi
├── vitre-clock_1.0.0.202610-1_all.deb     # Vitre Saat Paketi (Dünya, Alarm, Kronometre, Sayaç)
├── vitre-calculator_1.0.0.202610-1_all.deb # Vitre Hesap Makinesi (Standart ve Bilimsel)
├── vitre-mail_1.0.0.202610-1_all.deb      # Vitre E-Posta İstemcisi (Outlook, Gmail, IMAP/SMTP)
├── vitre-notepad_1.0.0.202610-1_all.deb   # Vitre Not Defteri ve Markdown önizleyici
├── vitre-photos_1.0.0.202610-1_all.deb    # Vitre Fotoğraflar görüntüleyici ve düzenleyici
├── vitre-videos_1.0.0.202610-1_all.deb    # Vitre Videolar medya oynatıcısı
├── vitre-drivers_1.0.0.202610-1_all.deb   # Vitre Sürücü Yöneticisi ve GPU kontrol merkezi
├── vitre-screcorder_1.0.0.202610-1_all.deb # Vitre Ekran Kaydedici ve yakalama aracı
└├── vitre-diskman_1.0.0.202610-1_all.deb  # Disk bölümleme ve depolama yöneticisi
```

---

## 13. Performans ve Çizim İş Hattı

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
