/**
 * LinOS Store (Software Center / App Store) Application Module
 */
class LinOSStore {
  constructor(shell) {
    this.shell = shell;
    this.currentTab = 'discover';
    this.currentAppId = null;
    this.currentCategory = null;
    this.searchQuery = '';

    this.installedApps = new Set(['browser', 'terminal', 'files', 'settings', 'sysmon', 'editor', 'media', 'calc']);
    try {
      const savedInstalled = JSON.parse(localStorage.getItem('linos_installed_store_apps'));
      if (Array.isArray(savedInstalled)) {
        savedInstalled.forEach(id => this.installedApps.add(id));
      }
    } catch (e) { }

    this.pendingUpdates = [
      { id: 'kernel', name: 'Linux Kernel 6.18.35-linos (Security & Performance)', current: '6.18.33', new: '6.18.35', size: '54.2 MB', type: 'Sistem Çekirdeği' },
      { id: 'mesa', name: 'Mesa Wayland GPU Sürücüleri & Vulkan', current: '24.1.2', new: '24.1.5', size: '28.1 MB', type: 'Grafik Sürücüsü' },
      { id: 'pipewire', name: 'PipeWire & WirePlumber Ses Motoru', current: '1.0.5', new: '1.0.7', size: '10.1 MB', type: 'Multimedya' }
    ];

    this.catalog = [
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
        version: '2.10.36',
        size: '115 MB',
        source: 'Flathub / APT',
        rating: '4.7',
        downloads: '850K',
        featured: false,
        desc: 'Profesyonel raster grafik ve fotoğraf düzenleme yazılımı.',
        details: 'Katmanlar, maskeler, filtreler ve gelişmiş renk yönetim araçları ile eksiksiz bir dijital tasarım ve fotoğraf rötuş paketi.'
      },
      {
        id: 'blender',
        name: 'Blender 3D Suite',
        icon: '🧊',
        developer: 'Blender Foundation',
        category: 'Grafik & Tasarım',
        version: '4.2.0 LTS',
        size: '310 MB',
        source: 'Flatpak',
        rating: '4.9',
        downloads: '620K',
        featured: false,
        desc: 'Açık kaynaklı 3D modelleme, render, animasyon ve video prodüksiyon aracı.',
        details: 'Eevee ve Cycles render motorları, heykel (sculpting), rigleme, simülasyon ve kompozisyon desteği.'
      },
      {
        id: 'vlc',
        name: 'VLC Media Player',
        icon: '🎬',
        developer: 'VideoLAN',
        category: 'Medya & Ses',
        version: '3.0.21',
        size: '42 MB',
        source: 'Debian APT',
        rating: '4.9',
        downloads: '3.1M',
        featured: false,
        desc: 'Tüm ses ve video formatlarını oynatabilen evrensel medya oynatıcısı.',
        details: 'Harici codec paketi gerektirmeden MKV, MP4, FLAC, H.265/AV1 ve yüzlerce ortam akışını sorunsuz oynatır.'
      },
      {
        id: 'obs',
        name: 'OBS Studio',
        icon: '📹',
        developer: 'OBS Project',
        category: 'Medya & Ses',
        version: '30.1.2',
        size: '88 MB',
        source: 'Debian APT',
        rating: '4.8',
        downloads: '940K',
        featured: false,
        desc: 'Canlı yayın, masaüstü ekran kaydı ve video prodüksiyon yazılımı.',
        details: 'Wayland ve PipeWire ekran yakalama, çok kanallı ses mikseri ve gerçek zamanlı video kompozisyonu.'
      },
      {
        id: 'discord',
        name: 'Discord',
        icon: '💬',
        developer: 'Discord Inc.',
        category: 'İnternet',
        version: '0.0.58',
        size: '95 MB',
        source: 'Debian .deb / Flatpak',
        rating: '4.7',
        downloads: '1.8M',
        featured: false,
        desc: 'Topluluklar ve arkadaşlar için sesli, görüntülü ve metin sohbet platformu.',
        details: 'Düşük gecikmeli sesli iletişim, ekran paylaşımı, sunucu kanalları ve bot entegrasyonları.'
      },
      {
        id: 'libreoffice',
        name: 'LibreOffice Suite',
        icon: '📄',
        developer: 'The Document Foundation',
        category: 'Ofis & Üretkenlik',
        version: '24.2.4',
        size: '210 MB',
        source: 'Debian APT',
        rating: '4.7',
        downloads: '1.5M',
        featured: false,
        desc: 'Güçlü ve uyumlu ofis paketi (Writer, Calc, Impress, Draw).',
        details: 'Microsoft Office (DOCX, XLSX, PPTX) formatları ile tam uyumlu açık standart ofis yazılımı.'
      },
      {
        id: 'docker',
        name: 'Docker Desktop / Engine',
        icon: '🐳',
        developer: 'Docker Inc.',
        category: 'Geliştirme',
        version: '27.0.3',
        size: '135 MB',
        source: 'Docker APT Repo',
        rating: '4.9',
        downloads: '1.1M',
        featured: false,
        desc: 'Konteynerleştirilmiş uygulamalar geliştirmek ve çalıştırmak için endüstri standardı.',
        details: 'Hafif Linux konteynerleri, Docker Compose ve mikroservis geliştirme araçları.'
      },
      {
        id: 'telegram',
        name: 'Telegram Desktop',
        icon: '✈️',
        developer: 'Telegram FZ-LLC',
        category: 'İnternet',
        version: '5.2.2',
        size: '48 MB',
        source: 'Debian APT / Flatpak',
        rating: '4.8',
        downloads: '1.4M',
        featured: false,
        desc: 'Hızlı, güvenli ve bulut tabanlı anlık mesajlaşma uygulaması.',
        details: 'Büyük dosya paylaşımı, sınırsız bulut depolama, kanallar ve sesli/görüntülü grup görüşmeleri.'
      },
      {
        id: 'inkscape',
        name: 'Inkscape Vector Editor',
        icon: '✒️',
        developer: 'Inkscape Community',
        category: 'Grafik & Tasarım',
        version: '1.3.2',
        size: '86 MB',
        source: 'Debian APT',
        rating: '4.6',
        downloads: '720K',
        featured: false,
        desc: 'Vektörel grafik ve SVG formatında illüstrasyon tasarım programı.',
        details: 'Esnek çizim araçları, Bézier eğrileri, metin düzenleme ve profesyonel SVG/PDF çıktı formatları.'
      },
      {
        id: 'obsidian',
        name: 'Obsidian Notes',
        icon: '💎',
        developer: 'Obsidian Team',
        category: 'Ofis & Üretkenlik',
        version: '1.6.5',
        size: '82 MB',
        source: 'AppImage / Flatpak',
        rating: '4.9',
        downloads: '980K',
        featured: false,
        desc: 'Markdown tabanlı bağlantılı not alma ve ikinci beyin (Zettelkasten) aracı.',
        details: 'Grafik görünümü, yerel veri saklama, çift yönlü bağlantılar ve yüzlerce topluluk eklentisi.'
      }
    ];
  }

  render(container) {
    container.innerHTML = `
      <div class="store-layout">
        <div class="store-sidebar">
          <div class="store-search-container">
            <input type="text" class="store-search-input" id="store-search-input" placeholder="🔍 Uygulama ara..." value="${this.searchQuery}" />
          </div>
          <div class="store-nav-item ${this.currentTab === 'discover' ? 'active' : ''}" data-tab="discover">
            <span>🏠 Keşfet</span>
          </div>
          <div class="store-nav-item ${this.currentTab === 'categories' ? 'active' : ''}" data-tab="categories">
            <span>📦 Kategoriler</span>
          </div>
          <div class="store-nav-item ${this.currentTab === 'installed' ? 'active' : ''}" data-tab="installed">
            <span>📥 Yüklü Uygulamalar</span>
            <span class="store-badge-pill" id="store-installed-count">${this.installedApps.size}</span>
          </div>
          <div class="store-nav-item ${this.currentTab === 'updates' ? 'active' : ''}" data-tab="updates">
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
        this.currentTab = tab.dataset.tab;
        this.currentAppId = null;
        this.currentCategory = null;
        if (searchInput) searchInput.value = '';
        this.searchQuery = '';
        this.renderContent();
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        this.searchQuery = e.target.value.trim();
        if (this.searchQuery) {
          tabs.forEach(t => t.classList.remove('active'));
          this.renderSearchResults(this.searchQuery);
        } else {
          this.selectTab(this.currentTab || 'discover');
        }
      });
    }

    this.renderContent();
  }

  selectTab(tabKey) {
    this.currentTab = tabKey;
    this.currentAppId = null;
    const tabs = document.querySelectorAll('.store-nav-item');
    tabs.forEach(t => {
      t.classList.toggle('active', t.dataset.tab === tabKey);
    });
    this.renderContent();
  }

  renderContent() {
    const content = document.getElementById('store-main-content');
    if (!content) return;

    if (this.currentAppId) {
      this.renderAppDetail(this.currentAppId);
      return;
    }

    if (this.currentTab === 'discover') {
      const featured = this.catalog.find(a => a.id === 'vscode') || this.catalog[0];
      const isFeaturedInstalled = this.installedApps.has(featured.id);

      content.innerHTML = `
        <!-- Hero Banner: Featured App -->
        <div class="store-hero-banner">
          <div>
            <div style="font-size:11px;text-transform:uppercase;letter-spacing:1.2px;font-weight:700;opacity:0.92;display:flex;align-items:center;gap:6px;">⭐ EDİTÖRÜN SEÇİMİ</div>
            <div class="store-hero-title">${featured.name}</div>
            <div class="store-hero-sub">${featured.desc}</div>
            <div class="store-hero-actions">
              <button class="store-action-btn" id="hero-action-btn" style="background:#fff;color:#1e3a8a;font-weight:700;padding:8px 22px;font-size:12.5px;">
                ${isFeaturedInstalled ? 'Aç' : 'Yükle (' + featured.size + ')'}
              </button>
              <button class="store-action-btn secondary" id="hero-detail-btn" style="color:#fff;background:rgba(255,255,255,0.2);padding:8px 18px;font-size:12.5px;">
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
          <span style="font-size:11.5px;color:var(--accent-primary);cursor:pointer;font-weight:600;" id="see-all-cats">Tümünü Gör ➔</span>
        </div>
        <div class="store-apps-grid" id="store-discover-grid"></div>

        <!-- Popüler Kategoriler -->
        <div class="store-section-header" style="margin-top:8px;">
          <div class="store-section-title">📂 Popüler Kategoriler</div>
        </div>
        <div class="store-categories-grid">
          <div class="store-cat-card" data-cat="Geliştirme">
            <div class="store-cat-icon">💻</div>
            <div>
              <div class="store-cat-title">Geliştirme</div>
              <div class="store-cat-count">VS Code, Docker, PyCharm...</div>
            </div>
          </div>
          <div class="store-cat-card" data-cat="İnternet">
            <div class="store-cat-icon">🌐</div>
            <div>
              <div class="store-cat-title">İnternet & İletişim</div>
              <div class="store-cat-count">Firefox, Discord, Telegram...</div>
            </div>
          </div>
          <div class="store-cat-card" data-cat="Grafik & Tasarım">
            <div class="store-cat-icon">🎨</div>
            <div>
              <div class="store-cat-title">Grafik & Tasarım</div>
              <div class="store-cat-count">GIMP, Blender, Inkscape...</div>
            </div>
          </div>
          <div class="store-cat-card" data-cat="Ofis & Üretkenlik">
            <div class="store-cat-icon">📄</div>
            <div>
              <div class="store-cat-title">Ofis & Üretkenlik</div>
              <div class="store-cat-count">LibreOffice, Obsidian...</div>
            </div>
          </div>
          <div class="store-cat-card" data-cat="Medya & Ses">
            <div class="store-cat-icon">🎬</div>
            <div>
              <div class="store-cat-title">Medya & Ses</div>
              <div class="store-cat-count">VLC, OBS Studio, Spotify...</div>
            </div>
          </div>
        </div>
      `;

      content.querySelector('#hero-action-btn')?.addEventListener('click', () => this.handleAction(featured.id));
      content.querySelector('#hero-detail-btn')?.addEventListener('click', () => this.openAppDetail(featured.id));
      content.querySelector('#see-all-cats')?.addEventListener('click', () => this.selectTab('categories'));

      content.querySelectorAll('.store-cat-card').forEach(card => {
        card.addEventListener('click', () => {
          this.openCategory(card.dataset.cat);
        });
      });

      const grid = content.querySelector('#store-discover-grid');
      const popularApps = this.catalog.slice(1, 7);
      popularApps.forEach(app => {
        grid.appendChild(this.createCardElement(app));
      });
    } else if (this.currentTab === 'categories') {
      const categoryDefs = [
        { id: 'Tümü', label: 'Tümü', icon: '🌟', count: this.catalog.length, desc: 'LinOS Mağaza kataloğundaki tüm uygulamaları keşfedin' },
        { id: 'Geliştirme', label: 'Geliştirme', icon: '💻', count: this.catalog.filter(a => a.category === 'Geliştirme').length, desc: 'Kod editörleri, IDE, konteyner ve geliştirici araçları' },
        { id: 'İnternet', label: 'İnternet & İletişim', icon: '🌐', count: this.catalog.filter(a => a.category === 'İnternet').length, desc: 'Web tarayıcıları, anlık mesajlaşma ve iletişim platformları' },
        { id: 'Grafik & Tasarım', label: 'Grafik & Tasarım', icon: '🎨', count: this.catalog.filter(a => a.category === 'Grafik & Tasarım').length, desc: 'Görsel düzenleme, 3D modelleme ve vektörel tasarım yazılımları' },
        { id: 'Ofis & Üretkenlik', label: 'Ofis & Üretkenlik', icon: '📄', count: this.catalog.filter(a => a.category === 'Ofis & Üretkenlik').length, desc: 'Belge düzenleme, hesap tablosu ve kişisel not alma araçları' },
        { id: 'Medya & Ses', label: 'Medya & Ses', icon: '🎬', count: this.catalog.filter(a => a.category === 'Medya & Ses').length, desc: 'Video, müzik oynatıcılar, yayın ve ses işleme araçları' }
      ];

      const activeCat = this.currentCategory || 'Tümü';
      const activeDef = categoryDefs.find(c => c.id === activeCat) || categoryDefs[0];
      const filtered = this.catalog.filter(a => activeCat === 'Tümü' || a.category === activeCat);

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
          this.currentCategory = cat.id === 'Tümü' ? null : cat.id;
          this.renderContent();
        });
        chipContainer.appendChild(chip);
      });

      const grid = content.querySelector('#store-category-grid');
      filtered.forEach(app => {
        grid.appendChild(this.createCardElement(app));
      });
    } else if (this.currentTab === 'installed') {
      const installedList = this.catalog.filter(a => this.installedApps.has(a.id));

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
          grid.appendChild(this.createCardElement(app));
        });
      }
    } else if (this.currentTab === 'updates') {
      content.innerHTML = `
        <div class="store-updates-header">
          <div>
            <div style="font-size:15px;font-weight:700;color:var(--text-main);">Yazılım Güncellemeleri</div>
            <div style="font-size:12px;color:var(--text-secondary);margin-top:2px;">${this.pendingUpdates.length} adet sistem ve paket güncellemesi mevcut</div>
          </div>
          <button class="store-action-btn" id="btn-update-all" style="padding:8px 18px;font-size:12px;" ${this.pendingUpdates.length === 0 ? 'disabled style="opacity:0.5;"' : ''}>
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

      content.querySelector('#btn-update-all')?.addEventListener('click', () => this.updateAll());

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

  createCardElement(app) {
    const card = document.createElement('div');
    card.className = 'store-card-item';
    const isInstalled = this.installedApps.has(app.id);

    card.innerHTML = `
      <div class="store-card-top">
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
          <button class="store-action-btn ${isInstalled ? 'secondary' : ''}" data-act="action">
            ${isInstalled ? 'Aç' : 'Yükle'}
          </button>
          ${isInstalled ? `<button class="store-action-btn danger" title="Kaldır" data-act="uninstall">🗑️</button>` : ''}
        </div>
      </div>
    `;

    card.querySelector('.store-card-top').addEventListener('click', () => {
      this.openAppDetail(app.id);
    });

    card.querySelector('[data-act="action"]').addEventListener('click', (e) => {
      e.stopPropagation();
      this.handleAction(app.id);
    });

    const uninstallBtn = card.querySelector('[data-act="uninstall"]');
    if (uninstallBtn) {
      uninstallBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.uninstallApp(app.id);
      });
    }

    return card;
  }

  openCategory(category) {
    this.currentTab = 'categories';
    this.currentCategory = category;
    this.selectTab('categories');
  }

  openAppDetail(appId) {
    this.currentAppId = appId;
    this.renderContent();
  }

  closeAppDetail() {
    this.currentAppId = null;
    this.renderContent();
  }

  renderAppDetail(appId) {
    const content = document.getElementById('store-main-content');
    const app = this.catalog.find(a => a.id === appId);
    if (!content || !app) return;

    const isInstalled = this.installedApps.has(app.id);

    content.innerHTML = `
      <div class="store-detail-container">
        <button class="store-action-btn secondary" id="btn-back-store" style="align-self:flex-start;padding:5px 12px;">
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
              <button class="store-action-btn ${isInstalled ? 'secondary' : ''}" id="detail-action-btn" style="padding:8px 24px;font-size:13px;">
                ${isInstalled ? '🚀 Uygulamayı Başlat' : '📥 Yükle (' + app.size + ')'}
              </button>
              ${isInstalled ? `<button class="store-action-btn danger" id="detail-uninstall-btn" style="padding:8px 14px;">Kaldır</button>` : ''}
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

    content.querySelector('#btn-back-store')?.addEventListener('click', () => this.closeAppDetail());
    content.querySelector('#detail-action-btn')?.addEventListener('click', () => this.handleAction(app.id));
    content.querySelector('#detail-uninstall-btn')?.addEventListener('click', () => this.uninstallApp(app.id));
  }

  handleAction(appId) {
    if (this.installedApps.has(appId)) {
      this.launchApp(appId);
    } else {
      this.installApp(appId);
    }
  }

  installApp(appId) {
    const app = this.catalog.find(a => a.id === appId);
    if (!app) return;

    this.shell.showToast('Yükleniyor...', `${app.name} indiriliyor ve kuruluyor`, '📥');

    setTimeout(() => {
      this.installedApps.add(appId);
      try {
        localStorage.setItem('linos_installed_store_apps', JSON.stringify(Array.from(this.installedApps)));
      } catch (e) { }

      if (!this.shell.apps.some(a => a.id === app.id)) {
        this.shell.apps.push({
          id: app.id,
          name: app.name,
          icon: app.icon,
          category: app.category,
          desc: app.desc
        });
      }

      const badge = document.getElementById('store-installed-count');
      if (badge) badge.textContent = this.installedApps.size;

      this.shell.showToast('Yükleme Tamamlandı', `${app.name} başarıyla kuruldu ve başlatılmaya hazır!`, '✅');
      this.renderContent();
      this.shell.renderLauncherApps();
    }, 900);
  }

  uninstallApp(appId) {
    const app = this.catalog.find(a => a.id === appId);
    if (!app) return;

    this.installedApps.delete(appId);
    try {
      localStorage.setItem('linos_installed_store_apps', JSON.stringify(Array.from(this.installedApps)));
    } catch (e) { }

    const badge = document.getElementById('store-installed-count');
    if (badge) badge.textContent = this.installedApps.size;

    this.shell.showToast('Kaldırıldı', `${app.name} sistemden kaldırıldı`, '🗑️');
    this.renderContent();
  }

  launchApp(appId) {
    const app = this.catalog.find(a => a.id === appId);
    if (!app) return;

    if (appId === 'firefox') {
      this.shell.openApp('browser');
    } else {
      this.shell.showToast('Uygulama Başlatılıyor', `${app.name} açılıyor...`, app.icon);
    }
  }

  updateAll() {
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
        this.shell.showToast('Sistem Güncel', 'Tüm güncellemeler başarıyla yüklendi!', '🚀');
        setTimeout(() => {
          this.renderContent();
        }, 500);
      }
    }, 200);
  }

  renderSearchResults(query) {
    const content = document.getElementById('store-main-content');
    if (!content) return;

    const q = query.toLowerCase();
    const results = this.catalog.filter(app =>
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
      grid.appendChild(this.createCardElement(app));
    });
  }
}

window.LinOSStore = LinOSStore;
