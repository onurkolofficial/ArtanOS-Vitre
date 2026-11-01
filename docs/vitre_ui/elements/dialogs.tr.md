# Vitre UI Sistem Diyalogları ve Işık Kutusu (Lightbox) Mimarisi

**Vitre UI**, Artan OS genelinde modal etkileşimleri, dosya işlemleri, yönetici yetkilendirmesi ve uygulama eşleştirmeleri için çerçevesiz, GPU hızlandırmalı buzlu cam (frosted acrylic) ışık kutusu (lightbox) diyalogları sunar.

Tüm sistem diyalogları yerel pencere yöneticisi başlık çubuklarını (title bar), kenarlıklarını ve işletim sistemi dekorasyonlarını tamamen kaldırır; tüm ekranı veya hedef pencereyi kapsayan koyulaştırılmış akrilik bir arka plan üzerinde ortalanmış buzlu cam kart olarak görünür.

---

## 1. Temel Sistem Mimarisi (`VitreSystemDialog`)

`VitreSystemDialog`, `PySide6.QtWidgets.QDialog` sınıfından türetilmiştir ve `VitreElementMixin` ve `FrostedGlassMixin` özelliklerini birleştirir.

```
┌────────────────────────────────────────────────────────────────────────┐
│ Tam Ekran Akrilik Işık Kutusu (rgba(10, 15, 29, 0.70) + GPU Blur)      │
│                                                                        │
│                    ┌────────────────────────────┐                      │
│                    │  [İkon] Başlık             │                      │
│                    │  Açıklama / İçerik         │                      │
│                    │                            │                      │
│                    │  [İptal]         [Onayla]  │                      │
│                    └────────────────────────────┘                      │
│                     Ortalanmış Akrilik Kart                            │
└────────────────────────────────────────────────────────────────────────┘
```

### Temel Özellikler
1. **Evrensel Taşıyıcı ve Katman Yapısı (`layer_top`)**:
   - `VitreSystemDialog`, `Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint` bayraklarıyla bağımsız bir toplevel pencere olarak oluşturulur.
   - Arvit kompozitörü, diyalogları `server->layer_top` sahne katmanına yükselterek açık olan tüm uygulama pencerelerinin (terminal, dosya yöneticisi vb.) ve masaüstünün kesin olarak üzerinde görünmesini sağlar.
2. **Arvit Kompozitör Hizalaması**:
   - `arvit/xdg.c` motoru tam ekran diyalogları tespit ettiğinde pencereyi `(0, 0)` koordinatına oturtur; üst panel veya sol boşluk oluşmasını engeller.
3. **Pencere Çerçevesi Yoktur**:
   - Hiçbir sistem diyaloğunda standart X11/Wayland pencere başlığı, küçült/büyüt/kapat butonları veya dış kenarlık yer almaz.
4. **Odak ve Katman Güvencesi**:
   - Diyalog açıldığında arka plan etkileşimleri ve diğer pencerelerin odağı çalması bloke edilir. Arka plana tıklama (`dismiss_on_backdrop=True` olan diyaloglarda) işlemi iptal eder; yönetici şifreleme ve silme gibi kritik diyaloglarda ise yanlışlıkla kapanmayı önlemek için bu özellik kapalıdır.

---

## 2. Sistem Diyalogları Kataloğu

### 2.1 Dosya Silme Onay Diyaloğu (`DeleteConfirmDialog` / `VitreDeleteConfirmDialog`)

Masaüstünden veya `vitre-files` içerisinden dosya silindiğinde tetiklenir.

```python
from src.vitre_ui import DeleteConfirmDialog, VitreDeleteConfirmDialog

dlg = DeleteConfirmDialog(
    item_names=["proje_raporu.pdf", "ekran_goruntusu.png"],
    parent=host_window,
    theme=current_theme,
)
if dlg.exec() == QDialog.DialogCode.Accepted:
    # Kullanıcı silme işlemini onayladı
    do_delete()
```

- **Kırmızı Çöp Kutusu Rozeti**: Tehlikeli işlem uyarısı.
- **Dinamik Başlık**: Tek dosyada dosya adını, çoklu dosyalarda toplam adedi gösterir (`3 Öğeyi Sil`).
- **Dosya Listesi Kartı**: Silinecek öğelerin dosya boyutu ve dosya simgesiyle önizlemesi.
- **Butonlar**: `İptal` (ikincil) ve `Sil` (tehlike/kırmızı vurgulu `VitreButton`).

---

### 2.2 Yönetici Yetkilendirme Diyaloğu (`AdminAuthDialog` / `VitreAdminAuthDialog`)

"Yönetici Olarak Aç" (Run as Administrator) veya kök (root) erişimi gerektiren sistem işlemleri için kullanılır.

```python
from src.vitre_ui import AdminAuthDialog

# Hızlı kullanım (boolean döner)
if AdminAuthDialog.request_auth(parent=host_window, action_text="Yönetici olarak çalıştırmak için şifre girin"):
    launch_app_as_admin()

# Veya detaylı nesne kontrolü:
dlg = AdminAuthDialog(parent=host_window, username="onurkol4161")
if dlg.exec() == QDialog.DialogCode.Accepted and dlg.is_authenticated():
    password = dlg.get_password()
```

- **Kalkan Rozeti**: Amber renkli güvenlik simgesi.
- **Kullanıcı Kartı**: Geçerli kullanıcının avatarı, tam adı ve sistem kullanıcı adı (`@username`).
- **Şifre Alanı**:
  - Sol tarafta kilit simgesi.
  - Göz butonu ile şifre görünürlüğü açma/kapatma (SVG tabanlı `eye` / `eye_off`).
  - Hızlı onay için `Enter` tuşu veya alt alandaki "Doğrula" (`Authenticate`) butonu.
- **Doğrulama ve Animasyon**:
  - Linux PAM (`libpam.so.0`) üzerinden yerel güvenli kimlik doğrulama.
  - Hatalı şifre girildiğinde kart 260 ms boyunca iki yana sallanır (shake animasyonu) ve kırmızı hata mesajı belirir.
  - Caps Lock açık olduğunda sarı uyarı simgesi ve metni gösterilir.

---

### 2.3 Farklı Uygulama ile Aç Diyaloğu (`OpenWithDialog` / `VitreOpenWithDialog`)

Bir dosyayı sistemde kayıtlı farklı bir uygulama ile açmak veya özel uçbirim komutu girmek için kullanılır.

```python
from src.vitre_ui import OpenWithDialog

dlg = OpenWithDialog(
    file_path=Path("/home/artan/Documents/rapor.pdf"),
    parent=host_window,
    theme=current_theme,
)
if dlg.exec() == QDialog.DialogCode.Accepted:
    app_info = dlg.get_selected_app()
    # app_info: {'name': 'Vitre PDF', 'exec': 'vitre-pdf %U', 'custom_command': ''}
```

- **Dosya Başlık Kartı**: Dosyanın adı, uzantısı ve boyutu.
- **Arama Çubuğu**: Yüklü uygulamalar arasında anlık filtreleme.
- **Önerilen ve Diğer Uygulamalar Listesi**: Kinetik kaydırmalı akrilik liste görünümü.
- **Özel Komut Alanı**: `vlc %f`, `gimp %f` gibi kullanıcı tanımlı komut satırı girişi.
- **Varsayılan Yap Onay Kutusu**: "Bu dosya türü için her zaman bu uygulamayı kullan" seçeneği (`mimeapps.list` entegrasyonu).

---

### 2.4 Korumalı Sistem Klasörü Uyarısı (`ProtectedFolderDialog`)

Kullanıcının `Masaüstü`, `İndirilenler`, `Belgeler`, `Müzik` veya `Resimler` gibi sistem için zorunlu temel XDG dizinlerini yanlışlıkla silmesini engelleyen tam ekran akrilik uyarı diyaloğudur.

```python
from src.vitre_ui.dialogs.system_dialog import ProtectedFolderDialog

dlg = ProtectedFolderDialog(folder_name="Masaüstü", parent=host_window)
dlg.exec()
```

- Amber kalkan simgesi ve açıklayıcı bilgi kutusu.
- Tek "Anladım" birincil butonu ile güvenli kapatma.

---

## 3. Sistem Diyalogları Cephe Sınıfı (`VitreSystemDialogs`)

Uygulama geliştiricilerinin tek satırda diyalog açabilmesi için sağlanan statik yardımcı metotlar:

```python
from src.vitre_ui import VitreSystemDialogs

# Dosya silme onayı
onaylandi = VitreSystemDialogs.confirm_delete(["dosya.txt"], parent=self)

# Yönetici yetkisi sorgusu
yetkili = VitreSystemDialogs.request_admin(parent=self, action_text="Uygulama yöneticisi olarak çalıştırılsın mı?")

# Farklı aç
secilen = VitreSystemDialogs.open_with(Path("muzik.mp3"), parent=self)

# Korumalı klasör uyarısı
VitreSystemDialogs.protected_folder_warning("İndirilenler", parent=self)
```

---

## 4. Stil ve Tema Uyumluluğu

Tüm diyaloglar `VitreTheme` değişikliklerini dinamik olarak dinler. Açık (Light) ve Koyu (Dark) mod geçişlerinde:
- Işık kutusu arka plan karartması ve bulanıklığı otomatik olarak güncellenir.
- Akrilik kart renkleri, kenarlık opaklıkları ve tipografi renkleri `VitrePalette` standartlarına uyum sağlar.

