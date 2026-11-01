# Sistem Diyalogları ve Yönetici Yetki Yükseltme Mimarisi

Bu belge, **Artan OS** ve **Vitre UI** içerisinde yer alan sistem diyaloglarının (ışık kutusu / lightbox) mimarisini, pencere katmanlamasını ve yönetici yetki yükseltme (Administrator Privilege Elevation) iş akışını detaylandırır.

---

## 1. Sistem Işık Kutusu (Lightbox) Mimarisi

Artan OS, modal diyalogları yerel X11/Wayland başlık çubukları yerine ekranı veya ana pencereyi kaplayan akrilik bir karartma katmanı (lightbox) olarak sunar.

### 1.1 Katman ve Geometri Yönetimi

Sistem diyalogları çağrıldıkları bağlama göre dinamik olarak en uygun pencere tipini seçer:

```
┌─────────────────────────────────────────────────────────────┐
│ Arvit Wayland Kompozitörü (arvit/core.c & arvit/xdg.c)      │
│                                                             │
│  - server->layer_top Yükseltmesi:                           │
│    Sistem diyalogları (is_system_dialog) doğrudan           │
│    server->layer_top sahne ağacına bağlanır; tüm istemci    │
│    uygulama pencerelerinin (views_tree) üzerinde yer alır.  │
│  - Tam ekran ve sıfır ofset hizalaması:                     │
│    view_set_position(view, 0, 0);                           │
│  - Odak güvencesi:                                          │
│    Sistem diyaloğu etkinken istemci pencerelerinin odağı    │
│    çalması ve diyaloğun önüne geçmesi engellenir.           │
└──────────────────────────────┬──────────────────────────────┘
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                     ▼
┌──────────────────────────────┐    ┌──────────────────────────────┐
│ Masaüstü Kabuğu Bağlamı      │    │ Bağımsız Uygulama Bağlamı    │
│ (Desktop Surface)            │    │ (Wayland Toplevel)           │
│                              │    │                              │
│ - Qt.WindowType.Dialog       │    │ - Qt.WindowType.Dialog       │
│ - WindowStaysOnTopHint       │    │ - WindowStaysOnTopHint       │
│ - FramelessWindowHint        │    │ - FramelessWindowHint        │
│ - _q_waylandAppId atanır     │    │ - _q_waylandAppId atanır     │
│ - layer_top katmanına çıkar  │    │ - layer_top katmanına çıkar  │
└──────────────────────────────┘    └──────────────────────────────┘
```

1. **Evrensel En Üst Katman (`server->layer_top`)**:
   - `VitreSystemDialog`, `Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint` bayraklarıyla bağımsız bir Wayland yüzeyi olarak oluşturulur.
   - Arvit kompozitörü, `is_system_dialog_identifier()` fonksiyonu ile sistem diyaloglarını (`vitre-system-dialog`, `[Vitre System Dialog]`) tanır ve doğrudan `server->layer_top` sahne katmanına yerleştirir.
   - Normal uygulama pencereleri `server->views_tree` içerisinde yaşadığından, hiçbir uygulama penceresi (uçbirim, tarayıcı, dosya yöneticisi) sistem diyaloglarının önüne geçemez veya diyaloğu kapatamaz.
2. **Odak ve Giriş Güvenliği**:
   - Sistem diyaloğu açıkken kompozitör seviyesinde `focus_view()` koruması devreye girer; harici istemcilerin odağı kapması ve diyaloğun arkasında kalması engellenir.
3. **Kompozitör Hizalaması (`arvit/xdg.c`)**:
   - Arvit, sistem diyaloglarını ekranın sol üst `(0, 0)` koordinatına yerleştirir. Lightbox'ın arka plan bulanıklığı tüm ekranı ve altındaki pencereleri kaplar, akrilik kart merkezde odaklı kalır.

---

## 2. Yönetici Yetki Yükseltme İş Akışı (Admin Elevation)

Artan OS'ta bir uygulama "Yönetici olarak aç" seçeneğiyle çalıştırıldığında şu güvenlik adımları işletilir:

```
[Kullanıcı "Yönetici olarak aç" seçer]
                │
                ▼
      ┌───────────────────┐
      │  AdminAuthDialog  │ ──► Şifre girişi (yerel PAM doğrulaması)
      └─────────┬─────────┘
                │ Başarılı (ReturnCode == Accepted)
                ▼
      ┌───────────────────────────────┐
      │ Desktop._smart_launch_app()   │
      │ bridge.launch_app(..., admin) │
      └─────────┬─────────────────────┘
                │
                ▼
      ┌───────────────────────────────┐
      │ toplevel_apps.launch()        │
      │ - Argüman: --as-admin         │
      │ - Env: VITRE_ADMIN=1          │
      │ - Socket: app_id_admin        │
      └─────────┬─────────────────────┘
                │
                ▼
      ┌───────────────────────────────┐
      │ VitreApplication              │
      │ - Yönetici başlık rozeti      │
      │ - Ayrık SingleInstanceGuard   │
      └───────────────────────────────┘
```

### 2.1 Yerel PAM Kimlik Doğrulaması (`auth_service.py`)

Kullanıcının şifresi `ctypes` kütüphanesi üzerinden doğrudan Linux PAM (`libpam.so.0`) servisine iletilir.
- Oturum açan kullanıcının şifresi yerel olarak doğrulanır, hiçbir yere iletilmez veya düz metin olarak saklanmaz.
- Şifre geçerli olduğunda PAM doğrulaması `PAM_SUCCESS (0)` döndürür.

### 2.2 Neden `sudo -H` Yerine `--as-admin` ve `VITRE_ADMIN=1` Kullanılır?

Linux ve Wayland ortamlarında GUI uygulamalarını doğrudan arka planda `sudo -H python3 ...` ile başlatmak şu teknik sorunlara yol açar:
1. Arka plan süreçlerinin bir terminali (tty) bulunmadığı için `sudo` komutu `sudo: a terminal is required to read the password` hatasıyla derhal kapanır.
2. `root` kullanıcısının normal kullanıcının `WAYLAND_DISPLAY` soketine ve `XDG_RUNTIME_DIR` dizinine doğrudan erişim yetkisi bulunmaz; bu durum pencerenin açılamamasına sebep olur.
3. Kullanıcı şifresini zaten `AdminAuthDialog` arayüzünde doğrulamıştır.

Bu sebeple Vitre mimarisinde:
- Uygulama grafiksel oturum kullanıcısı adına Wayland ortam değişkenleriyle başlatılır.
- Komut satırına `--as-admin` eklenir.
- Ortam değişkenlerine `VITRE_ADMIN="1"` ve `ARTAN_ADMIN="1"` atanır.
- Kök yetkisi gerektiren disk, paket ve sistem dosyası yazma işlemleri ihtiyaç anında doğrulanmış yetkiyle çalıştırılır.

### 2.3 Tekil Örneklem Güvenliği (`SingleInstanceGuard`)

`vitre-files` veya `vitre-settings` gibi tek pencere olarak çalışan uygulamalarda:
- Normal kullanıcının penceresi `artan_app_<app_id>` yerel etki alanı soketini (domain socket) dinler.
- Yönetici olarak açılan yeni pencere `artan_app_<app_id>_admin` soketini dinler.
- Bu sayede yönetici oturumu, normal kullanıcı oturumuna yönlendirilip yutulmaz; ayrı bir yükseltilmiş pencere olarak açılır.

### 2.4 Görsel Belirteçler

Yönetici kipinde çalışan tüm Vitre uygulamalarında:
1. **Pencere Başlığı**: Başlık çubuğuna kırmızı tehlike rozeti (`[Yönetici]`) eklenir.
2. **HeaderBar Rozeti**: Başlık çubuğunun sol alanına nokta göstergeli kırmızı `VitreBadge(variant="danger", text="Yönetici")` monte edilir.
3. **Uçbirim Uyarısı**: `vitre-terminal` uygulamasında kırmızı yönetici bilgi şeridi gösterilir.

### 2.5 Vitre Terminal Kök Kabuk Entegrasyonu (`PtySession`)

`vitre-terminal` yönetici kipiyle başlatıldığında (`--as-admin` veya `VITRE_ADMIN=1`):
- PTY oturumu (`pty_session.py`) alt süreç çatallanması (`os.fork`) esnasında `is_running_as_admin()` kontrolünü yapar.
- Normal kullanıcı kabuğu yerine `/usr/bin/sudo -s` başlatılarak PTY kök oturumuna (`root@Onur-PC:#`) bağlanır.
- Kullanıcının uçbirim içinde tekrar `sudo su` yazmasına gerek kalmadan doğrudan kök yetkileriyle komut çalıştırması sağlanır.

### 2.6 Harici (.deb / Sistem) Uygulamaları ve Uçbirimler (Foot vb.)

Vitre ekosistemi dışından kurulan `.deb` veya sistem ikilileri yönetici olarak başlatıldığında `AppsManager._launch_elevated()` fonksiyonu devreye girer:
- **Uçbirim Emülatörleri**: `foot`, `alacritty`, `xterm`, `kitty` ve `gnome-terminal` gibi harici uçbirimler tespit edilerek `-e sudo -s` veya `-- sudo -s` parametresiyle çağrılır. Böylece açılan harici uçbirim penceresinde etkileşimli root kabuğu hazır gelir.
- **Grafiksel ve Diğer Sistem Uygulamaları**: `sudo -E <komut>` kalıbıyla çalıştırılır; `-E` parametresi `WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR` ve oturum ortam değişkenlerini koruyarak Wayland/X11 bağlantısının kopmasını engeller.

### 2.7 Yönetici Doğrulama Diyaloğu Arayüz Tasarımı (`AdminAuthDialog`)

`AdminAuthDialog` modern Vitre UI tasarım diline tam uyumludur:
- **Buzlu Cam (Frosted Glass) Kart**: Arka plan karartmalı lightbox üzerinde 420px genişliğinde akrilik kart.
- **Kullanıcı Kartı**: Aktif kullanıcının avatarı/baş harfi ve kullanıcı adı rozeti.
- **Şifre Giriş Alanı**: Solunda kilit simgesi, sağında şifre göster/gizle göz butonu bulunur. Enter tuşu doğrudan doğrulamayı tetikler.
- **Eylem Butonları**: `VitreButton` bileşenleriyle "İptal" ve "Doğrula" (`Authenticate`) butonları yer alır.

---

## 3. Kod Örnekleri

### 3.1 Bir Uygulamayı Yönetici Olarak Başlatma

```python
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.services import toplevel_apps

# Toplevel mimari üzerinden başlatma
toplevel_apps.launch("vitre-files", as_admin=True)

# AppsManager üzerinden başlatma
apps_manager.launch("vitre-terminal", as_admin=True)
```

### 3.2 Uygulama İçerisinde Yönetici Durumunu Denetleme

```python
from src.vitre_shell.services.auth_service import is_running_as_admin

if is_running_as_admin():
    print("Uygulama yönetici haklarıyla çalışıyor.")
else:
    print("Normal kullanıcı oturumu.")
```

