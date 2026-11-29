# Artan OS Sistem Gereksinimleri

Bu belge, **Artan OS 1.0.x** sürümünü **Vitre Masaüstü Ortamı (Vitre DE)** ve **Arvit Wayland bileştiricisi** ile çalıştırmak için gereken en düşük ve önerilen donanım özelliklerini listeler.

Artan OS, **Debian GNU/Linux 13 (Trixie)** tabanlıdır ve şu anda **64-bit x86 (`amd64` / `x86_64`)** canlı imajı olarak sunulmaktadır.

---

## 1. Kısa Özet

| Bileşen | En Düşük | Önerilen |
| :--- | :--- | :--- |
| **Mimari** | 64-bit x86 (`amd64` / `x86_64`) | 64-bit x86 (`amd64` / `x86_64`) |
| **İşlemci** | Herhangi bir x86-64 işlemci; en az 2 mantıksal çekirdek şiddetle önerilir | 2.0 GHz veya üzeri çift çekirdek (ağır çoklu görev için dört çekirdek) |
| **RAM** | **2 GB** (canlı oturum / hafif kullanım) | **4 GB** (geliştirme veya çok sayıda uygulama için 8 GB) |
| **Kurulum diski** | **8 GB** boş alan | **20 GB+** SSD (Btrfs anlık görüntüleri ve çok sayıda uygulama için 40 GB+) |
| **Canlı USB** | 4 GB USB 2.0 bellek | 8 GB USB 3.0 bellek |
| **Ekran kartı** | Mesa destekli GPU; donanım hızlandırma için GLES2 + EGL + DRM/KMS (llvmpipe yazılım geri dönüşü mevcut) | Mesa destekli Intel/AMD GPU (donanımsal GLES2) |
| **Ekran** | 1280 × 720 | 1920 × 1080 veya üzeri |
| **Ürün yazılımı (firmware)** | UEFI (Secure Boot kapalı) veya Legacy BIOS | UEFI |
| **Giriş birimi** | Klavye ve fare/touchpad | Standart PC klavyesi ve hassas touchpad/fare |
| **Ağ** | Çevrimdışı kullanım için isteğe bağlı | Linux çekirdeği tarafından desteklenen kablolu veya Wi-Fi adaptör |
| **Ses** | İsteğe bağlı | PipeWire uyumlu ses aygıtı |

> **Önemli:** Artan OS şu anda 32-bit (`i386`) veya ARM64 imajı sunmamaktadır. Desteklenen tek mimari `amd64`'tür.

---

## 2. İşlemci (CPU)

- SSE2 destekli 64-bit x86 işlemci gereklidir. Tüm `amd64` işlemciler bu koşulu karşılar.
- Tek çekirdekli bir işlemci canlı imajı açabilir; ancak Qt 6 / PySide6 masaüstü kabuğu, akrilik efektler ve çoklu görev için kabul edilebilir bir akıcılık adına en az **iki mantıksal çekirdek** gerekir.
- Günlük kullanım için 2.0 GHz veya üzeri çift çekirdekli işlemci önerilir. Video oynatma, ekran kaydı ve birden fazla Vitre uygulamasını aynı anda çalıştırma dört çekirdekten fayda görür.

---

## 3. Bellek (RAM)

| Kullanım | En Düşük | Önerilen |
| :--- | :---: | :---: |
| Canlı ISO / hafif masaüstü kullanımı | 2 GB | 4 GB |
| Günlük masaüstü, tarayıcı + ofis uygulamaları | 4 GB | 8 GB |
| Geliştirme, sanal makineler, video düzenleme | 8 GB | 16 GB |

Canlı ISO sistemi RAM'e yüklediği için 2 GB'ın altındaki bellek, yükleyicinin veya masaüstü oturumunun yanıt vermemesine ya da açılmamasına neden olabilir. Takas (swap) bölümü veya takas dosyası varsa kurulu sistem önerilen miktarın altında da çalışabilir; ancak performans belirgin şekilde düşer.

---

## 4. Depolama

### Canlı USB / DVD

- Güncel ISO yaklaşık **1.6 GB** boyutundadır.
- **4 GB veya daha büyük** bir USB bellek kullanın. Daha hızlı açılış ve kurulum için **8 GB USB 3.0** bellek önerilir.
- ISO'nun yazılması USB belleğin tamamındaki verileri siler.

### Kurulu sistem

- **En düşük:** 8 GB boş disk alanı.
- **Önerilen:** SSD üzerinde 20 GB veya daha fazlası.
- **Btrfs anlık görüntüleriyle:** 40 GB veya daha fazlası önerilir; çünkü varsayılan Btrfs düzeni (`@`, `@home`, `@snapshots`) anlık görüntüleri aynı dosya sisteminde tutar.
- Yükleyici yalnızca **4 GB ve üzeri** diskleri listeler; ancak bu kadar küçük bir disk tam kurulum için pratik değildir. En az 8 GB kullanın.

Yükleyici şu dosya sistemlerini destekler:

- **Btrfs** (varsayılan): `@`, `@home` ve `@snapshots` alt birimleri, `zstd` sıkıştırmasıyla.
- **ext4**: geleneksel tek kök bölümlü düzen.

> **Uyarı:** Yükleyici, seçilen diskte yeni bir GPT bölüm tablosu oluşturup diski biçimlendirir. **Seçilen diskteki tüm veriler silinir.** Kurulumdan önce dosyalarınızı yedekleyin.

---

## 5. Grafik (GPU)

Artan OS, GLES2 işleme hattına sahip **Arvit** Wayland bileştiricisini (wlroots 0.18) kullanır:

- Donanım hızlandırmalı işleme için **OpenGL ES 2.0**, **EGL** ve **DRM/KMS** destekli bir GPU gereklidir.
- **128 MB VRAM** pratik alt sınırdır. Tümleşik GPU'larda paylaşımlı sistem belleği kabul edilebilir.
- Mesa tarafından desteklenen **Intel** ve **AMD** GPU'lar kutudan çıktığı gibi çalışır.
- **NVIDIA** GPU'lar için tescilli sürücü gerekir; ilk açılıştan sonra **Vitre Sürücüler** uygulamasından kurulabilir.
- Uygun bir GPU sürücüsü yoksa Mesa **llvmpipe** yazılım işleme modu masaüstünü yine de başlatabilir. Bu modda akrilik bulanıklık devre dışıdır; animasyonlar ve performans belirgin şekilde düşer.
- **Akrilik buzlu cam bulanıklığı**, canlı pencere animasyonları ve donanımsal imleç için çalışan bir GLES2 sürücüsü gerekir.

---

## 6. Ekran

- **En düşük çözünürlük:** 1280 × 720.
- **Önerilen çözünürlük:** 1920 × 1080 veya üzeri.
- Vitre kabuğu modern geniş ekranlar için tasarlanmıştır. Çok küçük çözünürlüklerde paneller, pencereler veya uygulama başlatıcı sıkışık görünebilir.
- Çoklu monitör kurulumları bileştirici ve `wlr-randr` üzerinden desteklenir.
- HiDPI ölçeklendirme **Vitre Ayarlar → Ekran** bölümünden yapılabilir.

---

## 7. Ürün Yazılımı ve Önyükleme

- **UEFI:** 64-bit UEFI ürün yazılımı. Yükleyici FAT32 bir EFI Sistem Bölümü (ESP) oluşturur.
- **Legacy BIOS:** GRUB2 ve BIOS önyükleme bölümü üzerinden desteklenir.
- **Secure Boot:** Güncel canlı imaj imzasız bir GRUB/EFI yükleyicisi içerir ve Secure Boot ile imzalanmamıştır. Sistem açılmayı reddederse ürün yazılımı ayarlarından **Secure Boot**'u kapatın.
- **TPM:** Gerekli değildir.
- **Kurulum ortamı:** USB bellek veya DVD. USB'den önyükleme önerilir.

---

## 8. Ağ, Ses ve Çevre Birimleri

- **Ağ:** Açılış veya kurulum için gerekli değildir. Çevrimiçi güncellemeler, Vitre Mağaza ve ek sürücü/uygulama indirmeleri için internet bağlantısı gerekir. Kablolu Ethernet ve çoğu Intel/Realtek Wi-Fi adaptörü, imajda bulunan ürün yazılımı paketleriyle desteklenir.
- **Ses:** PipeWire ve WirePlumber imajda bulunur. Ses donanımı isteğe bağlıdır; masaüstü ses aygıtı olmadan da çalışır.
- **Bluetooth:** Adaptör algılandığında BlueZ üzerinden desteklenir.
- **Yazıcı/tarayıcı:** Temel imajın parçası değildir; gerekli Debian paketlerini ve sürücüleri paket yöneticisi üzerinden kurun.

---

## 9. Sanal Makineler

Artan OS sanal makinede çalıştırılabilir; ancak kullanılabilir bir masaüstü için donanım hızlandırması etkinleştirilmelidir:

| Hipervizör | Önerilen yapılandırma |
| :--- | :--- |
| **QEMU/KVM** (önerilen) | 4 GB RAM, 2–4 vCPU, 3D hızlandırmalı virtio-gpu, 20 GB sanal disk |
| **VirtualBox** | 4 GB RAM, 2 vCPU, 128 MB video belleği, 3D hızlandırma açık, 20 GB sanal disk |
| **VMware Workstation/Player** | 4 GB RAM, 2 vCPU, 3D hızlandırma açık, 20 GB sanal disk |

3D hızlandırma olmadan masaüstü yazılım işleme moduna düşer: açılabilir, ancak akrilik bulanıklık ve animasyonlar yavaşlar veya devre dışı kalır. İç içe (nested) Wayland oturumları ek yapılandırma gerektirebilir.

---

## 10. Geliştirme ve Derleme Gereksinimleri

Yukarıdaki gereksinimler Artan OS'u **çalıştırmayı** kapsar. ISO, Arvit bileştiricisi veya Debian paketlerini derlemek ek araçlar ve geliştirme kütüphaneleri gerektirir. Bakınız:

- [Derleme ve Paketleme Kılavuzu](BUILD.tr.md)
- [Geliştiriciye Başlangıç](development/GETTING_STARTED.tr.md)

---

## 11. Hızlı Donanım Kontrolü

Mevcut bir Linux sisteminde ilgili donanımı şu komutlarla inceleyebilirsiniz:

```bash
# CPU mimarisi ve çekirdek sayısı
lscpu | grep -E "Architecture|Model name|CPU\(s\)"

# RAM
free -h

# Diskler ve boş alan
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT

# Ekran kartı ve çekirdek sürücüsü
lspci -k | grep -A 3 -E "VGA|3D|Display"

# OpenGL ES / EGL yetenekleri (Mesa araçları kuruluysa)
eglinfo -B 2>/dev/null | head -n 40
```

`eglinfo` kurulu değilse:

```bash
sudo apt install mesa-utils-extra
```

---

## 12. Özet

| Senaryo | Pratik en düşük yapılandırma |
| :--- | :--- |
| Canlı ISO'yu sanal makinede deneme | 2 GB RAM, 2 vCPU, 8 GB sanal disk, 3D hızlandırma |
| Gerçek donanıma kurulum | 64-bit x86 işlemci, 4 GB RAM, 20 GB SSD, GLES2 GPU, 1280 × 720 ekran |
| Günlük sürücü olarak kullanım | 4–8 GB RAM, 40 GB+ SSD, dört çekirdekli işlemci, 1920 × 1080 ekran |

Uygulama uyumluluğu için [Debian Uyumluluğu](Compatibility.tr.md) belgesine, bileştirici mimarisi için [Arvit Bileştiricisi](COMPOSITOR.tr.md) belgesine bakabilirsiniz.
