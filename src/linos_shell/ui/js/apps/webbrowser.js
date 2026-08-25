/**
 * LinOS Web Tarayıcısı (Web Browser) Application Module
 * - Sekme sistemi (çoklu sekme, geri/ileri gezinme geçmişi)
 * - Sekme ana sayfası: arama kutusu ve düzenlenebilir kısayol ızgarası
 * - Yer işaretleri (yıldız, yer işaretleri çubuğu ve paneli)
 * - Geçmiş (arama, tekil silme, tümünü temizleme)
 * - İndirilenler yöneticisi (sayfa kaydetme, durum takibi)
 */
class LinOSWebBrowser {
  constructor(shell) {
    this.shell = shell;
    this.settings = this._loadSettings();
    this.tabs = [];
    this.activeTabId = null;
    this.bookmarks = this._loadStore('linos_webbrowser_bookmarks', []);
    this.history = this._loadStore('linos_webbrowser_history', []);
    this.downloads = this._loadStore('linos_webbrowser_downloads', []).map((d) => Object.assign({ blobUrl: null }, d));
    this.shortcuts = this._loadStore('linos_webbrowser_shortcuts', this._defaultShortcuts());
    this.panelMode = null;
    this.historyFilter = '';
    this._modalCtx = null;
  }

  // ---- Persistence ---------------------------------------------------------
  _loadSettings() {
    const defaults = {
      showBookmarksBar: true,
      searchUrl: 'https://html.duckduckgo.com/html/?q='
    };
    try {
      return Object.assign(defaults, JSON.parse(localStorage.getItem('linos_webbrowser_settings') || '{}'));
    } catch (e) {
      return defaults;
    }
  }

  _saveSettings() {
    try {
      localStorage.setItem('linos_webbrowser_settings', JSON.stringify(this.settings));
    } catch (e) {}
  }

  _loadStore(key, fallback) {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || 'null');
      return Array.isArray(raw) ? raw : fallback;
    } catch (e) {
      return fallback;
    }
  }

  _persist(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (e) {}
  }

  _defaultShortcuts() {
    return [
      { id: 'sc-wiki', name: 'Wikipedia', url: 'https://www.wikipedia.org' },
      { id: 'sc-archive', name: 'Internet Archive', url: 'https://archive.org' },
      { id: 'sc-osm', name: 'OpenStreetMap', url: 'https://www.openstreetmap.org' },
      { id: 'sc-example', name: 'Example', url: 'https://example.com' }
    ];
  }

  _uid(prefix) {
    return prefix + '-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7);
  }

  // ---- Rendering -----------------------------------------------------------
  render(container) {
    container.innerHTML = `
      <div class="wb-app" tabindex="0">
        <div class="wb-tabstrip">
          <div class="wb-tabs" id="wb-tabs"></div>
          <button type="button" class="wb-tab-new" id="wb-tab-new" title="Yeni Sekme (Ctrl+T)">+</button>
        </div>

        <div class="wb-navbar">
          <div class="wb-nav-buttons">
            <button type="button" class="wb-btn" id="wb-back" title="Geri">←</button>
            <button type="button" class="wb-btn" id="wb-forward" title="İleri">→</button>
            <button type="button" class="wb-btn" id="wb-reload" title="Yenile">⟳</button>
            <button type="button" class="wb-btn" id="wb-home" title="Ana Sayfa">🏠</button>
          </div>

          <div class="wb-urlbox" id="wb-urlbox">
            <span class="wb-urlbox-lock" id="wb-urlbox-lock">🔒</span>
            <input type="text" class="wb-url-input" id="wb-url-input" placeholder="Adres arayın veya yazın" spellcheck="false" autocomplete="off" />
            <button type="button" class="wb-star" id="wb-star" title="Yer İşareti Ekle/Kaldır (Ctrl+D)">☆</button>
          </div>

          <div class="wb-nav-buttons">
            <button type="button" class="wb-btn" id="wb-panel-bookmarks" title="Yer İşaretleri">📑</button>
            <button type="button" class="wb-btn" id="wb-panel-history" title="Geçmiş (Ctrl+H)">🕘</button>
            <button type="button" class="wb-btn wb-dl-btn" id="wb-panel-downloads" title="İndirilenler (Ctrl+J)">
              ⬇<span class="wb-dl-badge" id="wb-dl-badge" style="display:none;"></span>
            </button>
            <button type="button" class="wb-btn" id="wb-menu-btn" title="Menü">⋮</button>
          </div>

          <div class="wb-menu" id="wb-menu">
            <button type="button" class="wb-menu-item" data-action="newtab">➕ Yeni Sekme</button>
            <button type="button" class="wb-menu-item" data-action="home">🏠 Ana Sayfa</button>
            <div class="wb-menu-separator"></div>
            <button type="button" class="wb-menu-item" data-action="bookmarks">📑 Yer İşaretleri</button>
            <button type="button" class="wb-menu-item" data-action="history">🕘 Geçmiş</button>
            <button type="button" class="wb-menu-item" data-action="downloads">⬇ İndirilenler</button>
            <div class="wb-menu-separator"></div>
            <button type="button" class="wb-menu-item" data-action="savepage">💾 Sayfayı Kaydet</button>
            <button type="button" class="wb-menu-item" data-action="openexternal">🗗 Sistem Tarayıcısında Aç</button>
            <button type="button" class="wb-menu-item" data-action="togglebmbar">📌 Yer İşaretleri Çubuğu</button>
          </div>
        </div>

        <div class="wb-bookmarks-bar" id="wb-bookmarks-bar"></div>

        <div class="wb-main">
          <div class="wb-views" id="wb-views"></div>
          <aside class="wb-side-panel" id="wb-side-panel" style="display:none;">
            <div class="wb-side-header">
              <span class="wb-side-title" id="wb-side-title"></span>
              <button type="button" class="wb-side-action" id="wb-side-clear" style="display:none;"></button>
              <button type="button" class="wb-side-close" id="wb-side-close" title="Kapat">✕</button>
            </div>
            <div class="wb-side-search" id="wb-side-search" style="display:none;">
              <input type="text" id="wb-side-search-input" placeholder="Geçmişte ara..." />
            </div>
            <div class="wb-side-body" id="wb-side-body"></div>
          </aside>
        </div>

        <div class="wb-modal-backdrop" id="wb-modal" style="display:none;">
          <div class="wb-modal">
            <div class="wb-modal-title" id="wb-modal-title">Kısayol Düzenle</div>
            <div class="wb-modal-row">
              <label for="wb-sc-name">Ad</label>
              <input type="text" id="wb-sc-name" placeholder="Örn: Wikipedia" />
            </div>
            <div class="wb-modal-row">
              <label for="wb-sc-url">Adres</label>
              <input type="text" id="wb-sc-url" placeholder="https://..." />
            </div>
            <div class="wb-modal-footer">
              <button type="button" class="wb-btn-secondary" id="wb-modal-cancel">Vazgeç</button>
              <button type="button" class="wb-btn-primary" id="wb-modal-save">Kaydet</button>
            </div>
          </div>
        </div>
      </div>
    `;

    this.elApp = container.querySelector('.wb-app');
    this.elTabs = container.querySelector('#wb-tabs');
    this.elViews = container.querySelector('#wb-views');
    this.elUrlInput = container.querySelector('#wb-url-input');
    this.elUrlLock = container.querySelector('#wb-urlbox-lock');
    this.elStar = container.querySelector('#wb-star');
    this.elBack = container.querySelector('#wb-back');
    this.elForward = container.querySelector('#wb-forward');
    this.elReload = container.querySelector('#wb-reload');
    this.elHome = container.querySelector('#wb-home');
    this.elMenuBtn = container.querySelector('#wb-menu-btn');
    this.elMenu = container.querySelector('#wb-menu');
    this.elBookmarksBar = container.querySelector('#wb-bookmarks-bar');
    this.elSidePanel = container.querySelector('#wb-side-panel');
    this.elSideTitle = container.querySelector('#wb-side-title');
    this.elSideBody = container.querySelector('#wb-side-body');
    this.elSideClear = container.querySelector('#wb-side-clear');
    this.elSideClose = container.querySelector('#wb-side-close');
    this.elSideSearch = container.querySelector('#wb-side-search');
    this.elSideSearchInput = container.querySelector('#wb-side-search-input');
    this.elDlBadge = container.querySelector('#wb-dl-badge');
    this.elModal = container.querySelector('#wb-modal');
    this.elModalTitle = container.querySelector('#wb-modal-title');
    this.elScName = container.querySelector('#wb-sc-name');
    this.elScUrl = container.querySelector('#wb-sc-url');

    // Tab strip
    container.querySelector('#wb-tab-new').addEventListener('click', () => this.newTab());
    this.elTabs.addEventListener('dblclick', (e) => {
      if (e.target === this.elTabs) this.newTab();
    });

    // Navigation
    this.elBack.addEventListener('click', () => this._go(-1));
    this.elForward.addEventListener('click', () => this._go(1));
    this.elReload.addEventListener('click', () => this._reload());
    this.elHome.addEventListener('click', () => this._goHome());

    // URL box
    this.elUrlInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const url = this._normalizeInput(this.elUrlInput.value);
        this.navigate(url);
        this.elUrlInput.blur();
      } else if (e.key === 'Escape') {
        this._syncNavbar();
        this.elUrlInput.blur();
      }
    });
    this.elUrlInput.addEventListener('focus', () => this.elUrlInput.select());

    // Bookmark star
    this.elStar.addEventListener('click', () => this._toggleBookmark());

    // Side panel toggles
    container.querySelector('#wb-panel-bookmarks').addEventListener('click', () => this.togglePanel('bookmarks'));
    container.querySelector('#wb-panel-history').addEventListener('click', () => this.togglePanel('history'));
    container.querySelector('#wb-panel-downloads').addEventListener('click', () => this.togglePanel('downloads'));
    this.elSideClose.addEventListener('click', () => this.closePanel());
    this.elSideSearchInput.addEventListener('input', () => {
      this.historyFilter = this.elSideSearchInput.value.trim().toLowerCase();
      this._renderSideBody();
    });

    // Menu
    this.elMenuBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      this.elMenu.classList.toggle('open');
    });
    this.elMenu.addEventListener('click', (e) => {
      const btn = e.target.closest('.wb-menu-item');
      if (!btn) return;
      this.elMenu.classList.remove('open');
      this._handleMenuAction(btn.dataset.action);
    });
    document.addEventListener('click', this._outsideMenuHandler = (e) => {
      if (!this.elMenu.classList.contains('open')) return;
      if (!this.elMenu.contains(e.target) && e.target !== this.elMenuBtn) {
        this.elMenu.classList.remove('open');
      }
    });

    // Modal
    container.querySelector('#wb-modal-cancel').addEventListener('click', () => this._closeModal());
    container.querySelector('#wb-modal-save').addEventListener('click', () => this._saveModal());
    this.elModal.addEventListener('mousedown', (e) => {
      if (e.target === this.elModal) this._closeModal();
    });

    // Keyboard shortcuts
    this.elApp.addEventListener('keydown', (e) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
      const k = e.key.toLowerCase();
      if (k === 't') { e.preventDefault(); this.newTab(); }
      else if (k === 'w') { e.preventDefault(); this.closeTab(this.activeTabId); }
      else if (k === 'l') { e.preventDefault(); this.elUrlInput.focus(); }
      else if (k === 'd') { e.preventDefault(); this._toggleBookmark(); }
      else if (k === 'h') { e.preventDefault(); this.togglePanel('history'); }
      else if (k === 'j') { e.preventDefault(); this.togglePanel('downloads'); }
    });

    // Initial state
    if (this.tabs.length === 0) {
      this.tabs.push(this._createTabModel());
      this.activeTabId = this.tabs[0].id;
    } else {
      this.tabs.forEach((t) => this._buildTabView(t));
    }
    this._renderTabs();
    this._renderBookmarksBar();
    this._showActiveTab();
    this._updateDownloadBadge();
    this.elApp.focus();
  }

  destroy() {
    if (this._outsideMenuHandler) {
      document.removeEventListener('click', this._outsideMenuHandler);
      this._outsideMenuHandler = null;
    }
  }

  // ---- Tab model -----------------------------------------------------------
  _createTabModel(url = '') {
    const tab = {
      id: this._uid('tab'),
      url: '',
      title: 'Yeni Sekme',
      hist: [],
      histIdx: -1,
      loading: false,
      blocked: false,
      viewEl: null,
      iframeEl: null,
      homeEl: null
    };
    this._buildTabView(tab);
    if (url) {
      tab.hist = [url];
      tab.histIdx = 0;
      this._commit(tab, url, true);
    }
    return tab;
  }

  _buildTabView(tab) {
    const view = document.createElement('div');
    view.className = 'wb-view';
    view.style.display = 'none';
    view.innerHTML = `
      <div class="wb-frame-wrap">
        <iframe class="wb-frame" sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-downloads" referrerpolicy="no-referrer"></iframe>
        <div class="wb-frame-notice" style="display:none;">
          <span>⚠️ Bazı siteler gömülü çerçevede açılmayı reddedebilir.</span>
          <button type="button" class="wb-btn-secondary wb-notice-open">Sistem Tarayıcısında Aç</button>
          <button type="button" class="wb-notice-dismiss" title="Gizle">✕</button>
        </div>
      </div>
      <div class="wb-home" style="display:none;"></div>
    `;
    tab.viewEl = view;
    tab.iframeEl = view.querySelector('.wb-frame');
    tab.homeEl = view.querySelector('.wb-home');
    const notice = view.querySelector('.wb-frame-notice');

    tab.iframeEl.addEventListener('load', () => {
      if (!tab.url) return;
      tab.loading = false;
      try {
        const doc = tab.iframeEl.contentDocument;
        if (doc && doc.title) tab.title = doc.title;
      } catch (e) { /* cross-origin: başlık erişilemez */ }
      if (!tab.title || tab.title === 'Yeni Sekme') tab.title = this._hostname(tab.url);
      try {
        if (tab.iframeEl.contentWindow.location.href === 'about:blank') {
          tab.blocked = true;
          notice.style.display = 'flex';
        }
      } catch (e) {
        tab.blocked = false;
      }
      this._renderTabs();
      if (tab.id === this.activeTabId) this._syncNavbar();
    });

    view.querySelector('.wb-notice-open').addEventListener('click', () => {
      if (tab.url) this._openExternal(tab.url);
    });
    view.querySelector('.wb-notice-dismiss').addEventListener('click', () => {
      notice.style.display = 'none';
    });

    this.elViews.appendChild(view);
    if (tab.url) {
      tab.iframeEl.src = tab.url;
      tab.homeEl.style.display = 'none';
      tab.loading = true;
    } else {
      this._renderHome(tab);
    }
  }

  _activeTab() {
    return this.tabs.find((t) => t.id === this.activeTabId) || this.tabs[0];
  }

  newTab(url = '') {
    const tab = this._createTabModel(url);
    this.tabs.push(tab);
    this.activeTabId = tab.id;
    this._renderTabs();
    this._showActiveTab();
    if (!url) this.elUrlInput.focus();
  }

  closeTab(id) {
    const idx = this.tabs.findIndex((t) => t.id === id);
    if (idx === -1) return;
    const tab = this.tabs[idx];
    if (tab.viewEl) tab.viewEl.remove();
    this.tabs.splice(idx, 1);

    if (this.tabs.length === 0) {
      const fresh = this._createTabModel();
      this.tabs.push(fresh);
      this.activeTabId = fresh.id;
    } else if (id === this.activeTabId) {
      this.activeTabId = this.tabs[Math.max(0, idx - 1)].id;
    }
    this._renderTabs();
    this._showActiveTab();
  }

  switchTab(id) {
    if (id === this.activeTabId) return;
    this.activeTabId = id;
    this._renderTabs();
    this._showActiveTab();
  }

  _renderTabs() {
    if (!this.elTabs) return;
    this.elTabs.innerHTML = '';
    this.tabs.forEach((tab) => {
      const el = document.createElement('div');
      el.className = 'wb-tab' + (tab.id === this.activeTabId ? ' active' : '');
      el.innerHTML = `
        <span class="wb-tab-favicon"></span>
        <span class="wb-tab-title"></span>
        <button type="button" class="wb-tab-close" title="Sekmeyi Kapat (Ctrl+W)">✕</button>
      `;
      el.querySelector('.wb-tab-favicon').textContent = tab.url ? '🌐' : '🏠';
      el.querySelector('.wb-tab-title').textContent = tab.loading ? 'Yükleniyor…' : tab.title;
      el.addEventListener('click', (e) => {
        if (e.button === 1) { e.preventDefault(); this.closeTab(tab.id); return; }
        this.switchTab(tab.id);
      });
      el.addEventListener('auxclick', (e) => {
        if (e.button === 1) { e.preventDefault(); this.closeTab(tab.id); }
      });
      el.querySelector('.wb-tab-close').addEventListener('click', (e) => {
        e.stopPropagation();
        this.closeTab(tab.id);
      });
      this.elTabs.appendChild(el);
    });
  }

  _showActiveTab() {
    const active = this._activeTab();
    this.tabs.forEach((t) => {
      if (t.viewEl) t.viewEl.style.display = (t === active) ? 'flex' : 'none';
    });
    this._syncNavbar();
    if (active && !active.url) this._renderHome(active);
  }

  // ---- Navigation ----------------------------------------------------------
  _normalizeInput(input) {
    const v = (input || '').trim();
    if (!v) return '';
    if (v === 'linos://newtab' || v === 'about:blank') return '';
    const hasScheme = /^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(v);
    if (hasScheme) return v;
    const looksLikeUrl = /^localhost(:\d+)?([/?#].*)?$/.test(v) ||
      (/^[\w-]+(\.[\w-]+)+(:\d+)?([/?#].*)?$/.test(v) && !/\s/.test(v));
    if (looksLikeUrl) return 'https://' + v;
    return this.settings.searchUrl + encodeURIComponent(v);
  }

  navigate(url) {
    const tab = this._activeTab();
    if (!tab) return;
    this._commit(tab, url, true);
    this._renderTabs();
    this._showActiveTab();
  }

  _commit(tab, url, recordHistory) {
    tab.url = url;
    tab.blocked = false;
    const notice = tab.viewEl && tab.viewEl.querySelector('.wb-frame-notice');
    if (notice) notice.style.display = 'none';

    if (!url) {
      tab.title = 'Yeni Sekme';
      tab.loading = false;
      tab.iframeEl.removeAttribute('src');
      tab.iframeEl.style.display = 'none';
      tab.homeEl.style.display = 'flex';
      this._renderHome(tab);
      return;
    }

    tab.hist = tab.hist.slice(0, tab.histIdx + 1);
    tab.hist.push(url);
    tab.histIdx = tab.hist.length - 1;
    tab.title = this._hostname(url);
    tab.loading = true;
    tab.homeEl.style.display = 'none';
    tab.iframeEl.style.display = 'block';
    tab.iframeEl.src = url;

    if (recordHistory) this._recordHistory(url, tab.title);
  }

  _go(delta) {
    const tab = this._activeTab();
    if (!tab) return;
    const target = tab.histIdx + delta;
    if (target < 0 || target >= tab.hist.length) return;
    tab.histIdx = target;
    const url = tab.hist[target];
    tab.url = url;
    tab.blocked = false;
    tab.loading = true;
    tab.title = this._hostname(url);
    tab.homeEl.style.display = 'none';
    tab.iframeEl.style.display = 'block';
    tab.iframeEl.src = url;
    this._renderTabs();
    this._syncNavbar();
  }

  _reload() {
    const tab = this._activeTab();
    if (!tab || !tab.url) return;
    tab.loading = true;
    tab.iframeEl.src = tab.url;
    this._renderTabs();
  }

  _goHome() {
    const tab = this._activeTab();
    if (!tab) return;
    this._commit(tab, '', false);
    this._renderTabs();
    this._syncNavbar();
  }

  _syncNavbar() {
    const tab = this._activeTab();
    if (!tab) return;
    this.elUrlInput.value = tab.url;
    this.elUrlLock.textContent = tab.url.startsWith('https://') ? '🔒' : (tab.url ? 'ⓘ' : '🏠');
    this.elBack.disabled = tab.histIdx <= 0;
    this.elForward.disabled = tab.histIdx >= tab.hist.length - 1;
    const marked = this.bookmarks.some((b) => b.url === tab.url && tab.url);
    this.elStar.textContent = marked ? '★' : '☆';
    this.elStar.classList.toggle('active', marked);
  }

  _hostname(url) {
    try {
      return new URL(url).hostname.replace(/^www\./, '');
    } catch (e) {
      return url;
    }
  }

  // ---- Home page (new tab) -------------------------------------------------
  _renderHome(tab) {
    if (!tab.homeEl) return;
    tab.homeEl.style.display = 'flex';
    if (tab.iframeEl) tab.iframeEl.style.display = 'none';
    tab.homeEl.innerHTML = `
      <div class="wb-home-inner">
        <div class="wb-home-logo">🌐</div>
        <div class="wb-home-title">LinOS Web</div>
        <div class="wb-home-search">
          <span class="wb-home-search-icon">🔍</span>
          <input type="text" class="wb-home-search-input" placeholder="İnternette arayın veya adres yazın" />
        </div>
        <div class="wb-shortcuts-grid"></div>
      </div>
    `;
    const input = tab.homeEl.querySelector('.wb-home-search-input');
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const url = this._normalizeInput(input.value);
        if (url !== undefined) this.navigate(url);
      }
    });

    const grid = tab.homeEl.querySelector('.wb-shortcuts-grid');
    this.shortcuts.forEach((sc) => {
      const tile = document.createElement('div');
      tile.className = 'wb-shortcut-tile';
      tile.innerHTML = `
        <div class="wb-shortcut-icon"></div>
        <div class="wb-shortcut-name"></div>
        <div class="wb-shortcut-actions">
          <button type="button" class="wb-shortcut-edit" title="Düzenle">✎</button>
          <button type="button" class="wb-shortcut-del" title="Sil">✕</button>
        </div>
      `;
      tile.querySelector('.wb-shortcut-icon').textContent = (sc.name || '?').charAt(0).toUpperCase();
      tile.querySelector('.wb-shortcut-name').textContent = sc.name;
      tile.addEventListener('click', (e) => {
        if (e.target.closest('.wb-shortcut-actions')) return;
        this.navigate(this._normalizeInput(sc.url));
      });
      tile.querySelector('.wb-shortcut-edit').addEventListener('click', (e) => {
        e.stopPropagation();
        this._openModal(sc);
      });
      tile.querySelector('.wb-shortcut-del').addEventListener('click', (e) => {
        e.stopPropagation();
        this.shortcuts = this.shortcuts.filter((s) => s.id !== sc.id);
        this._persist('linos_webbrowser_shortcuts', this.shortcuts);
        this._renderAllHomes();
      });
      grid.appendChild(tile);
    });

    const addTile = document.createElement('div');
    addTile.className = 'wb-shortcut-tile wb-shortcut-add';
    addTile.innerHTML = `<div class="wb-shortcut-icon">+</div><div class="wb-shortcut-name">Kısayol Ekle</div>`;
    addTile.addEventListener('click', () => this._openModal(null));
    grid.appendChild(addTile);
  }

  _renderAllHomes() {
    this.tabs.forEach((t) => {
      if (!t.url) this._renderHome(t);
    });
  }

  // ---- Shortcut editor modal ------------------------------------------------
  _openModal(existing) {
    this._modalCtx = existing ? existing.id : null;
    this.elModalTitle.textContent = existing ? 'Kısayol Düzenle' : 'Yeni Kısayol';
    this.elScName.value = existing ? existing.name : '';
    this.elScUrl.value = existing ? existing.url : '';
    this.elModal.style.display = 'flex';
    setTimeout(() => this.elScName.focus(), 30);
  }

  _closeModal() {
    this.elModal.style.display = 'none';
    this._modalCtx = null;
  }

  _saveModal() {
    const name = this.elScName.value.trim();
    const url = this._normalizeInput(this.elScUrl.value);
    if (!name || !url) {
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('Web Tarayıcısı', 'Kısayol için ad ve geçerli bir adres girin.', '⚠️');
      }
      return;
    }
    if (this._modalCtx) {
      const sc = this.shortcuts.find((s) => s.id === this._modalCtx);
      if (sc) {
        sc.name = name;
        sc.url = url;
      }
    } else {
      this.shortcuts.push({ id: this._uid('sc'), name, url });
    }
    this._persist('linos_webbrowser_shortcuts', this.shortcuts);
    this._closeModal();
    this._renderAllHomes();
    if (this.shell && typeof this.shell.showToast === 'function') {
      this.shell.showToast('Web Tarayıcısı', `"${name}" kısayolu kaydedildi`, '🔖');
    }
  }

  // ---- Bookmarks ------------------------------------------------------------
  _toggleBookmark() {
    const tab = this._activeTab();
    if (!tab || !tab.url) {
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('Web Tarayıcısı', 'Yer işareti eklemek için bir sayfa açın.', 'ℹ️');
      }
      return;
    }
    const idx = this.bookmarks.findIndex((b) => b.url === tab.url);
    if (idx >= 0) {
      this.bookmarks.splice(idx, 1);
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('Yer İşaretleri', `"${tab.title}" kaldırıldı`, '☆');
      }
    } else {
      this.bookmarks.push({ id: this._uid('bm'), title: tab.title, url: tab.url, ts: Date.now() });
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('Yer İşaretleri', `"${tab.title}" eklendi`, '★');
      }
    }
    this._persist('linos_webbrowser_bookmarks', this.bookmarks);
    this._syncNavbar();
    this._renderBookmarksBar();
    if (this.panelMode === 'bookmarks') this._renderSideBody();
  }

  _renderBookmarksBar() {
    if (!this.elBookmarksBar) return;
    if (!this.settings.showBookmarksBar || this.bookmarks.length === 0) {
      this.elBookmarksBar.style.display = 'none';
      return;
    }
    this.elBookmarksBar.style.display = 'flex';
    this.elBookmarksBar.innerHTML = '';
    this.bookmarks.forEach((bm) => {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'wb-bm-chip';
      chip.title = bm.url;
      chip.innerHTML = `<span class="wb-bm-chip-icon">⭐</span><span class="wb-bm-chip-name"></span>`;
      chip.querySelector('.wb-bm-chip-name').textContent = bm.title;
      chip.addEventListener('click', () => this.navigate(bm.url));
      this.elBookmarksBar.appendChild(chip);
    });
  }

  // ---- History ---------------------------------------------------------------
  _recordHistory(url, title) {
    this.history.unshift({ id: this._uid('h'), url, title: title || this._hostname(url), ts: Date.now() });
    if (this.history.length > 500) this.history = this.history.slice(0, 500);
    this._persist('linos_webbrowser_history', this.history);
    if (this.panelMode === 'history') this._renderSideBody();
  }

  // ---- Side panel -------------------------------------------------------------
  togglePanel(mode) {
    if (this.panelMode === mode) {
      this.closePanel();
      return;
    }
    this.panelMode = mode;
    this.elSidePanel.style.display = 'flex';
    this.elSideSearch.style.display = mode === 'history' ? 'block' : 'none';
    this.elSideSearchInput.value = '';
    this.historyFilter = '';
    this._renderSideBody();
  }

  closePanel() {
    this.panelMode = null;
    this.elSidePanel.style.display = 'none';
  }

  _renderSideBody() {
    const titles = { bookmarks: 'Yer İşaretleri', history: 'Geçmiş', downloads: 'İndirilenler' };
    this.elSideTitle.textContent = titles[this.panelMode] || '';

    if (this.panelMode === 'bookmarks') {
      this.elSideClear.style.display = 'none';
      this._renderBookmarkList();
    } else if (this.panelMode === 'history') {
      this.elSideClear.style.display = 'inline-flex';
      this.elSideClear.textContent = 'Temizle';
      this.elSideClear.onclick = () => {
        this.history = [];
        this._persist('linos_webbrowser_history', this.history);
        this._renderSideBody();
        if (this.shell && typeof this.shell.showToast === 'function') {
          this.shell.showToast('Geçmiş', 'Tarama geçmişi temizlendi', '🧹');
        }
      };
      this._renderHistoryList();
    } else if (this.panelMode === 'downloads') {
      this.elSideClear.style.display = 'inline-flex';
      this.elSideClear.textContent = 'Listeyi Temizle';
      this.elSideClear.onclick = () => {
        this.downloads = [];
        this._persist('linos_webbrowser_downloads', this.downloads);
        this._updateDownloadBadge();
        this._renderSideBody();
      };
      this._renderDownloadsList();
    }
  }

  _renderBookmarkList() {
    this.elSideBody.innerHTML = '';
    if (this.bookmarks.length === 0) {
      this.elSideBody.appendChild(this._emptyState('⭐', 'Henüz yer işareti yok. Adres çubuğundaki yıldıza tıklayarak ekleyin.'));
      return;
    }
    this.bookmarks.forEach((bm) => {
      const row = this._listRow('⭐', bm.title, this._hostname(bm.url));
      row.addEventListener('click', () => this.navigate(bm.url));
      const actions = row.querySelector('.wb-item-actions');
      const openExt = this._actionBtn('🗗', 'Sistem tarayıcısında aç');
      openExt.addEventListener('click', (e) => { e.stopPropagation(); this._openExternal(bm.url); });
      const del = this._actionBtn('🗑', 'Sil');
      del.addEventListener('click', (e) => {
        e.stopPropagation();
        this.bookmarks = this.bookmarks.filter((b) => b.id !== bm.id);
        this._persist('linos_webbrowser_bookmarks', this.bookmarks);
        this._syncNavbar();
        this._renderBookmarksBar();
        this._renderSideBody();
      });
      actions.append(openExt, del);
      this.elSideBody.appendChild(row);
    });
  }

  _renderHistoryList() {
    this.elSideBody.innerHTML = '';
    const items = this.history.filter((h) =>
      !this.historyFilter ||
      h.title.toLowerCase().includes(this.historyFilter) ||
      h.url.toLowerCase().includes(this.historyFilter)
    );
    if (items.length === 0) {
      this.elSideBody.appendChild(this._emptyState('🕘', this.historyFilter ? 'Eşleşen geçmiş kaydı yok.' : 'Geçmiş boş.'));
      return;
    }

    let lastDay = '';
    items.forEach((h) => {
      const day = new Date(h.ts).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric', weekday: 'long' });
      if (day !== lastDay) {
        lastDay = day;
        const head = document.createElement('div');
        head.className = 'wb-side-group';
        head.textContent = day;
        this.elSideBody.appendChild(head);
      }
      const time = new Date(h.ts).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
      const row = this._listRow('🌐', h.title, `${time} · ${this._hostname(h.url)}`);
      row.addEventListener('click', () => this.navigate(h.url));
      const del = this._actionBtn('🗑', 'Sil');
      del.addEventListener('click', (e) => {
        e.stopPropagation();
        this.history = this.history.filter((x) => x.id !== h.id);
        this._persist('linos_webbrowser_history', this.history);
        this._renderSideBody();
      });
      row.querySelector('.wb-item-actions').appendChild(del);
      this.elSideBody.appendChild(row);
    });
  }

  _renderDownloadsList() {
    this.elSideBody.innerHTML = '';
    if (this.downloads.length === 0) {
      this.elSideBody.appendChild(this._emptyState('⬇', 'Henüz indirilen dosya yok. Menüden "Sayfayı Kaydet" ile başlayın.'));
      return;
    }
    this.downloads.forEach((d) => {
      const icon = d.status === 'done' ? '📦' : (d.status === 'failed' ? '⚠️' : '⏳');
      const sub = d.status === 'done'
        ? `${d.size || ''} · ${this._timeLabel(d.ts)}`
        : (d.status === 'failed' ? `Başarısız · ${this._timeLabel(d.ts)}` : 'İndiriliyor…');
      const row = this._listRow(icon, d.name, sub);
      if (d.status === 'failed') row.classList.add('wb-item-failed');
      const actions = row.querySelector('.wb-item-actions');
      if (d.status === 'done' && d.blobUrl) {
        const open = this._actionBtn('📂', 'Dosyayı Aç');
        open.addEventListener('click', (e) => {
          e.stopPropagation();
          const a = document.createElement('a');
          a.href = d.blobUrl;
          a.download = d.name;
          document.body.appendChild(a);
          a.click();
          a.remove();
        });
        actions.appendChild(open);
      }
      const retry = this._actionBtn('🔄', 'Yeniden Dene');
      retry.addEventListener('click', (e) => {
        e.stopPropagation();
        this.downloads = this.downloads.filter((x) => x.id !== d.id);
        this._persist('linos_webbrowser_downloads', this.downloads);
        this._downloadUrl(d.url);
      });
      actions.appendChild(retry);
      const del = this._actionBtn('🗑', 'Listeden Kaldır');
      del.addEventListener('click', (e) => {
        e.stopPropagation();
        if (d.blobUrl) URL.revokeObjectURL(d.blobUrl);
        this.downloads = this.downloads.filter((x) => x.id !== d.id);
        this._persist('linos_webbrowser_downloads', this.downloads);
        this._updateDownloadBadge();
        this._renderSideBody();
      });
      actions.appendChild(del);
      this.elSideBody.appendChild(row);
    });
  }

  // ---- Downloads --------------------------------------------------------------
  async _savePage() {
    const tab = this._activeTab();
    if (!tab || !tab.url) {
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('İndirilenler', 'Kaydedilecek bir sayfa açık değil.', 'ℹ️');
      }
      return;
    }
    await this._downloadUrl(tab.url);
  }

  async _downloadUrl(url) {
    let name = this._hostname(url) || 'sayfa';
    try {
      const path = new URL(url).pathname;
      const seg = path.split('/').filter(Boolean).pop();
      if (seg && seg.includes('.')) name = decodeURIComponent(seg);
      else name = name + '.html';
    } catch (e) { /* hostname.html kullanılır */ }

    const entry = { id: this._uid('dl'), name, url, size: null, status: 'downloading', ts: Date.now(), blobUrl: null };
    this.downloads.unshift(entry);
    this._persist('linos_webbrowser_downloads', this.downloads);
    this.togglePanel('downloads');
    this.panelMode = 'downloads';
    this._renderSideBody();
    this._updateDownloadBadge();

    try {
      const res = await fetch(url, { mode: 'cors' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const blob = await res.blob();
      entry.size = this._fmtSize(blob.size);
      entry.blobUrl = URL.createObjectURL(blob);
      entry.status = 'done';
      const a = document.createElement('a');
      a.href = entry.blobUrl;
      a.download = entry.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('İndirildi', `"${entry.name}" (${entry.size})`, '✅');
      }
    } catch (err) {
      entry.status = 'failed';
      if (this.shell && typeof this.shell.showToast === 'function') {
        this.shell.showToast('İndirme Başarısız', 'Site, içeriğin indirilmesine izin vermedi (CORS).', '⚠️');
      }
    }
    this._persist('linos_webbrowser_downloads', this.downloads);
    this._updateDownloadBadge();
    if (this.panelMode === 'downloads') this._renderSideBody();
  }

  _updateDownloadBadge() {
    if (!this.elDlBadge) return;
    const count = this.downloads.length;
    this.elDlBadge.style.display = count > 0 ? 'flex' : 'none';
    this.elDlBadge.textContent = count > 99 ? '99+' : String(count);
  }

  // ---- Menu --------------------------------------------------------------------
  _handleMenuAction(action) {
    switch (action) {
      case 'newtab': this.newTab(); break;
      case 'home': this._goHome(); break;
      case 'bookmarks': this.togglePanel('bookmarks'); break;
      case 'history': this.togglePanel('history'); break;
      case 'downloads': this.togglePanel('downloads'); break;
      case 'savepage': this._savePage(); break;
      case 'openexternal': {
        const tab = this._activeTab();
        if (tab && tab.url) this._openExternal(tab.url);
        break;
      }
      case 'togglebmbar':
        this.settings.showBookmarksBar = !this.settings.showBookmarksBar;
        this._saveSettings();
        this._renderBookmarksBar();
        break;
    }
  }

  _openExternal(url) {
    if (!url) return;
    // Kiosk masaüstü tarayıcısı yerine ayrı bir gerçek tarayıcı açsın diye
    // Python backend üzerinden sistem tarayıcısını başlat.
    fetch('/api/open-external', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url })
    }).catch(() => { window.open(url, '_blank'); });
  }

  // ---- Small UI helpers ----------------------------------------------------------
  _listRow(icon, title, subtitle) {
    const row = document.createElement('div');
    row.className = 'wb-item';
    row.innerHTML = `
      <span class="wb-item-icon"></span>
      <div class="wb-item-text">
        <div class="wb-item-title"></div>
        <div class="wb-item-sub"></div>
      </div>
      <div class="wb-item-actions"></div>
    `;
    row.querySelector('.wb-item-icon').textContent = icon;
    row.querySelector('.wb-item-title').textContent = title;
    row.querySelector('.wb-item-sub').textContent = subtitle;
    return row;
  }

  _actionBtn(icon, title) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'wb-item-btn';
    b.title = title;
    b.textContent = icon;
    return b;
  }

  _emptyState(icon, text) {
    const el = document.createElement('div');
    el.className = 'wb-empty';
    el.innerHTML = `<div class="wb-empty-icon"></div><div class="wb-empty-text"></div>`;
    el.querySelector('.wb-empty-icon').textContent = icon;
    el.querySelector('.wb-empty-text').textContent = text;
    return el;
  }

  _fmtSize(bytes) {
    if (!bytes && bytes !== 0) return '';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  }

  _timeLabel(ts) {
    return new Date(ts).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
  }
}

window.LinOSWebBrowser = LinOSWebBrowser;
