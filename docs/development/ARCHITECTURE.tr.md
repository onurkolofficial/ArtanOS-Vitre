# Vitre Uygulama Mimarisi Kılavuzu

**Vitre Masaüstü Ortamı (Vitre DE)** Uygulama Mimarisi Kılavuzuna hoş geldiniz. Bu belge, **Artan OS** üzerindeki yerel ve 3. parti uygulamaların teknik mimarisine dair kapsamlı bir genel bakış sunar.

---

## 1. Mimari Genel Bakış

Vitre uygulamaları, **PySide6 (Qt 6)** ve **Wayland / Arvit Bileştiricisi (Compositor)** üzerine kurulu, birbirinden bağımsız ve modern bir yerel masaüstü modelini benimser.

```
+--------------------------------------------------------------------------+
|                        Artan OS Masaüstü                              |
+--------------------------------------------------------------------------+
|  Vitre Shell (Üst/Alt Paneller, Dock, Uygulama Başlatıcı, Bildirim Mrk.) |
+--------------------------------------------------------------------------+
|  Arvit Wayland Bileştiricisi (C / wlroots 0.18 - GPU Akrilik Blur)      |
+--------------------------------------------------------------------------+
|  Yerel Vitre Uygulamaları (vitre_files, vitre_calculator vb.)           |
|  +--------------------------------------------------------------------+  |
|  | VitreApplication Çekirdeği (Yaşam Döngüsü, IPC, Ayarlar, Durum)    |  |
|  +--------------------------------------------------------------------+  |
|  | Vitre UI Bileşen Araç Seti (VitreWindow, Butonlar, Kartlar, vb.)   |  |
+--------------------------------------------------------------------------+
```

### Temel Prensipler:
1. **Bağımsız Süreç İzolasyonu**: Her Vitre uygulaması, Arvit bileştiricisi tarafından yönetilen bağımsız bir Wayland istemci süreci olarak çalışır.
2. **Birleşik Uygulama Omurgası (`VitreApplication`)**: Standart yaşam döngüsü kancaları (`on_init`, `on_start`, `on_theme_changed`, `on_new_instance`, `on_terminate`).
3. **Donanım Hızlandırmalı Akrilik Cam (`VitreWindow` & Arvit)**: Arvit'in GPU bulanıklık iş hattı (blur shader pipeline) ile doğrudan haberleşen yarı saydam akrilik pencereler.
4. **Tekil Oturum (Single-Instance) IPC Koruması**: Yerel alan soketleri (local domain sockets) sayesinde mükerrer başlatmalar yakalanır ve komut satırı argümanları halihazırda açık olan ana pencereye aktarılır.
5. **Sıfır Boilerplate ile Kalıcılık**: Otomatik JSON ayar yöneticisi (`AppSettings`) ve pencere boyutu/konumu saklama mekanizması (`WindowStateManager`).

---

## 2. Süreç ve Pencere Hiyerarşisi

Her yerel Vitre masaüstü uygulaması iki ana sınıftan meydana gelir:

```python
from src.vitre_ui import VitreApplication, VitreWindow
```

### Görev Dağılımı (Separation of Concerns):
- **`VitreApplication` (Kontrolcü & Yaşam Döngüsü Çekirdeği)**:
  - `QApplication` yaşam döngüsünü ve olay döngüsünü (event loop) yönetir.
  - `AppSettings` (`~/.config/artan/apps/<app_id>/settings.json`) ayarlarını barındırır.
  - `QLocalServer` üzerinden IPC ve tekil oturum yönetimini (`SingleInstanceGuard`) yürütür.
  - Masaüstü genelindeki sinyalleri (tema değişimi, dil değişimi, sistem uyku/uyanma) dinler ve iletir.
  - Standart komut satırı argümanlarını (`--theme`, `--locale`, `--debug`, `--version` ve dosya yolları) işler.

- **`VitreWindow` (Görünüm & Malzeme Yüzeyi)**:
  - Canlı akrilik bulanıklık efektine (`FrostedGlassMixin`) sahip çerçevesiz üst düzey penceredir.
  - Standart `VitreHeaderBar` (uygulama ikonu, başlık, özel araç yuvası ve Min, Max, Kapat butonları) sunar.
  - Wayland bileştiricisi ile uyumlu yerel pencere sürükleme ve kenar boyutlandırma kancalarını yönetir.
  - Dahili sekmeli belge arayüzü desteği (`enable_tabs()`) sunar.

---

## 3. Standart Dizin Yapısı (Modüler Klasör Standardı)

Yerel ve 3. parti Vitre uygulamaları, temiz ve modüler bir mimari (MVC/MVVM) için şu dizin düzenini takip eder:

```
src/vitre_<uygulama_adi>/
├── __init__.py               # Paket dışa aktarımları (App, Window, Version)
├── main.py                   # Sade CLI giriş noktası (VitreApp().run())
├── app.py                    # VitreApplication alt sınıfı (Yaşam döngüsü, servisler, IPC)
├── window.py                 # VitreWindow alt sınıfı (Arayüz iskeleti, başlık çubuğu, sekmeler)
│
├── views/                    # [Ekranlar & Sayfalar] (QStackedWidget/Sekme içerikleri)
│   ├── __init__.py
│   ├── main_view.py          # Uygulamanın birincil/ana ekran görünümü
│   └── settings_view.py      # Uygulama içi (inline) ayarlar ve hakkında ekranı
│
├── layouts/                  # [Özelleşmiş Uygulama Layout ve Bileşenleri] (Editör, araç çubuğu, arama paneli, kadran vb.)
│   ├── __init__.py
│   ├── toolbar.py            # Uygulamaya özel araç çubukları
│   └── find_replace.py       # Arama/değiştirme ve önizleyici panelleri
│
├── controllers/              # [Orkestrasyon] (View ile Core/Data arasındaki köprü)
│   ├── __init__.py
│   └── main_controller.py   # Kullanıcı eylemleri -> İş mantığı -> Görünüm güncellemesi
│
├── core/                     # [İş Mantığı / Backend] (SAF PYTHON - No QtWidgets)
│   ├── __init__.py
│   ├── engine.py             # Uygulama işlem motoru, algoritmalar
│   └── constants.py          # Sabitler, yapılandırma değerleri, limitler
│
├── data/                     # [Veri Modelleri ve Kalıcılık]
│   ├── __init__.py
│   ├── models/               # Veri sınıfları (Entity, ItemModel, dataclass'lar)
│   │   ├── __init__.py
│   │   └── item_model.py
│   └── storage/              # Kalıcılık (JSON/SQLite okuma-yazma, depo yöneticisi)
│       ├── __init__.py
│       └── storage_manager.py
│
├── assets/                   # [Statik Medya & Grafikler]
│   ├── icons/                # Vektör SVG ve PNG ikonlar
│   └── images/               # Görsel kaynaklar
│
└── locales/                  # [Uygulamaya Özel Yerelleştirme / Çeviriler]
    ├── tr/                   # Türkçe dil katalogları (tr.json / .mo)
    └── en/                   # İngilizce dil katalogları (en.json / .mo)
```

---

## 4. Uygulama İçi (Inline) Ayarlar ve Bağımsız Tema Mimarisi

ArtanOS Vitre uygulamalarında ayarlar ve hakkında pencereleri ayrı bir modal açılır pencere (dialog) olarak **açılmaz**. Bunun yerine uygulama penceresi içinde akıcı bir şekilde değişen **inline görünüm** (`views/settings_view.py`) standardı uygulanır:

- **Akrilik Bütünlük ve Kullanıcı Deneyimi**:
  Modal pencereler odak kaybına, pencere kirliliğine ve Wayland üzerinde katmanlama karmaşasına yol açar. Inline ayarlar ise pencere yapısını bozmadan `QStackedWidget` veya sayfa geçişi ile doğrudan ana pencere içinde açılır ve "← Geri" butonu ile ana ekrana pürüzsüzce döner.
- **Sistemden Bağımsız Tema Seçimi (`appearance.theme_override`)**:
  Her uygulama `AppSettings` üzerinde `"appearance.theme_override"` anahtarı ile kullanıcının tercihini saklar:
  - `"system"`: Masaüstü ortamının genel temasını (`VitreTheme.current()`) anlık olarak takip eder.
  - `"dark"`: Sistem aydınlık olsa dahi uygulamayı kalıcı olarak koyu temada tutar.
  - `"light"`: Sistem koyu olsa dahi uygulamayı kalıcı olarak aydınlık temada tutar.
- **Standart "Hakkında" (About) Bölümü**:
  Her uygulamanın ayarlar ekranında yerel `VitreCard` içinde vektör uygulama ikonu, sürüm bilgisi (`v1.x.x · Vitre Edition`), açıklama, geliştirici bilgisi ve lisans yer alır.
- **Standart Kısayol**:
  Kullanıcı klavyeden `Ctrl+,` tuşladığında ayarlar ekranı açılır/kapanır; `Esc` tuşu ile doğrudan çalışma alanına dönülür.

---

## 5. Arvit Bileştiricisi ile Etkileşim

- **Bulanıklık ve Saydamlık**:
  `VitreWindow.show()` çağrıldığında, `enable_window_blur()` mekanizması üzerinden Arvit bileştiricisine pencerenin XID / Wayland surface bilgisi iletilir. Bileştirici, pencere geometrisinin arkasında kalan masaüstünü çift geçişli Gauss bulanıklığı ve hafif gürültü katmanıyla işler.
- **Pencere Sürükleme ve Kenetlenme (Snapping)**:
  Çerçevesiz pencereler, `header_bar.mousePressEvent()` üzerinden Wayland pencere sürükleme protokolünü tetikler. Böylece pencere istemci gecikmesi olmaksızın doğrudan bileştirici seviyesinde taşınır ve ekran kenarlarına yapışır.
- **Sabitlenmiş & Ortalanmış Kurulum Penceresi (`vitre-installer`)**:
  `VitreWindow(..., movable=False, resizable=False, maximizable=False, show_window_controls=False, centered_on_screen=True, app_id="vitre-installer")` ile oluşturulan kurulum sihirbazı, Arvit bileştiricisi (`arvit/xdg.c`, `arvit/deco.c`, `arvit/move.c`) tarafından otomatik olarak ekranın tam ortasına konumlandırılır, SSD başlık çubuğu eklenmez ve taşıma/boyutlandırma (`ARVIT_CURSOR_MOVE` / `ARVIT_CURSOR_RESIZE`) taleplerine kilitlenir.

---

## 6. `artan.mode=install` Oturum Yönlendirmesi ve `vitre_installer` Mimarisi

ArtanOS canlı medyası (Live ISO / USB) ve kurulum sihirbazı (`src/vitre_installer/`), tek tip ve izole bir kurulum oturumu sunar:

1. **Canlı USB GRUB Menüsü (`config/bootloaders/grub-efi/grub.cfg`)**:
   - **`Install ArtanOS` (`--class artan`)**: Varsayılan ilk seçenektir; çekirdek parametrelerine `artan.mode=install` ekler.
   - **`Start ArtanOS Live` (`--class live`)**: Standart canlı masaüstü oturumunu başlatır.
   - **`Advanced / Troubleshooting` (`--class recovery`)**: Güvenli grafiklerle kurulum/canlı başlatma ve `Memtest86+` seçeneklerini içerir.
2. **Oturum Yönlendirmesi (`config/wayland/autostart` & `vitre-session`)**:
   - Açılışta `/proc/cmdline` içinde `artan.mode=install` (veya `/tmp/artan-force-install-mode`) algılandığında `vitre-shell` (panel, dock, masaüstü simgeleri) **başlatılmaz**.
   - Yalnızca arka planda `swaybg` ile `wallpaper_3.jpg` yüklenir, `SharedBlurProvider.ensure_wallpaper_blur_cache()` ile bulanıklık önbelleği hazırlanır ve doğrudan `vitre-installer --install-session` çalıştırılır.
   - Canlı masaüstündeyken **"ArtanOS'u Yükle"** kısayoluna tıklandığında `InstallModeConfirmDialog` ile onay alınır; onaylandığında tüm açık masaüstü uygulamaları ve `vitre-shell` kapatılarak oturum tek tip kurulum modunda yeniden başlatılır.
3. **Kurulu Sistem GRUB2 & Btrfs Snapshot Yapısı (`config/grub/grub.d/10_artan_linux` & `config/bin/artan-snapshot`)**:
   - Kurulum tamamlandığında `/etc/grub.d/10_artan_linux` aktif edilir (standart `10_linux` devre dışı bırakılır) ve `update-grub` şu 4 başlığı üretir:
     1. `ArtanOS` (`--class artan`)
     2. `ArtanOS Safe Mode` (`--class artan --class recovery`)
     3. `Backup Snapshot` (`submenu 'Backup Snapshot' --class snapshot --class recovery`): Btrfs (`@`, `@home`, `@snapshots`) ile kurulduğunda `/.snapshots` altındaki anlık görüntüleri (`artan-snapshot create`) dinamik olarak önyüklenebilir `menuentry` şeklinde listeler.
     4. `Recovery` (`--class recovery`): `systemd.unit=rescue.target` ile kurtarma oturumu başlatır.

---

## 6. Sonraki Adımlar

- Yaşam döngüsü durum makinesi ve kancaları için [Uygulama Yaşam Döngüsü Kılavuzu](APPLICATION_LIFECYCLE.tr.md)'na bakın.
- Kullanılabilir arayüz bileşenleri için [Bileşen Kataloğu](WIDGET_CATALOG.tr.md)'nu inceleyin.
- İlk uygulamanızı geliştirmek için [Hızlı Başlangıç Rehberi](GETTING_STARTED.tr.md)'ni takip edin.
