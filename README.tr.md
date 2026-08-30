<div align="center">

# 🔺 LinOS Linux

**Debian Tabanlı Modern & Akrilik Masaüstü İşletim Sistemi**

[![Debian](https://img.shields.io/badge/Taban-Debian%2012%20Bookworm%20%2F%2013%20Trixie-A81D33?logo=debian&logoColor=white)](#)
[![Display](https://img.shields.io/badge/Görüntü%20Sunucusu-Wayland%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](#)
[![Python](https://img.shields.io/badge/Arayüz%20ve%20Servisler-PySide6%20%2F%20Qt6-3776AB?logo=python&logoColor=white)](#)
[![License](https://img.shields.io/badge/Lisans-GPL--3.0-blue)](#lisans)
[![Version](https://img.shields.io/badge/Sürüm-1.0.0.202609-brightgreen)](#)

<br>

*LinOS, Debian GNU/Linux üzerine inşa edilmiş, yerel PySide6/Qt6 mimarisine sahip, akrilik cam estetiği ve donanım hızlandırmalı Wayland/X11 pencereleri ile donatılmış yeni nesil bir masaüstü ortamıdır.*

[🇬🇧 English](README.md)

</div>

---

## ✨ Öne Çıkan Özellikler

- 🖥️ **Yerel PySide6 Masaüstü Kabuğu** — Donanım hızlandırmalı, akrilik buzlu cam estetiğine sahip hafif ve akıcı masaüstü ortamı (`linos-shell`).
- 🪟 **Entegre Pencere Yöneticisi (`LinOSWindowManager`)** — Kabuk içine gömülü, dinamik Z-Order odaklanma, çift/tek panel desteği ve pürüzsüz pencere animasyonları.
- 🎨 **Dinamik Karanlık & Aydınlık Tema** — Canlı renk tokenleri ile tek tıkla anında temasal geçiş.
- 🛍️ **LinOS Mağaza (`linos-store`)** — Keşfet vitrini, 7 kategori, arama, uygulama detay sayfası ve asenkron APT işlem kuyruğu.
- 📁 **LinOS Dosyalar (`linos-files`)** — Hızlı dizin tarayıcı, Yerler kenar çubuğu, kırıntı (breadcrumb) çubuğu, ızgara/liste görünümleri ve MIME entegrasyonu.
- 💻 **LinOS Terminal (`linos-terminal`)** — ANSI VT100 ayrıştırıcı, çoklu sekmeler, bölünmüş pencereler ve 8 dahili renk teması.
- ⚙️ **LinOS Ayarlar (`linos-settings`)** — 11 kategorili sistem kontrol merkezi (Duvar kağıdı, ekran çözünürlüğü, ses, ağ, bluetooth, güç, dil vb.).
- 🚀 **Fedora / Deepin Tarzı Birleşik GRUB2 Teması** — 9-slice akrilik cam kart, dairesel rozet ikonlar ve yüksekliği artırılmış seçim hapı ile hem BIOS hem UEFI açılışı.
- 🔊 **Modern Donanım Servisleri** — PipeWire ses kontrolü, NetworkManager, UPower pil durumu, BlueZ ve D-Bus entegrasyonları.

---

## 📁 Proje Dizin Yapısı

```
LinOS_Linux/
├── src/                          # Kaynak kodlar (Yerel PySide6 / Python 3)
│   ├── linos_shell/              # Ana masaüstü kabuğu ve pencere yöneticisi
│   │   ├── main.py               # Kabuk başlatıcı ve pencere orkestrasyonu
│   │   ├── widgets.py            # Panel, dock, bildirim merkezi, sistem tepsisi
│   │   ├── bridge.py             # D-Bus / Servis iletişim köprüsü
│   │   ├── theme.py              # Akrilik cam ve tema token yöneticisi
│   │   ├── core/                 # Çekirdek servisler ve pencere yöneticisi
│   │   │   ├── window_manager.py # LinOSWindowManager (pencere yönetimi)
│   │   │   ├── config.py         # JSON yapılandırma yöneticisi
│   │   │   └── event_bus.py      # Olay dağıtım yolu (EventBus)
│   │   └── services/             # Sistem donanım servisleri (Audio, Network, Power…)
│   ├── linos_settings/           # Sistem Ayarları ve Kontrol Merkezi
│   ├── linos_terminal/           # Tabbed / Multi-Pane Terminal Emülatörü
│   ├── linos_files/              # Dosya Yöneticisi
│   └── linos_store/              # Yazılım Mağazası ve Paket Yöneticisi
├── config/                       # Yapılandırma ve masaüstü şablonları
│   ├── grub/                     # GRUB2 teması ve kurulum betikleri
│   ├── bootloaders/              # Live ISO GRUB2 yapılandırmaları (grub-efi & grub-pc)
│   ├── system/                   # /etc/os-release, lsb-release, issue, hostname
│   ├── bin/                      # Komut satırı başlatıcıları
│   ├── wayland/                  # labwc / Wayfire oturum başlatıcıları
│   └── xdg/                      # XDG .desktop menü kayıtları
├── scripts/                      # Derleme ve otomasyon betikleri
│   ├── build_deb.py              # 5 modüler Debian (.deb) paket derleyicisi
│   ├── generate_grub_theme.py    # GRUB teması, bootloader ve sistem kimliği üreticisi
│   ├── run_qemu.sh               # QEMU Live ISO test başlatıcı (Linux/WSL2)
│   └── run_qemu.ps1              # QEMU Live ISO test başlatıcı (Windows)
├── build-iso/                    # Boot edilebilir Debian Live ISO inşa ortamı
│   ├── build.sh                  # Live ISO derleme betiği (--bootloader "grub-pc,grub-efi")
│   └── package-list.chroot       # ISO taban paket listesi
├── wallpapers/                   # Dahili yüksek çözünürlüklü duvar kağıtları
├── tests/                        # Kapsamlı birim test paketi (46 test)
├── Makefile                      # Görev çalıştırıcı
└── docs/                         # Detaylı proje dökümantasyonu
```

---

## 🚀 Hızlı Başlangıç

### Gereksinimler

- Python 3.10+
- PySide6 (Qt 6.4+)
- Debian 12 (Bookworm) / Debian 13 (Trixie) (gerçek kurulum için)

### Geliştirme Ortamında Masaüstünü Başlatma

```bash
# Depoyu klonlayın
git clone https://github.com/onurkolofficial/LinOS_Linux.git
cd LinOS_Linux

# Masaüstü kabuğunu önizleme modunda çalıştırın
make preview
# veya:
python3 src/linos_shell/main.py
```

### Debian (.deb) Paketlerini Derleme

```bash
# 5 modüler paketi derleyin:
make deb
# veya:
python3 scripts/build_deb.py
```

Derlenen paketler `dist/` klasörüne kaydedilir:
* `linos-desktop_1.0.0.202609-1_all.deb`
* `linos-settings_1.0.0.202609-1_all.deb`
* `linos-terminal_1.0.0.202609-1_all.deb`
* `linos-files_1.0.0.202609-1_all.deb`
* `linos-store_1.0.0.202609-1_all.deb`

### Test Paketini Çalıştırma

```bash
# 46 birim testini çalıştırın:
make test
# veya:
python3 -m unittest discover -s tests -v
```

### Live ISO Oluşturma ve Test

```bash
# 1. ISO İmajını Derleyin (Root yetkisi gerektirir)
make iso
# veya:
cd build-iso && sudo ./build.sh

# 2. QEMU veya VirtualBox ile Test Edin
make qemu        # Legacy BIOS Modu
make qemu-uefi   # UEFI Modu (Önerilen)
```

---

## 📚 Dökümantasyon

| Belge | İçerik |
| :--- | :--- |
| [docs/ARCHITECTURE.tr.md](docs/ARCHITECTURE.tr.md) | Mimari tasarım, pencere yöneticisi, modüller ve veri akışı |
| [docs/BUILD.tr.md](docs/BUILD.tr.md) | Derleme adımları, Debian paketleme ve Live ISO inşa süreci |
| [docs/TESTING.tr.md](docs/TESTING.tr.md) | Test mimarisi, birim testleri ve donanım doğrulama |

---

## 📄 Lisans

Bu proje [GPL-3.0 Lisansı](LICENSE) altında lisanslanmıştır.

<div align="center">

**LinOS Linux** — *Debian'ın gücü, modern tasarımın zarafeti.*

Geliştirici: [Onur Kol](https://github.com/onurkolofficial)

</div>
