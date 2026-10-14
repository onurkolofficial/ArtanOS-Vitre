# 🔨 Artan Linux ve Vitre DE Derleme ve Paketleme Kılavuzu

Bu kılavuz, Vitre DE masaüstü ortamını geliştirme önizleme modunda çalıştırmayı, modüler Debian (`.deb`) paketlerini derlemeyi, GRUB/Plymouth temalarını üretmeyi ve önyüklenebilir Canlı ISO imajı oluşturmayı açıklar.

[🇬🇧 English version](BUILD.md)

---

## İçindekiler

- [1. Sistem Gereksinimleri](#1-sistem-gereksinimleri)
- [2. Geliştirme ve Önizleme Modu](#2-geliştirme-ve-önizleme-modu)
- [3. Debian (.deb) Paketlerini Derleme](#3-debian-deb-paketlerini-derleme)
- [4. Önyükleme Temalarını ve Görselleri Üretme](#4-önyükleme-temalarını-ve-görselleri-üretme)
- [5. Önyüklenebilir Canlı ISO İmajı Oluşturma](#5-önyüklenebilir-canlı-iso-i̇majı-oluşturma)
- [6. QEMU ile Sanal Makinede Test Etme](#6-qemu-ile-sanal-makinede-test-etme)
- [7. Makefile Komut Referansı](#7-makefile-komut-referansı)

---

## 1. Sistem Gereksinimleri

### Geliştirme ve Önizleme

| Bileşen | Minimum Sürüm | Not |
| :--- | :--- | :--- |
| **Python** | 3.10+ | Masaüstü kabuğu ve tüm servisler için gereklidir |
| **PySide6** | 6.4+ (Qt6) | Yerel grafik arayüz kütüphanesi |
| **İşletim Sistemi** | Linux, Windows, macOS | Geliştirme aşamasında platformlar arası çalışır |

### Debian Paketleme (`.deb`)

| Bileşen | Minimum Sürüm | Not |
| :--- | :--- | :--- |
| **Python** | 3.10+ | `scripts/build_deb.py` betiği tarafından kullanılır |
| **`ar` / `tar`** | Standart | Windows üzerinde `ar` yoksa yerel Python arşivi kullanılır |

### Canlı ISO İmajı Oluşturma

| Bileşen | Paket / Araç | Not |
| :--- | :--- | :--- |
| **Debian / Ubuntu Sunucu** | Debian 12 (Bookworm) / Ubuntu 22.04+ | Root / `sudo` yetkisi gereklidir |
| **`live-build`** | `sudo apt install live-build` | ISO inşa altyapısı |
| **`debootstrap`** | `sudo apt install debootstrap` | Temel Debian sistemi kurucu aracı |
| **`xorriso`** | `sudo apt install xorriso` | ISO9660 dosya sistemi üreticisi |
| **`squashfs-tools`** | `sudo apt install squashfs-tools` | Kök dosya sistemi sıkıştırıcısı |

---

## 2. Geliştirme ve Önizleme Modu

Vitre DE masaüstü ortamını veya uygulamalarından herhangi birini kaynak koddan doğrudan çalıştırabilirsiniz.

### Vitre Masaüstü Kabuğunu Çalıştırma

```bash
# Masaüstü ortamı önizlemesini başlatın:
make preview
# veya doğrudan:
python3 src/vitre_shell/main.py
```

### Uygulamaları Çalıştırma

Her Vitre uygulaması bağımsız bir **üst düzey Wayland istemci sürecidir**. Kabuk da onları bu şekilde başlatır: `toplevel_apps.launch()`, `src/<modül>/main.py` dosyasını `subprocess.Popen` ile çalıştırır ve oluşan pencereleri Arvit kontrol soketi üzerinden yönetir. Bir uygulamayı elle çalıştırmak tam olarak aynı giriş noktasını kullanır:

```bash
# Çekirdek Uygulamalar:
python3 src/vitre_settings/main.py     # Vitre Ayarlar Kontrol Merkezi
python3 src/vitre_terminal/main.py     # Vitre Terminal
python3 src/vitre_files/main.py        # Vitre Dosyalar (Dosya Yöneticisi)
python3 src/vitre_store/main.py        # Vitre Mağaza (Yazılım Merkezi)
python3 src/vitre_sysman/main.py       # Vitre Sistem Yöneticisi

# Yardımcı Araçlar:
python3 src/vitre_archive/main.py      # Vitre Arşiv Yöneticisi (ZIP, TAR, 7Z, RAR, ISO)
python3 src/vitre_quickstart/main.py   # Vitre Hızlı Başlangıç & Sistem Rehberi
python3 src/vitre_debinstaller/main.py # Vitre Paket Yükleyici (.deb)
python3 src/vitre_calculator/main.py   # Vitre Hesap Makinesi (Standart ve Bilimsel)
python3 src/vitre_clock/main.py        # Vitre Saat Paketi (Dünya, Alarm, Kronometre, Sayaç)

# Medya ve Üretkenlik:
python3 src/vitre_camera/main.py       # Vitre Kamera ve Video Kaydı
python3 src/vitre_mail/main.py         # Vitre E-Posta İstemcisi (Outlook, Gmail, IMAP/SMTP)
python3 src/vitre_notepad/main.py      # Vitre Not Defteri ve Markdown Düzenleyici
python3 src/vitre_photos/main.py       # Vitre Fotoğraflar Görüntüleyici ve Düzenleyici
python3 src/vitre_videos/main.py       # Vitre Videolar Medya Oynatıcısı

# Sistem ve Donanım Denetimi:
python3 src/vitre_drivers/main.py      # Vitre Sürücü Yöneticisi ve GPU Denetim Merkezi
python3 src/vitre_screcorder/main.py   # Vitre Ekran Kaydedici ve Yakalama Aracı
python3 src/vitre_diskman/main.py      # Vitre Disk Yöneticisi ve Bölümleme Aracı
```

---

## 3. Debian (.deb) Paketlerini Derleme

Artan Linux, `scripts/build_deb.py` aracıyla derlenen 21 modüler paket kullanır.

### Derleme Komutları

```bash
# 21 paketin tamamını dist/ dizinine derleyin:
make deb
# veya:
python3 scripts/build_deb.py

# Sadece belirli paketleri derleyin:
python3 scripts/build_deb.py --only vitre-terminal vitre-files vitre-archive
```

### Üretilen Paket Dosyaları

Derlenen tüm `.deb` paketleri `dist/` dizinine kaydedilir:

| Paket | Dosya Adı | İçerik |
| :--- | :--- | :--- |
| **`arvit`** | `dist/arvit_1.0.0.202610-1_amd64.deb` | Arvit Wayland Bileştiricisi ve görüntü sunucusu çalıştırılabilir dosyası |
| **`vitre-locales`** | `dist/vitre-locales_1.0.0.202610-1_all.deb` | 36 dilli yerelleştirme ve çeviri katalogları (gettext `.mo`, sistem yerelleri) |
| **`vitre-desktop`** | `dist/vitre-desktop_1.0.0.202610-1_all.deb` | Kabuk, kabuk içi pencere yöneticisi, karşılama ve kilit ekranı, servisler, tüm `.desktop` girdileri, başlatıcı sarmalayıcıları, ikonlar, duvar kağıtları |
| **`vitre-settings`** | `dist/vitre-settings_1.0.0.202610-1_all.deb` | Ayarlar Kontrol Merkezi, 11 kategori görünümü, masaüstü başlatıcısı |
| **`vitre-terminal`** | `dist/vitre-terminal_1.0.0.202610-1_all.deb` | Sekmeli terminal emülatörü, VT100 ayrıştırıcısı, temalar |
| **`vitre-files`** | `dist/vitre-files_1.0.0.202610-1_all.deb` | Yerel dosya yöneticisi, Konumlar kenar çubuğu, kırıntı çubuğu |
| **`vitre-store`** | `dist/vitre-store_1.0.0.202610-1_all.deb` | Yazılım Mağazası, kategori katalogları, APT arka plan yöneticisi |
| **`vitre-sysman`** | `dist/vitre-sysman_1.0.0.202610-1_all.deb` | Sistem Yöneticisi, canlı CPU/RAM panoları, süreç ve servis denetimi |
| **`vitre-archive`** | `dist/vitre-archive_1.0.0.202610-1_all.deb` | Arşiv Yöneticisi (ZIP, TAR, 7Z, RAR çıkarma, ISO), AES parola şifreleme |
| **`vitre-quickstart`** | `dist/vitre-quickstart_1.0.0.202610-1_all.deb` | Sistem Rehberi, başlangıç turu, 16 uygulama başlatıcı, yardım merkezi |
| **`vitre-debinstaller`** | `dist/vitre-debinstaller_1.0.0.202610-1_all.deb` | Debian paket (.deb) yükleyici, metaveri ve bağımlılık denetimi |
| **`vitre-camera`** | `dist/vitre-camera_1.0.0.202610-1_all.deb` | Kamera paketi, canlı vizör, fotoğraf çekimi, video kaydı |
| **`vitre-clock`** | `dist/vitre-clock_1.0.0.202610-1_all.deb` | Dünya Saati, alarmlar, hassas kronometre, geri sayım sayacı |
| **`vitre-calculator`** | `dist/vitre-calculator_1.0.0.202610-1_all.deb` | Standart ve Bilimsel hesaplama modları, işlem geçmişi |
| **`vitre-mail`** | `dist/vitre-mail_1.0.0.202610-1_all.deb` | E-posta istemcisi (Outlook, Gmail, Exchange/IMAP, .edu, özel SMTP) |
| **`vitre-notepad`** | `dist/vitre-notepad_1.0.0.202610-1_all.deb` | Zengin metin düzenleyici, canlı Markdown önizleme, sözcük istatistiği |
| **`vitre-photos`** | `dist/vitre-photos_1.0.0.202610-1_all.deb` | Fotoğraf görüntüleyici, alt-piksel yakınlaştırma, slayt, EXIF, filtreler |
| **`vitre-videos`** | `dist/vitre-videos_1.0.0.202610-1_all.deb` | Video oynatıcı, donanım hızlandırma, altyazı ve ses seçimi |
| **`vitre-drivers`** | `dist/vitre-drivers_1.0.0.202610-1_all.deb` | Sürücü yöneticisi, canlı GPU telemetrisi, NVIDIA/AMD/Intel ayarları |
| **`vitre-screcorder`** | `dist/vitre-screcorder_1.0.0.202610-1_all.deb` | Ekran video kaydı ve ekran görüntüsü HUD aracı, alan seçimi |
| **`vitre-diskman`** | `dist/vitre-diskman_1.0.0.202610-1_all.deb` | Disk bölümleme ve depolama yöneticisi, formatlama, USB kalıp yazıcı |

### Paketleri Debian Üzerine Kurma

```bash
sudo dpkg -i dist/*.deb
sudo apt-get install -f # Eksik sistem bağımlılıklarını otomatik çözer
```

---

## 4. Önyükleme Temalarını ve Görselleri Üretme

GRUB2 ve Plymouth için dinamik vektör grafiklerini üreten otomasyon araçları:

### Birleşik GRUB2 Teması ve Önyükleyici Üretimi

```bash
python3 scripts/generate_grub_theme.py
```
Bu betik:
1. 9-dilimli akrilik cam kart çizimlerini üretir (`select_*.png`, `box_*.png`)
2. Dairesel vektör boot ikonlarını `config/grub/themes/artan/icons/` altına çizer
3. `unicode.pf2` yazı tipini `config/bootloaders/` altına kopyalar
4. `/etc/os-release`, `/etc/lsb-release`, `/etc/issue` ve `/etc/hostname` dosyalarını oluşturur

### Plymouth Açılış Animasyonu Üretimi

```bash
python3 scripts/generate_boot_splash.py
```
Bu betik:
1. Merkezdeki camgöbeği ışıltılı elmas logosunu çizer (`logo.png`)
2. 36 kareli akıcı döner yükleyici karelerini oluşturur (`spinner-00.png` .. `spinner-35.png`)
3. İlerleme çubuğu ve LUKS şifre kilit ikonlarını üretir
4. `ShowDelay=0` ayarlı `artan.plymouth`, `artan.script` ve `plymouthd.conf` yapılandırmalarını yazar

---

## 5. Önyüklenebilir Canlı ISO İmajı Oluşturma

`build-iso/` dizinindeki `live-build` altyapısı ile melez (hybrid) Canlı ISO (`Artan-1.0.0.202610-multilang-amd64.iso`) üretilir.

### Derleme Adımları (Root Gereklidir)

```bash
# 1. ISO derleme dizinine geçin
cd build-iso

# 2. Derleme betiğini çalıştırın
sudo ./build.sh

# Veya proje kökünden:
make iso
```

### Derleme Süreci Özeti

1. `live-build`, Debian 13 Trixie temel sistemini kurar (`debootstrap`).
2. `package-list.chroot` içindeki bağımlılıkları yükler (Python 3, PySide6, PipeWire, NetworkManager, Arvit). İmajı sade tutmak için önerilen paketler kapalıdır (`--apt-recommends false`).
3. `src/` ağacını chroot içinde `/usr/lib/artan/src` konumuna kopyalar; oturum doğrudan kaynaktan çalışır (`/usr/bin/vitre-*` başlatıcıları `python3 /usr/lib/artan/src/<uygulama>/main.py` adresine çözümler). Önceden derlenmiş `.deb` paketleri alternatif bir dağıtım yoludur (bkz. §3) ancak ISO derlemesi kendisi onları kurmaz.
4. GRUB2 temasını, Plymouth açılış animasyonunu ve duvar kağıtlarını sisteme entegre eder.
5. Kök dosya sistemini SquashFS formatında sıkıştırarak önyüklenebilir ISO üretir.

### Canlı Oturum Varsayılanları (`build-iso/`, `config/wayland/`)

- **Sade uygulama seti** — `package-list.chroot` içinde Calamares kurulumcu ve `pavucontrol` yoktur (ses, Vitre Ayarlar / Hızlı Ayarlar ile yönetilir). Bir chroot kancası ayrıca `systemsettings` / `kdesystemsettings` / `calamares*` / `pavucontrol` kalıntılarını ve `.desktop` dosyalarını temizler.
- **Alt+Tab Vitre'nindir** — Arvit tuş sahipliğini doğrudan yönetir ve `vitre-session` yalnızca Arvit'i başlatır (eski `wayfire.ini` eklenti geçersiz kılması artık zincirde değil); yerel katman tuşları her zaman alır.
- **VM çözünürlüğü pencereyi izler** — `config/wayland/autostart` çıktı modunu asla dayatmaz (yalnızca ölçeği 1.0'da tutar); Arvit/wlroots VirtualBox/QEMU penceresini DRM üzerinden izler. Sabitlemek için `VITRE_FORCE_RESOLUTION=1920x1080`.
- **Animasyon bütçesi** — uçuş menüleri her yerde kayar; opaklık geçişleri yalnızca yazılım-render (VM) altında atlanır. `VITRE_ANIMATIONS=full|minimal` ile geçersiz kılınabilir.

---

## 6. QEMU ile Sanal Makinede Test Etme

Üretilen ISO imajını geliştirme ortamınızdan çıkmadan test edebilirsiniz:

### Linux / WSL2

```bash
# BIOS Modunda çalıştırın:
make qemu
# veya:
./scripts/run_qemu.sh

# UEFI Modunda çalıştırın (Önerilen):
make qemu-uefi
# veya:
./scripts/run_qemu.sh --uefi
```

### Windows (PowerShell)

```powershell
# QEMU ile test başlatın:
.\scripts\run_qemu.ps1

# UEFI yazılımı ve 4 GB bellek ile:
.\scripts\run_qemu.ps1 -Uefi -Memory 4G
```

---

## 7. Makefile Komut Referansı

| Komut | Eşdeğer İşlem | Açıklama |
| :--- | :--- | :--- |
| `make preview` | `python3 src/vitre_shell/main.py` | Vitre Masaüstünü geliştirme modunda başlatır |
| `make preview-switcher` | `python3 scripts/preview_switcher.py` | Alt+Tab değiştiriciyi test pencereleriyle açar |
| `make deb` | `python3 scripts/build_deb.py` | 21 modüler paketi `dist/` dizinine derler |
| `make locales` | `python3 scripts/compile_locales.py` | Çeviri kataloglarını derler (`.po` → `.mo`) |
| `make test` | `python3 scripts/run_tests.py` | Otomatik test paketinin tamamını çalıştırır (bellek optimizasyonlu runner) |
| `make test-services` | `python3 -m unittest tests.test_services -v` | Kabuk servis testlerini çalıştırır |
| `make test-build` | `python3 -m unittest tests.test_build -v` | Paket derleme ve bütünlük testlerini çalıştırır |
| `make iso` | `cd build-iso && sudo ./build.sh` | Canlı ISO imajını derler |
| `make iso-clean` | `cd build-iso && sudo ./build.sh clean` | ISO derleme çalışma alanını temizler |
| `make qemu` | `./scripts/run_qemu.sh` | Canlı ISO'yu QEMU BIOS modunda açar |
| `make qemu-uefi` | `./scripts/run_qemu.sh --uefi` | Canlı ISO'yu QEMU UEFI modunda açar |
| `make qemu-disk` | `./scripts/run_qemu.sh --disk` | ISO'yu 20G test diskiyle açar |
| `make generate-boot` | `python3 scripts/generate_boot_splash.py` | Plymouth açılış varlıklarını yeniden üretir |
| `make generate-grub` | `python3 scripts/generate_grub_theme.py` | GRUB temasını ve önyükleyicileri yeniden üretir |
| `make clean` | `rm -rf dist build_deb_tmp` | Geçici derleme dosyalarını temizler |
