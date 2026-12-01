# Artan OS ve Vitre DE Derleme ve Paketleme Kılavuzu

Bu kılavuz, **Artan OS** işletim sistemi ve **Vitre Masaüstü Ortamı** için kaynak kodların nasıl derleneceğini, test edileceğini, Debian paketlerinin (`.deb`) nasıl oluşturulacağını ve boot edilebilir canlı ISO görüntüsünün nasıl üretileceğini açıklamaktadır.

---

## 1. Sistem Gereksinimleri ve Bağımlılıklar

> Son kullanıcı donanım gereksinimleri (CPU, RAM, disk, GPU) için [Sistem Gereksinimleri](SYSTEM_REQUIREMENTS.tr.md) belgesine bakın. Bu bölüm yalnızca derleme ortamını kapsar.

### Önerilen Geliştirme Ortamları:
- **Debian 13 (Trixie)** (Hedef Dağıtım)
- **Ubuntu 24.04 LTS**
- **WSL2 / WSLg** (Windows 11 üzerinde Ubuntu veya Debian)
- **Arch Linux** (Geliştirme ve iç içe pencereli önizleme için)

### Gerekli Geliştirici Paketleri:
```bash
# Temel Araç Zinciri:
sudo apt update && sudo apt install -y \
  build-essential gcc meson ninja-build pkg-config \
  python3 python3-pip python3-dev python3-pyside6 gettext

# Wayland ve Kompozitör Kütüphaneleri:
sudo apt install -y \
  libwlroots-0.18-dev libwayland-dev wayland-protocols \
  libxkbcommon-dev libxcb1-dev libxcb-icccm4-dev xwayland

# Paketleme ve ISO Üretim Araçları:
sudo apt install -y \
  dpkg-dev debhelper live-build debootstrap squashfs-tools \
  xorriso isolinux syslinux-efi grub-pc-bin grub-efi-amd64-bin mtools
```

---

## 2. Hızlı Komut Başvuru Tablosu (`Makefile`)

Artan OS kök dizininde pratik bir `Makefile` görev çalıştırıcısı yer alır:

| Make Hedefi | Açıklama |
| :--- | :--- |
| `make preview` | Yerel PySide6 masaüstü kabuğunu geliştirici önizlemesinde başlatır. |
| `make preview-arvit` | WSLg veya X11 oturumu içinde Arvit kompozitörünü iç içe (nested) çalıştırır. |
| `make preview-switcher`| Canlı test pencereleriyle `Alt+Tab` pencere değiştiricisini açar. |
| `make test` | Tüm birim test paketini bellek optimizasyonlu olarak çalıştırır. |
| `make arvit` | Arvit Wayland kompozitörünü derler ve sisteme kurar. |
| `make locales` | `.po` dil dosyalarını ikili `.mo` kataloglarına derler. |
| `make deb` | Tüm sistem bileşenlerini `dist/` klasörüne bağımsız `.deb` olarak paketler. |
| `make iso` | Boot edilebilir Debian Live ISO görüntüsünü üretir (`sudo` gerektirir). |
| `make qemu` | Üretilen ISO'yu QEMU sanal makinesinde başlatır (BIOS modu). |
| `make qemu-uefi` | Üretilen ISO'yu UEFI (OVMF) modunda başlatır. |
| `make clean` | Geçici derleme çıktılarını, paket klasörlerini ve Python önbelleklerini temizler. |

---

## 3. Arvit Kompozitörünün Derlenmesi

Arvit kompozitörünü doğrudan kaynak koddan derleyip kurmak için:

```bash
cd arvit
meson setup build --prefix=/usr
ninja -C build
sudo ninja -C build install
```

Bu işlem sisteme şu dosyaları kurar:
- `/usr/bin/arvit`: Wayland kompozitör çalıştırılabilir dosyası.
- `/usr/share/wayland-sessions/arvit.desktop`: Giriş yöneticileri (GDM, LightDM, SDDM) için masaüstü oturum kaydı.

---

## 4. Dil Kataloglarının Derlenmesi (Locales)

Arayüz metinlerinin çevirilerinin aktifleşmesi için:

```bash
python3 scripts/compile_locales.py
```
Bu betik `po/` dizinindeki 36 dil dosyasını tarayarak `src/vitre_locales/` altına ikili `.mo` dosyalarını üretir.

---

## 5. Debian Paketlerinin Üretilmesi (`.deb`)

Otomatik paketleme hattı `scripts/build_deb.py` tarafından yönetilir:

```bash
# Tüm paketleri dist/ klasörüne derle:
python3 scripts/build_deb.py

# Yalnızca arvit paketini derle:
python3 scripts/build_deb.py --only arvit

# Yalnızca masaüstü kabuğunu derle:
python3 scripts/build_deb.py --only vitre-shell

# Paketleme çalışma alanını temizle:
python3 scripts/build_deb.py --clean
```

Üretilen paketler `dist/` altında toplanır:
- `arvit_<sürüm>_amd64.deb`
- `vitre-shell_<sürüm>_amd64.deb`
- `vitre-ui_<sürüm>_all.deb`
- `vitre-apps_<sürüm>_all.deb`
- `vitre-wallpapers_<sürüm>_all.deb`
- `vitre-cursors_<sürüm>_all.deb`

---

## 6. Boot Edilebilir Canlı ISO Üretimi ve Kurulum Mimarisi

ISO üretim aracı, yerel **Frosted-Vitre UI Kurulum Sihirbazı (`vitre-installer`)** ve özel GRUB2 önyükleyici yapısını içeren eksiksiz bir Artan OS kurulum medyası oluşturur:

```bash
cd build-iso
sudo ./build.sh
```

### Derleme Aşamaları:
1. **Debootstrap**: Temiz Debian Trixie temel sistemini indirip yapılandırır.
2. **Paket ve Araç Ekleme**: `build-iso/package-list.chroot` içindeki sistem paketlerini, Btrfs/UEFI araçlarını (`btrfs-progs`, `dosfstools`, `parted`, `efibootmgr`, `squashfs-tools`, `rsync`) ve yerel Vitre uygulamalarını canlı sisteme ekler.
3. **Canlı GRUB2 & Oturum Yönlendirmesi**:
   - Canlı ISO GRUB menüsünde **`Install ArtanOS`** (`artan.mode=install`, varsayılan 1. seçenek), **`Start ArtanOS Live`** ve **`Advanced / Troubleshooting`** yer alır.
   - `artan.mode=install` ile açıldığında `vitre-shell` atlanarak doğrudan `wallpaper_3.jpg` + ortalanmış, sabitlenmiş `vitre-installer` başlatılır.
   - Kurulu sistem için `/etc/grub.d/10_artan_linux` (`ArtanOS`, `ArtanOS Safe Mode`, `Backup Snapshot`, `Recovery`) ve `/usr/bin/artan-snapshot` Btrfs anlık görüntü yöneticisi sisteme gömülür.
4. **SquashFS Sıkıştırma**: Kök dosya sistemini `filesystem.squashfs` olarak paketler.
5. **Hibrit ISO Oluşturma**: Hem UEFI hem de Legacy BIOS uyumlu boot edilebilir ISO üretilir.

### ISO Çalışma Alanını Temizleme:
```bash
cd build-iso
sudo ./build.sh clean
```

---

## 7. ISO GPG İmzalama ve Doğrulama

Artan OS ISO imajları, **GPG (GnuPG)** ile kriptografik olarak imzalanabilir. Bu sayede son kullanıcılar, imajın Artan OS Ekibi tarafından üretildiğini ve bozulmadığını doğrulayabilir.

### 7.1 GnuPG Kurulumu

```bash
sudo apt-get update && sudo apt-get install -y gnupg
```

### 7.2 GPG Anahtar Çifti Oluşturma (tek seferlik)

Henüz imzalama anahtarınız yoksa:

```bash
gpg --full-generate-key
```

Önerilen seçenekler:
- **Anahtar türü:** RSA and RSA
- **Anahtar boyutu:** 4096
- **Süresiz** (`0`) veya bir süre belirleyin (ör. `1y`)
- **İsim / E-posta:** örn. `ArtanOS Core Team` / `security@artan.os`
- **Parola:** güçlü bir parola seçin; gizli anahtarınızı korur

> ⚠️ Gizli anahtarınızı (`~/.gnupg/`) şifreli, çevrimdışı bir yere yedekleyin. Anahtar kaybolursa yeni imza üretemezsiniz.

### 7.3 Derlenen ISO'nun İmzalanması

ISO'yu derledikten sonra (`make iso`), imzalayın:

```bash
make iso-sign GPG_EMAIL=security@artan.os
```

Bu işlem `scripts/iso-sign.sh` betiğini çalıştırır ve ISO'nun yanına bir ayrık ASCII imza dosyası üretir:

```
build-iso/output/ArtanOS-1.0.0.202612-beta-multilang-amd64.iso
build-iso/output/ArtanOS-1.0.0.202612-beta-multilang-amd64.iso.asc
```

Anahtar kimliğini doğrudan da verebilirsiniz:

```bash
./scripts/iso-sign.sh security@artan.os
```

### 7.4 İmzanın Doğrulanması

Artan OS ortak anahtarına sahip herhangi bir makinede:

```bash
# Artan OS ortak anahtarını içe aktar (bir kez)
gpg --import ArtanOS-public-key.asc

# ISO'yu imzasıyla doğrula
make iso-verify
```

Başarılı doğrulama şu çıktıyı verir:

```
gpg: Good signature from "ArtanOS Core Team <security@artan.os>"
```

### 7.5 Dosyaların Dağıtımı

Bu üç dosyayı birlikte yayınlayın:
- `.iso` imaj dosyası
- `.iso.asc` ayrık imza dosyası
- `ArtanOS-public-key.asc` ortak anahtarı (veya bir anahtar sunucusuna yükleyin)

Kullanıcılar şu komutla doğrulama yapabilir:

```bash
gpg --verify ArtanOS-*.iso.asc ArtanOS-*.iso
```

---

## 8. Sanallaştırma ile Test (QEMU ve VirtualBox)

### QEMU ile Hızlı Test:
```bash
# Standart BIOS ile çalıştırma:
./scripts/run_qemu.sh

# OVMF ile UEFI modunda çalıştırma:
./scripts/run_qemu.sh --uefi

# Calamares kurulum testleri için 20GB test diskiyle açma:
./scripts/run_qemu.sh --disk
```

### VirtualBox ile Test:
- 4GB RAM, 2 vCPU ve 128MB VRAM ile 64-bit Debian sanal makinesi oluşturun.
- Grafik Kontrolcüsünü **VBoxSVGA** olarak ayarlayın.
- Üretilen ISO imajını optik sürücüye bağlayıp canlı oturumu başlatın.
