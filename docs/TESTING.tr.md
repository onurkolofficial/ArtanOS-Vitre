# 🧪 Artan Linux ve Vitre DE Test Stratejisi ve Doğrulama Kılavuzu

Bu doküman; Artan Linux işletim sistemi ve Vitre DE masaüstü ortamının test mimarisini, 108 adet otomatik birim testini, donanım servis sahte (mock) katmanını ve kalite güvence süreçlerini kapsar.

[🇬🇧 English version](TESTING.md)

---

## İçindekiler

- [1. Test Felsefesi ve Mimari](#1-test-felsefesi-ve-mimari)
- [2. Otomatik Birim Test Paketi (108 Test)](#2-otomatik-birim-test-paketi-108-test)
- [3. Test Modüllerinin Dağılımı](#3-test-modüllerinin-dağılımı)
- [4. Otomatik Testleri Çalıştırma](#4-otomatik-testleri-çalıştırma)
- [5. Donanım Servis Sahteleme (Mock) ve Yedek Katmanı](#5-donanım-servis-sahteleme-mock-ve-yedek-katmanı)
- [6. Paket Derleme ve Bütünlük Doğrulaması](#6-paket-derleme-ve-bütünlük-doğrulaması)
- [7. Manuel Arayüz Doğrulama Kontrol Listesi](#7-manuel-arayüz-doğrulama-kontrol-listesi)
- [8. Yeni Birim Testi Yazma Kılavuzu](#8-yeni-birim-testi-yazma-kılavuzu)
- [9. Performans Ölçümü (`perf_probe.py`)](#9-performans-ölçümü-perf_probepy)

---

## 1. Test Felsefesi ve Mimari

Vitre Masaüstü Ortamı, **çalışan bir görüntü sunucusuna veya fiziksel Linux donanımına ihtiyaç duymadan %100 test edilebilir** şekilde tasarlanmıştır.

### Test Mimarisi

```
┌─────────────────────────────────────────────────────────────┐
│                   Vitre DE Test Altyapısı                   │
├─────────────────────────────────────────────────────────────┤
│  1. PySide6 Başsız (Headless Offscreen) Test Ortamı         │
│     (Offscreen platform eklentili QApplication)             │
├─────────────────────────────────────────────────────────────┤
│  2. Otomatik Python Birim Testleri (108 Test)               │
│     ├── Pencere Yöneticisi ve Geometri Testleri             │
│     ├── Modüler Uygulamalar (Ayarlar, Terminal, Dosyalar…)  │
│     ├── Donanım Servisleri ve D-Bus Soyutlama Testleri      │
│     ├── PAM Kimlik Doğrulama ve Oturum Kilidi Testleri      │
│     ├── GRUB2 ve Plymouth Tema Varlıkları Doğrulaması       │
│     └── Debian Paket (.deb) Yapısı Bütünlük Testleri        │
├─────────────────────────────────────────────────────────────┤
│  3. Etkileşimli ve Sanal Makine Testleri                    │
│     ├── Geliştirme Önizleme Modu (make preview)             │
│     └── QEMU Sanal Makine Canlı ISO Testi (make qemu-uefi)  │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Otomatik Birim Test Paketi (108 Test)

Test paketi, sistemin tüm alt birimlerini yaklaşık 2 dakika içinde doğrulayan **108 adet otomatik birim testi** içerir:

```bash
python3 -m unittest discover -s tests -v
# Ran 108 tests in ~110s -> OK
```

---

## 3. Test Modüllerinin Dağılımı

| Test Dosyası | Test Sayısı | Hedef Alt Sistem | Temel Doğrulamalar |
| :--- | :---: | :--- | :--- |
| **`test_window_manager.py`** | 10 | `VitreWindowManager` | Z-sıralaması, aktif odak, çift/tek panel kaplama geometrisi, 2D sürükleyerek kaydırma, kenar boyutlandırma, dock küçültme/geri yükleme |
| **`test_widgets.py`** | 20 | `vitre_shell/widgets.py` | Üst/Alt paneller, BrandButton (`artan`), Dock yakınlaştırma, Hızlı Karolar, Durum Hapı, Uçuş menüleri, OSD, `SvgIconHelper` |
| **`test_settings.py`** | 16 | `vitre_settings/` | 11 Kategori görünümü, Ekran tuvali, canlı tema değişimi, bulanıklık kaydırıcısı, ses kontrolleri, kullanıcı ayarları |
| **`test_terminal.py`** | 7 | `vitre_terminal/` | ANSI VT100 ayrıştırıcısı, imleç konumu, SGR biçimleri, ekran tamponu, sekme çubuğu, panel bölücü, 8 tema |
| **`test_files.py`** | 7 | `vitre_files/` | Konumlar kenar çubuğu, kırıntı gezinme çubuğu, ızgara/liste görünüm değişimi, MIME ikonları, yol çözümleme |
| **`test_store.py`** | 4 | `vitre_store/` | 7 Kategori kataloğu, arama dizini, eşzamansız APT paket yöneticisi, mağaza kartları |
| **`test_auth_and_lock.py`** | 10 | `auth_service.py` & Kilit | PAM `libpam.so.0` kimlik doğrulama, kullanıcı listeleme, parola değiştirme, `LockScreenOverlay`, `UsersView` |
| **`test_services.py`** | 3 | Çekirdek Servisler | ServiceBridge yaşam döngüsü, olay veri yolu yayın/abone, servis içe aktarımları |
| **`test_services_and_settings.py`** | 7 | Donanım Katmanı | Ses, Ağ, Pil, Bluetooth, Parlaklık, Duvar Kağıdı ve Sistem Bilgisi tekilleri |
| **`test_boot_splash.py`** | 4 | Plymouth Animasyonu | `artan.plymouth`, `artan.script` sözdizimi, 36 döner yükleyici karesi, `BootSplashScreen` çizimi |
| **`test_grub.py`** | 7 | GRUB2 Teması ve Kimlikler | 9-dilim cam kart dilimleri, dairesel boot ikonları, `artan-theme.cfg`, birleşik BIOS/UEFI `grub.cfg`, `/etc/os-release` |
| **`test_build.py`** | 13 | Debian Paketleme | `scripts/build_deb.py`, 7 adet `.deb` paket çıktısı, tar/ar arşiv geçerliliği, `debian/control` alanları |
| **`test_arvit.py`** | 18 | Arvit Bileştirici (statik) | wlroots 0.18 API yüzeyi, bileştiricide Alt+Tab yakalama yok, dayatılan mod yok, oturum sırası, ölümcül olmayan ISO kancası, Xwayland, ölçek/tak-çıkar, kilit/boşta, çökme muhasebesi, protokol başlığı üretimi |

---

## 4. Otomatik Testleri Çalıştırma

### Tüm Test Paketini Çalıştırma

```bash
# Makefile ile
make test

# Veya unittest doğrudan:
python3 -m unittest discover -s tests -v
```

### Belirli Test Modüllerini Çalıştırma

```bash
# Pencere Yöneticisi ve Kabuk Bileşenleri:
python3 -m unittest tests/test_window_manager.py tests/test_widgets.py -v

# Modüler Uygulamalar:
python3 -m unittest tests/test_settings.py tests/test_terminal.py tests/test_files.py tests/test_store.py -v

# Kimlik Doğrulama, Servisler ve Donanım:
python3 -m unittest tests/test_auth_and_lock.py tests/test_services_and_settings.py -v

# GRUB, Plymouth ve Debian Paketleme:
python3 -m unittest tests/test_grub.py tests/test_boot_splash.py tests/test_build.py -v
```

---

## 5. Donanım Servis Sahteleme (Mock) ve Yedek Katmanı

Testler çalıştırılırken veya Linux dışı platformlarda (Windows/macOS ya da CI sunucuları) geliştirme yapılırken donanım servisleri güvenli sahte modlara geçer:

- **AudioService**: PipeWire veya `wpctl` çalışmadığında sanal ses seviyesi (%0-100) ve sessize alma simülasyonu uygular.
- **NetworkService**: `NetworkManager` bulunmadığında sanal Wi-Fi erişim noktaları ve simüle edilmiş Ethernet durumu döner.
- **BatteryService**: UPower D-Bus arayüzüne ulaşılamadığında %95 dolu şarjlı ve prize takılı pil simüle eder.
- **AuthService**: `libpam.so.0` kütüphanesi yüklenemediğinde test hesaplarını (`artan`, `1234`, `admin`) güvenle doğrular.

---

## 6. Paket Derleme ve Bütünlük Doğrulaması

`tests/test_build.py` modülü, 7 Debian paketinin tamamını otomatik derleyerek doğrular:

```bash
python3 -m unittest tests.test_build -v
```

Yapılan kontroller:
1. **Arşiv Başlıkları**: Debian ikili `2.0` paket biçimi ve `debian-binary`, `control.tar.gz`, `data.tar.xz` arşiv üyeleri.
2. **Denetim Dosyaları**: `Package`, `Version`, `Architecture`, `Maintainer`, `Depends` ve `Description` alanlarının doğruluğu.
3. **Veri Hiyerarşisi**: Yürütülebilir dosyaların `/usr/bin/`, masaüstü kısayollarının `/usr/share/applications/` ve ana kütüphanelerin `/usr/lib/artan/` altına yerleştirilmesi.

---

## 7. Manuel Arayüz Doğrulama Kontrol Listesi

Geliştirme önizleme modunda (`make preview`) arayüz değişikliklerini test ederken:

| Alan | Eylem | Beklenen Sonuç |
| :--- | :--- | :--- |
| **Tema Değişimi** | Hızlı Ayarlar'da Koyu/Açık butonuna tıklama | Tüm paneller, dock ve açık pencereler HSL renklerini anında günceller |
| **Pencere Taşıyıcı** | Ayarlar, Terminal, Dosyalar ve Mağaza'yı açma | Pencereler akrilik cam kapsayıcı içinde açılır, tıklanan pencere öne geçer |
| **Boyutlandırma** | 8 kenar tutamacından herhangi birini sürükleme | Pencere pürüzsüzce yeniden boyutlandırılır ve içeriği uyarlanır |
| **Dock Yakınlaştırma** | İmleci dock simgeleri üzerine getirme | Simgeler parabolik büyüme animasyonuyla ölçeklenir |
| **Uygulama Arama** | Uygulama Menüsü'nü açıp arama yapma | Uygulama listesi canlı olarak filtrelenir |
| **Kilit Ekranı** | Super+L ile veya oturum menüsünden kilitleme | Buzlu cam kilit ekranı belirir; parola ile oturum açılır |
| **Alt+Tab Sahipliği** | Açık pencerelerle Alt+Tab (canlı ISO) | Vitre değiştirici katmanı açılır; yabancı seçici görünmez |
| **VM Çözünürlüğü** | VirtualBox/QEMU penceresini boyutlandırma | Masaüstü pencereyi kayma/kesilme olmadan izler |
| **Animasyon Akıcılığı** | Uçuş menüleri, pencere sürükleme, Alt+Tab | Kaydırmalar akıcı kalır; bulanıklık görünümü değişmez (VM'de yalnızca opaklık geçişi atlanır) |

---

## 8. Yeni Birim Testi Yazma Kılavuzu

Yeni test sınıfları `unittest.TestCase` sınıfından türemeli ve başsız `QApplication` şablonunu izlemelidir:

```python
import unittest
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

class TestYeniOzellik(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Başsız (offscreen) QApplication örneği oluşturulur
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_bilesen_davranisi(self):
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        
        theme = Theme(config)
        self.assertIsNotNone(theme.accent)
        self.assertTrue(theme.accent.startswith("#"))

if __name__ == "__main__":
    unittest.main()
```

---

## 9. Performans Ölçümü (`perf_probe.py`)

`scripts/perf_probe.py` betiği, Faz 0 / Faz 1 optimizasyonlarını PySide6 veya görüntü sunucusu gerektirmeden doğrular — performans değişikliklerinden önce/sonra çalıştırın:

```bash
python3 scripts/perf_probe.py
# Faz0 aktif: EVET
# Faz1 aktif: EVET

# Önce/sonra karşılaştırma için makinece okunabilir çıktı:
python3 scripts/perf_probe.py --json
```

Kontroller:

| Kontrol | Kanıtladığı şey |
| :--- | :--- |
| `system_info_cold_ms` / `warm_ms` / `cached` | Statik sistem bilgisi önbelleği çalışıyor (sıcak `get_stats()` ≈ 0ms) |
| `bridge_fast_poll_ms` / `bridge_slow_poll_ms` / `split_poll` | Bölünmüş yoklama aktif (1 sn hafif / 3 sn ağır) |
| `blur_working_max_dim` / `blur_passes` | Kapaklı bulanıklık çalışma çözünürlüğü yapılandırılmış |
| `noise_tile_cache`, `blur_debounce` | Önceden döşenmiş gürültü + gecikmeli bulanıklık üretimi mevcut |
| `icon_cache`, `snapshot_diff`, `widget_state_guards`, `anim_low_end` | Faz 1 korumaları ve düşük-seviye animasyon modu mevcut |

Servis `refresh()` süreleri (`audio` / `network` / `battery`) de ölçülür; sıcak yoldaki gerilemeler hemen görünür.
