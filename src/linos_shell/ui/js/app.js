/* ==========================================================================
   LinOS Desktop Environment - Interactive Shell Engine & Window Manager
   ========================================================================== */

const TERMINAL_SVG = `<svg viewBox="0 0 48 48" width="28" height="28" fill="none" style="display:inline-block;vertical-align:middle;"><rect width="48" height="48" rx="8" fill="#2b3035"/><rect x="1" y="1" width="46" height="46" rx="7" stroke="rgba(255,255,255,0.12)" stroke-width="1"/><path d="M18 14L28 24L18 34" stroke="#ffffff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const TERMINAL_SVG_SMALL = `<svg viewBox="0 0 48 48" width="18" height="18" fill="none" style="display:inline-block;vertical-align:middle;"><rect width="48" height="48" rx="8" fill="#2b3035"/><path d="M18 14L28 24L18 34" stroke="#ffffff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

class LinOSShell {
  constructor() {
    this.wallpapers = [
      'wallpaper_1.jpg',
      'wallpaper_2.jpg',
      'wallpaper_3.jpg',
      'wallpaper_4.jpg',
      'wallpaper_5.jpg',
      'wallpaper_6.jpg',
      'wallpaper_7.jpg'
    ];
    this.currentWallpaper = 'wallpaper_3.jpg';
    this.activeWorkspace = 1;
    this.openWindows = [];
    this.activeWindowId = null;
    this.windowZIndex = 100;

    // Persistent Window Sizes
    this.savedWindowSizes = {};
    try {
      this.savedWindowSizes = JSON.parse(localStorage.getItem('linos_window_sizes') || '{}');
    } catch (e) {
      this.savedWindowSizes = {};
    }

    // Pinned Apps in Dock
    this.pinnedApps = ['files', 'terminal', 'store', 'settings', 'sysmon', 'browser'];
    try {
      const savedPinned = JSON.parse(localStorage.getItem('linos_pinned_apps'));
      if (Array.isArray(savedPinned) && savedPinned.length > 0) {
        this.pinnedApps = savedPinned;
      }
    } catch (e) {
      this.pinnedApps = ['files', 'terminal', 'store', 'settings', 'sysmon', 'browser'];
    }

    // Desktop Shortcuts (Grid column and row based)
    this.desktopShortcuts = [
      { id: 'store', col: 0, row: 0 },
      { id: 'files', col: 0, row: 1 },
      { id: 'terminal', col: 0, row: 2 },
      { id: 'settings', col: 0, row: 3 }
    ];
    try {
      const savedShortcuts = JSON.parse(localStorage.getItem('linos_desktop_shortcuts'));
      if (Array.isArray(savedShortcuts) && savedShortcuts.length > 0) {
        this.desktopShortcuts = savedShortcuts.map((s, idx) => ({
          id: s.id,
          col: s.col !== undefined ? s.col : (s.x !== undefined ? Math.max(0, Math.floor(s.x / 86)) : 0),
          row: s.row !== undefined ? s.row : (s.y !== undefined ? Math.max(0, Math.floor(s.y / 96)) : idx)
        }));
      }
    } catch (e) {
      // defaults
    }

    // System State
    this.state = {
      volume: 65,
      isMuted: false,
      brightness: 80,
      wifiEnabled: true,
      wifiSsid: "LinOS-Secure-5G",
      bluetoothEnabled: true,
      darkMode: true,
      blurEnabled: true,
      panelMode: "bottom", // "bottom" (Alt Çubuk) or "double" (Alt ve Üst Çubuk)
      topFloating: true,   // true (Yüzen Üst Panel) or false (Üste Yapışık)
      dockWidth: "fit",   // "full" (Tam Genişlik) or "fit" (İçerik)
      dockFloating: true,  // true (Yüzen Alt Panel) or false (Alta Yapışık)
      appAlign: "center",  // "left" | "center" | "right"
      panelPos: "center",  // "left" | "center" | "right"
      dndEnabled: false,
      battery: 88,
      isCharging: false,
      notifications: [
        {
          id: 1,
          title: "LinOS 1.0 Başlatıldı",
          body: "Debian tabanlı LinOS Masaüstü Ortamı hazır.",
          time: "Şimdi",
          icon: "🚀"
        },
        {
          id: 2,
          title: "LinOS Mağaza Hazır",
          body: "Yeni yazılımları keşfedin veya güncellemeleri kontrol edin.",
          time: "Şimdi",
          icon: "🛍️"
        }
      ]
    };

    this.apps = [
      { id: 'store', name: 'LinOS Mağaza', icon: '🛍️', category: 'Sistem Araçları', desc: 'Uygulama merkezi ve paket yöneticisi' },
      { id: 'settings', name: 'LinOS Ayarlar', icon: '⚙️', category: 'Ayarlar & Yapılandırma', desc: 'Masaüstü, panel ve sistem tercihleri' },
      { id: 'terminal', name: 'LinOS Terminal', icon: TERMINAL_SVG, isSvg: true, category: 'Sistem Araçları', desc: 'Gelişmiş komut satırı' },
      { id: 'files', name: 'Dosya Yöneticisi', icon: '📁', category: 'Sistem Araçları', desc: 'Dosya ve klasör yönetimi' },
      { id: 'sysmon', name: 'Sistem Monitörü', icon: '📊', category: 'Sistem Araçları', desc: 'CPU, RAM ve süreç izleme' },
      { id: 'browser', name: 'Web Tarayıcısı', icon: '🌐', category: 'İnternet & Ağ', desc: 'Hızlı ve güvenli web tarayıcısı' },
      { id: 'editor', name: 'Metin Düzenleyici', icon: '📝', category: 'Ofis & Belgeler', desc: 'Kod ve metin düzenleme' },
      { id: 'media', name: 'Medya Oynatıcı', icon: '🎵', category: 'Medya & Ses', desc: 'Müzik ve video oynatıcı' },
      { id: 'calc', name: 'Hesap Makinesi', icon: '🧮', category: 'Yardımcı Programlar', desc: 'Matematiksel işlemler' }
    ];

    // LinOS Store Catalog
    this.storeCatalog = [
      {
        id: 'vscode',
        name: 'Visual Studio Code',
        icon: '💻',
        developer: 'Microsoft & Community',
        category: 'Geliştirme',
        version: '1.92.0',
        size: '98 MB',
        source: 'Debian APT',
        rating: '4.9',
        downloads: '1.2M',
        featured: true,
        desc: 'Modern, zengin eklenti ekosistemine ve entegre Git desteğine sahip kod editörü.',
        details: 'Visual Studio Code; JavaScript, TypeScript, Python, C++, Rust ve yüzlerce dil için akıllı kod tamamlama (IntelliSense), hata ayıklama ve Git entegrasyonu sunar.'
      },
      {
        id: 'firefox',
        name: 'Mozilla Firefox',
        icon: '🦊',
        developer: 'Mozilla Foundation',
        category: 'İnternet',
        version: '128.0.3esr',
        size: '72 MB',
        source: 'Debian APT',
        rating: '4.8',
        downloads: '2.5M',
        featured: true,
        desc: 'Gizlilik odaklı, hızlı ve açık kaynaklı web tarayıcısı.',
        details: 'Gelişmiş izlenme koruması, WebExtensions desteği ve optimize edilmiş Gecko motoru ile yüksek performanslı internet deneyimi.'
      },
      {
        id: 'gimp',
        name: 'GIMP Image Editor',
        icon: '🎨',
        developer: 'The GIMP Team',
        category: 'Grafik & Tasarım',
        version: '2.10.38',
        size: '145 MB',
        source: 'LinOS Flatpak',
        rating: '4.6',
        downloads: '850K',
        featured: true,
        desc: 'Profesyonel düzeyde katmanlı görsel düzenleme ve dijital çizim yazılımı.',
        details: 'GIMP; fotoğraf rötuşlama, görsel kompozisyonu ve grafik tasarım için zengin fırça ve filtre kütüphaneleri sunar.'
      },
      {
        id: 'blender',
        name: 'Blender 3D Suite',
        icon: '🧊',
        developer: 'Blender Foundation',
        category: 'Grafik & Tasarım',
        version: '4.2.0 LTS',
        size: '310 MB',
        source: 'Debian APT',
        rating: '4.9',
        downloads: '950K',
        featured: true,
        desc: '3D modelleme, animasyon, render ve VFX için eksiksiz açık kaynaklı paket.',
        details: 'Cycles ve Eevee render motorları, heykel araçları ve tam video düzenleme özellikleri içerir.'
      },
      {
        id: 'libreoffice',
        name: 'LibreOffice Suite',
        icon: '📄',
        developer: 'The Document Foundation',
        category: 'Ofis & Üretkenlik',
        version: '24.2.5',
        size: '220 MB',
        source: 'Debian APT',
        rating: '4.7',
        downloads: '1.8M',
        featured: false,
        desc: 'Writer, Calc, Impress ve Draw içeren güçlü ofis yazılım paketi.',
        details: 'Microsoft Office belgeleriyle tam uyumlu, açık standartlı ofis üretkenlik paketi.'
      },
      {
        id: 'vlc',
        name: 'VLC Media Player',
        icon: '🎬',
        developer: 'VideoLAN',
        category: 'Medya & Ses',
        version: '3.0.21',
        size: '48 MB',
        source: 'Debian APT',
        rating: '4.9',
        downloads: '3.1M',
        featured: true,
        desc: 'Tüm video ve ses codec formatlarını sorunsuz oynatan medya oynatıcı.',
        details: 'Ekstra codec yüklemeye gerek duymadan MKV, MP4, FLAC, AVI gibi yüzlerce formatı anında çalıştırır.'
      },
      {
        id: 'obs',
        name: 'OBS Studio',
        icon: '📹',
        developer: 'OBS Project',
        category: 'Medya & Ses',
        version: '30.2.2',
        size: '115 MB',
        source: 'LinOS Flatpak',
        rating: '4.8',
        downloads: '720K',
        featured: false,
        desc: 'Canlı yayın ve yüksek kaliteli ekran kaydı için endüstri standardı araç.',
        details: 'PipeWire ve Wayland ekran yakalama entegrasyonu ile Twitch, YouTube ve yerel kayıt desteği.'
      },
      {
        id: 'discord',
        name: 'Discord Desktop',
        icon: '💬',
        developer: 'Discord Inc.',
        category: 'İnternet',
        version: '0.0.60',
        size: '88 MB',
        source: 'LinOS Flatpak',
        rating: '4.7',
        downloads: '1.4M',
        featured: false,
        desc: 'Sesli, görüntülü ve yazılı topluluk iletişim platformu.',
        details: 'Düşük gecikmeli sesli sohbet, ekran paylaşımı ve zengin sunucu yönetimi özellikleri.'
      },
      {
        id: 'spotify',
        name: 'Spotify Music',
        icon: '🎵',
        developer: 'Spotify AB',
        category: 'Medya & Ses',
        version: '1.2.40',
        size: '120 MB',
        source: 'LinOS Flatpak',
        rating: '4.8',
        downloads: '2.1M',
        featured: false,
        desc: 'Milyonlarca şarkı ve podcast içeren dijital müzik akış servisi.',
        details: 'Kişiselleştirilmiş çalma listeleri, çevrimdışı dinleme ve yüksek kaliteli ses akışı.'
      },
      {
        id: 'docker',
        name: 'Docker Desktop / Engine',
        icon: '🐳',
        developer: 'Docker Inc.',
        category: 'Geliştirme',
        version: '27.1.1',
        size: '180 MB',
        source: 'Debian APT',
        rating: '4.9',
        downloads: '990K',
        featured: false,
        desc: 'Kapsayıcı (container) tabanlı uygulama geliştirme ve dağıtım platformu.',
        details: 'Linux container motoru ile izole ve tekrarlanabilir geliştirme ortamları kurun.'
      },
      {
        id: 'inkscape',
        name: 'Inkscape Vector Editor',
        icon: '✒️',
        developer: 'Inkscape Community',
        category: 'Grafik & Tasarım',
        version: '1.3.2',
        size: '95 MB',
        source: 'Debian APT',
        rating: '4.6',
        downloads: '640K',
        featured: false,
        desc: 'Vektörel grafik ve SVG formatında illüstrasyon tasarım aracı.',
        details: 'Logo tasarımı, ikon setleri ve teknik çizimler için gelişmiş Bezier eğrileri ve yol araçları.'
      },
      {
        id: 'obsidian',
        name: 'Obsidian Notes',
        icon: '💎',
        developer: 'Dynalist Inc.',
        category: 'Ofis & Üretkenlik',
        version: '1.6.7',
        size: '84 MB',
        source: 'LinOS Flatpak',
        rating: '4.9',
        downloads: '580K',
        featured: false,
        desc: 'Yerel Markdown dosyaları ve bilgi grafiği ile kişisel bilgi yönetimi.',
        details: 'Bağlantılı not alma, çift yönlü linkler ve yerel veri gizliliği odaklı not defteri.'
      }
    ];

    // Track Installed Store Apps
    this.installedStoreApps = new Set(['firefox', 'vlc']);
    try {
      const savedInstalled = JSON.parse(localStorage.getItem('linos_installed_store_apps') || '["firefox","vlc"]');
      this.installedStoreApps = new Set(savedInstalled);
    } catch (e) {
      this.installedStoreApps = new Set(['firefox', 'vlc']);
    }

    // Pending Updates
    this.pendingUpdates = [
      { id: 'linos-kernel', name: 'Linux Kernel 6.18.35-linos', current: '6.18.33', new: '6.18.35', size: '42 MB', type: 'Sistem Çekirdeği' },
      { id: 'pipewire', name: 'PipeWire Audio Server', current: '1.0.3', new: '1.0.5', size: '8.4 MB', type: 'Ses Motoru' },
      { id: 'mesa-drivers', name: 'Mesa 3D Vulkan Drivers', current: '24.0.2', new: '24.1.0', size: '28 MB', type: 'Grafik Sürücüsü' },
      { id: 'firefox', name: 'Mozilla Firefox ESR', current: '128.0', new: '128.0.3', size: '14 MB', type: 'Uygulama Güncellemesi' }
    ];

    this.currentStoreTab = 'discover';
    this.currentStoreCategory = null;
    this.currentStoreAppId = null;
    this.storeSearchQuery = '';

    this.currentSettingsTab = 'home';
    this.settingsSearchQuery = '';

    // Launcher View State
    this.launcherState = {
      viewMode: 'grid', // 'grid' | 'list'
      iconSize: 'medium', // 'small' | 'medium' | 'large'
      sortOrder: 'asc', // 'asc' | 'desc'
      groupByLetter: true, // true (group by letter A, B, C...)
      fullscreen: false // true (fullscreen mode)
    };
    try {
      const savedLauncher = JSON.parse(localStorage.getItem('linos_launcher_state'));
      if (savedLauncher && typeof savedLauncher === 'object') {
        if (savedLauncher.viewMode) this.launcherState.viewMode = savedLauncher.viewMode;
        if (savedLauncher.iconSize) this.launcherState.iconSize = savedLauncher.iconSize;
        if (savedLauncher.sortOrder) this.launcherState.sortOrder = savedLauncher.sortOrder;
        if (typeof savedLauncher.groupByLetter === 'boolean') this.launcherState.groupByLetter = savedLauncher.groupByLetter;
        if (typeof savedLauncher.fullscreen === 'boolean') this.launcherState.fullscreen = savedLauncher.fullscreen;
      }
    } catch (e) {}

    this.init();
  }

  init() {
    this.applyTheme();
    this.applyBlur();
    this.applyPanelMode();
    this.applyDockLayout();
    this.setupWallpaper();
    this.setupClock();
    this.renderDock();
    this.renderDesktopShortcuts();
    this.setupEventListeners();
    this.setupContextMenu();
    this.setupDesktopSelection();
    this.setupDesktopDropZone();
    this.setupLauncherToolbar();
    this.renderLauncherApps('');
    this.renderNotifications();
    this.updateStatusPill();
    this.setupGlobalDragScroll();
  }

  // =========================================================================
  // Theme & Visual Effects Management
  // =========================================================================
  applyTheme() {
    document.body.classList.toggle('light-theme', !this.state.darkMode);
    const darkToggle = document.getElementById('toggle-dark');
    if (darkToggle) {
      darkToggle.classList.toggle('active', this.state.darkMode);
      const sub = document.getElementById('dark-sub-text');
      if (sub) sub.textContent = this.state.darkMode ? "Karanlık" : "Aydınlık";
    }
    const ctxTheme = document.getElementById('ctx-theme-text');
    if (ctxTheme) ctxTheme.textContent = this.state.darkMode ? "Aydınlık Temaya Geç" : "Karanlık Temaya Geç";
  }

  setTheme(isDark) {
    this.state.darkMode = isDark;
    this.applyTheme();
    this.showToast('Görünüm Teması', isDark ? 'Karanlık Tema Aktif' : 'Aydınlık Tema Aktif', '🎨');
  }

  toggleTheme() {
    this.setTheme(!this.state.darkMode);
  }

  applyBlur() {
    document.body.classList.toggle('no-blur', !this.state.blurEnabled);
  }

  setBlurEnabled(enabled) {
    this.state.blurEnabled = enabled;
    this.applyBlur();
    this.showToast('Efektler', enabled ? 'Bulanıklık & Cam Efekti Açık' : 'Düz/Mat Görünüm Aktif', '✨');
  }

  // =========================================================================
  // Panel & Dock Layout Management
  // =========================================================================
  applyPanelMode() {
    document.body.classList.toggle('panel-mode-bottom', this.state.panelMode === 'bottom');
    document.body.classList.toggle('panel-mode-double', this.state.panelMode === 'double');

    const ctxPanel = document.getElementById('ctx-panel-text');
    if (ctxPanel) {
      ctxPanel.textContent = this.state.panelMode === 'bottom' ? "Çift Panel Moduna Geç" : "Alt Çubuk Moduna Geç";
    }
    this.renderDesktopShortcuts();
  }

  setPanelMode(mode) {
    this.state.panelMode = mode;
    this.applyPanelMode();
    this.applyDockLayout();
    this.showToast('Panel Düzeni', mode === 'bottom' ? 'Alt Çubuk Modu Aktif' : 'Alt ve Üst Çubuk Modu Aktif', '🎛️');
  }

  togglePanelMode() {
    this.setPanelMode(this.state.panelMode === 'bottom' ? 'double' : 'bottom');
  }

  applyDockLayout() {
    document.body.classList.toggle('top-panel-floating', this.state.topFloating);
    document.body.classList.toggle('top-panel-attached', !this.state.topFloating);

    document.body.classList.toggle('dock-width-full', this.state.dockWidth === 'full');
    document.body.classList.toggle('dock-width-fit', this.state.dockWidth === 'fit');

    document.body.classList.toggle('dock-floating', this.state.dockFloating);
    document.body.classList.toggle('dock-attached', !this.state.dockFloating);

    document.body.classList.toggle('dock-align-left', this.state.appAlign === 'left');
    document.body.classList.toggle('dock-align-center', this.state.appAlign === 'center');
    document.body.classList.toggle('dock-align-right', this.state.appAlign === 'right');

    document.body.classList.toggle('dock-pos-left', this.state.panelPos === 'left');
    document.body.classList.toggle('dock-pos-center', this.state.panelPos === 'center');
    document.body.classList.toggle('dock-pos-right', this.state.panelPos === 'right');
    this.positionAppLauncher();
  }

  setTopFloating(isFloating) {
    this.state.topFloating = isFloating;
    this.applyDockLayout();
    this.showToast('Üst Panel', isFloating ? 'Yüzen Üst Panel Aktif' : 'Üste Yapışık Panel Aktif', '🎛️');
  }

  setDockWidth(width) {
    this.state.dockWidth = width;
    this.applyDockLayout();
    this.showToast('Alt Çubuk Boyutu', width === 'full' ? 'Tam Genişlik' : 'İçerik Genişliği', '📏');
  }

  setDockFloating(isFloating) {
    this.state.dockFloating = isFloating;
    this.applyDockLayout();
    this.showToast('Alt Panel', isFloating ? 'Yüzen Alt Panel Aktif' : 'Kenarlara Yapışık Alt Panel Aktif', '🎛️');
  }

  setAppAlign(align) {
    this.state.appAlign = align;
    this.applyDockLayout();
    const map = { left: 'Sola Hizalı', center: 'Ortalı', right: 'Sağa Hizalı' };
    this.showToast('Kısayol Konumları', map[align], '📌');
  }

  setPanelPos(pos) {
    this.state.panelPos = pos;
    this.applyDockLayout();
    const map = { left: 'Sol Kenarda', center: 'Ortada', right: 'Sağ Kenarda' };
    this.showToast('Alt Panel Konumu', map[pos], '📍');
  }

  createDesktopFolder() {
    this.showToast("Yeni Klasör Oluşturuldu", "Masaüstüne 'Yeni Klasör' eklendi", "📁");
  }

  createDesktopDocument() {
    this.showToast("Yeni Belge Oluşturuldu", "Masaüstüne 'Yeni Metin Belgesi.txt' eklendi", "📄");
  }

  // =========================================================================
  // Wallpaper Management
  // =========================================================================
  getWallpaperUrl(filename) {
    return `/wallpapers/${filename}`;
  }

  setupWallpaper() {
    const canvas = document.getElementById('wallpaper-canvas');
    if (canvas) {
      canvas.style.backgroundImage = `url('${this.getWallpaperUrl(this.currentWallpaper)}')`;
    }
  }

  setWallpaper(filename) {
    this.currentWallpaper = filename;
    const canvas = document.getElementById('wallpaper-canvas');
    if (canvas) {
      canvas.style.backgroundImage = `url('${this.getWallpaperUrl(filename)}')`;
    }
    this.showToast('Duvar Kağıdı Değiştirildi', filename, '🖼️');
    this.renderWallpaperSettings();
  }

  cycleWallpaper() {
    const currentNum = parseInt(this.currentWallpaper.replace(/\D/g, '')) || 1;
    const nextNum = (currentNum % this.wallpapers.length) + 1;
    this.setWallpaper(`wallpaper_${nextNum}.jpg`);
  }

  // =========================================================================
  // Desktop Selection Box (Marquee)
  // =========================================================================
  setupDesktopSelection() {
    const viewport = document.getElementById('desktop-viewport');
    const selectionBox = document.getElementById('desktop-selection-box');
    if (!viewport || !selectionBox) return;

    let isSelecting = false;
    let startX = 0;
    let startY = 0;
    let isCtrlSelect = false;
    const initialSelectedSet = new Set();

    viewport.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;
      if (e.target.closest('.linos-window') || e.target.closest('#top-panel') || e.target.closest('#bottom-dock') || e.target.closest('#app-launcher') || e.target.closest('#quick-settings-panel') || e.target.closest('#notification-center') || e.target.closest('#desktop-context-menu') || e.target.closest('#app-context-menu') || e.target.closest('.desktop-shortcut-item') || e.target.closest('#delete-confirm-dialog')) {
        return;
      }

      isCtrlSelect = !!(e.ctrlKey || e.metaKey);
      initialSelectedSet.clear();

      if (!isCtrlSelect) {
        // Deselect all shortcuts when clicking empty desktop area without Ctrl
        document.querySelectorAll('.desktop-shortcut-item').forEach(el => el.classList.remove('selected'));
      } else {
        document.querySelectorAll('.desktop-shortcut-item.selected').forEach(el => {
          if (el.dataset.appId) initialSelectedSet.add(el.dataset.appId);
        });
      }

      isSelecting = true;
      startX = e.clientX;
      startY = e.clientY;

      selectionBox.style.left = `${startX}px`;
      selectionBox.style.top = `${startY}px`;
      selectionBox.style.width = '0px';
      selectionBox.style.height = '0px';
      selectionBox.style.display = 'block';

      this.closeOtherPanels();
      this.closeContextMenu();
      this.closeAppContextMenu();
    });

    document.addEventListener('mousemove', (e) => {
      if (!isSelecting) return;

      const currentX = e.clientX;
      const currentY = e.clientY;

      const left = Math.min(startX, currentX);
      const top = Math.min(startY, currentY);
      const width = Math.abs(currentX - startX);
      const height = Math.abs(currentY - startY);

      selectionBox.style.left = `${left}px`;
      selectionBox.style.top = `${top}px`;
      selectionBox.style.width = `${width}px`;
      selectionBox.style.height = `${height}px`;

      // Calculate intersection with all desktop shortcut items
      const boxRect = {
        left: left,
        top: top,
        right: left + width,
        bottom: top + height
      };

      document.querySelectorAll('.desktop-shortcut-item').forEach(itemEl => {
        const itemRect = itemEl.getBoundingClientRect();
        const intersects = !(
          boxRect.right < itemRect.left ||
          boxRect.left > itemRect.right ||
          boxRect.bottom < itemRect.top ||
          boxRect.top > itemRect.bottom
        );

        if (isCtrlSelect) {
          const wasInitSelected = initialSelectedSet.has(itemEl.dataset.appId);
          itemEl.classList.toggle('selected', wasInitSelected || intersects);
        } else {
          itemEl.classList.toggle('selected', intersects);
        }
      });
    });

    document.addEventListener('mouseup', () => {
      if (isSelecting) {
        isSelecting = false;
        selectionBox.style.display = 'none';
      }
    });
  }

  // =========================================================================
  setupContextMenu() {
    const contextMenu = document.getElementById('desktop-context-menu');
    const appContextMenu = document.getElementById('app-context-menu');
    const viewport = document.getElementById('desktop-viewport');

    if (!contextMenu || !viewport) return;

    viewport.addEventListener('contextmenu', (e) => {
      if (e.target.closest('.linos-window') || e.target.closest('#top-panel') || e.target.closest('#bottom-dock') || e.target.closest('#app-launcher') || e.target.closest('#quick-settings-panel') || e.target.closest('.desktop-shortcut-item')) {
        return;
      }

      e.preventDefault();
      this.closeOtherPanels();
      this.closeAppContextMenu();

      const menuWidth = 220;
      contextMenu.style.visibility = 'hidden';
      contextMenu.classList.add('visible');
      const menuHeight = contextMenu.offsetHeight || 310;

      let posX = e.clientX;
      let posY = e.clientY;

      // Calculate bottom boundary based on panel mode and dock
      let bottomBoundary;
      if (this.state.panelMode === 'bottom' || this.state.panelMode === 'double') {
        bottomBoundary = window.innerHeight - (this.state.dockFloating ? 72 : 62);
      } else {
        bottomBoundary = window.innerHeight - 10;
      }

      const topBoundary = this.state.panelMode === 'double' || this.state.panelMode === 'top' ? 52 : 10;

      if (posX + menuWidth > window.innerWidth - 10) {
        posX = Math.max(10, e.clientX - menuWidth);
      }

      if (e.clientY + menuHeight > bottomBoundary) {
        // Open upwards above cursor so it stays within screen
        posY = Math.max(topBoundary, e.clientY - menuHeight);
      } else {
        posY = Math.max(topBoundary, e.clientY);
      }

      contextMenu.style.left = `${posX}px`;
      contextMenu.style.top = `${posY}px`;
      contextMenu.style.visibility = 'visible';
    });

    document.addEventListener('click', (e) => {
      if (!contextMenu.contains(e.target)) {
        this.closeContextMenu();
      }
      if (appContextMenu && !appContextMenu.contains(e.target)) {
        this.closeAppContextMenu();
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        this.closeContextMenu();
        this.closeAppContextMenu();
      }
    });
  }

  closeContextMenu() {
    const contextMenu = document.getElementById('desktop-context-menu');
    if (contextMenu) contextMenu.classList.remove('visible');
  }

  closeAppContextMenu() {
    const appContextMenu = document.getElementById('app-context-menu');
    if (appContextMenu) appContextMenu.classList.remove('visible');
  }

  // =========================================================================
  // Clock & Date
  // =========================================================================
  setupClock() {
    const updateTime = () => {
      const now = new Date();
      const hours = String(now.getHours()).padStart(2, '0');
      const mins = String(now.getMinutes()).padStart(2, '0');
      const dayNames = ['Paz', 'Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt'];
      const monthNames = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'];

      const timeStr = `${hours}:${mins}`;
      const dateStr = `${now.getDate()} ${monthNames[now.getMonth()]} ${dayNames[now.getDay()]}`;

      const topClock = document.getElementById('panel-clock-time');
      const topDate = document.getElementById('panel-clock-date');
      const dockClock = document.getElementById('dock-clock-time');
      const dockDate = document.getElementById('dock-clock-date');

      if (topClock) topClock.textContent = timeStr;
      if (topDate) topDate.textContent = dateStr;
      if (dockClock) dockClock.textContent = timeStr;
      if (dockDate) dockDate.textContent = dateStr;
    };

    updateTime();
    setInterval(updateTime, 1000);
  }

  // =========================================================================
  // UI Event Listeners
  // =========================================================================
  setupEventListeners() {
    const brandBtn = document.getElementById('btn-brand-launcher');
    const dockBrandBtn = document.getElementById('dock-brand-launcher');
    const launcher = document.getElementById('app-launcher');

    const handleLauncherToggle = (e) => {
      e.stopPropagation();
      this.toggleLauncher();
    };

    if (brandBtn) brandBtn.addEventListener('click', handleLauncherToggle);
    if (dockBrandBtn) dockBrandBtn.addEventListener('click', handleLauncherToggle);

    const statusBtn = document.getElementById('btn-quick-settings');
    const dockStatusBtn = document.getElementById('dock-quick-settings');

    const handleQuickSettingsToggle = (e) => {
      e.stopPropagation();
      this.toggleQuickSettings();
    };

    if (statusBtn) statusBtn.addEventListener('click', handleQuickSettingsToggle);
    if (dockStatusBtn) dockStatusBtn.addEventListener('click', handleQuickSettingsToggle);

    const notifBtn = document.getElementById('btn-notif-center');
    const dockNotifBtn = document.getElementById('dock-notif-center');

    const handleNotifToggle = (e) => {
      e.stopPropagation();
      this.toggleNotificationCenter();
    };

    if (notifBtn) notifBtn.addEventListener('click', handleNotifToggle);
    if (dockNotifBtn) dockNotifBtn.addEventListener('click', handleNotifToggle);

    document.querySelectorAll('.ws-dot').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.ws-dot').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        this.activeWorkspace = parseInt(btn.dataset.ws);
        this.showToast('Çalışma Alanı', `Çalışma Alanı ${this.activeWorkspace} seçildi`, '🔲');
      });
    });

    document.addEventListener('click', (e) => {
      const appContextMenu = document.getElementById('app-context-menu');
      if (launcher && !launcher.contains(e.target) && !brandBtn?.contains(e.target) && !dockBrandBtn?.contains(e.target) && !appContextMenu?.contains(e.target)) {
        launcher.classList.remove('open');
        brandBtn?.classList.remove('active');
        dockBrandBtn?.classList.remove('active');
      }
      const quickPanel = document.getElementById('quick-settings-panel');
      if (quickPanel && !quickPanel.contains(e.target) && !statusBtn?.contains(e.target) && !dockStatusBtn?.contains(e.target)) {
        quickPanel.classList.remove('open');
        statusBtn?.classList.remove('active');
        dockStatusBtn?.classList.remove('active');
      }
      const notifCenter = document.getElementById('notification-center');
      if (notifCenter && !notifCenter.contains(e.target) && !notifBtn?.contains(e.target) && !dockNotifBtn?.contains(e.target)) {
        notifCenter.classList.remove('open');
        notifBtn?.classList.remove('active');
        dockNotifBtn?.classList.remove('active');
      }
      this.updateWallpaperBlur();
    });

    if (launcher) {
      launcher.addEventListener('click', (e) => {
        if (this.launcherState.fullscreen && launcher.classList.contains('open')) {
          if (
            e.target === launcher ||
            e.target.id === 'app-launcher' ||
            (e.target.classList.contains('launcher-app-grid') && !e.target.closest('.app-card, .app-list-item, .app-list-section-header')) ||
            (e.target.classList.contains('launcher-toolbar-row') && !e.target.closest('.launcher-tool-btn')) ||
            (e.target.classList.contains('launcher-footer') && !e.target.closest('.power-btn, .user-profile-badge'))
          ) {
            this.closeLauncher();
          }
        }
      });
    }

    window.addEventListener('resize', () => {
      this.renderDesktopShortcuts();
      this.positionAppLauncher();
    });

    const searchInput = document.getElementById('launcher-search-input');
    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        this.renderLauncherApps(e.target.value);
      });
    }

    const volSlider = document.getElementById('qs-vol-slider');
    if (volSlider) {
      volSlider.addEventListener('input', (e) => {
        this.setVolume(parseInt(e.target.value));
      });
    }

    const brightSlider = document.getElementById('qs-bright-slider');
    if (brightSlider) {
      brightSlider.addEventListener('input', (e) => {
        this.setBrightness(parseInt(e.target.value));
      });
    }

    this.setupQuickToggles();
    this.setupSessionDialog();
    this.setupDeleteConfirmDialog();
  }

  // =========================================================================
  // Overlays & Blur
  // =========================================================================
  positionAppLauncher() {
    const launcher = document.getElementById('app-launcher');
    if (!launcher) return;

    launcher.classList.toggle('fullscreen-mode', !!this.launcherState.fullscreen);

    if (this.launcherState.fullscreen) {
      launcher.style.removeProperty('top');
      launcher.style.removeProperty('bottom');
      launcher.style.removeProperty('left');
      launcher.style.removeProperty('right');
      launcher.style.transformOrigin = 'center center';
      return;
    }

    if (this.state.panelMode === 'double') {
      launcher.style.setProperty('top', '58px', 'important');
      launcher.style.setProperty('bottom', 'auto', 'important');
      launcher.style.setProperty('left', '10px', 'important');
      launcher.style.setProperty('right', 'auto', 'important');
      launcher.style.transformOrigin = 'top left';
    } else {
      const dockBrand = document.getElementById('dock-brand-launcher');
      const dock = document.getElementById('bottom-dock');
      const trigger = dockBrand || dock;
      const bottomGap = this.state.dockFloating ? '66px' : '58px';
      launcher.style.setProperty('top', 'auto', 'important');
      launcher.style.setProperty('bottom', bottomGap, 'important');

      if (this.state.dockWidth === 'fit' && trigger) {
        const rect = trigger.getBoundingClientRect();
        let leftPos = rect.left;
        if (leftPos + 560 > window.innerWidth - 10) {
          leftPos = window.innerWidth - 560 - 10;
        }
        if (leftPos < 10) leftPos = 10;
        launcher.style.setProperty('left', `${leftPos}px`, 'important');
        launcher.style.setProperty('right', 'auto', 'important');
        launcher.style.transformOrigin = 'bottom left';
      } else {
        launcher.style.setProperty('left', '10px', 'important');
        launcher.style.setProperty('right', 'auto', 'important');
        launcher.style.transformOrigin = 'bottom left';
      }
    }
  }

  closeLauncher() {
    const launcher = document.getElementById('app-launcher');
    const brandBtn = document.getElementById('btn-brand-launcher');
    const dockBrandBtn = document.getElementById('dock-brand-launcher');
    if (launcher && launcher.classList.contains('open')) {
      launcher.classList.remove('open');
      brandBtn?.classList.remove('active');
      dockBrandBtn?.classList.remove('active');
      this.updateWallpaperBlur();
    }
  }

  toggleLauncher() {
    const launcher = document.getElementById('app-launcher');
    const brandBtn = document.getElementById('btn-brand-launcher');
    const dockBrandBtn = document.getElementById('dock-brand-launcher');
    this.closeOtherPanels(launcher);
    const isOpen = launcher.classList.toggle('open');
    brandBtn?.classList.toggle('active', isOpen);
    dockBrandBtn?.classList.toggle('active', isOpen);
    if (isOpen) {
      this.positionAppLauncher();
      this.renderLauncherApps(document.getElementById('launcher-search-input')?.value || '');
      document.getElementById('launcher-search-input')?.focus();
    }
    this.updateWallpaperBlur();
  }

  toggleQuickSettings() {
    const panel = document.getElementById('quick-settings-panel');
    const btn = document.getElementById('btn-quick-settings');
    const dockBtn = document.getElementById('dock-quick-settings');
    this.closeOtherPanels(panel);
    const isOpen = panel.classList.toggle('open');
    btn?.classList.toggle('active', isOpen);
    dockBtn?.classList.toggle('active', isOpen);
    this.updateWallpaperBlur();
  }

  toggleNotificationCenter() {
    const center = document.getElementById('notification-center');
    const btn = document.getElementById('btn-notif-center');
    const dockBtn = document.getElementById('dock-notif-center');
    this.closeOtherPanels(center);
    const isOpen = center.classList.toggle('open');
    btn?.classList.toggle('active', isOpen);
    dockBtn?.classList.toggle('active', isOpen);
    this.updateWallpaperBlur();
  }

  closeOtherPanels(except) {
    const panels = [
      { el: document.getElementById('app-launcher'), btn: document.getElementById('btn-brand-launcher'), btn2: document.getElementById('dock-brand-launcher') },
      { el: document.getElementById('quick-settings-panel'), btn: document.getElementById('btn-quick-settings'), btn2: document.getElementById('dock-quick-settings') },
      { el: document.getElementById('notification-center'), btn: document.getElementById('btn-notif-center'), btn2: document.getElementById('dock-notif-center') },
      { el: document.getElementById('desktop-context-menu') },
      { el: document.getElementById('app-context-menu') }
    ];
    panels.forEach(p => {
      if (p.el && p.el !== except) {
        p.el.classList.remove('open');
        p.el.classList.remove('visible');
        p.btn?.classList.remove('active');
        p.btn2?.classList.remove('active');
      }
    });
  }

  updateWallpaperBlur() {
    if (!this.state.blurEnabled) return;
    const hasOpenOverlay = document.querySelector('#app-launcher.open, #quick-settings-panel.open, #notification-center.open, #session-dialog.open');
    const canvas = document.getElementById('wallpaper-canvas');
    if (canvas) {
      canvas.classList.toggle('blurred', !!hasOpenOverlay);
    }
  }

  // =========================================================================
  // Quick Settings & Toggles
  // =========================================================================
  setupQuickToggles() {
    const toggleWifi = document.getElementById('toggle-wifi');
    if (toggleWifi) {
      toggleWifi.addEventListener('click', () => {
        this.state.wifiEnabled = !this.state.wifiEnabled;
        toggleWifi.classList.toggle('active', this.state.wifiEnabled);
        document.getElementById('wifi-sub-text').textContent = this.state.wifiEnabled ? this.state.wifiSsid : "Kapalı";
        this.showToast("Wi-Fi", this.state.wifiEnabled ? `Bağlandı: ${this.state.wifiSsid}` : "Wi-Fi kapatıldı", "📶");
        this.updateStatusPill();
      });
    }

    const toggleBt = document.getElementById('toggle-bt');
    if (toggleBt) {
      toggleBt.addEventListener('click', () => {
        this.state.bluetoothEnabled = !this.state.bluetoothEnabled;
        toggleBt.classList.toggle('active', this.state.bluetoothEnabled);
        document.getElementById('bt-sub-text').textContent = this.state.bluetoothEnabled ? "Açık" : "Kapalı";
        this.showToast("Bluetooth", this.state.bluetoothEnabled ? "Bluetooth Açık" : "Bluetooth Kapalı", "🦷");
      });
    }

    const toggleDnd = document.getElementById('toggle-dnd');
    if (toggleDnd) {
      toggleDnd.addEventListener('click', () => {
        this.state.dndEnabled = !this.state.dndEnabled;
        toggleDnd.classList.toggle('active', this.state.dndEnabled);
        document.getElementById('dnd-sub-text').textContent = this.state.dndEnabled ? "Etkin" : "Kapalı";
        this.showToast("Rahatsız Etme", this.state.dndEnabled ? "Bildirimler sessize alındı" : "Bildirimler aktif", "🌙");
      });
    }

    const toggleDark = document.getElementById('toggle-dark');
    if (toggleDark) {
      toggleDark.addEventListener('click', () => {
        this.toggleTheme();
      });
    }
  }

  setVolume(val) {
    this.state.volume = val;
    this.state.isMuted = (val === 0);
    this.showOSD('volume', val, `Ses: %${val}`);
    this.updateStatusPill();
  }

  setBrightness(val) {
    this.state.brightness = val;
    this.showOSD('brightness', val, `Parlaklık: %${val}`);
  }

  showOSD(type, value, text) {
    const osd = document.getElementById('osd-overlay');
    const osdFill = document.getElementById('osd-fill');
    const osdText = document.getElementById('osd-text');
    const osdIcon = document.getElementById('osd-icon');

    if (!osd || !osdFill) return;

    osdFill.style.width = `${value}%`;
    if (osdText) osdText.textContent = text;
    if (osdIcon) osdIcon.textContent = type === 'volume' ? '🔊' : '☀️';

    osd.classList.add('visible');
    clearTimeout(this.osdTimer);
    this.osdTimer = setTimeout(() => {
      osd.classList.remove('visible');
    }, 1400);
  }

  updateStatusPill() {
    const volIcon = this.state.isMuted ? '🔇' : (this.state.volume > 50 ? '🔊' : '🔉');
    const wifiIcon = this.state.wifiEnabled ? '📶' : '🚫';
    const batText = `%${this.state.battery}`;

    const topVol = document.getElementById('pill-vol-icon');
    const topWifi = document.getElementById('pill-wifi-icon');
    const topBat = document.getElementById('pill-bat-text');
    if (topVol) topVol.textContent = volIcon;
    if (topWifi) topWifi.textContent = wifiIcon;
    if (topBat) topBat.textContent = batText;

    const dockVol = document.getElementById('dock-pill-vol-icon');
    const dockWifi = document.getElementById('dock-pill-wifi-icon');
    const dockBat = document.getElementById('dock-pill-bat-text');
    if (dockVol) dockVol.textContent = volIcon;
    if (dockWifi) dockWifi.textContent = wifiIcon;
    if (dockBat) dockBat.textContent = batText;
  }

  // =========================================================================
  // Notifications
  // =========================================================================
  renderNotifications() {
    const list = document.getElementById('notif-list-container');
    const countBadge = document.getElementById('notif-badge-dot');
    if (!list) return;

    list.innerHTML = '';
    if (this.state.notifications.length === 0) {
      list.innerHTML = '<div style="color:var(--text-muted);text-align:center;padding:16px;">Yeni bildirim yok</div>';
      if (countBadge) countBadge.style.display = 'none';
      return;
    }

    if (countBadge) countBadge.style.display = 'block';

    this.state.notifications.forEach(n => {
      const card = document.createElement('div');
      card.className = 'notif-card';
      card.innerHTML = `
        <div class="notif-card-icon">${n.icon}</div>
        <div class="notif-card-body">
          <div class="notif-card-title">${n.title}</div>
          <div class="notif-card-text">${n.body}</div>
          <div class="notif-card-time">${n.time}</div>
        </div>
        <button class="notif-dismiss-btn" title="Kapat">✕</button>
      `;
      card.querySelector('.notif-dismiss-btn').addEventListener('click', (e) => {
        e.stopPropagation();
        this.dismissNotification(n.id);
      });
      list.appendChild(card);
    });
  }

  showToast(title, body, icon = '🔔') {
    if (this.state.dndEnabled) return;
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = 'toast-item';
    toast.innerHTML = `
      <div class="notif-card-icon">${icon}</div>
      <div class="notif-card-body">
        <div class="notif-card-title">${title}</div>
        <div class="notif-card-text">${body}</div>
      </div>
      <button class="toast-close-btn" title="Kapat">✕</button>
    `;
    container.appendChild(toast);

    let isDismissed = false;
    let autoDismissTimer = null;

    const dismissToast = (direction = 1) => {
      if (isDismissed) return;
      isDismissed = true;
      if (autoDismissTimer) clearTimeout(autoDismissTimer);
      toast.style.transition = 'transform 0.22s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.22s ease';
      toast.style.transform = `translateX(${direction * 360}px)`;
      toast.style.opacity = '0';
      setTimeout(() => {
        toast.remove();
      }, 220);
    };

    // Close button click
    const closeBtn = toast.querySelector('.toast-close-btn');
    if (closeBtn) {
      closeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        dismissToast(1);
      });
    }

    // Swipe / Drag to Dismiss Gesture Setup
    let isSwiping = false;
    let startX = 0;
    let currentDeltaX = 0;

    const onPointerDown = (clientX, target) => {
      if (target.closest('.toast-close-btn')) return;
      isSwiping = true;
      startX = clientX;
      currentDeltaX = 0;
      toast.classList.add('swiping');
      if (autoDismissTimer) clearTimeout(autoDismissTimer);
    };

    const onPointerMove = (clientX) => {
      if (!isSwiping) return;
      currentDeltaX = clientX - startX;
      const opacity = Math.max(0.2, 1 - Math.abs(currentDeltaX) / 240);
      toast.style.transform = `translateX(${currentDeltaX}px)`;
      toast.style.opacity = String(opacity);
    };

    const onPointerUp = () => {
      if (!isSwiping) return;
      isSwiping = false;
      toast.classList.remove('swiping');

      if (Math.abs(currentDeltaX) > 55) {
        dismissToast(currentDeltaX > 0 ? 1 : -1);
      } else {
        toast.style.transition = 'transform 0.25s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.25s ease';
        toast.style.transform = 'translateX(0px)';
        toast.style.opacity = '1';
        autoDismissTimer = setTimeout(() => dismissToast(1), 3500);
      }
    };

    toast.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;
      onPointerDown(e.clientX, e.target);

      const moveHandler = (me) => onPointerMove(me.clientX);
      const upHandler = () => {
        onPointerUp();
        document.removeEventListener('mousemove', moveHandler);
        document.removeEventListener('mouseup', upHandler);
      };
      document.addEventListener('mousemove', moveHandler);
      document.addEventListener('mouseup', upHandler);
    });

    toast.addEventListener('touchstart', (e) => {
      if (e.touches.length === 1) {
        onPointerDown(e.touches[0].clientX, e.target);
      }
    }, { passive: true });

    toast.addEventListener('touchmove', (e) => {
      if (e.touches.length === 1) {
        onPointerMove(e.touches[0].clientX);
      }
    }, { passive: true });

    toast.addEventListener('touchend', () => {
      onPointerUp();
    });

    autoDismissTimer = setTimeout(() => {
      dismissToast(1);
    }, 4000);
  }

  dismissNotification(id) {
    this.state.notifications = this.state.notifications.filter(n => n.id !== id);
    this.renderNotifications();
  }

  clearAllNotifications() {
    this.state.notifications = [];
    this.renderNotifications();
  }

  // =========================================================================
  // Launcher
  // =========================================================================
  saveLauncherState() {
    try {
      localStorage.setItem('linos_launcher_state', JSON.stringify(this.launcherState));
    } catch (e) {}
  }

  setupLauncherToolbar() {
    const btnFullscreen = document.getElementById('btn-launcher-fullscreen');
    const btnSort = document.getElementById('btn-launcher-sort');
    const btnSize = document.getElementById('btn-launcher-icon-size');
    const btnMode = document.getElementById('btn-launcher-view-mode');

    if (btnFullscreen) {
      btnFullscreen.addEventListener('click', () => {
        this.launcherState.fullscreen = !this.launcherState.fullscreen;
        this.saveLauncherState();
        this.positionAppLauncher();
        const q = document.getElementById('launcher-search-input')?.value || '';
        this.renderLauncherApps(q);
      });
    }

    if (btnSort) {
      btnSort.addEventListener('click', () => {
        this.launcherState.groupByLetter = !this.launcherState.groupByLetter;
        this.saveLauncherState();
        const q = document.getElementById('launcher-search-input')?.value || '';
        this.renderLauncherApps(q);
      });
    }

    if (btnSize) {
      btnSize.addEventListener('click', () => {
        const sizes = ['small', 'medium', 'large'];
        const currentIdx = sizes.indexOf(this.launcherState.iconSize);
        this.launcherState.iconSize = sizes[(currentIdx + 1) % sizes.length];
        this.saveLauncherState();
        const q = document.getElementById('launcher-search-input')?.value || '';
        this.renderLauncherApps(q);
      });
    }

    if (btnMode) {
      btnMode.addEventListener('click', () => {
        this.launcherState.viewMode = this.launcherState.viewMode === 'grid' ? 'list' : 'grid';
        this.saveLauncherState();
        const q = document.getElementById('launcher-search-input')?.value || '';
        this.renderLauncherApps(q);
      });
    }
  }

  renderLauncherApps(query = '') {
    const grid = document.getElementById('launcher-apps-grid');
    if (!grid) return;

    // Update toolbar button states
    const btnFullscreen = document.getElementById('btn-launcher-fullscreen');
    const lblFullscreen = document.getElementById('lbl-launcher-fullscreen');
    const iconFullscreen = document.getElementById('icon-launcher-fullscreen');
    const btnSort = document.getElementById('btn-launcher-sort');
    const lblSort = document.getElementById('lbl-launcher-sort');
    const lblSize = document.getElementById('lbl-launcher-size');
    const iconView = document.getElementById('icon-launcher-view');
    const lblView = document.getElementById('lbl-launcher-view');

    const isFullscreen = !!this.launcherState.fullscreen;
    const isList = this.launcherState.viewMode === 'list';

    if (btnFullscreen) {
      btnFullscreen.classList.toggle('active', isFullscreen);
      if (lblFullscreen) lblFullscreen.textContent = isFullscreen ? 'Panel Modu' : 'Tam Ekran';
      if (iconFullscreen) iconFullscreen.textContent = isFullscreen ? '🗗' : '⛶';
    }

    if (btnSort) {
      btnSort.style.display = isList ? 'inline-flex' : 'none';
      btnSort.classList.toggle('active', !!this.launcherState.groupByLetter);
      if (lblSort) {
        lblSort.textContent = this.launcherState.groupByLetter ? 'A-Z Harfler' : 'Düz Sıralı';
      }
    }

    if (lblSize) {
      const sizeMap = { small: 'Küçük', medium: 'Orta', large: 'Büyük' };
      lblSize.textContent = sizeMap[this.launcherState.iconSize] || 'Orta';
    }

    if (iconView && lblView) {
      iconView.textContent = isList ? '☰' : '⊞';
      lblView.textContent = isList ? 'Liste' : 'Izgara';
    }

    // Set container classes
    grid.className = 'launcher-app-grid';
    if (isList) grid.classList.add('list-view');
    grid.classList.add(`size-${this.launcherState.iconSize || 'medium'}`);

    // Filter apps
    let filtered = this.apps.filter(app => {
      if (!query) return true;
      const q = query.toLowerCase();
      return app.name.toLowerCase().includes(q) || (app.desc && app.desc.toLowerCase().includes(q)) || (app.category && app.category.toLowerCase().includes(q));
    });

    // Sort apps alphabetically
    filtered = [...filtered].sort((a, b) => a.name.localeCompare(b.name, 'tr'));

    grid.innerHTML = '';

    if (filtered.length === 0) {
      grid.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:32px;color:var(--text-muted);">Uygulama bulunamadı</div>';
      return;
    }

    const createAppElement = (app) => {
      const itemEl = document.createElement('div');
      itemEl.setAttribute('draggable', 'true');
      itemEl.dataset.appId = app.id;

      const iconContent = app.isSvg ? app.icon : `<span class="launcher-app-emoji">${app.icon}</span>`;

      if (!isList) {
        // Grid View Card
        itemEl.className = 'app-card';
        itemEl.innerHTML = `
          <div class="app-card-icon">${iconContent}</div>
          <div class="app-card-name">${app.name}</div>
        `;
      } else {
        // List View Item
        itemEl.className = 'app-list-item';
        itemEl.innerHTML = `
          <div class="app-list-icon">${iconContent}</div>
          <div class="app-list-info">
            <div class="app-list-title">${app.name}</div>
            <div class="app-list-desc">${app.desc || app.category || ''}</div>
          </div>
          ${app.category ? `<div class="app-list-category">${app.category}</div>` : ''}
        `;
      }

      itemEl.addEventListener('dragstart', (e) => {
        const payload = JSON.stringify({ type: 'linos-app', appId: app.id });
        e.dataTransfer.setData('text/plain', payload);
        e.dataTransfer.effectAllowed = 'copy';
        itemEl.style.opacity = '0.4';

        // Delay hiding the launcher so the browser captures the drag ghost image first
        setTimeout(() => {
          const launcher = document.getElementById('app-launcher');
          if (launcher) {
            launcher.classList.add('dragging-to-desktop');
          }
        }, 50);
      });

      itemEl.addEventListener('dragend', () => {
        itemEl.style.opacity = '1';
        const launcher = document.getElementById('app-launcher');
        if (launcher) {
          launcher.classList.remove('dragging-to-desktop');
        }
        this.closeLauncher();
      });

      itemEl.addEventListener('contextmenu', (e) => {
        e.preventDefault();
        e.stopPropagation();
        this.showAppContextMenu(e, 'launcher', app.id);
      });

      itemEl.addEventListener('click', () => {
        this.openApp(app.id);
        this.closeLauncher();
      });

      return itemEl;
    };

    if (isList && this.launcherState.groupByLetter && !query) {
      let currentLetter = '';
      filtered.forEach(app => {
        const letter = (app.name.charAt(0) || '').toLocaleUpperCase('tr');
        if (letter !== currentLetter) {
          currentLetter = letter;
          const header = document.createElement('div');
          header.className = 'app-list-section-header';
          header.textContent = currentLetter;
          grid.appendChild(header);
        }
        grid.appendChild(createAppElement(app));
      });
    } else {
      filtered.forEach(app => {
        grid.appendChild(createAppElement(app));
      });
    }
  }

  // =========================================================================
  // Window Manager & 8-Direction Resizing (17px Buttons, Neutral Min/Max)
  // =========================================================================
  openApp(appId) {
    this.closeLauncher();

    if (appId === 'settings') {
      this.currentSettingsTab = 'home';
      this.settingsSearchQuery = '';

      const existing = this.openWindows.find(w => w.appId === 'settings');
      if (existing) {
        const winEl = document.getElementById(existing.id);
        if (winEl && (winEl.style.display === 'none' || existing.isMinimized)) {
          winEl.style.display = 'flex';
          existing.isMinimized = false;
        }
        this.focusWindow(existing.id);
        this.selectSettingsTab('home');
        return;
      }
    } else if (appId === 'store') {
      this.currentStoreTab = 'discover';
      this.currentStoreCategory = null;
      this.currentStoreAppId = null;
      this.storeSearchQuery = '';
    }

    const app = this.apps.find(a => a.id === appId) || { name: 'Uygulama', icon: '📦' };
    const winId = 'win-' + Date.now() + '-' + Math.floor(Math.random() * 10000);
    const winObj = {
      id: winId,
      appId: appId,
      name: app.name,
      icon: app.id === 'terminal' ? TERMINAL_SVG_SMALL : app.icon,
      isMaximized: false,
      isMinimized: false
    };

    this.openWindows.push(winObj);
    this.createWindowElement(winObj);
    this.updateDockRunningIndicators();
  }

  createWindowElement(winObj) {
    const container = document.getElementById('windows-container');
    const win = document.createElement('div');
    win.id = winObj.id;
    win.className = 'linos-window active';
    this.windowZIndex += 1;
    win.style.zIndex = this.windowZIndex;

    const saved = this.savedWindowSizes[winObj.appId];
    const initialWidth = saved?.width || (winObj.appId === 'store' ? 820 : (winObj.appId === 'settings' ? 700 : 620));
    const initialHeight = saved?.height || (winObj.appId === 'store' ? 540 : 430);

    const offset = (this.openWindows.length * 24) % 120;
    const baseTop = (this.state.panelMode === 'double') ? 56 : 10;
    win.style.top = `${baseTop + offset}px`;
    win.style.left = `${80 + offset}px`;
    win.style.width = `${initialWidth}px`;
    win.style.height = `${initialHeight}px`;

    win.innerHTML = `
      <div class="window-header">
        <div class="window-title">
          <span>${winObj.icon}</span>
          <span>${winObj.name}</span>
        </div>
        <div class="window-controls">
          <button class="win-btn win-min" title="Küçült">
            <svg viewBox="0 0 12 12"><path d="M2 6h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
          </button>
          <button class="win-btn win-max" title="Büyüt / Geri Yükle">
            <svg viewBox="0 0 12 12"><rect x="2.5" y="2.5" width="7" height="7" rx="1" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>
          </button>
          <button class="win-btn win-close" title="Kapat">
            <svg viewBox="0 0 12 12"><path d="M3 3l6 6M9 3l-6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
          </button>
        </div>
      </div>
      <div class="window-body" id="body-${winObj.id}"></div>
      
      <!-- 4 Edges Resizing Handles -->
      <div class="win-resize-handle top" data-dir="n"></div>
      <div class="win-resize-handle bottom" data-dir="s"></div>
      <div class="win-resize-handle left" data-dir="w"></div>
      <div class="win-resize-handle right" data-dir="e"></div>
      
      <!-- 4 Corners Resizing Handles -->
      <div class="win-resize-handle top-left" data-dir="nw"></div>
      <div class="win-resize-handle top-right" data-dir="ne"></div>
      <div class="win-resize-handle bottom-left" data-dir="sw"></div>
      <div class="win-resize-handle bottom-right" data-dir="se" title="Yeniden Boyutlandır"></div>
    `;

    container.appendChild(win);
    this.setupWindowDragging(win);
    this.setupWindowResizing(win, winObj);
    this.renderAppContent(winObj.appId, `body-${winObj.id}`);

    // Window controls
    win.querySelector('.win-close').addEventListener('click', (e) => {
      e.stopPropagation();
      this.closeWindow(winObj.id);
    });

    win.querySelector('.win-min').addEventListener('click', (e) => {
      e.stopPropagation();
      this.minimizeWindow(winObj.id);
    });

    win.querySelector('.win-max').addEventListener('click', (e) => {
      e.stopPropagation();
      this.toggleMaximizeWindow(winObj.id);
    });

    win.addEventListener('mousedown', () => {
      this.focusWindow(winObj.id);
    });

    this.activeWindowId = winObj.id;
  }

  setupWindowDragging(winEl) {
    const header = winEl.querySelector('.window-header');
    let isDragging = false;
    let startX, startY, initialLeft, initialTop;

    header.addEventListener('mousedown', (e) => {
      if (e.target.closest('.window-controls')) return;
      isDragging = true;
      startX = e.clientX;
      startY = e.clientY;
      initialLeft = winEl.offsetLeft;
      initialTop = winEl.offsetTop;
      this.focusWindow(winEl.id);

      const onMouseMove = (moveEvent) => {
        if (!isDragging) return;
        const dx = moveEvent.clientX - startX;
        const dy = moveEvent.clientY - startY;
        const minTop = (this.state.panelMode === 'double') ? 48 : 0;
        winEl.style.left = `${Math.max(0, initialLeft + dx)}px`;
        winEl.style.top = `${Math.max(minTop, initialTop + dy)}px`;
      };

      const onMouseUp = () => {
        isDragging = false;
        document.removeEventListener('mousemove', onMouseMove);
        document.removeEventListener('mouseup', onMouseUp);
      };

      document.addEventListener('mousemove', onMouseMove);
      document.addEventListener('mouseup', onMouseUp);
    });
  }

  setupWindowResizing(winEl, winObj) {
    const handles = winEl.querySelectorAll('.win-resize-handle');

    handles.forEach(handle => {
      handle.addEventListener('mousedown', (e) => {
        e.preventDefault();
        e.stopPropagation();
        this.focusWindow(winEl.id);

        const dir = handle.dataset.dir;
        const startX = e.clientX;
        const startY = e.clientY;
        const initialWidth = winEl.offsetWidth;
        const initialHeight = winEl.offsetHeight;
        const initialLeft = winEl.offsetLeft;
        const initialTop = winEl.offsetTop;
        const minW = 320;
        const minH = 220;

        const onMouseMove = (moveEvent) => {
          const dx = moveEvent.clientX - startX;
          const dy = moveEvent.clientY - startY;

          if (dir.includes('e')) {
            const newW = Math.max(minW, initialWidth + dx);
            winEl.style.width = `${newW}px`;
          } else if (dir.includes('w')) {
            const newW = Math.max(minW, initialWidth - dx);
            if (newW > minW) {
              winEl.style.width = `${newW}px`;
              winEl.style.left = `${initialLeft + dx}px`;
            }
          }

          if (dir.includes('s')) {
            const newH = Math.max(minH, initialHeight + dy);
            winEl.style.height = `${newH}px`;
          } else if (dir.includes('n')) {
            const newH = Math.max(minH, initialHeight - dy);
            if (newH > minH) {
              winEl.style.height = `${newH}px`;
              winEl.style.top = `${initialTop + dy}px`;
            }
          }
        };

        const onMouseUp = () => {
          document.removeEventListener('mousemove', onMouseMove);
          document.removeEventListener('mouseup', onMouseUp);

          this.savedWindowSizes[winObj.appId] = {
            width: winEl.offsetWidth,
            height: winEl.offsetHeight
          };
          try {
            localStorage.setItem('linos_window_sizes', JSON.stringify(this.savedWindowSizes));
          } catch (err) {
            console.error('Failed to save window size:', err);
          }
        };

        document.addEventListener('mousemove', onMouseMove);
        document.addEventListener('mouseup', onMouseUp);
      });
    });
  }

  focusWindow(winId) {
    document.querySelectorAll('.linos-window').forEach(w => w.classList.remove('active'));
    const win = document.getElementById(winId);
    if (win) {
      this.windowZIndex += 1;
      win.style.zIndex = this.windowZIndex;
      win.classList.add('active');
      this.activeWindowId = winId;
    }
  }

  closeWindow(winId) {
    const winObj = this.openWindows.find(w => w.id === winId);
    if (winObj && winObj.appId === 'settings') {
      this.currentSettingsTab = 'home';
      this.settingsSearchQuery = '';
    } else if (winObj && winObj.appId === 'store') {
      this.currentStoreTab = 'discover';
      this.currentStoreAppId = null;
    }

    const win = document.getElementById(winId);
    if (win) {
      win.style.transform = 'scale(0.95)';
      win.style.opacity = '0';
      setTimeout(() => win.remove(), 150);
    }
    this.openWindows = this.openWindows.filter(w => w.id !== winId);
    this.updateDockRunningIndicators();
  }

  minimizeWindow(winId) {
    const win = document.getElementById(winId);
    if (win) {
      win.style.display = 'none';
      const wObj = this.openWindows.find(w => w.id === winId);
      if (wObj) wObj.isMinimized = true;
    }
  }

  toggleMaximizeWindow(winId) {
    const win = document.getElementById(winId);
    const wObj = this.openWindows.find(w => w.id === winId);
    if (!win || !wObj) return;

    if (wObj.isMaximized) {
      win.style.top = wObj.prevTop;
      win.style.left = wObj.prevLeft;
      win.style.width = wObj.prevWidth;
      win.style.height = wObj.prevHeight;
      wObj.isMaximized = false;
    } else {
      wObj.prevTop = win.style.top;
      wObj.prevLeft = win.style.left;
      wObj.prevWidth = win.style.width;
      wObj.prevHeight = win.style.height;

      const topOffset = (this.state.panelMode === 'double') ? '54px' : '6px';
      const winHeight = (this.state.panelMode === 'double') ? 'calc(100vh - 124px)' : 'calc(100vh - 72px)';

      win.style.top = topOffset;
      win.style.left = '6px';
      win.style.width = 'calc(100vw - 12px)';
      win.style.height = winHeight;
      wObj.isMaximized = true;
    }
  }

  updateDockRunningIndicators() {
    this.renderDock();
  }

  // =========================================================================
  // Desktop Shortcuts & Grid Snap Engine
  // =========================================================================
  getDesktopGridMetrics() {
    const isDouble = (this.state.panelMode === 'double');
    const topMargin = isDouble ? 58 : 18;
    const leftMargin = 20;
    const gridW = 86;
    const gridH = 96;
    const availableHeight = window.innerHeight - topMargin - 70;
    const maxRows = Math.max(1, Math.floor(availableHeight / gridH));
    const maxCols = Math.max(1, Math.floor((window.innerWidth - leftMargin) / gridW));

    return { topMargin, leftMargin, gridW, gridH, maxRows, maxCols };
  }

  snapToDesktopGrid(pixelX, pixelY) {
    const { topMargin, leftMargin, gridW, gridH, maxRows, maxCols } = this.getDesktopGridMetrics();
    let col = Math.round((pixelX - leftMargin) / gridW);
    let row = Math.round((pixelY - topMargin) / gridH);

    col = Math.max(0, Math.min(maxCols - 1, col));
    row = Math.max(0, Math.min(maxRows - 1, row));

    return {
      col,
      row,
      x: leftMargin + col * gridW,
      y: topMargin + row * gridH
    };
  }

  getGridSlotCoordinates(col, row) {
    const { topMargin, leftMargin, gridW, gridH } = this.getDesktopGridMetrics();
    return {
      x: leftMargin + col * gridW,
      y: topMargin + row * gridH
    };
  }

  findNearestFreeSlot(targetCol, targetRow, occupiedSet, maxCols, maxRows) {
    const key = (c, r) => `${c},${r}`;
    if (!occupiedSet.has(key(targetCol, targetRow)) && targetCol >= 0 && targetCol < maxCols && targetRow >= 0 && targetRow < maxRows) {
      return { col: targetCol, row: targetRow };
    }

    // Radial / BFS search outward for nearest available slot
    const maxRadius = Math.max(maxCols, maxRows);
    for (let radius = 1; radius <= maxRadius; radius++) {
      let bestSlot = null;
      let minDistance = Infinity;

      for (let dc = -radius; dc <= radius; dc++) {
        for (let dr = -radius; dr <= radius; dr++) {
          if (Math.abs(dc) !== radius && Math.abs(dr) !== radius) continue;
          const c = targetCol + dc;
          const r = targetRow + dr;
          if (c >= 0 && c < maxCols && r >= 0 && r < maxRows) {
            if (!occupiedSet.has(key(c, r))) {
              const dist = dc * dc + dr * dr;
              if (dist < minDistance) {
                minDistance = dist;
                bestSlot = { col: c, row: r };
              }
            }
          }
        }
      }
      if (bestSlot) return bestSlot;
    }

    // Fallback: search column by column
    for (let c = 0; c < maxCols; c++) {
      for (let r = 0; r < maxRows; r++) {
        if (!occupiedSet.has(key(c, r))) {
          return { col: c, row: r };
        }
      }
    }

    return { col: Math.max(0, Math.min(maxCols - 1, targetCol)), row: Math.max(0, Math.min(maxRows - 1, targetRow)) };
  }

  setupDesktopDropZone() {
    const viewport = document.getElementById('desktop-viewport');
    if (!viewport) return;

    viewport.addEventListener('dragenter', (e) => {
      e.preventDefault();
    });

    viewport.addEventListener('dragover', (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    });

    viewport.addEventListener('drop', (e) => {
      e.preventDefault();
      try {
        const raw = e.dataTransfer.getData('text/plain');
        if (!raw) return;
        const data = JSON.parse(raw);
        if (data && data.type === 'linos-app' && data.appId) {
          const dropX = e.clientX - 40;
          const dropY = e.clientY - 40;
          const snap = this.snapToDesktopGrid(dropX, dropY);
          this.addDesktopShortcut(data.appId, snap.col, snap.row);
          const launcher = document.getElementById('app-launcher');
          if (launcher) {
            launcher.classList.remove('dragging-to-desktop');
          }
          this.closeLauncher();
        }
      } catch (err) {
        console.error('Desktop drop error:', err);
      }
    });
  }

  renderDesktopShortcuts() {
    const container = document.getElementById('desktop-shortcuts-container');
    if (!container) return;

    container.innerHTML = '';

    this.desktopShortcuts.forEach((item) => {
      const appId = item.appId || item.id;
      const app = this.apps.find(a => a.id === appId) || { name: item.name || appId, icon: '📦' };
      const displayName = item.name || app.name;

      const pos = this.getGridSlotCoordinates(item.col, item.row);
      const shortcutEl = document.createElement('div');
      shortcutEl.className = 'desktop-shortcut-item';
      shortcutEl.dataset.shortcutId = item.id;
      shortcutEl.dataset.appId = appId;
      shortcutEl.style.left = `${pos.x}px`;
      shortcutEl.style.top = `${pos.y}px`;

      const iconHtml = app.isSvg ? app.icon : `<span>${app.icon}</span>`;
      shortcutEl.innerHTML = `
        <div class="desktop-shortcut-icon">${iconHtml}</div>
        <div class="desktop-shortcut-name">${displayName}</div>
      `;

      // Drag shortcut on desktop
      let isMoving = false;
      let dragStartX = 0;
      let dragStartY = 0;
      let hasMoved = false;
      let dragItems = [];

      shortcutEl.addEventListener('mousedown', (e) => {
        if (e.button !== 0) return;
        e.stopPropagation();

        const isCtrl = !!(e.ctrlKey || e.metaKey);
        const wasSelected = shortcutEl.classList.contains('selected');

        if (isCtrl) {
          // CTRL toggle
          shortcutEl.classList.toggle('selected');
        } else {
          // Normal click
          if (!wasSelected) {
            document.querySelectorAll('.desktop-shortcut-item').forEach(el => el.classList.remove('selected'));
            shortcutEl.classList.add('selected');
          }
          // If already selected, keep selection during mousedown so multi-drag works
        }

        // Collect all currently selected elements
        const selectedEls = Array.from(document.querySelectorAll('.desktop-shortcut-item.selected'));
        if (!selectedEls.includes(shortcutEl) && shortcutEl.classList.contains('selected')) {
          selectedEls.push(shortcutEl);
        }

        if (selectedEls.length === 0) return;

        isMoving = true;
        hasMoved = false;
        dragStartX = e.clientX;
        dragStartY = e.clientY;

        dragItems = selectedEls.map(el => {
          const scId = el.dataset.shortcutId;
          const itemObj = this.desktopShortcuts.find(s => s.id === scId);
          el.classList.remove('snapping');
          return {
            el,
            scId,
            itemObj,
            initLeft: el.offsetLeft,
            initTop: el.offsetTop,
            initCol: itemObj ? itemObj.col : 0,
            initRow: itemObj ? itemObj.row : 0
          };
        });

        const onMouseMove = (me) => {
          if (!isMoving) return;
          const dx = me.clientX - dragStartX;
          const dy = me.clientY - dragStartY;

          if (Math.abs(dx) > 3 || Math.abs(dy) > 3) {
            hasMoved = true;
          }

          if (!hasMoved) return;

          dragItems.forEach(dItem => {
            const newLeft = dItem.initLeft + dx;
            const newTop = dItem.initTop + dy;
            dItem.el.style.left = `${newLeft}px`;
            dItem.el.style.top = `${newTop}px`;
          });
        };

        const onMouseUp = () => {
          if (!isMoving) return;
          isMoving = false;
          document.removeEventListener('mousemove', onMouseMove);
          document.removeEventListener('mouseup', onMouseUp);

          if (!hasMoved) {
            // Click without drag
            if (!isCtrl && wasSelected) {
              document.querySelectorAll('.desktop-shortcut-item').forEach(el => {
                if (el !== shortcutEl) el.classList.remove('selected');
              });
              shortcutEl.classList.add('selected');
            }
            return;
          }

          // Drag completed - calculate new positions & prevent overlaps
          const { maxRows, maxCols } = this.getDesktopGridMetrics();
          const anchorSnap = this.snapToDesktopGrid(shortcutEl.offsetLeft, shortcutEl.offsetTop);
          const anchorDItem = dragItems.find(d => d.el === shortcutEl) || dragItems[0];
          const deltaCol = anchorSnap.col - anchorDItem.initCol;
          const deltaRow = anchorSnap.row - anchorDItem.initRow;

          // Set of occupied slots by unmoved shortcuts
          const occupiedSet = new Set();
          const movingScIds = new Set(dragItems.map(d => d.scId));
          this.desktopShortcuts.forEach(s => {
            if (!movingScIds.has(s.id)) {
              occupiedSet.add(`${s.col},${s.row}`);
            }
          });

          // Sort dragItems so the anchor item is placed first
          const sortedItems = [...dragItems].sort((a, b) => (a.el === shortcutEl ? -1 : (b.el === shortcutEl ? 1 : 0)));

          sortedItems.forEach(dItem => {
            if (!dItem.itemObj) return;

            const targetCol = Math.max(0, Math.min(maxCols - 1, dItem.initCol + deltaCol));
            const targetRow = Math.max(0, Math.min(maxRows - 1, dItem.initRow + deltaRow));

            const freeSlot = this.findNearestFreeSlot(targetCol, targetRow, occupiedSet, maxCols, maxRows);
            occupiedSet.add(`${freeSlot.col},${freeSlot.row}`);

            dItem.itemObj.col = freeSlot.col;
            dItem.itemObj.row = freeSlot.row;

            const snapCoords = this.getGridSlotCoordinates(freeSlot.col, freeSlot.row);
            dItem.el.classList.add('snapping');
            dItem.el.style.left = `${snapCoords.x}px`;
            dItem.el.style.top = `${snapCoords.y}px`;

            setTimeout(() => {
              dItem.el.classList.remove('snapping');
            }, 220);
          });

          this.saveDesktopShortcuts();
        };

        document.addEventListener('mousemove', onMouseMove);
        document.addEventListener('mouseup', onMouseUp);
      });

      // Double click opens the app
      shortcutEl.addEventListener('dblclick', (e) => {
        e.stopPropagation();
        this.openApp(appId);
      });

      // Context menu
      shortcutEl.addEventListener('contextmenu', (e) => {
        e.preventDefault();
        e.stopPropagation();
        this.showAppContextMenu(e, 'desktop', appId, item.id);
      });

      container.appendChild(shortcutEl);
    });
  }

  saveDesktopShortcuts() {
    try {
      localStorage.setItem('linos_desktop_shortcuts', JSON.stringify(this.desktopShortcuts));
    } catch (e) {
      console.error('Failed to save desktop shortcuts:', e);
    }
  }

  addDesktopShortcut(appId, col = null, row = null) {
    const app = this.apps.find(a => a.id === appId);
    if (!app) return;

    const { maxRows, maxCols } = this.getDesktopGridMetrics();
    const occupiedSet = new Set();
    this.desktopShortcuts.forEach(s => {
      occupiedSet.add(`${s.col},${s.row}`);
    });

    if (col === null || row === null) {
      const freeSlot = this.findNearestFreeSlot(0, 0, occupiedSet, maxCols, maxRows);
      col = freeSlot.col;
      row = freeSlot.row;
    } else {
      const freeSlot = this.findNearestFreeSlot(col, row, occupiedSet, maxCols, maxRows);
      col = freeSlot.col;
      row = freeSlot.row;
    }

    const existingCount = this.desktopShortcuts.filter(s => (s.appId || s.id) === appId).length;
    const shortcutName = existingCount === 0 ? app.name : `${app.name} (${existingCount})`;
    const shortcutId = 'sc-' + appId + '-' + Date.now() + '-' + Math.floor(Math.random() * 1000);

    this.desktopShortcuts.push({
      id: shortcutId,
      appId: appId,
      name: shortcutName,
      col,
      row
    });

    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();
    this.showToast('Masaüstü Kısayolu', `${shortcutName} masaüstüne eklendi`, '🖥️');
  }

  removeDesktopShortcut(shortcutId) {
    const sc = this.desktopShortcuts.find(s => s.id === shortcutId || s.appId === shortcutId);
    const name = sc?.name || shortcutId;
    this.desktopShortcuts = this.desktopShortcuts.filter(s => s.id !== shortcutId && s.appId !== shortcutId);
    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();
    this.showToast('Kısayol Kaldırıldı', `${name} masaüstünden silindi`, '🗑️');
  }

  // =========================================================================
  // Dock Management, Reordering & App Pinning
  // =========================================================================
  renderDock() {
    const container = document.getElementById('dock-apps-container');
    if (!container) return;

    container.innerHTML = '';

    const runningAppIds = this.openWindows.map(w => w.appId);
    const allDockAppIds = [...this.pinnedApps];

    runningAppIds.forEach(id => {
      if (!allDockAppIds.includes(id)) {
        allDockAppIds.push(id);
      }
    });

    allDockAppIds.forEach((appId, index) => {
      const app = this.apps.find(a => a.id === appId) || { id: appId, name: appId, icon: '📦' };
      const isPinned = this.pinnedApps.includes(appId);
      const isRunning = runningAppIds.includes(appId);

      const dockItem = document.createElement('div');
      dockItem.className = 'dock-item';
      dockItem.dataset.app = appId;
      dockItem.dataset.index = index;
      dockItem.dataset.tooltip = app.name;
      dockItem.setAttribute('draggable', 'true');

      const iconHtml = app.isSvg ? app.icon : `<span>${app.icon}</span>`;
      dockItem.innerHTML = `
        ${iconHtml}
        <div class="dock-running-dot" style="display: ${isRunning ? 'block' : 'none'};"></div>
      `;

      dockItem.addEventListener('click', (e) => {
        e.stopPropagation();
        this.handleDockItemClick(appId);
      });

      dockItem.addEventListener('contextmenu', (e) => {
        e.preventDefault();
        e.stopPropagation();
        this.showAppContextMenu(e, 'dock', appId);
      });

      // Drag & Drop Reordering
      dockItem.addEventListener('dragstart', (e) => {
        e.dataTransfer.setData('text/plain', JSON.stringify({ type: 'linos-dock-app', appId: appId, fromIndex: index }));
        dockItem.classList.add('dragging');
      });

      dockItem.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        const rect = dockItem.getBoundingClientRect();
        const midX = rect.left + rect.width / 2;
        if (e.clientX < midX) {
          dockItem.classList.add('drag-over-left');
          dockItem.classList.remove('drag-over-right');
        } else {
          dockItem.classList.add('drag-over-right');
          dockItem.classList.remove('drag-over-left');
        }
      });

      dockItem.addEventListener('dragleave', () => {
        dockItem.classList.remove('drag-over-left', 'drag-over-right');
      });

      dockItem.addEventListener('drop', (e) => {
        e.preventDefault();
        dockItem.classList.remove('drag-over-left', 'drag-over-right');
        try {
          const raw = e.dataTransfer.getData('text/plain');
          if (!raw) return;
          const data = JSON.parse(raw);
          if (data && data.type === 'linos-dock-app') {
            const draggedAppId = data.appId;
            if (draggedAppId === appId) return;

            const rect = dockItem.getBoundingClientRect();
            const midX = rect.left + rect.width / 2;
            const insertAfter = e.clientX >= midX;

            this.reorderDockApp(draggedAppId, appId, insertAfter);
          }
        } catch (err) {
          console.error('Dock drop error:', err);
        }
      });

      dockItem.addEventListener('dragend', () => {
        document.querySelectorAll('.dock-item').forEach(el => {
          el.classList.remove('dragging', 'drag-over-left', 'drag-over-right');
        });
      });

      container.appendChild(dockItem);
    });
  }

  handleDockItemClick(appId) {
    this.closeLauncher();
    const wins = this.openWindows.filter(w => w.appId === appId);
    if (wins.length === 0) {
      this.openApp(appId);
      return;
    }

    if (wins.length === 1) {
      const wObj = wins[0];
      const winEl = document.getElementById(wObj.id);
      if (winEl) {
        if (winEl.style.display === 'none' || wObj.isMinimized) {
          winEl.style.display = 'flex';
          wObj.isMinimized = false;
          this.focusWindow(wObj.id);
        } else if (this.activeWindowId === wObj.id) {
          this.minimizeWindow(wObj.id);
        } else {
          this.focusWindow(wObj.id);
        }
      }
    } else {
      // Multiple instances: if current active window is from this app, cycle to next
      const activeIdx = wins.findIndex(w => w.id === this.activeWindowId);
      if (activeIdx !== -1) {
        const nextIdx = (activeIdx + 1) % wins.length;
        const nextWin = wins[nextIdx];
        const nextEl = document.getElementById(nextWin.id);
        if (nextEl) {
          if (nextEl.style.display === 'none' || nextWin.isMinimized) {
            nextEl.style.display = 'flex';
            nextWin.isMinimized = false;
          }
          this.focusWindow(nextWin.id);
        }
      } else {
        // Bring the top/most recent window of this app to focus
        const targetWin = wins[wins.length - 1];
        const targetEl = document.getElementById(targetWin.id);
        if (targetEl) {
          if (targetEl.style.display === 'none' || targetWin.isMinimized) {
            targetEl.style.display = 'flex';
            targetWin.isMinimized = false;
          }
          this.focusWindow(targetWin.id);
        }
      }
    }
  }

  reorderDockApp(draggedId, targetId, insertAfter) {
    if (!this.pinnedApps.includes(draggedId)) {
      this.pinnedApps.push(draggedId);
    }
    const currentIdx = this.pinnedApps.indexOf(draggedId);
    if (currentIdx !== -1) {
      this.pinnedApps.splice(currentIdx, 1);
    }

    let targetIdx = this.pinnedApps.indexOf(targetId);
    if (targetIdx === -1) {
      targetIdx = this.pinnedApps.length;
    } else if (insertAfter) {
      targetIdx += 1;
    }

    this.pinnedApps.splice(targetIdx, 0, draggedId);
    this.savePinnedApps();
    this.renderDock();
    this.showToast('Alt Panel Sıralaması', 'Uygulama simgesi yeniden konumlandırıldı', '📌');
  }

  savePinnedApps() {
    try {
      localStorage.setItem('linos_pinned_apps', JSON.stringify(this.pinnedApps));
    } catch (e) {
      console.error('Failed to save pinned apps:', e);
    }
  }

  pinAppToDock(appId) {
    const app = this.apps.find(a => a.id === appId);
    if (!this.pinnedApps.includes(appId)) {
      this.pinnedApps.push(appId);
      this.savePinnedApps();
      this.renderDock();
      this.showToast('Alt Panele Sabitlendi', `${app ? app.name : appId} alt panele sabitlendi`, '📌');
    }
  }

  unpinAppFromDock(appId) {
    const app = this.apps.find(a => a.id === appId);
    this.pinnedApps = this.pinnedApps.filter(id => id !== appId);
    this.savePinnedApps();
    this.renderDock();
    this.showToast('Sabitleme Kaldırıldı', `${app ? app.name : appId} panelden kaldırıldı`, '📌');
  }

  // =========================================================================
  // Universal App Context Menu
  // =========================================================================
  showAppContextMenu(e, source, appId, shortcutId = null) {
    const menu = document.getElementById('app-context-menu');
    if (!menu) return;

    this.closeContextMenu();
    if (source !== 'launcher') {
      this.closeOtherPanels();
    }

    const app = this.apps.find(a => a.id === appId) || { id: appId, name: appId, icon: '📦' };
    const isPinned = this.pinnedApps.includes(appId);
    const isRunning = this.openWindows.some(w => w.appId === appId);

    let itemsHtml = '';

    if (source === 'launcher') {
      itemsHtml = `
        <div class="context-menu-item" onclick="linOS.openApp('${appId}'); linOS.closeLauncher(); linOS.closeAppContextMenu();">
          <span>🚀</span>
          <span>Uygulamayı Aç</span>
        </div>
        <div class="context-menu-item" onclick="linOS.${isPinned ? 'unpinAppFromDock' : 'pinAppToDock'}('${appId}'); linOS.closeAppContextMenu();">
          <span>📌</span>
          <span>${isPinned ? 'Alt Panelden Kaldır' : 'Alt Panele Sabitle'}</span>
        </div>
        <div class="context-menu-item" onclick="linOS.addDesktopShortcut('${appId}'); linOS.closeAppContextMenu();">
          <span>🖥️</span>
          <span>Masaüstüne Kısayol Ekle</span>
        </div>
      `;
    } else if (source === 'dock') {
      itemsHtml = `
        <div class="context-menu-item" onclick="linOS.handleDockItemClick('${appId}'); linOS.closeAppContextMenu();">
          <span>🚀</span>
          <span>${isRunning ? 'Öne Getir' : 'Uygulamayı Aç'}</span>
        </div>
        ${(isRunning && appId !== 'settings') ? `
          <div class="context-menu-item" onclick="linOS.openApp('${appId}'); linOS.closeAppContextMenu();">
            <span>✨</span>
            <span>Yeni Pencere Aç</span>
          </div>
        ` : ''}
        <div class="context-menu-item" onclick="linOS.${isPinned ? 'unpinAppFromDock' : 'pinAppToDock'}('${appId}'); linOS.closeAppContextMenu();">
          <span>📌</span>
          <span>${isPinned ? 'Sabitlemeyi Kaldır' : 'Alt Panele Sabitle'}</span>
        </div>
        <div class="context-menu-item" onclick="linOS.addDesktopShortcut('${appId}'); linOS.closeAppContextMenu();">
          <span>🖥️</span>
          <span>Masaüstüne Kısayol Ekle</span>
        </div>
        ${isRunning ? `
          <div class="context-menu-separator"></div>
          <div class="context-menu-item" style="color:var(--color-danger);" onclick="linOS.closeAppWindows('${appId}'); linOS.closeAppContextMenu();">
            <span>🛑</span>
            <span>Uygulamayı Kapat</span>
          </div>
        ` : ''}
      `;
    } else if (source === 'desktop') {
      const selectedItems = Array.from(document.querySelectorAll('.desktop-shortcut-item.selected'));
      const selectedScIds = selectedItems.map(el => el.dataset.shortcutId || el.dataset.appId).filter(Boolean);
      const isMulti = selectedScIds.length > 1 && (selectedScIds.includes(shortcutId) || selectedScIds.includes(appId));
      const targetIds = isMulti ? selectedScIds : (shortcutId ? [shortcutId] : [appId]);
      const targetIdsJson = JSON.stringify(targetIds).replace(/"/g, '&quot;');
      const deleteLabel = isMulti ? `${selectedScIds.length} Kısayolu Sil` : 'Kısayolu Sil';

      itemsHtml = `
        <div class="context-menu-item" onclick="linOS.openApp('${appId}'); linOS.closeAppContextMenu();">
          <span>🚀</span>
          <span>Uygulamayı Aç</span>
        </div>
        <div class="context-menu-item" onclick="linOS.${isPinned ? 'unpinAppFromDock' : 'pinAppToDock'}('${appId}'); linOS.closeAppContextMenu();">
          <span>📌</span>
          <span>${isPinned ? 'Alt Panelden Kaldır' : 'Alt Panele Sabitle'}</span>
        </div>
        <div class="context-menu-separator"></div>
        <div class="context-menu-item" style="color:var(--color-danger);" onclick="linOS.showDeleteConfirmModal(JSON.parse('${targetIdsJson}')); linOS.closeAppContextMenu();">
          <span>🗑️</span>
          <span>${deleteLabel}</span>
        </div>
      `;
    }

    menu.innerHTML = itemsHtml;

    const menuWidth = 220;
    menu.style.visibility = 'hidden';
    menu.classList.add('visible');
    const menuHeight = menu.offsetHeight || 180;

    let posX = e.clientX;
    let posY = e.clientY;

    // Calculate bottom boundary based on panel mode and dock
    let bottomBoundary;
    if (this.state.panelMode === 'bottom' || this.state.panelMode === 'double') {
      bottomBoundary = window.innerHeight - (this.state.dockFloating ? 72 : 62);
    } else {
      bottomBoundary = window.innerHeight - 10;
    }

    const topBoundary = this.state.panelMode === 'double' || this.state.panelMode === 'top' ? 52 : 10;

    if (posX + menuWidth > window.innerWidth - 10) {
      posX = Math.max(10, e.clientX - menuWidth);
    }

    if (e.clientY + menuHeight > bottomBoundary) {
      // Position upwards above the cursor so it stays within screen
      posY = Math.max(topBoundary, e.clientY - menuHeight);
    } else {
      posY = Math.max(topBoundary, e.clientY);
    }

    menu.style.left = `${posX}px`;
    menu.style.top = `${posY}px`;
    menu.style.visibility = 'visible';
  }

  closeAppWindows(appId) {
    const wins = this.openWindows.filter(w => w.appId === appId);
    wins.forEach(w => this.closeWindow(w.id));
    this.renderDock();
  }

  // =========================================================================
  // Application Views Renderers
  // =========================================================================
  renderAppContent(appId, containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    if (appId === 'terminal') {
      this.renderTerminal(container);
    } else if (appId === 'store') {
      this.renderStore(container);
    } else if (appId === 'settings') {
      this.renderSettings(container);
    } else if (appId === 'files') {
      this.renderFiles(container);
    } else if (appId === 'sysmon') {
      this.renderSysMon(container);
    } else {
      container.innerHTML = `
        <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;gap:10px;color:var(--text-secondary);">
          <div style="font-size:36px;">🚀</div>
          <div style="font-size:15px;font-weight:600;color:var(--text-main);">${appId.toUpperCase()}</div>
          <div>LinOS Masaüstü Entegrasyonu Aktif</div>
        </div>
      `;
    }
  }

  // =========================================================================
  // LinOS Mağaza (Software Center / App Store) Application Engine
  // =========================================================================
  renderStore(container) {
    container.innerHTML = `
      <div class="store-layout">
        <div class="store-sidebar">
          <div class="store-search-container">
            <input type="text" class="store-search-input" id="store-search-input" placeholder="🔍 Uygulama ara..." value="${this.storeSearchQuery}" />
          </div>
          <div class="store-nav-item active" data-tab="discover">
            <span>🏠 Keşfet</span>
          </div>
          <div class="store-nav-item" data-tab="categories">
            <span>📦 Kategoriler</span>
          </div>
          <div class="store-nav-item" data-tab="installed">
            <span>📥 Yüklü Uygulamalar</span>
            <span class="store-badge-pill" id="store-installed-count">${this.installedStoreApps.size}</span>
          </div>
          <div class="store-nav-item" data-tab="updates">
            <span>🔄 Güncellemeler</span>
            <span class="store-badge-pill" id="store-updates-count" style="background:#ef4444;color:#fff;">${this.pendingUpdates.length}</span>
          </div>
        </div>
        <div class="store-content" id="store-main-content">
          <!-- Rendered dynamically -->
        </div>
      </div>
    `;

    const searchInput = container.querySelector('#store-search-input');
    const tabs = container.querySelectorAll('.store-nav-item');

    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        tabs.forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        this.currentStoreTab = tab.dataset.tab;
        this.currentStoreAppId = null;
        this.currentStoreCategory = null;
        if (searchInput) searchInput.value = '';
        this.storeSearchQuery = '';
        this.renderStoreAppContent();
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        this.storeSearchQuery = e.target.value.trim();
        if (this.storeSearchQuery) {
          tabs.forEach(t => t.classList.remove('active'));
          this.renderStoreSearchResults(this.storeSearchQuery);
        } else {
          this.selectStoreTab(this.currentStoreTab || 'discover');
        }
      });
    }

    this.renderStoreAppContent();
  }

  selectStoreTab(tabKey) {
    this.currentStoreTab = tabKey;
    this.currentStoreAppId = null;
    const tabs = document.querySelectorAll('.store-nav-item');
    tabs.forEach(t => {
      t.classList.toggle('active', t.dataset.tab === tabKey);
    });
    this.renderStoreAppContent();
  }

  renderStoreAppContent() {
    const content = document.getElementById('store-main-content');
    if (!content) return;

    if (this.currentStoreAppId) {
      this.renderStoreAppDetail(this.currentStoreAppId);
      return;
    }

    if (this.currentStoreTab === 'discover') {
      const featured = this.storeCatalog.find(a => a.id === 'vscode') || this.storeCatalog[0];
      const isFeaturedInstalled = this.installedStoreApps.has(featured.id);

      content.innerHTML = `
        <!-- Hero Banner: Featured App -->
        <div class="store-hero-banner">
          <div>
            <div style="font-size:11px;text-transform:uppercase;letter-spacing:1.2px;font-weight:700;opacity:0.92;display:flex;align-items:center;gap:6px;">⭐ EDİTÖRÜN SEÇİMİ</div>
            <div class="store-hero-title">${featured.name}</div>
            <div class="store-hero-sub">${featured.desc}</div>
            <div class="store-hero-actions">
              <button class="store-action-btn" style="background:#fff;color:#1e3a8a;font-weight:700;padding:8px 22px;font-size:12.5px;" onclick="linOS.handleStoreAction('${featured.id}')">
                ${isFeaturedInstalled ? 'Aç' : 'Yükle (' + featured.size + ')'}
              </button>
              <button class="store-action-btn secondary" style="color:#fff;background:rgba(255,255,255,0.2);padding:8px 18px;font-size:12.5px;" onclick="linOS.openStoreAppDetail('${featured.id}')">
                Ayrıntılar ➔
              </button>
            </div>
          </div>
          <div class="store-hero-icon-container">
            ${featured.icon}
          </div>
        </div>

        <!-- Trend Uygulamalar -->
        <div class="store-section-header">
          <div class="store-section-title">🔥 Trend Uygulamalar</div>
          <span style="font-size:11.5px;color:var(--accent-primary);cursor:pointer;font-weight:600;" onclick="linOS.selectStoreTab('categories')">Tümünü Gör ➔</span>
        </div>
        <div class="store-apps-grid" id="store-discover-grid"></div>

        <!-- Popüler Kategoriler -->
        <div class="store-section-header" style="margin-top:8px;">
          <div class="store-section-title">📂 Popüler Kategoriler</div>
        </div>
        <div class="store-categories-grid">
          <div class="store-cat-card" onclick="linOS.openStoreCategory('Geliştirme')">
            <div class="store-cat-icon">💻</div>
            <div>
              <div class="store-cat-title">Geliştirme</div>
              <div class="store-cat-count">VS Code, Docker, PyCharm...</div>
            </div>
          </div>
          <div class="store-cat-card" onclick="linOS.openStoreCategory('İnternet')">
            <div class="store-cat-icon">🌐</div>
            <div>
              <div class="store-cat-title">İnternet & İletişim</div>
              <div class="store-cat-count">Firefox, Discord, Telegram...</div>
            </div>
          </div>
          <div class="store-cat-card" onclick="linOS.openStoreCategory('Grafik & Tasarım')">
            <div class="store-cat-icon">🎨</div>
            <div>
              <div class="store-cat-title">Grafik & Tasarım</div>
              <div class="store-cat-count">GIMP, Blender, Inkscape...</div>
            </div>
          </div>
          <div class="store-cat-card" onclick="linOS.openStoreCategory('Ofis & Üretkenlik')">
            <div class="store-cat-icon">📄</div>
            <div>
              <div class="store-cat-title">Ofis & Üretkenlik</div>
              <div class="store-cat-count">LibreOffice, Obsidian...</div>
            </div>
          </div>
          <div class="store-cat-card" onclick="linOS.openStoreCategory('Medya & Ses')">
            <div class="store-cat-icon">🎬</div>
            <div>
              <div class="store-cat-title">Medya & Ses</div>
              <div class="store-cat-count">VLC, OBS Studio, Spotify...</div>
            </div>
          </div>
        </div>
      `;

      const grid = content.querySelector('#store-discover-grid');
      const popularApps = this.storeCatalog.slice(1, 7);
      popularApps.forEach(app => {
        grid.appendChild(this.createStoreAppCardElement(app));
      });
    } else if (this.currentStoreTab === 'categories') {
      const categoryDefs = [
        { id: 'Tümü', label: 'Tümü', icon: '🌟', count: this.storeCatalog.length, desc: 'LinOS Mağaza kataloğundaki tüm uygulamaları keşfedin' },
        { id: 'Geliştirme', label: 'Geliştirme', icon: '💻', count: this.storeCatalog.filter(a => a.category === 'Geliştirme').length, desc: 'Kod editörleri, IDE, konteyner ve geliştirici araçları' },
        { id: 'İnternet', label: 'İnternet & İletişim', icon: '🌐', count: this.storeCatalog.filter(a => a.category === 'İnternet').length, desc: 'Web tarayıcıları, anlık mesajlaşma ve iletişim platformları' },
        { id: 'Grafik & Tasarım', label: 'Grafik & Tasarım', icon: '🎨', count: this.storeCatalog.filter(a => a.category === 'Grafik & Tasarım').length, desc: 'Görsel düzenleme, 3D modelleme ve vektörel tasarım yazılımları' },
        { id: 'Ofis & Üretkenlik', label: 'Ofis & Üretkenlik', icon: '📄', count: this.storeCatalog.filter(a => a.category === 'Ofis & Üretkenlik').length, desc: 'Belge düzenleme, hesap tablosu ve kişisel not alma araçları' },
        { id: 'Medya & Ses', label: 'Medya & Ses', icon: '🎬', count: this.storeCatalog.filter(a => a.category === 'Medya & Ses').length, desc: 'Video, müzik oynatıcılar, yayın ve ses işleme araçları' }
      ];

      const activeCat = this.currentStoreCategory || 'Tümü';
      const activeDef = categoryDefs.find(c => c.id === activeCat) || categoryDefs[0];
      const filtered = this.storeCatalog.filter(a => activeCat === 'Tümü' || a.category === activeCat);

      content.innerHTML = `
        <div class="store-section-header">
          <div class="store-section-title">Kategorilere Göre Keşfet</div>
          <span style="font-size:11.5px;color:var(--text-secondary);">${filtered.length} uygulama listeleniyor</span>
        </div>

        <div class="store-category-bar" id="store-cat-chips"></div>

        <div class="store-category-hero-card">
          <div class="store-category-hero-icon">${activeDef.icon}</div>
          <div>
            <div class="store-category-hero-title">${activeDef.label}</div>
            <div class="store-category-hero-desc">${activeDef.desc} • <b>${filtered.length} uygulama</b></div>
          </div>
        </div>

        <div class="store-apps-grid" id="store-category-grid"></div>
      `;

      const chipContainer = content.querySelector('#store-cat-chips');
      categoryDefs.forEach(cat => {
        const chip = document.createElement('button');
        chip.className = `store-cat-pill-btn ${cat.id === activeCat ? 'active' : ''}`;
        chip.innerHTML = `
          <span>${cat.icon}</span>
          <span>${cat.label}</span>
          <span class="store-cat-pill-count">${cat.count}</span>
        `;
        chip.addEventListener('click', () => {
          this.currentStoreCategory = cat.id === 'Tümü' ? null : cat.id;
          this.renderStoreAppContent();
        });
        chipContainer.appendChild(chip);
      });

      const grid = content.querySelector('#store-category-grid');
      filtered.forEach(app => {
        grid.appendChild(this.createStoreAppCardElement(app));
      });
    } else if (this.currentStoreTab === 'installed') {
      const installedList = this.storeCatalog.filter(a => this.installedStoreApps.has(a.id));

      content.innerHTML = `
        <div class="store-section-header">
          <div>
            <div class="store-section-title">Yüklü Uygulamalar</div>
            <div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px;">Sisteminizde yüklü ve kullanıma hazır ${installedList.length} uygulama bulunuyor</div>
          </div>
        </div>
        <div class="store-apps-grid" id="store-installed-grid" style="margin-top:6px;"></div>
      `;

      const grid = content.querySelector('#store-installed-grid');
      if (installedList.length === 0) {
        grid.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:40px;color:var(--text-muted);">Henüz harici uygulama yüklenmedi.</div>';
      } else {
        installedList.forEach(app => {
          grid.appendChild(this.createStoreAppCardElement(app));
        });
      }
    } else if (this.currentStoreTab === 'updates') {
      content.innerHTML = `
        <div class="store-updates-header">
          <div>
            <div style="font-size:15px;font-weight:700;color:var(--text-main);">Yazılım Güncellemeleri</div>
            <div style="font-size:12px;color:var(--text-secondary);margin-top:2px;">${this.pendingUpdates.length} adet sistem ve paket güncellemesi mevcut</div>
          </div>
          <button class="store-action-btn" id="btn-update-all" style="padding:8px 18px;font-size:12px;" onclick="linOS.updateAllStoreApps()" ${this.pendingUpdates.length === 0 ? 'disabled style="opacity:0.5;"' : ''}>
            Tümünü Güncelle (92.4 MB)
          </button>
        </div>

        <div id="store-update-progress-box" style="display:none;background:rgba(255,255,255,0.03);border:1px solid var(--surface-border);border-radius:var(--radius-sm);padding:12px;gap:8px;flex-direction:column;">
          <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:600;">
            <span id="store-update-status-txt">Paketler indiriliyor ve yükleniyor...</span>
            <span id="store-update-pct-txt">%0</span>
          </div>
          <div class="store-progress-track">
            <div class="store-progress-fill" id="store-update-progress-bar" style="width:0%;"></div>
          </div>
        </div>

        <div class="store-section-title" style="margin-top:8px;">Bekleyen Güncellemeler</div>
        <div style="display:flex;flex-direction:column;gap:8px;" id="store-updates-list"></div>
      `;

      const list = content.querySelector('#store-updates-list');
      if (this.pendingUpdates.length === 0) {
        list.innerHTML = `
          <div style="text-align:center;padding:40px;color:var(--color-success);font-weight:600;font-size:14px;background:rgba(255,255,255,0.02);border-radius:6px;border:1px solid var(--surface-border);">
            ✅ Tüm sistem bileşenleri ve uygulamalar güncel!
          </div>
        `;
      } else {
        this.pendingUpdates.forEach(up => {
          const card = document.createElement('div');
          card.className = 'settings-card';
          card.innerHTML = `
            <div style="display:flex;align-items:center;justify-content:space-between;">
              <div style="display:flex;align-items:center;gap:12px;">
                <div style="font-size:22px;">🔄</div>
                <div>
                  <div style="font-weight:600;color:var(--text-main);">${up.name}</div>
                  <div style="font-size:11.5px;color:var(--text-secondary);">
                    ${up.type} • Sürüm: ${up.current} ➔ <b style="color:var(--color-success);">${up.new}</b> (${up.size})
                  </div>
                </div>
              </div>
              <span class="store-badge-pill" style="background:rgba(37,99,235,0.2);color:#60a5fa;border:1px solid rgba(37,99,235,0.4);">Hazır</span>
            </div>
          `;
          list.appendChild(card);
        });
      }
    }
  }

  createStoreAppCardElement(app) {
    const card = document.createElement('div');
    card.className = 'store-card-item';
    const isInstalled = this.installedStoreApps.has(app.id);

    card.innerHTML = `
      <div class="store-card-top" onclick="linOS.openStoreAppDetail('${app.id}')">
        <div class="store-card-icon">${app.icon}</div>
        <div class="store-card-meta">
          <div class="store-card-title">${app.name}</div>
          <div class="store-card-desc">${app.desc}</div>
        </div>
      </div>
      <div class="store-card-footer">
        <div class="store-card-tag">
          <span>★ ${app.rating}</span>
          <span>•</span>
          <span>${app.source}</span>
        </div>
        <div style="display:flex;gap:6px;">
          <button class="store-action-btn ${isInstalled ? 'secondary' : ''}" onclick="linOS.handleStoreAction('${app.id}', event)">
            ${isInstalled ? 'Aç' : 'Yükle'}
          </button>
          ${isInstalled ? `<button class="store-action-btn danger" title="Kaldır" onclick="linOS.uninstallStoreApp('${app.id}', event)">🗑️</button>` : ''}
        </div>
      </div>
    `;
    return card;
  }

  openStoreCategory(category) {
    this.currentStoreTab = 'categories';
    this.currentStoreCategory = category;
    this.selectStoreTab('categories');
  }

  openStoreAppDetail(appId) {
    this.currentStoreAppId = appId;
    this.renderStoreAppContent();
  }

  renderStoreAppDetail(appId) {
    const content = document.getElementById('store-main-content');
    const app = this.storeCatalog.find(a => a.id === appId);
    if (!content || !app) return;

    const isInstalled = this.installedStoreApps.has(app.id);

    content.innerHTML = `
      <div class="store-detail-container">
        <button class="store-action-btn secondary" style="align-self:flex-start;padding:5px 12px;" onclick="linOS.closeStoreAppDetail()">
          ← Geri Dön
        </button>

        <div class="store-detail-header">
          <div style="display:flex;align-items:center;gap:18px;">
            <div style="font-size:52px;background:rgba(255,255,255,0.06);padding:10px;border-radius:8px;border:1px solid var(--surface-border);">
              ${app.icon}
            </div>
            <div>
              <div style="font-size:20px;font-weight:800;color:var(--text-main);">${app.name}</div>
              <div style="font-size:12px;color:var(--text-secondary);margin-top:2px;">Geliştirici: <b>${app.developer}</b></div>
              <div style="display:flex;align-items:center;gap:8px;margin-top:6px;">
                <span class="store-badge-pill" style="background:rgba(37,99,235,0.2);color:#60a5fa;">${app.category}</span>
                <span class="store-badge-pill" style="background:rgba(16,185,129,0.2);color:#34d399;">${app.source}</span>
                <span style="font-size:11.5px;color:var(--text-muted);">★ ${app.rating} (${app.downloads} indirme)</span>
              </div>
            </div>
          </div>

          <div style="display:flex;flex-direction:column;gap:8px;align-items:flex-end;">
            <div style="display:flex;gap:8px;">
              <button class="store-action-btn ${isInstalled ? 'secondary' : ''}" style="padding:8px 24px;font-size:13px;" onclick="linOS.handleStoreAction('${app.id}')">
                ${isInstalled ? '🚀 Uygulamayı Başlat' : '📥 Yükle (' + app.size + ')'}
              </button>
              ${isInstalled ? `<button class="store-action-btn danger" style="padding:8px 14px;" onclick="linOS.uninstallStoreApp('${app.id}')">Kaldır</button>` : ''}
            </div>
            <span style="font-size:11px;color:var(--text-muted);">Sürüm: ${app.version}</span>
          </div>
        </div>

        <div class="store-section-title">Ekran Görüntüleri & Önizleme</div>
        <div class="store-detail-preview">
          <div class="store-preview-box">
            <span style="font-size:32px;">🖼️</span>
            <span>${app.name} Ana Çalışma Ekranı</span>
          </div>
          <div class="store-preview-box">
            <span style="font-size:32px;">🎛️</span>
            <span>Kullanıcı Arayüzü & Araç Çubuğu</span>
          </div>
        </div>

        <div class="store-section-title" style="margin-top:8px;">Uygulama Hakkında</div>
        <div class="settings-card" style="line-height:1.6;font-size:12.5px;color:var(--text-secondary);">
          <p style="color:var(--text-main);font-weight:500;">${app.desc}</p>
          <p style="margin-top:8px;">${app.details}</p>
        </div>

        <div class="store-section-title" style="margin-top:8px;">Teknik Bilgiler</div>
        <div class="settings-card" style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;text-align:center;">
          <div style="padding:8px;background:rgba(255,255,255,0.02);border-radius:4px;">
            <div style="font-size:10.5px;color:var(--text-muted);">SÜRÜM</div>
            <div style="font-size:12px;font-weight:600;margin-top:2px;">${app.version}</div>
          </div>
          <div style="padding:8px;background:rgba(255,255,255,0.02);border-radius:4px;">
            <div style="font-size:10.5px;color:var(--text-muted);">İNDİRME BOYUTU</div>
            <div style="font-size:12px;font-weight:600;margin-top:2px;">${app.size}</div>
          </div>
          <div style="padding:8px;background:rgba(255,255,255,0.02);border-radius:4px;">
            <div style="font-size:10.5px;color:var(--text-muted);">LİSANS</div>
            <div style="font-size:12px;font-weight:600;margin-top:2px;">Açık Kaynak (GPL/MIT)</div>
          </div>
          <div style="padding:8px;background:rgba(255,255,255,0.02);border-radius:4px;">
            <div style="font-size:10.5px;color:var(--text-muted);">PAKET DAĞITIMI</div>
            <div style="font-size:12px;font-weight:600;margin-top:2px;">${app.source}</div>
          </div>
        </div>
      </div>
    `;
  }

  closeStoreAppDetail() {
    this.currentStoreAppId = null;
    this.renderStoreAppContent();
  }

  handleStoreAction(appId, event) {
    if (event) event.stopPropagation();
    if (this.installedStoreApps.has(appId)) {
      this.launchStoreApp(appId);
    } else {
      this.installStoreApp(appId);
    }
  }

  installStoreApp(appId) {
    const app = this.storeCatalog.find(a => a.id === appId);
    if (!app) return;

    this.showToast('Yükleniyor...', `${app.name} indiriliyor ve kuruluyor`, '📥');

    // Simulate install progress
    setTimeout(() => {
      this.installedStoreApps.add(appId);
      try {
        localStorage.setItem('linos_installed_store_apps', JSON.stringify(Array.from(this.installedStoreApps)));
      } catch (e) { }

      // Add to main launcher apps if not exists
      if (!this.apps.some(a => a.id === app.id)) {
        this.apps.push({
          id: app.id,
          name: app.name,
          icon: app.icon,
          category: app.category,
          desc: app.desc
        });
      }

      const badge = document.getElementById('store-installed-count');
      if (badge) badge.textContent = this.installedStoreApps.size;

      this.showToast('Yükleme Tamamlandı', `${app.name} başarıyla kuruldu ve başlatılmaya hazır!`, '✅');
      this.renderStoreAppContent();
      this.renderLauncherApps();
    }, 900);
  }

  uninstallStoreApp(appId, event) {
    if (event) event.stopPropagation();
    const app = this.storeCatalog.find(a => a.id === appId);
    if (!app) return;

    this.installedStoreApps.delete(appId);
    try {
      localStorage.setItem('linos_installed_store_apps', JSON.stringify(Array.from(this.installedStoreApps)));
    } catch (e) { }

    const badge = document.getElementById('store-installed-count');
    if (badge) badge.textContent = this.installedStoreApps.size;

    this.showToast('Kaldırıldı', `${app.name} sistemden kaldırıldı`, '🗑️');
    this.renderStoreAppContent();
  }

  launchStoreApp(appId) {
    const app = this.storeCatalog.find(a => a.id === appId);
    if (!app) return;

    if (appId === 'firefox') {
      this.openApp('browser');
    } else {
      this.showToast('Uygulama Başlatılıyor', `${app.name} açılıyor...`, app.icon);
    }
  }

  updateAllStoreApps() {
    const progressBox = document.getElementById('store-update-progress-box');
    const progressBar = document.getElementById('store-update-progress-bar');
    const statusTxt = document.getElementById('store-update-status-txt');
    const pctTxt = document.getElementById('store-update-pct-txt');
    const updateBtn = document.getElementById('btn-update-all');

    if (progressBox) progressBox.style.display = 'flex';
    if (updateBtn) updateBtn.disabled = true;

    let progress = 0;
    const interval = setInterval(() => {
      progress += 10;
      if (progressBar) progressBar.style.width = `${progress}%`;
      if (pctTxt) pctTxt.textContent = `%${progress}`;

      if (progress === 40 && statusTxt) {
        statusTxt.textContent = 'Linux Kernel 6.18.35 yapılandırılıyor...';
      } else if (progress === 80 && statusTxt) {
        statusTxt.textContent = 'PipeWire ve Mesa sürücüleri güncelleniyor...';
      }

      if (progress >= 100) {
        clearInterval(interval);
        this.pendingUpdates = [];
        const badge = document.getElementById('store-updates-count');
        if (badge) {
          badge.textContent = '0';
          badge.style.background = '#10b981';
        }
        this.showToast('Sistem Güncel', 'Tüm güncellemeler başarıyla yüklendi!', '🚀');
        setTimeout(() => {
          this.renderStoreAppContent();
        }, 500);
      }
    }, 200);
  }

  renderStoreSearchResults(query) {
    const content = document.getElementById('store-main-content');
    if (!content) return;

    const q = query.toLowerCase();
    const results = this.storeCatalog.filter(app =>
      app.name.toLowerCase().includes(q) ||
      app.desc.toLowerCase().includes(q) ||
      app.category.toLowerCase().includes(q) ||
      app.source.toLowerCase().includes(q)
    );

    content.innerHTML = `
      <div class="store-section-title">Arama Sonuçları: "${query}" (${results.length} uygulama)</div>
      <div class="store-apps-grid" id="store-search-grid" style="margin-top:6px;"></div>
    `;

    const grid = content.querySelector('#store-search-grid');
    if (results.length === 0) {
      grid.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:40px;color:var(--text-muted);">Aramanızla eşleşen bir uygulama bulunamadı.</div>';
      return;
    }

    results.forEach(app => {
      grid.appendChild(this.createStoreAppCardElement(app));
    });
  }

  // =========================================================================
  // Settings App (Categorized: Panel Davranışı | Alt Panel | Üst Panel)
  // =========================================================================
  renderSettings(container) {
    container.innerHTML = `
      <div class="settings-layout">
        <div class="settings-sidebar">
          <div class="settings-search-container">
            <input type="text" class="settings-search-input" id="settings-search-input" placeholder="🔍 Ayarlarda ara..." value="${this.settingsSearchQuery}" />
          </div>
          <div class="settings-nav-item active" data-tab="home">🏠 Giriş</div>
          <div class="settings-nav-item" data-tab="appearance">🎨 Görünüm & Tema</div>
          <div class="settings-nav-item" data-tab="desktop">🎛️ Masaüstü & Panel</div>
          <div class="settings-nav-item" data-tab="display">🖥️ Ekran & Çözünürlük</div>
          <div class="settings-nav-item" data-tab="sound">🔊 Ses & PipeWire</div>
          <div class="settings-nav-item" data-tab="network">📶 Ağ Durumu</div>
          <div class="settings-nav-item" data-tab="about">ℹ️ LinOS Hakkında</div>
        </div>
        <div class="settings-content" id="settings-tab-content">
          <!-- Rendered dynamically -->
        </div>
      </div>
    `;

    const searchInput = container.querySelector('#settings-search-input');
    const tabs = container.querySelectorAll('.settings-nav-item');

    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        tabs.forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        this.currentSettingsTab = tab.dataset.tab;
        if (searchInput) searchInput.value = '';
        this.settingsSearchQuery = '';
        this.renderSettingsTab(this.currentSettingsTab);
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        this.settingsSearchQuery = e.target.value.trim();
        if (this.settingsSearchQuery) {
          tabs.forEach(t => t.classList.remove('active'));
          this.renderSettingsSearchResults(this.settingsSearchQuery);
        } else {
          this.selectSettingsTab(this.currentSettingsTab || 'home');
        }
      });
    }

    this.renderSettingsTab(this.currentSettingsTab || 'home');
  }

  selectSettingsTab(tabKey) {
    this.currentSettingsTab = tabKey;
    const tabs = document.querySelectorAll('.settings-nav-item');
    tabs.forEach(t => {
      t.classList.toggle('active', t.dataset.tab === tabKey);
    });
    this.renderSettingsTab(tabKey);
  }

  renderSettingsTab(tab) {
    const content = document.getElementById('settings-tab-content');
    if (!content) return;

    if (tab === 'home') {
      content.innerHTML = `
        <div class="home-banner-card">
          <div style="display:flex;align-items:center;gap:14px;">
            <div style="font-size:36px;">🚀</div>
            <div>
              <div style="font-size:18px;font-weight:700;">LinOS Kontrol Merkezi</div>
              <div style="font-size:12px;opacity:0.9;">Debian 12 tabanlı modern masaüstü yapılandırması</div>
            </div>
          </div>
          <div style="text-align:right;">
            <div style="font-size:13px;font-weight:600;">Onur-PC</div>
            <div style="font-size:11px;opacity:0.85;">Kernel 6.18.33</div>
          </div>
        </div>

        <div class="settings-section-title" style="margin-top:14px;">Ayar Kategorileri</div>
        <div class="home-grid-nav">
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('appearance')">
            <div class="home-nav-icon">🎨</div>
            <div>
              <div class="home-nav-title">Görünüm & Tema</div>
              <div class="home-nav-desc">Duvar kağıdı, karanlık/aydınlık mod, blur efekti</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('desktop')">
            <div class="home-nav-icon">🎛️</div>
            <div>
              <div class="home-nav-title">Masaüstü & Panel</div>
              <div class="home-nav-desc">Panel davranışı, alt panel ve üst panel ayarları</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('display')">
            <div class="home-nav-icon">🖥️</div>
            <div>
              <div class="home-nav-title">Ekran & Çözünürlük</div>
              <div class="home-nav-desc">Çözünürlük, yenileme hızı ve ölçekleme</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('sound')">
            <div class="home-nav-icon">🔊</div>
            <div>
              <div class="home-nav-title">Ses & PipeWire</div>
              <div class="home-nav-desc">Hoparlör, mikrofon ve ses cihazları</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('network')">
            <div class="home-nav-icon">📶</div>
            <div>
              <div class="home-nav-title">Ağ Durumu</div>
              <div class="home-nav-desc">Wi-Fi, Ethernet, IP ve ağ adaptörü</div>
            </div>
          </div>
          <div class="home-nav-card" onclick="linOS.selectSettingsTab('about')">
            <div class="home-nav-icon">ℹ️</div>
            <div>
              <div class="home-nav-title">LinOS Hakkında</div>
              <div class="home-nav-desc">Sistem bilgileri, sürüm ve lisans</div>
            </div>
          </div>
        </div>
      `;
    } else if (tab === 'appearance') {
      content.innerHTML = `
        <div class="settings-section-title">Tema Modu</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-theme">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Karanlık / Aydınlık Mod</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Siyah/koyu veya beyaz/açık renk teması</div>
            </div>
            <div class="settings-toggle-switch ${this.state.darkMode ? 'active' : ''}" id="setting-toggle-theme">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <div class="settings-section-title" style="margin-top:12px;">Görsel Efektler</div>
        <div class="settings-card">
          <div class="settings-row" id="row-toggle-blur">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Şeffaflık ve Bulanıklık (Blur Efekti)</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Pencere ve panellerde arka plan bulanıklaştırması</div>
            </div>
            <div class="settings-toggle-switch ${this.state.blurEnabled ? 'active' : ''}" id="setting-toggle-blur">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <div class="settings-section-title" style="margin-top:12px;">Masaüstü Duvar Kağıdı</div>
        <div class="wallpaper-grid" id="wallpaper-picker-grid"></div>
      `;

      content.querySelector('#row-toggle-theme')?.addEventListener('click', () => {
        this.toggleTheme();
        this.renderSettingsTab('appearance');
      });

      content.querySelector('#row-toggle-blur')?.addEventListener('click', () => {
        this.setBlurEnabled(!this.state.blurEnabled);
        this.renderSettingsTab('appearance');
      });

      this.renderWallpaperSettings();
    } else if (tab === 'desktop') {
      content.innerHTML = `
        <!-- BÖLÜM 1: Panel Davranışı -->
        <div class="settings-section-title">Panel Davranışı</div>
        <div class="panel-mode-picker">
          <div class="mode-option-card ${this.state.panelMode === 'bottom' ? 'selected' : ''}" id="mode-card-bottom">
            <div class="mode-option-title">
              <span>Alt Çubuk (Tek Panel)</span>
              <span>${this.state.panelMode === 'bottom' ? '✓' : ''}</span>
            </div>
            <div class="mode-option-desc">
              LinOS menü butonu solda, açık uygulamalar ortada, saat ve durum sağda yer alır.
            </div>
          </div>

          <div class="mode-option-card ${this.state.panelMode === 'double' ? 'selected' : ''}" id="mode-card-double">
            <div class="mode-option-title">
              <span>Alt ve Üst Çubuk (Çift Panel)</span>
              <span>${this.state.panelMode === 'double' ? '✓' : ''}</span>
            </div>
            <div class="mode-option-desc">
              Üstte saat ve durum paneli, altta bağımsız uygulama dockbar'ı yer alır.
            </div>
          </div>
        </div>

        <!-- BÖLÜM 2: Alt Panel -->
        <div class="settings-section-title" style="margin-top:16px;">Alt Panel</div>
        
        <div class="settings-card">
          <div class="settings-row" style="cursor:default;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Alt Çubuk Boyutu</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Alt çubuğun ekran sonuna kadar veya içerik kadar geniş olması</div>
            </div>
            <div class="settings-btn-group">
              <button class="settings-select-btn ${this.state.dockWidth === 'full' ? 'active' : ''}" id="btn-dock-full">Tam Genişlik</button>
              <button class="settings-select-btn ${this.state.dockWidth === 'fit' ? 'active' : ''}" id="btn-dock-fit">İçerik</button>
            </div>
          </div>
        </div>

        <div class="settings-card" style="margin-top:8px;">
          <div class="settings-row" id="row-toggle-dock-floating">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Yüzen Alt Panel</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Devre dışı bırakıldığında alt panel ekranın alt ve yan kenarlarına yapışır</div>
            </div>
            <div class="settings-toggle-switch ${this.state.dockFloating ? 'active' : ''}" id="setting-toggle-dock-floating">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>

        <div class="settings-card" style="margin-top:8px; ${this.state.dockWidth !== 'full' ? 'opacity: 0.5;' : ''}">
          <div class="settings-row" style="cursor:default;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Kısayol Konumları</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Alt panel tam genişlikteyken ortadaki kısayolların konumu</div>
            </div>
            <div class="settings-btn-group">
              <button class="settings-select-btn ${this.state.appAlign === 'left' ? 'active' : ''}" id="btn-align-left" ${this.state.dockWidth !== 'full' ? 'disabled' : ''}>Sol</button>
              <button class="settings-select-btn ${this.state.appAlign === 'center' ? 'active' : ''}" id="btn-align-center" ${this.state.dockWidth !== 'full' ? 'disabled' : ''}>Orta</button>
              <button class="settings-select-btn ${this.state.appAlign === 'right' ? 'active' : ''}" id="btn-align-right" ${this.state.dockWidth !== 'full' ? 'disabled' : ''}>Sağ</button>
            </div>
          </div>
        </div>

        <div class="settings-card" style="margin-top:8px; ${this.state.dockWidth !== 'fit' ? 'opacity: 0.5;' : ''}">
          <div class="settings-row" style="cursor:default;">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Alt Panel Konumu</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Alt panel içerik genişliğindeyken panelin ekran üzerindeki yeri</div>
            </div>
            <div class="settings-btn-group">
              <button class="settings-select-btn ${this.state.panelPos === 'left' ? 'active' : ''}" id="btn-pos-left" ${this.state.dockWidth !== 'fit' ? 'disabled' : ''}>Sol</button>
              <button class="settings-select-btn ${this.state.panelPos === 'center' ? 'active' : ''}" id="btn-pos-center" ${this.state.dockWidth !== 'fit' ? 'disabled' : ''}>Orta</button>
              <button class="settings-select-btn ${this.state.panelPos === 'right' ? 'active' : ''}" id="btn-pos-right" ${this.state.dockWidth !== 'fit' ? 'disabled' : ''}>Sağ</button>
            </div>
          </div>
        </div>

        <!-- BÖLÜM 3: Üst Panel -->
        <div class="settings-section-title" style="margin-top:16px;">Üst Panel</div>
        <div class="settings-card" style="${this.state.panelMode !== 'double' ? 'opacity: 0.6;' : ''}">
          <div class="settings-row" id="row-toggle-top-floating">
            <div>
              <div style="font-weight:600;color:var(--text-main);">Yüzen Üst Panel</div>
              <div style="font-size:11.5px;color:var(--text-secondary);">Devre dışı bırakıldığında üst panel ekranın üst ve yan kenarlarına tam yapışır</div>
            </div>
            <div class="settings-toggle-switch ${this.state.topFloating ? 'active' : ''}" id="setting-toggle-top-floating">
              <div class="settings-toggle-thumb"></div>
            </div>
          </div>
        </div>
      `;

      content.querySelector('#mode-card-bottom')?.addEventListener('click', () => {
        this.setPanelMode('bottom');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#mode-card-double')?.addEventListener('click', () => {
        this.setPanelMode('double');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-dock-full')?.addEventListener('click', () => {
        this.setDockWidth('full');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-dock-fit')?.addEventListener('click', () => {
        this.setDockWidth('fit');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#row-toggle-dock-floating')?.addEventListener('click', () => {
        this.setDockFloating(!this.state.dockFloating);
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#row-toggle-top-floating')?.addEventListener('click', () => {
        this.setTopFloating(!this.state.topFloating);
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-align-left')?.addEventListener('click', () => {
        this.setAppAlign('left');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-align-center')?.addEventListener('click', () => {
        this.setAppAlign('center');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-align-right')?.addEventListener('click', () => {
        this.setAppAlign('right');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-pos-left')?.addEventListener('click', () => {
        this.setPanelPos('left');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-pos-center')?.addEventListener('click', () => {
        this.setPanelPos('center');
        this.renderSettingsTab('desktop');
      });

      content.querySelector('#btn-pos-right')?.addEventListener('click', () => {
        this.setPanelPos('right');
        this.renderSettingsTab('desktop');
      });
    } else if (tab === 'display') {
      content.innerHTML = `
        <div class="settings-section-title">Ekran Yapılandırması</div>
        <div class="settings-card">
          <div><b>Ekran Çıkışı:</b> Wayland eDP-1 (1920x1080 @ 144Hz)</div>
          <div><b>Ölçekleme:</b> %100 Standard</div>
          <div><b>Pencere Boyutlandırma:</b> 4 köşe ve 4 kenardan serbestçe boyutlandırılabilir</div>
        </div>
      `;
    } else if (tab === 'sound') {
      content.innerHTML = `
        <div class="settings-section-title">Ses Motoru (PipeWire / WirePlumber)</div>
        <div class="settings-card">
          <div><b>Varsayılan Çıkış:</b> Realtek ALC294 High Definition Audio</div>
          <div><b>Örnekleme:</b> 48000 Hz / 24-bit PCM</div>
        </div>
      `;
    } else if (tab === 'network') {
      content.innerHTML = `
        <div class="settings-section-title">Ağ Bilgisi</div>
        <div class="settings-card">
          <div><b>Bağlantı:</b> ${this.state.wifiSsid} (Wi-Fi 6)</div>
          <div><b>IPv4:</b> 192.168.1.105</div>
        </div>
      `;
    } else if (tab === 'about') {
      content.innerHTML = `
        <div class="settings-section-title">LinOS Linux Hakkında</div>
        <div class="settings-card">
          <div style="font-size:15px;font-weight:bold;color:var(--accent-primary);">LinOS Linux 1.0 LTS</div>
          <div><b>Taban:</b> Debian 12 (Bookworm) / Debian 13 (Trixie)</div>
          <div><b>Masaüstü:</b> LinOS Custom Shell (Wayland/Qt/Web)</div>
          <div><b>Mağaza:</b> LinOS Software Center (APT + Flatpak)</div>
          <div><b>Tasarım:</b> Monochrome Pure Dark/Light + Modular Dockbar + Context Menu</div>
        </div>
      `;
    }
  }

  renderSettingsSearchResults(query) {
    const content = document.getElementById('settings-tab-content');
    if (!content) return;

    const q = query.toLowerCase();
    const searchableItems = [
      { tab: 'appearance', title: 'Karanlık / Aydınlık Mod', desc: 'Siyah veya beyaz renk teması seçimi' },
      { tab: 'appearance', title: 'Şeffaflık ve Bulanıklık (Blur)', desc: 'Pencere ve panellerde cam/blur efekti' },
      { tab: 'appearance', title: 'Duvar Kağıdı Seçimi', desc: 'Masaüstü arka plan resmini değiştirme' },
      { tab: 'desktop', title: 'Panel Modu (Panel Davranışı)', desc: 'Tek alt çubuk veya üst/alt çift çubuk seçimi' },
      { tab: 'desktop', title: 'Alt Çubuk Boyutu', desc: 'Alt panel genişlik boyutu ayarı' },
      { tab: 'desktop', title: 'Yüzen Alt Panel', desc: 'Alt panelin kenarlara yapışık veya yüzen olması' },
      { tab: 'desktop', title: 'Yüzen Üst Panel', desc: 'Üst panelin kenarlara yapışık veya yüzen olması' },
      { tab: 'desktop', title: 'Kısayol Konumları', desc: 'Uygulama simgelerinin sol/orta/sağ hizalaması' },
      { tab: 'desktop', title: 'Alt Panel Konumu', desc: 'İçerik modunda panelin sol/orta/sağ konumu' },
      { tab: 'display', title: 'Ekran Çözünürlüğü ve Ölçekleme', desc: '1920x1080 144Hz Wayland ekran ayarları' },
      { tab: 'sound', title: 'Ses Cihazı ve PipeWire', desc: 'Hoparlör, mikrofon ve ses seviyesi' },
      { tab: 'network', title: 'Wi-Fi ve Ağ Bağlantısı', desc: 'Kablosuz ağlar, IP adresi ve bağlantı durumu' },
      { tab: 'about', title: 'Sistem Bilgileri ve Sürüm', desc: 'LinOS Linux 1.0 Debian sürüm detayları' }
    ];

    const results = searchableItems.filter(item =>
      item.title.toLowerCase().includes(q) || item.desc.toLowerCase().includes(q)
    );

    content.innerHTML = `
      <div class="settings-section-title">Arama Sonuçları: "${query}"</div>
    `;

    if (results.length === 0) {
      content.innerHTML += `
        <div style="padding:30px;text-align:center;color:var(--text-muted);">
          Aramanızla eşleşen bir ayar bulunamadı.
        </div>
      `;
      return;
    }

    results.forEach(res => {
      const card = document.createElement('div');
      card.className = 'settings-card';
      card.style.cursor = 'pointer';
      card.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;">
          <div>
            <div style="font-weight:600;color:var(--text-main);">${res.title}</div>
            <div style="font-size:11.5px;color:var(--text-secondary);">${res.desc}</div>
          </div>
          <span style="font-size:12px;color:var(--accent-primary);font-weight:600;">Git ➔</span>
        </div>
      `;
      card.addEventListener('click', () => {
        const searchInput = document.getElementById('settings-search-input');
        if (searchInput) searchInput.value = '';
        this.settingsSearchQuery = '';
        this.selectSettingsTab(res.tab);
      });
      content.appendChild(card);
    });
  }

  renderWallpaperSettings() {
    const grid = document.getElementById('wallpaper-picker-grid');
    if (!grid) return;
    grid.innerHTML = '';

    this.wallpapers.forEach(wp => {
      const thumb = document.createElement('div');
      thumb.className = `wallpaper-thumb ${wp === this.currentWallpaper ? 'selected' : ''}`;
      thumb.innerHTML = `<img src="${this.getWallpaperUrl(wp)}" alt="${wp}" />`;
      thumb.addEventListener('click', () => {
        this.setWallpaper(wp);
      });
      grid.appendChild(thumb);
    });
  }

  renderTerminal(container) {
    container.innerHTML = `
      <div class="terminal-view">
        <div class="term-line" style="color:var(--accent-primary);font-weight:bold;">
          LinOS Linux 1.0 (Debian Tabanlı) - Kernel 6.18.33-linos
        </div>
        <div class="term-line" style="color:var(--text-secondary);">
          Kullanılabilir komutlar için 'help', 'neofetch' veya 'store' yazabilirsiniz.
        </div>
        <div id="term-history" style="display:flex;flex-direction:column;gap:4px;"></div>
        <div class="term-input-row">
          <span class="term-prompt">user@linos:~$</span>
          <input type="text" class="term-input" id="term-cmd-input" autofocus spellcheck="false" autocomplete="off" />
        </div>
      </div>
    `;

    const input = container.querySelector('#term-cmd-input');
    const history = container.querySelector('#term-history');

    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const cmd = input.value.trim();
        input.value = '';
        if (!cmd) return;

        const cmdLine = document.createElement('div');
        cmdLine.className = 'term-line';
        cmdLine.innerHTML = `<span class="term-prompt">user@linos:~$</span> ${cmd}`;
        history.appendChild(cmdLine);

        const resLine = document.createElement('div');
        resLine.className = 'term-line';

        if (cmd === 'clear') {
          history.innerHTML = '';
          return;
        } else if (cmd === 'help') {
          resLine.innerHTML = `
            Komutlar:<br>
            • <b>store</b> : LinOS Mağaza uygulamasını açar<br>
            • <b>neofetch</b> : Sistem bilgileri ve LinOS logo banneri<br>
            • <b>uname -a</b> : Linux Kernel bilgisi<br>
            • <b>apt update</b> : Paket listesini yeniler<br>
            • <b>ls</b> : Dizin içeriği<br>
            • <b>cat /etc/os-release</b> : Dağıtım ayrıntıları<br>
            • <b>clear</b> : Ekranı temizler
          `;
        } else if (cmd === 'store') {
          this.openApp('store');
          resLine.textContent = "LinOS Mağaza açılıyor...";
        } else if (cmd === 'apt update') {
          resLine.innerHTML = "Hit:1 http://deb.debian.org/debian bookworm InRelease<br>Get:2 http://security.debian.org/debian-security bookworm-security InRelease<br>Fetched 280 kB in 1s. All packages are up to date.";
        } else if (cmd === 'neofetch') {
          resLine.innerHTML = `
<pre style="color:var(--accent-primary);line-height:1.2;font-family:inherit;">
       /\\         <b>user</b>@<b>linos</b>
      /  \\        ----------
     /\\   \\       <b>OS:</b> LinOS Linux 1.0 (Debian Based)
    /      \\      <b>Host:</b> Custom Modular Desktop
   /   ,,   \\     <b>Kernel:</b> 6.18.33-linos
  /   |  |  -\\    <b>DE:</b> LinOS Custom Shell
 /_-''    ''-_\\   <b>Theme:</b> ${this.state.darkMode ? 'Pure Dark' : 'Pure Light'}
                  <b>Panel Mode:</b> ${this.state.panelMode === 'bottom' ? 'Alt Çubuk' : 'Alt ve Üst Çubuk'}
                  <b>Store Apps:</b> ${this.installedStoreApps.size} Installed
                  <b>Wallpaper:</b> ${this.currentWallpaper}
                  <b>Memory:</b> 1840MiB / 16384MiB
</pre>
          `;
        } else if (cmd === 'uname -a') {
          resLine.textContent = 'Linux linos 6.18.33-linos #1 SMP PREEMPT_DYNAMIC Debian x86_64 GNU/Linux';
        } else if (cmd === 'ls') {
          resLine.innerHTML = '<span style="color:#38bdf8;">Belgeler  İndirilenler  Masaüstü  Müzik  Resimler  Videolar  wallpapers</span>';
        } else if (cmd === 'cat /etc/os-release') {
          resLine.innerHTML = 'NAME="LinOS Linux"<br>VERSION="1.0 (Bookworm Base)"<br>ID=linos<br>ID_LIKE=debian<br>PRETTY_NAME="LinOS Linux 1.0 (Debian Based)"';
        } else {
          resLine.innerHTML = `<span style="color:var(--color-danger);">Komut bulunamadı: ${cmd}</span>. 'help' yazabilirsiniz.`;
        }

        history.appendChild(resLine);
        container.scrollTop = container.scrollHeight;
      }
    });
  }

  renderFiles(container) {
    container.innerHTML = `
      <div style="display:flex;height:100%;background:var(--surface-solid);">
        <div style="width:150px;background:rgba(0,0,0,0.12);border-right:1px solid var(--surface-border);padding:10px;display:flex;flex-direction:column;gap:4px;">
          <div style="color:var(--accent-primary);font-weight:600;font-size:11px;">FAVORİLER</div>
          <div style="padding:5px 8px;border-radius:var(--radius-sm);background:rgba(255,255,255,0.06);cursor:pointer;">🏠 Ana Dizin</div>
          <div style="padding:5px 8px;border-radius:var(--radius-sm);cursor:pointer;">📁 Masaüstü</div>
          <div style="padding:5px 8px;border-radius:var(--radius-sm);cursor:pointer;">📄 Belgeler</div>
          <div style="padding:5px 8px;border-radius:var(--radius-sm);cursor:pointer;">📥 İndirilenler</div>
        </div>
        <div style="flex:1;padding:14px;display:grid;grid-template-columns:repeat(auto-fill, minmax(80px, 1fr));gap:10px;align-content:start;">
          <div style="display:flex;flex-direction:column;align-items:center;gap:4px;padding:8px;border-radius:var(--radius-sm);cursor:pointer;background:rgba(255,255,255,0.02);">
            <span style="font-size:28px;">📁</span>
            <span style="font-size:11px;">wallpapers</span>
          </div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:4px;padding:8px;border-radius:var(--radius-sm);cursor:pointer;background:rgba(255,255,255,0.02);">
            <span style="font-size:28px;">📁</span>
            <span style="font-size:11px;">Projeler</span>
          </div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:4px;padding:8px;border-radius:var(--radius-sm);cursor:pointer;background:rgba(255,255,255,0.02);">
            <span style="font-size:28px;">📄</span>
            <span style="font-size:11px;">notlar.txt</span>
          </div>
        </div>
      </div>
    `;
  }

  renderSysMon(container) {
    container.innerHTML = `
      <div style="padding:14px;height:100%;overflow-y:auto;display:flex;flex-direction:column;gap:12px;background:var(--surface-solid);">
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;">
          <div class="settings-card">
            <div style="font-size:10px;color:var(--text-muted);">CPU</div>
            <div style="font-size:18px;font-weight:bold;color:var(--color-success);">%12</div>
          </div>
          <div class="settings-card">
            <div style="font-size:10px;color:var(--text-muted);">RAM</div>
            <div style="font-size:18px;font-weight:bold;color:var(--accent-primary);">1.8 / 16 GB</div>
          </div>
          <div class="settings-card">
            <div style="font-size:10px;color:var(--text-muted);">NVMe DEPOLAMA</div>
            <div style="font-size:18px;font-weight:bold;color:var(--color-warning);">45 / 512 GB</div>
          </div>
        </div>

        <div style="font-size:12px;font-weight:600;color:var(--text-main);">Süreçler</div>
        <table style="width:100%;border-collapse:collapse;font-size:11.5px;text-align:left;">
          <thead>
            <tr style="border-bottom:1px solid var(--surface-border);color:var(--text-muted);">
              <th style="padding:4px;">PID</th>
              <th style="padding:4px;">Uygulama</th>
              <th style="padding:4px;">CPU</th>
              <th style="padding:4px;">RAM</th>
            </tr>
          </thead>
          <tbody>
            <tr style="border-bottom:1px solid var(--surface-border);">
              <td style="padding:4px;">1024</td>
              <td style="padding:4px;font-weight:500;color:var(--accent-primary);">linos-shell</td>
              <td style="padding:4px;">1.1%</td>
              <td style="padding:4px;">78 MB</td>
            </tr>
            <tr style="border-bottom:1px solid var(--surface-border);">
              <td style="padding:4px;">950</td>
              <td style="padding:4px;">wayland-compositor</td>
              <td style="padding:4px;">0.6%</td>
              <td style="padding:4px;">40 MB</td>
            </tr>
          </tbody>
        </table>
      </div>
    `;
  }

  // =========================================================================
  // Session & Lock Screen Dialog
  // =========================================================================
  setupSessionDialog() {
    const dialog = document.getElementById('session-dialog');
    const openBtn = document.getElementById('btn-power-dialog');
    const cancelBtn = document.getElementById('btn-dialog-cancel');
    const unlockInput = document.getElementById('session-unlock-input');

    if (openBtn && dialog) {
      openBtn.addEventListener('click', () => {
        dialog.classList.add('open');
        this.updateWallpaperBlur();
        if (unlockInput) unlockInput.focus();
      });
    }

    if (cancelBtn && dialog) {
      cancelBtn.addEventListener('click', () => {
        dialog.classList.remove('open');
        this.updateWallpaperBlur();
      });
    }

    if (unlockInput) {
      unlockInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          dialog.classList.remove('open');
          this.updateWallpaperBlur();
          this.showToast('LinOS Oturumu', 'Kilit açıldı', '🔓');
        }
      });
    }

    document.getElementById('action-shutdown')?.addEventListener('click', () => {
      alert("LinOS Kapatılıyor...");
    });
    document.getElementById('action-reboot')?.addEventListener('click', () => {
      alert("LinOS Yeniden Başlatılıyor...");
    });
    document.getElementById('action-suspend')?.addEventListener('click', () => {
      dialog.classList.remove('open');
      this.updateWallpaperBlur();
      this.showToast("Güç", "Sistem Askıya Alındı", "💤");
    });
  }

  // =========================================================================
  // Delete Shortcut Confirmation Dialog & DEL Keyboard Shortcut
  // =========================================================================
  setupDeleteConfirmDialog() {
    const dialog = document.getElementById('delete-confirm-dialog');
    const btnCancel = document.getElementById('btn-delete-cancel');
    const btnConfirm = document.getElementById('btn-delete-confirm');

    if (btnCancel) {
      btnCancel.addEventListener('click', () => {
        this.hideDeleteConfirmModal();
      });
    }

    if (btnConfirm) {
      btnConfirm.addEventListener('click', () => {
        this.confirmDeleteShortcuts();
      });
    }

    if (dialog) {
      dialog.addEventListener('click', (e) => {
        if (e.target === dialog) {
          this.hideDeleteConfirmModal();
        }
      });
    }

    // Global keydown handler
    document.addEventListener('keydown', (e) => {
      // If delete confirm modal is open
      if (dialog && dialog.classList.contains('open')) {
        if (e.key === 'Escape') {
          e.preventDefault();
          this.hideDeleteConfirmModal();
          return;
        }
        if (e.key === 'Enter') {
          e.preventDefault();
          this.confirmDeleteShortcuts();
          return;
        }
      }

      // If typing in input, textarea or contentEditable, ignore DEL for desktop shortcuts
      const activeEl = document.activeElement;
      const tag = activeEl ? activeEl.tagName.toLowerCase() : '';
      if (tag === 'input' || tag === 'textarea' || activeEl?.isContentEditable) {
        return;
      }

      // If session dialog is open, ignore
      const sessionDialog = document.getElementById('session-dialog');
      if (sessionDialog && sessionDialog.classList.contains('open')) {
        return;
      }

      // DEL / Delete key handler
      if (e.key === 'Delete' || e.key === 'Del') {
        const selectedEls = Array.from(document.querySelectorAll('.desktop-shortcut-item.selected'));
        if (selectedEls.length > 0) {
          e.preventDefault();
          const selectedScIds = selectedEls.map(el => el.dataset.shortcutId || el.dataset.appId).filter(Boolean);
          this.showDeleteConfirmModal(selectedScIds);
        }
      }
    });
  }

  showDeleteConfirmModal(shortcutIds) {
    if (!shortcutIds || shortcutIds.length === 0) return;
    this.pendingDeleteShortcutIds = shortcutIds;

    const dialog = document.getElementById('delete-confirm-dialog');
    const titleEl = document.getElementById('delete-dialog-title');
    const subTitleEl = document.getElementById('delete-dialog-subtitle');
    const listEl = document.getElementById('delete-dialog-items-list');
    const btnConfirm = document.getElementById('btn-delete-confirm');

    if (!dialog) return;

    const count = shortcutIds.length;
    const firstSc = this.desktopShortcuts.find(s => s.id === shortcutIds[0]);
    const firstApp = firstSc ? this.apps.find(a => a.id === (firstSc.appId || firstSc.id)) : this.apps.find(a => a.id === shortcutIds[0]);
    const firstDisplayName = firstSc?.name || firstApp?.name || shortcutIds[0];

    if (titleEl) {
      titleEl.textContent = count > 1 ? `${count} Kısayolu Sil` : 'Kısayolu Sil';
    }

    if (subTitleEl) {
      if (count === 1) {
        subTitleEl.textContent = `"${firstDisplayName}" kısayolunu masaüstünden kaldırmak istediğinize emin misiniz?`;
      } else {
        subTitleEl.textContent = `Seçili ${count} adet kısayolu masaüstünden kaldırmak istediğinize emin misiniz?`;
      }
    }

    if (btnConfirm) {
      btnConfirm.textContent = count > 1 ? `${count} Kısayolu Sil` : 'Kısayolu Sil';
    }

    if (listEl) {
      listEl.innerHTML = '';
      shortcutIds.forEach(id => {
        const sc = this.desktopShortcuts.find(s => s.id === id);
        const appId = sc ? (sc.appId || sc.id) : id;
        const app = this.apps.find(a => a.id === appId) || { name: sc?.name || id, icon: '📦' };
        const name = sc?.name || app.name;
        const chip = document.createElement('div');
        chip.className = 'confirm-item-chip';
        const iconHtml = app.isSvg ? app.icon : `<span class="chip-icon">${app.icon}</span>`;
        chip.innerHTML = `${iconHtml}<span>${name}</span>`;
        listEl.appendChild(chip);
      });
    }

    dialog.classList.add('open');
  }

  hideDeleteConfirmModal() {
    this.pendingDeleteShortcutIds = null;
    const dialog = document.getElementById('delete-confirm-dialog');
    if (dialog) {
      dialog.classList.remove('open');
    }
  }

  confirmDeleteShortcuts() {
    if (!this.pendingDeleteShortcutIds || this.pendingDeleteShortcutIds.length === 0) {
      this.hideDeleteConfirmModal();
      return;
    }

    const idsToDelete = new Set(this.pendingDeleteShortcutIds);
    const count = idsToDelete.size;
    const firstSc = this.desktopShortcuts.find(s => idsToDelete.has(s.id));
    const firstApp = firstSc ? this.apps.find(a => a.id === (firstSc.appId || firstSc.id)) : null;

    this.desktopShortcuts = this.desktopShortcuts.filter(s => !idsToDelete.has(s.id) && !idsToDelete.has(s.appId));
    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();

    if (count === 1) {
      const appName = firstSc?.name || firstApp?.name || 'Kısayol';
      this.showToast('Kısayol Kaldırıldı', `${appName} masaüstünden silindi`, '🗑️');
    } else {
      this.showToast('Kısayollar Kaldırıldı', `${count} adet kısayol masaüstünden silindi`, '🗑️');
    }

    this.hideDeleteConfirmModal();
  }

  // =========================================================================
  // Global Mouse Drag-to-Scroll Engine (Horizontal & Vertical)
  // =========================================================================
  setupGlobalDragScroll() {
    let activeScrollElement = null;
    let isMouseDown = false;
    let hasDragged = false;
    let startX = 0;
    let startY = 0;
    let startScrollLeft = 0;
    let startScrollTop = 0;
    let canScrollX = false;
    let canScrollY = false;

    const findScrollableAncestor = (target) => {
      let node = target;
      while (node && node !== document.body && node !== document.documentElement) {
        // Skip interactive inputs, buttons, sliders, window header dragging, resize handles, desktop shortcuts
        if (node.tagName === 'INPUT' || node.tagName === 'TEXTAREA' || node.tagName === 'SELECT' || node.isContentEditable) {
          return null;
        }
        if (node.classList && (node.classList.contains('custom-slider') || node.classList.contains('window-header') || node.classList.contains('win-resize-handle') || node.classList.contains('desktop-shortcut-item') || node.id === 'desktop-selection-box')) {
          return null;
        }

        const style = window.getComputedStyle(node);
        const ox = style.overflowX;
        const oy = style.overflowY;

        const hasScrollX = (ox === 'auto' || ox === 'scroll' || ox === 'overlay' || node.classList.contains('confirm-modal-items') || node.classList.contains('store-category-bar')) && (node.scrollWidth > node.clientWidth + 1);
        const hasScrollY = (oy === 'auto' || oy === 'scroll' || oy === 'overlay') && (node.scrollHeight > node.clientHeight + 1);

        if (hasScrollX || hasScrollY) {
          return {
            element: node,
            canScrollX: hasScrollX,
            canScrollY: hasScrollY
          };
        }
        node = node.parentElement;
      }
      return null;
    };

    document.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;

      const found = findScrollableAncestor(e.target);
      if (!found) return;

      activeScrollElement = found.element;
      canScrollX = found.canScrollX;
      canScrollY = found.canScrollY;
      isMouseDown = true;
      hasDragged = false;
      startX = e.clientX;
      startY = e.clientY;
      startScrollLeft = activeScrollElement.scrollLeft;
      startScrollTop = activeScrollElement.scrollTop;
    }, { capture: false });

    document.addEventListener('mousemove', (e) => {
      if (!isMouseDown || !activeScrollElement) return;

      const dx = e.clientX - startX;
      const dy = e.clientY - startY;

      if (!hasDragged && (Math.abs(dx) > 3 || Math.abs(dy) > 3)) {
        hasDragged = true;
        document.body.classList.add('global-drag-scrolling');
        activeScrollElement.classList.add('is-drag-scrolling');
      }

      if (hasDragged) {
        if (canScrollX) {
          activeScrollElement.scrollLeft = startScrollLeft - dx;
        }
        if (canScrollY) {
          activeScrollElement.scrollTop = startScrollTop - dy;
        }
      }
    });

    const handleMouseEnd = () => {
      if (isMouseDown && hasDragged) {
        // Prevent click trigger on children when dragging
        const captureClickOnce = (clickEvt) => {
          clickEvt.stopPropagation();
          clickEvt.preventDefault();
          window.removeEventListener('click', captureClickOnce, true);
        };
        window.addEventListener('click', captureClickOnce, true);
        setTimeout(() => {
          window.removeEventListener('click', captureClickOnce, true);
        }, 60);
      }

      isMouseDown = false;
      hasDragged = false;
      if (activeScrollElement) {
        activeScrollElement.classList.remove('is-drag-scrolling');
        activeScrollElement = null;
      }
      document.body.classList.remove('global-drag-scrolling');
    };

    document.addEventListener('mouseup', handleMouseEnd);
  }
}

// Instantiate LinOS on DOM ready
document.addEventListener('DOMContentLoaded', () => {
  window.linOS = new LinOSShell();
});
