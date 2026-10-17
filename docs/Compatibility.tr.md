# Debian (.deb) ve Üçüncü Taraf Uygulama Uyumluluğu

Bu belge, **Artan Linux** ve **Vitre Masaüstü Ortamı'nın (Vitre DE)** standart Debian (`.deb`) paketleri ve harici yazılım ekosistemleri (GTK, Qt, Electron, Flatpak, Wine/Proton, Steam) ile nasıl %100 sorunsuz ve uyumlu çalıştığını açıklamaktadır.

---

## 1. Uyumluluk Genel Bakışı

Artan Linux doğrudan **Debian GNU/Linux** (Trixie/Bookworm) tabanı üzerine inşa edilmiştir. `apt`, `dpkg` veya grafiksel mağaza üzerinden yüklenen uygulamalar, herhangi bir ara katman veya emülasyon gecikmesi olmaksızın saf yerel performansla çalışır.

```
+-------------------------------------------------------------------------------+
|                       Artan Linux Masaüstü Ortamı                             |
+-------------------------------------------------------------------------------+
|   Yerel Vitre Uygulamaları         |      Harici Debian (.deb) Paketleri      |
|   (vitre_files, vitre_calc vb.)    |      (Firefox, VLC, GIMP, VS Code)       |
|                                    |                                          |
|   Mimari Çatı:                     |      Arayüz Araç Setleri:                |
|   - VitreApplication Yaşam Döngüsü |      - GTK 3 / GTK 4                     |
|   - Vitre UI (Akrilik Cam)         |      - Standart Qt 5 / Qt 6              |
|   - Tekil Oturum (IPC)             |      - Electron / Chromium               |
+------------------------------------+------------------------------------------+
|                  Arvit Wayland Bileştiricisi (C / wlroots)                    |
|   - xdg_shell protokolü (Yerel Wayland istemcileri)                           |
|   - Xwayland sunucusu (Geleneksel X11 uygulamaları ve Oyunlar)                |
+-------------------------------------------------------------------------------+
|                  Debian GNU/Linux Temel Sistemi ve Linux Çekirdeği            |
+-------------------------------------------------------------------------------+
```

---

## 2. Harici Uygulamalar Neden Kusursuz Çalışır?

### 1. Evrensel Ekran Protokolleri (Wayland & Xwayland)
- Artan Linux'ta pencereleri yöneten görüntü sunucusu **Arvit**'tir (C / wlroots 0.18).
- Modern uygulamalar (Firefox, Chromium, mpv, OBS Studio vb.) doğrudan yerel Wayland `xdg_shell` protokolü üzerinden ekrana çizilir.
- Eski X11 uygulamaları ve Wine/Steam altındaki oyunlar şeffaf **Xwayland** hızlandırmasıyla çalışır.
- Pencerelerin üst üste binmesi (stacking), boyutlandırılması, çalışma alanları ve odaklanma doğrudan bileştirici (Arvit) seviyesinde yönetilir; bu mekanizma istemci uygulamanın hangi dilde yazıldığından tamamen bağımsızdır.

### 2. `VitreApplication` ile Standart Uygulamaların Farkı
`VitreApplication` bir **Uygulama Seviyesi Geliştirme Çatısıdır (SDK)**. Şunlarla eşdeğerdir:
- GNOME için `AdwApplication` / `GtkApplication`
- KDE için `KApplication`

Nasıl ki GNOME masaüstünde hem GTK'lı Nautilus hem de Qt'li VLC veya Electron'lu Slack sorunsuz çalışıyorsa; Artan Linux üzerinde de yerel akrilik Vitre uygulamaları ve standart Debian uygulamaları yan yana mükemmel bir uyumla çalışır.

### 3. XDG Masaüstü Entegrasyonu (Başlatıcı & Dock)
Sisteme bir Debian paketi kurduğunuzda (`sudo apt install vlc`):
- Paket, `/usr/share/applications/` altına `.desktop` metaveri dosyasını yerleştirir.
- **Vitre Başlatıcısı (Launcher)** evrensel **Freedesktop (XDG) Masaüstü Giriş Standartlarına** tam uyumludur.
- Kurulan uygulama anında arama kutusunda, kategorilerde ve uygulama menüsünde kendi özgün ikonuyla listelenir.
- Çalışan pencereler `arvit.sock` üzerinden takip edilir; Vitre Dock ve Panel üzerinde simge durumuna küçültme, büyütme ve görev değiştiriciye (Alt+Tab) otomatik dahil edilir.

### 4. İmleç ve Tema Bütünlüğü
- **İmleç Teması**: `cursor_service` ve Xcursor standartları (`/usr/share/icons/default/index.theme`) üzerinden sistem genelinde senkronize edilir; pencereler arası geçişte imleç değişmez.
- **GTK Tema Köprüsü**: Standart GTK uygulamaları, Koyu/Açık tema tercihlerini `/etc/gtk-3.0/settings.ini` ve `gsettings` üzerinden devralır.
- **Ses Altyapısı**: Düşük gecikmeli, modern **PipeWire** ve WirePlumber mimarisi üzerinden tüm uygulamalar için kesintisiz ses çıkışı sağlanır.

---

## 3. Uyumluluk Matrisi

| Kategori | Tipik Uygulamalar | Çalışma Katmanı | Uyumluluk Durumu |
| :--- | :--- | :--- | :---: |
| **Vitre Yerel Uygulamaları** | Dosyalar, Terminal, Hesap Makinesi, Not Defteri, Ayarlar | Python / PySide6 / VitreApplication | **%100 Yerel** (Akrilik Cam) |
| **Debian GTK Uygulamaları** | Firefox, GIMP, Inkscape, LibreOffice | Wayland / GTK 3 / GTK 4 | **%100 Tam Uyumlu** |
| **Debian Qt Uygulamaları** | VLC, Krita, VirtualBox, OBS Studio | Wayland / Qt 5 / Qt 6 | **%100 Tam Uyumlu** |
| **Electron Uygulamaları** | VS Code, Discord, Spotify, Slack | Wayland (`--enable-features=UseOzonePlatform`) | **%100 Tam Uyumlu** |
| **Oyunlar & Wine** | Steam, Lutris, Heroic, Proton oyunları | Xwayland + Vulkan / OpenGL | **%100 Tam Uyumlu** |

---
