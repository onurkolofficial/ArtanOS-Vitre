# 🔨 LinOS Derleme ve Paketleme Rehberi

Bu belge, LinOS masaüstü ortamının Debian `.deb` paketlerinin derlenmesi, Windows ortamında derleme adımları ve Live ISO imajının oluşturulması süreçlerini kapsar.

[🇬🇧 English version](BUILD.md)

---

## İçindekiler

- [Gereksinimler](#gereksinimler)
- [Geliştirme Ortamında Çalıştırma & Önizleme](#geliştirme-ortamında-çalıştırma--önizleme)
- [Debian Paketleri Derleme](#debian-paketleri-derleme)
- [Windows Ortamında Derleme ve Test](#windows-ortamında-derleme-ve-test)
- [Paket Bağımlılık Hiyerarşisi](#paket-bağımlılık-hiyerarşisi)
- [Paket Kurulumu](#paket-kurulumu)
- [Live ISO Oluşturma](#live-iso-oluşturma)
- [Sürüm Güncelleme](#sürüm-güncelleme)

---

## Gereksinimler

### Geliştirme ve Önizleme

| Bileşen | Minimum Sürüm |
| :--- | :--- |
| Python | 3.10+ |
| Node.js (isteğe bağlı) | 18+ (npm start canlı önizleme sunucusu için) |
| Web Tarayıcısı | Firefox 115+ / Chromium 120+ / Edge |
| İşletim Sistemi | Herhangi (Windows / Linux / macOS) |

### Debian Paketi Derleme

| Bileşen | Minimum Sürüm |
| :--- | :--- |
| Python | 3.10+ |
| İşletim Sistemi | Linux, Windows (yerel Python veya WSL2) |
| `ar` (isteğe bağlı) | binutils paketi — yoksa dahili Python ar arşivleyici kullanılır |

### Live ISO Oluşturma

| Bileşen | Açıklama |
| :--- | :--- |
| İşletim Sistemi | Debian 12+ veya Ubuntu 22.04+ (veya Windows üzerinde WSL2) |
| `live-build` | `sudo apt install live-build` |
| `debootstrap` | `sudo apt install debootstrap` |
| `xorriso` | `sudo apt install xorriso` |
| `squashfs-tools` | `sudo apt install squashfs-tools` |
| Root Yetkisi | ISO oluşturma için `sudo` gereklidir |

---

## Geliştirme Ortamında Çalıştırma & Önizleme

LinOS masaüstü ortamı geliştirme sırasında herhangi bir tarayıcıda önizlenebilir:

### Yöntem 1: Node.js Önizleme Sunucusu (Önerilen)

```bash
# Bağımlılık gerektirmeden dahili script ile başlatır
npm start
# veya
node scripts/preview.js
```

### Yöntem 2: Python Backend ile Başlatma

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

Tarayıcıda `http://127.0.0.1:8080/src/linos_shell/ui/index.html` adresinden arayüze erişilebilir.

---

## Debian Paketleri Derleme

LinOS modüler çoklu paket (multi-binary) mimarisine sahiptir. Tek bir komutla 10 bağımsız `.deb` paketi derlenir.

### Derleme Komutu

```bash
python3 scripts/build_deb.py            # veya: make deb / npm run build:deb
python3 scripts/build_deb.py --list     # Manifestodaki paketleri listele
python3 scripts/build_deb.py --only linos-terminal linos-files
```

Paket derleme ve bütünlük doğrulama testini çalıştırmak için:

```bash
python3 -m unittest tests.test_build -v   # veya: make test-build / npm run test:build
```

### Çıktı

Tüm paketler `dist/` klasörüne yazılır:

```
dist/
├── linos-desktop_1.0.0-1_all.deb         # 1. Meta paket (çekirdek masaüstü & shell)
├── linos-terminal_1.0.0-1_all.deb        # 2. Web Terminal emülatörü
├── linos-settings_1.0.0-1_all.deb        # 3. Kontrol ve Ayarlar merkezi
├── linos-store_1.0.0-1_all.deb           # 4. LinOS Yazılım Mağazası
├── linos-files_1.0.0-1_all.deb           # 5. Dosya Yöneticisi
├── linos-sysmon_1.0.0-1_all.deb          # 6. Sistem Kaynak Monitörü
├── linos-calculator_1.0.0-1_all.deb      # 7. Hesap Makinesi
├── linos-text-editor_1.0.0-1_all.deb     # 8. Metin ve Kod Editörü
├── linos-web-browser_1.0.0-1_all.deb     # 9. Web Tarayıcısı
└── linos-driver-manager_1.0.0-1_all.deb  # 10. Sürücü Yöneticisi (GPU / Donanım)
```

---

## Windows Ortamında Derleme ve Test

LinOS paketlerini Windows işletim sisteminde derlemek ve test etmek için iki pratik yöntem mevcuttur:

### Yöntem A: Doğrudan Windows (Yerel Python ile)

`scripts/build_deb.py` derleyicisi ve `tests/test_build.py` doğrulama testleri platformdan bağımsız (pure Python) olarak tasarlanmıştır. Sistemde `ar` ikili dosyası bulunmasa bile dahili Python arşivleyici devreye girerek geçerli `.deb` paketleri üretir.

1. **Terminali Açın** (PowerShell veya Windows Terminal):
   ```powershell
   cd c:\Onur\_LinOS_Linux
   ```

2. **Paketleri Derleyin:**
   ```powershell
   python scripts/build_deb.py
   ```

3. **Derleme ve Bütünlük Testini Çalıştırın:**
   ```powershell
   python -m unittest tests.test_build -v
   ```

4. **Çıktıları İnceleyin:**
   ```powershell
   Get-ChildItem dist\*.deb
   ```

### Yöntem B: Windows Subsystem for Linux (WSL2) ile

Eğer Debian paketlerini test etmek veya Live ISO imajı derlemek istiyorsanız WSL2 (Debian / Ubuntu) kullanabilirsiniz:

1. **WSL Terminalini Başlatın:**
   ```powershell
   wsl -d Debian
   # veya
   wsl -d Ubuntu
   ```

2. **Proje Dizinine Geçin:**
   ```bash
   cd /mnt/c/Onur/_LinOS_Linux
   ```

3. **Gerekli Paketleri Yükleyin:**
   ```bash
   sudo apt update
   sudo apt install -y python3 binutils live-build debootstrap xorriso squashfs-tools
   ```

4. **Paketleri Derleyin:**
   ```bash
   python3 scripts/build_deb.py
   ```

5. **Paket İçeriklerini Doğrulayın:**
   ```bash
   dpkg-deb -c dist/linos-desktop_1.0.0-1_all.deb
   dpkg-deb -I dist/linos-driver-manager_1.0.0-1_all.deb
   dpkg-deb -I dist/linos-web-browser_1.0.0-1_all.deb
   ```

6. **Live ISO Derleyin (WSL2 içinde):**
   ```bash
   cd build-iso
   sudo ./build.sh
   ```

---

## Paket Bağımlılık Hiyerarşisi

```
linos-desktop (Meta Paket)
├── Depends: linos-terminal
├── Depends: linos-settings
├── Depends: linos-store
├── Depends: linos-files
├── Depends: linos-sysmon
├── Depends: linos-calculator
├── Depends: linos-text-editor
├── Depends: linos-web-browser
├── Depends: linos-driver-manager
├── Depends: labwc | wayfire | sway
├── Depends: pipewire, wireplumber
├── Depends: network-manager, bluez, upower
└── Depends: fonts-inter | fonts-dejavu
```

`linos-desktop` kurulduğunda tüm LinOS uygulamaları ve Wayland masaüstü bileşenleri otomatik olarak yüklenir. İstenirse her uygulama tek başına bağımsız olarak da kurulabilir.

---

## Paket Kurulumu

Debian veya Debian tabanlı bir Linux dağıtımında:

```bash
# Tüm LinOS masaüstü ortamını kur (meta paket)
sudo dpkg -i dist/linos-desktop_1.0.0-1_all.deb
sudo apt-get install -f    # Eksik bağımlılıkları tamamla

# Veya tek bir bağımsız uygulamayı kur
sudo dpkg -i dist/linos-web-browser_1.0.0-1_all.deb
sudo dpkg -i dist/linos-driver-manager_1.0.0-1_all.deb
```

### Kurulum Yolları

| Kaynak | Hedef Dizin |
| :--- | :--- |
| `src/` , `config/` | `/usr/lib/linos/` |
| `wallpapers/*` | `/usr/share/backgrounds/linos/` |
| `config/bin/linos-*` | `/usr/bin/` |
| `config/xdg/applications/*.desktop` | `/usr/share/applications/` |
| `config/xdg/linos-session.desktop` | `/usr/share/wayland-sessions/` |
| `config/wayland/linos-session` | `/usr/bin/` |

---

## Live ISO Oluşturma

LinOS, `live-build` aracı ile doğrudan USB veya sanal makinede çalışabilen bootable Live ISO imajı üretir.

### Derleme Adımları (Linux / WSL2)

```bash
cd build-iso

# İsteğe bağlı: Önceki derleme kalıntılarını temizle
sudo ./build.sh clean

# ISO derlemesini başlat
sudo ./build.sh
```

> [!NOTE]
> **WSL2 (Windows Subsystem for Linux) Kullanıcıları İçin Önemli:**
> Debian `debootstrap` ve `live-build`, Linux aygıt düğümleri (`mknod` e.g. `/dev/null`) ve POSIX dosya izinleri gerektirir. Windows dosya sistemi (`/mnt/c/...`) aygıt düğümlerini desteklemez ve `/tmp` bazı WSL dağıtımlarında `nodev` ile bağlıdır.
> `build.sh` betiği bu durumu otomatik olarak algılar ve derleme çalışma alanını yerel Linux ext4 kök dosya sistemine (`/var/tmp/linos-iso-work`) yönlendirir. Ayrıca `gpgv` ve `debian-archive-keyring` doğrulamasını entegre eder. Derleme tamamlandığında üretilen `.iso` dosyası doğrudan projenin `build-iso/output/` klasörüne taşınır.

### ISO Derleme Aşamaları:
1. Debian Bookworm minimal `debootstrap` taban sistemi hazırlar.
2. `package-list.chroot` dosyasındaki paketleri kurar.
3. LinOS masaüstü kabuğunu, modüler uygulamalarını, duvar kağıtlarını ve oturum yöneticisini entegre eder.
4. `linos` kullanıcısını oluşturup otomatik oturum açmayı yapılandırır.
5. Hybrid BIOS + UEFI boot destekli ISO imajı derler.

### ISO Çıktısı

```
build-iso/output/LinOS-1.0-amd64.iso
```

---

## 🖥️ QEMU ile Canlı Test

Derlenen Live ISO imajını QEMU sanal makinesinde test etmek için hazır test betiklerini kullanabilirsiniz:

### Linux / WSL2 Üzerinden Test:

```bash
# Otomatik KVM ivmelendirmeli test başlatıcı
./scripts/run_qemu.sh

# Özel RAM ve CPU parametreleri ile:
RAM=8192 CORES=6 ./scripts/run_qemu.sh

# Calamares kurulum testi için 20GB sanal disk ile:
./scripts/run_qemu.sh --disk

# UEFI boot testi için:
./scripts/run_qemu.sh --uefi
```

### Windows (PowerShell) Üzerinden Test:

```powershell
# Windows üzerinde QEMU başlatıcı (WHPX / TCG ivmelendirmeli)
.\scripts\run_qemu.ps1

# Özel parametrelerle:
.\scripts\run_qemu.ps1 -RamMB 8192 -Cores 6 -CreateDisk
```

---

## Sürüm Güncelleme

Proje sürümünün tek kaynağı `package.json` dosyasındaki `version` alanıdır.
Hem `scripts/build_deb.py` (`.deb` paketleri `x.y.z-1` olarak) hem de `build-iso/build.sh`
(ISO imaj adı `LinOS-x.y-amd64.iso` olarak) sürümü buradan otomatik okur:

```json
// package.json
{ "version": "1.0.0" }   // ← Yeni sürüm numarası buraya
```

`debian/changelog` dosyasını da güncelleyin:

```
linos-desktop (1.0.1-1) trixie; urgency=medium

  * linos-web-browser ve linos-driver-manager paketleri eklendi.
  * Hızlı ayarlar ve bildirim ikonu güncellemeleri.

 -- LinOS Core Team <dev@linos.org>  Mon, 24 Aug 2026 00:00:00 +0300
```
