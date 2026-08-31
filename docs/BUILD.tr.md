# 🔨 Artan Linux ve Vitre DE Derleme ve Paketleme Kılavuzu

Bu kılavuz, Vitre DE masaüstü ortamını geliştirme önizleme modunda çalıştırmayı, modüler Debian (`.deb`) paketlerini derlemeyi, GRUB/Plymouth temalarını üretmeyi ve önyüklenebilir Canlı ISO imajı oluşturmayı açıklar.

[🇬🇧 English version](BUILD.md)

---

## İçindekiler

- [1. Sistem Gereksinimleri](#1-sistem-gereksinimleri)
- [2. Geliştirme ve Önizleme Modu](#2-geliştirme-ve-önizleme-modu)
- [3. Debian (.deb) Paketlerini Derleme](#3-debian-deb-paketlerini-derleme)
- [4. Önyükleme Temalarını ve Görselleri Üretme](#4-önyükleme-temalarını-ve-görselleri-üretme)
- [5. Önyüklenebilir Canlı ISO İmajı Oluşturma](#5-önyüklenebilir-canlı-iso-imajı-oluşturma)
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

Vitre DE masaüstü ortamını veya bileşen uygulamalarını kaynak koddan doğrudan çalıştırabilirsiniz.

### Vitre Masaüstü Kabuğunu Çalıştırma

```bash
# Masaüstü ortamı önizlemesini başlatın:
make preview
# veya doğrudan:
python3 src/vitre_shell/main.py
```

### Bağımsız Uygulamaları Çalıştırma

Her modüler uygulama kendi bağımsız giriş noktasına sahiptir:

```bash
# 1. Vitre Ayarlar (Sistem Kontrol Merkezi)
python3 src/vitre_settings/main.py

# 2. Vitre Terminal (Sekmeli ve Bölünmüş Panelli Terminal)
python3 src/vitre_terminal/main.py

# 3. Vitre Dosyalar (Yerel Dosya Yöneticisi)
python3 src/vitre_files/main.py

# 4. Vitre Mağaza (Yazılım Merkezi ve Paket Yöneticisi)
python3 src/vitre_store/main.py
```

---

## 3. Debian (.deb) Paketlerini Derleme

Artan Linux, `debian/control` dosyasında tanımlanan ve `scripts/build_deb.py` aracıyla derlenen 5 modüler paket kullanır.

### Derleme Komutları

```bash
# 5 paketin tamamını dist/ dizinine derleyin:
make deb
# veya:
python3 scripts/build_deb.py

# Tanımlı paket listesini görüntüleyin:
python3 scripts/build_deb.py --list

# Sadece belirli paketleri derleyin:
python3 scripts/build_deb.py --only vitre-terminal vitre-files
```

### Üretilen Paket Dosyaları

Derlenen tüm `.deb` paketleri `dist/` dizinine kaydedilir:

| Paket | Dosya Adı | İçerik |
| :--- | :--- | :--- |
| **`vitre-desktop`** | `dist/vitre-desktop_1.0.0.202609-1_all.deb` | Masaüstü kabuğu, pencere yöneticisi, kilit ekranı, servisler, ikonlar, duvar kağıtları |
| **`vitre-settings`** | `dist/vitre-settings_1.0.0.202609-1_all.deb` | Ayarlar Kontrol Merkezi, 11 kategori görünümü, masaüstü başlatıcısı |
| **`vitre-terminal`** | `dist/vitre-terminal_1.0.0.202609-1_all.deb` | Sekmeli terminal emülatörü, VT100 ayrıştırıcısı, temalar |
| **`vitre-files`** | `dist/vitre-files_1.0.0.202609-1_all.deb` | Yerel dosya yöneticisi, Konumlar kenar çubuğu, kırıntı çubuğu |
| **`vitre-store`** | `dist/vitre-store_1.0.0.202609-1_all.deb` | Yazılım Mağazası, kategori katalogları, APT arka plan yöneticisi |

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

`build-iso/` dizinindeki `live-build` altyapısı ile melez (hybrid) Canlı ISO (`Artan-Linux-1.0.0.202609-amd64.iso`) üretilir.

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

1. `live-build`, Debian 12 Bookworm temel sistemini kurar (`debootstrap`).
2. `package-list.chroot` içindeki bağımlılıkları yükler (Python 3, PySide6, PipeWire, NetworkManager, labwc).
3. `dist/` içindeki 5 adet Vitre DE `.deb` paketini canlı sisteme kurar.
4. GRUB2 temasını, Plymouth açılış animasyonunu ve duvar kağıtlarını sisteme entegre eder.
5. Kök dosya sistemini SquashFS formatında sıkıştırarak önyüklenebilir ISO üretir.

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
| `make test` | `python3 -m unittest discover -s tests -v` | 108 birim testinin tamamını çalıştırır |
| `make deb` | `python3 scripts/build_deb.py` | 5 modüler paketi `dist/` dizinine derler |
| `make assets` | `python3 scripts/generate_grub_theme.py ...` | GRUB ve Plymouth temalarını yeniden üretir |
| `make iso` | `cd build-iso && sudo ./build.sh` | Canlı ISO imajını derler |
| `make qemu` | `./scripts/run_qemu.sh` | Canlı ISO'yu QEMU BIOS modunda açar |
| `make qemu-uefi` | `./scripts/run_qemu.sh --uefi` | Canlı ISO'yu QEMU UEFI modunda açar |
| `make clean` | `rm -rf dist/ build-iso/.build ...` | Geçici derleme dosyalarını temizler |
