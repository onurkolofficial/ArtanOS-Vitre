# Vitre Uygulama Yaşam Döngüsü Kılavuzu

Bu belge, **Artan OS / Vitre UI** mimarisindeki `VitreApplication` sınıfının sağladığı **Uygulama Yaşam Döngüsü (Application Lifecycle)** modelini ayrıntılarıyla açıklamaktadır.

---

## 1. Yaşam Döngüsü Durum Makinesi (State Machine)

Her Vitre uygulaması tanımlı ve sıralı bir durum dizisinden geçer:

```
[ UNINITIALIZED ]
       │
       ▼ (Sınıf başlatıldı)
[ INITIALIZING ]  ──► on_init()
       │
       ▼ (Ayarlar yüklendi, Servisler bağlandı)
   [ READY ]      ──► Pencere oluşturuldu & durum geri yüklendi
       │
       ▼ (Olay döngüsü başladı)
  [ RUNNING ]     ──► on_start()
    │      ▲
    │      │
    ▼      │  (Sistem uyku/uyanma veya pencere gizleme/gösterme)
[ SUSPENDED ]     ──► on_pause() / on_resume()
       │
       ▼ (Çıkış sinyali veya pencere kapatıldı)
[ TERMINATING ]   ──► on_save_state() & on_terminate()
       │
       ▼
 [ TERMINATED ]
```

### Durum Sabitleri (`LifecycleState`)
- `UNINITIALIZED`: Nesne bellekte tahsis edildi ancak henüz yapılandırılmadı.
- `INITIALIZING`: Uygulama ayarları ve çekirdek entegrasyonlar kuruluyor.
- `READY`: Ana pencere oluşturuldu, önceki oturum geri yüklendi, olay döngüsüne girmeye hazır.
- `RUNNING`: Ana Qt olay döngüsü devrede ve kullanıcı etkileşimlerini işliyor.
- `SUSPENDED`: Uygulama veya işletim sistemi uyku modunda ya da tüm pencereler simge durumuna küçüldü.
- `TERMINATING`: Kapanış hazırlığı; oturum kaydediliyor, soketler serbest bırakılıyor.
- `TERMINATED`: Süreç tüm kaynakları boşalttı ve sonlandı.

---

## 2. Yaşam Döngüsü Kancaları ve Metodları (Lifecycle Hooks)

Uygulamanızda bu olayları yakalamak için `VitreApplication` sınıfını miras alıp ilgili metodları override edebilirsiniz:

### `on_init(self) -> None`
`AppSettings` yüklendikten ve tekil oturum denetimi geçildikten hemen sonra çağrılır.
```python
def on_init(self):
    # Veritabanı bağlantıları, önbellek dizinleri veya servis tutucuları burada başlatılır
    self.db_conn = sqlite3.connect(self.settings.config_path.parent / "data.db")
```

### `create_main_window(self) -> Optional[QWidget]`
Başlatma sırasında ana pencereyi örneklendirmek için çağrılan fabrika metodudur.
```python
def create_main_window(self):
    return VitreCalculatorWindow()
```

### `on_window_created(self, window: QWidget) -> None`
Ana pencere oluşturulduktan ve uygulamaya kaydedildikten hemen sonra tetiklenir.
```python
def on_window_created(self, window):
    window.setObjectName("anaUygulamaPenceresi")
```

### `on_start(self) -> None`
Ana pencere ekranda gösterildikten ve Qt olay döngüsü çalışmaya başladıktan hemen sonra çağrılır.
```python
def on_start(self):
    # Periyodik zamanlayıcıları başlatın veya ilk veri eşitlemesini tetikleyin
    self.sync_timer.start(30000)
```

### `on_pause(self) -> None` & `on_resume(self) -> None`
Uygulama ya da işletim sistemi askıya alındığında veya pencere simge durumuna küçültüldüğünde çağrılır.
```python
def on_pause(self):
    # CPU ve pil tasarrufu için animasyon ve periyodik timer'ları duraklatın
    self.animator.pause()

def on_resume(self):
    # Normal kare hızına geri dönün ve bayat verileri tazeleyin
    self.animator.resume()
```

### `on_theme_changed(self, theme_mode: ThemeMode, palette: VitrePalette) -> None`
Kullanıcı Koyu ve Aydınlık tema arasında geçiş yaptığında veya sistem aksan rengini değiştirdiğinde dinamik olarak tetiklenir.
```python
def on_theme_changed(self, theme_mode, palette):
    is_dark = (theme_mode == ThemeMode.DARK)
    self.custom_canvas.update_colors(palette.accent, is_dark)
```

### `on_locale_changed(self, locale_code: str) -> None`
Sistem dili değiştirildiğinde (örneğin İngilizce `en`'den Türkçe `tr`'ye) çağrılır.
```python
def on_locale_changed(self, locale_code):
    self.retranslate_ui()
```

### `on_new_instance(self, args: List[str], cwd: str) -> None`
Tekil oturum modunda (`single_instance=True`), kullanıcı uygulamayı 2. kez başlattığında çağrılır. İlk uygulama süreci komut satırı argümanlarını yakalar, penceresini öne getirir ve yeni argümanları işler.
```python
def on_new_instance(self, args, cwd):
    super().on_new_instance(args, cwd)  # Pencereyi otomatik olarak öne getirir
    if args:
        self.process_cli_args(args)
```

### `on_open_file(self, file_path: str) -> None`
Komut satırından ya da dosya yöneticisinden çift tıklanarak bir dosya açılmak istendiğinde tetiklenir.
```python
def on_open_file(self, file_path):
    self.main_window.open_document(file_path)
```

### `on_save_state(self, state_dict: Dict[str, Any]) -> None`
Uygulama kapanmadan hemen önce çağrılır. Diske kaydedilmesini istediğiniz oturum verilerini `state_dict` içine yerleştirebilirsiniz.
```python
def on_save_state(self, state_dict):
    state_dict["last_active_tab"] = self.main_window.get_current_tab()
    state_dict["recent_files"] = self.recent_files_list
```

### `on_restore_state(self, state_dict: Dict[str, Any]) -> None`
Açılış esnasında, daha önce kaydedilmiş bir oturum sözlüğü varsa çağrılır.
```python
def on_restore_state(self, state_dict):
    tab_idx = state_dict.get("last_active_tab", 0)
    self.main_window.set_current_tab(tab_idx)
```

### `on_terminate(self) -> None`
Süreç kapanırken çalışan son temizlik kancasıdır. Thread'leri durdurun, arabelleği diske boşaltın.
```python
def on_terminate(self):
    self.worker_thread.stop()
```

---

## 3. Otomatik Kalıcı Ayarlar (`AppSettings`)

Her Vitre uygulaması, kendi `app_id` adına özel bir `AppSettings` örneğine sahiptir.

```python
# Uygulama üzerinden ayarlara erişim
settings = app.settings

# Ayar okuma
theme_mode = settings.get("ui.theme", default="dark")
volume = settings.get("sound.volume", default=80)

# Ayar yazma (~/.config/artan/apps/<app_id>/settings.json dosyasına otomatik kaydedilir)
settings.set("ui.theme", "light")
settings.set("sound.volume", 90)

# Değişiklik sinyali dinleme
settings.setting_changed.connect(lambda key, val: print(f"Ayar güncellendi: {key} -> {val}"))
```

---

## 4. Pencere Durumu ve Konumu Saklama (`WindowStateManager`)

`WindowStateManager`, pencerelerin boyutunu, ekran üzerindeki koordinatlarını ve maximize durumunu otomatik yönetir:
- Pencerenin koordinatları (`x`, `y`), kullanıcının ekran sınırları (`QGuiApplication.screens()`) ile doğrulanır; böylece monitör değişse dahi pencere ekran dışına taşmaz.
- `VitreWindow` kapandığında pencere geometrisi anında `settings.json` dosyasına yazılır.

---

## 5. Komut Satırı (CLI) Parametreleri ve Alt Komutlar

Her `VitreApplication` uygulaması varsayılan olarak şu parametreleri destekler:
- `-v`, `--version`: Uygulama sürümünü basar.
- `--theme <dark|light>`: Arayüz temasını zorlar.
- `--locale <code>`: Dil kodunu zorlar (örn. `tr`, `en`).
- `--debug`: Ayrıntılı hata ayıklama çıktılarını açar.
- `--as-admin`, `--admin`: Uygulamayı yönetici hakları ve kırmızı başlık rozetiyle başlatır.

Özel seçenekler ve arayüzü açmadan doğrudan terminalde çalışan başsız (headless) komutlar eklemek için:
👉 Ayrıntılı rehber için [CLI Parametre ve Komut Oluşturma Rehberi](CLI_COMMANDS.tr.md)'ne bakın.

---

## 6. Tekil Örneklem ve Yönetici Yetki İzolasyonu (`SingleInstanceGuard`)

`single_instance=True` ile başlatılan uygulamalar yerel etki alanı soketleri (local domain sockets) üzerinden ikinci kez açılma durumlarını tek bir pencerede toplar:
- Normal kullanıcı oturumu `artan_app_<app_id>` soketini dinler. İkinci bir dosya veya argüman açıldığında bu argümanlar ana pencereye iletilir (`on_handle_arguments`).
- **Yönetici Kipi (`--as-admin` / `VITRE_ADMIN=1`)**: Yönetici oturumu başlatıldığında soket adı `artan_app_<app_id>_admin` olarak ayrıştırılır. Böylece yönetici olarak açılan uygulama, var olan kısıtlı kullanıcı penceresine yönlenip yutulmaz; ayrı bir yükseltilmiş pencere olarak başlar.
- Uygulama içinde yönetici denetimi:
  ```python
  from src.vitre_shell.services.auth_service import is_running_as_admin

  if is_running_as_admin():
      # Yöneticiye özel arayüz ve yetkili dosya işlemleri
      pass
  ```
