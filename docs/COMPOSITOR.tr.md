# 🖥️ Arvit Bileştirici Planı — "Artan-Vitre" Görüntü Sunucusu Yol Haritası

Hedef: Vitre masaüstünü labwc yerine kendi bileştiricimiz **Arvit** üzerinde
çalıştırmak — tuş yönetimi (Alt+Tab), çıktı/çözünürlük politikası, bulanıklık
ve animasyonlar ile oturum entegrasyonunda tam sahiplenme için.

[🇬🇧 English version](COMPOSITOR.md)

> **Durum: F3 tam olarak uygulandı.** `arvit/` (v1.0.0.202610) bileştirici
> yönetimli açılış/kapanış opaklık animasyonları (ease-out cubic), GLES2
> GPU bulanıklık hattı (katman yüzeyleri arkasında çoklu geçişli Gaussian
> buzlu cam) ve uygulama başına kare bütçesi takibi (commit-aralığı EMA,
> dirty-flag render zamanlaması) ekler. F3'ün üç ana sütunu — animasyonlar,
> bulanıklık, kare bütçeleri — artık yerinde.
>
> **F4 GPU desteği devam ediyor.** Çalışma zamanı GPU üreticisi algılama
> (`glGetString(GL_RENDERER)`), otomatik NVIDIA/VM sorun giderme
> (`WLR_NO_HARDWARE_CURSORS`), GPU üreticisi enumu (AMD, Intel, NVIDIA,
> Qualcomm, Mali, virtio, VMware). `docs/HARDWARE_MATRIX.md` tam GPU/sürücü/
> giriş uyumluluk matrisini belgeler.
>
> **F4 güvenlik sertleştirmesi uygulandı.** Oturum kilidi sırasında VT
> anahtarı engellendi, kilidi sırasında klavye olayları iletilmez,
> kilidi sırasında katman-kabuğu yüzeyleri reddedilir, kilit
> aktivasyonunda klavye/fare odağı kaldırılır, başlatma komutu sertleştirildi
> (fork hata işleme, exec hatasında `_exit()`, kabuksuz çalışma için
> `ARVIT_NO_SHELL`), istemci başına görüntü limiti (`ARVIT_MAX_VIEWS=128`).
>
> **F4 touch/gesture desteği eklendi.** Dokunmatik ekran giriş işleme
> (`wl_touch` down/up/motion/cancel/frame ile layout koordinat dönüşümü),
> touchpad gesture yönlendirmesi (swipe/pinch/hold `zwp_pointer_gestures_v1`
> ile), `WL_SEAT_CAPABILITY_TOUCH` dinamik yeteneği. Tablet (kalem/stylus)
> ileriki çalışma için ertelendi.

---

## İçindekiler

- [1. Tek Açıklama: Bileştirici = Görüntü Sunucusu](#1-tek-açıklama-bileştirici--görüntü-sunucusu)
- [2. Rota Kararı](#2-rota-kararı)
- [3. Hedef Mimari](#3-hedef-mimari)
- [4. Protokol Kapsamı (MVP → Tam)](#4-protokol-kapsamı-mvp--tam)
- [5. Aşamalar ve Kabul Kriterleri](#5-aşamalar-ve-kabul-kriterleri)
- [6. Efor ve Risk Analizi](#6-efor-ve-risk-analizi)
- [7. Depo Etkisi](#7-depo-etkisi)
- [8. Tek Bileştirici: Arvit](#8-tek-bileştirici-arvit)

---

## 1. Tek Açıklama: Bileştirici = Görüntü Sunucusu

Wayland'de X11'deki gibi ayrı "görüntü sunucusu + bileştirici" ikilisi yoktur.
**Bileştirici, görüntü sunucusunun ta kendisidir**: DRM/KMS mod yönetimi,
girdi (libinput), GPU tamponları (GBM/EGL) ve istemcilerle konuşulan Wayland
protokolleri onundur. Yani "Arvit" tek bileşendir: Vitre'yi barındıran bir
Wayland bileştiricisi / görüntü sunucusu.

## 2. Rota Kararı

| Rota | Anlamı | Karar |
| :--- | :--- | :--- |
| **A. wlroots tabanlı Arvit (C)** | `wlroots` üzerine kurulu kendi bileştiricimiz (labwc ve Sway ile aynı temel). Politika (tuşlar, çıktılar, animasyonlar) bizim; DRM, girdi ve protokol altyapısı wlroots'un. | **Önerilen.** Sıfırdan yazmaya göre 10–100 kat az iş, önemli olan her yerde tam kontrol. labwc çatalı veya `tinywl` tarzı minimal taban da geçerli başlangıçtır. |
| B. QtWayland C++ bileştirici | C++/Qt ile `QtWaylandCompositor` modülü, Vitre kabuğu Python kalır. Qt entegrasyonu daha şık ama protokol kuyruğu A ile aynı ve ikinci araç zinciri bakım ister. | Yedek seçenek. Derin Qt sahne-grafik entegrasyonu zorunlu olursa tekrar değerlendirilir. |
| C. Sıfırdan (wlroots'suz) | Kendi DRM/KMS, GBM/EGL, libinput, xkbcommon, tüm protokoller ve Xwayland. | **Elendi.** Ekip ölçeğinde, yıllarca süren iştir (tek başına NVIDIA cilveleri bir projedir). Sorun listemizde bunu gerektiren hiçbir şey yok. |
| D. Python bileştirici | `pywayland` tarzı, gerçek istemcileri barındıran bileştirici. | Elendi. Girdi/kare yolunda GC duraklamaları + GIL; üretim örneği yok. |

A rotası gerçek sorunlarımızı çözer: Alt+Tab bir daha asla araya giremez
(rakip bileştirici tuş haritası yok), çıktı politikası bizimdir
(`wlr-randr` çengeline gerek yok) ve bulanıklık/animasyon zamanla GPU'ya taşınır.

## 3. Hedef Mimari

```
┌────────────────────────────────────────────────────────────┐
│ Arvit (C, wlroots) — görüntü sunucusu + bileştirici        │
│  tuş politikası • çıktı politikası • sahne grafiği • efekt │
│  uygulama pencereleri: yığılma, odak, alan, taşıma, boyut  │
│  Xwayland rootful (ileri aşamalarda)                       │
└───────────────┬────────────────────────────────────────────┘
                │ Wayland protokolleri (xdg-shell, layer-shell, …
┌───────────────↓──────────────┐  ┌──────────────────────────┐
│ Vitre Kabuğu (PySide6)       │  │ Vitre Uygulamaları       │
│  layer-shell istemcisi:      │  │  xdg-shell istemcileri:  │
│  paneller, dock, menü,       │  │  terminal, dosyalar,     │
│  Alt+Tab, OSD                │  │  mağaza, ayarlar,        │
│  (arvit.sock →               │  │  posta…                  │
│   FOCUS/CLOSE/MINIMIZE/      │  │  her biri kendi süreci   │
│   RESTORE/WORKSPACE)         │  │                          │
└──────────────────────────────┘  └──────────────────────────┘
```

Vitre Python/Qt kalır. Arvit, `vitre-session` aday listesinde labwc'nin yerini
alan bir C bileşenidir. Kabuğu onunla iki kanal bağlar:

1. **Standart Wayland** — uygulama pencereleri için `xdg-shell`, paneller ve
   dock için `wlr-layer-shell`, giriş için `wl-seat`, küçük resimler için
   `wlr-screencopy`.
2. **Arvit kontrol soketi** — `$XDG_RUNTIME_DIR/arvit.sock` (yedek
   `/tmp/arvit.sock`) konumunda küçük bir satır tabanlı Unix soketi. Kabuğun
   Wayland üzerinden doğrudan adres gösteremediği bileştiriciye ait pencereleri
   *yönetmesini* sağlar. Uygulamaların üst düzey istemci olması nedeniyle
   vardır.

### Kontrol Soketi Komutları

Protokol, satır sonu ile ayrılmış ASCII'dir ve satır başına 512 bayt sınırlıdır.
Pencere kimlikleri, `WINDOWS` komutunun döndürdüğü `%p` görüntü işaretçileridir.

| Komut | Amaç | Çağıran |
| :--- | :--- | :--- |
| `PING` / `WINDOWS` / `WORKSPACES` / `VIEWSTATE` | Sağlık sorgusu ve JSON durum dökümleri | kabuk, tanılama |
| `BIND:<jeton>:<id>` / `UNBIND:<jeton>` | Başlatma jetonunu eşlenmiş görüntüye bağla | `toplevel_apps.py` |
| `FOCUS:<id>` / `CLOSE:<id>` | Pencereyi öne getir veya yok et | `external_windows.py` |
| `MINIMIZE:<id>` / `RESTORE:<id>` / `TOGGLE_MIN:<id>` | Görünürlük kontrolü | `external_windows.py` |
| `MAXIMIZE:<id>` / `RESTORE_SIZE:<id>` / `TOGGLE_MAX:<id>` | Boyut kontrolü | kabuk |
| `BEGINMOVE:<jeton>` / `POS:<jeton>` | Etkileşimli taşıma (istemci başlatmalı sürükleme) | `core/window_move.py` |
| `WORKSPACE:<n>` / `TAG:<id>:<ws>` | Çalışma alanı geçişi ve ataması | `workspace_service.py` |
| `WORKAREA:x,y,w,h` | Panel farkında kullanılabilir alan | `workspace_service.py` |
| `THUMB:<view>:<w>x<h>` | Dock önizlemeleri için canlı küçük resim PNG'si | `external_windows.py` |
| `OVERLAY:<0\|1\|2>` / `OVERLAY:?` | Kabuk yüzeyini uygulamaların üstüne kaldır / indir | `main.py` |
| `CURSOR:<tema>:<boyut>` | Donanım imleç temaları | `cursor_service.py` |

`WINDOWS`, kimlik ve başlığın yanında her görüntü için `focused`, `maximized`
ve `x`/`y`/`width`/`height` değerlerini de bildirir: odak ve geometri
bileştiricinin mülkiyetindedir ve kabuk ikisine de ihtiyaç duyar (dock
vurgusu, pencere önizlemeleri).

### Kabuk Menüleri Neden OVERLAY İhtiyaç Duyuyor

Kabuk tüm arayüzünü — paneller, dock, başlatıcı, hızlı ayarlar, Alt+Tab
değiştiricisi — tek bir masaüstü yüzeyinin çocuk widget'ları olarak çizer ve
bileştirici bu yüzeyi sahne grafiğinin en altında tutar. Yani kabuğun
gösterdiği her şey uygulama pencerelerinin *altında* çizilir.

`OVERLAY`, "kapalı" dışında iki modda çalışır:

| Mod | Kullanan | Uygulamalar |
| :--- | :--- | :--- |
| `1` | başlatıcı, panel uçuş menüleri, Alt+Tab, bildirim merkezi | gizlenir; klavye kabuğa geçer |
| `2` | dock pencere önizlemesi | tam yerlerinde kalır, kabuk üstlerine çizer |

Mod 1 modal bir moddur: gizlediği pencereler görüntünün üzerinde
`overlay_hidden` ile etiketlenir ve overlay kapandığında geri gelir —
kullanıcının zaten küçülttüğü pencereler küçük kalır, başka çalışma
alanına etiketlenmiş pencerelere dokunulmaz (geri yüklemek onları etkin
çalışma alanına taşırdı). Overlay açıkken eşlenen bir pencere de etiketlenip
gizlenir; böylece başlatıcı, hâlâ kapanış animasyonu olan menünün üstünden
yeni pencere açamaz.

Mod 2 bir göz atmedir (peek). Kabuk masaüstü yüzeyini yarı saydam yapar ve
duvar kağıdını gizler; böylece yüzeyin boş kalan yerlerinden uygulama
pencereleri görünürken dock, paneller ve önizleme kutuları onların üstüne
çizilir. Mod 2 klavyeyi almaz: kullanıcı hâlâ o uygulamada çalışıyordur.
Odaklanan her pencere, shell yüzeyi ondan sonra tekrar yukarı kaldırılır;
aksi hâlde yeni odaklanan uygulama, onu önizleyen kutuyu kapatırdı.

`WINDOWS` ayrıca xdg popup'larını listelemez ve kabuk kendi yüzeylerini uygulama
kimliğinden eler; böylece menülerin ve diyalogların her biri görev çubuğunda
bir maddeye dönüşmez.

### Uygulamalar Neden Kendi Penceresini Taşıyamaz?

Wayland altında bir istemcinin kendi yüzeyini yeniden konumlandırmak için
ayrıcalıklı bir yolu yoktur — bu bileştiricinin işidir. Bu nedenle etkileşim
tersine çevrilir: kullanıcı uygulamanın başlık çubuğunu sürükler, uygulama
`BEGINMOVE:<jeton>` gönderir ve bileştirici sürükleme bitene kadar
`POS:<jeton>` komutlarını izler. `src/vitre_shell/core/window_move.py` bunu
`install_titlebar_drag(widget)` ile sarmalayıp her üst düzey uygulamaya sunar;
uygulamalar pencere kurucularından bu çağrıyı yapar. `Jeton`,
`toplevel_apps.launch()` tarafından her başlatmada üretilir ve
`VITRE_WINDOW_TOKEN` olarak ortama enjekte edilir; böylece aynı uygulamanın
eşzamanlı örnekleri birbirinden ayırt edilebilir kalır.

## 4. Protokol Kapsamı (MVP → Tam)

MVP (bizim için günlük kullanılabilir sürücü):
`xdg-shell` (pencereler, açılır menüler), `wlr-layer-shell` (panel/dock/menü),
`xdg-output`, `wl-seat` (klavye/fare), `wl-shm` + `linux-dmabuf` (tamponlar),
`xdg-decoration` (sunucu-modu pazarlığı → Vitre kendi süslemesini çizer).

Sonrası: `wlr-screencopy` (ekran görüntüleri/küçük resimler), `ext-idle-notify`
(kilit/boşta), `input-method` (IME/CJK), tablet, tam Xwayland (X11 eski
uygulamalar), çoklu GPU / tak-çıkar dayanıklılığı.

## 5. Aşamalar ve Kabul Kriterleri

- **F0 — Karar spike'ı (bu belgeyle tamam).** Çıkış: A rotası onaylı.
- **F1 — Arvit MVP.** Minimal wlroots bileştiricisi (veya labwc çatalı): tek
  çıktı, klavye/fare, `vitre-session` başlatma, Alt+Tab yapısı gereği
  Vitre'nindir, VM pencere boyutunu izler. `arvit` `.deb` olarak paketlenir,
  `vitre-session` içinde ilk aday olur (o aşamada labwc yedeği korunuyordu;
  sonradan kaldırıldı, bkz. §8).
  *Kabul: ISO, QEMU + VirtualBox'ta Arvit üzerinde Vitre'ye açılır;
  `wlr-randr` geçici çözümüne gerek yok; Alt+Tab yabancı seçiciye kaçmaz.*
- **F2 — Parite.** Çoklu çıktı, çıktı başına ölçek, Xwayland, oturum
  kilidi/boşta, çıktı tak-çıkar, çökmede girişe dönüş (siyah donma yok).
  *Kabul: çift monitör + X11 uygulaması çalışır; kablo tak-çıkar atlatılır.*
- **F3 — İmza.** Kabuk yüzeyleri arkasında GPU bulanıklığı, bileştirici
  yönetimli pencere açılış/kapanış animasyonları, uygulama başına kare bütçesi.
  *Kabul: probe + manuel liste (TESTING.tr.md §7) gerçek donanım ve VM'de yeşil.*
- **F4 — Donanım matrisi ve sertleştirme.** NVIDIA (özel sürücü + NVK),
  AMD/Intel dGPU+iGPU, dokunmatik yüzeyler/tabletler, güvenlik incelemesi
  (istemci yalıtımı, kabuk kaçışı yok), wlroots sürüm takip politikası.
  *Kabul: matris yeşil; olumsuz/protokol testleri geçer.*

## 6. Efor ve Risk Analizi

Tek geliştirici, yarı zamanlı dürüst aralıklar (wlroots bilgisinin ilk gün
değil, yolda edinildiği varsayımıyla):

| Aşama | Tahmin | En büyük bilinmez |
| :--- | :--- | :--- |
| F1 MVP | 2–4 ay | wlroots sahne grafiği + çıktı kurulumu öğrenme eğrisi |
| F2 Parite | 3–6 ay | Xwayland + tak-çıkar uç durumları |
| F3 İmza | 2–3 ay | VM akıcılığını bozmadan efekt hattı |
| F4 Matris/sertleştirme | sürekli | NVIDIA davranışları, wlroots API değişimi |

Riskler ve önlemler:

1. **Bileştirici çökmesi = oturum kaybı.** Önlem: `vitre-session` içindeki
   çökme sayacı (zaten var) + F2'de çökmede girişe dönüş.
2. **wlroots API değişimi.** Önlem: Debian Trixie `wlroots` sürümüne
   sabitleme; yükseltme bizim takvimimizle, upstream'in değil.
3. **NVIDIA.** Önlem: F4 kapısı — önce Nouveau/NVK, özel sürücü destek
   iddiasından önce matriste açıkça yer alır.
4. **Bakım yükü.** Bileştirici sonsuza dek bakılan bileşendir. Önlem: Arvit
   politika katmanını ince tutma; genel düzeltmeleri upstream wlroots'a itme.
   (Burada varsayılan labwc yedeği sonradan kaldırıldı, bkz. §8.)
5. **Güvenlik.** Görüntü sunucusu güven sınırıdır. Önlem: F4 incelemesi;
   F1–F2'de özel ayrıcalıklı protokol yok.

## 7. Depo Etkisi

- Yeni: `arvit/` (C kaynak, Meson derleme), `config/wayland/arvit/` (Arvit
  yapılandırması + autostart kancası), `arvit` `.deb` için `debian/` girdisi
  veya `arvit/` paketlemesi.
- Değişen: `config/wayland/vitre-session` (Arvit ilk aday),
  `build-iso/package-list.chroot` (`arvit` eklenir; labwc yedek girdisi sonradan kaldırıldı),
  `docs/TESTING.tr.md` §7 (Arvit matrisi satırları), bu yol haritası.
- Değişmeyen: Vitre kabuğunun dili; layer-shell sözleşmesi. Kabuk ayrıca üst düzey
  uygulama pencerelerini yönetmek için kontrol soketine bağımlıdır (bkz. §3).

## 8. Tek Bileştirici: Arvit

Arvit, Vitre masaüstünün tek bileştiricisidir. labwc olarak yedek olarak
kullanılan bileştirici kaldırılmıştır. `vitre-session` yalnızca Arvit'i
başlatır (`CANDIDATES="arvit"`) ve Wayland hiç başlamazsa Xvfb + X11 yedeğine
düşer. Eski labwc yapılandırması tarihsel referans için
`backup/labwc-config-backup/` altında korunmuştur.
