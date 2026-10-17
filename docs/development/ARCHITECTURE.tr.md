# Vitre Uygulama Mimarisi Kılavuzu

**Vitre Masaüstü Ortamı (Vitre DE)** Uygulama Mimarisi Kılavuzuna hoş geldiniz. Bu belge, **Artan Linux** üzerindeki yerel ve 3. parti uygulamaların teknik mimarisine dair kapsamlı bir genel bakış sunar.

---

## 1. Mimari Genel Bakış

Vitre uygulamaları, **PySide6 (Qt 6)** ve **Wayland / Arvit Bileştiricisi (Compositor)** üzerine kurulu, birbirinden bağımsız ve modern bir yerel masaüstü modelini benimser.

```
+--------------------------------------------------------------------------+
|                        Artan Linux Masaüstü                              |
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
│   └── settings_view.py      # İsteğe bağlı ikincil görünüm veya ayarlar ekranı
│
├── widgets/                  # [Bileşen Parçaları] (Sayfalara yerleşen modüler araçlar)
│   ├── __init__.py
│   ├── header_widget.py      # Özel araç/durum çubuğu parçaları
│   ├── sidebar_widget.py     # Yan panel / gezinme çekmecesi
│   └── content_card.py       # Yeniden kullanılabilir kart veya liste öğesi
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

## 4. Arvit Bileştiricisi ile Etkileşim

- **Bulanıklık ve Saydamlık**:
  `VitreWindow.show()` çağrıldığında, `enable_window_blur()` mekanizması üzerinden Arvit bileştiricisine pencerenin XID / Wayland surface bilgisi iletilir. Bileştirici, pencere geometrisinin arkasında kalan masaüstünü çift geçişli Gauss bulanıklığı ve hafif gürültü katmanıyla işler.
- **Pencere Sürükleme ve Kenetlenme (Snapping)**:
  Çerçevesiz pencereler, `header_bar.mousePressEvent()` üzerinden Wayland pencere sürükleme protokolünü tetikler. Böylece pencere istemci gecikmesi olmaksızın doğrudan bileştirici seviyesinde taşınır ve ekran kenarlarına yapışır.

---

## 5. Sonraki Adımlar

- Yaşam döngüsü durum makinesi ve kancaları için [Uygulama Yaşam Döngüsü Kılavuzu](APPLICATION_LIFECYCLE.tr.md)'na bakın.
- Kullanılabilir arayüz bileşenleri için [Bileşen Kataloğu](WIDGET_CATALOG.tr.md)'nu inceleyin.
- İlk uygulamanızı geliştirmek için [Hızlı Başlangıç Rehberi](GETTING_STARTED.tr.md)'ni takip edin.
