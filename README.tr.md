<div align="center">

# <img src="artan-icon.png" width=24 height=24> Artan Linux

**Debian Tabanlı Modern ve Buzlu Cam (Akrilik) Masaüstü İşletim Sistemi**

[![Base](https://img.shields.io/badge/Base-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](https://www.debian.org)
[![Desktop](https://img.shields.io/badge/Masa%C3%BCst%C3%BC-Vitre%20DE%20(PySide6%2FQt6)-38bdf8?logo=qt&logoColor=white)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Display Server](https://img.shields.io/badge/G%C3%B6r%C3%BCnt%C3%BC%20Sunucusu-Wayland%20(Arvit)%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](https://wayland.freedesktop.org)
[![License](https://img.shields.io/badge/Lisans-GPL--3.0-blue)](LICENSE)
[![Version](https://img.shields.io/badge/S%C3%BCr%C3%BCm-1.0.0.202609-brightgreen)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Tests](https://img.shields.io/badge/Testler-108%20Ba%C5%9Far%C4%B1l%C4%B1-success)](tests/)

<br>

*Artan Linux; Debian GNU/Linux üzerine inşa edilmiş, saf yerel PySide6/Qt6 mimarisine sahip **Vitre DE** masaüstü ortamını, buzlu cam akrilik estetiğini, entegre pencere yöneticisini, modüler yerel uygulamaları, Plymouth açılış animasyonunu ve birleşik GRUB2 önyükleyicisini içeren modern bir masaüstü işletim sistemidir.*

[🇬🇧 English](README.md) • [ Lisanslar](docs/LICENSES.md) [🏗️ Mimari Dokümantasyonu](docs/ARCHITECTURE.tr.md) • [🔨 Derleme Kılavuzu](docs/BUILD.tr.md) • [🧪 Test Kılavuzu](docs/TESTING.tr.md) • [🧪 Diller](docs/LANGUAGES.tr.md)

</div>

---

## 🤖 Yapay Zeka Bildirimi

> **Bildirim:** Bu proje geliştirilme aşamasında yapay zeka modelleri kullanılmıştır.

---

## ✨ Temel Özellikler

- 🖥️ **Vitre DE Masaüstü Kabuğu (`vitre-shell`)** — Donanım hızlandırmalı gerçek zamanlı bulanıklık efekti (acrylic blur), buzlu cam estetiği, etkileşimli üst/alt paneller, çalışma alanı yöneticisi ve hızlı ayarlar uçuş panelleri içeren saf yerel PySide6/Qt6 masaüstü ortamı.
- 🪟 **Entegre Pencere Yöneticisi (`VitreWindowManager`)** — Başlık çubukları, akrilik kenarlıklar, gölge katmanları, dinamik Z-sıralaması, dock önizlemeleri, 2D sürükleyerek kaydırma ve çoklu monitör geometrisini yöneten yerel pencere barındırıcısı.
- 🎨 **Dinamik Koyu & Açık Temalar** — Tüm masaüstü bileşenlerine ve bağımsız uygulamalara anında HSL renk belirteci yayan tek tıkla canlı tema değiştirici.
- 🛍️ **Vitre Mağaza (`vitre-store`)** — 7 kategorili yazılım kataloğu, canlı arama dizini, zengin uygulama detay sayfaları ve arka planda çalışan APT paket yöneticisi.
- 📁 **Vitre Dosyalar (`vitre-files`)** — Konumlar kenar çubuğu, kırıntı (breadcrumb) gezinme çubuğu, ızgara/liste görünüm modları ve MIME türü işleyicisi içeren yerel dosya yöneticisi.
- 💻 **Vitre Terminal (`vitre-terminal`)** — ANSI VT100/xterm ayrıştırıcısı, gerçek renk (TrueColor) desteği, 8 dahili tema ve sekmeli/bölünmüş panel düzeni sunan gelişmiş terminal emülatörü.
- ⚙️ **Vitre Ayarlar (`vitre-settings`)** — Ekran çözünürlüğü, PipeWire ses, NetworkManager Wi-Fi/Ethernet, Bluetooth, güç yönetimi, kullanıcı hesapları ve yerelleştirme gibi 11 kategorili sistem kontrol merkezi.
- 🔒 **Vitre Karşılayıcı & Kilit Ekranı (`vitre-greeter`, `vitre-lock`)** — PAM kimlik doğrulama entegrasyonu, çoklu kullanıcı seçici ve Canlı ISO için şifresiz giriş desteği sunan cam estetiğinde giriş/kilit ekranı.
- 💫 **Işıltılı Plymouth Açılış Animasyonu** — Nefes alan ışıltı efektli mavi elmas logosu, 36 kareli vektör döner yükleyici, ilerleme çubuğu ve etkileşimli LUKS şifre ekranı.
- 🚀 **Birleşik GRUB2 Teması** — 9 dilimli yarı saydam akrilik cam kart, yükseltilmiş seçim kapsülü, dairesel vektör ikonlar ve birleşik BIOS/UEFI önyükleme yapılandırması.
- 🔊 **Modern Donanım Entegrasyonu** — PipeWire ses mimarisi, NetworkManager, UPower pil izleme, BlueZ ve D-Bus sistem servisleri.
- ⚡ **Performans Odaklı İş Hattı** — Bölünmüş servis yoklaması (1 sn hafif / 3 sn ağır), önbellekli sistem bilgisi, kapaklı çalışma çözünürlüklü bulanıklık, önbellekli ikon/gürültü çizimi, snapshot farkı ve yazılım-render uyumlu animasyonlar (`scripts/perf_probe.py`).
- 🪟 **Alt+Tab Vitre'nindir** — Arvit bileştirici kısayolları kapalıdır; yerel değiştirici katmanı tuşları her zaman alır.
- 🖥️ **VM Uyumlu Oturum** — Zorunlu çıktı modu yok: bileştirici VirtualBox/QEMU pencere boyutunu otomatik izler (gerekirse `VITRE_FORCE_RESOLUTION` ile sabitlenir).

---

## 📁 Proje Dizin Yapısı

```
ArtanOS-Vitre/
├── src/                          # Yerel PySide6 (Qt6) Python kaynak kodları
│   ├── vitre_shell/              # Vitre DE Masaüstü Kabuğu ve Pencere Yöneticisi
│   │   ├── main.py               # Kabuk giriş noktası ve masaüstü yaşam döngüsü
│   │   ├── widgets.py            # Paneller, dock, durum hapları, kontrol merkezi
│   │   ├── boot_splash.py        # Açılış animasyonu bileşeni
│   │   ├── greeter.py            # Giriş ekranı (VitreGreeter)
│   │   ├── lock_screen.py        # Oturum kilit ekranı
│   │   ├── bridge.py             # Donanım ve servis köprüsü
│   │   ├── theme.py              # Buzlu cam tasarımı ve HSL renk belirteçleri
│   │   ├── qvitre/               # Çekirdek QWidget genişletmeleri ve vektör ikonlar
│   │   ├── core/                 # Pencere yöneticisi, yapılandırma, olay veri yolu
│   │   └── services/             # Ses, Ağ, Pil, Güç, Kimlik Doğrulama servisleri
│   ├── vitre_settings/           # Vitre Ayarlar Kontrol Merkezi
│   ├── vitre_terminal/           # Vitre Terminal (sekmeli ve çoklu bölmeli)
│   ├── vitre_files/              # Vitre Dosyalar (yerel dosya yöneticisi)
│   └── vitre_store/              # Vitre Mağaza (yazılım merkezi ve paket yöneticisi)
│   └── vitre_sysman/             # Vitre Sistem Yöneticisi (görev ve kaynak izleyici)
├── config/                       # Sistem yapılandırmaları ve şablonlar
│   ├── grub/                     # GRUB2 teması ve kurulum betikleri
│   ├── bootloaders/              # Canlı ISO GRUB yapılandırmaları (grub-efi & grub-pc)
│   ├── plymouth/                 # Plymouth açılış teması ve initramfs kancası
│   ├── system/                   # /etc/os-release, lsb-release, issue, hostname
│   ├── bin/                      # Komut satırı sarmalayıcıları
│   ├── wayland/                  # Arvit bileştirici ve Wayfire/sway yapılandırmaları
│   └── xdg/                      # XDG .desktop menü girdileri ve oturum tanımları
├── scripts/                      # Derleme, test ve otomasyon betikleri
│   ├── build_deb.py              # 7 modüler Debian (.deb) paket derleyicisi
│   ├── perf_probe.py             # Performans ölçüm betiği (yoklama/bulanıklık/önbellek kontrolleri)
│   ├── generate_grub_theme.py    # GRUB teması ve önyükleyici oluşturucusu
│   ├── generate_boot_splash.py   # Plymouth açılış animasyonu üreticisi
│   ├── run_qemu.sh               # QEMU canlı test aracı (Linux/WSL2)
│   └── run_qemu.ps1              # QEMU canlı test aracı (Windows PowerShell)
├── build-iso/                    # Önyüklenebilir Debian Live ISO derleme ortamı
│   ├── build.sh                  # Canlı ISO derleme betiği (live-build sarmalayıcısı)
│   └── package-list.chroot       # ISO temel paket bağımlılıkları
├── wallpapers/                   # Seçilmiş HD duvar kağıdı koleksiyonu (Artan Koyu & Açık)
├── tests/                        # 108 adet otomatik birim testi (%100 Başarılı)
├── Makefile                      # Evrensel görev yürütücüsü
└── docs/                         # Kapsamlı proje dokümantasyonu
    ├── ARCHITECTURE.tr.md        # Mimari tasarım dokümanı
    ├── BUILD.tr.md               # Derleme ve Debian paketleme kılavuzu
    └── TESTING.tr.md             # Test stratejisi ve doğrulama kılavuzu
```

---

## 🚀 Hızlı Başlangıç

### Gereksinimler

- **Python**: 3.10+
- **PySide6**: 6.4+ (Qt 6)
- **Hedef İşletim Sistemi**: Debian 12 (Bookworm) / Debian 13 (Trixie) veya herhangi bir modern Linux dağıtımı
- **Geliştirme Ortamı**: Linux, Windows veya macOS üzerinde doğrudan çalışır

### Geliştirme Önizleme Modunda Çalıştırma

```bash
# Depoyu klonlayın
git clone https://github.com/onurkolofficial/ArtanOS-Vitre.git
cd ArtanOS-Vitre

# Vitre Masaüstü kabuğunu başlatın
make preview
# veya doğrudan:
python3 src/vitre_shell/main.py

# Uygulamaları tekil ve bağımsız olarak çalıştırın:
python3 src/vitre_settings/main.py  # Vitre Ayarlar
python3 src/vitre_terminal/main.py  # Vitre Terminal
python3 src/vitre_files/main.py     # Vitre Dosyalar
python3 src/vitre_store/main.py     # Vitre Mağaza
```

### Debian (.deb) Paketlerini Derleme

```bash
# 7 modüler paketi dist/ dizinine derleyin:
make deb
# veya:
python3 scripts/build_deb.py
```

Derlenen paketler:
- `dist/vitre-locales_1.0.0.202609-1_all.deb` — Yerelleştirme ve çeviri katalogları
- `dist/vitre-desktop_1.0.0.202609-1_all.deb` — Masaüstü kabuğu, pencere yöneticisi, karşılama/kilit ekranı ve servisler
- `dist/vitre-settings_1.0.0.202609-1_all.deb` — Sistem Kontrol Merkezi
- `dist/vitre-terminal_1.0.0.202609-1_all.deb` — Sekmeli ve çok panelli terminal
- `dist/vitre-files_1.0.0.202609-1_all.deb` — Yerel dosya yöneticisi
- `dist/vitre-store_1.0.0.202609-1_all.deb` — Yazılım Mağazası ve paket yöneticisi
- `dist/vitre-sysman_1.0.0.202609-1_all.deb` — Sistem Yöneticisi ve kaynak izleyici

### Test Paketini Çalıştırma

```bash
# 108 adet otomatik birim testinin tamamını çalıştırın:
make test
# veya:
python3 -m unittest discover -s tests -v
```

### Canlı ISO İmajını Derleme ve Test Etme

```bash
# 1. Önyüklenebilir ISO imajını derleyin (root yetkisi gerektirir)
make iso
# veya:
cd build-iso && sudo ./build.sh

# 2. ISO imajını QEMU üzerinde test edin:
make qemu        # Legacy BIOS Modu
make qemu-uefi   # UEFI Modu (Önerilen)
```

Canlı oturum notları:
- **Alt+Tab Vitre'nindir** — Arvit bileştirici kısayolları kapalıdır; yerel katman tuşları her zaman alır.
- **VM çözünürlüğü pencereyi izler** — zorunlu çıktı modu yok (`wlr-randr` yalnızca ölçeği 1.0'da tutar); sabitlemek için `VITRE_FORCE_RESOLUTION=1920x1080`.
- **Sade uygulama seti** — Calamares kurulumcu, `pavucontrol` ve KDE Sistem Ayarları ISO'da yoktur (chroot kancasıyla temizlenir; ses Vitre Ayarlar / Hızlı Ayarlar içindedir).
- **Animasyon bütçesi** — kaydırma her yerde vardır; opaklık geçişleri yalnızca yazılım-render (VM) altında atlanır. `VITRE_ANIMATIONS=full|minimal` ile geçersiz kılınabilir.

---

## 📚 Dokümantasyon

| Doküman | Açıklama |
| :--- | :--- |
| [🏗️ Mimari Kılavuzu](docs/ARCHITECTURE.tr.md) | Katmanlı mimari, PySide6 bileşenleri, D-Bus servisleri ve pencere yaşam döngüsü |
| [🔨 Derleme ve Paketleme Kılavuzu](docs/BUILD.tr.md) | Debian paketleme (`.deb`), ISO inşası, bağımlılıklar ve dağıtım adımları |
| [🧪 Test ve Doğrulama Kılavuzu](docs/TESTING.tr.md) | 108 testlik otomatik test paketi, görsel bileşen testleri ve sahte servis doğrulama |
| [🖥️ Arvit Bileştirici Planı](docs/COMPOSITOR.tr.md) | Kendi wlroots tabanlı görüntü sunucusu yol haritası: aşamalar, efor/risk, depo etkisi |

---

## 🤝 Katkıda Bulunma

1. Bu depoyu çatallayın (Fork)
2. Yeni bir özellik dalı oluşturun (`git checkout -b feature/yeni-ozellik`)
3. Değişikliklerinizi işleyin (`git commit -m 'Yeni özellik eklendi'`)
4. Dalınızı uzak depoya gönderin (`git push origin feature/yeni-ozellik`)
5. Bir Çekme İsteği (Pull Request) açın

---

## 📄 Lisans

Bu proje [GPL-3.0 Lisansı](LICENSE) kapsamında lisanslanmıştır.

---

<div align="center">

**Artan Linux** • **Vitre DE** — *Debian'ın gücü, modern tasarımın zarafeti.*

Geliştirici: [Onur Kol](https://github.com/onurkolofficial)

</div>
