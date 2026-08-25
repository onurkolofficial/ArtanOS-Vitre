<div align="center">

# 🔺 LinOS Linux

**Debian Tabanlı Modern Masaüstü İşletim Sistemi**

[![Debian](https://img.shields.io/badge/Taban-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](#)
[![Wayland](https://img.shields.io/badge/Görüntü%20Sunucusu-Wayland-ffbc00?logo=wayland&logoColor=white)](#)
[![Python](https://img.shields.io/badge/Backend-Python%203-3776AB?logo=python&logoColor=white)](#)
[![License](https://img.shields.io/badge/Lisans-GPL--3.0-blue)](#lisans)
[![Version](https://img.shields.io/badge/Sürüm-1.0.0-brightgreen)](#)

<br>

*LinOS, Debian GNU/Linux üzerine inşa edilmiş, Wayland protokolü tabanlı, modüler ve hafif bir masaüstü ortamıdır. Kullanıcı dostu modern arayüzü, bağımsız uygulama paketleri ve PipeWire ses altyapısı ile eksiksiz bir masaüstü deneyimi sunar.*

[🇬🇧 English](README.md)

</div>

---

## ✨ Özellikler

- 🖥️ **Wayland-Native Masaüstü** — labwc / Wayfire compositor üzerinde çalışan özel kabuk
- 🎨 **Karanlık & Aydınlık Tema** — Anlık geçişli saf koyu ve saf açık tema desteği
- 🔲 **Modüler Panel Sistemi** — Tek alt çubuk veya üst-alt çift çubuk yapılandırması
- 📦 **LinOS Mağaza** — APT ve Flatpak tabanlı uygulama keşif ve güncelleme merkezi
- ⚙️ **Kontrol Merkezi** — Duvar kağıdı, panel, ekran, ses ve ağ ayarları tek yerden
- 💻 **Web Terminal** — Entegre terminal emülatörü, komut geçmişi ve pano desteği
- 📁 **Dosya Yöneticisi** — Hızlı dizin navigasyonu ve masaüstü kısayol entegrasyonu
- 📊 **Sistem Monitörü** — Gerçek zamanlı CPU, RAM, NVMe ve süreç izleme
- 🔊 **PipeWire Ses** — Düşük gecikmeli, modern ses alt sistemi
- 🌐 **NetworkManager** — Wi-Fi, Ethernet ve Bluetooth bağlantı yönetimi
- 🖼️ **Dinamik Duvar Kağıdı** — 7 adet önceden yüklenmiş HD duvar kağıdı

---

## 📁 Proje Yapısı

```
LinOS_Linux/
├── src/                          # Kaynak kod
│   ├── linos_shell/              # Ana masaüstü kabuğu
│   │   ├── main.py               # Uygulama başlatıcı ve HTTP sunucu
│   │   ├── core/                 # Çekirdek modüller
│   │   │   ├── config.py         # Yapılandırma yöneticisi
│   │   │   └── event_bus.py      # Olay yolu (pub/sub)
│   │   ├── services/             # Sistem servisleri (Python)
│   │   │   ├── audio.py          # PipeWire ses kontrolü
│   │   │   ├── network.py        # Ağ bağlantı yöneticisi
│   │   │   ├── battery.py        # Pil durumu izleme
│   │   │   ├── bluetooth.py      # Bluetooth cihaz yönetimi
│   │   │   ├── brightness.py     # Ekran parlaklığı
│   │   │   ├── notifications.py  # Bildirim sistemi
│   │   │   ├── apps_manager.py   # .desktop uygulama indeksleyici
│   │   │   ├── wallpaper_service.py  # Duvar kağıdı servisi
│   │   │   ├── package_manager.py    # APT paket yöneticisi
│   │   │   ├── system_info.py    # Sistem bilgisi
│   │   │   └── session.py        # Oturum yönetimi
│   │   └── ui/                   # Kullanıcı arayüzü (Web)
│   │       ├── index.html        # Ana HTML iskeleti
│   │       ├── css/
│   │       │   ├── style.css     # Çekirdek masaüstü stilleri
│   │       │   └── apps/         # Modüler uygulama stilleri
│   │       │       ├── terminal.css
│   │       │       ├── store.css
│   │       │       ├── settings.css
│   │       │       ├── files.css
│   │       │       ├── calculator.css
│   │       │       ├── drivermanager.css
│   │       │       ├── files.css
│   │       │       ├── settings.css
│   │       │       ├── store.css
│   │       │       ├── sysmon.css
│   │       │       ├── terminal.css
│   │       │       ├── texteditor.css
│   │       │       └── webbrowser.css
│   │       └── js/
│   │           ├── app.js        # LinOSShell orkestrasyon motoru
│   │           └── apps/         # Modüler uygulama JavaScript'leri
│   │               ├── calculator.js     # LinOSCalculator sınıfı
│   │               ├── drivermanager.js  # LinOSDriverManager sınıfı
│   │               ├── files.js          # LinOSFiles sınıfı
│   │               ├── settings.js       # LinOSSettings sınıfı
│   │               ├── store.js          # LinOSStore sınıfı
│   │               ├── sysmon.js         # LinOSSysMon sınıfı
│   │               ├── terminal.js       # LinOSTerminal sınıfı
│   │               ├── texteditor.js     # LinOSTextEditor sınıfı
│   │               └── webbrowser.js     # LinOSWebBrowser sınıfı
│   └── linos_settings/           # Bağımsız ayarlar uygulaması
│       └── main.py
├── config/                       # Yapılandırma dosyaları
│   ├── linos-default-config.json # Varsayılan masaüstü ayarları
│   ├── bin/                      # Uygulama çalıştırıcı komutları
│   ├── wayland/                  # Wayland oturum başlatıcı
│   └── xdg/                     # XDG .desktop menü kayıtları
├── debian/                       # Debian paketleme tanımları
│   ├── control                   # Çoklu paket tanımları
│   ├── linos-calculator.install
│   ├── linos-desktop.install
│   ├── linos-driver-manager.install
│   ├── linos-files.install
│   ├── linos-settings.install
│   ├── linos-store.install
│   ├── linos-sysmon.install
│   ├── linos-terminal.install
│   ├── linos-text-editor.install
│   └── linos-web-browser.install
├── scripts/                      # Derleme ve yardımcı betikler
│   ├── build_deb.py              # Çoklu .deb paket derleyici (10 paket)
│   ├── run_qemu.sh               # QEMU Live ISO test başlatıcı (Linux/WSL2)
│   ├── run_qemu.ps1              # QEMU Live ISO test başlatıcı (Windows)
│   └── preview.js                # Yerel Node.js önizleme sunucusu
├── build-iso/                    # Live ISO oluşturma
│   ├── build.sh                  # Debian Live ISO derleme betiği
│   └── package-list.chroot       # ISO paket listesi
├── wallpapers/                   # HD duvar kağıtları koleksiyonu
├── tests/                        # Birim testleri
│   ├── test_services.py          # Shell servis testleri
│   └── test_build.py             # Paket derleme ve bütünlük testleri
├── Makefile                      # Birleşik görev çalıştırıcı (Linux/WSL)
└── docs/                         # Proje dökümantasyonu
    ├── BUILD.md                  # Derleme ve paketleme rehberi
    ├── TESTING.md                # Test stratejisi ve rehberi
    └── ARCHITECTURE.md           # Mimari tasarım belgesi
```

---

## 🚀 Hızlı Başlangıç

### Gereksinimler

- Python 3.10+
- Modern bir web tarayıcısı (geliştirme/önizleme için)
- Debian 12+ (gerçek masaüstü kurulumu için)

### Geliştirme Ortamında Çalıştırma

```bash
# Depoyu klonlayın
git clone https://github.com/onurkolofficial/LinOS_Linux.git
cd LinOS_Linux

# Masaüstü ortamını canlı önizleme modunda başlatın
npm start
# veya Python ile:
python3 src/linos_shell/main.py --preview

# Veya belirli bir port ile
python3 src/linos_shell/main.py --port 3000
```

Tarayıcı otomatik olarak açılacak ve LinOS masaüstü ortamını göreceksiniz.

### Debian Paketlerini Derleme ve Doğrulama

```bash
# Tüm 10 paketi derleyin
python3 scripts/build_deb.py        # veya: make deb / npm run build:deb

# Tüm testleri çalıştırın (servisler + paket derleme bütünlüğü)
python3 -m unittest discover -s tests -v   # veya: make test / npm test
```

Derlenmiş `.deb` paketleri `dist/` dizinine yazılır. Windows ve Linux derleme adımları için [docs/BUILD.md](docs/BUILD.md) belgesine bakınız.

### Live ISO Oluşturma ve QEMU ile Test

```bash
# 1. ISO'yu derleyin (WSL / Linux)
make iso                 # veya: cd build-iso && sudo ./build.sh

# 2. QEMU ile test edin (Linux/WSL2)
make qemu                # seçenekler: make qemu-uefi, make qemu-disk
# veya doğrudan:
./scripts/run_qemu.sh [--uefi] [--disk] [--ram 8192] [--cores 6]

# Windows PowerShell üzerinden:
.\scripts\run_qemu.ps1 [-Uefi] [-CreateDisk] [-RamMB 8192] [-Cores 6]
```

Oluşturulan ISO dosyası `build-iso/output/LinOS-1.0-amd64.iso` dizininde yer alır.

---

## 📦 Debian Paketleri

LinOS, modüler bir paket yapısına sahiptir. Her uygulama bağımsız olarak kurulabilir:

| Paket | Açıklama |
| :--- | :--- |
| `linos-desktop` | Çekirdek masaüstü kabuğu, panel, dock ve Wayland oturumu (meta paket) |
| `linos-terminal` | Entegre web terminal emülatörü |
| `linos-settings` | Sistem kontrol merkezi ve ayarlar uygulaması |
| `linos-store` | Yazılım merkezi, paket yöneticisi ve güncelleme yöneticisi |
| `linos-files` | Dosya yöneticisi |
| `linos-sysmon` | Sistem kaynak ve süreç monitörü |
| `linos-calculator` | Modern hesap makinesi |
| `linos-text-editor` | Kod ve metin düzenleyici |
| `linos-web-browser` | Hafif web tarayıcısı |
| `linos-driver-manager` | Sürücü ve donanım yöneticisi |

```bash
# Tüm LinOS paketlerini yükleyin
sudo dpkg -i dist/linos-desktop_1.0.0-1_all.deb

# Veya tek bir uygulamayı yükleyin
sudo dpkg -i dist/linos-terminal_1.0.0-1_all.deb
```

---

## 📚 Dökümantasyon

| Belge | İçerik |
| :--- | :--- |
| [docs/BUILD.md](docs/BUILD.md) | Derleme ortamı, .deb paketleme ve Live ISO oluşturma |
| [docs/TESTING.md](docs/TESTING.md) | Test stratejisi, birim testleri ve manuel doğrulama |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Mimari tasarım, katmanlar, modüller ve veri akışı |

---

## 🛠️ Teknoloji Yığını

| Katman | Teknoloji |
| :--- | :--- |
| **İşletim Sistemi Tabanı** | Debian 12 (Bookworm) / Debian 13 (Trixie) |
| **Görüntü Sunucusu** | Wayland (labwc / Wayfire compositor) |
| **Masaüstü Kabuğu** | HTML5 + CSS3 + JavaScript (özel modüler mimari) |
| **Sistem Servisleri** | Python 3 (config, event bus, audio, network, battery…) |
| **Ses Alt Sistemi** | PipeWire + WirePlumber |
| **Ağ Yönetimi** | NetworkManager + wpasupplicant |
| **Paket Yönetimi** | APT + Flatpak |
| **Yazı Tipleri** | Inter, JetBrains Mono |

---

## 🤝 Katkıda Bulunma

1. Bu depoyu forklayın
2. Yeni bir dal oluşturun (`git checkout -b ozellik/yeni-ozellik`)
3. Değişikliklerinizi commit edin (`git commit -m 'Yeni özellik eklendi'`)
4. Dalınızı push edin (`git push origin ozellik/yeni-ozellik`)
5. Bir Pull Request açın

---

## 📄 Lisans

Bu proje [GPL-3.0 Lisansı](LICENSE) altında lisanslanmıştır.

---

<div align="center">

**LinOS Linux** — *Debian'ın gücü, modern tasarımın zarafeti.*

Geliştirici: [Onur Kol](https://github.com/onurkolofficial)

</div>
