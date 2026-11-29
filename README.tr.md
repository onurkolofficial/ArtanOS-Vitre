<div align="center">

# <img src="artan-icon.png" width=24 height=24> Artan OS

**Debian Tabanlı Modern ve Buzlu Cam (Akrilik) Masaüstü İşletim Sistemi**

[![Base](https://img.shields.io/badge/Base-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](https://www.debian.org)
[![Desktop](https://img.shields.io/badge/Masa%C3%BCst%C3%BC-Vitre%20DE%20(PySide6%2FQt6)-38bdf8?logo=qt&logoColor=white)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Display Server](https://img.shields.io/badge/G%C3%B6r%C3%BCnt%C3%BC%20Sunucusu-Wayland%20(Arvit)%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](https://wayland.freedesktop.org)
[![UI Toolkit](https://img.shields.io/badge/Aray%C3%BCz-Vitre%20UI%20Core-0ea5e9)](src/vitre_ui/)
[![License](https://img.shields.io/badge/Lisans-GPL--3.0-blue)](LICENSE)
[![Version](https://img.shields.io/badge/S%C3%BCr%C3%BCm-1.0.0.202611-brightgreen)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Tests](https://img.shields.io/badge/Testler-%25100%20Ba%C5%9Far%C4%B1l%C4%B1-success)](tests/)

<br>

*Artan OS; Debian GNU/Linux üzerine inşa edilmiş, saf yerel PySide6/Qt6 mimarisine sahip **Vitre DE** masaüstü ortamını, buzlu cam akrilik estetiğini, donanım hızlandırmalı **Arvit Wayland** bileştiricisini, modüler **Vitre UI** bileşen araç setini, standart **VitreApplication** yaşam döngüsü omurgasını, Plymouth açılış animasyonunu ve birleşik GRUB2 önyükleyicisini içeren modern bir masaüstü işletim sistemidir.*

[🇬🇧 English](README.md) • [🖥️ Sistem Gereksinimleri](docs/SYSTEM_REQUIREMENTS.tr.md) • [🏗️ Mimari Kılavuzu](docs/development/ARCHITECTURE.tr.md) • [🔄 Yaşam Döngüsü Kılavuzu](docs/development/APPLICATION_LIFECYCLE.tr.md) • [💻 CLI & Komutlar](docs/development/CLI_COMMANDS.tr.md) • [🧩 Bileşen Kataloğu](docs/development/WIDGET_CATALOG.tr.md) • [🌐 Yerelleştirme](docs/development/LOCALIZATION.tr.md) • [📦 Debian Uyumluluğu](docs/Compatibility.tr.md) • [🚀 Geliştiriciye Başlangıç](docs/development/GETTING_STARTED.tr.md) • [📄 Lisanslar](/LICENSE)

</div>

---

## 🤖 Yapay Zeka Bildirimi

> **Bildirim:** Bu projenin geliştirilme ve mimari optimizasyon aşamalarında yapay zeka modelleri kullanılmıştır.

---

## ✨ Temel Özellikler

- 🖥️ **Vitre DE Masaüstü Kabuğu (`vitre-shell`)** — Donanım hızlandırmalı gerçek zamanlı bulanıklık efekti (acrylic blur), buzlu cam estetiği, etkileşimli üst/alt paneller, çalışma alanı yöneticisi ve hızlı ayarlar uçuş panelleri içeren saf yerel PySide6/Qt6 masaüstü ortamı.
- 🏛️ **Vitre UI & Uygulama Mimarisi (`src/vitre_ui`)** — Tüm uygulamalar için birleşik bileşen kütüphanesi (`VitreWindow`, `VitreButton`, `VitreCard`, `VitreDialog` vb.) ve standart yaşam döngüsü omurgası (`VitreApplication`).
- 🔄 **Standart Uygulama Yaşam Döngüsü** — `on_init()`, `on_start()`, `on_pause()`, `on_resume()`, `on_theme_changed()`, `on_locale_changed()`, `on_new_instance()`, `on_save_state()` ve `on_terminate()` kancalarıyla kurumsal seviyede süreç kontrolü.
- 🛡️ **Tekil Oturum & IPC (`SingleInstanceGuard`)** — Yerel etki alanı soketleri (local domain sockets) ile mükerrer açılmaları engeller; komut satırı argümanlarını ve çalışma dizinini anında aktif pencereye iletip pencereyi öne odaklandırır.
- ⚙️ **Kalıcı Ayarlar & Pencere Hafızası** — `AppSettings` ile her uygulamaya özel otomatik JSON yapılandırması ve `WindowStateManager` ile ekran sınırlarına duyarlı pencere boyutu/konumu geri yükleme.
- 🎨 **Vitre Demo & SDK Vitrini (`vitre-demoapp`)** — Vitre UI bileşenlerini interaktif olarak sergileyen ve yaşam döngüsü olaylarını canlı konsolda gösteren örnek referans uygulaması.
- 🚀 **Arvit Wayland Bileştiricisi (`arvit`)** — Donanım imleç tespiti, GPU bulanıklık iş hattı, kare bütçesi zamanlaması, doğrudan tuş işleme ve `arvit.sock` kontrol soketi içeren, Vitre DE için tasarlanmış bağımsız C / wlroots 0.18 görüntü sunucusu.
- 🪟 **Üst Düzey Bağımsız Süreç Modeli** — Her Vitre uygulaması kendi Wayland üst düzey istemci süreci olarak çalışır; yığılma (stacking), odak, çalışma alanları ve animasyon bileştiriciye aittir.
- 📁 **21 Yerel Vitre Uygulaması**:
  - 📁 **Vitre Dosyalar (`vitre-files`)** — Kırıntı (breadcrumb) gezinme çubuğu, kenar çubuğu ve ızgara/liste modları sunan akrilik dosya yöneticisi.
  - 💻 **Vitre Terminal (`vitre-terminal`)** — GPU hızlandırmalı, sekmeli ve çoklu bölmeli gelişmiş terminal emülatörü.
  - ⚙️ **Vitre Ayarlar (`vitre-settings`)** — Ekran, ses, ağ, Bluetooth, güç ve kullanıcı yönetimi sunan 11 kategorili kontrol merkezi.
  - 🛍️ **Vitre Mağaza (`vitre-store`)** — 7 kategorili yazılım kataloğu ve APT paket yönetim arayüzü.
  - 📊 **Vitre Sistem Yöneticisi (`vitre-sysman`)** — Canlı CPU/RAM grafikleri, süreç ve servis denetimi, otomatik başlangıç yöneticisi.
  - 🧮 **Vitre Hesap Makinesi (`vitre-calculator`)** — Standart ve Bilimsel hesaplama motoru, geçmiş şeridi.
  - 📝 **Vitre Not Defteri (`vitre-notepad`)** — Zengin metin biçimlendirmesi ve anlık Markdown canlı önizleyicisi.
  - ⏱️ **Vitre Saat Paketi (`vitre-clock`)** — Dünya Saati, çoklu alarmlar, kronometre ve zamanlayıcı.
  - 📷 **Vitre Kamera (`vitre-camera`)** — Canlı vizör, geri sayımlı fotoğraf çekimi ve video kaydı.
  - ✉️ **Vitre E-Posta (`vitre-mail`)** — Outlook, Gmail, IMAP/SMTP hesaplarını destekleyen 3 panelli e-posta istemcisi.
  - 🖼️ **Vitre Fotoğraflar (`vitre-photos`)** — Alt-piksel pürüzsüz yakınlaştırma, film şeridi ve EXIF görüntüleyici.
  - 🎬 **Vitre Videolar (`vitre-videos`)** — Donanım hızlandırmalı video oynatımı ve altyazı desteği.
  - 🖲️ **Vitre Sürücü Yöneticisi (`vitre-drivers`)** — GPU ve donanım sürücü kurucusu, canlı telemetri paneli.
  - 🎥 **Vitre Ekran Kaydedici (`vitre-screcorder`)** — Üst HUD kontrol çubuğu ile ekran video ve resim yakalama.
  - 💾 **Vitre Disk Yöneticisi (`vitre-diskman`)** — Disk bölümleme, ext4/NTFS/FAT32 formatlama ve USB kalıbı yazma.
  - 📦 **Vitre Arşiv Yöneticisi (`vitre-archive`)** — ZIP, TAR, 7Z, RAR, ISO destekli şifreli arşiv yöneticisi.
  - 📥 **Vitre Paket Yükleyici (`vitre-debinstaller`)** — Yerel Debian (.deb) paket denetleyicisi ve kurucusu.
  - 🧭 **Vitre Hızlı Başlangıç (`vitre-quickstart`)** — Etkileşimli masaüstü turu ve sistem yardım merkezi.
  - 🔍 **Vitre Demo & SDK (`vitre-demoapp`)** — Canlı yaşam döngüsü teşhis monitörü ve UI vitrini.
- 🌐 **36 Dilli Yerelleştirme Motoru (`vitre-locales`)** — GNU gettext binary katalogları ve anlık çalışma zamanı çeviri değişimi.
- 🔒 **Vitre Karşılayıcı & Kilit Ekranı (`vitre-greeter`, `vitre-lock`)** — PAM kimlik doğrulama entegrasyonu sunan akrilik giriş/kilit ekranı.
- 💫 **Plymouth Açılış Animasyonu & Birleşik GRUB2** — Nefes alan ışıltılı elmas logosu ve yarı saydam GRUB önyükleme teması.
- 🔊 **Modern Donanım Mimarisi** — PipeWire ses, NetworkManager, UPower pil izleme ve BlueZ entegrasyonu.

---

## 🖥️ Sistem Gereksinimleri

Artan OS şu anda **64-bit x86 (`amd64` / `x86_64`)** sistemleri hedefler.

| Bileşen | En Düşük | Önerilen |
| :--- | :--- | :--- |
| **İşlemci** | 64-bit x86 işlemci, 2 mantıksal çekirdek | 2.0 GHz+ çift çekirdek (ağır kullanım için dört çekirdek) |
| **RAM** | 2 GB (canlı oturum / hafif kullanım) | 4 GB (geliştirme veya çok uygulama için 8 GB) |
| **Depolama** | 8 GB boş disk alanı | 20 GB+ SSD (Btrfs anlık görüntüleriyle 40 GB+) |
| **Grafik** | Mesa destekli GPU, GLES2/EGL/DRM-KMS (llvmpipe geri dönüşü) | Mesa destekli Intel/AMD GPU (donanımsal GLES2) |
| **Ekran** | 1280 × 720 | 1920 × 1080 veya üzeri |
| **Ürün yazılımı** | UEFI (Secure Boot kapalı) veya Legacy BIOS | UEFI |

Canlı ISO yaklaşık 1.6 GB'dır ve **4 GB USB bellek** gerektirir (8 GB USB 3.0 önerilir). Uygun GPU sürücüsü yoksa Mesa **llvmpipe** yazılım işleme modu masaüstünü yine de başlatabilir; ancak akrilik bulanıklık ve animasyonlar devre dışı kalır veya ciddi şekilde yavaşlar.

RAM, depolama, GPU, sanal makineler ve donanım kontrolü hakkında ayrıntılar için tam kılavuza bakın: **[Sistem Gereksinimleri](docs/SYSTEM_REQUIREMENTS.tr.md)**.

---

## 📁 Proje Dizin Yapısı

```
ArtanOS-Vitre/
├── arvit/                        # Arvit Wayland Bileştiricisi (C / wlroots 0.18 / Meson)
├── src/                          # Yerel PySide6 (Qt6) Python kaynak kodları (21 paket)
│   ├── vitre_ui/                 # Vitre UI Birleşik Bileşen Kütüphanesi ve VitreApplication
│   ├── vitre_demoapp/            # Vitre Demo & SDK Showcase Referans Uygulaması
│   ├── vitre_shell/              # Vitre DE Masaüstü Kabuğu ve bileştirici köprüsü
│   ├── vitre_settings/           # Vitre Ayarlar Kontrol Merkezi
│   ├── vitre_terminal/           # Vitre Terminal (sekmeli ve çoklu bölmeli)
│   ├── vitre_files/              # Vitre Dosyalar (yerel dosya yöneticisi)
│   ├── vitre_store/              # Vitre Mağaza (yazılım merkezi ve paket yöneticisi)
│   ├── vitre_sysman/             # Vitre Sistem Yöneticisi (görev ve kaynak izleyici)
│   ├── vitre_calculator/         # Vitre Hesap Makinesi (Standart ve Bilimsel)
│   ├── vitre_notepad/            # Vitre Not Defteri ve Markdown Önizleyici
│   ├── vitre_clock/              # Vitre Saat Paketi (Dünya, Alarm, Kronometre, Zamanlayıcı)
│   ├── vitre_camera/             # Vitre Kamera ve Video Kaydı
│   ├── vitre_mail/               # Vitre E-Posta İstemcisi
│   ├── vitre_photos/             # Vitre Fotoğraflar Görüntüleyici ve Düzenleyici
│   ├── vitre_videos/             # Vitre Videolar Medya Oynatıcısı
│   ├── vitre_drivers/            # Vitre Sürücü Yöneticisi ve GPU Denetim Merkezi
│   ├── vitre_screcorder/         # Vitre Ekran Kaydedici ve Yakalama Aracı
│   ├── vitre_diskman/            # Vitre Disk Yöneticisi ve Bölümleme Aracı
│   ├── vitre_archive/            # Vitre Arşiv Yöneticisi (ZIP, TAR, 7Z, RAR, ISO)
│   ├── vitre_debinstaller/       # Vitre Paket Yükleyici (.deb)
│   ├── vitre_quickstart/         # Vitre Hızlı Başlangıç & Sistem Rehberi
│   └── vitre_locales/            # 36 Dilli Yerelleştirme Katalogları
├── config/                       # Sistem yapılandırmaları (GRUB, Plymouth, XDG, Wayland)
├── scripts/                      # Derleme, test ve Debian paketleme (.deb) betikleri
├── build-iso/                    # Önyüklenebilir Debian Live ISO derleme ortamı
├── docs/                         # Dokümantasyon merkezi
│   └── development/              # Geliştirici Kılavuzları (Mimari, Yaşam Döngüsü, Bileşenler)
├── tests/                        # Otomatik birim ve entegrasyon testleri (%100 Başarılı)
├── Makefile                      # Evrensel görev yürütücüsü
└── wallpapers/                   # Artan Koyu & Aydınlık HD duvar kağıdı koleksiyonu
```

---

## 🚀 Hızlı Başlangıç

### Gereksinimler

- **Python**: 3.10+
- **PySide6**: 6.4+ (Qt 6)
- **Hedef Dağıtım**: Debian 13 (Trixie), Debian 12 (Bookworm) veya modern herhangi bir Linux
- **Çapraz Platform**: Geliştirme Linux, Windows veya macOS üzerinde doğrudan yapılabilir

### Vitre Demo Uygulamasını Çalıştırma

Vitre UI mimarisini ve canlı yaşam döngüsü konsolunu incelemek için:

```bash
# Depoyu klonlayın
git clone https://github.com/onurkolofficial/ArtanOS-Vitre.git
cd ArtanOS-Vitre

# Vitre Demo & SDK Showcase uygulamasını başlatın
python3 src/vitre_demoapp/main.py

# Komut satırı argümanları ile test
python3 src/vitre_demoapp/main.py --theme light --locale tr
```

### Masaüstü Kabuğunu Başlatma

```bash
# Vitre Masaüstü kabuğunu önizleme modunda çalıştırın:
make preview
# veya:
python3 src/vitre_shell/main.py
```

### Uygulamaları Bağımsız Çalıştırma

```bash
python3 src/vitre_files/main.py        # Dosya Yöneticisi
python3 src/vitre_terminal/main.py     # Terminal
python3 src/vitre_calculator/main.py   # Hesap Makinesi
python3 src/vitre_notepad/main.py      # Not Defteri
python3 src/vitre_settings/main.py     # Ayarlar
```

### Otomatik Testleri Çalıştırma

```bash
# Yaşam döngüsü test paketi
python3 -m unittest tests/test_vitre_app_lifecycle.py

# Vitre UI çekirdek test paketi
python3 -m unittest tests/test_vitre_ui_core.py

# Tüm test paketini çalıştırın
make test
```

### Debian (.deb) Paketlerini Derleme

```bash
# 21 modüler Debian paketini dist/ dizinine derleyin:
make deb
# veya:
python3 scripts/build_deb.py
```

---

## 📚 Dokümantasyon

| Doküman | Açıklama |
| :--- | :--- |
| [🏗️ Geliştirici Mimarisi](docs/development/ARCHITECTURE.tr.md) | Vitre DE, Arvit bileştiricisi, süreç modeli ve VitreApplication mimarisi |
| [🔄 Yaşam Döngüsü Rehberi](docs/development/APPLICATION_LIFECYCLE.tr.md) | Durum makinesi, olay kancaları (`on_init`, `on_start`, vb.), tekil oturum ve ayar saklama |
| [💻 CLI & Komutlar](docs/development/CLI_COMMANDS.tr.md) | Komut satırı argümanları, özel bayraklar, başsız (headless) komutlar ve argüman işleme |
| [🧩 Bileşen Kataloğu](docs/development/WIDGET_CATALOG.tr.md) | Vitre UI akrilik bileşenleri (Pencereler, Butonlar, Kartlar, Input'lar, Dialog'lar) |
| [🌐 Yerelleştirme ve Çok Dillilik](docs/development/LOCALIZATION.tr.md) | Modüler `locales/` klasörü, gettext `_()`, dinamik `retranslate_ui()` ve dil testleri |
| [📦 Debian & Paket Uyumluluğu](docs/Compatibility.tr.md) | Wayland/Xwayland, Debian (.deb) paketleri, GTK/Qt/Electron uygulamaları uyumluluk mimarisi |
| [🖥️ Sistem Gereksinimleri](docs/SYSTEM_REQUIREMENTS.tr.md) | En düşük ve önerilen CPU, RAM, depolama, GPU, ekran ve sanal makine gereksinimleri |
| [🚀 Hızlı Başlangıç Rehberi](docs/development/GETTING_STARTED.tr.md) | İlk yerel Artan OS uygulamanızı adım adım geliştirme rehberi |
| [📄 Lisans Envanteri](LICENSE) | GPL-3.0 lisans bildirimleri |

---

## 🤝 Katkıda Bulunma

1. Bu depoyu çatallayın (Fork)
2. Yeni bir özellik dalı oluşturun (`git checkout -b feature/harika-ozellik`)
3. Değişikliklerinizi işleyin (`git commit -m 'Harika özellik eklendi'`)
4. Dalınızı uzak depoya gönderin (`git push origin feature/harika-ozellik`)
5. Bir Çekme İsteği (Pull Request) açın

---

## 📄 Lisans

Bu proje [GPL-3.0 Lisansı](LICENSE) kapsamında lisanslanmıştır.

---

<div align="center">

**Artan OS** • **Vitre DE** — *Debian'ın gücü, akrilik cam tasarımın zarafeti.*

Geliştirici: [Onur Kol](https://github.com/onurkolofficial)

</div>
