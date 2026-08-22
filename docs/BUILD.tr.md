# 🔨 LinOS Derleme ve Paketleme Rehberi

Bu belge, LinOS masaüstü ortamının Debian `.deb` paketlerinin derlenmesi ve Live ISO imajının oluşturulması adımlarını kapsar.

[🇬🇧 English version](BUILD.md)

---

## İçindekiler

- [Gereksinimler](#gereksinimler)
- [Geliştirme Ortamında Çalıştırma](#geliştirme-ortamında-çalıştırma)
- [Debian Paketleri Derleme](#debian-paketleri-derleme)
- [Live ISO Oluşturma](#live-iso-oluşturma)
- [Sürüm Güncelleme](#sürüm-güncelleme)

---

## Gereksinimler

### Geliştirme ve Önizleme

| Bileşen | Minimum Sürüm |
| :--- | :--- |
| Python | 3.10+ |
| Web Tarayıcısı | Firefox 115+ / Chromium 120+ |
| İşletim Sistemi | Herhangi (Windows / Linux / macOS) |

### Debian Paketi Derleme

| Bileşen | Minimum Sürüm |
| :--- | :--- |
| Python | 3.10+ |
| İşletim Sistemi | Linux (veya WSL) |
| `ar` (isteğe bağlı) | binutils paketi — yoksa Python fallback kullanılır |

### Live ISO Oluşturma

| Bileşen | Açıklama |
| :--- | :--- |
| İşletim Sistemi | Debian 12+ veya Ubuntu 22.04+ |
| `live-build` | `sudo apt install live-build` |
| `debootstrap` | `sudo apt install debootstrap` |
| `xorriso` | `sudo apt install xorriso` |
| `squashfs-tools` | `sudo apt install squashfs-tools` |
| Root Yetkisi | ISO oluşturma için `sudo` gereklidir |

---

## Geliştirme Ortamında Çalıştırma

LinOS masaüstü ortamı geliştirme sırasında herhangi bir tarayıcıda önizlenebilir:

```bash
# Varsayılan ayarlarla başlat (port 8080, tarayıcı otomatik açılır)
python3 src/linos_shell/main.py

# Belirli bir port ile başlat
python3 src/linos_shell/main.py --port 3000

# Tarayıcı otomatik açılmasın (sadece sunucu çalışsın)
python3 src/linos_shell/main.py --no-browser

# Önizleme modunda başlat
python3 src/linos_shell/main.py --preview
```

Başlatıldıktan sonra tarayıcıda `http://127.0.0.1:8080/src/linos_shell/ui/index.html` adresinden erişilebilir.

### Komut Satırı Parametreleri

| Parametre | Varsayılan | Açıklama |
| :--- | :--- | :--- |
| `--port PORT` | `8080` | HTTP sunucu port numarası |
| `--no-browser` | `false` | Tarayıcı otomatik açılmasını engeller |
| `--preview` | `false` | Önizleme modunda başlatır |

---

## Debian Paketleri Derleme

LinOS çoklu paket mimarisine sahiptir. Tek bir komutla 6 bağımsız `.deb` paketi derlenir.

### Derleme Komutu

```bash
python3 scripts/build_deb.py
```

### Çıktı

Tüm paketler `dist/` klasörüne yazılır:

```
dist/
├── linos-desktop_1.0.0-1_all.deb      # Meta paket (çekirdek masaüstü)
├── linos-terminal_1.0.0-1_all.deb     # Terminal emülatörü
├── linos-settings_1.0.0-1_all.deb     # Kontrol merkezi
├── linos-store_1.0.0-1_all.deb        # Yazılım merkezi
├── linos-files_1.0.0-1_all.deb        # Dosya yöneticisi
└── linos-sysmon_1.0.0-1_all.deb       # Sistem monitörü
```

### Paket Bağımlılık Hiyerarşisi

```
linos-desktop (meta paket)
├── Depends: linos-terminal
├── Depends: linos-settings
├── Depends: linos-store
├── Depends: linos-files
├── Depends: linos-sysmon
├── Depends: labwc | wayfire | sway
├── Depends: pipewire, wireplumber
├── Depends: network-manager, bluez, upower
└── Depends: fonts-inter | fonts-dejavu
```

`linos-desktop` yüklendiğinde tüm alt paketler de otomatik olarak çekilir. Tek bir uygulama da bağımsız olarak yüklenebilir.

### Kurulum

```bash
# Tüm LinOS bileşenlerini kur (meta paket)
sudo dpkg -i dist/linos-desktop_1.0.0-1_all.deb
sudo apt-get install -f    # Bağımlılıkları çöz

# Veya tek bir uygulama
sudo dpkg -i dist/linos-terminal_1.0.0-1_all.deb
```

### Kurulum Yolları

Her paket, dosyalarını aşağıdaki standart Debian dizinlerine yükler:

| Kaynak | Hedef |
| :--- | :--- |
| `src/` , `config/` | `/usr/lib/linos/` |
| `wallpapers/*` | `/usr/share/backgrounds/linos/` |
| `config/bin/linos-*` | `/usr/bin/` |
| `config/xdg/applications/*.desktop` | `/usr/share/applications/` |
| `config/xdg/linos-session.desktop` | `/usr/share/wayland-sessions/` |
| `config/wayland/linos-session` | `/usr/bin/` |

---

## Live ISO Oluşturma

LinOS, `live-build` aracı ile bootable Live ISO imajı oluşturabilir.

### Derleme Adımları

```bash
cd build-iso
sudo ./build.sh
```

Bu işlem:
1. Debian Bookworm minimal `debootstrap` ortamı oluşturur
2. `package-list.chroot` dosyasındaki paketleri yükler
3. LinOS masaüstü kabuğunu, duvar kağıtlarını ve oturum dosyalarını kopyalar
4. `linos` kullanıcısı oluşturur (otomatik giriş yapılır)
5. Hybrit BIOS + UEFI boot desteği ile ISO imajı derler

### Çıktı

```
build-iso/output/LinOS-1.0-amd64.iso
```

### ISO İçeriği

| Bileşen | Açıklama |
| :--- | :--- |
| Linux Kernel 6.x | Debian kararlı çekirdek |
| labwc + Wayfire | Wayland compositor seçenekleri |
| PipeWire | Ses alt sistemi |
| NetworkManager | Ağ yönetimi |
| Firefox ESR | Varsayılan tarayıcı |
| Calamares | Grafik kurulum sihirbazı |
| Nautilus | Varsayılan dosya yöneticisi |
| LinOS Desktop | Özel masaüstü ortamı |

---

## Sürüm Güncelleme

Paket sürümünü güncellemek için `scripts/build_deb.py` dosyasındaki `version` değişkenini değiştirin:

```python
# scripts/build_deb.py içinde
version = "1.0.0-1"   # ← Yeni sürüm numarası buraya
```

`debian/control` dosyasındaki sürüm bilgileri derleme sırasında otomatik olarak `build_deb.py` tarafından kontrol dosyasına yazılır.

`debian/changelog` dosyası da yeni sürüm için güncellenmelidir:

```
linos-desktop (1.0.1-1) bookworm; urgency=medium

  * Yeni özellik açıklaması

 -- LinOS Core Team <dev@linos.org>  Fri, 22 Aug 2026 00:00:00 +0300
```
