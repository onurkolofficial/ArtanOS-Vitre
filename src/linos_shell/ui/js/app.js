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
      balance: 50,
      outputDevice: 'Realtek ALC294 High Definition Audio',
      inputDevice: 'Dahili Mikrofon Dizisi (Realtek Audio)',
      micVolume: 80,
      micMuted: false,
      systemVolume: 80,
      systemSounds: {
        startup: true,
        notification: true,
        click: true,
        alert: true,
        trash: true,
        device: true
      },
      appVolumes: {
        'browser': { volume: 85, muted: false, isPlaying: true },
        'media': { volume: 90, muted: false, isPlaying: false },
        'terminal': { volume: 60, muted: false, isPlaying: false },
        'store': { volume: 75, muted: false, isPlaying: false },
        'sysmon': { volume: 70, muted: false, isPlaying: false },
        'files': { volume: 70, muted: false, isPlaying: false }
      },
      brightness: 80,
      wifiEnabled: true,
      wifiSsid: "LinOS-Secure-5G",
      ethernetConnected: true,
      vpnEnabled: false,
      vpnName: "LinOS WireGuard (Frankfurt)",
      hotspotEnabled: false,
      hotspotSsid: "LinOS-Hotspot-5G",
      airplaneMode: false,
      bluetoothEnabled: true,
      bluetoothHardware: true,
      bluetoothScanning: false,
      darkMode: true,
      blurEnabled: true,
      shadowsEnabled: true,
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

    // Modular Sub-Application Engines
    this.terminalApp = new LinOSTerminal(this);
    this.storeApp = new LinOSStore(this);
    this.settingsApp = new LinOSSettings(this);
    this.filesApp = new LinOSFiles(this);
    this.sysmonApp = new LinOSSysMon(this);

    // Compatibility references
    this.storeCatalog = this.storeApp.catalog;
    this.installedStoreApps = this.storeApp.installedApps;
    this.pendingUpdates = this.storeApp.pendingUpdates;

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
    this.applyShadows();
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

  applyShadows() {
    document.body.classList.toggle('no-shadows', !this.state.shadowsEnabled);
  }

  setShadowsEnabled(enabled) {
    this.state.shadowsEnabled = enabled;
    this.applyShadows();
    this.showToast('Görsel Efektler', enabled ? 'Pencere & Sistem Gölgeleri Açık' : 'Gölgeler Devre Dışı', '🌑');
  }

  setWifiEnabled(enabled) {
    this.state.wifiEnabled = enabled;
    if (enabled && this.state.airplaneMode) {
      this.state.airplaneMode = false;
    }
    const toggleWifi = document.getElementById('toggle-wifi');
    if (toggleWifi) {
      toggleWifi.classList.toggle('active', enabled);
      const sub = document.getElementById('wifi-sub-text');
      if (sub) sub.textContent = enabled ? this.state.wifiSsid : "Kapalı";
    }
    this.updateStatusPill();
    this.showToast('Wi-Fi', enabled ? `Bağlandı: ${this.state.wifiSsid}` : 'Wi-Fi kapatıldı', '📶');
  }

  setBluetoothEnabled(enabled) {
    this.state.bluetoothEnabled = enabled;
    if (enabled && this.state.airplaneMode) {
      this.state.airplaneMode = false;
    }
    const toggleBt = document.getElementById('toggle-bt');
    if (toggleBt) {
      toggleBt.classList.toggle('active', enabled);
      const sub = document.getElementById('bt-sub-text');
      if (sub) sub.textContent = enabled ? "Açık" : "Kapalı";
    }
    this.showToast('Bluetooth', enabled ? 'Bluetooth Açık' : 'Bluetooth Kapalı', 'ᛒ');
  }

  setAirplaneMode(enabled) {
    this.state.airplaneMode = enabled;
    if (enabled) {
      this.state.wifiEnabled = false;
      this.state.bluetoothEnabled = false;
      const toggleWifi = document.getElementById('toggle-wifi');
      if (toggleWifi) toggleWifi.classList.remove('active');
      const toggleBt = document.getElementById('toggle-bt');
      if (toggleBt) toggleBt.classList.remove('active');
      this.updateStatusPill();
      this.showToast('Uçak Modu', 'Uçak modu açıldı. Tüm kablosuz bağlantılar kapatıldı.', '✈️');
    } else {
      this.state.wifiEnabled = true;
      this.state.bluetoothEnabled = true;
      this.updateStatusPill();
      this.showToast('Uçak Modu', 'Uçak modu kapatıldı. Kablosuz bağlantılar etkin.', '📶');
    }
  }

  setVpnEnabled(enabled) {
    this.state.vpnEnabled = enabled;
    this.showToast('VPN Bağlantısı', enabled ? `Bağlandı: ${this.state.vpnName}` : 'VPN bağlantısı kesildi', '🛡️');
  }

  setHotspotEnabled(enabled) {
    this.state.hotspotEnabled = enabled;
    this.showToast('Mobil Etkin Nokta', enabled ? `Hotspot Aktif: ${this.state.hotspotSsid}` : 'Hotspot kapatıldı', '📡');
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
    if (window.location.protocol === 'file:') {
      return `../../../wallpapers/${filename}`;
    }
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
    this.state.volume = Math.max(0, Math.min(100, val));
    this.state.isMuted = (val === 0);
    this.showOSD('volume', val, `Ses: %${val}`);
    this.updateStatusPill();
    if (this.settingsApp && this.settingsApp.currentTab === 'sound') {
      const slider = document.getElementById('setting-master-volume');
      const valLabel = document.getElementById('setting-master-volume-val');
      if (slider) slider.value = this.state.volume;
      if (valLabel) valLabel.textContent = `%${this.state.volume}`;
    }
  }

  toggleMute() {
    this.state.isMuted = !this.state.isMuted;
    this.showOSD('volume', this.state.isMuted ? 0 : this.state.volume, this.state.isMuted ? 'Sessiz' : `Ses: %${this.state.volume}`);
    this.updateStatusPill();
  }

  setSystemVolume(val) {
    this.state.systemVolume = Math.max(0, Math.min(100, val));
    if (this.settingsApp && this.settingsApp.currentTab === 'sound') {
      const slider = document.getElementById('setting-system-volume');
      const valLabel = document.getElementById('setting-system-volume-val');
      if (slider) slider.value = this.state.systemVolume;
      if (valLabel) valLabel.textContent = `%${this.state.systemVolume}`;
    }
  }

  setMicVolume(val) {
    this.state.micVolume = Math.max(0, Math.min(100, val));
    if (this.settingsApp && this.settingsApp.currentTab === 'sound') {
      const slider = document.getElementById('setting-mic-volume');
      const valLabel = document.getElementById('setting-mic-volume-val');
      if (slider) slider.value = this.state.micVolume;
      if (valLabel) valLabel.textContent = `%${this.state.micVolume}`;
    }
  }

  setAppVolume(appId, val) {
    if (!this.state.appVolumes[appId]) {
      this.state.appVolumes[appId] = { volume: 80, muted: false, isPlaying: false };
    }
    this.state.appVolumes[appId].volume = Math.max(0, Math.min(100, val));
    if (val === 0) {
      this.state.appVolumes[appId].muted = true;
    }
  }

  toggleAppMute(appId) {
    if (!this.state.appVolumes[appId]) {
      this.state.appVolumes[appId] = { volume: 80, muted: false, isPlaying: false };
    }
    this.state.appVolumes[appId].muted = !this.state.appVolumes[appId].muted;
  }

  playSound(type) {
    if (this.state.isMuted || this.state.volume === 0) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!this._audioCtx) {
        this._audioCtx = new AudioCtx();
      }
      if (this._audioCtx.state === 'suspended') {
        this._audioCtx.resume();
      }
      const masterGain = this._audioCtx.createGain();
      const masterVol = (this.state.volume / 100) * ((this.state.systemVolume || 80) / 100);
      masterGain.gain.setValueAtTime(Math.max(0, Math.min(masterVol, 1)), this._audioCtx.currentTime);
      masterGain.connect(this._audioCtx.destination);

      const now = this._audioCtx.currentTime;

      if (type === 'test' || type === 'chime') {
        [523.25, 659.25, 783.99].forEach((freq, idx) => {
          const osc = this._audioCtx.createOscillator();
          const gain = this._audioCtx.createGain();
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, now + idx * 0.08);
          gain.gain.setValueAtTime(0, now + idx * 0.08);
          gain.gain.linearRampToValueAtTime(0.2, now + idx * 0.08 + 0.02);
          gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.08 + 0.45);
          osc.connect(gain);
          gain.connect(masterGain);
          osc.start(now + idx * 0.08);
          osc.stop(now + idx * 0.08 + 0.5);
        });
      } else if (type === 'startup') {
        [329.63, 440.00, 554.37, 659.25, 880.00].forEach((freq, idx) => {
          const osc = this._audioCtx.createOscillator();
          const gain = this._audioCtx.createGain();
          osc.type = 'triangle';
          osc.frequency.setValueAtTime(freq, now + idx * 0.09);
          gain.gain.setValueAtTime(0, now + idx * 0.09);
          gain.gain.linearRampToValueAtTime(0.18, now + idx * 0.09 + 0.03);
          gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.09 + 0.6);
          osc.connect(gain);
          gain.connect(masterGain);
          osc.start(now + idx * 0.09);
          osc.stop(now + idx * 0.09 + 0.65);
        });
      } else if (type === 'notification') {
        [587.33, 880.00].forEach((freq, idx) => {
          const osc = this._audioCtx.createOscillator();
          const gain = this._audioCtx.createGain();
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, now + idx * 0.07);
          gain.gain.setValueAtTime(0, now + idx * 0.07);
          gain.gain.linearRampToValueAtTime(0.22, now + idx * 0.07 + 0.02);
          gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.07 + 0.35);
          osc.connect(gain);
          gain.connect(masterGain);
          osc.start(now + idx * 0.07);
          osc.stop(now + idx * 0.07 + 0.4);
        });
      } else if (type === 'click') {
        const osc = this._audioCtx.createOscillator();
        const gain = this._audioCtx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(1200, now);
        osc.frequency.exponentialRampToValueAtTime(600, now + 0.04);
        gain.gain.setValueAtTime(0.12, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.04);
        osc.connect(gain);
        gain.connect(masterGain);
        osc.start(now);
        osc.stop(now + 0.045);
      } else if (type === 'alert') {
        [440.00, 370.00].forEach((freq, idx) => {
          const osc = this._audioCtx.createOscillator();
          const gain = this._audioCtx.createGain();
          osc.type = 'sawtooth';
          osc.frequency.setValueAtTime(freq, now + idx * 0.12);
          gain.gain.setValueAtTime(0.15, now + idx * 0.12);
          gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.12 + 0.2);
          osc.connect(gain);
          gain.connect(masterGain);
          osc.start(now + idx * 0.12);
          osc.stop(now + idx * 0.12 + 0.22);
        });
      } else if (type === 'trash') {
        const osc = this._audioCtx.createOscillator();
        const gain = this._audioCtx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(220, now);
        osc.frequency.exponentialRampToValueAtTime(80, now + 0.2);
        gain.gain.setValueAtTime(0.18, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.2);
        osc.connect(gain);
        gain.connect(masterGain);
        osc.start(now);
        osc.stop(now + 0.22);
      } else if (type === 'device') {
        [440.00, 554.37, 659.25].forEach((freq, idx) => {
          const osc = this._audioCtx.createOscillator();
          const gain = this._audioCtx.createGain();
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, now + idx * 0.06);
          gain.gain.setValueAtTime(0.18, now + idx * 0.06);
          gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.06 + 0.18);
          osc.connect(gain);
          gain.connect(masterGain);
          osc.start(now + idx * 0.06);
          osc.stop(now + idx * 0.06 + 0.2);
        });
      } else if (type.startsWith('app-')) {
        const appId = type.replace('app-', '');
        const appState = this.state.appVolumes[appId] || { volume: 80, muted: false };
        if (appState.muted || appState.volume === 0) return;
        const appGain = this._audioCtx.createGain();
        const appVol = (appState.volume / 100) * (this.state.volume / 100);
        appGain.gain.setValueAtTime(Math.max(0, Math.min(appVol, 1)), now);
        appGain.connect(this._audioCtx.destination);

        const osc = this._audioCtx.createOscillator();
        const toneGain = this._audioCtx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(587.33, now);
        osc.frequency.linearRampToValueAtTime(880, now + 0.15);
        toneGain.gain.setValueAtTime(0.2, now);
        toneGain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);
        osc.connect(toneGain);
        toneGain.connect(appGain);
        osc.start(now);
        osc.stop(now + 0.36);
      }
    } catch (e) {
      console.warn('Audio play error:', e);
    }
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
    if (this.state.systemSounds && this.state.systemSounds.notification) {
      this.playSound('notification');
    }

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
    const initialWidth = saved?.width || (winObj.appId === 'store' ? 840 : (winObj.appId === 'settings' ? 860 : 620));
    const initialHeight = saved?.height || (winObj.appId === 'store' ? 560 : (winObj.appId === 'settings' ? 520 : 440));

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
          ${winObj.appId === 'terminal' ? `
            <button class="win-terminal-settings" title="Terminal Ayarları">⚙️</button>
          ` : ''}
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
    const header = win.querySelector('.window-header');
    if (header) {
      header.addEventListener('dblclick', (e) => {
        if (e.target.closest('.win-close') || e.target.closest('.win-min') || e.target.closest('.win-terminal-settings')) return;
        this.toggleMaximizeWindow(winObj.id);
      });
    }

    const termSettingsBtn = win.querySelector('.win-terminal-settings');
    if (termSettingsBtn) {
      termSettingsBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.terminalApp.toggleSettings(winObj.id);
      });
    }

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

        const wObj = this.openWindows.find(w => w.id === winEl.id);
        if (wObj && wObj.isMaximized && (Math.abs(dx) > 6 || Math.abs(dy) > 6)) {
          // Restore window when dragged from maximized state
          this.toggleMaximizeWindow(winEl.id);
          initialLeft = Math.max(0, moveEvent.clientX - (winEl.offsetWidth / 2));
          initialTop = Math.max((this.state.panelMode === 'double' ? 56 : 10), moveEvent.clientY - 16);
          startX = moveEvent.clientX;
          startY = moveEvent.clientY;
          winEl.style.left = `${initialLeft}px`;
          winEl.style.top = `${initialTop}px`;
          return;
        }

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

    const maxBtn = win.querySelector('.win-max');

    if (wObj.isMaximized) {
      win.style.top = wObj.prevTop || '60px';
      win.style.left = wObj.prevLeft || '80px';
      win.style.width = wObj.prevWidth || '680px';
      win.style.height = wObj.prevHeight || '480px';
      win.classList.remove('maximized');
      wObj.isMaximized = false;
      if (maxBtn) {
        maxBtn.title = "Büyüt";
        maxBtn.innerHTML = `<svg viewBox="0 0 12 12"><rect x="2.5" y="2.5" width="7" height="7" rx="1" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>`;
      }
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
      win.classList.add('maximized');
      wObj.isMaximized = true;
      if (maxBtn) {
        maxBtn.title = "Geri Yükle";
        maxBtn.innerHTML = `<svg viewBox="0 0 12 12"><path d="M4 2.5h5.5v5.5H4z" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M2.5 4h5.5v5.5H2.5z" fill="none" stroke="currentColor" stroke-width="1.2"/></svg>`;
      }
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
      this.terminalApp.render(container);
    } else if (appId === 'store') {
      this.storeApp.render(container);
    } else if (appId === 'settings') {
      this.settingsApp.render(container);
    } else if (appId === 'files') {
      this.filesApp.render(container);
    } else if (appId === 'sysmon') {
      this.sysmonApp.render(container);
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

  // Backward compatibility proxy methods
  openStoreAppDetail(appId) { this.storeApp.openAppDetail(appId); }
  selectStoreTab(tab) { this.storeApp.selectTab(tab); }
  openStoreCategory(cat) { this.storeApp.openCategory(cat); }
  handleStoreAction(appId, e) { this.storeApp.handleAction(appId); }
  uninstallStoreApp(appId, e) { this.storeApp.uninstallApp(appId); }
  updateAllStoreApps() { this.storeApp.updateAll(); }
  closeStoreAppDetail() { this.storeApp.closeAppDetail(); }
  selectSettingsTab(tab) { this.settingsApp.selectTab(tab); }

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
