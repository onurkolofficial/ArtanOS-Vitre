<div align="center">

# <img src="artan-icon.png" width=24 height=24> Artan Linux

**Debian Tabanlı Modern ve Buzlu Cam (Akrilik) Masaüstü İşletim Sistemi**

[![Base](https://img.shields.io/badge/Base-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](https://www.debian.org)
[![Desktop](https://img.shields.io/badge/Masa%C3%BCst%C3%BC-Vitre%20DE%20(PySide6%2FQt6)-38bdf8?logo=qt&logoColor=white)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Display Server](https://img.shields.io/badge/G%C3%B6r%C3%BCnt%C3%BC%20Sunucusu-Wayland%20(Arvit)%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](https://wayland.freedesktop.org)
[![License](https://img.shields.io/badge/Lisans-GPL--3.0-blue)](LICENSE)
[![Version](https://img.shields.io/badge/S%C3%BCr%C3%BCm-1.0.0.202610-brightgreen)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Tests](https://img.shields.io/badge/Testler-889%20Ba%C5%9Far%C4%B1l%C4%B1-success)](tests/)

<br>

*Artan Linux; Debian GNU/Linux üzerine inşa edilmiş, saf yerel PySide6/Qt6 mimarisine sahip **Vitre DE** masaüstü ortamını, buzlu cam akrilik estetiğini, yerel uygulamalar için bileştirici tarafından yönetilen pencere modelini, Plymouth açılış animasyonunu ve birleşik GRUB2 önyükleyicisini içeren modern bir masaüstü işletim sistemidir.*

[🇬🇧 English](README.md) • [ Lisanslar](docs/LICENSES.md) • [🏗️ Mimari Dokümantasyonu](docs/ARCHITECTURE.tr.md) • [🔨 Derleme Kılavuzu](docs/BUILD.tr.md) • [🧪 Test Kılavuzu](docs/TESTING.tr.md) • [🌐 Diller](docs/LANGUAGES.tr.md)

</div>

---

## 🤖 Yapay Zeka Bildirimi

> **Bildirim:** Bu proje geliştirilme aşamasında yapay zeka modelleri kullanılmıştır.

---

## ✨ Temel Özellikler

- 🖥️ **Vitre DE Masaüstü Kabuğu (`vitre-shell`)** — Donanım hızlandırmalı gerçek zamanlı bulanıklık efekti (acrylic blur), buzlu cam estetiği, etkileşimli üst/alt paneller, çalışma alanı yöneticisi ve hızlı ayarlar uçuş panelleri içeren saf yerel PySide6/Qt6 masaüstü ortamı.
- 🪟 **Üst Düzey Uygulama Modeli** — Her Vitre uygulaması kendi Wayland üst düzey istemci süreci olarak çalışır; yığılma (stacking), odak, çalışma alanları ve animasyon bileştiriciye aittir. Kabuk uygulamaları `subprocess.Popen` ile başlatır ve Arvit kontrol soketi üzerinden yönetir (`services/toplevel_apps.py`, `services/external_windows.py`).
- 🧩 **Kabuk İçi Pencere Yöneticisi (`VitreWindowManager`)** — Kabuk alt pencereleri (diyaloglar, sayfalar, menü panelleri) için yerel süreç içi barındırıcı: akrilik kenarlıklar, başlık çubukları, gölge katmanları, dinamik Z-sıralaması ve çalışma alanı geometrisi. Uygulama pencereleri artık burada değildir.
- 🚀 **Arvit Wayland Bileştiricisi (`arvit`)** — Donanım imleç tespiti, GPU bulanıklık iş hattı, kare bütçesi zamanlaması, doğrudan tuş işleme ve `arvit.sock` kontrol soketi içeren, Vitre DE için tasarlanmış bağımsız C / wlroots 0.18 görüntü sunucusu.
- 🧭 **Vitre Hızlı Başlangıç (`vitre-quickstart`)** — Etkileşimli masaüstü turu, sistem hoş geldiniz sihirbazı, 16 yerel uygulama başlatıcısı ve sistem yardım merkezi.
- 📦 **Vitre Arşiv Yöneticisi (`vitre-archive`)** — ZIP, TAR, TAR.GZ, TAR.BZ2, TAR.XZ, 7Z, RAR (çıkarma) ve ISO biçimlerini destekleyen, AES parola korumalı, ilerleme durumlu ve masaüstü sağ tık menüsüne entegre arşiv yöneticisi.
- 📥 **Vitre Paket Yükleyici (`vitre-debinstaller`)** — Sürükle-bırak destekli, paket metaveri ve bağımlılık denetimi yapan, sürüm karşılaştırmalı yerel Debian (.deb) paket kurucusu.
- 📷 **Vitre Kamera (`vitre-camera`)** — Canlı vizör, geri sayımlı fotoğraf çekimi, video kaydı, kompozisyon ızgarası ve çoklu kamera seçici sunan modern kamera uygulaması.
- ⏱️ **Vitre Saat Paketi (`vitre-clock`)** — Zaman dilimi aramalı Dünya Saati, erteleme özellikli çoklu alarmlar, tur kayıtlı hassas kronometre ve geri sayım sayacı.
- 🧮 **Vitre Hesap Makinesi (`vitre-calculator`)** — Standart ve Bilimsel hesaplama modları, geçmiş işlem şeridi, bellek kayıtları, trigonometri ve üslü işlemler.
- ✉️ **Vitre E-Posta (`vitre-mail`)** — Outlook, Gmail, Exchange/IMAP, .edu kurumsal öğrenci hesapları ve özel IMAP/SMTP sunucularını destekleyen 3 panelli e-posta istemcisi.
- 📝 **Vitre Not Defteri (`vitre-notepad`)** — Zengin metin biçimlendirmesi, anlık Markdown canlı önizlemesi, sözcük istatistikleri, bul ve değiştir araçları sunan metin düzenleyici.
- 🖼️ **Vitre Fotoğraflar (`vitre-photos`)** — Alt-piksel pürüzsüz yakınlaştırma, film şeridi küçük resim gezintisi, slayt gösterisi, EXIF görüntüleme, kırpma ve renk filtreleri.
- 🎬 **Vitre Videolar (`vitre-videos`)** — Donanım hızlandırmalı video oynatımı, çoklu ses ve altyazı desteği, en boy oranı ayarı, çalma listeleri ve oynatma hızı denetimi.
- 🖲️ **Vitre Sürücü Yöneticisi (`vitre-drivers`)** — Grafik, ağ ve ses aygıtları için kategorize sürücü kurucu, canlı GPU telemetrisi ve üretici ayar paneli.
- 🎥 **Vitre Ekran Kaydedici (`vitre-screcorder`)** — Üst HUD kontrol çubuğu, alan veya tam ekran seçimi ve kısayol tuş entegrasyonu sunan yerel ekran video ve resim yakalama aracı.
- 💾 **Vitre Disk Yöneticisi (`vitre-diskman`)** — Gelişmiş disk bölümleme, dosya sistemi formatlama (ext4, NTFS, FAT32, Btrfs), bağlama/ayırma ve önyüklenebilir USB kalıbı yazma.
- 🛍️ **Vitre Mağaza (`vitre-store`)** — 7 kategorili yazılım kataloğu, canlı arama dizini, zengin uygulama detay sayfaları ve arka planda çalışan APT paket yöneticisi.
- 📁 **Vitre Dosyalar (`vitre-files`)** — Konumlar kenar çubuğu, kırıntı (breadcrumb) gezinme çubuğu, ızgara/liste görünüm modları ve MIME türü işleyicisi içeren yerel dosya yöneticisi.
- 💻 **Vitre Terminal (`vitre-terminal`)** — ANSI VT100/xterm ayrıştırıcısı, gerçek renk (TrueColor) desteği, 8 dahili tema ve sekmeli/bölünmüş panel düzeni sunan gelişmiş terminal emülatörü.
- ⚙️ **Vitre Ayarlar (`vitre-settings`)** — Ekran çözünürlüğü, PipeWire ses, NetworkManager Wi-Fi/Ethernet, Bluetooth, güç yönetimi, kullanıcı hesapları ve yerelleştirme gibi 11 kategorili sistem kontrol merkezi.
- 📊 **Vitre Sistem Yöneticisi (`vitre-sysman`)** — Canlı CPU/RAM grafikleri, süreç ve servis denetimi, otomatik başlangıç yöneticisi.
- 🌐 **36 Dilli Yerelleştirme Motoru (`vitre-locales`)** — GNU gettext binary katalogları ve anlık çalışma zamanı çeviri değişimi sunan çok dilli mimari.
- 🔒 **Vitre Karşılayıcı & Kilit Ekranı (`vitre-greeter`, `vitre-lock`)** — PAM kimlik doğrulama entegrasyonu, çoklu kullanıcı seçici ve Canlı ISO için şifresiz giriş desteği sunan cam estetiğinde giriş/kilit ekranı.
- 💫 **Işıltılı Plymouth Açılış Animasyonu** — Nefes alan ışıltı efektli mavi elmas logosu, 36 kareli vektör döner yükleyici, ilerleme çubuğu ve etkileşimli LUKS şifre ekranı.
- 🚀 **Birleşik GRUB2 Teması** — 9 dilimli yarı saydam akrilik cam kart, yükseltilmiş seçim kapsülü, dairesel vektör ikonlar ve birleşik BIOS/UEFI önyükleme yapılandırması.
- 🔊 **Modern Donanım Entegrasyonu** — PipeWire ses mimarisi, NetworkManager, UPower pil izleme, BlueZ ve D-Bus sistem servisleri.
- ⚡ **Performans Odaklı İş Hattı** — Bölünmüş servis yoklaması (1 sn hafif / 3 sn ağır), önbellekli sistem bilgisi, kapaklı çalışma çözünürlüklü bulanıklık, önbellekli ikon/gürültü çizimi, snapshot farkı ve yazılım-render uyumlu animasyonlar (`scripts/perf_probe.py`).
- 🪟 **Alt+Tab Vitre'nindir** — Arvit bileştirici kısayolları koordine edilir; yerel katman tuşları her zaman alır.
- 🖥️ **VM Uyumlu Oturum** — Zorunlu çıktı modu yok: bileştirici VirtualBox/QEMU pencere boyutunu otomatik izler (gerekirse `VITRE_FORCE_RESOLUTION` ile sabitlenir).

---

## 📁 Proje Dizin Yapısı

```
ArtanOS-Vitre/
├── arvit/                        # Arvit Wayland Bileştiricisi (C / wlroots 0.18 / Meson)
├── src/                          # Yerel PySide6 (Qt6) Python kaynak kodları (20 paket)
│   ├── vitre_shell/              # Vitre DE Masaüstü Kabuğu, kabuk içi WM ve bileştirici köprüsü
│   ├── vitre_settings/           # Vitre Ayarlar Kontrol Merkezi
│   ├── vitre_terminal/           # Vitre Terminal (sekmeli ve çoklu bölmeli)
│   ├── vitre_files/              # Vitre Dosyalar (yerel dosya yöneticisi)
│   ├── vitre_store/              # Vitre Mağaza (yazılım merkezi ve paket yöneticisi)
│   ├── vitre_sysman/             # Vitre Sistem Yöneticisi (görev ve kaynak izleyici)
│   ├── vitre_archive/            # Vitre Arşiv Yöneticisi (ZIP, TAR, 7Z, RAR, ISO)
│   ├── vitre_quickstart/         # Vitre Hızlı Başlangıç & Sistem Rehberi
│   ├── vitre_debinstaller/       # Vitre Paket Yükleyici (.deb)
│   ├── vitre_camera/             # Vitre Kamera ve Video Kaydı
│   ├── vitre_clock/              # Vitre Saat Paketi (Dünya, Alarm, Kronometre, Zamanlayıcı)
│   ├── vitre_calculator/         # Vitre Hesap Makinesi (Standart ve Bilimsel)
│   ├── vitre_mail/               # Vitre E-Posta İstemcisi (Outlook, Gmail, IMAP/SMTP)
│   ├── vitre_notepad/            # Vitre Not Defteri ve Markdown Önizleyici
│   ├── vitre_photos/             # Vitre Fotoğraflar Görüntüleyici ve Düzenleyici
│   ├── vitre_videos/             # Vitre Videolar Medya Oynatıcısı
│   ├── vitre_drivers/            # Vitre Sürücü Yöneticisi ve GPU Denetim Merkezi
│   ├── vitre_screcorder/         # Vitre Ekran Kaydedici ve Yakalama Aracı
│   ├── vitre_diskman/            # Vitre Disk Yöneticisi ve Bölümleme Aracı
│   └── vitre_locales/            # 36 Dilli Yerelleştirme Katalogları ve Çalışma Zamanı
├── config/                       # Sistem yapılandırmaları ve şablonlar
│   ├── grub/                     # GRUB2 teması ve kurulum betikleri
│   ├── bootloaders/              # Canlı ISO GRUB yapılandırmaları (grub-efi & grub-pc)
│   ├── plymouth/                 # Plymouth açılış teması ve initramfs kancası
│   ├── system/                   # /etc/os-release, lsb-release, issue, hostname
│   ├── bin/                      # Komut satırı başlatıcı sarmalayıcıları (vitre-*, artanfetch)
│   ├── wayland/                  # Arvit bileştirici ve oturum betikleri
│   └── xdg/                      # XDG .desktop menü girdileri ve oturum tanımları
├── scripts/                      # Derleme, test ve otomasyon betikleri
│   ├── build_deb.py              # 21 modüler Debian (.deb) paket derleyicisi
│   ├── build_arvit.py            # Arvit bileştirici derleme sarmalayıcısı
│   ├── run_tests.py              # Bellek optimizasyonlu hızlı test yürütücüsü
│   ├── perf_probe.py             # Performans ölçüm betiği (yoklama/bulanıklık/önbellek kontrolleri)
│   ├── preview_switcher.py       # Bağımsız Alt+Tab geçiş anahtarı önizleme aracı
│   ├── generate_grub_theme.py    # GRUB teması ve önyükleyici oluşturucusu
│   ├── generate_boot_splash.py   # Plymouth açılış animasyonu üreticisi
│   ├── generate_xcursor_themes.py# Xcursor tema paketi üreticisi
│   ├── fix_cursor_symlinks.sh    # İmleç teması sembolik bağ onarım yardımcısı
│   ├── compile_locales.py        # gettext .po -> .mo yerel katalog derleyicisi
│   ├── update_files_locales.py   # vitre_files çeviri kataloğunu tazeler
│   ├── update_progress_locales.py# İlerleme/durum metinlerini tazeler
│   ├── run_qemu.sh               # QEMU canlı test aracı (Linux/WSL2)
│   └── run_qemu.ps1              # QEMU canlı test aracı (Windows PowerShell)
├── build-iso/                    # Önyüklenebilir Debian Live ISO derleme ortamı
│   ├── build.sh                  # Canlı ISO derleme betiği (live-build sarmalayıcısı)
│   └── package-list.chroot       # ISO temel paket bağımlılıkları
├── wallpapers/                   # Seçilmiş HD duvar kağıdı koleksiyonu (Artan Koyu & Açık)
├── tests/                        # Otomatik birim testleri (%100 Başarılı)
├── Makefile                      # Evrensel görev yürütücüsü
└── docs/                         # Kapsamlı proje dokümantasyonu
    ├── ARCHITECTURE.tr.md        # Mimari tasarım dokümanı
    ├── BUILD.tr.md               # Derleme ve Debian paketleme kılavuzu
    ├── TESTING.tr.md             # Test stratejisi ve doğrulama kılavuzu
    ├── COMPOSITOR.tr.md          # Arvit Wayland bileştirici yol haritası ve mimarisi
    ├── LANGUAGES.tr.md           # 36 dilli yerelleştirme ve i18n kılavuzu
    ├── HARDWARE_MATRIX.md        # Donanım ve GPU uyumluluk matrisi
    └── LICENSES.md               # Lisans envanteri ve telif bildirimleri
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
```

### Uygulamaları Çalıştırma

Her Vitre uygulaması bağımsız bir üst düzey Wayland istemcisidir. Kabuk
uygulamaları ayrı süreçler olarak başlatır; ancak her birini elle de aynı
giriş noktasıyla çalıştırabilirsiniz:

```bash
python3 src/vitre_archive/main.py      # Vitre Arşiv Yöneticisi
python3 src/vitre_quickstart/main.py   # Vitre Hızlı Başlangıç ve Rehber
python3 src/vitre_debinstaller/main.py # Vitre Paket Yükleyici
python3 src/vitre_settings/main.py     # Vitre Ayarlar Kontrol Merkezi
python3 src/vitre_terminal/main.py     # Vitre Terminal
python3 src/vitre_files/main.py        # Vitre Dosyalar
python3 src/vitre_store/main.py        # Vitre Mağaza
python3 src/vitre_sysman/main.py       # Vitre Sistem Yöneticisi
python3 src/vitre_calculator/main.py   # Vitre Hesap Makinesi
python3 src/vitre_clock/main.py        # Vitre Saat Paketi
python3 src/vitre_camera/main.py       # Vitre Kamera
python3 src/vitre_notepad/main.py      # Vitre Not Defteri
python3 src/vitre_mail/main.py         # Vitre E-Posta İstemcisi
python3 src/vitre_photos/main.py       # Vitre Fotoğraflar
python3 src/vitre_videos/main.py       # Vitre Videolar
python3 src/vitre_drivers/main.py      # Vitre Sürücü Yöneticisi
python3 src/vitre_screcorder/main.py   # Vitre Ekran Kaydedici
python3 src/vitre_diskman/main.py      # Vitre Disk Yöneticisi
```

> **Wayland notu.** Uygulama pencereleri bileştirici tarafından yönetildiği için
> tek başına çalışan bir uygulama kendi penceresini taşıyamaz. Elle başlattığınızda
> `VITRE_WINDOW_TOKEN` dışa aktarırsanız kabuk pencereyi bağlar; aksi halde pencereyi
> bileştirici ile taşıyıp boyutlandırın. Ayrıntılar için
> [docs/ARCHITECTURE.tr.md §5](docs/ARCHITECTURE.tr.md) bölümüne bakın.

### Debian (.deb) Paketlerini Derleme

```bash
# 21 modüler paketi dist/ dizinine derleyin:
make deb
# veya:
python3 scripts/build_deb.py
```

Derlenen paketler:
- `dist/arvit_1.0.0.202610-1_amd64.deb` — Arvit Wayland Bileştiricisi ve görüntü sunucusu
- `dist/vitre-locales_1.0.0.202610-1_all.deb` — 36 dilli yerelleştirme ve çeviri katalogları
- `dist/vitre-desktop_1.0.0.202610-1_all.deb` — Masaüstü kabuğu, kabuk içi pencere yöneticisi, karşılama/kilit ekranı ve servisler
- `dist/vitre-settings_1.0.0.202610-1_all.deb` — Sistem Kontrol Merkezi
- `dist/vitre-terminal_1.0.0.202610-1_all.deb` — Sekmeli ve çok panelli terminal
- `dist/vitre-files_1.0.0.202610-1_all.deb` — Yerel dosya yöneticisi
- `dist/vitre-store_1.0.0.202610-1_all.deb` — Yazılım Mağazası ve paket yöneticisi
- `dist/vitre-sysman_1.0.0.202610-1_all.deb` — Sistem Yöneticisi ve kaynak izleyici
- `dist/vitre-archive_1.0.0.202610-1_all.deb` — Arşiv Yöneticisi (ZIP, TAR, 7Z, RAR, ISO)
- `dist/vitre-quickstart_1.0.0.202610-1_all.deb` — Hızlı Başlangıç, Tanıtım Turu ve Yardım Merkezi
- `dist/vitre-debinstaller_1.0.0.202610-1_all.deb` — Debian paket (.deb) kurucusu
- `dist/vitre-camera_1.0.0.202610-1_all.deb` — Kamera ve video kayıt paketi
- `dist/vitre-clock_1.0.0.202610-1_all.deb` — Dünya Saati, Alarm, Kronometre ve Zamanlayıcı
- `dist/vitre-calculator_1.0.0.202610-1_all.deb` — Standart ve Bilimsel hesap makinesi
- `dist/vitre-mail_1.0.0.202610-1_all.deb` — E-posta istemcisi (Outlook, Gmail, IMAP/SMTP)
- `dist/vitre-notepad_1.0.0.202610-1_all.deb` — Metin düzenleyici ve canlı Markdown önizleme
- `dist/vitre-photos_1.0.0.202610-1_all.deb` — Fotoğraf görüntüleyici ve düzenleyici
- `dist/vitre-videos_1.0.0.202610-1_all.deb` — Video oynatıcı ve ortam kütüphanesi
- `dist/vitre-drivers_1.0.0.202610-1_all.deb` — Sürücü yöneticisi ve GPU kontrol merkezi
- `dist/vitre-screcorder_1.0.0.202610-1_all.deb` — Ekran video ve ekran görüntüsü aracı
- `dist/vitre-diskman_1.0.0.202610-1_all.deb` — Disk bölümleme ve depolama yöneticisi

### Test Paketini Çalıştırma

```bash
# Otomatik birim testlerini çalıştırın:
make test
# veya:
python3 scripts/run_tests.py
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
- **Uygulamalar bileştirici istemcileridir** — her Vitre uygulaması kendi üst düzey Wayland penceresi olarak çalışır; kabuk onları yalnızca `arvit.sock` kontrol soketi üzerinden başlatır ve yönetir (odak, kapatma, küçültme, çalışma alanı).
- **Alt+Tab Vitre'nindir** — Arvit bileştirici kısayolları koordine edilir; yerel katman tuşları her zaman alır.
- **VM çözünürlüğü pencereyi izler** — zorunlu çıktı modu yok (`wlr-randr` yalnızca ölçeği 1.0'da tutar); sabitlemek için `VITRE_FORCE_RESOLUTION=1920x1080`.
- **Sade uygulama seti** — Calamares kurulumcu, `pavucontrol` ve KDE Sistem Ayarları ISO'da yoktur (chroot kancasıyla temizlenir; ses Vitre Ayarlar / Hızlı Ayarlar içindedir).
- **Animasyon bütçesi** — kaydırma her yerde vardır; opaklık geçişleri yalnızca yazılım-render (VM) altında atlanır. `VITRE_ANIMATIONS=full|minimal` ile geçersiz kılınabilir.

---

## 📚 Dokümantasyon

| Doküman | Açıklama |
| :--- | :--- |
| [🏗️ Mimari Kılavuzu](docs/ARCHITECTURE.tr.md) | Katmanlı mimari, PySide6 bileşenleri, D-Bus servisleri, üst düzey uygulama modeli ve kabuk içi pencere yöneticisi |
| [🔨 Derleme ve Paketleme Kılavuzu](docs/BUILD.tr.md) | 21 modüler Debian paketi (`.deb`), ISO inşası, bağımlılıklar ve dağıtım adımları |
| [🧪 Test ve Doğrulama Kılavuzu](docs/TESTING.tr.md) | Otomatik test paketi, görsel bileşen testleri ve sahte servis doğrulama |
| [🖥️ Arvit Bileştirici Planı](docs/COMPOSITOR.tr.md) | Kendi wlroots tabanlı görüntü sunucusu yol haritası, bulanıklık hattı ve mimari |
| [🌐 Diller ve Yerelleştirme](docs/LANGUAGES.tr.md) | 36 dilli yerelleştirme motoru, gettext derleme ve çeviri denetimi |
| [🎮 Donanım Matrisi](docs/HARDWARE_MATRIX.md) | GPU üreticisi, sürücü, hibrit GPU ve giriş cihazları uyumluluk tablosu |
| [📄 Lisans Envanteri](docs/LICENSES.md) | GPL-3.0 lisans bildirimleri, yukarı akış katkıları ve varlık lisansları |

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
