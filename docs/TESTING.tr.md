# 🧪 Artan Linux ve Vitre DE Test Stratejisi ve Doğrulama Kılavuzu

Bu doküman; Artan Linux işletim sistemi ve Vitre DE masaüstü ortamının test mimarisini, 86 dosyada 889 adet otomatik birim testini, donanım servis sahte (mock) katmanını ve kalite güvence süreçlerini kapsar.

[🇬🇧 English version](TESTING.md)

---

## İçindekiler

- [1. Test Felsefesi ve Mimari](#1-test-felsefesi-ve-mimari)
- [2. Otomatik Birim Test Paketi (889 Test)](#2-otomatik-birim-test-paketi)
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
│  2. Otomatik Python Birim Testleri (889 test / 86 dosya)    │
│     ├── Kabuk İçi Pencere Yöneticisi ve Geometri Testleri   │
│     ├── Üst Düzey Uygulama Yaşam Döngüsü (başlat/bağla)     │
│     ├── Modüler Uygulamalar (Ayarlar, Terminal, Dosyalar...)│
│     ├── Donanım Servisleri ve D-Bus Soyutlama Testleri      │
│     ├── PAM Kimlik Doğrulama ve Oturum Kilidi Testleri      │
│     ├── GRUB2 ve Plymouth Tema Varlıkları Doğrulaması       │
│     ├── Debian Paket (.deb) Yapısı Bütünlük Testleri        │
├─────────────────────────────────────────────────────────────┤
│  3. Etkileşimli ve Sanal Makine Testleri                    │
│     ├── Geliştirme Önizleme Modu (make preview)             │
│     ├── QEMU Sanal Makine Canlı ISO Testi (make qemu-uefi)  │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Otomatik Birim Test Paketi

Test paketi; 18 yerel uygulamanın tamamını, kabuk mimarisini, üst düzey uygulama yaşam döngüsünü, Arvit bileştiricisini, sistem servislerini, önyükleyicileri ve Debian paketlemesini yaklaşık 2 dakika içinde doğrular:

```bash
# Bellek optimizasyonlu yürütücü ile testleri çalıştırın:
make test
# veya:
python3 scripts/run_tests.py
# veya doğrudan unittest ile:
python3 -m unittest discover -s tests -v
```

---

## 3. Test Modüllerinin Dağılımı

| Test Dosyası | Hedef Alt Sistem | Temel Doğrulamalar |
| :--- | :--- | :--- |
| **`test_window_manager.py`** | `VitreWindowManager` | Z-sıralaması, aktif odak, çift/tek panel kaplama geometrisi, 2D sürükleyerek kaydırma, kenar boyutlandırma, dock küçültme/geri yükleme |
| **`test_toplevel_apps.py`** | `services/toplevel_apps.py` | Uygulama kaydı bütünlüğü (ağaçtaki her uygulamanın kayıtlı olması), kimlik/Exec dizesi normalleştirme, `entry_point()` çözümlemesi, `/proc` üzerinden çalışma tespiti, `is_running()`; gömülü yolun yalnızca yabancı uygulamalar için erişilebilir olduğunu doğrular |
| **`test_window_switcher.py`** | Alt+Tab katmanı | Bileştiricinin bildirdiği `ExternalWindowItem` kayıtlarının kabuk içi `VitreWindowContainer` pencereleriyle birleştirilmesi |
| **`test_widgets.py`** | `vitre_shell/widgets.py` | Üst/Alt paneller, BrandButton (`artan`), Dock yakınlaştırma, Hızlı Karolar, Durum Hapı, Uçuş menüleri, OSD, `SvgIconHelper` |
| **`test_settings.py`** | `vitre_settings/` | 11 Kategori görünümü, Ekran tuvali, canlı tema değişimi, bulanıklık kaydırıcısı, ses kontrolleri, kullanıcı ayarları, Türkçe çeviri uyumu |
| **`test_terminal.py`** | `vitre_terminal/` | ANSI VT100 ayrıştırıcısı, imleç konumu, SGR biçimleri, ekran tamponu, sekme çubuğu, panel bölücü, 8 tema |
| **`test_files.py`** | `vitre_files/` | Konumlar kenar çubuğu, kırıntı gezinme çubuğu, ızgara/liste görünüm değişimi, MIME ikonları, yol çözümleme |
| **`test_store.py`** | `vitre_store/` | 7 Kategori kataloğu, arama dizini, eşzamansız APT paket yöneticisi, mağaza kartları |
| **`test_sysman.py`** | `vitre_sysman/` | Canlı CPU/RAM izleme, süreç listeleme, servis yönetimi, otomatik başlangıç denetimi |
| **`test_archive.py`** | `vitre_archive/` | ZIP, TAR, 7Z, RAR çıkarma, ISO kalıpları, AES parola diyalogları, QProgressDialog, masaüstü sağ tık menü entegrasyonu |
| **`test_debinstaller.py`** | `vitre_debinstaller/` | Debian (.deb) paket ayrıştırma, kontrol metaverileri, bağımlılık ağacı, durum çözümleme, sürüm karşılaştırması |
| **`test_quickstart_app.py`**| `vitre_quickstart/` | Masaüstü turu, karşılama sihirbazı, 16 yerel uygulama başlatıcısı, yardım merkezi |
| **`test_calculator_app.py`**| `vitre_calculator/` | Standart ve Bilimsel hesaplama motorları, işlem geçmişi, trigonometri, üslü sayılar |
| **`test_clock.py`** | `vitre_clock/` | Zaman dilimi aramalı Dünya Saati, erteleme özellikli alarmlar, hassas kronometre, geri sayım sayacı |
| **`test_camera.py`** | `vitre_camera/` | Kamera vizörü, fotoğraf çekimi, video kaydı, kompozisyon ızgarası, kamera aygıtı seçimi |
| **`test_mail_app.py`** | `vitre_mail/` | Outlook, Gmail, IMAP/SMTP, 3 panelli yerleşim, ileti yazma penceresi, ekler |
| **`test_notepad_app.py`** | `vitre_notepad/` | Zengin metin biçimlendirmesi, anlık Markdown önizlemesi, sözcük istatistikleri, tipografi |
| **`test_photos_app.py`** | `vitre_photos/` | Alt-piksel yakınlaştırma, film şeridi, slayt gösterisi, EXIF denetimi, kırpma, filtreler |
| **`test_videos_app.py`** | `vitre_videos/` | Donanım hızlandırmalı video oynatımı, çoklu ses ve altyazı desteği, çalma listeleri |
| **`test_diskman.py`** | `vitre_diskman/` | Bölümleme, formatlama (ext4, NTFS, FAT32, Btrfs), bağlama yönetimi, USB kalıp yazıcı |
| **`test_drivers_i18n.py`** | `vitre_drivers/` | Sürücü kurulumu, kategorize GPU görünümleri, canlı GPU telemetrisi |
| **`test_screcorder_launch.py`**| `vitre_screcorder/` | Ekran kaydedici üst HUD çubuğu, alan seçimi, ekran görüntüsü yakalama |
| **`test_vitre_locales.py`** | `vitre_locales/` | 36 dilli GNU gettext katalogları, geri dönüş hiyerarşisi, dinamik çalışma zamanı yeniden çevirisi |
| **`test_auth_and_lock.py`** | `auth_service.py` & Kilit | PAM `libpam.so.0` kimlik doğrulama, kullanıcı listeleme, parola değiştirme, `LockScreenOverlay`, `UsersView` |
| **`test_services.py`** | Çekirdek Servisler | ServiceBridge yaşam döngüsü, olay veri yolu yayın/abone, servis içe aktarımları |
| **`test_services_and_settings.py`** | Donanım Katmanı | Ses, Ağ, Pil, Bluetooth, Parlaklık, Duvar Kağıdı ve Sistem Bilgisi tekilleri |
| **`test_boot_splash.py`** | Plymouth Animasyonu | `artan.plymouth`, `artan.script` sözdizimi, 36 döner yükleyici karesi, `BootSplashScreen` çizimi |
| **`test_grub.py`** | GRUB2 Teması ve Kimlikler | 9-dilim cam kart dilimleri, dairesel boot ikonları, `artan-theme.cfg`, birleşik BIOS/UEFI `grub.cfg`, `/etc/os-release` |
| **`test_build.py`** | Debian Paketleme | `scripts/build_deb.py`, 21 adet `.deb` paket çıktısı, tar/ar arşiv geçerliliği, `debian/control` alanları |
| **`test_arvit.py`** | Arvit Bileştirici (statik) | 80 statik kontrol: wlroots 0.18 C API, bulanıklık hattı, animasyonlar, kare bütçeleri, güvenlik sertleştirmesi, çoklu GPU |

---

## 4. Otomatik Testleri Çalıştırma

### Tüm Test Paketini Çalıştırma

```bash
# Makefile ile (bellek optimizasyonlu yürütücü)
make test

# Veya hızlı test yürütücü betiği ile:
python3 scripts/run_tests.py

# Veya unittest doğrudan:
python3 -m unittest discover -s tests -v
```

### Belirli Test Modüllerini Çalıştırma

```bash
# Yerel Uygulamaları Test Etme:
python3 -m unittest tests/test_archive.py tests/test_debinstaller.py tests/test_quickstart_app.py -v

# Pencere Yöneticisi ve Kabuk Bileşenleri:
python3 -m unittest tests/test_window_manager.py tests/test_widgets.py -v

# Arvit Bileştiricisi:
python3 -m unittest tests/test_arvit.py -v

# Ayarlar ve Yerelleştirme:
python3 -m unittest tests/test_settings.py tests/test_vitre_locales.py -v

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

`tests/test_build.py` modülü, 21 Debian paketinin tamamını otomatik derleyerek doğrular:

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
| **Tema Değişimi** | Hızlı Ayarlar'da Koyu/Açık butonuna tıklama | Tüm kabuk panelleri, dock ve kabuk içi alt pencereler HSL renklerini anında günceller |
| **Uygulama Başlatma** | Ayarlar, Terminal, Dosyalar ve Mağaza'yı dock'tan açma | Her uygulama kendi süreci olarak başlar ve bileştirici üst düzey penceresi eşler; dock'ta çalışma göstergesi görünür |
| **Başlık Çubuğu Sürükleme** | Bir uygulama penceresini başlık çubuğundan sürükleme | Uygulama `BEGINMOVE` gönderir, bileştirici yüzeyi pürüzsüzce taşır |
| **Pencere Odağı** | İki uygulama penceresi arasında tıklama | Bileştirici tıklanan pencereyi öne getirir; görev çubuğu odaklanan uygulamayı izler |
| **Küçültme / Geri Yükleme** | Bir uygulamayı görev çubuğundan küçültüp dock simgesine tıklama | Pencere gizlenir, ardından öne geri döner (ikinci tıklama yeniden küçültür) |
| **Dock Yakınlaştırma** | İmleci dock simgeleri üzerine getirme | Simgeler parabolik büyüme animasyonuyla ölçeklenir |
| **Dock Önizleme** | Çalışan bir uygulama simgesinin üzerine gelme (canlı ISO) | `THUMB:` ile canlı küçük resim alınır ve uygulama pencereleri görünür kalırken önizleme onların üstünde açılır |
| **Sabitlenmemiş Uygulama Simgesi** | Dock'a sabitlenmemiş bir uygulamayı açıp kapatma | Açıkken simgesi çalışma noktasıyla görünür, kapanınca kaybolur. Ağ yöneticisi gibi yabancı (X11) bir uygulama için de aynısı geçerli |
| **Kabuk Menüleri Uygulamaların Üstünde** | Bir uygulama tam ekranken saat, hızlı ayarlar ve başlatıcıyı açma | Uygulamalar gizlenir, arkaplan bulanıklaşır, menü okunur; menü kapanınca pencereler geri gelir |
| **Alt+Tab Uygulamaların Üstünde** | Uygulama odaktayken Alt+Tab | Değiştirici uygulamanın üstünde, küçük resimleriyle birlikte çizilir; Alt bırakılınca seçilen pencere odaklanır |
| **Sürükleme Sırasında Buzlu Cam** | Bir uygulama penceresini başlık çubuğundan sürükleme (canlı ISO) | Bulanık arkaplan parça parça değil, tek parça olarak pencereyi izler |
| **Buzlu Cam Odak Halkası** | İki uygulama penceresi arasında tıklama | Odaklanan pencere vurgu kenarlığını ve geniş gölgeyi alır, diğeri ince nötr kenarlığı |
| **Canlı Arkaplan** | Bir uygulama penceresi açıkken Ayarlar'dan duvar kağıdını değiştirme | O pencerenin buzlu cam arkaplanı bir saniye içinde yeni duvar kağıdına geçer, pencereye dokunmaya gerek kalmaz |
| **Ayarlar'dan Duvar Kağıdı** | Ayarlar uygulamasından duvar kağıdını değiştirme | Masaüstü yeniden başlatmadan duvar kağıdına geçer |
| **Boyutlandırma** | Pencere kenarından veya köşesinden sürükleme | Bileştirici tarafında boyutlandırma, içerik pürüzsüzce uyarlanır |
| **Uygulama Arama** | Uygulama Menüsü'nü açıp arama yapma | Uygulama listesi canlı olarak filtrelenir |
| **Kilit Ekranı** | Super+L ile veya oturum menüsünden kilitleme | Buzlu cam kilit ekranı belirir; parola ile oturum açılır |
| **Alt+Tab Sahipliği** | Açık pencerelerle Alt+Tab (canlı ISO) | Vitre değiştirici katmanı açılır ve uygulama üst düzey pencerelerini listeler; yabancı seçici görünmez |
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
