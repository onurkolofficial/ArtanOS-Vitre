# 🧪 LinOS Test Stratejisi ve Rehberi

Bu belge, LinOS masaüstü ortamının test stratejisini, mevcut birim testlerini, manuel doğrulama adımlarını ve yeni test yazma rehberini kapsar.

[🇬🇧 English version](TESTING.md)

---

## İçindekiler

- [Test Mimarisi](#test-mimarisi)
- [Canlı UI Testi & Önizleme](#canlı-ui-testi--önizleme)
- [Birim Testlerini Çalıştırma](#birim-testlerini-çalıştırma)
- [Mevcut Test Kapsamı](#mevcut-test-kapsamı)
- [Manuel UI Doğrulama Kontrol Listesi](#manuel-ui-doğrulama-kontrol-listesi)
- [Paket Derleme Doğrulaması](#paket-derleme-doğrulaması)
- [Yeni Test Yazma Rehberi](#yeni-test-yazma-rehberi)

---

## Test Mimarisi

LinOS test altyapısı iki ana katmandan oluşur:

```
┌────────────────────────────────┐
│   Manuel UI Doğrulaması        │  ← Tarayıcıda masaüstü testi
│   (Fonksiyonel / Görsel)       │
├────────────────────────────────┤
│   Otomatik Birim Testleri      │  ← Python unittest
│   (Servisler / Çekirdek)       │
├────────────────────────────────┤
│   Paket Derleme Doğrulaması    │  ← build_deb.py çıktı kontrolü
└────────────────────────────────┘
```

| Katman | Araç | Kapsam |
| :--- | :--- | :--- |
| **Canlı UI Testi** | Node.js / Tarayıcı | Canlı masaüstü, kısayollar, uygulamalar, temalar |
| **Birim Testleri** | Python `unittest` | Çekirdek modüller ve sistem servisleri |
| **Manuel UI** | Tarayıcı + Geliştirici Konsolu | Masaüstü arayüzü, pencere yönetimi, uygulamalar |
| **Paket Derleme** | `scripts/build_deb.py` | .deb paket bütünlüğü ve dosya yapısı |

---

## Canlı UI Testi & Önizleme

LinOS masaüstü arayüzünü yerel olarak iki yöntemle test edebilirsiniz:

### Yöntem 1: Node.js Canlı Önizleme Sunucusu (Önerilen)

Proje ana dizinindeyken terminalden şu komutu çalıştırın:

```bash
npm start
```
*veya doğrudan Node.js ile:*
```bash
node scripts/preview.js
```

Bu işlem:
1. `http://localhost:8080` adresinde yerel statik HTTP sunucusu başlatır
2. Varsayılan web tarayıcınızı otomatik açarak LinOS Masaüstünü tam ekran canlı gösterir
3. Duvar kağıtları, koyu/açık tema, Başlatıcı, Mağaza, Terminal, Ayarlar ve pencere yönetimini anlık test etmenizi sağlar
4. Kapatmak için terminalde `Ctrl + C` yapabilirsiniz

### Yöntem 2: Doğrudan Dosya Açma (Sunucusuz)

HTML dosyasını doğrudan herhangi bir modern tarayıcıda açabilirsiniz:

- `src/linos_shell/ui/index.html` dosyasına çift tıklayın veya tarayıcınızın içine sürükleyin.
- *Veya PowerShell ile açın:*
  ```powershell
  Start-Process "src\linos_shell\ui\index.html"
  ```


---

## Birim Testlerini Çalıştırma

### Tüm Testleri Çalıştır

```bash
# Proje kök dizininden
make test
# Veya doğrudan unittest ile
python3 -m unittest discover -s tests -v
```

### Tekil Test Modüllerini Çalıştırma

```bash
python3 -m unittest tests.test_grub -v                    # GRUB teması & Başlatıcılar
python3 -m unittest tests.test_store -v                   # LinOS Mağaza
python3 -m unittest tests.test_files -v                   # LinOS Dosyalar
python3 -m unittest tests.test_window_manager -v          # Pencere Yöneticisi
python3 -m unittest tests.test_terminal -v                # LinOS Terminal
python3 -m unittest tests.test_services_and_settings -v  # Donanım Servisleri
python3 -m unittest tests.test_services -v               # Çekirdek Servisler
python3 -m unittest tests.test_build -v                  # Debian Paket Bütünlüğü
```

### Test Kapsamı (46 Birim Testi)

| Test Modülü | Test Sayısı | Açıklama |
| :--- | :---: | :--- |
| `test_grub` | 6 | GRUB2 teması, 9-slice akrilik varlıklar, birleşik başlatıcılar, `/etc/os-release` |
| `test_store` | 4 | Mağaza kataloğu, kategoriler, arama motoru, detay sayfası, paket yöneticisi |
| `test_files` | 6 | Dosya işlemleri (kopyala/yapıştır), kenar çubuğu, kırıntı çubuğu, arama/sıralama |
| `test_window_manager` | 8 | Gömülü pencere yöneticisi, odaklanma, Z-Order, minimize/maximize, dock önizleme |
| `test_terminal` | 7 | ANSI VT100 ayrıştırıcı, çoklu sekmeler, bölünmüş pencereler, 8 renk teması |
| `test_services_and_settings` | 8 | Ses, pil, bluetooth, parlaklık, ağ, duvar kağıdı, sistem bilgisi |
| `test_services` | 4 | Yapılandırma yükleyici, modül içe aktarmaları, ana kabuk girişi |
| `test_build` | 3 | 5 Debian paketinin bütünlüğü, kaynak dosyaları ve kontrol dosyaları |
| **Toplam** | **46** | **Tüm testler %100 başarıyla tamamlanmaktadır** |

```
test_config_load (tests.test_services.TestLinOS) ... ok
test_imports (tests.test_services.TestLinOS) ... ok
test_system_info (tests.test_services.TestLinOS) ... ok
----------------------------------------------------------------------
Ran 3 tests in 0.045s
OK
```

---

## Mevcut Test Kapsamı

### `tests/test_services.py`

| Test Adı | Açıklama |
| :--- | :--- |
| `test_imports` | Tüm çekirdek ve servis modüllerinin başarıyla import edilmesini doğrular |
| `test_config_load` | `config.json` dosyasının yüklenmesini ve tema ayarlarının okunmasını doğrular |
| `test_system_info` | `system_info_service.get_stats()` çıktısının `os_name` ve `kernel` alanları içerdiğini kontrol eder |

### Kapsanan Modüller

```
src/linos_shell/core/
  ├── config.py           ✅ import + get() testi
  └── event_bus.py        ✅ import testi

src/linos_shell/services/
  ├── audio.py            ✅ import testi
  ├── network.py          ✅ import testi
  ├── bluetooth.py        ✅ import testi
  ├── battery.py          ✅ import testi
  ├── brightness.py       ✅ import testi
  ├── notifications.py    ✅ import testi
  ├── apps_manager.py     ✅ import + apps listesi testi
  ├── system_info.py      ✅ import + get_stats() testi
  ├── wallpaper_service.py ✅ import + wallpapers listesi testi
  ├── package_manager.py  ✅ import testi
  └── session.py          ✅ import testi
```

---

## Manuel UI Doğrulaması

Arayüz testleri şu an manuel olarak gerçekleştirilmektedir. Aşağıdaki kontrol listeleri kullanılmalıdır.

### Masaüstü Kabuğu

- [ ] Masaüstü duvar kağıdı doğru yükleniyor
- [ ] Alt panel (dock) görünür ve işlevsel
- [ ] Üst panel çift panel modunda görünür
- [ ] Saat ve tarih doğru gösteriliyor
- [ ] Pil, Wi-Fi ve ses simgeleri görünür
- [ ] Karanlık / Aydınlık tema geçişi anlık çalışıyor
- [ ] Masaüstü kısayolları sürüklenebiliyor
- [ ] Sağ-tıklama bağlam menüsü açılıyor

### Pencere Yönetimi

- [ ] Pencereler sürüklenebiliyor
- [ ] Pencereler 4 köşe ve 4 kenardan boyutlandırılabiliyor
- [ ] Küçült / Büyült / Kapat butonları çalışıyor
- [ ] Birden fazla pencere açıldığında z-sıralaması doğru

### Uygulama Başlatıcı (Launcher)

- [ ] Panel menü butonu ile açılıyor
- [ ] Tam ekran modu çalışıyor
- [ ] Arama ile uygulama filtreleniyor
- [ ] Simge boyutu (Küçük / Orta / Büyük) hem panel hem tam ekranda değişiyor
- [ ] Alfabetik gruplama (A, B, C…) çalışıyor

### Terminal Uygulaması

- [ ] Konsol alanına tıklayınca giriş odaklanıyor
- [ ] Komutlar çalışıyor: `help`, `neofetch`, `ls`, `clear`, `store`
- [ ] Metin seçimi fare ile yapılabiliyor
- [ ] `Ctrl+C` seçili metni kopyalıyor (seçim yoksa `^C` gösteriyor)
- [ ] `Ctrl+V` yapıştırma çalışıyor
- [ ] Ayarlar butonu pencere başlığında görünüyor

### Mağaza Uygulaması

- [ ] Keşfet sayfası yükleniyor, hero banner görünür
- [ ] Kategoriler sekmesi çalışıyor ve filtreleme yapılabiliyor
- [ ] Uygulama arama çalışıyor
- [ ] Uygulama yükleme simülasyonu başarıyla tamamlanıyor
- [ ] Yüklü uygulama "Aç" butonu gösteriyor
- [ ] Kaldır butonu çalışıyor
- [ ] Güncellemeler sekmesinde "Tümünü Güncelle" ilerleme çubuğu ile çalışıyor
- [ ] Uygulama detay sayfası açılıyor ve geri dönüş çalışıyor

### Ayarlar Uygulaması

- [ ] Giriş sayfası kategori kartları görünüyor
- [ ] Görünüm: Tema geçişi ve blur toggle çalışıyor
- [ ] Görünüm: Duvar kağıdı seçici grid doğru gösteriliyor
- [ ] Masaüstü: Panel modu değiştirme çalışıyor
- [ ] Masaüstü: Alt çubuk boyutu (Tam / İçerik) çalışıyor
- [ ] Masaüstü: Yüzen panel toggle çalışıyor
- [ ] Ayar arama fonksiyonu çalışıyor

### Dosya Yöneticisi

- [ ] Yan menü favorileri gösteriyor
- [ ] Dosya ve klasör grid'i doğru render ediliyor

### Sistem Monitörü

- [ ] CPU, RAM ve Depolama kartları görünüyor
- [ ] Süreç tablosu doğru listeleniyor

---

## Paket Derleme Doğrulaması

`.deb` paket derlemesinin doğruluğunu kontrol etmek için:

```bash
# Yöntem 1: Otomatik derleme ve bütünlük testi (Önerilen)
python3 -m unittest tests.test_build -v    # veya: make test-build / npm run test:build

# Yöntem 2: Manuel derleme
python3 scripts/build_deb.py

# Her paketin var olduğunu kontrol et (Linux / WSL)
ls -la dist/*.deb

# Windows PowerShell'de kontrol et:
Get-ChildItem dist\*.deb

# Paket içeriğini incele (Linux / WSL'de)
dpkg-deb -c dist/linos-desktop_1.0.0-1_all.deb
dpkg-deb -I dist/linos-web-browser_1.0.0-1_all.deb
dpkg-deb -I dist/linos-driver-manager_1.0.0-1_all.deb
```

### Beklenen Paket Listesi

Derleme sonucunda `dist/` dizininde 10 paket bulunmalıdır:

| Dosya | Beklenen |
| :--- | :--- |
| `linos-desktop_1.0.0-1_all.deb` | ✅ En büyük paket (kaynak + wallpaper + shell) |
| `linos-terminal_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-settings_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-store_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-files_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-sysmon_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-calculator_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-text-editor_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-web-browser_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |
| `linos-driver-manager_1.0.0-1_all.deb` | ✅ Küçük paket (bin + desktop) |

---

## Yeni Test Yazma Rehberi

### Dizin Yapısı

Yeni test dosyaları `tests/` dizinine eklenir:

```
tests/
├── test_services.py       # Mevcut servis testleri
├── test_config.py         # Yapılandırma testleri (yeni)
├── test_event_bus.py      # Event bus testleri (yeni)
└── test_build.py          # Paket derleme testleri (yeni)
```

### Test Yazım Kuralları

1. **Dosya adı**: `test_` öneki ile başlamalıdır
2. **Sınıf adı**: `unittest.TestCase` genişletmeli
3. **Metod adı**: `test_` öneki ile başlamalıdır
4. **Import**: Proje kökünü `sys.path` 'e eklemeyi unutmayın

### Örnek: Yeni Bir Servis Testi

```python
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

class TestEventBus(unittest.TestCase):
    def test_subscribe_and_emit(self):
        from src.linos_shell.core.event_bus import bus

        received = []
        bus.subscribe("test_event", lambda data: received.append(data))
        bus.emit("test_event", {"key": "value"})

        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["key"], "value")

    def test_multiple_subscribers(self):
        from src.linos_shell.core.event_bus import bus

        count = {"n": 0}
        bus.subscribe("multi_test", lambda _: count.update(n=count["n"]+1))
        bus.subscribe("multi_test", lambda _: count.update(n=count["n"]+1))
        bus.emit("multi_test", {})

        self.assertEqual(count["n"], 2)

if __name__ == "__main__":
    unittest.main()
```

### Önerilen Gelecek Testler

| Test Alanı | Dosya | Açıklama |
| :--- | :--- | :--- |
| Config yükleme/kaydetme | `test_config.py` | JSON okuma, yazma, varsayılan değerler |
| Event Bus pub/sub | `test_event_bus.py` | Abone olma, yayınlama, çoklu dinleyici |
| Wallpaper servisi | `test_wallpaper.py` | Dosya tarama, geçerli uzantı kontrolü |
| Paket derleme | `tests/test_build.py` | 10/10 Debian paket bütünlük testi |
| Apps Manager | `test_apps.py` | .desktop dosya indeksleme |
| Canlı ISO Doğrulama | `scripts/run_qemu.sh` | QEMU ile Live ISO ve Calamares kurulum testi |

---

## 🖥️ QEMU ile Live ISO Testi

Üretilen Live ISO imajının boot süreci, Wayland compositor başlangıcı ve Calamares grafik yükleyicisi QEMU ile test edilir:

```bash
# Linux / WSL2 üzerinden:
./scripts/run_qemu.sh          # Standart KVM testi
./scripts/run_qemu.sh --disk   # 20GB test diski ile Calamares kurulum testi
./scripts/run_qemu.sh --uefi   # UEFI boot testi

# Windows PowerShell üzerinden:
.\scripts\run_qemu.ps1 -CreateDisk
```
