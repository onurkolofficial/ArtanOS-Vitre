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
│  Xwayland rootful (ileri aşamalarda)                       │
└───────────────┬────────────────────────────────────────────┘
                │ Wayland protokolleri (xdg-shell, layer-shell, …)
┌───────────────▼────────────────────────────────────────────┐
│ Vitre Masaüstü (Python/PySide6, dili değişmez)             │
│  layer-shell istemcisi: paneller, dock, menü, Alt+Tab, OSD │
│  gömülü uygulamalar VitreWindowManager ile (bugünkü gibi)  │
└────────────────────────────────────────────────────────────┘
```

Vitre Python/Qt kalır. Arvit, `vitre-session` aday listesinde labwc'nin yerini
alan yeni bir C bileşenidir; aralarındaki sözleşme özel IPC değil, standart
Wayland (+ `wlr-layer-shell`) protokolleridir — bu sayede labwc her aşamada
çalışan yedek olarak kalır.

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
  `vitre-session` içinde ilk aday olur, labwc yedek kalır.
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
   politika katmanını ince tutma; genel düzeltmeleri upstream wlroots'a itme;
   labwc yedeğini asla kaldırma.
5. **Güvenlik.** Görüntü sunucusu güven sınırıdır. Önlem: F4 incelemesi;
   F1–F2'de özel ayrıcalıklı protokol yok.

## 7. Depo Etkisi

- Yeni: `arvit/` (C kaynak, Meson derleme), `config/wayland/arvit/` (Arvit
  yapılandırması + autostart kancası), `arvit` `.deb` için `debian/` girdisi
  veya `arvit/` paketlemesi.
- Değişen: `config/wayland/vitre-session` (Arvit ilk aday),
  `build-iso/package-list.chroot` (`arvit` eklenir, `labwc` yedek kalır),
  `docs/TESTING.tr.md` §7 (Arvit matrisi satırları), bu yol haritası.
- Değişmeyen: Vitre kabuğunun dili ve mimarisi; layer-shell sözleşmesi.

## 8. Tek Bileştirici: Arvit

Arvit, Vitre masaüstünün tek bileştiricisidir. labwc olarak yedek olarak
kullanılan bileştirici kaldırılmıştır. `vitre-session` yalnızca Arvit'i
başlatır; geri dönüş veya otomatik düşme mekanizması bulunmamaktadır.
