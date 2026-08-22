/**
 * LinOS Files (Modern File Manager) Application Module
 * Featuring multi-tab navigation, marquee multi-selection, 
 * resizable detailed table columns, and customizable view modes.
 */
class LinOSFiles {
  constructor(shell) {
    this.shell = shell;
    this.container = null;
    this.nextTabId = 1;
    this.usbConnected = true;

    // Recycle Bin (Çöp Kutusu) model
    this.TRASH_PATH = 'trash://';
    this.trash = [];
    this.trashCounter = 0;

    // Global DEL key integration (active only when a Files window is focused)
    document.addEventListener('keydown', (e) => this.handleGlobalKeydown(e));

    // Virtual Filesystem Model
    this.vfs = {
      '/home/onur': {
        name: 'Ana Dizin',
        icon: '🏠',
        isDir: true,
        path: '/home/onur',
        date: '22 Ağu 2026 15:40',
        items: [
          { id: 'f-desktop', name: 'Masaüstü', isDir: true, icon: '📁', path: '/home/onur/Masaüstü', type: 'Klasör', date: '22 Ağu 2026 14:10', size: '--' },
          { id: 'f-documents', name: 'Belgeler', isDir: true, icon: '📁', path: '/home/onur/Belgeler', type: 'Klasör', date: '22 Ağu 2026 11:30', size: '--' },
          { id: 'f-downloads', name: 'İndirilenler', isDir: true, icon: '📁', path: '/home/onur/İndirilenler', type: 'Klasör', date: '22 Ağu 2026 15:20', size: '--' },
          { id: 'f-music', name: 'Müzik', isDir: true, icon: '📁', path: '/home/onur/Müzik', type: 'Klasör', date: '20 Ağu 2026 18:00', size: '--' },
          { id: 'f-pictures', name: 'Resimler', isDir: true, icon: '📁', path: '/home/onur/Resimler', type: 'Klasör', date: '22 Ağu 2026 13:00', size: '--' },
          { id: 'f-videos', name: 'Videolar', isDir: true, icon: '📁', path: '/home/onur/Videolar', type: 'Klasör', date: '21 Ağu 2026 21:00', size: '--' },
          { id: 'f-projects', name: 'Projeler', isDir: true, icon: '📁', path: '/home/onur/Projeler', type: 'Klasör', date: '22 Ağu 2026 14:00', size: '--' },
          { id: 'f-readme', name: 'README.md', isDir: false, icon: '📝', path: '/home/onur/README.md', type: 'Markdown Belgesi', date: '22 Ağu 2026 15:00', size: '8.9 KB', bytes: 9120 },
          { id: 'f-config', name: 'config.json', isDir: false, icon: '⚙️', path: '/home/onur/config.json', type: 'JSON Yapılandırma', date: '22 Ağu 2026 14:15', size: '1.6 KB', bytes: 1640 },
          { id: 'f-notes', name: 'notlar.txt', isDir: false, icon: '📄', path: '/home/onur/notlar.txt', type: 'Düz Metin Belgesi', date: '22 Ağu 2026 11:30', size: '3.2 KB', bytes: 3270 }
        ]
      },
      '/home/onur/Masaüstü': {
        name: 'Masaüstü',
        icon: '📁',
        isDir: true,
        path: '/home/onur/Masaüstü',
        date: '22 Ağu 2026 14:10',
        items: [
          { id: 'f-desk-proj', name: 'Proje_Sunumu.pdf', isDir: false, icon: '📕', path: '/home/onur/Masaüstü/Proje_Sunumu.pdf', type: 'PDF Belgesi', date: '22 Ağu 2026 13:45', size: '2.4 MB', bytes: 2516582 },
          { id: 'f-desk-notes', name: 'Masaustu_Notlari.txt', isDir: false, icon: '📄', path: '/home/onur/Masaüstü/Masaustu_Notlari.txt', type: 'Düz Metin Belgesi', date: '22 Ağu 2026 10:20', size: '4.1 KB', bytes: 4198 },
          { id: 'f-desk-wp', name: 'Wallpaper_4K.png', isDir: false, icon: '🖼️', path: '/home/onur/Masaüstü/Wallpaper_4K.png', type: 'PNG Resmi', date: '21 Ağu 2026 18:30', size: '6.8 MB', bytes: 7130316 }
        ]
      },
      '/home/onur/Belgeler': {
        name: 'Belgeler',
        icon: '📄',
        isDir: true,
        path: '/home/onur/Belgeler',
        date: '22 Ağu 2026 11:30',
        items: [
          { id: 'f-doc-arch', name: 'LinOS_Mimarisi.pdf', isDir: false, icon: '📕', path: '/home/onur/Belgeler/LinOS_Mimarisi.pdf', type: 'PDF Belgesi', date: '22 Ağu 2026 09:15', size: '4.8 MB', bytes: 5033164 },
          { id: 'f-doc-finance', name: 'Mali_Rapor_Q3.xlsx', isDir: false, icon: '📊', path: '/home/onur/Belgeler/Mali_Rapor_Q3.xlsx', type: 'Hesap Tablosu', date: '20 Ağu 2026 16:40', size: '1.2 MB', bytes: 1258291 },
          { id: 'f-doc-req', name: 'Sistem_Gereksinimleri.docx', isDir: false, icon: '📄', path: '/home/onur/Belgeler/Sistem_Gereksinimleri.docx', type: 'Word Belgesi', date: '19 Ağu 2026 14:22', size: '850 KB', bytes: 870400 },
          { id: 'f-doc-notes', name: 'toplanti_notlari.txt', isDir: false, icon: '📄', path: '/home/onur/Belgeler/toplanti_notlari.txt', type: 'Düz Metin Belgesi', date: '22 Ağu 2026 12:00', size: '5.6 KB', bytes: 5734 }
        ]
      },
      '/home/onur/İndirilenler': {
        name: 'İndirilenler',
        icon: '📥',
        isDir: true,
        path: '/home/onur/İndirilenler',
        date: '22 Ağu 2026 15:20',
        items: [
          { id: 'f-down-iso', name: 'debian-12.7.0-netinst.iso', isDir: false, icon: '💿', path: '/home/onur/İndirilenler/debian-12.7.0-netinst.iso', type: 'Disk Kalıbı (ISO)', date: '22 Ağu 2026 14:50', size: '628 MB', bytes: 658505728 },
          { id: 'f-down-code', name: 'code_linux_x64.tar.gz', isDir: false, icon: '🗜️', path: '/home/onur/İndirilenler/code_linux_x64.tar.gz', type: 'Arşiv Dosyası', date: '21 Ağu 2026 19:10', size: '98.4 MB', bytes: 103179878 },
          { id: 'f-down-deb', name: 'discord-0.0.55.deb', isDir: false, icon: '📦', path: '/home/onur/İndirilenler/discord-0.0.55.deb', type: 'Debian Paketi', date: '20 Ağu 2026 11:05', size: '88.2 MB', bytes: 92484403 }
        ]
      },
      '/home/onur/Müzik': {
        name: 'Müzik',
        icon: '🎵',
        isDir: true,
        path: '/home/onur/Müzik',
        date: '20 Ağu 2026 18:00',
        items: [
          { id: 'f-mus-1', name: 'Synthwave_Drive.mp3', isDir: false, icon: '🎵', path: '/home/onur/Müzik/Synthwave_Drive.mp3', type: 'MP3 Ses Dosyası', date: '20 Ağu 2026 17:40', size: '8.4 MB', bytes: 8808038 },
          { id: 'f-mus-2', name: 'LinOS_Theme_Track.flac', isDir: false, icon: '🎧', path: '/home/onur/Müzik/LinOS_Theme_Track.flac', type: 'FLAC Kayıpsız Ses', date: '18 Ağu 2026 12:10', size: '34.2 MB', bytes: 35861299 }
        ]
      },
      '/home/onur/Resimler': {
        name: 'Resimler',
        icon: '🖼️',
        isDir: true,
        path: '/home/onur/Resimler',
        date: '22 Ağu 2026 13:00',
        items: [
          { id: 'f-pic-1', name: 'Ekran_Goruntusu_1.png', isDir: false, icon: '🖼️', path: '/home/onur/Resimler/Ekran_Goruntusu_1.png', type: 'PNG Resmi', date: '22 Ağu 2026 12:55', size: '1.8 MB', bytes: 1887436 },
          { id: 'f-pic-2', name: 'LinOS_Logo_Vector.svg', isDir: false, icon: '🎨', path: '/home/onur/Resimler/LinOS_Logo_Vector.svg', type: 'SVG Vektör Grafiği', date: '21 Ağu 2026 15:30', size: '45 KB', bytes: 46080 },
          { id: 'f-pic-3', name: 'Duvar_Kagidi_Debian.jpg', isDir: false, icon: '🖼️', path: '/home/onur/Resimler/Duvar_Kagidi_Debian.jpg', type: 'JPEG Resmi', date: '19 Ağu 2026 16:45', size: '5.2 MB', bytes: 5452595 }
        ]
      },
      '/home/onur/Videolar': {
        name: 'Videolar',
        icon: '🎬',
        isDir: true,
        path: '/home/onur/Videolar',
        date: '21 Ağu 2026 21:00',
        items: [
          { id: 'f-vid-1', name: 'LinOS_Masaustu_Demo.mp4', isDir: false, icon: '🎬', path: '/home/onur/Videolar/LinOS_Masaustu_Demo.mp4', type: 'MP4 Video', date: '21 Ağu 2026 20:45', size: '142 MB', bytes: 148897792 },
          { id: 'f-vid-2', name: 'labwc_Wayland_Kaydi.mkv', isDir: false, icon: '🎥', path: '/home/onur/Videolar/labwc_Wayland_Kaydi.mkv', type: 'Matroska Video', date: '20 Ağu 2026 18:30', size: '85 MB', bytes: 89128960 }
        ]
      },
      '/home/onur/Projeler': {
        name: 'Projeler',
        icon: '📁',
        isDir: true,
        path: '/home/onur/Projeler',
        date: '22 Ağu 2026 14:00',
        items: [
          { id: 'f-proj-shell', name: 'linos_shell', isDir: true, icon: '📁', path: '/home/onur/Projeler/linos_shell', type: 'Klasör', date: '22 Ağu 2026 15:00', size: '--' },
          { id: 'f-proj-build', name: 'build-iso.sh', isDir: false, icon: '📜', path: '/home/onur/Projeler/build-iso.sh', type: 'Shell Betiği', date: '21 Ağu 2026 09:30', size: '12.4 KB', bytes: 12697 },
          { id: 'f-proj-patch', name: 'kernel_6.18_patch.diff', isDir: false, icon: '⚙️', path: '/home/onur/Projeler/kernel_6.18_patch.diff', type: 'Yama / Diff', date: '20 Ağu 2026 16:20', size: '64 KB', bytes: 65536 }
        ]
      },
      '/home/onur/Projeler/linos_shell': {
        name: 'linos_shell',
        icon: '📁',
        isDir: true,
        path: '/home/onur/Projeler/linos_shell',
        date: '22 Ağu 2026 15:00',
        items: [
          { id: 'f-sh-main', name: 'main.py', isDir: false, icon: '🐍', path: '/home/onur/Projeler/linos_shell/main.py', type: 'Python Kaynak Kodu', date: '22 Ağu 2026 14:50', size: '3.5 KB', bytes: 3560 },
          { id: 'f-sh-style', name: 'style.css', isDir: false, icon: '🎨', path: '/home/onur/Projeler/linos_shell/style.css', type: 'CSS Stil Dosyası', date: '22 Ağu 2026 14:40', size: '58 KB', bytes: 59392 }
        ]
      },
      '/': {
        name: 'Sistem Kökü (/)',
        icon: '💽',
        isDir: true,
        path: '/',
        date: '20 Ağu 2026 00:00',
        items: [
          { id: 'sys-bin', name: 'bin', isDir: true, icon: '📁', path: '/bin', type: 'Sistem Klasörü', date: '20 Ağu 2026', size: '--' },
          { id: 'sys-boot', name: 'boot', isDir: true, icon: '📁', path: '/boot', type: 'Sistem Klasörü', date: '20 Ağu 2026', size: '--' },
          { id: 'sys-etc', name: 'etc', isDir: true, icon: '📁', path: '/etc', type: 'Sistem Klasörü', date: '20 Ağu 2026', size: '--' },
          { id: 'sys-home', name: 'home', isDir: true, icon: '📁', path: '/home', type: 'Kullanıcı Klasörü', date: '22 Ağu 2026', size: '--' },
          { id: 'sys-lib', name: 'lib', isDir: true, icon: '📁', path: '/lib', type: 'Sistem Klasörü', date: '20 Ağu 2026', size: '--' },
          { id: 'sys-opt', name: 'opt', isDir: true, icon: '📁', path: '/opt', type: 'Uygulama Klasörü', date: '20 Ağu 2026', size: '--' },
          { id: 'sys-usr', name: 'usr', isDir: true, icon: '📁', path: '/usr', type: 'Sistem Klasörü', date: '20 Ağu 2026', size: '--' },
          { id: 'sys-var', name: 'var', isDir: true, icon: '📁', path: '/var', type: 'Değişken Veri Klasörü', date: '22 Ağu 2026', size: '--' }
        ]
      },
      '/media/usb': {
        name: 'Kingston USB (32 GB)',
        icon: '💾',
        isDir: true,
        path: '/media/usb',
        date: '18 Ağu 2026 10:00',
        items: [
          { id: 'usb-f1', name: 'Yedekler_2026', isDir: true, icon: '📁', path: '/media/usb/Yedekler_2026', type: 'Klasör', date: '15 Ağu 2026', size: '--' },
          { id: 'usb-f2', name: 'Debian_Trixie_Live.iso', isDir: false, icon: '💿', path: '/media/usb/Debian_Trixie_Live.iso', type: 'Disk Kalıbı', date: '18 Ağu 2026', size: '3.8 GB', bytes: 4080218931 },
          { id: 'usb-f3', name: 'Belgelerim.zip', isDir: false, icon: '🗜️', path: '/media/usb/Belgelerim.zip', type: 'ZIP Arşivi', date: '12 Ağu 2026', size: '145 MB', bytes: 152043520 }
        ]
      }
    };

    // Tab System State
    this.tabs = [
      this.createNewTabState('/home/onur')
    ];
    this.activeTabId = this.tabs[0].id;
  }

  createNewTabState(initialPath = '/home/onur') {
    const id = `tab-${this.nextTabId++}`;
    const vfsItem = this.vfs[initialPath] || this.vfs['/home/onur'];
    return {
      id: id,
      title: vfsItem.name || 'Ana Dizin',
      icon: vfsItem.icon || '🏠',
      currentPath: initialPath,
      history: [initialPath],
      historyIndex: 0,
      selectedIds: new Set(),
      searchQuery: '',
      viewMode: 'grid', // 'grid' | 'list' | 'details'
      iconSize: 'medium', // 'small' | 'medium' | 'large'
      sortBy: 'name', // 'name' | 'date' | 'type' | 'size'
      sortOrder: 'asc', // 'asc' | 'desc'
      columnWidths: {
        name: 240,
        date: 160,
        type: 140,
        size: 100
      }
    };
  }

  getActiveTab() {
    return this.tabs.find(t => t.id === this.activeTabId) || this.tabs[0];
  }

  render(container) {
    this.container = container;
    this.renderFullApp();
  }

  renderFullApp() {
    if (!this.container) return;
    const activeTab = this.getActiveTab();
    const isTrash = activeTab.currentPath === this.TRASH_PATH;
    const currentFolder = this.vfs[activeTab.currentPath] || { name: 'Dizin', icon: '📁', items: [] };

    // Filter items by search
    let items = currentFolder.items || [];
    if (activeTab.searchQuery) {
      const q = activeTab.searchQuery.toLowerCase();
      items = items.filter(it => it.name.toLowerCase().includes(q));
    }

    // Sort items (folders always on top)
    items = [...items].sort((a, b) => {
      if (a.isDir && !b.isDir) return -1;
      if (!a.isDir && b.isDir) return 1;

      let valA = a[activeTab.sortBy];
      let valB = b[activeTab.sortBy];

      if (activeTab.sortBy === 'size') {
        valA = a.bytes || 0;
        valB = b.bytes || 0;
      }

      let cmp = 0;
      if (typeof valA === 'string') {
        cmp = valA.localeCompare(valB, 'tr');
      } else {
        cmp = (valA > valB) ? 1 : ((valA < valB) ? -1 : 0);
      }

      return activeTab.sortOrder === 'desc' ? -cmp : cmp;
    });

    this.container.innerHTML = `
      <div class="files-app-root">
        <!-- 1. Tabs Bar -->
        <div class="files-tabs-bar">
          <div class="files-tabs-list">
            ${this.tabs.map(tab => `
              <div class="files-tab ${tab.id === this.activeTabId ? 'active' : ''}" data-tab-id="${tab.id}" title="${tab.currentPath}">
                <span class="files-tab-icon">${this.getTabIconSvg(tab)}</span>
                <span class="files-tab-title">${tab.title}</span>
                <button class="files-tab-close" data-close-tab="${tab.id}" title="Sekmeyi Kapat">${this._outlineIcon('close', 11)}</button>
              </div>
            `).join('')}
          </div>
          <button class="files-tab-add" id="btn-files-add-tab" title="Yeni Sekme Ekle (Ana Dizin)">${this._outlineIcon('plus', 14)}</button>
        </div>

        <!-- 2. Navigation & Actions Toolbar -->
        <div class="files-nav-toolbar">
          <div class="files-nav-group">
            <button class="files-nav-btn" id="btn-files-back" ${activeTab.historyIndex <= 0 ? 'disabled' : ''} title="Geri (Alt + Sol)">
              ${this._outlineIcon('back', 15)}
            </button>
            <button class="files-nav-btn" id="btn-files-forward" ${activeTab.historyIndex >= activeTab.history.length - 1 ? 'disabled' : ''} title="İleri (Alt + Sağ)">
              ${this._outlineIcon('forward', 15)}
            </button>
            <button class="files-nav-btn" id="btn-files-up" ${(activeTab.currentPath === '/' || isTrash) ? 'disabled' : ''} title="Üst Dizin (Alt + Yukarı)">
              ${this._outlineIcon('up', 15)}
            </button>
            <button class="files-nav-btn" id="btn-files-reload" title="Yenile (F5)">
              ${this._outlineIcon('reload', 15)}
            </button>
            <button class="files-nav-btn" id="btn-files-home" title="Klasör Ana Sayfası">
              ${this._outlineIcon('home', 15)}
            </button>
          </div>

          ${!isTrash ? `
          <div class="files-nav-group">
            <button class="files-nav-btn files-action-danger" id="btn-files-delete" ${activeTab.selectedIds.size === 0 ? 'disabled' : ''} title="Seçilenleri Çöp Kutusuna Taşı (Del)">
              ${this._outlineIcon('trash', 14)}
              <span>Sil</span>
            </button>
          </div>
          ` : ''}

          <!-- Breadcrumbs Address Bar -->
          <div class="files-breadcrumb-container" id="files-breadcrumb-bar">
            ${this.renderBreadcrumbs(activeTab.currentPath)}
          </div>

          <!-- Live Search Input -->
          <div class="files-search-box">
            <input type="text" class="files-search-input" id="files-search-input" placeholder="Dosyalarda ara..." value="${activeTab.searchQuery}" />
            <span class="files-search-icon">${this._outlineIcon('search', 13)}</span>
          </div>

          <!-- View & Size Switchers -->
          <div class="files-view-controls">
            <button class="files-view-btn ${activeTab.viewMode === 'grid' ? 'active' : ''}" id="btn-view-grid" title="Izgara Görünümü">${this._outlineIcon('grid', 14)}</button>
            <button class="files-view-btn ${activeTab.viewMode === 'list' ? 'active' : ''}" id="btn-view-list" title="Düz Liste Görünümü">${this._outlineIcon('list', 14)}</button>
            <button class="files-view-btn ${activeTab.viewMode === 'details' ? 'active' : ''}" id="btn-view-details" title="Ayrıntılı Liste Görünümü">${this._outlineIcon('details', 14)}</button>
            <div class="files-divider-vertical"></div>
            <button class="files-view-btn files-size-cycle-btn" id="btn-size-cycle" title="Simge Boyutu: ${activeTab.iconSize === 'small' ? 'Küçük (S)' : (activeTab.iconSize === 'large' ? 'Büyük (L)' : 'Orta (M)')} (Değiştirmek için tıkla)">
              <span class="files-size-pill">${activeTab.iconSize === 'small' ? 'S' : (activeTab.iconSize === 'large' ? 'L' : 'M')}</span>
            </button>
          </div>
        </div>

        <!-- 3. Main Layout: Sidebar & Content -->
        <div class="files-main-layout">
          <!-- Sidebar Navigation -->
          <div class="files-sidebar">
            <!-- Kısayollar Bölümü -->
            <div class="files-sidebar-section-title">Kısayollar</div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/home/onur' ? 'active' : ''}" data-nav="/home/onur">
              <div class="files-sidebar-item-left">${this._outlineIcon('home', 15)} <span>Ana Dizin</span></div>
            </div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/home/onur/Masaüstü' ? 'active' : ''}" data-nav="/home/onur/Masaüstü">
              <div class="files-sidebar-item-left">${this._outlineIcon('desktop', 15)} <span>Masaüstü</span></div>
            </div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/home/onur/Belgeler' ? 'active' : ''}" data-nav="/home/onur/Belgeler">
              <div class="files-sidebar-item-left">${this._outlineIcon('documents', 15)} <span>Belgeler</span></div>
            </div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/home/onur/İndirilenler' ? 'active' : ''}" data-nav="/home/onur/İndirilenler">
              <div class="files-sidebar-item-left">${this._outlineIcon('downloads', 15)} <span>İndirilenler</span></div>
            </div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/home/onur/Müzik' ? 'active' : ''}" data-nav="/home/onur/Müzik">
              <div class="files-sidebar-item-left">${this._outlineIcon('music', 15)} <span>Müzik</span></div>
            </div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/home/onur/Resimler' ? 'active' : ''}" data-nav="/home/onur/Resimler">
              <div class="files-sidebar-item-left">${this._outlineIcon('pictures', 15)} <span>Resimler</span></div>
            </div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/home/onur/Videolar' ? 'active' : ''}" data-nav="/home/onur/Videolar">
              <div class="files-sidebar-item-left">${this._outlineIcon('videos', 15)} <span>Videolar</span></div>
            </div>
            <div class="files-sidebar-item ${isTrash ? 'active' : ''}" data-nav="${this.TRASH_PATH}">
              <div class="files-sidebar-item-left">${this._outlineIcon('trash', 15)} <span>Çöp Kutusu</span></div>
              ${this.trash.length > 0 ? `<span class="files-trash-badge">${this.trash.length}</span>` : ''}
            </div>

            <!-- Sistem & Depolama Bölümü -->
            <div class="files-sidebar-section-title" style="margin-top:10px;">Sistem</div>
            <div class="files-sidebar-item ${activeTab.currentPath === '/' ? 'active' : ''}" data-nav="/">
              <div class="files-sidebar-item-left">${this._outlineIcon('drive', 15)} <span>Sistem (SSD 512GB)</span></div>
            </div>
            ${this.usbConnected ? `
              <div class="files-sidebar-item ${activeTab.currentPath === '/media/usb' ? 'active' : ''}" data-nav="/media/usb">
                <div class="files-sidebar-item-left">${this._outlineIcon('usb', 15)} <span>Kingston USB 32GB</span></div>
                <button class="files-eject-btn" id="btn-eject-usb" title="Sürücüyü Güvenle Çıkar">${this._outlineIcon('eject', 12)}</button>
              </div>
            ` : ''}
          </div>

          <!-- Files Content View -->
          <div class="files-view-container">
            <div class="files-content-scroll" id="files-content-scroll">
              ${isTrash ? this.renderTrashView(activeTab) : this.renderViewContent(items, activeTab)}
            </div>

            <!-- Status Bar -->
            <div class="files-statusbar">
              <div class="files-statusbar-left">
                ${isTrash
                  ? `<span>${this._outlineIcon('trash', 13)} ${this.trash.length} öğe çöpte</span>`
                  : `<span>${items.length} öğe</span>`}
                ${activeTab.selectedIds.size > 0 ? `<span>• <b>${activeTab.selectedIds.size}</b> seçildi</span>` : ''}
              </div>
              <div class="files-statusbar-right">
                ${isTrash
                  ? `<span>Silinme tarihi en yeni öğe üstte görünür</span>`
                  : `<span>Boş Alan: 342 GB / 512 GB (ext4)</span>`}
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    this.setupEventListeners();
  }

  renderBreadcrumbs(currentPath) {
    if (currentPath === this.TRASH_PATH) {
      return `<div class="files-breadcrumb-item active" data-path="${this.TRASH_PATH}">${this._outlineIcon('trash', 14)} <span>Çöp Kutusu</span></div>`;
    }
    if (currentPath === '/home/onur') {
      return `<div class="files-breadcrumb-item active" data-path="/home/onur">${this._outlineIcon('home', 14)} <span>Ana Dizin</span></div>`;
    }
    if (currentPath === '/') {
      return `<div class="files-breadcrumb-item active" data-path="/">${this._outlineIcon('drive', 14)} <span>Sistem Kökü</span></div>`;
    }

    const parts = currentPath.split('/').filter(Boolean);
    let cumulative = '';
    let html = '';

    parts.forEach((p, idx) => {
      cumulative += '/' + p;
      const isLast = idx === parts.length - 1;
      let label = p;
      let icon = '';
      if (p === 'home') return; // skip redundant intermediate home
      if (p === 'onur') {
        label = 'Ana Dizin';
        icon = this._outlineIcon('home', 14) + ' ';
      }

      html += `
        <div class="files-breadcrumb-item ${isLast ? 'active' : ''}" data-path="${cumulative}">
          ${icon}<span>${label}</span>
        </div>
        ${!isLast ? `<span class="files-breadcrumb-sep">${this._outlineIcon('chevron-right', 12)}</span>` : ''}
      `;
    });

    return html;
  }

  renderViewContent(items, activeTab) {
    if (items.length === 0) {
      return `
        <div class="files-empty-state">
          <div style="font-size:38px;opacity:0.65;display:flex;align-items:center;justify-content:center;">${this._outlineIcon('folder', 48)}</div>
          <div style="font-size:14px;font-weight:600;">Bu klasör boş</div>
          <div style="font-size:11.5px;color:var(--text-secondary);">Yeni dosya eklemek için sürükleyip bırakabilirsiniz.</div>
        </div>
      `;
    }

    const isItemCut = (itemId) => this.shell?.clipboard?.mode === 'cut' && (this.shell?.clipboard?.items || []).some(it => it.id === itemId);

    if (activeTab.viewMode === 'grid') {
      const colWidths = { small: '85px', medium: '105px', large: '135px' };
      const width = colWidths[activeTab.iconSize] || '105px';
      return `
        <div class="files-grid-wrap size-${activeTab.iconSize}" style="--grid-col-width: ${width};">
          ${items.map(item => `
            <div class="files-item-card size-${activeTab.iconSize} ${activeTab.selectedIds.has(item.id) ? 'selected' : ''} ${isItemCut(item.id) ? 'clipboard-cut' : ''}" 
                 data-item-id="${item.id}" 
                 data-path="${item.path}" 
                 data-isdir="${item.isDir}">
              <div class="files-item-icon size-${activeTab.iconSize}">${this.getFileIconSvg(item)}</div>
              <div class="files-item-name" title="${item.name}">${item.name}</div>
            </div>
          `).join('')}
        </div>
      `;
    } else if (activeTab.viewMode === 'list') {
      return `
        <div class="files-list-wrap size-${activeTab.iconSize}">
          ${items.map(item => `
            <div class="files-list-row size-${activeTab.iconSize} ${activeTab.selectedIds.has(item.id) ? 'selected' : ''} ${isItemCut(item.id) ? 'clipboard-cut' : ''}" 
                 data-item-id="${item.id}" 
                 data-path="${item.path}" 
                 data-isdir="${item.isDir}">
              <div class="files-list-icon size-${activeTab.iconSize}">${this.getFileIconSvg(item)}</div>
              <div class="files-list-name" title="${item.name}">${item.name}</div>
              <div class="files-list-size" style="font-size:11px;color:var(--text-muted);">${item.size}</div>
            </div>
          `).join('')}
        </div>
      `;
    } else {
      // Detailed Table View with Resizable Columns
      const w = activeTab.columnWidths;
      const getSortIndicator = (col) => {
        if (activeTab.sortBy !== col) return '';
        return activeTab.sortOrder === 'asc' ? ' ▲' : ' ▼';
      };

      return `
        <div class="files-details-table size-${activeTab.iconSize}">
          <div class="details-table-header">
            <div class="details-th" data-col="name" style="width: ${w.name}px; flex-shrink:0;">
              <span>İsim ${getSortIndicator('name')}</span>
              <div class="col-resizer" data-resizer="name"></div>
            </div>
            <div class="details-th" data-col="date" style="width: ${w.date}px; flex-shrink:0;">
              <span>Değiştirme Tarihi ${getSortIndicator('date')}</span>
              <div class="col-resizer" data-resizer="date"></div>
            </div>
            <div class="details-th" data-col="type" style="width: ${w.type}px; flex-shrink:0;">
              <span>Tür ${getSortIndicator('type')}</span>
              <div class="col-resizer" data-resizer="type"></div>
            </div>
            <div class="details-th" data-col="size" style="width: ${w.size}px; flex: 1;">
              <span>Boyut ${getSortIndicator('size')}</span>
            </div>
          </div>
          <div class="details-table-body">
            ${items.map(item => `
              <div class="details-table-row size-${activeTab.iconSize} ${activeTab.selectedIds.has(item.id) ? 'selected' : ''} ${isItemCut(item.id) ? 'clipboard-cut' : ''}" 
                   data-item-id="${item.id}" 
                   data-path="${item.path}" 
                   data-isdir="${item.isDir}">
                <div class="details-td details-td-name" style="width: ${w.name}px; flex-shrink:0;">
                  <span class="files-td-icon size-${activeTab.iconSize}">${this.getFileIconSvg(item)}</span>
                  <span title="${item.name}">${item.name}</span>
                </div>
                <div class="details-td" style="width: ${w.date}px; flex-shrink:0;">${item.date}</div>
                <div class="details-td" style="width: ${w.type}px; flex-shrink:0;">${item.type}</div>
                <div class="details-td" style="width: ${w.size}px; flex: 1;">${item.size}</div>
              </div>
            `).join('')}
          </div>
        </div>
      `;
    }
  }

  setupEventListeners() {
    if (!this.container) return;
    const activeTab = this.getActiveTab();

    // 1. Tab Switching & Tab Actions
    this.container.querySelectorAll('.files-tab').forEach(tabEl => {
      tabEl.addEventListener('click', (e) => {
        if (e.target.closest('.files-tab-close')) return;
        const tabId = tabEl.dataset.tabId;
        this.activeTabId = tabId;
        this.renderFullApp();
      });
    });

    this.container.querySelectorAll('.files-tab-close').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const tabId = btn.dataset.closeTab;
        this.closeTab(tabId);
      });
    });

    this.container.querySelector('#btn-files-add-tab')?.addEventListener('click', () => {
      this.addNewTab('/home/onur');
    });

    // 2. Navigation Buttons
    this.container.querySelector('#btn-files-back')?.addEventListener('click', () => {
      if (activeTab.historyIndex > 0) {
        activeTab.historyIndex--;
        activeTab.currentPath = activeTab.history[activeTab.historyIndex];
        this.updateTabMetadata(activeTab);
        this.renderFullApp();
      }
    });

    this.container.querySelector('#btn-files-forward')?.addEventListener('click', () => {
      if (activeTab.historyIndex < activeTab.history.length - 1) {
        activeTab.historyIndex++;
        activeTab.currentPath = activeTab.history[activeTab.historyIndex];
        this.updateTabMetadata(activeTab);
        this.renderFullApp();
      }
    });

    this.container.querySelector('#btn-files-up')?.addEventListener('click', () => {
      if (activeTab.currentPath !== '/') {
        const parts = activeTab.currentPath.split('/').filter(Boolean);
        parts.pop();
        const parentPath = parts.length === 0 ? '/' : '/' + parts.join('/');
        this.navigateTo(parentPath);
      }
    });

    this.container.querySelector('#btn-files-reload')?.addEventListener('click', () => {
      this.shell.showToast('Dosya Yöneticisi', 'Dizin içeriği yenilendi', '🔄');
      this.renderFullApp();
    });

    this.container.querySelector('#btn-files-home')?.addEventListener('click', () => {
      this.navigateTo('/home/onur');
    });

    // 3. Breadcrumbs Clicking
    this.container.querySelectorAll('.files-breadcrumb-item').forEach(b => {
      b.addEventListener('click', () => {
        const p = b.dataset.path;
        if (p) this.navigateTo(p);
      });
    });

    // 4. Live Search Input
    const searchInput = this.container.querySelector('#files-search-input');
    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        activeTab.searchQuery = e.target.value;
        this.renderFullApp();
        // keep focus & cursor pos
        const newInp = this.container.querySelector('#files-search-input');
        if (newInp) {
          newInp.focus();
          newInp.setSelectionRange(newInp.value.length, newInp.value.length);
        }
      });
    }

    // 5. View Mode Switchers
    this.container.querySelector('#btn-view-grid')?.addEventListener('click', () => {
      activeTab.viewMode = 'grid';
      this.renderFullApp();
    });
    this.container.querySelector('#btn-view-list')?.addEventListener('click', () => {
      activeTab.viewMode = 'list';
      this.renderFullApp();
    });
    this.container.querySelector('#btn-view-details')?.addEventListener('click', () => {
      activeTab.viewMode = 'details';
      this.renderFullApp();
    });

    // 6. Icon Size Cycle Switcher (S -> M -> L -> S)
    this.container.querySelector('#btn-size-cycle')?.addEventListener('click', () => {
      const cycle = { small: 'medium', medium: 'large', large: 'small' };
      activeTab.iconSize = cycle[activeTab.iconSize] || 'medium';
      this.renderFullApp();
    });

    // 7. Sidebar Navigation Items
    this.container.querySelectorAll('.files-sidebar-item').forEach(itemEl => {
      itemEl.addEventListener('click', (e) => {
        if (e.target.closest('#btn-eject-usb')) return;
        const p = itemEl.dataset.nav;
        if (p) this.navigateTo(p);
      });
    });

    this.container.querySelector('#btn-eject-usb')?.addEventListener('click', (e) => {
      e.stopPropagation();
      this.usbConnected = false;
      if (activeTab.currentPath.startsWith('/media/usb')) {
        this.navigateTo('/home/onur');
      } else {
        this.renderFullApp();
      }
      this.shell.showToast('USB Depolama Çıkarıldı', 'Kingston USB aygıtı güvenle çıkarıldı.', '💾');
    });

    // 8. Sorting in Details Table
    this.container.querySelectorAll('.details-th').forEach(th => {
      th.addEventListener('click', (e) => {
        if (e.target.closest('.col-resizer')) return;
        const col = th.dataset.col;
        if (activeTab.sortBy === col) {
          activeTab.sortOrder = activeTab.sortOrder === 'asc' ? 'desc' : 'asc';
        } else {
          activeTab.sortBy = col;
          activeTab.sortOrder = 'asc';
        }
        this.renderFullApp();
      });
    });

    // 9. Resizable Columns in Details Table
    this.setupColumnResizers(activeTab);

    // 10. Item Single-Click Selection & Double-Click Navigation / Opening
    const itemElements = this.container.querySelectorAll('[data-item-id]');
    itemElements.forEach(el => {
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        const itemId = el.dataset.itemId;
        const isCtrl = e.ctrlKey || e.metaKey;

        if (isCtrl) {
          if (activeTab.selectedIds.has(itemId)) {
            activeTab.selectedIds.delete(itemId);
          } else {
            activeTab.selectedIds.add(itemId);
          }
        } else {
          activeTab.selectedIds.clear();
          activeTab.selectedIds.add(itemId);
        }
        this.renderFullApp();
      });

      el.addEventListener('dblclick', (e) => {
        e.stopPropagation();
        if (el.dataset.trashId) return; // Trash rows are not opened
        const isDir = el.dataset.isdir === 'true';
        const path = el.dataset.path;
        if (isDir) {
          this.navigateTo(path);
        } else {
          const fileName = el.querySelector('.files-item-name, .files-list-name, .details-td-name span:last-child')?.textContent || 'Dosya';
          this.shell.showToast('Dosya Açıldı', `${fileName} başlatıldı`, '📄');
        }
      });

      // Item Right-Click Context Menu
      el.addEventListener('contextmenu', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const itemId = el.dataset.itemId;
        const currentFolder = this.vfs[activeTab.currentPath];
        const itemObj = (currentFolder?.items || []).find(it => it.id === itemId);
        this.showFilesContextMenu(e, itemObj || { id: itemId, isDir: el.dataset.isdir === 'true', path: el.dataset.path });
      });
    });

    // 10b. Delete toolbar button (normal view)
    this.container.querySelector('#btn-files-delete')?.addEventListener('click', () => {
      this.deleteSelectedItems();
    });

    // 10c. Trash top-bar bulk actions
    this.container.querySelector('#btn-trash-restore-all')?.addEventListener('click', () => {
      this.restoreAllTrash();
    });
    this.container.querySelector('#btn-trash-clear-all')?.addEventListener('click', () => {
      this.emptyTrash();
    });

    // 11. Empty Space Click -> Clear Selection & Right-Click Context Menu
    const contentScroll = this.container.querySelector('#files-content-scroll');
    if (contentScroll) {
      contentScroll.addEventListener('click', (e) => {
        if (!e.target.closest('[data-item-id]')) {
          activeTab.selectedIds.clear();
          this.renderFullApp();
        }
      });

      contentScroll.addEventListener('contextmenu', (e) => {
        if (e.target.closest('[data-item-id]')) return;
        e.preventDefault();
        e.stopPropagation();
        this.showFilesContextMenu(e, null);
      });

      // 12. Rubberband / Marquee Multi-Selection Box
      this.setupMarqueeSelection(contentScroll, activeTab);
    }

    // 13. Drag and Drop File/Folder Moving
    this.setupDragAndDrop(activeTab);
  }

  setupDragAndDrop(activeTab) {
    if (!this.container) return;

    const extractDragData = (e) => {
      if (this._activeDragData) return this._activeDragData;
      try {
        const raw = e && e.dataTransfer ? (e.dataTransfer.getData('application/json') || e.dataTransfer.getData('text/plain')) : null;
        if (raw && (raw.trim().startsWith('{') || raw.trim().startsWith('['))) {
          return JSON.parse(raw);
        }
      } catch (err) {}
      if (activeTab.selectedIds && activeTab.selectedIds.size > 0) {
        return {
          sourcePath: activeTab.currentPath,
          itemIds: Array.from(activeTab.selectedIds)
        };
      }
      return null;
    };

    // 1. Draggable items in content view
    const itemElements = this.container.querySelectorAll('[data-item-id]');
    itemElements.forEach(el => {
      el.setAttribute('draggable', 'true');

      el.addEventListener('dragstart', (e) => {
        const itemId = el.dataset.itemId;
        // If the dragged item isn't in current selection, select it
        if (!activeTab.selectedIds.has(itemId)) {
          if (!e.ctrlKey && !e.metaKey) {
            activeTab.selectedIds.clear();
          }
          activeTab.selectedIds.add(itemId);
          this.container.querySelectorAll('[data-item-id]').forEach(it => {
            it.classList.toggle('selected', activeTab.selectedIds.has(it.dataset.itemId));
          });
        }

        const selectedList = Array.from(activeTab.selectedIds);
        const payload = {
          sourcePath: activeTab.currentPath,
          itemIds: selectedList
        };
        this._activeDragData = payload;

        try {
          e.dataTransfer.setData('application/json', JSON.stringify(payload));
          e.dataTransfer.setData('text/plain', JSON.stringify(payload));
        } catch (err) {}
        e.dataTransfer.effectAllowed = 'move';

        // Add visual dragging class
        this.container.querySelectorAll('[data-item-id]').forEach(it => {
          if (activeTab.selectedIds.has(it.dataset.itemId)) {
            it.classList.add('dragging');
          }
        });
      });

      el.addEventListener('dragend', () => {
        setTimeout(() => { this._activeDragData = null; }, 120);
        this.container.querySelectorAll('.dragging').forEach(it => it.classList.remove('dragging'));
        this.container.querySelectorAll('.drag-over').forEach(it => it.classList.remove('drag-over'));
      });

      // If this item is a folder, it can also be a drop target
      const isDir = el.dataset.isdir === 'true';
      if (isDir) {
        el.addEventListener('dragover', (e) => {
          e.preventDefault();
          e.stopPropagation();
          e.dataTransfer.dropEffect = 'move';
          el.classList.add('drag-over');
        });

        el.addEventListener('dragleave', (e) => {
          e.stopPropagation();
          el.classList.remove('drag-over');
        });

        el.addEventListener('drop', (e) => {
          e.preventDefault();
          e.stopPropagation();
          el.classList.remove('drag-over');

          const data = extractDragData(e);
          const targetPath = el.dataset.path;
          this.handleItemsDrop(data, targetPath);
        });
      }
    });

    // 2. Sidebar Navigation Drop Targets
    const sidebarItems = this.container.querySelectorAll('.files-sidebar-item[data-nav]');
    sidebarItems.forEach(sItem => {
      sItem.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = 'move';
        sItem.classList.add('drag-over');
      });

      sItem.addEventListener('dragleave', (e) => {
        e.stopPropagation();
        sItem.classList.remove('drag-over');
      });

      sItem.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        sItem.classList.remove('drag-over');

        const data = extractDragData(e);
        const targetNav = sItem.dataset.nav;
        this.handleItemsDrop(data, targetNav);
      });
    });

    // 3. Breadcrumb Drop Targets
    const breadcrumbItems = this.container.querySelectorAll('.files-breadcrumb-item[data-path]');
    breadcrumbItems.forEach(bItem => {
      bItem.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = 'move';
        bItem.classList.add('drag-over');
      });

      bItem.addEventListener('dragleave', (e) => {
        e.stopPropagation();
        bItem.classList.remove('drag-over');
      });

      bItem.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        bItem.classList.remove('drag-over');

        const data = extractDragData(e);
        const targetPath = bItem.dataset.path;
        this.handleItemsDrop(data, targetPath);
      });
    });

    // 4. Files Main View Container (Dropping onto empty area of current directory)
    const viewContainer = this.container.querySelector('.files-view-container');
    if (viewContainer) {
      viewContainer.addEventListener('dragover', (e) => {
        if (e.target.closest('[data-isdir="true"]') || e.target.closest('.files-sidebar-item') || e.target.closest('.files-breadcrumb-item')) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
      });

      viewContainer.addEventListener('drop', (e) => {
        if (e.target.closest('[data-isdir="true"]') || e.target.closest('.files-sidebar-item') || e.target.closest('.files-breadcrumb-item')) return;
        e.preventDefault();
        const data = extractDragData(e);
        const activeTab = this.getActiveTab();
        if (activeTab && activeTab.currentPath) {
          this.handleItemsDrop(data, activeTab.currentPath);
        }
      });
    }
  }

  handleItemsDrop(data, targetPath) {
    if (!data || !data.itemIds || data.itemIds.length === 0 || !targetPath) return;
    const { sourcePath, itemIds } = data;

    // Cannot drop into same directory
    if (sourcePath === targetPath) {
      this.shell.showToast('İşlem İptal', 'Öğeler zaten bu klasörün içinde.', 'ℹ️');
      return;
    }

    // Special case: Dropping into Trash
    if (targetPath === this.TRASH_PATH) {
      const sourceFolder = this.vfs[sourcePath];
      if (!sourceFolder) return;
      const toTrash = (sourceFolder.items || []).filter(it => itemIds.includes(it.id));
      if (toTrash.length === 0) return;

      this.moveItemsToTrash(toTrash, sourcePath);
      sourceFolder.items = sourceFolder.items.filter(it => !itemIds.includes(it.id));
      const activeTab = this.getActiveTab();
      activeTab.selectedIds.clear();
      this.renderFullApp();
      this.shell.showToast('Çöp Kutusuna Taşındı', `${toTrash.length} öğe çöp kutusuna taşındı.`, '🗑️');
      return;
    }

    // Normal folder move
    const sourceFolder = this.vfs[sourcePath];
    if (!sourceFolder || !sourceFolder.items) return;

    // Check if target folder exists or create it
    if (!this.vfs[targetPath]) {
      this.vfs[targetPath] = {
        name: this.formatPathLabel(targetPath),
        icon: '📁',
        isDir: true,
        path: targetPath,
        date: 'Şimdi',
        items: []
      };
    }
    const destFolder = this.vfs[targetPath];
    if (!destFolder.items) destFolder.items = [];

    // Find items to move
    const itemsToMove = sourceFolder.items.filter(it => itemIds.includes(it.id));
    if (itemsToMove.length === 0) return;

    // Prevent circular folder moves (e.g. moving parent into its own child)
    for (const it of itemsToMove) {
      if (it.isDir && targetPath.startsWith(it.path)) {
        this.shell.showToast('Geçersiz İşlem', `"${it.name}" klasörü kendi içine taşınamaz.`, '⚠️');
        return;
      }
    }

    // Remove from source
    sourceFolder.items = sourceFolder.items.filter(it => !itemIds.includes(it.id));

    // Update item paths and add to destination
    itemsToMove.forEach(it => {
      it.path = (targetPath === '/' ? '' : targetPath) + '/' + it.name;
      // Check for duplicate name in destination and rename if necessary
      const existingIdx = destFolder.items.findIndex(d => d.name === it.name);
      if (existingIdx !== -1) {
        it.name = `(Kopya) ${it.name}`;
        it.path = (targetPath === '/' ? '' : targetPath) + '/' + it.name;
      }
      destFolder.items.push(it);
    });

    const activeTab = this.getActiveTab();
    activeTab.selectedIds.clear();
    this.renderFullApp();

    if ((targetPath === '/home/onur/Masaüstü' || sourcePath === '/home/onur/Masaüstü') && this.shell) {
      this.shell.syncDesktopWithVFS('vfs');
      this.shell.renderDesktopShortcuts();
    }

    const destLabel = this.formatPathLabel(targetPath);
    const count = itemsToMove.length;
    this.shell.showToast('Taşıma Başarılı', `${count} öğe "${destLabel}" klasörüne taşındı.`, '📁');
  }

  navigateTo(newPath) {
    const activeTab = this.getActiveTab();
    const isTrash = newPath === this.TRASH_PATH;
    if (!isTrash && !this.vfs[newPath]) {
      this.shell.showToast('Dizin Bulunamadı', `${newPath} dizinine erişilemiyor.`, '⚠️');
      return;
    }

    if (activeTab.currentPath !== newPath) {
      // Trim forward history if we navigated from middle
      activeTab.history = activeTab.history.slice(0, activeTab.historyIndex + 1);
      activeTab.history.push(newPath);
      activeTab.historyIndex = activeTab.history.length - 1;
      activeTab.currentPath = newPath;
      activeTab.selectedIds.clear();
      activeTab.searchQuery = '';
      this.updateTabMetadata(activeTab);
    }
    this.renderFullApp();
  }

  updateTabMetadata(tab) {
    if (tab.currentPath === this.TRASH_PATH) {
      tab.title = 'Çöp Kutusu';
      tab.icon = '🗑️';
      return;
    }
    const vfsItem = this.vfs[tab.currentPath];
    if (vfsItem) {
      tab.title = vfsItem.name || 'Dizin';
      tab.icon = vfsItem.icon || '📁';
    }
  }

  // =========================================================================
  // Outline SVG Navigation & Control Icons
  // =========================================================================
  _outlineIcon(name, size = 16) {
    const svgs = {
      'back': '<path d="M19 12H5M12 19l-7-7 7-7"/>',
      'forward': '<path d="M5 12h14M12 5l7 7-7 7"/>',
      'up': '<path d="M12 19V5M5 12l7-7 7 7"/>',
      'reload': '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 21h5v-5"/>',
      'home': '<path d="M3 9.5L12 3l9 6.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1V9.5z"/>',
      'trash': '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/>',
      'search': '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
      'grid': '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/>',
      'list': '<line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><circle cx="4" cy="6" r="1.2" fill="currentColor"/><circle cx="4" cy="12" r="1.2" fill="currentColor"/><circle cx="4" cy="18" r="1.2" fill="currentColor"/>',
      'details': '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/><line x1="9" y1="9" x2="9" y2="21"/>',
      'plus': '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
      'close': '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
      'folder': '<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2z"/>',
      'desktop': '<rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>',
      'documents': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
      'downloads': '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
      'music': '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
      'pictures': '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/>',
      'videos': '<rect x="2" y="4" width="20" height="16" rx="2"/><polygon points="10 8 16 12 10 16 10 8"/>',
      'drive': '<rect x="2" y="5" width="20" height="14" rx="2"/><circle cx="6" cy="12" r="1.5" fill="currentColor"/><line x1="18" y1="12" x2="13" y2="12"/>',
      'usb': '<rect x="7" y="2" width="10" height="6" rx="1"/><path d="M5 8h14v10a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4V8z"/><line x1="10" y1="4" x2="10" y2="5"/><line x1="14" y1="4" x2="14" y2="5"/>',
      'eject': '<polygon points="12 4 4 14 20 14"/><line x1="4" y1="18" x2="20" y2="18"/>',
      'chevron-right': '<polyline points="9 18 15 12 9 6"/>',
      'restore': '<polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>'
    };
    const body = svgs[name] || '';
    return `<svg class="files-nav-icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
  }

  getTabIconSvg(tab) {
    if (tab.currentPath === this.TRASH_PATH) {
      return this._outlineIcon('trash', 13);
    }
    if (tab.currentPath === '/home/onur') {
      return this._outlineIcon('home', 13);
    }
    if (tab.currentPath === '/') {
      return this._outlineIcon('drive', 13);
    }
    return this._outlineIcon('folder', 13);
  }

  // =========================================================================
  // Rich, Modern, Recognizable SVG Icons for Files & Folders
  // =========================================================================
  _folderSvg(name = '') {
    const n = (name || '').toLowerCase();
    
    // Subtype badges tailored for specific folder categories:
    let badge = '';
    if (n.includes('indir') || n.includes('download')) {
      // Down arrow with tray
      badge = '<path d="M24 20v9m-3.5-3.5l3.5 3.5 3.5-3.5M17 33h14" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>';
    } else if (n.includes('belge') || n.includes('document')) {
      // Document lines
      badge = '<path d="M19 20h7l4 4v8a1.5 1.5 0 0 1-1.5 1.5h-9.5a1.5 1.5 0 0 1-1.5-1.5v-10.5a1.5 1.5 0 0 1 1.5-1.5z" fill="rgba(255,255,255,0.25)" stroke="#ffffff" stroke-width="1.5"/><line x1="21" y1="26" x2="27" y2="26" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/><line x1="21" y1="30" x2="25" y2="30" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/>';
    } else if (n.includes('masaüst') || n.includes('desktop')) {
      // Desktop monitor
      badge = '<rect x="17" y="20" width="14" height="9" rx="1.5" fill="none" stroke="#ffffff" stroke-width="1.6"/><line x1="21" y1="32" x2="27" y2="32" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"/><line x1="24" y1="29" x2="24" y2="32" stroke="#ffffff" stroke-width="1.6"/>';
    } else if (n.includes('müzik') || n.includes('music')) {
      // Musical note
      badge = '<path d="M21 31a2.2 2.2 0 1 0-2.2-2.2v-7.5l7-2v6.7a2.2 2.2 0 1 0-2.2-2.2v-3.8l-2.6.7v6.1" fill="#ffffff"/>';
    } else if (n.includes('resim') || n.includes('picture') || n.includes('photo')) {
      // Picture mountains & sun
      badge = '<rect x="17" y="20" width="14" height="11" rx="1.5" fill="none" stroke="#ffffff" stroke-width="1.5"/><circle cx="20.5" cy="23.5" r="1.3" fill="#ffffff"/><path d="M17.5 29.5l3.5-3.5 3 3 3.5-4 3.5 4.5" stroke="#ffffff" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>';
    } else if (n.includes('video') || n.includes('film')) {
      // Video play triangle
      badge = '<rect x="17" y="20" width="14" height="11" rx="1.5" fill="none" stroke="#ffffff" stroke-width="1.5"/><polygon points="22,23 27,25.5 22,28" fill="#ffffff"/>';
    } else if (n.includes('proje') || n.includes('code') || n.includes('shell') || n.includes('dev') || n.includes('src')) {
      // Code brackets < / >
      badge = '<path d="M21 22.5l-3.5 3.5 3.5 3.5M27 22.5l3.5 3.5-3.5 3.5M25 21.5l-2 9" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>';
    } else if (['bin', 'boot', 'etc', 'lib', 'opt', 'usr', 'var', 'sys'].includes(n)) {
      // System gear
      badge = '<circle cx="24" cy="26" r="3.2" fill="none" stroke="#ffffff" stroke-width="1.6"/><path d="M24 20.5v2 M24 29.5v2 M18.5 26h2 M27.5 26h2 M20.1 22.1l1.4 1.4 M26.5 28.5l1.4 1.4 M20.1 29.9l1.4-1.4 M26.5 23.5l1.4-1.4" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"/>';
    }

    return `
      <svg class="files-svg-icon" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="linosFldBack" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#F59E0B"/>
            <stop offset="100%" stop-color="#D97706"/>
          </linearGradient>
          <linearGradient id="linosFldFront" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#FCD34D"/>
            <stop offset="25%" stop-color="#FBBF24"/>
            <stop offset="100%" stop-color="#F59E0B"/>
          </linearGradient>
        </defs>
        <!-- Back Tab -->
        <path d="M7 11a3 3 0 0 1 3-3h9.5a3 3 0 0 1 2.2 1l2.6 3H38a3 3 0 0 1 3 3v5H7v-9z" fill="url(#linosFldBack)"/>
        <!-- Inner Paper Glow -->
        <rect x="9" y="13" width="30" height="7" rx="1.5" fill="#FEF3C7" opacity="0.8"/>
        <!-- Front Body with Warm Gradient -->
        <rect x="5" y="15" width="38" height="25" rx="3.5" fill="url(#linosFldFront)"/>
        <!-- Top Edge Highlight -->
        <path d="M7 16.5h34" stroke="rgba(255,255,255,0.45)" stroke-width="1.2" stroke-linecap="round"/>
        <!-- Custom Category Badge -->
        ${badge}
      </svg>
    `;
  }

  _fileSvg(name = '', ext = '') {
    const lowerName = name.toLowerCase();
    const has = (s) => lowerName.includes(s);
    
    // File Card Customizations:
    let bgStart = '#64748B';
    let bgEnd = '#475569';
    let foldColor = '#334155';
    let content = '';
    
    // 1. PDF Document
    if (ext === 'pdf') {
      bgStart = '#EF4444';
      bgEnd = '#DC2626';
      foldColor = '#B91C1C';
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.25)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="8.5" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">PDF</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 2. Markdown Document
    else if (ext === 'md') {
      bgStart = '#6366F1';
      bgEnd = '#4F46E5';
      foldColor = '#4338CA';
      content = `
        <rect x="13" y="21" width="22" height="14" rx="2" fill="rgba(0,0,0,0.2)"/>
        <path d="M16 30v-6l2.5 3 2.5-3v6 M27 24v6 M24.5 27.5l2.5 2.5 2.5-2.5" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
      `;
    }
    // 3. JSON / YAML / Configuration
    else if (['json', 'yaml', 'yml', 'toml', 'ini', 'conf', 'cfg'].includes(ext)) {
      bgStart = '#F97316';
      bgEnd = '#EA580C';
      foldColor = '#C2410C';
      content = `
        <rect x="13" y="22" width="22" height="12" rx="2.5" fill="rgba(0,0,0,0.25)"/>
        <text x="24" y="31" font-family="Consolas,Menlo,Monaco,monospace" font-size="11" font-weight="800" fill="#ffffff" text-anchor="middle">{ ; }</text>
      `;
    }
    // 4. Python Code
    else if (ext === 'py') {
      bgStart = '#0284C7';
      bgEnd = '#0369A1';
      foldColor = '#075985';
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.25)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="8.5" font-weight="900" fill="#FDE047" text-anchor="middle" letter-spacing="0.5">PY</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 5. JavaScript / TypeScript
    else if (['js', 'ts', 'jsx', 'tsx'].includes(ext)) {
      bgStart = '#EAB308';
      bgEnd = '#CA8A04';
      foldColor = '#A16207';
      const label = ext.toUpperCase().slice(0, 2);
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.3)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="8.5" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">${label}</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 6. CSS / Styles
    else if (['css', 'scss', 'sass', 'less'].includes(ext)) {
      bgStart = '#06B6D4';
      bgEnd = '#0891B2';
      foldColor = '#0E7490';
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.25)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="8.5" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">CSS</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 7. Shell Script
    else if (['sh', 'bash', 'zsh'].includes(ext)) {
      bgStart = '#1E293B';
      bgEnd = '#0F172A';
      foldColor = '#334155';
      content = `
        <rect x="13" y="21" width="22" height="13" rx="2" fill="rgba(0,0,0,0.4)" stroke="rgba(16,185,129,0.5)" stroke-width="1"/>
        <text x="24" y="30.5" font-family="Consolas,Menlo,monospace" font-size="10" font-weight="900" fill="#10B981" text-anchor="middle">&gt;_</text>
      `;
    }
    // 8. Patch / Diff
    else if (['diff', 'patch'].includes(ext)) {
      bgStart = '#EA580C';
      bgEnd = '#C2410C';
      foldColor = '#9A3412';
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.25)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="9" font-weight="900" fill="#ffffff" text-anchor="middle">+/-</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 9. Images / Photos
    else if (['png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp'].includes(ext)) {
      bgStart = '#10B981';
      bgEnd = '#059669';
      foldColor = '#047857';
      content = `
        <rect x="14" y="19" width="20" height="15" rx="2" fill="rgba(0,0,0,0.2)" stroke="#ffffff" stroke-width="1.4"/>
        <circle cx="18.5" cy="23.5" r="1.5" fill="#FDE047"/>
        <path d="M15.5 31.5l4.5-4.5 3 3 4-5 4.5 6.5" stroke="#ffffff" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
      `;
    }
    // 10. Vector Graphics / SVG
    else if (ext === 'svg') {
      bgStart = '#8B5CF6';
      bgEnd = '#7C3AED';
      foldColor = '#6D28D9';
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.25)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="8" font-weight="900" fill="#F472B6" text-anchor="middle" letter-spacing="0.5">SVG</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 11. Audio / Music
    else if (['mp3', 'flac', 'wav', 'ogg', 'aac', 'm4a'].includes(ext)) {
      bgStart = '#A855F7';
      bgEnd = '#9333EA';
      foldColor = '#7E22CE';
      content = `
        <path d="M18 31a2.5 2.5 0 1 0-2.5-2.5v-8.5l9-2.2v6.7a2.5 2.5 0 1 0-2.5-2.5v-3.5l-4 1v7" fill="#ffffff"/>
      `;
    }
    // 12. Video / Movies
    else if (['mp4', 'mkv', 'avi', 'mov', 'webm'].includes(ext)) {
      bgStart = '#E11D48';
      bgEnd = '#BE123C';
      foldColor = '#9F1239';
      content = `
        <rect x="14" y="19" width="20" height="15" rx="2" fill="rgba(0,0,0,0.25)" stroke="#ffffff" stroke-width="1.4"/>
        <polygon points="21.5,23 28.5,26.5 21.5,30" fill="#ffffff"/>
      `;
    }
    // 13. Archives & Compressed Files
    else if (has('.tar.gz') || has('.tgz') || ['zip', 'rar', '7z', 'gz', 'bz2', 'xz'].includes(ext)) {
      bgStart = '#D97706';
      bgEnd = '#B45309';
      foldColor = '#92400E';
      content = `
        <rect x="22" y="13" width="4" height="19" rx="1" fill="#FEF3C7"/>
        <path d="M22 16h2 M24 19h2 M22 22h2 M24 25h2 M22 28h2" stroke="#92400E" stroke-width="1.3"/>
        <rect x="21" y="28" width="6" height="6" rx="1.5" fill="#FBBF24" stroke="#78350F" stroke-width="1"/>
      `;
    }
    // 14. ISO Optical Disk Image
    else if (ext === 'iso') {
      return `
        <svg class="files-svg-icon" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
          <circle cx="24" cy="24" r="18" fill="#0284C7" stroke="#38BDF8" stroke-width="1.5"/>
          <circle cx="24" cy="24" r="12" fill="none" stroke="rgba(255,255,255,0.25)" stroke-width="1"/>
          <circle cx="24" cy="24" r="6" fill="#0F172A" stroke="#38BDF8" stroke-width="1.5"/>
          <circle cx="24" cy="24" r="2.5" fill="#38BDF8"/>
          <path d="M12 18a14 14 0 0 1 12-6 M36 30a14 14 0 0 1-12 6" stroke="rgba(255,255,255,0.5)" stroke-width="2" stroke-linecap="round"/>
          <text x="24" y="44.5" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="6.5" font-weight="900" fill="#38BDF8" text-anchor="middle">ISO</text>
        </svg>
      `;
    }
    // 15. Debian / RPM Packages
    else if (['deb', 'rpm'].includes(ext)) {
      bgStart = '#BE123C';
      bgEnd = '#9F1239';
      foldColor = '#881337';
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.25)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="8" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">${ext.toUpperCase()}</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 16. Spreadsheets
    else if (['xlsx', 'xls', 'csv', 'ods'].includes(ext)) {
      bgStart = '#10B981';
      bgEnd = '#059669';
      foldColor = '#047857';
      content = `
        <rect x="14" y="20" width="20" height="15" rx="1.5" fill="rgba(0,0,0,0.2)" stroke="#ffffff" stroke-width="1.4"/>
        <line x1="14" y1="25" x2="34" y2="25" stroke="#ffffff" stroke-width="1.2"/>
        <line x1="14" y1="30" x2="34" y2="30" stroke="#ffffff" stroke-width="1.2"/>
        <line x1="23" y1="20" x2="23" y2="35" stroke="#ffffff" stroke-width="1.2"/>
      `;
    }
    // 17. Word / Rich Docs
    else if (['docx', 'doc', 'odt'].includes(ext)) {
      bgStart = '#2563EB';
      bgEnd = '#1D4ED8';
      foldColor = '#1E40AF';
      content = `
        <rect x="13" y="22" width="22" height="11" rx="2.5" fill="rgba(0,0,0,0.22)"/>
        <text x="24" y="30.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif" font-size="8.5" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">DOC</text>
        <line x1="14" y1="36" x2="26" y2="36" stroke="rgba(255,255,255,0.7)" stroke-width="1.8" stroke-linecap="round"/>
      `;
    }
    // 18. Plain Text / Notes (Default)
    else {
      bgStart = '#64748B';
      bgEnd = '#475569';
      foldColor = '#334155';
      content = `
        <line x1="15" y1="20" x2="26" y2="20" stroke="#E2E8F0" stroke-width="2" stroke-linecap="round"/>
        <line x1="15" y1="25" x2="33" y2="25" stroke="#E2E8F0" stroke-width="2" stroke-linecap="round"/>
        <line x1="15" y1="30" x2="33" y2="30" stroke="#E2E8F0" stroke-width="2" stroke-linecap="round"/>
        <line x1="15" y1="35" x2="24" y2="35" stroke="#E2E8F0" stroke-width="2" stroke-linecap="round"/>
      `;
    }

    const gradId = `fileGrad_${(ext || 'txt').replace(/[^a-zA-Z0-9]/g, '_')}`;

    return `
      <svg class="files-svg-icon" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="${bgStart}"/>
            <stop offset="100%" stop-color="${bgEnd}"/>
          </linearGradient>
        </defs>
        <!-- Card Body -->
        <path d="M10 5h19l11 11v26a3 3 0 0 1-3 3H10a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3z" fill="url(#${gradId})"/>
        <!-- Folded Top-Right Corner -->
        <path d="M29 5v9a2 2 0 0 0 2 2h9" fill="${foldColor}" opacity="0.95"/>
        <path d="M29 5l11 11" stroke="rgba(255,255,255,0.2)" stroke-width="1"/>
        <!-- Inner Type Content / Badge -->
        ${content}
      </svg>
    `;
  }

  getFileIconSvg(item) {
    if (!item) return this._fileSvg('', '');
    if (item.isDir) {
      return this._folderSvg(item.name || '');
    }
    const name = (item.name || '').toLowerCase();
    const ext = name.includes('.') ? name.split('.').pop() : '';
    return this._fileSvg(name, ext);
  }

  addNewTab(path = '/home/onur') {
    const newTab = this.createNewTabState(path);
    this.tabs.push(newTab);
    this.activeTabId = newTab.id;
    this.renderFullApp();
    this.shell.showToast('Yeni Sekme', 'Klasör ana sayfası açıldı', '📂');
  }

  closeTab(tabId) {
    if (this.tabs.length <= 1) {
      // If closing the only tab, reset to home
      this.tabs = [this.createNewTabState('/home/onur')];
      this.activeTabId = this.tabs[0].id;
    } else {
      const idx = this.tabs.findIndex(t => t.id === tabId);
      this.tabs = this.tabs.filter(t => t.id !== tabId);
      if (this.activeTabId === tabId) {
        const newIdx = Math.max(0, idx - 1);
        this.activeTabId = this.tabs[newIdx].id;
      }
    }
    this.renderFullApp();
  }

  setupColumnResizers(activeTab) {
    const resizers = this.container.querySelectorAll('.col-resizer');
    resizers.forEach(resizer => {
      resizer.addEventListener('mousedown', (e) => {
        e.preventDefault();
        e.stopPropagation();

        const col = resizer.dataset.resizer;
        const startX = e.clientX;
        const startWidth = activeTab.columnWidths[col] || 150;
        resizer.classList.add('resizing');

        const onMouseMove = (ev) => {
          const deltaX = ev.clientX - startX;
          const newWidth = Math.max(70, startWidth + deltaX);
          activeTab.columnWidths[col] = newWidth;

          // Dynamically adjust header and cell widths
          const th = this.container.querySelector(`.details-th[data-col="${col}"]`);
          if (th) th.style.width = `${newWidth}px`;
          this.container.querySelectorAll(`.details-table-row .details-td:nth-child(${col === 'name' ? 1 : (col === 'date' ? 2 : (col === 'type' ? 3 : 4))})`).forEach(td => {
            td.style.width = `${newWidth}px`;
          });
        };

        const onMouseUp = () => {
          resizer.classList.remove('resizing');
          document.removeEventListener('mousemove', onMouseMove);
          document.removeEventListener('mouseup', onMouseUp);
        };

        document.addEventListener('mousemove', onMouseMove);
        document.addEventListener('mouseup', onMouseUp);
      });
    });
  }

  setupMarqueeSelection(container, activeTab) {
    container.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;
      if (e.target.closest('[data-item-id]') || e.target.closest('.col-resizer') || e.target.closest('.details-th')) return;

      const containerRect = container.getBoundingClientRect();
      const startX = e.clientX;
      const startY = e.clientY;
      let marqueeEl = null;
      let hasDragged = false;

      const onMouseMove = (ev) => {
        const currentX = ev.clientX;
        const currentY = ev.clientY;

        const deltaX = Math.abs(currentX - startX);
        const deltaY = Math.abs(currentY - startY);

        if (!hasDragged && (deltaX > 4 || deltaY > 4)) {
          hasDragged = true;
          marqueeEl = document.createElement('div');
          marqueeEl.className = 'files-marquee-selection';
          container.appendChild(marqueeEl);
          if (!ev.ctrlKey && !ev.metaKey) {
            activeTab.selectedIds.clear();
          }
        }

        if (hasDragged && marqueeEl) {
          const x1 = Math.min(startX, currentX) - containerRect.left + container.scrollLeft;
          const y1 = Math.min(startY, currentY) - containerRect.top + container.scrollTop;
          const w = Math.abs(currentX - startX);
          const h = Math.abs(currentY - startY);

          marqueeEl.style.left = `${x1}px`;
          marqueeEl.style.top = `${y1}px`;
          marqueeEl.style.width = `${w}px`;
          marqueeEl.style.height = `${h}px`;

          // Check intersection with file items
          const mRect = marqueeEl.getBoundingClientRect();
          const items = container.querySelectorAll('[data-item-id]');

          items.forEach(itemEl => {
            const iRect = itemEl.getBoundingClientRect();
            const intersects = !(
              mRect.right < iRect.left ||
              mRect.left > iRect.right ||
              mRect.bottom < iRect.top ||
              mRect.top > iRect.bottom
            );

            const itemId = itemEl.dataset.itemId;
            if (intersects) {
              activeTab.selectedIds.add(itemId);
              itemEl.classList.add('selected');
            } else if (!ev.ctrlKey && !ev.metaKey) {
              activeTab.selectedIds.delete(itemId);
              itemEl.classList.remove('selected');
            }
          });

          // Update status bar item count live
          const statusCount = this.container.querySelector('.files-statusbar-left');
          if (statusCount) {
            const totalItems = container.querySelectorAll('[data-item-id]').length;
            statusCount.innerHTML = `
              <span>${totalItems} öğe</span>
              ${activeTab.selectedIds.size > 0 ? `<span>• <b>${activeTab.selectedIds.size}</b> seçildi</span>` : ''}
            `;
          }
        }
      };

      const onMouseUp = () => {
        document.removeEventListener('mousemove', onMouseMove);
        document.removeEventListener('mouseup', onMouseUp);
        if (marqueeEl) {
          marqueeEl.remove();
        }
        if (hasDragged) {
          this.renderFullApp();
        }
      };

      document.addEventListener('mousemove', onMouseMove);
      document.addEventListener('mouseup', onMouseUp);
    });
  }

  // =========================================================================
  // Recycle Bin (Çöp Kutusu) & DEL Delete Integration
  // =========================================================================
  isFilesWindowActive() {
    const shell = this.shell;
    if (!shell || !shell.activeWindowId) return false;
    const win = shell.openWindows.find(w => w.id === shell.activeWindowId);
    return !!win && win.appId === 'files';
  }

  async handleGlobalKeydown(e) {
    if (!this.isFilesWindowActive()) return;
    if (this._confirmEl && this._confirmEl.classList.contains('open')) return;

    const ae = document.activeElement;
    const tag = ae ? ae.tagName.toLowerCase() : '';
    if (tag === 'input' || tag === 'textarea' || (ae && ae.isContentEditable)) return;

    const activeTab = this.getActiveTab();
    if (!activeTab) return;

    // Ctrl+C (Kopyala), Ctrl+X (Kes), Ctrl+V (Yapıştır)
    const isCtrl = e.ctrlKey || e.metaKey;
    if (isCtrl && !e.altKey) {
      const key = e.key.toLowerCase();
      if (key === 'c' && activeTab.selectedIds.size > 0) {
        e.preventDefault();
        e.stopImmediatePropagation();
        this.copySelectedItems();
        return;
      }
      if (key === 'x' && activeTab.selectedIds.size > 0) {
        e.preventDefault();
        e.stopImmediatePropagation();
        this.cutSelectedItems();
        return;
      }
      if (key === 'v') {
        e.preventDefault();
        e.stopImmediatePropagation();
        this.pasteItems();
        return;
      }
    }

    // DEL / Delete key handler
    if (e.key === 'Delete' || e.key === 'Del') {
      if (activeTab.selectedIds.size === 0) return;

      // Consume the event so the desktop-shortcut DEL handler does not also fire
      e.preventDefault();
      e.stopImmediatePropagation();

      if (activeTab.currentPath === this.TRASH_PATH) {
        const n = activeTab.selectedIds.size;
        const ok = await this.showConfirm({
          icon: '❌',
          title: 'Kalıcı Olarak Silinsin mi?',
          subtitle: `${n} öğe Geri Dönüşüm Kutusu'ndan kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
          confirmLabel: 'Kalıcı Sil'
        });
        if (ok) this.deleteSelectedTrash();
      } else {
        this.deleteSelectedItems();
      }
    }
  }

  // =========================================================================
  // Clipboard Operations (Copy, Cut, Paste) & File Context Menu
  // =========================================================================

  copySelectedItems() {
    const activeTab = this.getActiveTab();
    if (!activeTab || activeTab.selectedIds.size === 0) return;
    if (activeTab.currentPath === this.TRASH_PATH) {
      this.shell.showToast('Bilgi', 'Çöp kutusundaki öğeler kopyalanamaz.', 'ℹ️');
      return;
    }

    const folder = this.vfs[activeTab.currentPath];
    if (!folder || !folder.items) return;

    const selectedIds = Array.from(activeTab.selectedIds);
    const items = folder.items.filter(it => selectedIds.includes(it.id)).map(it => JSON.parse(JSON.stringify(it)));
    if (items.length === 0) return;

    this.shell.clipboard = {
      items: items,
      sourcePath: activeTab.currentPath,
      mode: 'copy',
      sourceType: 'files'
    };

    // Remove any visual cut state
    this.renderFullApp();
    this.shell.showToast('Kopyalandı', `${items.length} öğe panoya kopyalandı`, '📋');
  }

  cutSelectedItems() {
    const activeTab = this.getActiveTab();
    if (!activeTab || activeTab.selectedIds.size === 0) return;
    if (activeTab.currentPath === this.TRASH_PATH) {
      this.shell.showToast('Bilgi', 'Çöp kutusundaki öğeler kesilemez.', 'ℹ️');
      return;
    }

    const folder = this.vfs[activeTab.currentPath];
    if (!folder || !folder.items) return;

    const selectedIds = Array.from(activeTab.selectedIds);
    const items = folder.items.filter(it => selectedIds.includes(it.id)).map(it => JSON.parse(JSON.stringify(it)));
    if (items.length === 0) return;

    this.shell.clipboard = {
      items: items,
      sourcePath: activeTab.currentPath,
      mode: 'cut',
      sourceType: 'files'
    };

    // Re-render to show .clipboard-cut styling
    this.renderFullApp();
    this.shell.showToast('Kesildi', `${items.length} öğe kesilmek üzere panoya alındı`, '✂️');
  }

  pasteItems(targetFolderPath = null) {
    const activeTab = this.getActiveTab();
    const targetPath = targetFolderPath || activeTab?.currentPath;

    if (!targetPath || targetPath === this.TRASH_PATH) {
      this.shell.showToast('Geçersiz İşlem', 'Çöp kutusuna yapıştırılamaz.', '⚠️');
      return;
    }

    if (!this.shell.clipboard || !this.shell.clipboard.items || this.shell.clipboard.items.length === 0) {
      this.shell.showToast('Pano Boş', 'Yapıştırılacak öğe bulunmuyor.', 'ℹ️');
      return;
    }

    const { items, sourcePath, mode, sourceType } = this.shell.clipboard;

    // Ensure destination folder exists
    if (!this.vfs[targetPath]) {
      this.vfs[targetPath] = {
        name: this.formatPathLabel(targetPath),
        icon: '📁',
        isDir: true,
        path: targetPath,
        date: 'Şimdi',
        items: []
      };
    }
    const destFolder = this.vfs[targetPath];
    if (!destFolder.items) destFolder.items = [];

    const pastedIds = [];

    if (sourceType === 'desktop') {
      if (mode === 'cut') {
        const cutIds = new Set(items.map(it => it.id));
        this.shell.desktopShortcuts = this.shell.desktopShortcuts.filter(s => !cutIds.has(s.id));
        this.shell.saveDesktopShortcuts();
        this.shell.clipboard = { items: [], sourcePath: null, mode: null, sourceType: null };
      }

      items.forEach(sc => {
        let name = sc.name || 'Öğe';
        if (mode === 'copy') {
          if (destFolder.items.some(d => d.name === name)) {
            name = `(Kopya) ${name}`;
          }
        }
        const isDir = sc.type === 'folder' || sc.isDir;
        const newId = 'f-pasted-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
        const itemObj = {
          id: newId,
          name: name,
          isDir: isDir,
          icon: sc.icon || (isDir ? '📁' : '📄'),
          path: (targetPath === '/' ? '' : targetPath) + '/' + name,
          type: isDir ? 'Klasör' : (sc.type || 'Dosya'),
          date: 'Şimdi',
          size: sc.size || '1.5 KB'
        };
        destFolder.items.push(itemObj);
        pastedIds.push(newId);
      });
    } else {
      // Source is files
      if (mode === 'cut') {
        if (sourcePath === targetPath) {
          this.shell.showToast('Bilgi', 'Öğeler zaten bu klasörün içinde.', 'ℹ️');
          return;
        }

        const sourceFolder = this.vfs[sourcePath];
        if (sourceFolder && sourceFolder.items) {
          const cutIds = new Set(items.map(it => it.id));
          sourceFolder.items = sourceFolder.items.filter(it => !cutIds.has(it.id));
        }

        items.forEach(it => {
          let name = it.name;
          if (destFolder.items.some(d => d.name === name)) {
            name = `(Kopya) ${name}`;
          }
          const movedItem = Object.assign({}, it, {
            name: name,
            path: (targetPath === '/' ? '' : targetPath) + '/' + name
          });
          destFolder.items.push(movedItem);
          pastedIds.push(movedItem.id);
        });

        // Clear clipboard after cut-paste
        this.shell.clipboard = { items: [], sourcePath: null, mode: null, sourceType: null };
      } else {
        // Mode is copy
        items.forEach(it => {
          let name = it.name;
          if (sourcePath === targetPath || destFolder.items.some(d => d.name === name)) {
            name = `(Kopya) ${name}`;
          }
          const newId = 'f-copy-' + Date.now() + '-' + Math.floor(Math.random() * 1000);
          const copiedItem = Object.assign({}, it, {
            id: newId,
            name: name,
            path: (targetPath === '/' ? '' : targetPath) + '/' + name,
            date: 'Şimdi'
          });
          destFolder.items.push(copiedItem);
          pastedIds.push(newId);
        });
      }
    }

    if (activeTab) {
      activeTab.selectedIds.clear();
      pastedIds.forEach(id => activeTab.selectedIds.add(id));
    }
    this.renderFullApp();

    if (targetPath === '/home/onur/Masaüstü' || sourcePath === '/home/onur/Masaüstü') {
      this.shell.syncDesktopWithVFS('vfs');
      this.shell.renderDesktopShortcuts();
    }

    const destLabel = this.formatPathLabel(targetPath);
    this.shell.showToast('Yapıştırıldı', `${items.length} öğe "${destLabel}" konumuna yapıştırıldı.`, '📋');
  }

  createFolder(targetPath = null) {
    const activeTab = this.getActiveTab();
    const folderPath = targetPath || activeTab?.currentPath || '/home/onur';
    if (folderPath === this.TRASH_PATH) return;

    if (!this.vfs[folderPath]) {
      this.vfs[folderPath] = {
        name: this.formatPathLabel(folderPath),
        icon: '📁',
        isDir: true,
        path: folderPath,
        date: 'Şimdi',
        items: []
      };
    }
    const currentFolder = this.vfs[folderPath];
    if (!currentFolder.items) currentFolder.items = [];

    let baseName = 'Yeni Klasör';
    let folderName = baseName;
    let counter = 2;
    const existingNames = new Set((currentFolder.items || []).map(it => it.name));
    while (existingNames.has(folderName)) {
      folderName = `${baseName} (${counter})`;
      counter++;
    }

    const now = new Date();
    const monthNames = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'];
    const dateStr = `${now.getDate()} ${monthNames[now.getMonth()]} ${now.getFullYear()} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

    const newFolderObj = {
      id: 'f-dir-' + Date.now() + '-' + Math.floor(Math.random() * 1000),
      name: folderName,
      isDir: true,
      icon: '📁',
      path: (folderPath === '/' ? '' : folderPath) + '/' + folderName,
      type: 'Klasör',
      date: dateStr,
      size: '--'
    };

    currentFolder.items.push(newFolderObj);
    this.vfs[newFolderObj.path] = {
      name: folderName,
      icon: '📁',
      isDir: true,
      path: newFolderObj.path,
      date: dateStr,
      items: []
    };

    if (activeTab) {
      activeTab.selectedIds.clear();
      activeTab.selectedIds.add(newFolderObj.id);
    }
    this.renderFullApp();

    if (folderPath === '/home/onur/Masaüstü' && this.shell) {
      this.shell.syncDesktopWithVFS('vfs');
      this.shell.renderDesktopShortcuts();
    }

    this.shell.showToast('Yeni Klasör', `"${folderName}" oluşturuldu.`, '📁');
  }

  createDocument(targetPath = null) {
    const activeTab = this.getActiveTab();
    const folderPath = targetPath || activeTab?.currentPath || '/home/onur';
    if (folderPath === this.TRASH_PATH) return;

    if (!this.vfs[folderPath]) {
      this.vfs[folderPath] = {
        name: this.formatPathLabel(folderPath),
        icon: '📁',
        isDir: true,
        path: folderPath,
        date: 'Şimdi',
        items: []
      };
    }
    const currentFolder = this.vfs[folderPath];
    if (!currentFolder.items) currentFolder.items = [];

    let baseName = 'Yeni Metin Belgesi.txt';
    let docName = baseName;
    let counter = 2;
    const existingNames = new Set((currentFolder.items || []).map(it => it.name));
    while (existingNames.has(docName)) {
      docName = `Yeni Metin Belgesi (${counter}).txt`;
      counter++;
    }

    const now = new Date();
    const monthNames = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'];
    const dateStr = `${now.getDate()} ${monthNames[now.getMonth()]} ${now.getFullYear()} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

    const newDocObj = {
      id: 'f-doc-' + Date.now() + '-' + Math.floor(Math.random() * 1000),
      name: docName,
      isDir: false,
      icon: '📄',
      path: (folderPath === '/' ? '' : folderPath) + '/' + docName,
      type: 'Düz Metin Belgesi',
      date: dateStr,
      size: '0 B',
      bytes: 0
    };

    currentFolder.items.push(newDocObj);
    if (activeTab) {
      activeTab.selectedIds.clear();
      activeTab.selectedIds.add(newDocObj.id);
    }
    this.renderFullApp();

    if (folderPath === '/home/onur/Masaüstü' && this.shell) {
      this.shell.syncDesktopWithVFS('vfs');
      this.shell.renderDesktopShortcuts();
    }

    this.shell.showToast('Yeni Belge', `"${docName}" oluşturuldu.`, '📄');
  }

  openItem(itemId) {
    const activeTab = this.getActiveTab();
    const folder = this.vfs[activeTab?.currentPath];
    if (!folder) return;
    const item = (folder.items || []).find(it => it.id === itemId);
    if (!item) return;

    if (item.isDir) {
      this.navigateTo(item.path);
    } else {
      this.shell.showToast('Dosya Açıldı', `${item.name} başlatıldı`, '📄');
    }
  }

  showFilesContextMenu(e, item = null) {
    const menu = document.getElementById('files-context-menu');
    if (!menu) return;

    this.shell.closeContextMenu();
    this.shell.closeAppContextMenu();
    this.shell.closeOtherPanels();

    const activeTab = this.getActiveTab();
    if (!activeTab) return;
    const isTrash = activeTab.currentPath === this.TRASH_PATH;

    if (item) {
      // Right clicked on an item
      if (!activeTab.selectedIds.has(item.id)) {
        activeTab.selectedIds.clear();
        activeTab.selectedIds.add(item.id);
        this.renderFullApp();
      }

      const selectedCount = activeTab.selectedIds.size;
      const isFolder = item.isDir;
      const isMulti = selectedCount > 1;
      const hasClipboard = this.shell.clipboard && this.shell.clipboard.items && this.shell.clipboard.items.length > 0;

      let itemsHtml = `
        <div class="context-menu-item" onclick="linOS.filesApp.openItem('${item.id}'); linOS.closeFilesContextMenu();">
          <span>${isFolder ? '📁' : '📄'}</span>
          <span>${isFolder ? 'Klasörü Aç' : 'Dosyayı Aç'}</span>
        </div>
        <div class="context-menu-separator"></div>
        <div class="context-menu-item ${isTrash ? 'disabled' : ''}" onclick="linOS.filesApp.copySelectedItems(); linOS.closeFilesContextMenu();">
          <span>📋</span>
          <span>Kopyala</span>
          <span class="context-menu-shortcut">Ctrl+C</span>
        </div>
        <div class="context-menu-item ${isTrash ? 'disabled' : ''}" onclick="linOS.filesApp.cutSelectedItems(); linOS.closeFilesContextMenu();">
          <span>✂️</span>
          <span>Kes</span>
          <span class="context-menu-shortcut">Ctrl+X</span>
        </div>
        ${isFolder ? `
          <div class="context-menu-item ${(!hasClipboard || isTrash) ? 'disabled' : ''}" onclick="linOS.filesApp.pasteItems('${item.path}'); linOS.closeFilesContextMenu();">
            <span>📋</span>
            <span>Klasörün İçine Yapıştır</span>
            <span class="context-menu-shortcut">Ctrl+V</span>
          </div>
        ` : `
          <div class="context-menu-item ${(!hasClipboard || isTrash) ? 'disabled' : ''}" onclick="linOS.filesApp.pasteItems(); linOS.closeFilesContextMenu();">
            <span>📋</span>
            <span>Yapıştır</span>
            <span class="context-menu-shortcut">Ctrl+V</span>
          </div>
        `}
        <div class="context-menu-separator"></div>
        <div class="context-menu-item" style="color:var(--color-danger);" onclick="linOS.filesApp.deleteSelectedItems(); linOS.closeFilesContextMenu();">
          <span>🗑️</span>
          <span>${isTrash ? 'Kalıcı Olarak Sil' : (isMulti ? `${selectedCount} Öğeyi Çöpe Taşı` : 'Çöp Kutusuna Taşı')}</span>
          <span class="context-menu-shortcut">Del</span>
        </div>
      `;

      menu.innerHTML = itemsHtml;
    } else {
      // Right clicked on empty space
      const hasClipboard = this.shell.clipboard && this.shell.clipboard.items && this.shell.clipboard.items.length > 0;

      let itemsHtml = `
        <div class="context-menu-item ${isTrash ? 'disabled' : ''}" onclick="linOS.filesApp.createFolder(); linOS.closeFilesContextMenu();">
          <span>📁</span>
          <span>Yeni Klasör</span>
        </div>
        <div class="context-menu-item ${isTrash ? 'disabled' : ''}" onclick="linOS.filesApp.createDocument(); linOS.closeFilesContextMenu();">
          <span>📄</span>
          <span>Yeni Metin Belgesi</span>
        </div>
        <div class="context-menu-separator"></div>
        <div class="context-menu-item ${(!hasClipboard || isTrash) ? 'disabled' : ''}" onclick="linOS.filesApp.pasteItems(); linOS.closeFilesContextMenu();">
          <span>📋</span>
          <span>Yapıştır</span>
          <span class="context-menu-shortcut">Ctrl+V</span>
        </div>
        <div class="context-menu-separator"></div>
        <div class="context-menu-item" onclick="linOS.filesApp.renderFullApp(); linOS.closeFilesContextMenu();">
          <span>🔄</span>
          <span>Yenile</span>
          <span class="context-menu-shortcut">F5</span>
        </div>
      `;

      menu.innerHTML = itemsHtml;
    }

    const menuWidth = 220;
    menu.style.visibility = 'hidden';
    menu.classList.add('visible');
    const menuHeight = menu.offsetHeight || 190;

    let posX = e.clientX;
    let posY = e.clientY;

    if (posX + menuWidth > window.innerWidth - 10) {
      posX = Math.max(10, e.clientX - menuWidth);
    }
    if (posY + menuHeight > window.innerHeight - 10) {
      posY = Math.max(10, e.clientY - menuHeight);
    }

    menu.style.left = `${posX}px`;
    menu.style.top = `${posY}px`;
    menu.style.visibility = 'visible';
  }

  formatPathLabel(path) {
    if (path === '/home/onur') return 'Ana Dizin';
    if (path === '/') return 'Sistem Kökü';
    const vfsItem = this.vfs[path];
    if (vfsItem && vfsItem.name) return vfsItem.name;
    const parts = path.split('/').filter(Boolean);
    return parts[parts.length - 1] || path;
  }

  async deleteSelectedItems() {
    const activeTab = this.getActiveTab();
    if (activeTab.currentPath === this.TRASH_PATH) {
      this.deleteSelectedTrash();
      return;
    }
    const folder = this.vfs[activeTab.currentPath];
    if (!folder || activeTab.selectedIds.size === 0) return;

    const selected = Array.from(activeTab.selectedIds);
    const toDelete = (folder.items || []).filter(it => selected.includes(it.id));
    if (toDelete.length === 0) return;

    const names = toDelete.map(d => d.name);
    const ok = await this.showConfirm({
      icon: '🗑️',
      title: 'Çöp Kutusuna Taşınsın mı?',
      subtitle: `${toDelete.length} öğe Geri Dönüşüm Kutusu'na taşınacak.`,
      confirmLabel: 'Çöpe Taşı',
      items: names
    });
    if (!ok) return;

    this.moveItemsToTrash(toDelete, activeTab.currentPath);
    folder.items = folder.items.filter(it => !selected.includes(it.id));
    activeTab.selectedIds.clear();
    this.renderFullApp();

    if (activeTab.currentPath === '/home/onur/Masaüstü' && this.shell) {
      this.shell.syncDesktopWithVFS('vfs');
      this.shell.renderDesktopShortcuts();
    }

    this.shell.showToast('Çöp Kutusu', `${toDelete.length} öğe çöp kutusuna taşındı`, '🗑️');
  }

  moveItemsToTrash(items, fromPath) {
    const now = new Date();
    const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    items.forEach(it => {
      this.trashCounter++;
      this.trash.unshift({
        trashId: 'trash-' + Date.now() + '-' + this.trashCounter,
        item: Object.assign({}, it),
        originalPath: fromPath,
        deletedAt: timeStr
      });
    });
  }

  restoreFromTrash(trashId) {
    const idx = this.trash.findIndex(t => t.trashId === trashId);
    if (idx === -1) return;
    const entry = this.trash[idx];
    let targetPath = entry.originalPath;
    if (!this.vfs[targetPath]) targetPath = '/home/onur';
    this.vfs[targetPath].items.push(entry.item);
    this.trash.splice(idx, 1);
    const activeTab = this.getActiveTab();
    if (activeTab) activeTab.selectedIds.delete(trashId);
    this.renderFullApp();

    if (targetPath === '/home/onur/Masaüstü' && this.shell) {
      this.shell.syncDesktopWithVFS('vfs');
      this.shell.renderDesktopShortcuts();
    }

    this.shell.showToast('Geri Yüklendi', `${entry.item.name} → ${this.formatPathLabel(targetPath)}`, '♻️');
  }

  permanentDeleteTrash(trashId) {
    const entry = this.trash.find(t => t.trashId === trashId);
    if (!entry) return;
    if (!window.confirm(`"${entry.item.name}" kalıcı olarak silinecek. Emin misiniz?`)) return;
    this.trash = this.trash.filter(t => t.trashId !== trashId);
    const activeTab = this.getActiveTab();
    if (activeTab) activeTab.selectedIds.delete(trashId);
    this.renderFullApp();
    this.shell.showToast('Kalıcı Olarak Silindi', entry.item.name, '❌');
  }

  deleteSelectedTrash() {
    const activeTab = this.getActiveTab();
    if (!activeTab) return;
    const selected = Array.from(activeTab.selectedIds);
    if (selected.length === 0) return;
    const count = this.trash.filter(t => selected.includes(t.trashId)).length;
    this.trash = this.trash.filter(t => !selected.includes(t.trashId));
    activeTab.selectedIds.clear();
    this.renderFullApp();
    this.shell.showToast('Kalıcı Olarak Silindi', `${count} öğe kalıcı olarak silindi`, '❌');
  }

  async emptyTrash() {
    if (this.trash.length === 0) return;
    const count = this.trash.length;
    const ok = await this.showConfirm({
      icon: '🗑️',
      title: 'Çöp Kutusu Temizlensin mi?',
      subtitle: `${count} öğe kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
      confirmLabel: 'Temizle'
    });
    if (!ok) return;
    this.trash = [];
    const activeTab = this.getActiveTab();
    if (activeTab) activeTab.selectedIds.clear();
    this.renderFullApp();
    this.shell.showToast('Çöp Kutusu Boşaltıldı', `${count} öğe kalıcı olarak silindi`, '🧹');
  }

  async restoreAllTrash() {
    if (this.trash.length === 0) return;
    const count = this.trash.length;
    const ok = await this.showConfirm({
      icon: '♻️',
      title: 'Tüm Öğeler Geri Yüklensin mi?',
      subtitle: `${count} öğe orijinal konumlarına geri yüklenecek.`,
      confirmLabel: 'Geri Yükle',
      danger: false
    });
    if (!ok) return;
    const entries = [...this.trash];
    entries.forEach(entry => {
      let targetPath = entry.originalPath;
      if (!this.vfs[targetPath]) targetPath = '/home/onur';
      this.vfs[targetPath].items.push(entry.item);
    });
    this.trash = [];
    const activeTab = this.getActiveTab();
    if (activeTab) activeTab.selectedIds.clear();
    this.renderFullApp();

    if (this.shell) {
      this.shell.syncDesktopWithVFS('vfs');
      this.shell.renderDesktopShortcuts();
    }

    this.shell.showToast('Geri Yüklendi', `${count} öğe orijinal konumlarına yüklendi`, '♻️');
  }

  ensureConfirmModal() {
    if (this._confirmEl) return this._confirmEl;
    const el = document.createElement('div');
    el.className = 'confirm-modal-backdrop';
    el.id = 'files-confirm-dialog';
    el.style.position = 'fixed';
    el.innerHTML = `
      <div class="confirm-modal-card">
        <div class="confirm-modal-header">
          <div class="confirm-modal-icon-badge" id="fc-icon">🗑️</div>
          <div class="confirm-modal-titles">
            <div class="confirm-modal-title" id="fc-title"></div>
            <div class="confirm-modal-subtitle" id="fc-subtitle"></div>
          </div>
        </div>
        <div class="confirm-modal-items" id="fc-items" style="display:none;"></div>
        <div class="confirm-modal-footer">
          <button class="confirm-btn-secondary" id="fc-cancel">Vazgeç</button>
          <button class="confirm-btn-danger" id="fc-confirm">Onayla</button>
        </div>
      </div>
    `;
    document.body.appendChild(el);
    this._confirmEl = el;
    return el;
  }

  showConfirm({ icon = '🗑️', title = '', subtitle = '', confirmLabel = 'Onayla', danger = true, items = null }) {
    return new Promise((resolve) => {
      const el = this.ensureConfirmModal();
      el.querySelector('#fc-icon').textContent = icon;
      el.querySelector('#fc-title').textContent = title;
      el.querySelector('#fc-subtitle').textContent = subtitle;

      const itemsBox = el.querySelector('#fc-items');
      if (items && items.length > 0) {
        itemsBox.style.display = 'flex';
        itemsBox.innerHTML = items.slice(0, 12).map(n => `<span class="confirm-item-chip">${n}</span>`).join('');
      } else {
        itemsBox.style.display = 'none';
        itemsBox.innerHTML = '';
      }

      const confirmBtn = el.querySelector('#fc-confirm');
      const cancelBtn = el.querySelector('#fc-cancel');
      confirmBtn.textContent = confirmLabel;
      confirmBtn.classList.toggle('confirm-btn-danger', danger);
      confirmBtn.classList.toggle('confirm-btn-secondary', !danger);

      let done = false;
      const close = (result) => {
        if (done) return;
        done = true;
        el.classList.remove('open');
        confirmBtn.removeEventListener('click', onConfirm);
        cancelBtn.removeEventListener('click', onCancel);
        el.removeEventListener('click', onBackdrop);
        resolve(result);
      };
      const onConfirm = () => close(true);
      const onCancel = () => close(false);
      const onBackdrop = (e) => { if (e.target === el) close(false); };

      confirmBtn.addEventListener('click', onConfirm);
      cancelBtn.addEventListener('click', onCancel);
      el.addEventListener('click', onBackdrop);
      requestAnimationFrame(() => el.classList.add('open'));
    });
  }

  renderTrashView(activeTab) {
    if (this.trash.length === 0) {
      return `
        <div class="files-empty-state">
          <div style="font-size:38px;opacity:0.65;display:flex;align-items:center;justify-content:center;">${this._outlineIcon('trash', 48)}</div>
          <div style="font-size:14px;font-weight:600;">Çöp Kutusu boş</div>
          <div style="font-size:11.5px;color:var(--text-secondary);">Silinen öğeler burada görünür ve geri yüklenebilir.</div>
        </div>
      `;
    }

    return `
      <div class="files-trash-wrap">
        <div class="files-trash-topbar">
          <button class="files-trash-top-btn restore" id="btn-trash-restore-all" title="Tüm öğeleri geri yükle">
            ${this._outlineIcon('restore', 14)}
            <span>Tümünü Geri Yükle</span>
          </button>
          <button class="files-trash-top-btn clear" id="btn-trash-clear-all" title="Çöp Kutusunu kalıcı olarak temizle">
            ${this._outlineIcon('trash', 14)}
            <span>Çöpü Boşalt</span>
          </button>
        </div>
        <div class="files-trash-header">
          <div class="files-trash-col files-trash-col-name">Öğe</div>
          <div class="files-trash-col files-trash-col-from">Orijinal Konum</div>
          <div class="files-trash-col files-trash-col-date">Silinme</div>
        </div>
        ${this.trash.map(entry => `
          <div class="files-trash-row ${activeTab.selectedIds.has(entry.trashId) ? 'selected' : ''}"
               data-item-id="${entry.trashId}"
               data-trash-id="${entry.trashId}">
            <div class="files-trash-col files-trash-col-name">
              <span class="files-trash-icon">${this.getFileIconSvg(entry.item)}</span>
              <span title="${entry.item.name}">${entry.item.name}</span>
            </div>
            <div class="files-trash-col files-trash-col-from" title="${entry.originalPath}">${this.formatPathLabel(entry.originalPath)}</div>
            <div class="files-trash-col files-trash-col-date">${entry.deletedAt}</div>
          </div>
        `).join('')}
      </div>
    `;
  }
}

window.LinOSFiles = LinOSFiles;
