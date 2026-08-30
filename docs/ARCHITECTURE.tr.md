# 🏗️ LinOS Mimari Tasarım Belgesi

Bu belge, LinOS masaüstü ortamının genel mimarisini, katman yapısını, modüller arası ilişkileri ve veri akışını tanımlar.

[🇬🇧 English version](ARCHITECTURE.md)

---

## İçindekiler

- [Genel Bakış](#genel-bakış)
- [Mimari Katmanlar](#mimari-katmanlar)
- [Sistem Diyagramı](#sistem-diyagramı)
- [Backend: Python Servisleri](#backend-python-servisleri)
- [Frontend: Masaüstü Kabuğu](#frontend-masaüstü-kabuğu)
- [Modüler Uygulama Mimarisi](#modüler-uygulama-mimarisi)
- [Yapılandırma Sistemi](#yapılandırma-sistemi)
- [Wayland Oturum Akışı](#wayland-oturum-akışı)
- [Paket Mimarisi](#paket-mimarisi)
- [Tasarım Kararları](#tasarım-kararları)

---

## Genel Bakış

LinOS, Debian GNU/Linux üzerine inşa edilmiş, yerel PySide6 (Qt6) tabanlı, donanım hızlandırmalı modern bir masaüstü ortamıdır. Mimari olarak doğrudan yerel pencere yönetimi ve sistem servisleriyle entegre çalışır:

1. **Donanım & Sistem Servis Katmanı** — PipeWire, NetworkManager, UPower, BlueZ ve D-Bus servisleri
2. **Yerel Masaüstü Kabuğu (`linos-shell`)** — PySide6 tabanlı panel, dock, başlatıcı ve akrilik cam bileşenleri
3. **Entegre Pencere Yöneticisi (`LinOSWindowManager`)** — Kabuk içine gömülü, başlık çubukları, gölgeler, Z-Order odaklanma ve pencereleri yöneten orkestrasyon motoru
4. **Yerel Modüler Uygulamalar** — Bağımsız olarak çalışan LinOS Ayarlar, LinOS Terminal, LinOS Dosyalar ve LinOS Mağaza uygulamaları
5. **Birleşik GRUB2 Açılış Katmanı** — 9-slice akrilik cam kartlar, dairesel rozet ikonlar ve yüksekliği artırılmış seçim hapı ile açılış yönetimi

```
┌──────────────────────────────────────────────────────────┐
│                     Kullanıcı                            │
├──────────────────────────────────────────────────────────┤
│             Yerel PySide6 Masaüstü Ortamı                │
│  ┌──────────────────────────────────────────────────┐    │
│  │ LinOSWindowManager (window_manager.py)           │    │
│  │  ├── LinOSSettings (linos_settings/)             │    │
│  │  ├── LinOSTerminal (linos_terminal/)             │    │
│  │  ├── LinOSFiles (linos_files/)                   │    │
│  │  └── LinOSStore (linos_store/)                   │    │
│  │  └── LinOSShell Widgets (widgets.py, theme.py)   │    │
│  └──────────────────────────────────────────────────┘    │
├──────────────────────────────────────────────────────────┤
│              Çekirdek Servisler & D-Bus                  │
│  ┌──────────────────────────────────────────────────┐    │
│  │ core/config.py — JSON Yapılandırma Yöneticisi    │    │
│  │ core/event_bus.py — Olay Dağıtım Yolu (Pub/Sub)  │    │
│  │ services/ — Audio, Network, Battery, Power…      │    │
│  └──────────────────────────────────────────────────┘    │
├──────────────────────────────────────────────────────────┤
│            Wayland Compositor (labwc / Wayfire) / X11    │
├──────────────────────────────────────────────────────────┤
│            Linux Kernel + PipeWire + NetworkManager      │
└──────────────────────────────────────────────────────────┘
```

---

## Mimari Katmanlar

### Katman 1: Linux Çekirdek & Sistem Altyapısı

| Bileşen | Sorumluluk |
| :--- | :--- |
| **Linux Kernel** | Donanım sürücüleri, dosya sistemi, süreç yönetimi |
| **systemd** | Servis yönetimi, oturum başlatma |
| **PipeWire + WirePlumber** | Ses giriş/çıkış, ses yönlendirme |
| **NetworkManager** | Wi-Fi, Ethernet, VPN bağlantı yönetimi |
| **UPower** | Pil durumu izleme |
| **brightnessctl** | Ekran parlaklığı kontrolü |
| **BlueZ** | Bluetooth cihaz yönetimi |

### Katman 2: Görüntü Sunucusu & Compositor

| Bileşen | Sorumluluk |
| :--- | :--- |
| **labwc** (birincil) | Hafif Wayland pencere sunucusu |
| **Wayfire** (alternatif) | Animasyonlu Wayland compositor |
| **XWayland / X11** | Geriye dönük uyumluluk ve yerel X11 desteği |

### Katman 3: Çekirdek Servisler ve IPC

Python tabanlı, D-Bus ve alt süreçler üzerinden donanım durumunu dinleyen ve `EventBus` üzerinden UI bileşenlerine ileten servis katmanı.

### Katman 4: Masaüstü Kabuğu ve Entegre Pencere Yöneticisi

`src/linos_shell/` altında yer alan, donanım hızlandırmalı yerel Qt6 bileşenleri. Dahili `LinOSWindowManager` sayesinde kullanıcı ister masaüstü içinde gömülü pencerelerle çalışır, ister bağımsız XDG uygulamalarını açar.

---

## Sistem Diyagramı

```
                     ┌───────────────────────────┐
                     │      linos-session         │
                     │   (Wayland Oturum Başlatıcı) │
                     └──────────┬────────────────┘
                                │
                  ┌─────────────┼─────────────┐
                  │             │             │
                  ▼             ▼             ▼
          ┌──────────┐  ┌──────────┐  ┌──────────────┐
          │ PipeWire │  │ labwc    │  │ main.py      │
          │ Ses      │  │ Compositor│  │ HTTP Server  │
          └──────────┘  └──────────┘  └──────┬───────┘
                                             │
                                    ┌────────┼────────┐
                                    │        │        │
                                    ▼        ▼        ▼
                              ┌────────┐ ┌──────┐ ┌────────┐
                              │ config │ │ bus  │ │services│
                              │ .py    │ │ .py  │ │ /*.py  │
                              └────────┘ └──────┘ └────────┘
```

---

## Backend: Python Servisleri

### Giriş Noktası: `src/linos_shell/main.py`

`main.py` uygulama başlangıç noktasıdır. Sorumlulukları:
1. Komut satırı argümanlarını ayrıştırma (`--port`, `--no-browser`, `--preview`)
2. Tüm sistem servislerini import ederek başlatma
3. `http.server` tabanlı yerel HTTP sunucu açma
4. Web UI'ı sunma

### Çekirdek Modüller (`core/`)

#### `config.py` — Yapılandırma Yöneticisi
- `config/linos-default-config.json` dosyasını okur
- İç içe anahtarlara nokta notasyonu ile erişim: `config.get("theme", "mode")`
- Varsayılan değerleri döndürür
- Çalışma zamanı ayar değişikliklerini yönetir

#### `event_bus.py` — Olay Yolu (Pub/Sub)
- Servisler arası gevşek bağlı iletişim
- `bus.subscribe(event_name, callback)` — Olaya abone ol
- `bus.emit(event_name, data)` — Olay yayınla
- Örnek olaylar: `volume_changed`, `network_changed`, `battery_update`

### Sistem Servisleri (`services/`)

Her servis tekil (singleton) bir modüldür. İlgili donanım bileşeniyle iletişim kurar.

| Servis | Dosya | Sorumluluk |
| :--- | :--- | :--- |
| **AudioService** | `audio.py` | PipeWire/wpctl üzerinden ses seviyesi kontrolü |
| **NetworkService** | `network.py` | Wi-Fi SSID, sinyal gücü, bağlantı durumu |
| **BatteryService** | `battery.py` | UPower ile pil yüzdesi ve şarj durumu |
| **BluetoothService** | `bluetooth.py` | BlueZ ile cihaz tarama ve bağlantı |
| **BrightnessService** | `brightness.py` | brightnessctl ile ekran parlaklığı |
| **NotificationService** | `notifications.py` | Bildirim oluşturma ve gösterme |
| **AppsManager** | `apps_manager.py` | XDG .desktop dosyalarını indeksleme |
| **WallpaperService** | `wallpaper_service.py` | Duvar kağıdı tarama ve yönetme |
| **PackageManager** | `package_manager.py` | APT paket sorgulama ve yükleme |
| **SystemInfoService** | `system_info.py` | OS, kernel, hostname bilgileri |
| **SessionService** | `session.py` | Oturumu kilitleme, çıkış, yeniden başlatma |

---

## Frontend: Masaüstü Kabuğu

### Dosya Organizasyonu

```
src/linos_shell/ui/
├── index.html              # HTML iskeleti (DOM yapısı)
├── css/
│   ├── style.css           # Çekirdek stiller (tema, panel, dock, pencere yöneticisi)
│   └── apps/               # Uygulamaya özel stiller
│       ├── terminal.css
│       ├── store.css
│       ├── settings.css
│       ├── files.css
│       └── sysmon.css
└── js/
    ├── app.js              # LinOSShell ana orkestrasyon sınıfı
    └── apps/               # Uygulamaya özel JavaScript modülleri
        ├── terminal.js     # LinOSTerminal
        ├── store.js        # LinOSStore
        ├── settings.js     # LinOSSettings
        ├── files.js        # LinOSFiles
        └── sysmon.js       # LinOSSysMon
```

### `LinOSShell` Sınıfı (`app.js`)

Ana orkestrasyon motorudur. Sorumlulukları:

| Alan | Sorumluluk |
| :--- | :--- |
| **Durum Yönetimi** | Tema, panel modu, dock yapılandırması, duvar kağıdı |
| **Pencere Yönetimi** | Açma, kapatma, sürükleme, boyutlandırma, z-sıralaması |
| **Dock / Taskbar** | Sabitlenmiş uygulamalar, çalışan uygulama göstergeleri |
| **Panel Sistemi** | Üst ve alt panel, saat, durum simgeleri |
| **Uygulama Başlatıcı** | Panel ve tam ekran grid, arama, filtreleme |
| **Bildirimler** | Toast bildirim sistemi |
| **Hızlı Ayarlar** | Wi-Fi, ses, parlaklık ve pil popup'ı |
| **Masaüstü Kısayolları** | Sürükleme, seçme, düzenleme, silme |
| **Uygulama Delegasyonu** | Alt modüllere render işini aktarma |

### Başlatma Akışı

```
DOMContentLoaded
    │
    ├── new LinOSShell()
    │   ├── Durum yükleme (localStorage)
    │   ├── Uygulama modüllerini örnekleme
    │   │   ├── new LinOSTerminal(this)
    │   │   ├── new LinOSStore(this)
    │   │   ├── new LinOSSettings(this)
    │   │   ├── new LinOSFiles(this)
    │   │   └── new LinOSSysMon(this)
    │   ├── Tema uygulama
    │   └── Panel yapılandırma
    │
    └── this.init()
        ├── Duvar kağıdı yükleme
        ├── Dock render
        ├── Panel render
        ├── Saat başlatma
        ├── Event listener kurulumu
        ├── Masaüstü kısayolları yükleme
        └── Oturum dialogu hazırlama
```

---

## Modüler Uygulama Mimarisi

Her dahili uygulama bağımsız bir JavaScript sınıfıdır. Ortak arayüz:

```javascript
class LinOSAppModule {
    constructor(shell) {
        this.shell = shell;  // Ana LinOSShell referansı
    }

    render(container) {
        // DOM container'a uygulamanın HTML'ini yazar
        // Olay dinleyicilerini bağlar
    }
}
```

### Modül → Shell İletişimi

Uygulama modülleri `this.shell` referansı üzerinden ana kabuk ile iletişim kurar:

```javascript
// Mağaza'dan uygulama açma
this.shell.openApp('browser');

// Toast bildirimi gösterme
this.shell.showToast('Başlık', 'Açıklama', '🎉');

// Tema değiştirme (Ayarlar'dan)
this.shell.toggleTheme();

// Başlatıcı uygulama listesini güncelleme
this.shell.renderLauncherApps();
```

### Shell → Modül Delegasyonu

`LinOSShell.renderAppContent()` bir pencere açıldığında ilgili modülün `render()` metodunu çağırır:

```javascript
renderAppContent(appId, containerId) {
    const container = document.getElementById(containerId);
    if (appId === 'terminal')      this.terminalApp.render(container);
    if (appId === 'store')         this.storeApp.render(container);
    if (appId === 'settings')      this.settingsApp.render(container);
    if (appId === 'files')         this.filesApp.render(container);
    if (appId === 'sysmon')        this.sysmonApp.render(container);
    if (appId === 'calculator')    this.calculatorApp.render(container);
    if (appId === 'texteditor')    this.textEditorApp.render(container);
    if (appId === 'webbrowser')    this.webBrowserApp.render(container);
    if (appId === 'drivermanager') this.driverManagerApp.render(container);
}
```

### Geriye Uyumluluk Proxy Metodları

Mevcut HTML `onclick` attribute'ları `linOS.openStoreAppDetail(...)` gibi doğrudan kabuk metodlarını çağırır. Bu çağrılar proxy metodları ile modüllere yönlendirilir:

```javascript
// app.js'deki proxy metodlar
openStoreAppDetail(appId) { this.storeApp.openAppDetail(appId); }
selectStoreTab(tab)       { this.storeApp.selectTab(tab); }
selectSettingsTab(tab)    { this.settingsApp.selectTab(tab); }
```

---

## Yapılandırma Sistemi

### Yapılandırma Dosyası

`config/linos-default-config.json` — Masaüstü ortamının tüm varsayılan ayarlarını tanımlar.

### Yapılandırma Bölümleri

```json
{
  "version": "1.0.0",
  "theme":   { "mode", "accentColor", "blurEnabled", ... },
  "panel":   { "mode", "height", "topFloating", "dockWidth", ... },
  "dock":    { "enabled", "position", "size", "pinnedApps", ... },
  "wallpaper": { "current", "mode", "slideshow", ... },
  "launcher":  { "style", "columns", "hotkey", ... },
  "notifications": { "enabled", "timeoutMs", "position", ... }
}
```

### Çalışma Zamanı Durumu

Frontend tarafında kullanıcı tercihleri `localStorage` ile kalıcı hale getirilir:

| Anahtar | Depolanan Bilgi |
| :--- | :--- |
| `linos_state` | Tema, panel modu, dock yapılandırması |
| `linos_launcher_state` | Görünüm modu, simge boyutu, sıralama |
| `linos_installed_store_apps` | Yüklü mağaza uygulamaları |
| `linos_pinned_apps` | Dock'a sabitlenmiş uygulamalar |
| `linos_desktop_shortcuts` | Masaüstü kısayol pozisyonları |

---

## Wayland Oturum Akışı

Gerçek bir Debian sisteminde oturum açıldığında:

```
Giriş Ekranı (GDM / SDDM)
    │
    └── linos-session.desktop seçilir
            │
            └── /usr/bin/linos-session çalışır
                    │
                    ├── Ortam değişkenleri ayarlanır
                    │   (XDG_CURRENT_DESKTOP=LinOS, Wayland, PipeWire...)
                    │
                    ├── PipeWire + WirePlumber başlatılır
                    │
                    ├── main.py --no-browser & (arka planda)
                    │   └── HTTP sunucu + servisler başlatılır
                    │
                    └── exec labwc (Wayland compositor)
                        └── LinOS kabuğu compositor içinde render edilir
```

---

## Paket Mimarisi

LinOS, Debian çoklu paket (multi-binary) mimarisini kullanır:

```
linos-desktop (Meta Paket)
│
├── Depends ──► linos-terminal
├── Depends ──► linos-settings
├── Depends ──► linos-store
├── Depends ──► linos-files
├── Depends ──► linos-sysmon
├── Depends ──► linos-calculator
├── Depends ──► linos-text-editor
├── Depends ──► linos-web-browser
├── Depends ──► linos-driver-manager
│
├── Depends ──► labwc | wayfire | sway
├── Depends ──► pipewire, wireplumber
├── Depends ──► network-manager, bluez, upower
└── Depends ──► fonts-inter | fonts-dejavu
```

### Paket Dosya Yapısı

Her alt paket şu dosyaları içerir:

```
linos-terminal/
├── /usr/bin/linos-terminal                          # Başlatıcı shell scripti
└── /usr/share/applications/linos-terminal.desktop   # XDG menü kaydı
```

`linos-desktop` meta paketi ise çekirdek masaüstü dosyalarını içerir:

```
linos-desktop/
├── /usr/lib/linos/src/          # Python backend + Web UI kaynak kodları
├── /usr/lib/linos/config/       # Yapılandırma dosyaları
├── /usr/share/backgrounds/linos/  # Duvar kağıtları
├── /usr/share/wayland-sessions/ # Oturum .desktop dosyası
└── /usr/bin/linos-session       # Wayland oturum başlatıcı
```

---

## Tasarım Kararları

### Neden Web Tabanlı UI?

- **Hızlı Prototipleme** — HTML/CSS/JS ile görsel geliştirme çok hızlı
- **Tema Esnekliği** — CSS değişkenleri ile anlık tema geçişi
- **Taşınabilirlik** — Tarayıcıda önizleme, Wayland'da WebView olarak çalışma
- **Modülerlik** — Her uygulama bağımsız bir JS dosyası

### Neden Python Backend?

- **Sistem Erişimi** — `subprocess`, `psutil`, `dbus` ile donanım iletişimi
- **Hafiflik** — Standart kütüphane ile minimum bağımlılık
- **Debian Uyumu** — Python 3 her Debian sisteminde mevcut

### Neden Modüler Uygulama Dosyaları?

- **Bakım Kolaylığı** — 4000 satırlık tek dosya yerine odaklanmış modüller
- **Bağımsız Paketleme** — Her uygulama ayrı `.deb` olarak dağıtılabilir
- **Paralel Geliştirme** — Farklı uygulamalar aynı anda geliştirilebilir
- **Yeniden Kullanılabilirlik** — Modüller diğer projelerde kullanılabilir

### Neden Debian?

- **Kararlılık** — Debian Stable uzun vadeli güvenilirlik sunar
- **Paket Ekosistemi** — 60.000+ paket ile geniş yazılım desteği
- **Topluluk** — Büyük ve aktif geliştirici topluluğu
- **Standartlar** — dpkg/apt ile standart paket yönetimi
