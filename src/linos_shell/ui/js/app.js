/* ==========================================================================
   LinOS Desktop Environment - Interactive Shell Engine & Window Manager
   ========================================================================== */

const TERMINAL_SVG = `<svg viewBox="0 0 48 48" width="28" height="28" fill="none" style="display:inline-block;vertical-align:middle;"><rect width="48" height="48" rx="8" fill="#2b3035"/><rect x="1" y="1" width="46" height="46" rx="7" stroke="rgba(255,255,255,0.12)" stroke-width="1"/><path d="M18 14L28 24L18 34" stroke="#ffffff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const TERMINAL_SVG_SMALL = `<svg viewBox="0 0 48 48" width="18" height="18" fill="none" style="display:inline-block;vertical-align:middle;"><rect width="48" height="48" rx="8" fill="#2b3035"/><path d="M18 14L28 24L18 34" stroke="#ffffff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

/* ==========================================================================
   LinosAPI - Bridge to the Python backend services (/api)
   Falls back silently to local mock state when the API is unreachable
   (e.g. when the UI is served by the static preview server).
   ========================================================================== */
const LinosAPI = {
  available: false,

  async detect() {
    try {
      const res = await fetch('/api/state', { cache: 'no-store' });
      if (!res.ok) { this.available = false; return null; }
      const data = await res.json();
      this.available = !!data.ok;
      return this.available ? data.state : null;
    } catch (e) {
      this.available = false;
      return null;
    }
  },

  async post(path, body = {}) {
    if (!this.available) return null;
    try {
      const res = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        cache: 'no-store'
      });
      if (!res.ok) return null;
      const data = await res.json();
      return data && data.ok ? data.state : null;
    } catch (e) {
      return null;
    }
  },

  setVolume(value) { return this.post('/api/audio/volume', { value }); },
  toggleMute() { return this.post('/api/audio/mute'); },
  setBrightness(value) { return this.post('/api/brightness', { value }); },
  toggleWifi() { return this.post('/api/network/wifi/toggle'); },
  toggleBluetooth() { return this.post('/api/bluetooth/toggle'); },
  toggleDnd() { return this.post('/api/notifications/dnd'); },
  clearNotifications() { return this.post('/api/notifications/clear'); },
  setWallpaper(name) { return this.post('/api/wallpaper/set', { name }); },
  nextWallpaper() { return this.post('/api/wallpaper/next'); },
  setBatteryProfile(profile) { return this.post('/api/battery/profile', { profile }); },
  launchApp(app) { return this.post('/api/apps/launch', { app }); },
  session(action) { return this.post('/api/session', { action }); },
  setConfig(key, value) { return this.post('/api/config/set', { key, value }); }
};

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

    // System-wide clipboard for copy/cut/paste
    this.clipboard = {
      items: [],       // Array of VFS item objects or desktop shortcut references
      sourcePath: null, // Source directory path
      mode: null,       // 'copy' or 'cut'
      sourceType: null  // 'files' or 'desktop'
    };

    // Persistent Window Sizes
    this.savedWindowSizes = {};
    try {
      this.savedWindowSizes = JSON.parse(localStorage.getItem('linos_window_sizes') || '{}');
    } catch (e) {
      this.savedWindowSizes = {};
    }

    // Pinned Apps in Dock
    this.pinnedApps = ['files', 'terminal', 'store', 'settings', 'sysmon', 'calculator', 'editor', 'browser', 'drivers'];
    try {
      const savedPinned = JSON.parse(localStorage.getItem('linos_pinned_apps'));
      if (Array.isArray(savedPinned) && savedPinned.length > 0) {
        this.pinnedApps = savedPinned;
      }
    } catch (e) {
      this.pinnedApps = ['files', 'terminal', 'store', 'settings', 'sysmon', 'calculator', 'editor', 'browser', 'drivers'];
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
        this.desktopShortcuts = savedShortcuts.map((s, idx) => Object.assign({}, s, {
          id: s.id,
          col: s.col !== undefined ? s.col : (s.x !== undefined ? Math.max(0, Math.floor(s.x / 86)) : 0),
          row: s.row !== undefined ? s.row : (s.y !== undefined ? Math.max(0, Math.floor(s.y / 96)) : idx)
        }));
      }
    } catch (e) {
      // defaults
    }

    // Hızlı Ayarlar & Bildirimler panel ayarları
    this.quickSettingsState = { fullPanel: false, columns: 2, notifFullPanel: false };
    try {
      const savedQS = JSON.parse(localStorage.getItem('linos_quicksettings_panel') || '{}');
      if (typeof savedQS.fullPanel === 'boolean') this.quickSettingsState.fullPanel = savedQS.fullPanel;
      if ([1, 2, 3].includes(savedQS.columns)) this.quickSettingsState.columns = savedQS.columns;
      if (typeof savedQS.notifFullPanel === 'boolean') this.quickSettingsState.notifFullPanel = savedQS.notifFullPanel;
    } catch (e) {}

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
      wifiSignal: 88,
      ethernetConnected: true,
      vpnEnabled: false,
      vpnName: "LinOS WireGuard (Frankfurt)",
      hotspotEnabled: false,
      hotspotSsid: "LinOS-Hotspot-5G",
      airplaneMode: false,
      bluetoothEnabled: true,
      bluetoothHardware: true,
      bluetoothScanning: false,
      nightLightEnabled: false,
      powerSaverEnabled: false,
      screenMirroringEnabled: false,
      screenRecordingActive: false,
      darkMode: true,
      blurEnabled: true,
      shadowsEnabled: true,
      panelMode: "bottom", // "bottom" (Alt Çubuk) or "double" (Alt ve Üst Çubuk)
      topFloating: true,   // true (Yüzen Üst Panel) or false (Üste Yapışık)
      dockWidth: "fit",   // "full" (Tam Genişlik) or "fit" (İçerik)
      dockFloating: true,  // true (Yüzen Alt Panel) or false (Alta Yapışık)
      appAlign: "center",  // "left" | "center" | "right"
      panelPos: "center",  // "left" | "center" | "right"
      showPanelSeconds: false, // Panel saatinde saniyeyi göster (HH:MM:SS)
      autoDateTime: true,
      timeFormat: '24h', // '24h' | '12h'
      dateFormat: 'DD.MM.YYYY', // 'DD.MM.YYYY' | 'MM/DD/YYYY' | 'YYYY-MM-DD' | 'DD Month YYYY'
      dndEnabled: false,
      language: 'tr_TR',
      languageName: 'Türkçe (Türkiye)',
      regionalFormat: 'tr_TR',
      keyboardLayout: 'tr-q',
      keyboardLayoutName: 'Türkçe Q (Standart)',
      installedLanguages: [
        { code: 'tr_TR', name: 'Türkçe (Türkiye)', native: 'Türkçe', flag: '🇹🇷', isDefault: true },
        { code: 'en_US', name: 'English (United States)', native: 'English (US)', flag: '🇺🇸', isDefault: false },
        { code: 'de_DE', name: 'Deutsch (Deutschland)', native: 'Deutsch', flag: '🇩🇪', isDefault: false },
        { code: 'fr_FR', name: 'Français (France)', native: 'Français', flag: '🇫🇷', isDefault: false },
        { code: 'az_AZ', name: 'Azerbaycan dili (Azərbaycan)', native: 'Azərbaycan', flag: '🇦🇿', isDefault: false }
      ],
      installedKeyboards: [
        { id: 'tr-q', name: 'Türkçe Q (Standart)', code: 'TR', active: true },
        { id: 'tr-f', name: 'Türkçe F (F Klavye)', code: 'TR-F', active: false },
        { id: 'en-us', name: 'İngilizce (ABD / US)', code: 'EN', active: false },
        { id: 'de-de', name: 'Almanca (QWERTZ)', code: 'DE', active: false }
      ],
      keyboardShortcut: 'super_space',
      keyRepeatDelay: 350,
      keyRepeatRate: 30,
      cursorBlinkRate: 50,
      numLockOnBoot: true,
      spellCheck: true,
      screenKeyboard: false,
      battery: 88,
      isCharging: false,
      powerProfile: 'balanced',
      autoPowerSaver: false,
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
    // Persisted power profile
    try {
      const savedProfile = localStorage.getItem('linos_power_profile');
      if (savedProfile && ['power-saver', 'balanced', 'performance'].includes(savedProfile)) this.state.powerProfile = savedProfile;
      const savedAuto = localStorage.getItem('linos_auto_power_saver');
      if (savedAuto !== null) this.state.autoPowerSaver = savedAuto === 'true';
    } catch (e) {}
    // Panel saniye gösterimi kalıcı ayarı
    try {
      const savedSec = localStorage.getItem('linos_show_panel_seconds');
      if (savedSec !== null) this.state.showPanelSeconds = savedSec === 'true';
    } catch (e) {}
    try {
      const v = localStorage.getItem('linos_auto_datetime');
      if (v !== null) this.state.autoDateTime = v === 'true';
      const tf = localStorage.getItem('linos_time_format');
      if (tf === '12h' || tf === '24h') this.state.timeFormat = tf;
      const df = localStorage.getItem('linos_date_format');
      if (['DD.MM.YYYY','MM/DD/YYYY','YYYY-MM-DD','DD Month YYYY'].includes(df)) this.state.dateFormat = df;
    } catch (e) {}

    this.apps = [
      { id: 'store', name: 'LinOS Mağaza', icon: '🛍️', category: 'Sistem Araçları', desc: 'Uygulama merkezi ve paket yöneticisi' },
      { id: 'settings', name: 'LinOS Ayarlar', icon: '⚙️', category: 'Ayarlar & Yapılandırma', desc: 'Masaüstü, panel ve sistem tercihleri' },
      { id: 'terminal', name: 'LinOS Terminal', icon: TERMINAL_SVG, isSvg: true, category: 'Sistem Araçları', desc: 'Gelişmiş komut satırı' },
      { id: 'files', name: 'Dosya Yöneticisi', icon: '📁', category: 'Sistem Araçları', desc: 'Dosya ve klasör yönetimi' },
      { id: 'sysmon', name: 'Sistem Monitörü', icon: '📊', category: 'Sistem Araçları', desc: 'CPU, RAM ve süreç izleme' },
      { id: 'browser', name: 'Web Tarayıcısı', icon: '🌐', category: 'İnternet & Ağ', desc: 'Hızlı ve güvenli web tarayıcısı' },
      { id: 'editor', name: 'Metin Düzenleyici', icon: '📝', category: 'Ofis & Belgeler', desc: 'Kod ve metin düzenleme' },
      { id: 'media', name: 'Medya Oynatıcı', icon: '🎵', category: 'Medya & Ses', desc: 'Müzik ve video oynatıcı' },
      { id: 'calculator', name: 'Hesap Makinesi', icon: '🧮', category: 'Yardımcı Programlar', desc: 'Normal ve gelişmiş modlu hesap makinesi' },
      { id: 'drivers', name: 'Sürücü Yöneticisi', icon: '🎛️', category: 'Sistem Araçları', desc: 'NVIDIA, AMD ve entegre GPU sürücü yönetimi' }
    ];

    // System Tray - background & running apps
    this.traySystemIcons = [
      { id: 'tray-network', icon: '📶', name: 'Ağ', desc: 'İnternet & Ağ' },
      { id: 'tray-bluetooth', icon: '🦷', name: 'Bluetooth', desc: 'Bluetooth' },
      { id: 'tray-sound', icon: '🔊', name: 'Ses', desc: 'Ses Mikseri' },
      { id: 'tray-power', icon: '🔋', name: 'Güç', desc: 'Pil & Güç' },
      { id: 'tray-updates', icon: '⬆️', name: 'Güncellemeler', desc: '3 güncelleme', badge: '3' },
      { id: 'tray-clipboard', icon: '📋', name: 'Pano', desc: 'Panodaki öğeler' },
      { id: 'tray-night', icon: '🌙', name: 'Gece Işığı', desc: 'Göz koruması' },
      { id: 'tray-screenshot', icon: '📸', name: 'Ekran Görüntüsü', desc: 'Ekran yakala' }
    ];

    // Modular Sub-Application Engines
    this.terminalApp = new LinOSTerminal(this);
    this.storeApp = new LinOSStore(this);
    this.settingsApp = new LinOSSettings(this);
    this.filesApp = new LinOSFiles(this);
    this.sysmonApp = new LinOSSysMon(this);
    this.calculatorApp = new LinOSCalculator(this);
    this.editorApp = new LinOSTextEditor(this);
    this.browserApp = new LinOSWebBrowser(this);
    this.driverManagerApp = new LinOSDriverManager(this);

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
    this.applyQuickSettingsPanelLayout();
    this.updatePowerProfileEffects(false);
    this.setupWallpaper();
    this.setupClock();
    this.renderDock();
    this.syncDesktopWithVFS();
    this.renderDesktopShortcuts();
    this.setupEventListeners();
    this.setupTray();
    this.setupCalendar();
    this.setupContextMenu();
    this.setupDesktopSelection();
    this.setupDesktopDropZone();
    this.setupLauncherToolbar();
    this.renderLauncherApps('');
    this.renderNotifications();
    this.updateStatusPill();
    this.setupGlobalDragScroll();
    this.setupDesktopUnfocus();
    this.setupSystemTooltip();
    this.initBackend();
    // Wi-Fi sinyal simülasyonu — panelde çekim kalitesine göre ikon değişimi
    setInterval(() => {
      if (!this.state.wifiEnabled || this.state.airplaneMode) return;
      const delta = (Math.random() - 0.5) * 8;
      this.state.wifiSignal = Math.max(22, Math.min(98, Math.round(this.state.wifiSignal + delta)));
      this.updateStatusPill();
      this._updateQuickSettingsIcons();
    }, 4200);
    this.handleAppQueryParam();
  }

  handleAppQueryParam() {
    try {
      const params = new URLSearchParams(window.location.search);
      const target = (params.get('app') || '').toLowerCase();
      const valid = ['terminal', 'store', 'files', 'sysmon', 'settings', 'calculator', 'editor', 'browser', 'drivers'];
      if (target && valid.includes(target)) {
        setTimeout(() => this.openApp(target), 250);
      }
    } catch (e) {}
  }

  // =========================================================================
  // Backend Bridge (Python services via /api)
  // =========================================================================
  async initBackend() {
    const state = await LinosAPI.detect();
    if (!state) return;
    this.applyBackendState(state);
    console.info('[LinOS] Python backend connected (/api).');
    setInterval(async () => {
      const fresh = await LinosAPI.detect();
      if (fresh) this.applyBackendState(fresh, true);
    }, 5000);
  }

  applyBackendState(state, isRefresh = false) {
    try {
      if (state.audio) {
        this.state.volume = state.audio.volume;
        this.state.isMuted = state.audio.muted;
        const volSlider = document.getElementById('qs-vol-slider');
        if (volSlider && document.activeElement !== volSlider) volSlider.value = state.audio.volume;
      }
      if (state.brightness) {
        this.state.brightness = state.brightness.brightness;
        const brightSlider = document.getElementById('qs-bright-slider');
        if (brightSlider && document.activeElement !== brightSlider) brightSlider.value = state.brightness.brightness;
      }
      if (state.network) {
        this.state.wifiEnabled = state.network.wifi_enabled;
        if (state.network.ssid) this.state.wifiSsid = state.network.ssid;
        const sig = state.network.signal_strength ?? state.network.signal ?? state.network.signalStrength;
        if (typeof sig === 'number') this.state.wifiSignal = Math.max(0, Math.min(100, sig));
        const wifiToggle = document.getElementById('toggle-wifi');
        if (wifiToggle) wifiToggle.classList.toggle('active', state.network.wifi_enabled);
        const wifiSub = document.getElementById('wifi-sub-text');
        if (wifiSub) wifiSub.textContent = state.network.wifi_enabled ? `${this.state.wifiSsid} • %${this.state.wifiSignal}` : 'Kapalı';
        this._updateQuickSettingsIcons();
      }
      if (state.bluetooth) {
        this.state.bluetoothEnabled = state.bluetooth.enabled;
        const btToggle = document.getElementById('toggle-bt');
        if (btToggle) btToggle.classList.toggle('active', state.bluetooth.enabled);
        const btSub = document.getElementById('bt-sub-text');
        if (btSub) btSub.textContent = state.bluetooth.enabled ? `Açık (${state.bluetooth.devices.length} Cihaz)` : 'Kapalı';
      }
      if (state.battery) {
        this.state.battery = state.battery.percentage;
        this.state.isCharging = state.battery.charging;
        if (state.battery.profile) {
          this.state.powerProfile = state.battery.profile;
          this.updatePowerProfileEffects(false);
        }
      }
      if (state.notifications) {
        this.state.dndEnabled = state.notifications.dnd;
      }
      this.updateStatusPill();
      if (!isRefresh) this.renderNotifications();
    } catch (e) {
      console.warn('[LinOS] applyBackendState error:', e);
    }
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
    // Uçak modu senkronizasyonu ve ikon güncelleme
    if (enabled && this.state.airplaneMode) {
      this.state.airplaneMode = false;
      const airEl = document.getElementById('toggle-airplane');
      if (airEl) { airEl.classList.remove('active'); const as = document.getElementById('airplane-sub-text'); if (as) as.textContent = 'Kapalı'; }
    }
    this.updateStatusPill();
    this._updateQuickSettingsIcons();
    this.showToast('Wi-Fi', enabled ? `Bağlandı: ${this.state.wifiSsid}` : 'Wi-Fi kapatıldı', '📶');
  }

  setBluetoothEnabled(enabled) {
    this.state.bluetoothEnabled = enabled;
    if (enabled && this.state.airplaneMode) {
      this.state.airplaneMode = false;
      const airEl = document.getElementById('toggle-airplane');
      if (airEl) { airEl.classList.remove('active'); const as = document.getElementById('airplane-sub-text'); if (as) as.textContent = 'Kapalı'; }
    }
    const toggleBt = document.getElementById('toggle-bt');
    if (toggleBt) {
      toggleBt.classList.toggle('active', enabled);
      const sub = document.getElementById('bt-sub-text');
      if (sub) sub.textContent = enabled ? "Açık" : "Kapalı";
    }
    this.updateStatusPill();
    this._updateQuickSettingsIcons();
    this.showToast('Bluetooth', enabled ? 'Bluetooth Açık' : 'Bluetooth Kapalı', '🔷');
  }

  setAirplaneMode(enabled) {
    this.state.airplaneMode = enabled;
    if (enabled) {
      this.state.wifiEnabled = false;
      this.state.bluetoothEnabled = false;
      this.state.hotspotEnabled = false;
      const toggleWifi = document.getElementById('toggle-wifi');
      if (toggleWifi) { toggleWifi.classList.remove('active'); const ws = document.getElementById('wifi-sub-text'); if (ws) ws.textContent = 'Kapalı'; }
      const toggleBt = document.getElementById('toggle-bt');
      if (toggleBt) { toggleBt.classList.remove('active'); const bs = document.getElementById('bt-sub-text'); if (bs) bs.textContent = 'Kapalı'; }
      const toggleHs = document.getElementById('toggle-hotspot');
      if (toggleHs) { toggleHs.classList.remove('active'); const hs = document.getElementById('hotspot-sub-text'); if (hs) hs.textContent = 'Kapalı'; }
      const airEl = document.getElementById('toggle-airplane');
      if (airEl) { airEl.classList.add('active'); const as = document.getElementById('airplane-sub-text'); if (as) as.textContent = 'Etkin'; }
    } else {
      this.state.wifiEnabled = true;
      this.state.bluetoothEnabled = true;
      const toggleWifi = document.getElementById('toggle-wifi');
      if (toggleWifi) { toggleWifi.classList.add('active'); const ws = document.getElementById('wifi-sub-text'); if (ws) ws.textContent = this.state.wifiSsid; }
      const toggleBt = document.getElementById('toggle-bt');
      if (toggleBt) { toggleBt.classList.add('active'); const bs = document.getElementById('bt-sub-text'); if (bs) bs.textContent = 'Açık'; }
      const airEl = document.getElementById('toggle-airplane');
      if (airEl) { airEl.classList.remove('active'); const as = document.getElementById('airplane-sub-text'); if (as) as.textContent = 'Kapalı'; }
    }
    this.updateStatusPill();
    this._updateQuickSettingsIcons();
    if (enabled) {
      this.showToast('Uçak Modu', 'Uçak modu açıldı. Tüm kablosuz bağlantılar kapatıldı.', '✈️');
    } else {
      this.showToast('Uçak Modu', 'Uçak modu kapatıldı. Kablosuz bağlantılar etkin.', '📶');
    }
  }

  setVpnEnabled(enabled) {
    this.state.vpnEnabled = enabled;
    this.showToast('VPN Bağlantısı', enabled ? `Bağlandı: ${this.state.vpnName}` : 'VPN bağlantısı kesildi', '🛡️');
  }

  setHotspotEnabled(enabled) {
    this.state.hotspotEnabled = enabled;
    const hsToggle = document.getElementById('toggle-hotspot');
    if (hsToggle) {
      hsToggle.classList.toggle('active', enabled);
      const hsSub = document.getElementById('hotspot-sub-text');
      if (hsSub) hsSub.textContent = enabled ? (this.state.hotspotSsid || 'Açık') : 'Kapalı';
    }
    this.updateStatusPill();
    this._updateQuickSettingsIcons();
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

  setShowPanelSeconds(enabled) {
    this.state.showPanelSeconds = !!enabled;
    try { localStorage.setItem('linos_show_panel_seconds', String(this.state.showPanelSeconds)); } catch (e) {}
    // Anında saatleri güncelle
    const now = new Date();
    const hours = String(now.getHours()).padStart(2, '0');
    const mins = String(now.getMinutes()).padStart(2, '0');
    const secs = String(now.getSeconds()).padStart(2, '0');
    const timeStr = this.state.showPanelSeconds ? `${hours}:${mins}:${secs}` : `${hours}:${mins}`;
    const topClock = document.getElementById('panel-clock-time');
    const dockClock = document.getElementById('dock-clock-time');
    if (topClock) topClock.textContent = timeStr;
    if (dockClock) dockClock.textContent = timeStr;
    this.showToast('Panel Saati', enabled ? 'Saniye gösterimi açıldı (HH:MM:SS)' : 'Saniye gösterimi kapatıldı (HH:MM)', '🕒');
  }

  setAutoDateTime(enabled) {
    this.state.autoDateTime = !!enabled;
    try { localStorage.setItem('linos_auto_datetime', String(this.state.autoDateTime)); } catch (e) {}
    this.showToast('Tarih & Saat', enabled ? 'Otomatik tarih ve saat açıldı' : 'Otomatik tarih ve saat kapatıldı', '🕒');
  }

  setTimeFormat(fmt) {
    if (!['12h','24h'].includes(fmt)) return;
    this.state.timeFormat = fmt;
    try { localStorage.setItem('linos_time_format', fmt); } catch (e) {}
    this.showToast('Saat Formatı', fmt === '24h' ? '24 saat formatı' : '12 saat formatı', '🕐');
  }

  setDateFormat(fmt) {
    const allowed = ['DD.MM.YYYY','MM/DD/YYYY','YYYY-MM-DD','DD Month YYYY'];
    if (!allowed.includes(fmt)) return;
    this.state.dateFormat = fmt;
    try { localStorage.setItem('linos_date_format', fmt); } catch (e) {}
    this.showToast('Tarih Formatı', fmt, '📅');
  }

  applyQuickSettingsPanelLayout() {
    document.body.classList.toggle('qs-panel-full', !!this.quickSettingsState.fullPanel);
    document.body.classList.toggle('qs-panel-compact', !this.quickSettingsState.fullPanel);
    document.body.classList.toggle('notif-panel-full', !!this.quickSettingsState.notifFullPanel);
    document.body.classList.toggle('notif-panel-compact', !this.quickSettingsState.notifFullPanel);
    document.body.classList.remove('qs-cols-1', 'qs-cols-2', 'qs-cols-3');
    document.body.classList.add(`qs-cols-${this.quickSettingsState.columns}`);
  }

  saveQuickSettingsState() {
    try {
      localStorage.setItem('linos_quicksettings_panel', JSON.stringify(this.quickSettingsState));
    } catch (e) {}
  }

  setQuickSettingsFullPanel(enabled) {
    this.quickSettingsState.fullPanel = !!enabled;
    this.saveQuickSettingsState();
    this.applyQuickSettingsPanelLayout();
    this.showToast('Hızlı Ayarlar', enabled ? 'Tam ekran panel aktif' : 'İçerik kadar panel aktif', '⚡');
  }

  setNotificationsFullPanel(enabled) {
    this.quickSettingsState.notifFullPanel = !!enabled;
    this.saveQuickSettingsState();
    this.applyQuickSettingsPanelLayout();
    this.showToast('Bildirimler', enabled ? 'Tam ekran panel aktif' : 'İçerik kadar panel aktif', '🔔');
  }

  setQuickSettingsColumns(cols) {
    const c = parseInt(cols);
    if (![1, 2, 3].includes(c)) return;
    this.quickSettingsState.columns = c;
    this.saveQuickSettingsState();
    this.applyQuickSettingsPanelLayout();
    this.showToast('Hızlı Ayarlar', `Buton sütun sayısı: ${c}`, '🔢');
  }

  // =========================================================================
  // Language & Keyboard Layout Management
  // =========================================================================
  setSystemLanguage(code) {
    const lang = this.state.installedLanguages?.find(l => l.code === code);
    if (lang) {
      this.state.language = lang.code;
      this.state.languageName = lang.name;
      this.state.installedLanguages.forEach(l => l.isDefault = (l.code === code));
      this.showToast('Sistem Dili Değiştirildi', `${lang.flag} ${lang.name} birincil görüntüleme dili olarak ayarlandı.`, '🌐');
    }
  }

  setKeyboardLayout(id) {
    const kb = this.state.installedKeyboards?.find(k => k.id === id);
    if (kb) {
      this.state.keyboardLayout = kb.id;
      this.state.keyboardLayoutName = kb.name;
      this.state.installedKeyboards.forEach(k => k.active = (k.id === id));
      this.showToast('Klavye Düzeni', `${kb.name} (${kb.code}) aktif giriş yöntemi yapıldı.`, '⌨️');
    }
  }

  cycleKeyboardLayout() {
    if (!this.state.installedKeyboards || this.state.installedKeyboards.length <= 1) return;
    const currentIdx = this.state.installedKeyboards.findIndex(k => k.id === this.state.keyboardLayout);
    const nextIdx = (currentIdx + 1) % this.state.installedKeyboards.length;
    const nextKb = this.state.installedKeyboards[nextIdx];
    this.setKeyboardLayout(nextKb.id);
  }

  setRegionalFormat(code) {
    this.state.regionalFormat = code;
    this.showToast('Bölgesel Biçimler', `Biçimlendirme standartları güncellendi (${code}).`, '📅');
  }

  setKeyRepeatDelay(val) {
    this.state.keyRepeatDelay = parseInt(val);
  }

  setKeyRepeatRate(val) {
    this.state.keyRepeatRate = parseInt(val);
  }

  setKeyboardShortcut(shortcut) {
    this.state.keyboardShortcut = shortcut;
    this.showToast('Klavye Kısayolu', `Düzen değiştirme kısayolu güncellendi.`, '⌨️');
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
    LinosAPI.setWallpaper(filename);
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
      if (e.target.closest('.linos-window') || e.target.closest('#top-panel') || e.target.closest('#bottom-dock') || e.target.closest('#app-launcher') || e.target.closest('#quick-settings-panel') || e.target.closest('#notification-center') || e.target.closest('#calendar-panel') || e.target.closest('#tray-panel-top') || e.target.closest('#tray-panel-dock') || e.target.closest('#desktop-context-menu') || e.target.closest('#app-context-menu') || e.target.closest('.desktop-shortcut-item') || e.target.closest('#delete-confirm-dialog')) {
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
      this._lastDesktopContextMenuPos = { x: e.clientX, y: e.clientY };
      this.closeOtherPanels();
      this.closeAppContextMenu();
      this.closeFilesContextMenu();

      // Enable or disable paste button based on clipboard content
      const pasteBtn = document.getElementById('ctx-desktop-paste');
      if (pasteBtn) {
        const hasClipboard = this.clipboard && this.clipboard.items && this.clipboard.items.length > 0;
        pasteBtn.classList.toggle('disabled', !hasClipboard);
      }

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
      const filesCtx = document.getElementById('files-context-menu');
      if (filesCtx && !filesCtx.contains(e.target)) {
        this.closeFilesContextMenu();
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        this.closeContextMenu();
        this.closeAppContextMenu();
        this.closeFilesContextMenu();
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

  closeFilesContextMenu() {
    const filesContextMenu = document.getElementById('files-context-menu');
    if (filesContextMenu) filesContextMenu.classList.remove('visible');
  }

  // =========================================================================
  // Clock & Date
  // =========================================================================
  setupClock() {
    const updateTime = () => {
      const now = new Date();
      const dayNames = ['Paz', 'Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt'];
      const monthNames = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'];
      const monthLong = ['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
      let h = now.getHours();
      let ampm = '';
      if (this.state.timeFormat === '12h') {
        ampm = h >= 12 ? ' ÖS' : ' ÖÖ';
        h = h % 12 || 12;
      }
      const hours = String(h).padStart(2, '0');
      const mins = String(now.getMinutes()).padStart(2, '0');
      const secs = String(now.getSeconds()).padStart(2, '0');
      const timeStr = this.state.timeFormat === '12h'
        ? (this.state.showPanelSeconds ? `${hours}:${mins}:${secs}${ampm}` : `${hours}:${mins}${ampm}`)
        : (this.state.showPanelSeconds ? `${hours}:${mins}:${secs}` : `${hours}:${mins}`);
      let dateStr;
      const dd = String(now.getDate()).padStart(2, '0');
      const mm = String(now.getMonth() + 1).padStart(2, '0');
      const yyyy = now.getFullYear();
      if (this.state.dateFormat === 'MM/DD/YYYY') dateStr = `${mm}/${dd}/${yyyy}`;
      else if (this.state.dateFormat === 'YYYY-MM-DD') dateStr = `${yyyy}-${mm}-${dd}`;
      else if (this.state.dateFormat === 'DD Month YYYY') dateStr = `${now.getDate()} ${monthLong[now.getMonth()]} ${yyyy}`;
      else dateStr = `${dd}.${mm}.${yyyy}`;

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
    const volValue = document.getElementById('qs-vol-value');
    if (volSlider) {
      if (volValue) volValue.textContent = `%${volSlider.value}`;
      volSlider.addEventListener('input', (e) => {
        const v = parseInt(e.target.value);
        if (volValue) volValue.textContent = `%${v}`;
        this.setVolume(v, false);
      });
    }
    const qsVolIcon = document.getElementById('qs-vol-icon');
    if (qsVolIcon) {
      qsVolIcon.addEventListener('click', (e) => {
        e.stopPropagation();
        this.toggleMute(false);
      });
    }

    const brightSlider = document.getElementById('qs-bright-slider');
    const brightValue = document.getElementById('qs-bright-value');
    if (brightSlider) {
      if (brightValue) brightValue.textContent = `%${brightSlider.value}`;
      brightSlider.addEventListener('input', (e) => {
        const v = parseInt(e.target.value);
        if (brightValue) brightValue.textContent = `%${v}`;
        this.setBrightness(v, false);
      });
    }

    // Klavye üzerinden ses/parlaklık ayarı -> OSD göster
    window.addEventListener('keydown', (e) => {
      // Ses: F10 (mute), F11/F12 veya Ctrl+ArrowUp/Down
      if (e.key === 'AudioVolumeUp' || (e.ctrlKey && !e.shiftKey && !e.altKey && e.key === 'ArrowUp')) {
        e.preventDefault();
        this.adjustVolume(5, true);
      } else if (e.key === 'AudioVolumeDown' || (e.ctrlKey && !e.shiftKey && !e.altKey && e.key === 'ArrowDown')) {
        e.preventDefault();
        this.adjustVolume(-5, true);
      } else if (e.key === 'AudioVolumeMute' || e.key === 'F10') {
        e.preventDefault();
        this.toggleMute(true);
      } else if (e.key === 'F2') {
        e.preventDefault();
        this.adjustBrightness(-5, true);
      } else if (e.key === 'F3' || e.key === 'BrightnessUp') {
        e.preventDefault();
        this.adjustBrightness(5, true);
      }
    });

    this.setupQuickToggles();
    this.setupSessionDialog();
    this.setupDeleteConfirmDialog();
  }

  // =========================================================================
  // System Tray (Arka planda çalışan & sistem tepsisi simgeleri)
  // =========================================================================
  setupTray() {
    const btnTop = document.getElementById('btn-tray-top');
    const btnDock = document.getElementById('btn-tray-dock');
    if (btnTop) btnTop.addEventListener('click', (e) => { e.stopPropagation(); this.toggleTray('top'); });
    if (btnDock) btnDock.addEventListener('click', (e) => { e.stopPropagation(); this.toggleTray('dock'); });

    // Close on outside click
    document.addEventListener('click', (e) => {
      const topPanel = document.getElementById('tray-panel-top');
      const dockPanel = document.getElementById('tray-panel-dock');
      const isTopOpen = topPanel && topPanel.classList.contains('open');
      const isDockOpen = dockPanel && dockPanel.classList.contains('open');
      if (!isTopOpen && !isDockOpen) return;
      const insideTop = topPanel && topPanel.contains(e.target);
      const insideDock = dockPanel && dockPanel.contains(e.target);
      const isTopBtn = btnTop && btnTop.contains(e.target);
      const isDockBtn = btnDock && btnDock.contains(e.target);
      if (!insideTop && !insideDock && !isTopBtn && !isDockBtn) {
        this.closeTray();
      }
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') this.closeTray();
    });
    window.addEventListener('resize', () => {
      const topPanel = document.getElementById('tray-panel-top');
      const dockPanel = document.getElementById('tray-panel-dock');
      if (topPanel && topPanel.classList.contains('open')) {
        this.positionTrayPanel(topPanel, document.getElementById('btn-tray-top'), true);
      }
      if (dockPanel && dockPanel.classList.contains('open')) {
        this.positionTrayPanel(dockPanel, document.getElementById('btn-tray-dock'), false);
      }
    });
  }

  toggleTray(where) {
    const isTop = where === 'top';
    const panel = document.getElementById(isTop ? 'tray-panel-top' : 'tray-panel-dock');
    const otherPanel = document.getElementById(isTop ? 'tray-panel-dock' : 'tray-panel-top');
    const btn = document.getElementById(isTop ? 'btn-tray-top' : 'btn-tray-dock');
    const otherBtn = document.getElementById(isTop ? 'btn-tray-dock' : 'btn-tray-top');
    if (!panel || !btn) return;
    const willOpen = !panel.classList.contains('open');
    // close other tray panel
    if (otherPanel) otherPanel.classList.remove('open');
    if (otherBtn) otherBtn.classList.remove('active');
    // close global overlays (launcher, quick settings, notifications) but keep this tray
    this.closeOtherPanels(panel);
    if (willOpen) {
      panel.classList.add('open');
      btn.classList.add('active');
      this.renderTrayPanels();
      this.positionTrayPanel(panel, btn, isTop);
    } else {
      panel.classList.remove('open');
      btn.classList.remove('active');
    }
    this.updateWallpaperBlur();
  }

  closeTray() {
    const topPanel = document.getElementById('tray-panel-top');
    const dockPanel = document.getElementById('tray-panel-dock');
    const btnTop = document.getElementById('btn-tray-top');
    const btnDock = document.getElementById('btn-tray-dock');
    let hadOpen = false;
    if (topPanel && topPanel.classList.contains('open')) { topPanel.classList.remove('open'); hadOpen = true; }
    if (dockPanel && dockPanel.classList.contains('open')) { dockPanel.classList.remove('open'); hadOpen = true; }
    if (btnTop) btnTop.classList.remove('active');
    if (btnDock) btnDock.classList.remove('active');
    if (hadOpen) this.updateWallpaperBlur();
  }

  positionTrayPanel(panel, btn, isTop) {
    if (!panel || !btn) return;
    const rect = btn.getBoundingClientRect();
    const panelW = 300;
    // Horizontal: center under button, clamp to 10px from viewport edge
    let left = rect.left + rect.width / 2 - panelW / 2;
    left = Math.max(10, Math.min(left, window.innerWidth - panelW - 10));
    panel.style.left = left + 'px';
    panel.style.right = 'auto';
    if (isTop) {
      // Top panel -> dropdown downwards
      panel.style.top = (rect.bottom + 8) + 'px';
      panel.style.bottom = 'auto';
      panel.style.transformOrigin = 'top center';
    } else {
      // Bottom dock -> popup upwards
      panel.style.bottom = (window.innerHeight - rect.top + 8) + 'px';
      panel.style.top = 'auto';
      panel.style.transformOrigin = 'bottom center';
    }
  }

  renderTrayPanels() {
    const grids = ['tray-grid-top', 'tray-grid-dock'];
    const runningIds = [...new Set(this.openWindows.map(w => w.appId))];
    const runningApps = runningIds.map(id => this.apps.find(a => a.id === id)).filter(Boolean);

    grids.forEach(gridId => {
      const grid = document.getElementById(gridId);
      if (!grid) return;
      grid.innerHTML = '';

      if (runningApps.length > 0) {
        const row = document.createElement('div');
        row.className = 'tray-icon-row';
        runningApps.forEach(app => {
          const btn = document.createElement('button');
          btn.className = 'tray-icon-btn';
          btn.title = app.name + ' (Tıkla: odakla / gizle)';
          const iconHtml = app.isSvg ? app.icon : `<span>${app.icon}</span>`;
          btn.innerHTML = `${iconHtml}<span class="tray-icon-label">${app.name}</span>`;
          const dot = document.createElement('span');
          dot.style.cssText = 'position:absolute;bottom:6px;width:6px;height:6px;border-radius:50%;background:var(--accent-primary);';
          btn.appendChild(dot);
          btn.addEventListener('click', () => {
            this.handleDockItemClick(app.id);
            this.closeTray();
          });
          row.appendChild(btn);
        });
        grid.appendChild(row);
      } else {
        const empty = document.createElement('div');
        empty.className = 'tray-empty';
        empty.textContent = 'Çalışan uygulama yok';
        grid.appendChild(empty);
      }
    });
  }

  // =========================================================================
  // Calendar Panel
  // =========================================================================
  setupCalendar() {
    this._calDate = new Date();
    this._calView = 'days';
    const panel = document.getElementById('calendar-panel');
    if (panel) {
      panel.addEventListener('mousedown', (e) => e.stopPropagation());
      panel.addEventListener('click', (e) => e.stopPropagation());
    }
    const clockTop = document.getElementById('panel-clock');
    const clockDock = document.getElementById('dock-clock');
    const toggle = (e, anchor) => { e.stopPropagation(); this.toggleCalendar(anchor); };
    if (clockTop) clockTop.addEventListener('click', (e) => toggle(e, clockTop));
    if (clockDock) clockDock.addEventListener('click', (e) => toggle(e, clockDock));
    const prev = document.getElementById('cal-prev');
    const next = document.getElementById('cal-next');
    const todayBtn = document.getElementById('cal-today-btn');
    const monthYearEl = document.getElementById('cal-month-year');
    if (monthYearEl) {
      monthYearEl.style.cursor = 'pointer';
      monthYearEl.addEventListener('click', (e) => {
        e.stopPropagation();
        if (this._calView === 'days') { this._calView = 'months'; this.renderCalendar(); }
        else if (this._calView === 'months') { this._calView = 'years'; this.renderCalendar(); }
        else if (this._calView === 'years') { this._calView = 'months'; this.renderCalendar(); }
      });
    }
    const doPrev = () => {
      if (this._calView === 'days') {
        this._slideCalendar('right', () => { this._calDate.setMonth(this._calDate.getMonth() - 1); this.renderCalendar(); });
      } else if (this._calView === 'months') {
        this._calDate.setFullYear(this._calDate.getFullYear() - 1); this.renderCalendar();
      } else if (this._calView === 'years') {
        this._calDate.setFullYear(this._calDate.getFullYear() - 12); this.renderCalendar();
      }
    };
    const doNext = () => {
      if (this._calView === 'days') {
        this._slideCalendar('left', () => { this._calDate.setMonth(this._calDate.getMonth() + 1); this.renderCalendar(); });
      } else if (this._calView === 'months') {
        this._calDate.setFullYear(this._calDate.getFullYear() + 1); this.renderCalendar();
      } else if (this._calView === 'years') {
        this._calDate.setFullYear(this._calDate.getFullYear() + 12); this.renderCalendar();
      }
    };
    if (prev) prev.addEventListener('click', (e) => { e.stopPropagation(); doPrev(); });
    if (next) next.addEventListener('click', (e) => { e.stopPropagation(); doNext(); });
    if (todayBtn) todayBtn.addEventListener('click', (e) => { e.stopPropagation(); this._calDate = new Date(); this._calView = 'days'; this.renderCalendar(); this.positionCalendarPanel(panel, this._lastCalAnchor || clockTop || clockDock); });
    document.addEventListener('click', (e) => {
      const p = document.getElementById('calendar-panel');
      if (!p || !p.classList.contains('open')) return;
      if (p.contains(e.target)) return;
      if (clockTop && clockTop.contains(e.target)) return;
      if (clockDock && clockDock.contains(e.target)) return;
      this.closeCalendar();
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') this.closeCalendar(); });
    window.addEventListener('resize', () => {
      const p2 = document.getElementById('calendar-panel');
      if (p2 && p2.classList.contains('open') && this._lastCalAnchor) this.positionCalendarPanel(p2, this._lastCalAnchor);
    });
  }

  _slideCalendar(direction, callback) {
    const grid = document.getElementById('calendar-grid');
    if (!grid) { callback(); return; }
    grid.classList.remove('slide-left', 'slide-right');
    void grid.offsetWidth;
    grid.classList.add(direction === 'left' ? 'slide-left' : 'slide-right');
    setTimeout(() => {
      grid.classList.remove('slide-left', 'slide-right');
      callback();
    }, 220);
  }

  toggleCalendar(anchor) {
    const panel = document.getElementById('calendar-panel');
    if (!panel) return;
    const willOpen = !panel.classList.contains('open');
    this.closeOtherPanels(panel);
    if (willOpen) {
      this._lastCalAnchor = anchor;
      this._calView = 'days';
      if (!this._calDate) this._calDate = new Date();
      panel.classList.add('open');
      anchor?.classList.add('active');
      this.renderCalendar();
      this.positionCalendarPanel(panel, anchor);
    } else {
      this.closeCalendar();
      return;
    }
    this.updateWallpaperBlur();
  }

  closeCalendar() {
    const panel = document.getElementById('calendar-panel');
    const topClock = document.getElementById('panel-clock');
    const dockClock = document.getElementById('dock-clock');
    let had = false;
    if (panel && panel.classList.contains('open')) { panel.classList.remove('open'); had = true; }
    if (topClock) topClock.classList.remove('active');
    if (dockClock) dockClock.classList.remove('active');
    if (had) this.updateWallpaperBlur();
  }

  positionCalendarPanel(panel, anchor) {
    if (!panel || !anchor) return;
    const rect = anchor.getBoundingClientRect();
    const w = 320;
    let left = rect.left + rect.width / 2 - w / 2;
    left = Math.max(10, Math.min(left, window.innerWidth - w - 10));
    panel.style.left = left + 'px';
    panel.style.right = 'auto';
    const isTop = anchor.id === 'panel-clock';
    if (isTop) {
      panel.style.top = (rect.bottom + 8) + 'px';
      panel.style.bottom = 'auto';
      panel.style.transformOrigin = 'top center';
    } else {
      panel.style.bottom = (window.innerHeight - rect.top + 8) + 'px';
      panel.style.top = 'auto';
      panel.style.transformOrigin = 'bottom center';
    }
  }

  renderCalendar() {
    const panel = document.getElementById('calendar-panel');
    if (!panel) return;
    const grid = document.getElementById('calendar-grid');
    const label = document.getElementById('cal-month-year');
    const todayLabel = document.getElementById('cal-today-label');
    const weekdays = document.querySelector('.calendar-weekdays');
    if (!grid || !label) return;
    const now = new Date();
    const view = this._calDate || now;
    const viewMode = this._calView || 'days';
    if (viewMode === 'months') {
      const year = view.getFullYear();
      label.textContent = `${year}`;
      if (weekdays) weekdays.classList.add('hidden');
      grid.className = 'calendar-grid months-view';
      grid.innerHTML = '';
      const monthNames = ['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
      const curMonth = view.getMonth();
      const nowMonth = now.getMonth();
      const nowYear = now.getFullYear();
      monthNames.forEach((name, idx) => {
        const el = document.createElement('div');
        el.className = 'month-cell';
        if (idx === nowMonth && year === nowYear) el.classList.add('today');
        if (idx === curMonth) el.classList.add('selected');
        el.textContent = name;
        el.addEventListener('click', (e) => {
          e.stopPropagation();
          this._calDate.setMonth(idx);
          this._calView = 'days';
          this.renderCalendar();
        });
        grid.appendChild(el);
      });
      if (todayLabel) todayLabel.textContent = `${String(now.getDate()).padStart(2,'0')}.${String(now.getMonth()+1).padStart(2,'0')}.${now.getFullYear()} • ${['Pazar','Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi'][now.getDay()]}`;
      return;
    }
    if (viewMode === 'years') {
      const year = view.getFullYear();
      const startYear = Math.floor(year / 12) * 12;
      label.textContent = `${startYear} - ${startYear + 11}`;
      if (weekdays) weekdays.classList.add('hidden');
      grid.className = 'calendar-grid years-view';
      grid.innerHTML = '';
      const nowYear = now.getFullYear();
      for (let y = startYear; y < startYear + 12; y++) {
        const el = document.createElement('div');
        el.className = 'year-cell';
        if (y === nowYear) el.classList.add('today');
        if (y === year) el.classList.add('selected');
        el.textContent = y;
        el.addEventListener('click', (e) => {
          e.stopPropagation();
          this._calDate.setFullYear(y);
          this._calView = 'months';
          this.renderCalendar();
        });
        grid.appendChild(el);
      }
      if (todayLabel) todayLabel.textContent = `${String(now.getDate()).padStart(2,'0')}.${String(now.getMonth()+1).padStart(2,'0')}.${now.getFullYear()} • ${['Pazar','Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi'][now.getDay()]}`;
      return;
    }
    // days view
    const year = view.getFullYear();
    const month = view.getMonth();
    const monthLong = ['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'][month];
    label.textContent = `${monthLong} ${year}`;
    if (weekdays) weekdays.classList.remove('hidden');
    grid.className = 'calendar-grid';
    if (todayLabel) todayLabel.textContent = `${String(now.getDate()).padStart(2,'0')}.${String(now.getMonth()+1).padStart(2,'0')}.${now.getFullYear()} • ${['Pazar','Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi'][now.getDay()]}`;
    let firstDay = new Date(year, month, 1).getDay();
    firstDay = (firstDay + 6) % 7;
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const daysInPrev = new Date(year, month, 0).getDate();
    grid.innerHTML = '';
    for (let i = 0; i < firstDay; i++) {
      const day = daysInPrev - firstDay + 1 + i;
      const el = document.createElement('div');
      el.className = 'calendar-day other-month';
      el.textContent = day;
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        const targetMonth = new Date(year, month - 1, day);
        this._calDate = targetMonth;
        this.renderCalendar();
      });
      grid.appendChild(el);
    }
    for (let d = 1; d <= daysInMonth; d++) {
      const el = document.createElement('div');
      el.className = 'calendar-day';
      el.textContent = d;
      if (d === now.getDate() && month === now.getMonth() && year === now.getFullYear()) el.classList.add('today');
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        grid.querySelectorAll('.calendar-day.selected').forEach(x => x.classList.remove('selected'));
        el.classList.add('selected');
      });
      grid.appendChild(el);
    }
    const totalCells = firstDay + daysInMonth;
    const remaining = (7 - (totalCells % 7)) % 7;
    for (let i = 1; i <= remaining; i++) {
      const el = document.createElement('div');
      el.className = 'calendar-day other-month';
      el.textContent = i;
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        const targetMonth = new Date(year, month + 1, i);
        this._calDate = targetMonth;
        this.renderCalendar();
      });
      grid.appendChild(el);
    }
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
      const dock = document.getElementById('bottom-dock');
      const bottomGap = this.state.dockFloating ? '70px' : '62px';
      launcher.style.setProperty('top', 'auto', 'important');
      launcher.style.setProperty('bottom', bottomGap, 'important');

      if (this.state.dockWidth === 'fit' && dock) {
        const rect = dock.getBoundingClientRect();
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
      { el: document.getElementById('calendar-panel'), btn: document.getElementById('panel-clock'), btn2: document.getElementById('dock-clock') },
      { el: document.getElementById('tray-panel-top'), btn: document.getElementById('btn-tray-top') },
      { el: document.getElementById('tray-panel-dock'), btn: document.getElementById('btn-tray-dock') },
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
    const hasOpenOverlay = document.querySelector('#app-launcher.open, #quick-settings-panel.open, #notification-center.open, #calendar-panel.open, #tray-panel-top.open, #tray-panel-dock.open, #session-dialog.open');
    const canvas = document.getElementById('wallpaper-canvas');
    if (canvas) {
      canvas.classList.toggle('blurred', !!hasOpenOverlay);
    }
  }

  // =========================================================================
  // Quick Settings & Toggles
  // =========================================================================
  setupQuickToggles() {
    const bindToggle = (id, stateKey, subId, onText, offText, icon, toastTitle) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.classList.toggle('active', !!this.state[stateKey]);
      const sub = subId ? document.getElementById(subId) : null;
      if (sub) sub.textContent = this.state[stateKey] ? onText : offText;
      el.addEventListener('click', () => {
        this.state[stateKey] = !this.state[stateKey];
        el.classList.toggle('active', this.state[stateKey]);
        if (sub) sub.textContent = this.state[stateKey] ? onText : offText;
        this.showToast(toastTitle || el.querySelector('.toggle-title')?.textContent || 'Ayar', this.state[stateKey] ? onText : offText, icon);
      });
    };

    const toggleWifi = document.getElementById('toggle-wifi');
    if (toggleWifi) {
      toggleWifi.addEventListener('click', () => {
        this.state.wifiEnabled = !this.state.wifiEnabled;
        // Uçak modu açıksa kapat
        if (this.state.wifiEnabled) this.state.airplaneMode = false;
        toggleWifi.classList.toggle('active', this.state.wifiEnabled);
        document.getElementById('wifi-sub-text').textContent = this.state.wifiEnabled ? this.state.wifiSsid : "Kapalı";
        const airEl = document.getElementById('toggle-airplane');
        if (airEl) { airEl.classList.toggle('active', this.state.airplaneMode); const as = document.getElementById('airplane-sub-text'); if (as) as.textContent = this.state.airplaneMode ? 'Etkin' : 'Kapalı'; }
        this.showToast("Wi-Fi", this.state.wifiEnabled ? `Bağlandı: ${this.state.wifiSsid}` : "Wi-Fi kapatıldı", "📶");
        this.updateStatusPill();
        this._updateQuickSettingsIcons();
        LinosAPI.toggleWifi();
      });
    }

    const toggleBt = document.getElementById('toggle-bt');
    if (toggleBt) {
      toggleBt.addEventListener('click', () => {
        this.state.bluetoothEnabled = !this.state.bluetoothEnabled;
        if (this.state.bluetoothEnabled) this.state.airplaneMode = false;
        toggleBt.classList.toggle('active', this.state.bluetoothEnabled);
        document.getElementById('bt-sub-text').textContent = this.state.bluetoothEnabled ? "Açık" : "Kapalı";
        const airEl2 = document.getElementById('toggle-airplane');
        if (airEl2) { airEl2.classList.toggle('active', this.state.airplaneMode); const as2 = document.getElementById('airplane-sub-text'); if (as2) as2.textContent = this.state.airplaneMode ? 'Etkin' : 'Kapalı'; }
        this.showToast("Bluetooth", this.state.bluetoothEnabled ? "Bluetooth Açık" : "Bluetooth Kapalı", "🔷");
        this.updateStatusPill();
        this._updateQuickSettingsIcons();
        LinosAPI.toggleBluetooth();
      });
    }

    // Uçak Modu
    bindToggle('toggle-airplane', 'airplaneMode', 'airplane-sub-text', 'Etkin', 'Kapalı', '✈️', 'Uçak Modu');
    const tAir = document.getElementById('toggle-airplane');
    if (tAir) tAir.addEventListener('click', () => {
      if (this.state.airplaneMode) {
        this.state.wifiEnabled = false;
        this.state.bluetoothEnabled = false;
        this.state.hotspotEnabled = false;
      } else {
        this.state.wifiEnabled = true;
        this.state.bluetoothEnabled = true;
      }
      // Wi-Fi / Bluetooth / Hotspot toggle görsellerini güncelle
      const wEl = document.getElementById('toggle-wifi');
      if (wEl) { wEl.classList.toggle('active', this.state.wifiEnabled); const ws = document.getElementById('wifi-sub-text'); if (ws) ws.textContent = this.state.wifiEnabled ? this.state.wifiSsid : 'Kapalı'; }
      const bEl = document.getElementById('toggle-bt');
      if (bEl) { bEl.classList.toggle('active', this.state.bluetoothEnabled); const bs = document.getElementById('bt-sub-text'); if (bs) bs.textContent = this.state.bluetoothEnabled ? 'Açık' : 'Kapalı'; }
      const hEl = document.getElementById('toggle-hotspot');
      if (hEl) { hEl.classList.toggle('active', this.state.hotspotEnabled); const hs = document.getElementById('hotspot-sub-text'); if (hs) hs.textContent = this.state.hotspotEnabled ? (this.state.hotspotSsid || 'Açık') : 'Kapalı'; }
      this.updateStatusPill();
      this._updateQuickSettingsIcons();
      LinosAPI.toggleWifi(); // uçak modu backend'de wifi/bt'yi de kapatır
    });

    // Gece Işığı
    bindToggle('toggle-night', 'nightLightEnabled', 'night-sub-text', 'Etkin', 'Kapalı', '🌙', 'Gece Işığı');

    // Güç Tasarrufu
    bindToggle('toggle-powersave', 'powerSaverEnabled', 'powersave-sub-text', 'Etkin', 'Kapalı', '🌿', 'Güç Tasarrufu');

    // Karanlık Mod (mevcut)
    const toggleDark = document.getElementById('toggle-dark');
    if (toggleDark) {
      toggleDark.addEventListener('click', () => { this.toggleTheme(); });
    }

    // Hotspot
    bindToggle('toggle-hotspot', 'hotspotEnabled', 'hotspot-sub-text', this.state.hotspotSsid || 'Açık', 'Kapalı', '📡', 'Hotspot');
    const tHot = document.getElementById('toggle-hotspot');
    if (tHot) tHot.addEventListener('click', () => {
      this.updateStatusPill();
      this._updateQuickSettingsIcons();
      this.showToast('Hotspot', this.state.hotspotEnabled ? `Hotspot Açık: ${this.state.hotspotSsid}` : 'Hotspot Kapalı', '📡');
    });

    // Ekran Yansıtma
    bindToggle('toggle-mirroring', 'screenMirroringEnabled', 'mirroring-sub-text', 'Etkin', 'Kapalı', '🖥️', 'Ekran Yansıtma');

    // Ekran Kaydı
    const tRec = document.getElementById('toggle-recording');
    if (tRec) {
      tRec.classList.toggle('active', !!this.state.screenRecordingActive);
      const rSub = document.getElementById('recording-sub-text');
      if (rSub) rSub.textContent = this.state.screenRecordingActive ? 'Kaydediliyor' : 'Kapalı';
      tRec.addEventListener('click', () => {
        this.state.screenRecordingActive = !this.state.screenRecordingActive;
        tRec.classList.toggle('active', this.state.screenRecordingActive);
        if (rSub) rSub.textContent = this.state.screenRecordingActive ? 'Kaydediliyor' : 'Kapalı';
        this.showToast('Ekran Kaydı', this.state.screenRecordingActive ? 'Ekran kaydı başlatıldı' : 'Ekran kaydı durduruldu', '🔴');
      });
    }

    // Ekran Görüntüsü (anlık eylem)
    const tShot = document.getElementById('toggle-screenshot');
    if (tShot) {
      tShot.addEventListener('click', () => {
        tShot.classList.add('active');
        setTimeout(() => tShot.classList.remove('active'), 600);
        this.showToast('Ekran Görüntüsü', 'Ekran görüntüsü alındı', '📸');
        if (this.state.systemSounds && this.state.systemSounds.notification) this.playSound('notification');
      });
    }

    this._updateQuickSettingsIcons();
  }

  setVolume(val, showOSD = false) {
    this.state.volume = Math.max(0, Math.min(100, val));
    this.state.isMuted = (val === 0);
    if (showOSD) this.showOSD('volume', val, `Ses: %${val}`);
    this.updateStatusPill();
    // quick settings slider ve yüzde etiketini senkronize et
    const qsVol = document.getElementById('qs-vol-slider');
    const qsVolVal = document.getElementById('qs-vol-value');
    if (qsVol && document.activeElement !== qsVol) qsVol.value = this.state.volume;
    if (qsVolVal) qsVolVal.textContent = `%${this.state.volume}`;
    LinosAPI.setVolume(this.state.volume);
    if (this.settingsApp && this.settingsApp.currentTab === 'sound') {
      const slider = document.getElementById('setting-master-volume');
      const valLabel = document.getElementById('setting-master-volume-val');
      if (slider) slider.value = this.state.volume;
      if (valLabel) valLabel.textContent = `%${this.state.volume}`;
    }
  }

  adjustVolume(delta, showOSD = true) {
    this.setVolume(this.state.volume + delta, showOSD);
  }

  toggleMute(showOSD = false) {
    this.state.isMuted = !this.state.isMuted;
    if (showOSD) this.showOSD('volume', this.state.isMuted ? 0 : this.state.volume, this.state.isMuted ? 'Sessiz' : `Ses: %${this.state.volume}`);
    this.updateStatusPill();
    LinosAPI.toggleMute();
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

  setBrightness(val, showOSD = false) {
    this.state.brightness = Math.max(10, Math.min(100, val));
    if (showOSD) this.showOSD('brightness', this.state.brightness, `Parlaklık: %${this.state.brightness}`);
    const qsBright = document.getElementById('qs-bright-slider');
    const qsBrightVal = document.getElementById('qs-bright-value');
    if (qsBright && document.activeElement !== qsBright) qsBright.value = this.state.brightness;
    if (qsBrightVal) qsBrightVal.textContent = `%${this.state.brightness}`;
    LinosAPI.setBrightness(this.state.brightness);
  }

  adjustBrightness(delta, showOSD = true) {
    this.setBrightness(this.state.brightness + delta, showOSD);
  }

  setPowerProfile(profile) {
    const allowed = ['power-saver', 'balanced', 'performance'];
    if (!allowed.includes(profile)) return;
    this.state.powerProfile = profile;
    try { localStorage.setItem('linos_power_profile', profile); } catch (e) {}
    LinosAPI.setBatteryProfile(profile);
    this.updatePowerProfileEffects(true);
    const labels = { 'power-saver': 'Güç Tasarrufu', 'balanced': 'Dengeli', 'performance': 'Performans' };
    this.showToast('Güç Modu', `${labels[profile]} modu etkin`, profile === 'power-saver' ? '🌿' : profile === 'performance' ? '🚀' : '⚖️');
  }

  updatePowerProfileEffects(showToast = false) {
    const isSaver = this.state.powerProfile === 'power-saver';
    if (isSaver) {
      if (this.state.blurEnabled) {
        this.state.blurEnabled = false;
        this.applyBlur();
      }
      if (this.state.shadowsEnabled) {
        this.state.shadowsEnabled = false;
        this.applyShadows();
      }
      document.body.classList.add('power-saver-active');
    } else {
      document.body.classList.remove('power-saver-active');
    }
  }

  showOSD(type, value, text) {
    const osd = document.getElementById('osd-overlay');
    const osdFill = document.getElementById('osd-fill');
    const osdText = document.getElementById('osd-text');
    const osdIcon = document.getElementById('osd-icon');

    if (!osd || !osdFill) return;

    osdFill.style.width = `${value}%`;
    if (osdText) osdText.textContent = text;
    if (osdIcon) {
      if (type === 'volume') {
        const isMuted = this.state.isMuted || value === 0;
        osdIcon.innerHTML = this._volumeIconSvg(value, isMuted, 18);
      } else {
        osdIcon.textContent = '☀️';
      }
    }

    osd.classList.add('visible');
    clearTimeout(this.osdTimer);
    this.osdTimer = setTimeout(() => {
      osd.classList.remove('visible');
    }, 1400);
  }

  _wifiIconSvg(signal, enabled, size = 15) {
    if (!enabled) {
      return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="19" r="1.6" fill="currentColor" stroke="none" opacity="0.35"/><path d="M8.5 14.8 A5 5 0 0 1 15.5 14.8" opacity="0.2"/><path d="M6 11.2 A8.5 8.5 0 0 1 18 11.2" opacity="0.2"/><path d="M3.5 7.5 A12.5 12.5 0 0 1 20.5 7.5" opacity="0.2"/><line x1="3" y1="21" x2="21" y2="3" stroke-width="1.6"/></svg>`;
    }
    const s = Math.max(0, Math.min(100, signal));
    const op1 = s >= 20 ? 1 : 0.22;
    const op2 = s >= 45 ? 1 : 0.22;
    const op3 = s >= 70 ? 1 : 0.22;
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="19" r="1.6" fill="currentColor" stroke="none"/><path d="M8.5 14.8 A5 5 0 0 1 15.5 14.8" opacity="${op1}"/><path d="M6 11.2 A8.5 8.5 0 0 1 18 11.2" opacity="${op2}"/><path d="M3.5 7.5 A12.5 12.5 0 0 1 20.5 7.5" opacity="${op3}"/></svg>`;
  }

  _bluetoothIconSvg(enabled, size = 15) {
    const op = enabled ? 1 : 0.28;
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="currentColor" aria-hidden="true" style="opacity:${op}"><path d="M17.71 7.71L12 2h-1v7.59L6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 11 13.41V21h1l5.71-5.71-4.3-4.29 4.3-3.29zM13 5.83l2.88 2.88L13 11.59V5.83zm0 7.58l2.88 2.88L13 16.35v-5.76z"/></svg>`;
  }

  _ethernetIconSvg(enabled = true, size = 15) {
    const op = enabled ? 1 : 0.28;
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="opacity:${op}"><rect x="3" y="3" width="18" height="18" rx="2.8"/><path d="M8 7.5h8v4.5H8z"/><path d="M10 7.5v4.5M12 7.5v4.5M14 7.5v4.5"/><path d="M8 12v3.2l2 1.8h4l2-1.8V12"/></svg>`;
  }

  _airplaneIconSvg(size = 15) {
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="currentColor" aria-hidden="true"><path d="M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2l8-2.3 2 8h2l2-8 5 2.3z"/></svg>`;
  }

  _hotspotIconSvg(enabled = true, size = 14) {
    const op = enabled ? 1 : 0.28;
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="opacity:${op}"><circle cx="12" cy="14" r="1.4" fill="currentColor" stroke="none"/><path d="M8.8 10.6 A5 5 0 0 1 15.2 10.6"/><path d="M6.2 8 A8.5 8.5 0 0 1 17.8 8"/><path d="M3.6 4.6 A12.5 12.5 0 0 1 20.4 4.6"/><rect x="9.5" y="16.2" width="5" height="2.8" rx="0.7" fill="none"/></svg>`;
  }

  _volumeIconSvg(volume, isMuted, size = 15) {
    if (isMuted || volume === 0) {
      return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5L6 9H2v6h4l5 5V5z" fill="currentColor" stroke="none" opacity="0.9"/><path d="M11 5L6 9H2v6h4l5 5V5z" fill="none" stroke="currentColor"/><line x1="3" y1="21" x2="21" y2="3" stroke-width="1.6"/></svg>`;
    }
    const v = Math.max(0, Math.min(100, volume));
    const op1 = v >= 1 ? 1 : 0.2;
    const op2 = v > 33 ? 1 : 0.2;
    const op3 = v > 66 ? 1 : 0.2;
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5L6 9H2v6h4l5 5V5z" fill="currentColor" stroke="none"/><path d="M11 5L6 9H2v6h4l5 5V5z" fill="none" stroke="currentColor"/><path d="M14.5 9.2 A5 5 0 0 1 14.5 14.8" opacity="${op1}"/><path d="M16.5 7.5 A8 8 0 0 1 16.5 16.5" opacity="${op2}"/><path d="M18.5 5.5 A12 12 0 0 1 18.5 18.5" opacity="${op3}"/></svg>`;
  }

  _batteryIconSvg(percentage, isCharging, size = 14) {
    const pct = Math.max(0, Math.min(100, percentage));
    let color = 'currentColor';
    if (pct <= 10) color = '#ef4444';
    else if (pct <= 20) color = '#f59e0b';
    else if (isCharging) color = '#10b981';
    const fillW = Math.max(0, (pct / 100) * 11.2);
    const chargingBolt = isCharging ? `<path d="M11.2 9.2l1.6 2.2-1.5 0.6 1.4 2.2-1.6-1.9 1.4-0.5-1.3-2.6z" fill="white" stroke="none"/>` : '';
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="${color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="7" width="16" height="10" rx="2" fill="none"/><rect x="18.6" y="9.5" width="1.9" height="5" rx="0.7" fill="${color}" stroke="none"/><rect x="4" y="9" width="${fillW.toFixed(1)}" height="6" rx="1" fill="${color}" stroke="none" opacity="0.95"/>${chargingBolt}</svg>`;
  }

  _updateQuickSettingsIcons() {
    const wifiEl = document.getElementById('qs-wifi-icon');
    if (wifiEl) wifiEl.innerHTML = this._wifiIconSvg(this.state.wifiSignal, this.state.wifiEnabled, 18);
    const btEl = document.getElementById('qs-bt-icon');
    if (btEl) btEl.innerHTML = this._bluetoothIconSvg(this.state.bluetoothEnabled, 16);
    const hsEl = document.getElementById('qs-hotspot-icon');
    if (hsEl) hsEl.innerHTML = this._hotspotIconSvg(this.state.hotspotEnabled, 16);
  }

  updateStatusPill() {
    const batText = `%${this.state.battery}`;
    const batIconSvg = this._batteryIconSvg(this.state.battery, this.state.isCharging, 16);
    const isAirplane = !!this.state.airplaneMode;

    // Ağ simgesi: uçak modunda gizli, değilse Wi-Fi / Ethernet seçimi
    let netSvg = '';
    if (this.state.wifiEnabled && !isAirplane) {
      netSvg = this._wifiIconSvg(this.state.wifiSignal, true, 15);
    } else if (this.state.ethernetConnected && !isAirplane) {
      netSvg = this._ethernetIconSvg(true, 15);
    } else if (!isAirplane) {
      netSvg = this._wifiIconSvg(0, false, 15);
    }
    const btSvg = this._bluetoothIconSvg(this.state.bluetoothEnabled && !isAirplane, 14);
    const hotspotSvg = this._hotspotIconSvg(true, 14);
    const volSvg = this._volumeIconSvg(this.state.volume, this.state.isMuted, 14);
    const airplaneSvg = this._airplaneIconSvg(14);
    const showHotspot = !!this.state.hotspotEnabled && !isAirplane;

    const topWifi = document.getElementById('pill-wifi-icon');
    const topBt = document.getElementById('pill-bt-icon');
    const topHotspot = document.getElementById('pill-hotspot-icon');
    const topAir = document.getElementById('pill-airplane-icon');
    const topVol = document.getElementById('pill-vol-icon');
    const topBat = document.getElementById('pill-bat-text');
    if (topWifi) { topWifi.innerHTML = netSvg; topWifi.style.display = isAirplane ? 'none' : 'flex'; }
    if (topBt) { topBt.innerHTML = btSvg; topBt.style.display = isAirplane ? 'none' : 'flex'; }
    if (topHotspot) { topHotspot.innerHTML = hotspotSvg; topHotspot.style.display = showHotspot ? 'flex' : 'none'; }
    if (topAir) { topAir.innerHTML = airplaneSvg; topAir.style.display = isAirplane ? 'flex' : 'none'; }
    const topBatIcon = document.getElementById('pill-bat-icon');
    if (topBatIcon) { topBatIcon.innerHTML = batIconSvg; topBatIcon.style.display = 'flex'; }
    if (topVol) topVol.innerHTML = volSvg;
    if (topBat) topBat.textContent = batText;

    const dockWifi = document.getElementById('dock-pill-wifi-icon');
    const dockBt = document.getElementById('dock-pill-bt-icon');
    const dockHotspot = document.getElementById('dock-pill-hotspot-icon');
    const dockAir = document.getElementById('dock-pill-airplane-icon');
    const dockVol = document.getElementById('dock-pill-vol-icon');
    const dockBatIcon = document.getElementById('dock-pill-bat-icon');
    const dockBat = document.getElementById('dock-pill-bat-text');
    if (dockWifi) { dockWifi.innerHTML = netSvg; dockWifi.style.display = isAirplane ? 'none' : 'flex'; }
    if (dockBt) { dockBt.innerHTML = btSvg; dockBt.style.display = isAirplane ? 'none' : 'flex'; }
    if (dockHotspot) { dockHotspot.innerHTML = hotspotSvg; dockHotspot.style.display = showHotspot ? 'flex' : 'none'; }
    if (dockAir) { dockAir.innerHTML = airplaneSvg; dockAir.style.display = isAirplane ? 'flex' : 'none'; }
    if (dockBatIcon) { dockBatIcon.innerHTML = batIconSvg; dockBatIcon.style.display = 'flex'; }
    if (dockVol) dockVol.innerHTML = volSvg;
    if (dockBat) dockBat.textContent = batText;

    // Hızlı ayarlar ses ikonunu da güncelle
    const qsVolIcon = document.getElementById('qs-vol-icon');
    if (qsVolIcon) qsVolIcon.innerHTML = this._volumeIconSvg(this.state.volume, this.state.isMuted, 16);
  }

  // =========================================================================
  // Notifications
  // =========================================================================
  renderNotifications() {
    const list = document.getElementById('notif-list-container');
    const countBadge = document.getElementById('notif-badge-dot');
    const dockCountBadge = document.getElementById('dock-notif-badge-dot');
    if (!list) return;

    list.innerHTML = '';
    if (this.state.notifications.length === 0) {
      list.innerHTML = '<div style="color:var(--text-muted);text-align:center;padding:16px;">Yeni bildirim yok</div>';
      if (countBadge) countBadge.style.display = 'none';
      if (dockCountBadge) dockCountBadge.style.display = 'none';
      return;
    }

    if (countBadge) countBadge.style.display = 'block';
    if (dockCountBadge) dockCountBadge.style.display = 'block';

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
    const initialWidth = saved?.width || (winObj.appId === 'store' ? 840 : (winObj.appId === 'browser' ? 980 : (winObj.appId === 'drivers' ? 940 : (winObj.appId === 'editor' ? 760 : (winObj.appId === 'calculator' ? 384 : (winObj.appId === 'settings' ? 860 : (winObj.appId === 'files' ? 860 : 620)))))));
    const initialHeight = saved?.height || (winObj.appId === 'store' ? 560 : (winObj.appId === 'browser' ? 640 : (winObj.appId === 'drivers' ? 600 : (winObj.appId === 'editor' ? 540 : (winObj.appId === 'calculator' ? 600 : (winObj.appId === 'settings' ? 520 : (winObj.appId === 'files' ? 540 : 440)))))));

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

  unfocusAllWindows() {
    document.querySelectorAll('.linos-window').forEach(w => w.classList.remove('active'));
    this.activeWindowId = null;
  }

  closeWindow(winId) {
    const winObj = this.openWindows.find(w => w.id === winId);
    if (winObj && winObj.appId === 'settings') {
      this.currentSettingsTab = 'home';
      this.settingsSearchQuery = '';
    } else if (winObj && winObj.appId === 'store') {
      this.currentStoreTab = 'discover';
      this.currentStoreAppId = null;
    } else if (winObj && winObj.appId === 'browser' && this.browserApp) {
      this.browserApp.destroy();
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

  syncDesktopWithVFS(sourceOfTruth = 'vfs') {
    if (!this.filesApp || !this.filesApp.vfs) return;
    if (!this.filesApp.vfs['/home/onur/Masaüstü']) {
      this.filesApp.vfs['/home/onur/Masaüstü'] = {
        name: 'Masaüstü',
        icon: '📁',
        isDir: true,
        path: '/home/onur/Masaüstü',
        date: '22 Ağu 2026 14:10',
        items: []
      };
    }
    const desktopFolder = this.filesApp.vfs['/home/onur/Masaüstü'];
    if (!desktopFolder.items) desktopFolder.items = [];

    const { maxRows, maxCols } = this.getDesktopGridMetrics();
    const occupiedSet = new Set();

    if (sourceOfTruth === 'shortcuts') {
      const newVfsItems = [];
      this.desktopShortcuts.forEach(sc => {
        const existingInVfs = desktopFolder.items.find(it => it.id === sc.id || it.path === sc.path || (sc.appId && it.appId === sc.appId) || it.name === sc.name);
        if (existingInVfs) {
          newVfsItems.push(existingInVfs);
        } else if (sc.type === 'folder' || sc.isDir) {
          newVfsItems.push({
            id: sc.id,
            name: sc.name,
            isDir: true,
            icon: '📁',
            path: sc.path || `/home/onur/Masaüstü/${sc.name}`,
            type: 'Klasör',
            date: sc.date || 'Şimdi',
            size: '--'
          });
        } else if (sc.type === 'file' || (!sc.appId && sc.name && sc.name.includes('.'))) {
          newVfsItems.push({
            id: sc.id,
            name: sc.name,
            isDir: false,
            icon: '📄',
            path: sc.path || `/home/onur/Masaüstü/${sc.name}`,
            type: sc.fileType || 'Düz Metin Belgesi',
            date: sc.date || 'Şimdi',
            size: sc.size || '0 B',
            bytes: sc.bytes || 0
          });
        } else {
          const appId = sc.appId || (this.apps.some(a => a.id === sc.id) ? sc.id : null);
          const app = appId ? (this.apps.find(a => a.id === appId) || { name: sc.name || appId, icon: '📦' }) : null;
          const displayName = sc.name || (app ? app.name : sc.id);
          newVfsItems.push({
            id: sc.id,
            appId: appId,
            name: displayName,
            isDir: false,
            isAppShortcut: true,
            icon: app && app.isSvg ? '📦' : (app ? app.icon : '📦'),
            path: `/home/onur/Masaüstü/${displayName}`,
            type: 'Uygulama Kısayolu',
            date: 'Şimdi',
            size: '1.2 KB'
          });
        }
      });
      desktopFolder.items = newVfsItems;
    } else {
      // sourceOfTruth === 'vfs': VFS items is the single source of truth (e.g. after deletion in File Manager)
      const newShortcuts = [];
      desktopFolder.items.forEach(it => {
        const existingSc = this.desktopShortcuts.find(sc => sc.id === it.id || sc.path === it.path || (it.appId && sc.appId === it.appId) || sc.name === it.name);
        if (existingSc) {
          occupiedSet.add(`${existingSc.col},${existingSc.row}`);
          newShortcuts.push(Object.assign({}, existingSc, {
            name: it.name,
            path: it.path,
            isDir: it.isDir,
            type: it.isDir ? 'folder' : (it.appId ? 'app' : 'file')
          }));
        } else {
          const freeSlot = this.findNearestFreeSlot(0, 0, occupiedSet, maxCols, maxRows);
          occupiedSet.add(`${freeSlot.col},${freeSlot.row}`);
          newShortcuts.push({
            id: it.id || ('sc-' + Date.now() + '-' + Math.floor(Math.random() * 1000)),
            name: it.name,
            type: it.isDir ? 'folder' : (it.appId ? 'app' : 'file'),
            appId: it.appId || null,
            path: it.path,
            isDir: it.isDir,
            fileType: it.type,
            size: it.size,
            bytes: it.bytes,
            date: it.date,
            col: freeSlot.col,
            row: freeSlot.row
          });
        }
      });
      this.desktopShortcuts = newShortcuts;
    }

    this.saveDesktopShortcuts();
  }

  createDesktopFolder() {
    let baseName = 'Yeni Klasör';
    let folderName = baseName;
    let counter = 2;

    const desktopFolder = this.filesApp?.vfs['/home/onur/Masaüstü'] || { items: [] };
    const existingNames = new Set([
      ...this.desktopShortcuts.map(s => s.name),
      ...(desktopFolder.items || []).map(it => it.name)
    ]);

    while (existingNames.has(folderName)) {
      folderName = `${baseName} (${counter})`;
      counter++;
    }

    const { maxRows, maxCols } = this.getDesktopGridMetrics();
    let col = 0, row = 0;

    if (this._lastDesktopContextMenuPos) {
      const snap = this.snapToDesktopGrid(this._lastDesktopContextMenuPos.x - 30, this._lastDesktopContextMenuPos.y - 30);
      col = snap.col;
      row = snap.row;
    }

    const occupiedSet = new Set();
    this.desktopShortcuts.forEach(s => occupiedSet.add(`${s.col},${s.row}`));
    const freeSlot = this.findNearestFreeSlot(col, row, occupiedSet, maxCols, maxRows);

    const folderId = 'folder-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
    const folderPath = `/home/onur/Masaüstü/${folderName}`;

    // Add to VFS
    if (this.filesApp && this.filesApp.vfs) {
      if (!this.filesApp.vfs['/home/onur/Masaüstü']) {
        this.filesApp.vfs['/home/onur/Masaüstü'] = { name: 'Masaüstü', icon: '📁', isDir: true, path: '/home/onur/Masaüstü', date: 'Şimdi', items: [] };
      }
      this.filesApp.vfs['/home/onur/Masaüstü'].items.push({
        id: folderId,
        name: folderName,
        isDir: true,
        icon: '📁',
        path: folderPath,
        type: 'Klasör',
        date: 'Şimdi',
        size: '--'
      });
      this.filesApp.vfs[folderPath] = {
        name: folderName,
        icon: '📁',
        isDir: true,
        path: folderPath,
        date: 'Şimdi',
        items: []
      };
    }

    // Add to desktop shortcuts
    this.desktopShortcuts.push({
      id: folderId,
      name: folderName,
      type: 'folder',
      isDir: true,
      path: folderPath,
      col: freeSlot.col,
      row: freeSlot.row
    });

    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();
    if (this.filesApp) {
      this.filesApp.renderFullApp();
    }
    this.showToast('Klasör Oluşturuldu', `"${folderName}" masaüstünde oluşturuldu`, '📁');
  }

  createDesktopDocument() {
    let baseName = 'Yeni Metin Belgesi.txt';
    let docName = baseName;
    let counter = 2;

    const desktopFolder = this.filesApp?.vfs['/home/onur/Masaüstü'] || { items: [] };
    const existingNames = new Set([
      ...this.desktopShortcuts.map(s => s.name),
      ...(desktopFolder.items || []).map(it => it.name)
    ]);

    while (existingNames.has(docName)) {
      docName = `Yeni Metin Belgesi (${counter}).txt`;
      counter++;
    }

    const { maxRows, maxCols } = this.getDesktopGridMetrics();
    let col = 0, row = 0;

    if (this._lastDesktopContextMenuPos) {
      const snap = this.snapToDesktopGrid(this._lastDesktopContextMenuPos.x - 30, this._lastDesktopContextMenuPos.y - 30);
      col = snap.col;
      row = snap.row;
    }

    const occupiedSet = new Set();
    this.desktopShortcuts.forEach(s => occupiedSet.add(`${s.col},${s.row}`));
    const freeSlot = this.findNearestFreeSlot(col, row, occupiedSet, maxCols, maxRows);

    const docId = 'doc-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
    const docPath = `/home/onur/Masaüstü/${docName}`;

    // Add to VFS
    if (this.filesApp && this.filesApp.vfs) {
      if (!this.filesApp.vfs['/home/onur/Masaüstü']) {
        this.filesApp.vfs['/home/onur/Masaüstü'] = { name: 'Masaüstü', icon: '📁', isDir: true, path: '/home/onur/Masaüstü', date: 'Şimdi', items: [] };
      }
      this.filesApp.vfs['/home/onur/Masaüstü'].items.push({
        id: docId,
        name: docName,
        isDir: false,
        icon: '📄',
        path: docPath,
        type: 'Düz Metin Belgesi',
        date: 'Şimdi',
        size: '0 B',
        bytes: 0
      });
    }

    // Add to desktop shortcuts
    this.desktopShortcuts.push({
      id: docId,
      name: docName,
      type: 'file',
      isDir: false,
      path: docPath,
      fileType: 'Düz Metin Belgesi',
      col: freeSlot.col,
      row: freeSlot.row
    });

    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();
    if (this.filesApp) {
      this.filesApp.renderFullApp();
    }
    this.showToast('Belge Oluşturuldu', `"${docName}" masaüstünde oluşturuldu`, '📄');
  }

  setupDesktopDropZone() {
    const targets = [
      document.getElementById('desktop-viewport'),
      document.getElementById('desktop-shortcuts-container')
    ].filter(Boolean);

    targets.forEach(el => {
      el.addEventListener('dragenter', (e) => {
        e.preventDefault();
      });

      el.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
      });

      el.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const dropX = e.clientX - 40;
        const dropY = e.clientY - 40;
        const snap = this.snapToDesktopGrid(dropX, dropY);

        // Case 1: Dragged App from Launcher
        try {
          const raw = e.dataTransfer.getData('text/plain');
          if (raw) {
            const data = JSON.parse(raw);
            if (data && data.type === 'linos-app' && data.appId) {
              this.addDesktopShortcut(data.appId, snap.col, snap.row);
              const launcher = document.getElementById('app-launcher');
              if (launcher) {
                launcher.classList.remove('dragging-to-desktop');
              }
              this.closeLauncher();
              return;
            }
          }
        } catch (err) {}

        // Case 2: Dragged Files/Folders from File Manager (LinOSFiles)
        let fileDragData = this.filesApp?._activeDragData;
        if (!fileDragData) {
          try {
            const raw = e.dataTransfer.getData('application/json') || e.dataTransfer.getData('text/plain');
            if (raw && (raw.startsWith('{') || raw.startsWith('['))) {
              fileDragData = JSON.parse(raw);
            }
          } catch (err) {}
        }

        if (fileDragData && fileDragData.itemIds && fileDragData.sourcePath) {
          const { sourcePath, itemIds } = fileDragData;
          const targetPath = '/home/onur/Masaüstü';

          if (sourcePath === targetPath) {
            this.showToast('Masaüstü', 'Öğe zaten masaüstünde.', '🖥️');
            return;
          }

          const sourceFolder = this.filesApp?.vfs[sourcePath];
          if (!sourceFolder || !sourceFolder.items) return;

          const itemsToMove = sourceFolder.items.filter(it => itemIds.includes(it.id));
          if (itemsToMove.length === 0) return;

          if (!this.filesApp.vfs[targetPath]) {
            this.filesApp.vfs[targetPath] = { name: 'Masaüstü', icon: '📁', isDir: true, path: targetPath, date: 'Şimdi', items: [] };
          }
          const destFolder = this.filesApp.vfs[targetPath];
          if (!destFolder.items) destFolder.items = [];

          // Remove from source
          sourceFolder.items = sourceFolder.items.filter(it => !itemIds.includes(it.id));

          // Add to destination VFS & Desktop
          const { maxRows, maxCols } = this.getDesktopGridMetrics();
          const occupiedSet = new Set();
          this.desktopShortcuts.forEach(s => occupiedSet.add(`${s.col},${s.row}`));

          itemsToMove.forEach((it, idx) => {
            it.path = targetPath + '/' + it.name;
            const existingIdx = destFolder.items.findIndex(d => d.name === it.name);
            if (existingIdx !== -1) {
              it.name = `(Kopya) ${it.name}`;
              it.path = targetPath + '/' + it.name;
            }
            destFolder.items.push(it);

            const targetSlot = this.findNearestFreeSlot(snap.col + idx, snap.row, occupiedSet, maxCols, maxRows);
            occupiedSet.add(`${targetSlot.col},${targetSlot.row}`);

            this.desktopShortcuts.push({
              id: it.id,
              name: it.name,
              type: it.isDir ? 'folder' : (it.appId ? 'app' : 'file'),
              appId: it.appId || null,
              path: it.path,
              isDir: it.isDir,
              fileType: it.type,
              size: it.size,
              bytes: it.bytes,
              date: it.date,
              col: targetSlot.col,
              row: targetSlot.row
            });
          });

          const activeTab = this.filesApp.getActiveTab();
          if (activeTab) activeTab.selectedIds.clear();

          this.saveDesktopShortcuts();
          this.syncDesktopWithVFS('shortcuts');
          this.renderDesktopShortcuts();
          this.filesApp.renderFullApp();

          const count = itemsToMove.length;
          this.showToast('Masaüstüne Taşındı', `${count} öğe masaüstüne taşındı.`, '🖥️');
        }
      });
    });
  }

  renderDesktopShortcuts() {
    const container = document.getElementById('desktop-shortcuts-container');
    if (!container) return;

    container.innerHTML = '';

    this.desktopShortcuts.forEach((item) => {
      const appId = item.appId || (this.apps.some(a => a.id === item.id) ? item.id : null);
      const app = appId ? (this.apps.find(a => a.id === appId) || { name: item.name || appId, icon: '📦' }) : null;
      const displayName = item.name || (app ? app.name : item.id);

      const pos = this.getGridSlotCoordinates(item.col, item.row);
      const shortcutEl = document.createElement('div');
      shortcutEl.className = 'desktop-shortcut-item';
      shortcutEl.dataset.shortcutId = item.id;
      if (appId) shortcutEl.dataset.appId = appId;
      if (item.path) shortcutEl.dataset.path = item.path;
      if (item.isDir) shortcutEl.dataset.isdir = 'true';
      shortcutEl.style.left = `${pos.x}px`;
      shortcutEl.style.top = `${pos.y}px`;

      let iconHtml = '';
      if (item.type === 'folder' || item.isDir) {
        iconHtml = this.filesApp ? this.filesApp._folderSvg(displayName) : `<span style="font-size:32px;">📁</span>`;
      } else if (item.type === 'file' || (!appId && displayName.includes('.'))) {
        const ext = '.' + (displayName.split('.').pop() || '').toLowerCase();
        iconHtml = this.filesApp ? this.filesApp._fileSvg(displayName, ext) : `<span style="font-size:32px;">📄</span>`;
      } else if (app) {
        iconHtml = app.isSvg ? app.icon : `<span>${app.icon}</span>`;
      } else {
        iconHtml = `<span>📄</span>`;
      }

      shortcutEl.innerHTML = `
        <div class="desktop-shortcut-icon">${iconHtml}</div>
        <div class="desktop-shortcut-name">${displayName}</div>
      `;

      // Mouse drag logic (moving around on desktop & dropping onto desktop folders)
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
          shortcutEl.classList.toggle('selected');
        } else {
          if (!wasSelected) {
            document.querySelectorAll('.desktop-shortcut-item').forEach(el => el.classList.remove('selected'));
            shortcutEl.classList.add('selected');
          }
        }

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

          // Check if hovering over another desktop folder
          let hoveredFolderEl = null;
          document.querySelectorAll('.desktop-shortcut-item').forEach(otherEl => {
            if (dragItems.some(d => d.el === otherEl)) return;
            const r = otherEl.getBoundingClientRect();
            if (me.clientX >= r.left && me.clientX <= r.right && me.clientY >= r.top && me.clientY <= r.bottom) {
              const otherScId = otherEl.dataset.shortcutId;
              const otherObj = this.desktopShortcuts.find(s => s.id === otherScId);
              if (otherObj && (otherObj.type === 'folder' || otherObj.isDir)) {
                hoveredFolderEl = otherEl;
              }
            }
          });

          document.querySelectorAll('.desktop-shortcut-item.drag-target-folder').forEach(el => {
            if (el !== hoveredFolderEl) el.classList.remove('drag-target-folder');
          });
          if (hoveredFolderEl) {
            hoveredFolderEl.classList.add('drag-target-folder');
          }
        };

        const onMouseUp = (me) => {
          if (!isMoving) return;
          isMoving = false;
          document.removeEventListener('mousemove', onMouseMove);
          document.removeEventListener('mouseup', onMouseUp);
          document.querySelectorAll('.desktop-shortcut-item.drag-target-folder').forEach(el => el.classList.remove('drag-target-folder'));

          if (!hasMoved) {
            if (!isCtrl && wasSelected) {
              document.querySelectorAll('.desktop-shortcut-item').forEach(el => {
                if (el !== shortcutEl) el.classList.remove('selected');
              });
              shortcutEl.classList.add('selected');
            }
            return;
          }

          // Check if dropped onto a desktop folder!
          let targetFolderEl = null;
          document.querySelectorAll('.desktop-shortcut-item').forEach(otherEl => {
            if (dragItems.some(d => d.el === otherEl)) return;
            const r = otherEl.getBoundingClientRect();
            if (me.clientX >= r.left && me.clientX <= r.right && me.clientY >= r.top && me.clientY <= r.bottom) {
              const otherScId = otherEl.dataset.shortcutId;
              const otherObj = this.desktopShortcuts.find(s => s.id === otherScId);
              if (otherObj && (otherObj.type === 'folder' || otherObj.isDir)) {
                targetFolderEl = otherEl;
              }
            }
          });

          if (targetFolderEl) {
            const targetScId = targetFolderEl.dataset.shortcutId;
            const targetFolderObj = this.desktopShortcuts.find(s => s.id === targetScId);
            if (targetFolderObj) {
              const targetFolderPath = targetFolderObj.path || `/home/onur/Masaüstü/${targetFolderObj.name}`;
              const movingIds = dragItems.map(d => d.scId);
              this.moveDesktopItemsToFolder(movingIds, targetFolderPath, targetFolderObj.name);
              return;
            }
          }

          // Check 2: Released over an open File Manager window!
          const filesWin = document.getElementById('window-files');
          if (filesWin && !filesWin.classList.contains('minimized') && filesWin.style.display !== 'none') {
            const winRect = filesWin.getBoundingClientRect();
            if (me.clientX >= winRect.left && me.clientX <= winRect.right && me.clientY >= winRect.top && me.clientY <= winRect.bottom) {
              let targetFolderPath = null;
              let targetFolderName = 'Klasör';

              const elUnder = document.elementFromPoint(me.clientX, me.clientY);
              const dirEl = elUnder ? elUnder.closest('[data-isdir="true"]') : null;
              const sidebarEl = elUnder ? elUnder.closest('.files-sidebar-item[data-nav]') : null;

              if (dirEl && dirEl.dataset.path) {
                targetFolderPath = dirEl.dataset.path;
                targetFolderName = dirEl.dataset.path.split('/').pop() || 'Klasör';
              } else if (sidebarEl && sidebarEl.dataset.nav) {
                targetFolderPath = sidebarEl.dataset.nav;
                targetFolderName = this.filesApp ? this.filesApp.formatPathLabel(targetFolderPath) : 'Klasör';
              } else if (this.filesApp) {
                const activeTab = this.filesApp.getActiveTab();
                if (activeTab && activeTab.currentPath) {
                  targetFolderPath = activeTab.currentPath;
                  targetFolderName = this.filesApp.formatPathLabel(targetFolderPath);
                }
              }

              if (targetFolderPath && targetFolderPath !== '/home/onur/Masaüstü') {
                const movingIds = dragItems.map(d => d.scId);
                this.moveDesktopItemsToFolder(movingIds, targetFolderPath, targetFolderName);
                return;
              }
            }
          }

          // Otherwise normal drag completed - calculate new positions & prevent overlaps
          const { maxRows, maxCols } = this.getDesktopGridMetrics();
          const anchorSnap = this.snapToDesktopGrid(shortcutEl.offsetLeft, shortcutEl.offsetTop);
          const anchorDItem = dragItems.find(d => d.el === shortcutEl) || dragItems[0];
          const deltaCol = anchorSnap.col - anchorDItem.initCol;
          const deltaRow = anchorSnap.row - anchorDItem.initRow;

          const occupiedSet = new Set();
          const movingScIds = new Set(dragItems.map(d => d.scId));
          this.desktopShortcuts.forEach(s => {
            if (!movingScIds.has(s.id)) {
              occupiedSet.add(`${s.col},${s.row}`);
            }
          });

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
          this.syncDesktopWithVFS('shortcuts');
        };

        document.addEventListener('mousemove', onMouseMove);
        document.addEventListener('mouseup', onMouseUp);
      });

      // Double click opens the item
      shortcutEl.addEventListener('dblclick', (e) => {
        e.stopPropagation();
        document.querySelectorAll('.desktop-shortcut-item').forEach(el => el.classList.remove('selected'));
        this.openDesktopItem(item.id);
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

  openDesktopItem(itemId) {
    const item = this.desktopShortcuts.find(s => s.id === itemId || s.appId === itemId);
    if (!item) {
      if (this.apps.some(a => a.id === itemId)) this.openApp(itemId);
      return;
    }
    if (item.type === 'folder' || item.isDir) {
      this.openApp('files');
      const targetPath = item.path || `/home/onur/Masaüstü/${item.name}`;
      setTimeout(() => {
        if (this.filesApp) {
          this.filesApp.navigateTo(targetPath);
        }
      }, 80);
    } else if (item.type === 'file' || (!item.appId && item.name && item.name.includes('.'))) {
      this.showToast('Dosya Açıldı', `${item.name} açıldı`, '📄');
    } else {
      this.openApp(item.appId || item.id);
    }
  }

  moveDesktopItemsToFolder(itemIds, targetFolderPath, targetFolderName) {
    if (!this.filesApp || !this.filesApp.vfs) return;
    if (!this.filesApp.vfs[targetFolderPath]) {
      this.filesApp.vfs[targetFolderPath] = {
        name: targetFolderName,
        icon: '📁',
        isDir: true,
        path: targetFolderPath,
        date: 'Şimdi',
        items: []
      };
    }
    const destFolder = this.filesApp.vfs[targetFolderPath];
    if (!destFolder.items) destFolder.items = [];

    const desktopFolder = this.filesApp.vfs['/home/onur/Masaüstü'];
    const movingShortcuts = this.desktopShortcuts.filter(s => itemIds.includes(s.id));
    if (movingShortcuts.length === 0) return;

    movingShortcuts.forEach(sc => {
      let itemToMove = desktopFolder ? desktopFolder.items.find(it => it.id === sc.id || it.path === sc.path || (sc.appId && it.appId === sc.appId) || it.name === sc.name) : null;

      if (!itemToMove) {
        if (sc.type === 'folder' || sc.isDir) {
          itemToMove = {
            id: sc.id,
            name: sc.name,
            isDir: true,
            icon: '📁',
            path: `${targetFolderPath}/${sc.name}`,
            type: 'Klasör',
            date: sc.date || 'Şimdi',
            size: '--'
          };
        } else if (sc.type === 'file' || (!sc.appId && sc.name && sc.name.includes('.'))) {
          itemToMove = {
            id: sc.id,
            name: sc.name,
            isDir: false,
            icon: '📄',
            path: `${targetFolderPath}/${sc.name}`,
            type: sc.fileType || 'Düz Metin Belgesi',
            date: sc.date || 'Şimdi',
            size: sc.size || '0 B',
            bytes: sc.bytes || 0
          };
        } else {
          const app = this.apps.find(a => a.id === sc.appId || a.id === sc.id) || { name: sc.name, icon: '📦' };
          itemToMove = {
            id: sc.id,
            appId: sc.appId || sc.id,
            name: sc.name || app.name,
            isDir: false,
            isAppShortcut: true,
            icon: app && app.isSvg ? '📦' : (app ? app.icon : '📦'),
            path: `${targetFolderPath}/${sc.name || app.name}`,
            type: 'Uygulama Kısayolu',
            date: 'Şimdi',
            size: '1.2 KB'
          };
        }
      } else {
        itemToMove.path = `${targetFolderPath}/${itemToMove.name}`;
      }

      const existingIdx = destFolder.items.findIndex(d => d.name === itemToMove.name);
      if (existingIdx !== -1) {
        itemToMove.name = `(Kopya) ${itemToMove.name}`;
        itemToMove.path = `${targetFolderPath}/${itemToMove.name}`;
      }

      destFolder.items.push(itemToMove);

      if (desktopFolder) {
        desktopFolder.items = desktopFolder.items.filter(it => it.id !== itemToMove.id && it.name !== itemToMove.name && (!sc.appId || it.appId !== sc.appId));
      }
    });

    this.desktopShortcuts = this.desktopShortcuts.filter(s => !itemIds.includes(s.id));
    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();
    if (this.filesApp) {
      this.filesApp.renderFullApp();
    }

    const count = movingShortcuts.length;
    this.showToast('Klasöre Taşındı', `${count} öğe "${targetFolderName}" klasörüne taşındı.`, '📁');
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
      type: 'app',
      col,
      row
    });

    this.saveDesktopShortcuts();
    this.syncDesktopWithVFS('shortcuts');
    this.renderDesktopShortcuts();
    if (this.filesApp) {
      this.filesApp.renderFullApp();
    }
    this.showToast('Masaüstü Kısayolu', `${shortcutName} masaüstüne eklendi`, '🖥️');
  }

  removeDesktopShortcut(shortcutId) {
    const sc = this.desktopShortcuts.find(s => s.id === shortcutId || s.appId === shortcutId);
    const name = sc?.name || shortcutId;
    this.desktopShortcuts = this.desktopShortcuts.filter(s => s.id !== shortcutId && s.appId !== shortcutId);
    if (this.filesApp && this.filesApp.vfs && this.filesApp.vfs['/home/onur/Masaüstü']) {
      const desktopFolder = this.filesApp.vfs['/home/onur/Masaüstü'];
      desktopFolder.items = (desktopFolder.items || []).filter(it => it.id !== shortcutId && it.appId !== shortcutId);
    }
    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();
    if (this.filesApp) {
      this.filesApp.renderFullApp();
    }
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
    // Tray paneli açıksa içeriğini canlı güncelle
    const trayTop = document.getElementById('tray-panel-top');
    const trayDock = document.getElementById('tray-panel-dock');
    if ((trayTop && trayTop.classList.contains('open')) || (trayDock && trayDock.classList.contains('open'))) {
      this.renderTrayPanels();
    }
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
      const targetItem = this.desktopShortcuts.find(s => s.id === shortcutId || s.appId === shortcutId) ||
                         this.desktopShortcuts.find(s => s.id === appId || s.appId === appId);
      const isFolder = targetItem && (targetItem.type === 'folder' || targetItem.isDir);
      const isFile = targetItem && (targetItem.type === 'file' || (!targetItem.appId && targetItem.name && targetItem.name.includes('.')));
      const isApp = targetItem && (targetItem.appId || this.apps.some(a => a.id === targetItem.id));

      const selectedItems = Array.from(document.querySelectorAll('.desktop-shortcut-item.selected'));
      const selectedScIds = selectedItems.map(el => el.dataset.shortcutId || el.dataset.appId).filter(Boolean);
      const isMulti = selectedScIds.length > 1 && (selectedScIds.includes(shortcutId) || selectedScIds.includes(appId));
      const targetIds = isMulti ? selectedScIds : (shortcutId ? [shortcutId] : [appId]);
      const targetIdsJson = JSON.stringify(targetIds).replace(/"/g, '&quot;');
      const deleteLabel = isMulti ? `${selectedScIds.length} Öğeyi Sil` : (isFolder ? 'Klasörü Sil' : (isFile ? 'Dosyayı Sil' : 'Kısayolu Sil'));

      const openId = targetItem?.id || shortcutId || appId;
      const hasClipboard = this.clipboard && this.clipboard.items && this.clipboard.items.length > 0;

      itemsHtml = `
        <div class="context-menu-item" onclick="linOS.openDesktopItem('${openId}'); linOS.closeAppContextMenu();">
          <span>${isFolder ? '📁' : (isFile ? '📄' : '🚀')}</span>
          <span>${isFolder ? 'Klasörü Aç' : (isFile ? 'Dosyayı Aç' : 'Uygulamayı Aç')}</span>
        </div>
        ${isApp && appId ? `
          <div class="context-menu-item" onclick="linOS.${isPinned ? 'unpinAppFromDock' : 'pinAppToDock'}('${appId}'); linOS.closeAppContextMenu();">
            <span>📌</span>
            <span>${isPinned ? 'Alt Panelden Kaldır' : 'Alt Panele Sabitle'}</span>
          </div>
        ` : ''}
        <div class="context-menu-separator"></div>
        <div class="context-menu-item" onclick="linOS.clipboardCopyDesktop(); linOS.closeAppContextMenu();">
          <span>📋</span>
          <span>Kopyala</span>
          <span class="context-menu-shortcut">Ctrl+C</span>
        </div>
        <div class="context-menu-item" onclick="linOS.clipboardCutDesktop(); linOS.closeAppContextMenu();">
          <span>✂️</span>
          <span>Kes</span>
          <span class="context-menu-shortcut">Ctrl+X</span>
        </div>
        ${hasClipboard ? `
        <div class="context-menu-item" onclick="linOS.clipboardPasteDesktop(); linOS.closeAppContextMenu();">
          <span>📋</span>
          <span>Yapıştır</span>
          <span class="context-menu-shortcut">Ctrl+V</span>
        </div>
        ` : ''}
        <div class="context-menu-separator"></div>
        <div class="context-menu-item" style="color:var(--color-danger);" onclick="linOS.showDeleteConfirmModal(JSON.parse('${targetIdsJson}')); linOS.closeAppContextMenu();">
          <span>🗑️</span>
          <span>${deleteLabel}</span>
          <span class="context-menu-shortcut">Del</span>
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
    } else if (appId === 'calculator') {
      this.calculatorApp.render(container);
    } else if (appId === 'editor') {
      this.editorApp.render(container);
    } else if (appId === 'browser') {
      this.browserApp.render(container);
    } else if (appId === 'drivers') {
      this.driverManagerApp.render(container);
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
      LinosAPI.session('poweroff');
    });
    document.getElementById('action-reboot')?.addEventListener('click', () => {
      alert("LinOS Yeniden Başlatılıyor...");
      LinosAPI.session('reboot');
    });
    document.getElementById('action-suspend')?.addEventListener('click', () => {
      dialog.classList.remove('open');
      this.updateWallpaperBlur();
      this.showToast("Güç", "Sistem Askıya Alındı", "💤");
      LinosAPI.session('suspend');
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
          return;
        }
      }

      // Desktop Ctrl+C (Kopyala), Ctrl+X (Kes), Ctrl+V (Yapıştır)
      const isCtrl = e.ctrlKey || e.metaKey;
      if (isCtrl && !e.altKey) {
        const key = e.key.toLowerCase();
        const filesWindowActive = this.filesApp && typeof this.filesApp.isFilesWindowActive === 'function' && this.filesApp.isFilesWindowActive();
        const selectedEls = Array.from(document.querySelectorAll('.desktop-shortcut-item.selected'));

        if (!filesWindowActive) {
          if (key === 'c' && selectedEls.length > 0) {
            e.preventDefault();
            this.clipboardCopyDesktop();
          } else if (key === 'x' && selectedEls.length > 0) {
            e.preventDefault();
            this.clipboardCutDesktop();
          } else if (key === 'v') {
            e.preventDefault();
            this.clipboardPasteDesktop();
          }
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

    if (this.filesApp && this.filesApp.vfs && this.filesApp.vfs['/home/onur/Masaüstü']) {
      const desktopFolder = this.filesApp.vfs['/home/onur/Masaüstü'];
      desktopFolder.items = (desktopFolder.items || []).filter(it => !idsToDelete.has(it.id) && !idsToDelete.has(it.appId));
    }

    this.desktopShortcuts = this.desktopShortcuts.filter(s => !idsToDelete.has(s.id) && !idsToDelete.has(s.appId));
    this.saveDesktopShortcuts();
    this.renderDesktopShortcuts();
    if (this.filesApp) {
      this.filesApp.renderFullApp();
    }

    if (count === 1) {
      const appName = firstSc?.name || firstApp?.name || 'Öğe';
      this.showToast('Masaüstünden Kaldırıldı', `${appName} masaüstünden silindi`, '🗑️');
    } else {
      this.showToast('Öğeler Kaldırıldı', `${count} adet öğe masaüstünden silindi`, '🗑️');
    }

    this.hideDeleteConfirmModal();
  }

  // =========================================================================
  // System Clipboard: Copy, Cut, Paste
  // =========================================================================

  /**
   * Copy selected desktop items to clipboard.
   */
  clipboardCopyDesktop() {
    const selectedEls = Array.from(document.querySelectorAll('.desktop-shortcut-item.selected'));
    if (selectedEls.length === 0) return;

    const selectedIds = selectedEls.map(el => el.dataset.shortcutId || el.dataset.appId).filter(Boolean);
    const items = selectedIds.map(id => {
      const sc = this.desktopShortcuts.find(s => s.id === id);
      return sc ? Object.assign({}, sc) : null;
    }).filter(Boolean);

    if (items.length === 0) return;

    this.clipboard = {
      items: items,
      sourcePath: '/home/onur/Masaüstü',
      mode: 'copy',
      sourceType: 'desktop'
    };

    this.showToast('Kopyalandı', `${items.length} öğe panoya kopyalandı`, '📋');
  }

  /**
   * Cut selected desktop items to clipboard.
   */
  clipboardCutDesktop() {
    const selectedEls = Array.from(document.querySelectorAll('.desktop-shortcut-item.selected'));
    if (selectedEls.length === 0) return;

    const selectedIds = selectedEls.map(el => el.dataset.shortcutId || el.dataset.appId).filter(Boolean);
    const items = selectedIds.map(id => {
      const sc = this.desktopShortcuts.find(s => s.id === id);
      return sc ? Object.assign({}, sc) : null;
    }).filter(Boolean);

    if (items.length === 0) return;

    this.clipboard = {
      items: items,
      sourcePath: '/home/onur/Masaüstü',
      mode: 'cut',
      sourceType: 'desktop'
    };

    // Visually mark cut items with reduced opacity
    selectedEls.forEach(el => el.classList.add('clipboard-cut'));

    this.showToast('Kesildi', `${items.length} öğe kesilmek üzere panoya alındı`, '✂️');
  }

  /**
   * Paste clipboard items to the desktop.
   */
  clipboardPasteDesktop() {
    if (!this.clipboard.items || this.clipboard.items.length === 0) {
      this.showToast('Pano Boş', 'Yapıştırılacak öğe yok.', 'ℹ️');
      return;
    }

    const { items, mode, sourceType, sourcePath } = this.clipboard;
    const { maxRows, maxCols } = this.getDesktopGridMetrics();
    const occupiedSet = new Set();
    this.desktopShortcuts.forEach(s => occupiedSet.add(`${s.col},${s.row}`));

    if (sourceType === 'desktop') {
      if (mode === 'cut') {
        // Move items on desktop: remove from old positions and place at new free positions
        const cutIds = new Set(items.map(it => it.id));
        this.desktopShortcuts = this.desktopShortcuts.filter(s => !cutIds.has(s.id));
        // Recalculate occupied
        occupiedSet.clear();
        this.desktopShortcuts.forEach(s => occupiedSet.add(`${s.col},${s.row}`));

        items.forEach(it => {
          const freeSlot = this.findNearestFreeSlot(0, 0, occupiedSet, maxCols, maxRows);
          it.col = freeSlot.col;
          it.row = freeSlot.row;
          occupiedSet.add(`${freeSlot.col},${freeSlot.row}`);
          this.desktopShortcuts.push(it);
        });

        // Clear clipboard after cut-paste
        this.clipboard = { items: [], sourcePath: null, mode: null, sourceType: null };
      } else {
        // Copy: duplicate items with new IDs
        items.forEach(it => {
          const freeSlot = this.findNearestFreeSlot(0, 0, occupiedSet, maxCols, maxRows);
          const newId = 'sc-' + (it.appId || it.id) + '-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
          const copyName = `${it.name} (Kopya)`;
          this.desktopShortcuts.push({
            ...it,
            id: newId,
            name: copyName,
            col: freeSlot.col,
            row: freeSlot.row
          });
          occupiedSet.add(`${freeSlot.col},${freeSlot.row}`);
        });
      }
    } else if (sourceType === 'files') {
      // Pasting from File Manager to Desktop
      items.forEach(vfsItem => {
        const freeSlot = this.findNearestFreeSlot(0, 0, occupiedSet, maxCols, maxRows);
        const newId = 'sc-' + (vfsItem.id || vfsItem.name) + '-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
        this.desktopShortcuts.push({
          id: newId,
          name: vfsItem.name,
          type: vfsItem.isDir ? 'folder' : 'file',
          isDir: vfsItem.isDir,
          icon: vfsItem.icon,
          col: freeSlot.col,
          row: freeSlot.row
        });
        occupiedSet.add(`${freeSlot.col},${freeSlot.row}`);
      });

      if (mode === 'cut' && sourcePath) {
        // Remove items from source folder in VFS
        const sourceFolder = this.filesApp?.vfs?.[sourcePath];
        if (sourceFolder) {
          const cutIds = new Set(items.map(it => it.id));
          sourceFolder.items = (sourceFolder.items || []).filter(it => !cutIds.has(it.id));
        }
        this.clipboard = { items: [], sourcePath: null, mode: null, sourceType: null };
      }
    }

    this.saveDesktopShortcuts();
    this.syncDesktopWithVFS('shortcuts');
    this.renderDesktopShortcuts();
    if (this.filesApp) this.filesApp.renderFullApp();

    // Remove any cut visual markers
    document.querySelectorAll('.clipboard-cut').forEach(el => el.classList.remove('clipboard-cut'));

    this.showToast('Yapıştırıldı', `${items.length} öğe masaüstüne yapıştırıldı`, '📋');
  }

  /**
   * Check if desktop has focus (no window is focused).
   */
  isDesktopFocused() {
    // Desktop is focused if no window is active or the activeWindowId doesn't match any visible window
    if (!this.activeWindowId) return true;
    const activeWin = this.openWindows.find(w => w.id === this.activeWindowId);
    if (!activeWin) return true;
    const winEl = document.getElementById(this.activeWindowId);
    if (!winEl || winEl.style.display === 'none') return true;
    return false;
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

  // =========================================================================
  // Desktop Click Unfocus Engine
  // =========================================================================
  setupDesktopUnfocus() {
    document.addEventListener('mousedown', (e) => {
      // If clicked inside an active window or resize handle, skip
      if (e.target.closest('.linos-window') || e.target.closest('.win-resize-handle')) {
        return;
      }

      // If clicked on top panel, bottom dock, or open system dialogs/menus, skip
      if (
        e.target.closest('#top-panel') ||
        e.target.closest('#bottom-dock') ||
        e.target.closest('#app-launcher') ||
        e.target.closest('#quick-settings-panel') ||
        e.target.closest('#notification-center') ||
        e.target.closest('#app-context-menu') ||
        e.target.closest('#session-dialog') ||
        e.target.closest('#delete-confirm-dialog') ||
        e.target.closest('#toast-container') ||
        e.target.closest('#osd-overlay')
      ) {
        return;
      }

      // Clicking anywhere on desktop (wallpaper, desktop shortcuts container, shortcut items, selection box)
      if (this.activeWindowId) {
        this.unfocusAllWindows();
      }
    }, { capture: false });
  }

  // =========================================================================
  // System-wide Glassmorphic Tooltip Engine
  // =========================================================================
  setupSystemTooltip() {
    let tooltipEl = document.getElementById('linos-tooltip');
    if (!tooltipEl) {
      tooltipEl = document.createElement('div');
      tooltipEl.id = 'linos-tooltip';
      document.body.appendChild(tooltipEl);
    }

    let currentTarget = null;
    let showTimeout = null;
    let hideTimeout = null;
    let isTooltipActive = false;

    const findTooltipTarget = (node) => {
      let cur = node;
      while (cur && cur !== document.body && cur !== document.documentElement) {
        if (cur.hasAttribute && cur.hasAttribute('title') && cur.getAttribute('title').trim()) {
          const rawTitle = cur.getAttribute('title').trim();
          cur.dataset.linosTooltip = rawTitle;
          cur.removeAttribute('title');
          return cur;
        }
        if (cur.dataset && cur.dataset.linosTooltip) {
          return cur;
        }
        if (cur.dataset && cur.dataset.tooltip) {
          cur.dataset.linosTooltip = cur.dataset.tooltip;
          return cur;
        }
        cur = cur.parentElement;
      }
      return null;
    };

    const formatTooltipText = (rawText) => {
      // If text contains hotkey parenthesis like "(Alt + Sol)" or "(F5)" or "(Del)", format shortcut badge
      const match = rawText.match(/^(.*?)(\s*\([A-Za-z0-9\s\+\-\/]+\))$/);
      if (match) {
        const titlePart = match[1];
        const shortcutPart = match[2].trim().replace(/^\(/, '').replace(/\)$/, '');
        return `${titlePart} <span class="tooltip-shortcut">${shortcutPart}</span>`;
      }
      return rawText;
    };

    const showTooltip = (targetEl) => {
      const text = targetEl.dataset.linosTooltip;
      if (!text) return;

      tooltipEl.innerHTML = formatTooltipText(text);

      const rect = targetEl.getBoundingClientRect();
      const tooltipRect = tooltipEl.getBoundingClientRect();

      // Determine above vs below position
      let posX = rect.left + (rect.width / 2) - (tooltipRect.width / 2);
      let posY = rect.top - tooltipRect.height - 8;
      let posClass = 'pos-top';

      if (posY < 10) {
        // Position below if not enough room on top
        posY = rect.bottom + 8;
        posClass = 'pos-bottom';
      }

      // Horizontal screen bounds clamping
      const margin = 8;
      const originalCenterX = rect.left + rect.width / 2;

      if (posX < margin) {
        posX = margin;
      } else if (posX + tooltipRect.width > window.innerWidth - margin) {
        posX = window.innerWidth - tooltipRect.width - margin;
      }

      // Calculate arrow offset relative to tooltip pill
      const relativeArrowX = originalCenterX - posX;
      const clampedArrowX = Math.max(10, Math.min(tooltipRect.width - 10, relativeArrowX));
      const arrowLeft = `${clampedArrowX}px`;

      tooltipEl.style.setProperty('--tooltip-arrow-left', arrowLeft);
      tooltipEl.style.left = `${posX}px`;
      tooltipEl.style.top = `${posY}px`;
      tooltipEl.className = `${posClass} visible`;
      isTooltipActive = true;
    };

    const hideTooltip = (instant = false) => {
      clearTimeout(showTimeout);
      clearTimeout(hideTimeout);
      currentTarget = null;
      if (instant) {
        tooltipEl.classList.remove('visible');
        isTooltipActive = false;
      } else {
        tooltipEl.classList.remove('visible');
        hideTimeout = setTimeout(() => {
          isTooltipActive = false;
        }, 150);
      }
    };

    document.addEventListener('mouseover', (e) => {
      const target = findTooltipTarget(e.target);
      if (!target) {
        if (currentTarget) hideTooltip();
        return;
      }

      if (target === currentTarget) return;

      currentTarget = target;
      clearTimeout(showTimeout);

      // If a tooltip was already active recently, show immediately (0ms), otherwise sleek 180ms delay
      const delay = isTooltipActive ? 0 : 180;
      showTimeout = setTimeout(() => {
        if (currentTarget === target) {
          showTooltip(target);
        }
      }, delay);
    }, { passive: true });

    document.addEventListener('mouseout', (e) => {
      if (currentTarget && !currentTarget.contains(e.relatedTarget)) {
        hideTooltip();
      }
    }, { passive: true });

    document.addEventListener('mousedown', () => hideTooltip(true), { passive: true });
    window.addEventListener('scroll', () => hideTooltip(true), { passive: true, capture: true });
    window.addEventListener('blur', () => hideTooltip(true));
  }
}

// Instantiate LinOS on DOM ready
document.addEventListener('DOMContentLoaded', () => {
  window.linOS = new LinOSShell();
});
